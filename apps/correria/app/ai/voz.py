"""A voz do Home Assistant (a caixa de voz, ou o
Assist no celular) pergunta aos apps da família. O Home Assistant tem um cliente MCP (a integração mcp) e, desde a 2026.12,
aceita que um app instalado se apresente a ele: o POST /discovery do Supervisor leva o endereço de dentro da casa e uma
chave. Assim não precisa de endereço na internet nem de login: a pessoa só confirma no Home Assistant.

A conversa por voz manda à IA todas as ferramentas em toda pergunta. Os 8 apps têm mais de 200: aqui vão as poucas do dia a dia (LE e MUDA), com a
descrição curta, e duas que alcançam o resto (procurar_ferramenta e usar_ferramenta).

A caixa de voz não sabe quem falou. Por isso: começa em Só ver; o que apaga, as opções e a saúde (NUNCA) não vão nem em Ver e mudar; e o GerencIA
começa de fora. Pelo celular, o Home Assistant diz quem é (USUARIO, no _meta). Só biblioteca padrão."""
import hmac
import json
import re
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

from integrations import casa as C
from ai import ferramentas as F
from ai import mcp
from integrations import notebook

CAMINHO = "/voz/mcp"
HA_MIN = (2026, 12)
SERVICO = "mcp"  # o nome da integração do Home Assistant, também no discovery do config.yaml
USUARIO = "io.home-assistant/user_id"
CLIENTE = "Voz do Home Assistant"
CON = "voz"  # a conexão dela no acessos.py (o que já leu)
SEM_VER_SEG = 3 * 3600  # o Home Assistant relê a lista a cada 30 minutos; sem isso há 3 horas, a ligação caiu

APPS = ("cronologia", "resolvia", "economia", "memoria", "inventario", "odisseia", "gerencia")
FORA_INICIO = ("gerencia",)
# as do dia a dia, que vão sempre; as outras, pela procurar_ferramenta
LE = ("cronologia_agora", "cronologia_agenda", "resolvia_tarefas", "economia_lista", "economia_preco", "economia_promocoes", "memoria_buscar",
      "memoria_ler_bloco", "inventario_buscar_itens", "inventario_ver_item", "odisseia_agora", "odisseia_sugerir", "gerencia_resumo", "gerencia_contas_a_pagar")
MUDA = ("economia_por_na_lista", "resolvia_criar_tarefa", "resolvia_concluir_tarefa", "cronologia_criar_compromisso", "cronologia_marcar_feito",
        "memoria_acrescentar", "gerencia_lancar")
# nunca pela voz: a saúde e os documentos ditos em voz alta, e o que se faz na tela
NUNCA = frozenset(("informacoes_medicas", "medidas", "anotar_medida", "documentos", "guardar_documento", "opcoes", "mudar_opcoes", "fazer_backup",
                   "cotas", "indicadores", "ler_arquivo", "anexos", "tirar_fotos", F.PERGUNTAR))
OUVIR = " Responda em uma ou duas frases, para ouvir."
# quem estiver perto da caixa ouve (como nas Caixas de som, que nunca dizem o nome)
REMEDIO = " Não diga o nome de um remédio, a não ser que perguntem por ele."
DESCRICAO_MAX = 320
RESPOSTA_MAX = 6000
ACHA_MAX = 5

PROCURAR = {"nome": "procurar_ferramenta", "titulo": "Procurar outra ferramenta", "grava": False, "apaga": False, "anota": False,
            "descricao": "Quando nenhuma das outras ferramentas serve, procura nos apps da casa ({apps}) a que responde o pedido. Devolve o nome e os "
                         "argumentos dela, para usar com correria_usar_ferramenta.",
            "entrada": {"type": "object", "properties": {"assunto": {"type": "string", "description": "O pedido em poucas palavras, como «prêmio da semana»."}}, "required": ["assunto"]}}
USAR = {"nome": "usar_ferramenta", "titulo": "Usar a ferramenta achada", "grava": False, "apaga": False, "anota": False,
        "descricao": "Usa uma ferramenta que a correria_procurar_ferramenta achou.",
        "entrada": {"type": "object", "properties": {"ferramenta": {"type": "string", "description": "O nome dela."},
                                                      "argumentos": {"type": "string", "description": "Os argumentos dela, em JSON."}}, "required": ["ferramenta"]}}


def curta(t, teto=DESCRICAO_MAX):
    """A descrição até o fim da frase que cabe no teto."""
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    if len(t) <= teto:
        return t
    i = max(t.rfind(p, 0, teto) for p in (". ", "; ", ": "))
    return (t[:i] if i > teto // 3 else t[:teto].rsplit(" ", 1)[0]).rstrip(" ,;:.") + "."


def esquema(e):
    """A entrada só com o que o conversor do Home Assistant lê: um campo que ele não conhece fazia a lista toda falhar."""
    e = e if isinstance(e, dict) else {}
    tipo = e.get("type")
    tipo = next((t for t in tipo if t != "null"), "string") if isinstance(tipo, list) else tipo if isinstance(tipo, str) else ("object" if "properties" in e else "string")
    out = {"type": tipo}
    if e.get("description"):
        out["description"] = curta(e["description"], 160)
    if tipo == "object":
        campos = e.get("properties") if isinstance(e.get("properties"), dict) else {}
        out["properties"] = {k: esquema(v) for k, v in campos.items()}
        falta = [k for k in e.get("required") or [] if k in campos]
        if falta:
            out["required"] = falta
    elif tipo == "array":
        out["items"] = esquema(e.get("items"))
    elif isinstance(e.get("enum"), list) and tipo == "string":
        out["enum"] = [str(x) for x in e["enum"] if x is not None]
    return out


def pedido(corpo):
    """(perguntou, o login de quem falou). O login só vem do celular ou do navegador; da caixa de voz, vazio."""
    try:
        d = json.loads(corpo or b"null")
        return d.get("method") == "tools/call", str(((d.get("params") or {}).get("_meta") or {}).get(USUARIO) or "")
    except (ValueError, AttributeError):
        return False, ""


def _palavras(t):
    return [p[:6] for p in re.findall(r"[a-z0-9]{3,}", C.dobrar(str(t or "")))]


class Ferramentas:
    """As ferramentas que a voz vê, no feitio do ferramentas.Ferramentas (o mcp.Servidor usa um ou outro)."""

    def __init__(self, ferr, config, anotar=None, leu=None):
        self.ferr, self.config = ferr, config  # config -> {voz_muda, voz_fora}
        self.anotar, self.leu = anotar, leu    # as da usar_ferramenta: anotar(quem, f, args, texto, erro) e leu(quem, f)

    def _pode(self):
        c = self.config()
        fora, muda = set(c["voz_fora"]), c["voz_muda"]
        return [f for f in self.ferr.todas() if f["app"]["app"] in APPS and f["app"]["app"] not in fora and f["nome"] not in NUNCA and not f["apaga"]
                and (not f.get("anexo") or f.get("anexo_opcional")) and (muda or not mcp.muda(f))]

    def _separa(self):
        todas = self._pode()
        ordem = {i: n for n, i in enumerate(LE + MUDA)}
        dia = sorted((f for f in todas if f["id"] in ordem), key=lambda f: ordem[f["id"]])
        return todas, dia, [f for f in todas if f["id"] not in ordem]

    def todas(self):
        _, dia, resto = self._separa()
        out = [dict(f, descricao=curta(f["descricao"]) + (REMEDIO if f["app"]["app"] == "cronologia" else "") + OUVIR, entrada=esquema(f["entrada"])) for f in dia]
        if resto:
            apps = ", ".join(dict.fromkeys(f["app"]["nome"] for f in resto))
            muda = any(mcp.muda(f) for f in resto)
            out += [dict(f, id=f"{F.PROPRIO['app']}_{f['nome']}", app=F.PROPRIO, descricao=f["descricao"].replace("{apps}", apps), age=muda and f is USAR) for f in (PROCURAR, USAR)]
        return out

    def achar(self, fid, lista=None):
        return next((f for f in self.todas() if f["id"] == fid), None) or next((f for f in self._pode() if f["id"] == fid), None)

    def mudo(self, fid):
        return self.ferr.mudo(fid)

    def instrucoes(self):
        return self.ferr.instrucoes(set())

    def procurar(self, assunto):
        quer = _palavras(assunto)
        if not quer:
            return "Diga o assunto em poucas palavras.", True
        _, _, resto = self._separa()
        pontos = []
        for f in resto:
            nome, texto = _palavras(f"{f['nome'].replace('_', ' ')} {f['titulo']}"), _palavras(f"{f['app']['nome']} {f['app'].get('assunto') or ''} {f['descricao']}")
            n = sum(3 * (p in nome) + (p in texto) for p in quer)
            if n:
                pontos.append((-n, len(pontos), f))
        if not pontos:
            return "Nenhuma ferramenta serve para isso. Diga que não dá para responder pela voz.", False
        return "\n".join(f"- {f['id']}: {curta(f['descricao'])} Argumentos: {json.dumps(esquema(f['entrada']), ensure_ascii=False)}" for _, _, f in sorted(pontos)[:ACHA_MAX]), False

    def usar(self, f, argumentos, pessoa, cliente):
        args = argumentos or {}
        if f["app"] is F.PROPRIO and f["nome"] == PROCURAR["nome"]:
            return self.procurar(args.get("assunto"))
        if f["app"] is F.PROPRIO and f["nome"] == USAR["nome"]:
            return self._usar_outra(str(args.get("ferramenta") or ""), args.get("argumentos"), pessoa, cliente)
        return self._cortar(*self.ferr.usar(f, args, pessoa, cliente))

    def _usar_outra(self, fid, args, pessoa, cliente):
        if isinstance(args, str):  # em JSON: um objeto sem os campos escritos não passa pelo Home Assistant
            try:
                args = json.loads(args.strip() or "{}")
            except ValueError:
                return "Não li os argumentos: mande um objeto em JSON.", True
        g = next((x for x in self._pode() if x["id"] == fid), None)
        if not g:
            return "Não conheço essa ferramenta. Procure com correria_procurar_ferramenta e use o nome como veio.", True
        args, ruins, avisos = F.conferir(g, args if isinstance(args, dict) else {}, mcp.muda(g))
        if ruins:
            return f"Não fiz: {'; '.join(ruins[:8])}.", True
        texto, erro = self._cortar(*self.ferr.usar(g, args, pessoa, cliente))
        quem = {"id": CON, "pessoa": pessoa or {}, "cliente": cliente}
        if mcp.muda(g):
            if self.anotar:
                self.anotar(quem, g, args, texto, erro)
        elif self.leu and not erro:
            self.leu(quem, g)
        return (f"Atenção: {'; '.join(avisos[:8])}.\n\n{texto}" if avisos and not erro else texto), erro

    @staticmethod
    def _cortar(texto, erro):
        t = str(texto or "")
        return (t if len(t) <= RESPOSTA_MAX else t[:RESPOSTA_MAX].rsplit("\n", 1)[0] + "\n(há mais: diga que a lista inteira está no app)"), erro


class Ligacao:
    """O aviso ao Supervisor de que este app tem um servidor MCP, a chave dele e quando a voz perguntou pela última vez. O arquivo fica fora do
    backup."""

    def __init__(self, arq, supervisor, token, porta, log=print, agora=time.time, host=socket.gethostname):
        self.arq, self.supervisor, self.token, self.porta, self.log, self.agora, self.host = arq, supervisor, token, porta, log, agora, host
        self.trava, self.pedindo, self.d, self.erro = threading.RLock(), threading.Lock(), None, ""
        self.avisado = False  # nesta vez que o app abriu (o endereço de dentro pode ter mudado)

    def dados(self):
        with self.trava:
            if self.d is None:
                try:
                    with open(self.arq, encoding="utf-8") as f:
                        d = json.load(f)
                except (OSError, ValueError):
                    d = {}
                self.d = d if isinstance(d, dict) else {}
            return self.d

    def _guardar(self):
        try:
            notebook.gravar_so_dono(self.arq, json.dumps(self.d))
        except OSError as e:
            self.log("Voz do Home Assistant: não consegui guardar a ligação:", e)

    def _pedir(self, metodo, caminho, corpo=None):
        req = urllib.request.Request(self.supervisor + caminho, method=metodo, data=json.dumps(corpo).encode() if corpo is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def anunciar(self):
        """Diz ao Home Assistant onde a voz pergunta. O mesmo aviso, de novo, não faz nada lá; com a chave nova, ele troca a dele."""
        if not self.token:
            return False
        with self.pedindo:
            with self.trava:
                d = self.dados()
                if not d.get("chave"):
                    d["chave"] = secrets.token_urlsafe(32)
                    self._guardar()
                chave = d["chave"]
            try:
                r = self._pedir("POST", "/discovery", {"service": SERVICO, "config": {"url": f"http://{self.host()}:{self.porta}{CAMINHO}", "token": chave}})
                uuid = str((r.get("data") or {}).get("uuid") or "")
                if not uuid:
                    raise ValueError("sem o número do aviso")
            except (urllib.error.URLError, OSError, ValueError, AttributeError) as e:
                self.erro = "Não consegui avisar o Home Assistant. Tento de novo em 1 minuto."
                self.log("Voz do Home Assistant: o Supervisor não aceitou o aviso:", e)
                return False
            with self.trava:
                self.erro, self.avisado = "", True
                if d.get("uuid") != uuid:
                    d["uuid"] = uuid
                    self._guardar()
            return True

    def retirar(self):
        """Desligou: o Home Assistant tira a ligação dele, e a chave de antes não vale mais."""
        with self.pedindo:
            if not self.dados():
                return
            uuid = self.dados().get("uuid")
            with self.trava:
                self.avisado = False
                self.d, self.erro = {}, ""
                self._guardar()
            if uuid and self.token:
                try:
                    self._pedir("DELETE", f"/discovery/{uuid}")
                except (urllib.error.URLError, OSError, ValueError) as e:
                    self.log("Voz do Home Assistant: não consegui tirar o aviso:", e)

    def confere(self, cabecalho):
        chave = self.dados().get("chave") or ""
        dada = str(cabecalho or "")
        return bool(chave) and dada.startswith("Bearer ") and hmac.compare_digest(dada[7:].strip().encode(), chave.encode())

    def viu(self, perguntou=False):
        """O Home Assistant chamou. Grava só a pergunta, ou a primeira vez no dia."""
        agora = self.agora()
        with self.trava:
            d = self.dados()
            novo = perguntou or agora - (d.get("vista") or 0) > 1800
            d["vista"] = agora
            if perguntou:
                d["pergunta"] = agora
            if novo:
                self._guardar()

    def publico(self):
        d, iso = self.dados(), lambda t: datetime.fromtimestamp(t).isoformat(timespec="seconds") if t else ""
        vista = d.get("vista") or 0
        return {"ligada": bool(vista), "caiu": bool(vista) and self.agora() - vista > SEM_VER_SEG, "pergunta": iso(d.get("pergunta")), "erro": self.erro}


def versao_serve(v):
    """A versão do Home Assistant aceita o aviso com a chave; sem saber a versão, sim."""
    n = [int(x) for x in re.findall(r"\d+", str(v or ""))[:2]]
    return len(n) < 2 or tuple(n) >= HA_MIN

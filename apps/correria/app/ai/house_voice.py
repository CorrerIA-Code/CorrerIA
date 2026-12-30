"""A voz do Home Assistant (a caixa de voz, ou o Assist no celular) pergunta aos apps da família.

O Home Assistant tem um cliente MCP e aceita que um app instalado se apresente a ele (a partir do 2026.12): o POST /discovery do
Supervisor leva o endereço de dentro da casa e uma chave. Não precisa de endereço na internet nem de login: a pessoa só confirma no Home
Assistant.

A conversa por voz manda à IA todas as ferramentas em toda pergunta, e os 8 apps têm mais de 200: aqui vão as poucas do dia a dia (LE e
MUDA) e duas que alcançam o resto (procurar_ferramenta e usar_ferramenta).

A caixa de voz não sabe quem falou. Por isso: começa em Só ver; o que apaga, as opções e a saúde (NUNCA) não vão nem em Ver e mudar; e o
GerencIA começa de fora. Pelo celular, o Home Assistant diz quem é (USUARIO, no _meta)."""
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

from integrations import house_assist as C
from ai import tools_correria as F
from ai import mcp
from integrations import notebook

PATH = "/voz/mcp"
HA_MIN = (2026, 12)
SERVICE = "mcp"  # o nome da integração do Home Assistant, também no discovery do config.yaml
USER = "io.home-assistant/user_id"
CLIENT = "Voz do Home Assistant"
CON = "voz"  # a conexão dela no access_log.py (o que já leu)
NO_VIEW_SEC = 3 * 3600  # o Home Assistant relê a lista a cada 30 minutos; sem isso há 3 horas, a ligação caiu

APPS = ("cronologia", "resolvia", "economia", "memoria", "inventario", "odisseia", "gerencia")
OUT_START = ("gerencia",)
# as do dia a dia, que vão sempre; as outras, pela procurar_ferramenta
READ_TOOLS = ("cronologia_agora", "cronologia_agenda", "resolvia_tarefas", "economia_lista", "economia_preco", "economia_promocoes", "memoria_buscar",
      "memoria_ler_bloco", "inventario_buscar_itens", "inventario_ver_item", "odisseia_agora", "odisseia_sugerir", "gerencia_resumo", "gerencia_contas_a_pagar")
CHANGES = ("economia_por_na_lista", "resolvia_criar_tarefa", "resolvia_concluir_tarefa", "cronologia_criar_compromisso", "cronologia_marcar_feito",
        "memoria_acrescentar", "gerencia_lancar")
# nunca pela voz: a saúde e os documentos ditos em voz alta, e o que se faz na tela
NEVER = frozenset(("informacoes_medicas", "medidas", "anotar_medida", "documentos", "guardar_documento", "opcoes", "mudar_opcoes", "fazer_backup",
                   "cotas", "indicadores", "ler_arquivo", "anexos", "tirar_fotos", F.ASK))
LISTEN = " Responda em uma ou duas frases, para ouvir."
# quem estiver perto da caixa ouve (como nas Caixas de som, que nunca dizem o nome)
MEDICINE = " Não diga o nome de um remédio, a não ser que perguntem por ele."
DESCRIPTION_MAX = 320
RESPONSE_MAX = 6000
FIND_MAX = 5

DO_SEARCH = {"nome": "procurar_ferramenta", "titulo": "Procurar outra ferramenta", "grava": False, "apaga": False, "anota": False,
            "descricao": "Quando nenhuma das outras ferramentas serve, procura nos módulos ({apps}) a que responde o pedido. Devolve o nome e os "
                         "argumentos dela, para usar com correria_usar_ferramenta.",
            "entrada": {"type": "object", "properties": {"assunto": {"type": "string", "description": "O pedido em poucas palavras, como «prêmio da semana»."}}, "required": ["assunto"]}}
USE = {"nome": "usar_ferramenta", "titulo": "Usar a ferramenta achada", "grava": False, "apaga": False, "anota": False,
        "descricao": "Usa uma ferramenta que a correria_procurar_ferramenta achou.",
        "entrada": {"type": "object", "properties": {"ferramenta": {"type": "string", "description": "O nome dela."},
                                                      "argumentos": {"type": "string", "description": "Os argumentos dela, em JSON."}}, "required": ["ferramenta"]}}


def is_short(t, ceiling=DESCRIPTION_MAX):
    """A descrição até o fim da frase que cabe no teto."""
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    if len(t) <= ceiling:
        return t
    i = max(t.rfind(p, 0, ceiling) for p in (". ", "; ", ": "))
    return (t[:i] if i > ceiling // 3 else t[:ceiling].rsplit(" ", 1)[0]).rstrip(" ,;:.") + "."


def schema(e):
    """A entrada só com o que o conversor do Home Assistant lê: um campo que ele não conhece faz a lista toda falhar."""
    e = e if isinstance(e, dict) else {}
    kind = e.get("type")
    kind = next((t for t in kind if t != "null"), "string") if isinstance(kind, list) else kind if isinstance(kind, str) else ("object" if "properties" in e else "string")
    out = {"type": kind}
    if e.get("description"):
        out["description"] = is_short(e["description"], 160)
    if kind == "object":
        fields = e.get("properties") if isinstance(e.get("properties"), dict) else {}
        out["properties"] = {k: schema(v) for k, v in fields.items()}
        missing = [k for k in e.get("required") or [] if k in fields]
        if missing:
            out["required"] = missing
    elif kind == "array":
        out["items"] = schema(e.get("items"))
    elif isinstance(e.get("enum"), list) and kind == "string":
        out["enum"] = [str(x) for x in e["enum"] if x is not None]
    return out


def request(body):
    """(perguntou, o login de quem falou). O login só vem do celular ou do navegador; da caixa de voz, vazio."""
    try:
        d = json.loads(body or b"null")
        return d.get("method") == "tools/call", str(((d.get("params") or {}).get("_meta") or {}).get(USER) or "")
    except (ValueError, AttributeError):
        return False, ""


def _words(t):
    return [p[:6] for p in re.findall(r"[a-z0-9]{3,}", C.fold(str(t or "")))]


class Tools:
    """As ferramentas que a voz vê, no feitio do ferramentas.Ferramentas (o mcp.Servidor usa um ou outro)."""

    def __init__(self, tool_def, config, note_down=None, has_read=None):
        self.tool_def, self.config = tool_def, config  # config -> {voz_muda, voz_fora}
        self.note_down, self.has_read = note_down, has_read    # as da usar_ferramenta: note_down(quem, f, args, texto, erro) e leu(quem, f)

    def _can(self):
        c = self.config()
        outside, change = set(c["voz_fora"]), c["voz_muda"]
        return [f for f in self.tool_def.every_one() if f["app"]["app"] in APPS and f["app"]["app"] not in outside and f["nome"] not in NEVER and not f["apaga"]
                and (not f.get("anexo") or f.get("anexo_opcional")) and (change or not mcp.change(f))]

    def _splits(self):
        every_one = self._can()
        order = {i: n for n, i in enumerate(READ_TOOLS + CHANGES)}
        day = sorted((f for f in every_one if f["id"] in order), key=lambda f: order[f["id"]])
        return every_one, day, [f for f in every_one if f["id"] not in order]

    def every_one(self):
        _, day, rest = self._splits()
        out = [dict(f, descricao=is_short(f["descricao"]) + (MEDICINE if f["app"]["app"] == "cronologia" else "") + LISTEN, entrada=schema(f["entrada"])) for f in day]
        if rest:
            apps = ", ".join(dict.fromkeys(f["app"]["nome"] for f in rest))
            change = any(mcp.change(f) for f in rest)
            out += [dict(f, id=f"{F.OWN['app']}_{f['nome']}", app=F.OWN, descricao=f["descricao"].replace("{apps}", apps), age=change and f is USE) for f in (DO_SEARCH, USE)]
        return out

    def find(self, fid, item_list=None):
        return next((f for f in self.every_one() if f["id"] == fid), None) or next((f for f in self._can() if f["id"] == fid), None)

    def is_muted(self, fid):
        return self.tool_def.is_muted(fid)

    def instructions(self):
        return self.tool_def.instructions(set())

    def search_for(self, subject):
        wants = _words(subject)
        if not wants:
            return "Diga o assunto em poucas palavras.", True
        _, _, rest = self._splits()
        point_list = []
        for f in rest:
            name, text = _words(f"{f['nome'].replace('_', ' ')} {f['titulo']}"), _words(f"{f['app']['nome']} {f['app'].get('assunto') or ''} {f['descricao']}")
            n = sum(3 * (p in name) + (p in text) for p in wants)
            if n:
                point_list.append((-n, len(point_list), f))
        if not point_list:
            return "Nenhuma ferramenta serve para isso. Diga que não dá para responder pela voz.", False
        return "\n".join(f"- {f['id']}: {is_short(f['descricao'])} Argumentos: {json.dumps(schema(f['entrada']), ensure_ascii=False)}" for _, _, f in sorted(point_list)[:FIND_MAX]), False

    def use(self, f, arguments, person, client):
        args = arguments or {}
        if f["app"] is F.OWN and f["nome"] == DO_SEARCH["nome"]:
            return self.search_for(args.get("assunto"))
        if f["app"] is F.OWN and f["nome"] == USE["nome"]:
            return self._use_another(str(args.get("ferramenta") or ""), args.get("argumentos"), person, client)
        return self._cut(*self.tool_def.use(f, args, person, client))

    def _use_another(self, fid, args, person, client):
        if isinstance(args, str):  # em JSON: um objeto sem os campos escritos não passa pelo Home Assistant
            try:
                args = json.loads(args.strip() or "{}")
            except ValueError:
                return "Não li os argumentos: mande um objeto em JSON.", True
        g = next((x for x in self._can() if x["id"] == fid), None)
        if not g:
            return "Não conheço essa ferramenta. Procure com correria_procurar_ferramenta e use o nome como veio.", True
        args, bad, notices = F.check(g, args if isinstance(args, dict) else {}, mcp.change(g))
        if bad:
            return f"Não fiz: {'; '.join(bad[:8])}.", True
        text, error = self._cut(*self.tool_def.use(g, args, person, client))
        who = {"id": CON, "pessoa": person or {}, "cliente": client}
        if mcp.change(g):
            if self.note_down:
                self.note_down(who, g, args, text, error)
        elif self.has_read and not error:
            self.has_read(who, g)
        return (f"Atenção: {'; '.join(notices[:8])}.\n\n{text}" if notices and not error else text), error

    @staticmethod
    def _cut(text, error):
        t = str(text or "")
        return (t if len(t) <= RESPONSE_MAX else t[:RESPONSE_MAX].rsplit("\n", 1)[0] + "\n(há mais: diga que a lista inteira está no módulo)"), error


class Connection:
    """O aviso ao Supervisor de que este app tem um servidor MCP, a chave dele e quando a voz perguntou pela última vez. O arquivo fica fora do
    backup."""

    def __init__(self, file, supervisor, token, port, log=print, now=time.time, host=socket.gethostname):
        self.file, self.supervisor, self.token, self.port, self.log, self.now, self.host = file, supervisor, token, port, log, now, host
        self.lock, self.asking, self.d, self.error = threading.RLock(), threading.Lock(), None, ""
        self.notified = False  # nesta vez que o app abriu (o endereço de dentro pode ter mudado)

    def data(self):
        with self.lock:
            if self.d is None:
                try:
                    with open(self.file, encoding="utf-8") as f:
                        d = json.load(f)
                except (OSError, ValueError):
                    d = {}
                self.d = d if isinstance(d, dict) else {}
            return self.d

    def _store(self):
        try:
            notebook.write_owner_only(self.file, json.dumps(self.d))
        except OSError as e:
            self.log("Voz do Home Assistant: não consegui guardar a ligação:", e)

    def _ask_for(self, method, full_path, body=None):
        req = urllib.request.Request(self.supervisor + full_path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def announce(self):
        """Diz ao Home Assistant onde a voz pergunta. O mesmo aviso, de novo, não faz nada lá; com a chave nova, ele troca a dele."""
        if not self.token:
            return False
        with self.asking:
            with self.lock:
                d = self.data()
                if not d.get("chave"):
                    d["chave"] = secrets.token_urlsafe(32)
                    self._store()
                key = d["chave"]
            try:
                r = self._ask_for("POST", "/discovery", {"service": SERVICE, "config": {"url": f"http://{self.host()}:{self.port}{PATH}", "token": key}})
                uuid = str((r.get("data") or {}).get("uuid") or "")
                if not uuid:
                    raise ValueError("sem o número do aviso")
            except (urllib.error.URLError, OSError, ValueError, AttributeError) as e:
                self.error = "Não consegui avisar o Home Assistant. Tento de novo em 1 minuto."
                self.log("Voz do Home Assistant: o Supervisor não aceitou o aviso:", e)
                return False
            with self.lock:
                self.error, self.notified = "", True
                if d.get("uuid") != uuid:
                    d["uuid"] = uuid
                    self._store()
            return True

    def take_out(self):
        """Desligou: o Home Assistant tira a ligação dele, e a chave de antes não vale mais."""
        with self.asking:
            if not self.data():
                return
            uuid = self.data().get("uuid")
            with self.lock:
                self.notified = False
                self.d, self.error = {}, ""
                self._store()
            if uuid and self.token:
                try:
                    self._ask_for("DELETE", f"/discovery/{uuid}")
                except (urllib.error.URLError, OSError, ValueError) as e:
                    self.log("Voz do Home Assistant: não consegui tirar o aviso:", e)

    def checks(self, header):
        key = self.data().get("chave") or ""
        given = str(header or "")
        return bool(key) and given.startswith("Bearer ") and hmac.compare_digest(given[7:].strip().encode(), key.encode())

    def saw(self, asked_question=False):
        """O Home Assistant chamou. Grava só a pergunta, ou a primeira vez no dia."""
        now = self.now()
        with self.lock:
            d = self.data()
            new_item = asked_question or now - (d.get("vista") or 0) > 1800
            d["vista"] = now
            if asked_question:
                d["pergunta"] = now
            if new_item:
                self._store()

    def public_item(self):
        d, iso = self.data(), lambda t: datetime.fromtimestamp(t).isoformat(timespec="seconds") if t else ""
        sight = d.get("vista") or 0
        return {"ligada": bool(sight), "caiu": bool(sight) and self.now() - sight > NO_VIEW_SEC, "pergunta": iso(d.get("pergunta")), "erro": self.error}


def version_fits(v):
    """A versão do Home Assistant aceita o aviso com a chave; sem saber a versão, sim."""
    n = [int(x) for x in re.findall(r"\d+", str(v or ""))[:2]]
    return len(n) < 2 or tuple(n) >= HA_MIN

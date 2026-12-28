"""O último saiu de casa → o celular diz o que ficou ligado
ou aberto, e um toque apaga as luzes. Só avisa: nada apaga sozinho.

Quando a casa ficou vazia (o server.py chama a volta de minuto em minuto, só com o aviso ligado):
- vale o que se viu: alguém estava em casa e, depois, ninguém. O que já estava vazio quando o CorrerIA abriu não avisa;
- o aviso espera 5 minutos: quem voltou antes não recebe nada, e um pulo da localização também não;
- a pessoa sem notícia (o Home Assistant reiniciando, o celular sem sinal) deixa a dúvida, e na dúvida não avisa: a conta dos 5
  minutos recomeça. Quem não tem localização nenhuma no Home Assistant não conta, e a tela diz quem é;
- uma saída, um aviso. Quem voltou por menos de 5 minutos e deixou tudo igual não recebe de novo.

Com janela aberta e a casa vazia, a chuva também avisa: na hora de sair ou depois, uma vez por saída.

O botão Apagar luzes segue o do aprovar.py: um segredo por celular, que só vale com o login da pessoa daquele celular, uma vez, por 12 horas. Apaga
só as luzes daquele aviso, e nada se alguém já voltou. O arquivo, fora do backup, guarda o aviso aberto: o botão continua valendo depois de o
CorrerIA reiniciar."""
import json
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from integrations import avisos
from ai import central as C
from integrations import casa
from integrations.casa import dobrar
from board import settings
from board import house

TIPOS = ("luzes", "ar", "aberturas", "tv", "chuva")
EM_PALAVRAS = {"luzes": "as luzes", "ar": "o ar e o ventilador", "aberturas": "as portas e janelas", "tv": "a TV e o som", "chuva": "a chuva com janela aberta"}
ESPERA_SEG = 5 * 60
VOLTA_SEG = 5 * 60
TENTA_SEG = 30 * 60   # o aviso que o Home Assistant não aceitou tenta de novo por meia hora
CHUVA_SEG = 30 * 60   # com a casa vazia e uma janela aberta, de quanto em quanto olha a previsão
CHUVA_HORAS = 12
VALE_SEG = 12 * 3600
MAX_NOMES = 3         # de cada tipo; com mais, a conta: «5 luzes acesas»
TAG, CANAL, TITULO = "correria-saiu", "Saiu e esqueceu ligado", "🏠 Todos saíram"
ACAO = re.compile(r"CORRERIA_APAGAR_([0-9a-f]{32})")
SEGREDO = re.compile(r"[0-9a-f]{32}")
# cada pessoa: o nome, onde está e quantos rastreadores tem (POST /api/template: uma resposta de poucas linhas por minuto)
GENTE = ("{% set o = namespace(l=[]) %}{% for p in states.person %}{% set o.l = o.l + [[p.name, p.state, "
         "(p.attributes.device_trackers or []) | length]] %}{% endfor %}{{ o.l | tojson }}")
SEM_NOTICIA = ("unknown", "unavailable", "", "none", None)
TOCANDO = ("playing", "buffering")
CHOVE = ("rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail")


def dos_estados(estados):
    """O mesmo do GENTE, tirado dos estados: o site próprio não responde a modelos."""
    e = [(s, s.get("attributes") or {}) for s in estados if str(s.get("entity_id") or "").startswith("person.")]
    return [[a.get("friendly_name") or s["entity_id"], s.get("state"), len(a.get("device_trackers") or [])] for s, a in e]


def quem(resposta):
    """{em, fora, mudas (sem notícia agora), sem (sem localização nenhuma)}: os nomes; None se a resposta não serve."""
    try:
        v = json.loads(resposta) if isinstance(resposta, str) else resposta
        out = {"em": [], "fora": [], "mudas": [], "sem": []}
        for nome, onde, quantos in v:
            out["em" if onde == "home" else "sem" if not quantos else "mudas" if onde in SEM_NOTICIA else "fora"].append(str(nome))
        return out
    except (ValueError, TypeError):
        return None


def tem_gente(q):
    """Tem alguém em casa? True, False ou None (não dá para saber)."""
    return None if q is None else True if q["em"] else None if q["mudas"] or not q["fora"] else False


# ---- o que ficou ligado ou aberto

def coisas(estados, conta, fora=()):
    """[{id, tipo, nome, como, dc}] do que está ligado ou aberto agora, dos tipos que contam, sem o que ficou de fora."""
    out, dc = [], lambda s: str((s.get("attributes") or {}).get("device_class") or "")  # noqa: E731
    por = lambda tipo, s, como: out.append({"id": s["entity_id"], "tipo": tipo, "nome": settings._nome_de(s), "como": como, "dc": dc(s)})  # noqa: E731
    dom = lambda s: str(s.get("entity_id") or "").split(".")[0]  # noqa: E731
    if "luzes" in conta:
        for s in house.luzes_de(estados):
            if s.get("state") == "on":
                por("luzes", s, "acesa")
    if "ar" in conta:
        for s in estados:
            if dom(s) == "climate" and s.get("state") not in ("off", *SEM_NOTICIA) or dom(s) == "fan" and s.get("state") == "on":
                por("ar", s, "ligado")
    if "aberturas" in conta:
        for s, como in house.aberturas_de(estados)[1]:
            por("aberturas", s, como)
    if "tv" in conta:
        for s in estados:
            if dom(s) == "media_player" and (s.get("state") in TOCANDO or dc(s) == "tv" and s.get("state") in ("on", "paused")):
                por("tv", s, "ligada")
    ordem = lambda x: (TIPOS.index(x["tipo"]), dobrar(x["nome"]))  # noqa: E731
    return sorted((x for x in out if x["id"] not in fora), key=ordem)


def molham(itens):
    """As janelas e portas por onde a chuva entra: a garagem, o portão e a fechadura destrancada, não."""
    return [x for x in itens if x["tipo"] == "aberturas" and x["dc"] in ("window", "door", "opening") and x["como"] != "destrancada"]


def chuva(estados, horas, dias, agora):
    """«Está chovendo», «Vai chover às 15h» (nas próximas 12 horas), «Vai chover hoje» (sem a previsão por hora) ou ""."""
    s = house.tempo_de(estados)
    if not s:
        return ""
    if s.get("state") in CHOVE:
        return "Está chovendo"

    def molha(d):
        p = casa._num(d.get("precipitation_probability"))
        return p >= 50 if p is not None else d.get("condition") in CHOVE

    def quando(d):
        try:
            t = datetime.fromisoformat(str(d.get("datetime") or "").replace("Z", "+00:00"))
            return t.astimezone().replace(tzinfo=None) if t.tzinfo else t
        except ValueError:
            return None
    com_hora = [(t, d) for d in horas if isinstance(d, dict) and (t := quando(d))]
    for t, d in sorted(com_hora, key=lambda x: x[0]):
        if agora - timedelta(hours=1) < t <= agora + timedelta(hours=CHUVA_HORAS) and molha(d):
            return "Vai chover " + ("daqui a pouco" if t <= agora else {0: "à meia-noite", 1: "à 1h"}.get(t.hour, f"às {t.hour}h"))
    hoje = next((d for d in dias if isinstance(d, dict) and (t := quando(d)) and t.date() == agora.date()), None)
    return "Vai chover hoje" if not com_hora and hoje and molha(hoje) else ""


# ---- em palavras

GENERO = {**dict.fromkeys(("luz", "lampada", "luminaria", "arandela", "fita", "janela", "porta", "garagem", "tv", "televisao", "caixa", "fechadura", "portinhola"), "a"),
          **dict.fromkeys(("ar", "abajur", "lustre", "spot", "led", "pendente", "refletor", "holofote", "letreiro", "split", "climatizador", "ventilador", "aquecedor",
                           "exaustor", "portao", "som", "radio", "basculante", "vitro"), "o")}
NOME = {"luzes": ("a", "luz"), "ar": ("o", "ar"), "tv": ("o", "som"), "aberturas": ("a", "porta")}
NOME_DC = {"window": ("a", "janela"), "garage_door": ("a", "garagem"), "garage": ("a", "garagem"), "gate": ("o", "portão"), "tv": ("a", "TV")}
MUITOS = {"luzes": "luzes acesas", "ar": "aparelhos de ar ligados", "aberturas": "portas e janelas abertas", "tv": "aparelhos de TV e som ligados"}


def frase(x):
    """«a luz da sala acesa», «os spots da cozinha acesos», «a janela Sala aberta» (o nome que não diz o que é leva o tipo)."""
    nome = " ".join(x["nome"].split())
    palavra = nome.split(" ", 1)[0]
    w, plural = dobrar(palavra), False
    if w not in GENERO:
        um = next((c for c in (w[:-1], w[:-2]) if w.endswith("s") and c in GENERO), None)
        w, plural = um or w, bool(um)
    if w in GENERO:
        g = GENERO[w]
        nome = nome if palavra.isupper() and len(palavra) > 1 else nome[0].lower() + nome[1:]
    else:
        g, que = ("o", "ventilador") if x["id"].startswith("fan.") else NOME_DC.get(x["dc"]) or NOME[x["tipo"]]
        nome = f"{que} {nome}"
    s = "s" if plural else ""
    return f"{g}{s} {nome} {x['como'][:-1]}{g}{s}"


def ficou(itens, verbo="Ficou"):
    """«Ficou o ar do quarto ligado e a janela da sala aberta.», ou "" sem nada."""
    partes = []
    for tipo in TIPOS:
        do_tipo = [x for x in itens if x["tipo"] == tipo]
        partes += [f"{len(do_tipo)} {MUITOS[tipo]}"] if len(do_tipo) > MAX_NOMES else [frase(x) for x in do_tipo]
    if not partes:
        return ""
    if re.match(r"\d|[ao]s ", partes[0]):
        verbo = {"Ficou": "Ficaram"}.get(verbo, verbo + "m")
    return f"{verbo} {', '.join(partes[:-1]) + ' e ' if len(partes) > 1 else ''}{partes[-1]}."


def teste(itens):
    """O que o Testar no meu celular diz: o aviso de agora, com o que conta."""
    return "Teste: se todos saíssem agora, " + (ficou(itens, "ficaria") or "nada ficaria ligado nem aberto.")


def corpo(titulo, mensagem, url=None, segredo=None):
    c = avisos.corpo(titulo, mensagem, TAG, url, grupo=TAG, canal=CANAL)
    c["data"].update(importance="high", priority="high", ttl=0)  # chega com o celular parado no bolso
    if segredo:
        c["data"]["actions"] = [{"action": f"CORRERIA_APAGAR_{segredo}", "title": "Apagar luzes"}]
    return c


class Saida:
    """O que vem do server.py: opcoes -> a configuração; gente -> a resposta do GENTE; estados -> /api/states; previsao(estados)
    -> (as horas, os dias); pessoas -> [{id, nome, usuario, celulares}]; mandar(celular, corpo) -> o Home Assistant aceitou?;
    apagar([luzes]); ouvir(pronto, chegou, segue) (ws_ha.ouvir); url -> a tela que o toque abre."""

    def __init__(self, arq, *, opcoes, gente, estados, previsao, pessoas, mandar, apagar, ouvir, url, log=print,
                 relogio=time.monotonic, agora=datetime.now, dormir=time.sleep):
        self.arq, self.opcoes, self.gente, self.estados, self.previsao, self.pessoas = arq, opcoes, gente, estados, previsao, pessoas
        self.mandar, self.apagar, self.ouvir, self.url, self.log = mandar, apagar, ouvir, url, log
        self.relogio, self.agora, self.dormir = relogio, agora, dormir
        self.passo, self.trava = threading.Lock(), threading.RLock()  # uma volta por vez; o aviso aberto
        self.visto, self.desde, self.armado, self.olhou = None, 0.0, False, 0.0
        self.d, self.calado = None, False
        self.linha, self.pronto = None, threading.Event()

    # ---- o arquivo: {saida, chuva, avisado: [ids], aviso: {ate, luzes, celulares: {celular: {login: nome}}, segredos: {segredo: celular}}}

    def dados(self):
        with self.trava:
            if self.d is None:
                self.d = self._valido(C._ler_json(self.arq))
            return self.d

    @staticmethod
    def _valido(d):
        """Só com o que vale: o arquivo pode ter estragado, e dele saem os celulares e as luzes."""
        textos = lambda v: [x for x in v if isinstance(x, str)] if isinstance(v, list) else []  # noqa: E731
        dic = lambda v: v if isinstance(v, dict) else {}  # noqa: E731
        a = dic(d.get("aviso"))
        cels = {c: {str(u): str(n) for u, n in dic(v).items()} for c, v in dic(a.get("celulares")).items() if avisos.CELULAR_RE.match(c)}
        aviso = {"ate": a["ate"], "luzes": [x for x in textos(a.get("luzes")) if x.startswith("light.")], "celulares": cels,
                 "segredos": {s: c for s, c in dic(a.get("segredos")).items() if SEGREDO.fullmatch(s) and c in cels}} if isinstance(a.get("ate"), (int, float)) else None
        return {"saida": d.get("saida") is True, "chuva": d.get("chuva") is True, "avisado": textos(d.get("avisado")), "aviso": aviso}

    def _mudar(self, **v):
        with self.trava:
            novo = {**self.dados(), **v}
            if novo != self.d:
                self.d = novo
                try:
                    C._gravar_json(self.arq, novo)
                except OSError as e:
                    self.log("Saiu e esqueceu ligado: não consegui guardar:", e)

    # ---- de minuto em minuto

    def volta(self, espera=False):
        """espera: a chave mudou agora, e desligada não há próximo minuto."""
        if self.passo.acquire(blocking=espera):  # a volta de antes ainda espera o Home Assistant: fica para o próximo minuto
            try:
                self._volta(self.opcoes())
            except Exception as e:  # noqa: BLE001
                self.log("Saiu e esqueceu ligado:", repr(e))
            finally:
                self.passo.release()

    def quem(self):
        """Quem está em casa agora; sem o Home Assistant, None (uma linha no registro, até ele voltar)."""
        try:
            q, erro = quem(self.gente()), "a resposta mudou de formato"
        except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciando)
            q, erro = None, e
        if q is None and not self.calado:
            self.log("Saiu e esqueceu ligado: não consegui ver quem está em casa:", erro)
        self.calado = q is None
        return q

    def _volta(self, c):
        if not c["saiu_aviso"]:
            self.visto, self.armado = None, False
            return self._acabou()
        aviso = self.dados()["aviso"]
        if aviso and self.agora().timestamp() >= aviso["ate"]:
            self._tirar()
        elif aviso and aviso["segredos"]:
            self._ouvindo(0)
        tem, agora = tem_gente(self.quem()), self.relogio()
        if tem is not self.visto:
            self.visto, self.desde = tem, agora
        passou = agora - self.desde
        if tem:
            self.armado = True
            if passou >= VOLTA_SEG:
                self._acabou()
        elif tem is False and self.armado:
            if passou >= ESPERA_SEG and (self._saiu_ou_nao(c) or passou >= TENTA_SEG):
                self.armado, self.olhou = False, agora
        elif tem is False and self.dados()["saida"] and not self.dados()["chuva"] and "chuva" in c["saiu_conta"] and agora - self.olhou >= CHUVA_SEG:
            self.olhou = agora
            self._saiu(c, depois=True)
        return None

    def _saiu_ou_nao(self, c):
        try:
            return self._saiu(c)
        except Exception as e:  # noqa: BLE001 (o Home Assistant caiu no meio)
            self.log("Saiu e esqueceu ligado: o aviso não saiu:", repr(e))
            return False

    def _saiu(self, c, depois=False):
        """O aviso da saída ou, depois dela, o da chuva que a previsão não dizia. False quando fica para o próximo minuto."""
        estados = self.estados()
        itens = coisas(estados, c["saiu_conta"], c["saiu_fora"])
        abertas = molham(coisas(estados, ("aberturas",), c["saiu_fora"])) if "chuva" in c["saiu_conta"] else []
        chove = chuva(estados, *self.previsao(estados), self.agora()) if abertas else ""
        if chove:
            itens = sorted(itens + [x for x in abertas if x not in itens], key=lambda x: TIPOS.index(x["tipo"]))
        elif depois:
            return True
        ids, antes = [x["id"] for x in itens], self.dados()
        if not ids:
            self._tirar()  # quem voltou por um instante apagou tudo
        if not depois and set(ids) <= set(antes["avisado"]) and (not chove or antes["chuva"]):  # nada ligado, ou a volta rápida que deixou tudo igual
            self._mudar(saida=True)
            return True
        foi = self._avisar(c, itens, f"🌧️ {chove}" if depois else TITULO, f"A casa está vazia. {ficou(itens)}" if depois else ficou(itens) + (f" {chove}." if chove else ""))
        if foi:
            self._mudar(saida=True, chuva=antes["chuva"] or bool(chove), avisado=ids)
        return foi

    def _avisar(self, c, itens, titulo, texto):
        """Manda a cada celular de quem recebe, cada um com o botão dele. True quando algum recebeu ou não há a quem mandar."""
        donos = {}  # um celular ligado a duas pessoas recebe um aviso só, e vale o login de qualquer uma das duas
        for p in self.pessoas():
            if p["id"] in c["saiu_para"]:
                for cel in p["celulares"]:
                    donos.setdefault(cel, {}).update({p["usuario"]: p["nome"]} if p["usuario"] else {})
        if not donos:
            return True
        antes = self.dados()["aviso"]
        foram = self._mandar({"ate": self.agora().timestamp() + VALE_SEG, "luzes": [x["id"] for x in itens if x["tipo"] == "luzes"], "celulares": donos}, titulo, texto)
        if not foram:
            self._mudar(aviso=antes)
        return bool(foram)

    def _mandar(self, a, titulo, texto, botao=True):
        """O aviso, igual em todos os celulares dele, cada um com um segredo novo; sem luz para apagar, sem o botão. Quantos foram."""
        segs = {cel: secrets.token_hex(16) for cel, logins in a["celulares"].items() if botao and a["luzes"] and logins}
        self._mudar(aviso={**a, "segredos": {s: cel for cel, s in segs.items()}})
        if segs:
            self._ouvindo()
        return sum(bool(self.mandar(cel, corpo(titulo, texto, self.url(), segs.get(cel)))) for cel in a["celulares"])

    def _tirar(self):
        """O aviso sai dos celulares, e o botão dele não vale mais."""
        aviso = self.dados()["aviso"]
        if aviso:
            self._mudar(aviso=None)
            for cel in aviso["celulares"]:
                self.mandar(cel, {"message": "clear_notification", "data": {"tag": TAG}})

    def _acabou(self):
        """Alguém voltou para ficar, ou a chave foi desligada: a próxima saída é outra."""
        self._tirar()
        self._mudar(saida=False, chuva=False, avisado=[])

    # ---- o botão Apagar luzes

    def _aberto(self):
        """O aviso com um botão que ainda vale, ou None."""
        a = self.dados()["aviso"]
        return a if a and a["segredos"] and self.agora().timestamp() < a["ate"] else None

    def _ouvindo(self, limite=8):
        """A escuta de pé antes de o aviso sair: sem ela, o toque se perderia."""
        with self.trava:
            if not self.linha or not self.linha.is_alive():
                self.linha = threading.Thread(target=self._laco, daemon=True)
                self.linha.start()
        return self.pronto.wait(limite)

    def _laco(self):
        calado = False
        while True:
            try:
                self.ouvir(self.pronto.set, self.responder, lambda: bool(self._aberto()))
                calado = False
            except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciou: liga de novo)
                if not calado:
                    self.log("Saiu e esqueceu ligado: a conexão com o Home Assistant caiu:", repr(e))
                calado = True
                self.dormir(5)
            self.pronto.clear()
            with self.trava:
                if not self._aberto():
                    self.linha = None
                    return

    def responder(self, evento):
        """Um toque num botão de aviso (o evento do Home Assistant). True quando ele valeu; qualquer outro não faz nada."""
        dados, contexto = (evento.get(k) if isinstance(evento.get(k), dict) else {} for k in ("data", "context"))
        acao = ACAO.fullmatch(str(dados.get("action") or ""))
        if not acao:
            return False
        with self.trava:
            a = self._aberto()
            cel = a["segredos"].get(acao[1]) if a else None
            if not cel:
                return False
            nome = a["celulares"][cel].get(str(contexto.get("user_id") or ""))
            if nome is None:
                self.log("Saiu e esqueceu ligado: o toque veio de outro login do Home Assistant e não vale.")
                return False
            self._mudar(aviso={**a, "segredos": {}})  # daqui em diante, nenhum outro toque deste aviso vale
        threading.Thread(target=self._apagar, args=(a, nome), daemon=True).start()  # quem ouve o Home Assistant segue ouvindo
        return True

    def _apagar(self, a, nome):
        """Apaga as luzes do aviso, confere e conta nos celulares como ficou; o que não deu certo volta com o botão."""
        em = (self.quem() or {"em": []})["em"]
        if em:
            return self._trocar(a, "💡 Não apaguei", f"{em[0]} está em casa.")
        c, hora = self.opcoes(), self.agora().strftime("%H:%M")
        try:
            self.apagar(a["luzes"])
            self.dormir(4)  # a lâmpada leva um instante para dizer que apagou
            itens = coisas(self.estados(), ("luzes", *c["saiu_conta"]), c["saiu_fora"])
        except Exception as e:  # noqa: BLE001
            self.log("Saiu e esqueceu ligado: não consegui apagar as luzes:", repr(e))
            return self._trocar(a, "💡 As luzes não apagaram", "O Home Assistant não respondeu. Tente de novo.", True)
        acesas = [x for x in itens if x["id"] in a["luzes"]]
        if acesas:
            return self._trocar(a, "💡 Nem tudo apagou", ficou(acesas), True)
        self._trocar(a, "💡 Luzes apagadas", " ".join(x for x in (f"{nome} apagou às {hora}.", ficou([x for x in itens if x["tipo"] in c["saiu_conta"]])) if x))
        return None

    def _trocar(self, a, titulo, texto, botao=False):
        """O mesmo aviso, com outro texto, em todos os celulares que receberam."""
        if self.dados()["aviso"]:  # senão, alguém voltou, e ele já saiu dos celulares
            self._mandar(a, titulo, texto, botao)

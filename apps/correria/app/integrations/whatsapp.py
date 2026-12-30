"""WhatsApp Business (a API oficial da Meta, Cloud API): conferir a assinatura do webhook, tirar as mensagens do que a
Meta manda, responder, marcar como lida e conferir o número. Só biblioteca padrão.

Documentação: https://developers.facebook.com/docs/whatsapp/cloud-api
"""
import contextlib
import hashlib
import hmac
import http.client
import json
import re
import urllib.error
import urllib.request

from helpers import messengers
from services import service_errors
from shared import api_versions

GRAPH = "https://graph.facebook.com/{v}"  # a versão vem da tabela (shared/api_versions.py)
SPARE, SHORTEST = 96, 200  # letras: a folga de cada mensagem (um emoji conta como mais de uma) e o menor pedaço
# Como a Meta diz que o texto passou do tamanho; o número, quando ela o escreve, é o que vale
TOO_LONG = re.compile(r"at most (?P<n>\d{2,6}) char|too long|longer than|exceed\w*.{0,60}\b(?:length|characters)|\bmax(?:imum)?\b.{0,60}\b(?:length|characters)", re.I)
MAX_MIDIA = 20 * 1024 * 1024  # foto, PDF ou áudio que a pessoa manda (o WhatsApp deixa documento até 100 MB)


TAMANHO = "O WhatsApp não aceitou o tamanho da mensagem."
NAO_RESPONDEU = "A Meta não respondeu. Espere um pouco e tente de novo."


class ErroWhatsApp(messengers.MessengerError):
    """str(e): a frase para a pessoa. e.tecnico: o que veio da rede ou da Meta, só para o registro do app."""
    def __init__(self, msg, codigo=None, tecnico=""):
        super().__init__(msg, codigo, tecnico)
        self.codigo, self.tecnico = self.code, self.technical


ERROS = service_errors.WHATSAPP  # {código: a frase}, da tabela

# A chave secreta que não é a do app do token. Com ela, a Meta manda as mensagens, mas a assinatura não confere e o CorrerIA não responde; o Conferir
# com a Meta manda o appsecret_proof, que a Meta recusa com esta chave
SEGREDO_ERRADO = "A chave secreta não é a do app do token. Copie de novo na Meta, em Configurações do app › Básico."


def assinatura_ok(segredo, corpo, cabecalho):
    """X-Hub-Signature-256: sha256=<HMAC-SHA256 do corpo, com a chave secreta do aplicativo>."""
    if not segredo or not cabecalho or not str(cabecalho).startswith("sha256="):
        return False
    esperado = hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
    # em bytes: no compare_digest de texto, um cabeçalho com uma letra fora do ASCII dá TypeError
    return hmac.compare_digest(esperado.encode(), str(cabecalho)[7:].strip().lower().encode("utf-8", "replace"))


def mensagens(corpo):
    """As mensagens recebidas no que a Meta mandou: (id do número que recebeu, mensagem, nome no perfil de quem mandou)."""
    if not isinstance(corpo, dict) or corpo.get("object") != "whatsapp_business_account":
        return
    for entrada in corpo.get("entry") or []:
        for mudanca in (entrada or {}).get("changes") or []:
            if (mudanca or {}).get("field") != "messages":
                continue
            v = mudanca.get("value") or {}
            numero_id = str((v.get("metadata") or {}).get("phone_number_id") or "")
            nomes = {str(c.get("wa_id")): ((c.get("profile") or {}).get("name") or "") for c in v.get("contacts") or [] if isinstance(c, dict)}
            for m in v.get("messages") or []:
                if isinstance(m, dict) and m.get("id") and m.get("from"):
                    yield numero_id, m, nomes.get(str(m.get("from")), "")


def encaminhada(m):
    """A pessoa encaminhou esta mensagem de outra conversa."""
    c = m.get("context") if isinstance(m.get("context"), dict) else {}
    return bool(c.get("forwarded") or c.get("frequently_forwarded"))


def falhas(corpo):
    """Os avisos de mensagem que não chegou (statuses com failed): (para quem, texto do erro)."""
    if not isinstance(corpo, dict):
        return
    for entrada in corpo.get("entry") or []:
        for mudanca in (entrada or {}).get("changes") or []:
            for st in ((mudanca or {}).get("value") or {}).get("statuses") or []:
                if isinstance(st, dict) and st.get("status") == "failed":
                    erro = (st.get("errors") or [{}])[0] or {}
                    yield str(st.get("recipient_id") or ""), service_errors.of_whatsapp(erro) or "Não chegou."


def texto_da_mensagem(m):
    """O texto de uma mensagem (texto, botão ou resposta de lista); None se for áudio, foto, figurinha..."""
    t = m.get("type")
    if t == "text":
        return str((m.get("text") or {}).get("body") or "")
    if t == "button":
        return str((m.get("button") or {}).get("text") or "")
    if t == "interactive":
        i = m.get("interactive") or {}
        return str((i.get("button_reply") or i.get("list_reply") or {}).get("title") or "")
    return None


def mudanca_do_botao(m):
    """O código da mudança do Sim ou do Não que a pessoa tocou («sim:1a2b3c»); vazio num texto ou noutro botão."""
    i = m.get("interactive") if isinstance(m.get("interactive"), dict) else {}
    return str((i.get("button_reply") or {}).get("id") or "").partition(":")[2]


def para_whatsapp(texto):
    """O texto das IAs (com **negrito** e títulos) no jeito do WhatsApp (*negrito*, sem títulos nem links em markdown)."""
    t = str(texto or "").replace("\r\n", "\n")
    t = re.sub(r"\*\*(.+?)\*\*", r"*\1*", t)
    t = re.sub(r"__(.+?)__", r"_\1_", t)
    t = re.sub(r"(?m)^#{1,6}\s+(.+)$", r"*\1*", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def partes(texto, limite):
    """Texto longo em pedaços que cabem numa mensagem, quebrando de preferência entre parágrafos."""
    t = str(texto or "").strip()
    out = []
    while len(t) > limite:
        corte = t.rfind("\n\n", 0, limite)
        if corte < limite // 2:
            corte = t.rfind("\n", 0, limite)
        if corte < limite // 2:
            corte = t.rfind(" ", 0, limite)
        if corte < limite // 2:
            corte = limite
        out.append(t[:corte].rstrip())
        t = t[corte:].lstrip()
    if t:
        out.append(t)
    return out


def so_digitos(n):
    return re.sub(r"\D", "", str(n or ""))


def canonico(n):
    """O número para comparar: só dígitos e, no Brasil, sem o 9 do celular (o WhatsApp manda alguns números sem ele)."""
    d = so_digitos(n)
    if d.startswith("55") and len(d) == 13 and d[4] == "9":
        d = d[:4] + d[5:]
    return d


def mesmo_numero(a, b):
    return bool(so_digitos(a)) and canonico(a) == canonico(b)


class WhatsApp:
    """A conta do WhatsApp Business: o ID do número de telefone e o token (de um Usuário do sistema, que não vence)."""

    def __init__(self, numero_id, token, base=GRAPH, timeout=20):
        self.numero_id, self.token, self.base, self.timeout = str(numero_id or ""), str(token or ""), base.rstrip("/"), timeout
        self.smaller = {}  # {o tipo da mensagem: o tamanho que a Meta aceitou, menor que o da tabela}

    def _size(self, kind):
        from data import tables  # aqui dentro: o settings lê o endereço da Meta deste arquivo
        return min(tables.service_limit("whatsapp", kind) - (SPARE if kind == "letras" else 0), self.smaller.get(kind, 10**6))

    def _shrink(self, kind, error, length):
        """A Meta recusou pelo tamanho? Guarda um menor e devolve se dá para mandar de novo."""
        said = TOO_LONG.search(error.tecnico)
        if not said or length <= SHORTEST:
            return False
        number = int(said["n"] or 0)
        self.smaller[kind] = max(SHORTEST, number if SHORTEST <= number < length else length // 2)
        return True

    def _pedir(self, metodo, caminho, corpo=None):
        if not self.numero_id or not self.token:
            raise ErroWhatsApp("Falta configurar o WhatsApp (ID do número e token).")
        req = urllib.request.Request(f"{api_versions.address('meta_graph', self.base)}/{caminho}", method=metodo,
                                     data=json.dumps(corpo).encode() if corpo is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                erro = (json.loads(e.read() or b"{}").get("error") or {})
            except (ValueError, http.client.HTTPException, OSError):
                erro = {}
            codigo = erro.get("code")
            if "appsecret_proof" in str(erro.get("message") or ""):
                raise ErroWhatsApp(SEGREDO_ERRADO, codigo) from None
            grande = TOO_LONG.search(str(erro.get("message") or ""))
            raise ErroWhatsApp(TAMANHO if grande else service_errors.of_whatsapp(erro) or NAO_RESPONDEU, codigo,
                               f"A Meta respondeu {e.code}: {erro.get('message') or 'sem dizer o motivo'}") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            raise ErroWhatsApp(NAO_RESPONDEU, tecnico=f"Não consegui falar com a Meta ({getattr(e, 'reason', e)}).") from None

    def texto(self, para, texto):
        """Manda o texto (em pedaços, se for longo); devolve os ids das mensagens."""
        ids, faltam = [], partes(para_whatsapp(texto), self._size("letras"))
        while faltam:
            p = faltam.pop(0)
            try:
                r = self._pedir("POST", f"{self.numero_id}/messages", {"messaging_product": "whatsapp", "recipient_type": "individual",
                                                                         "to": so_digitos(para), "type": "text", "text": {"preview_url": False, "body": p}})
            except ErroWhatsApp as e:
                if not self._shrink("letras", e, len(p)):
                    raise
                faltam = [x for inteiro in (p, *faltam) for x in partes(inteiro, self._size("letras"))]
                continue
            ids += [m.get("id") for m in r.get("messages") or [] if isinstance(m, dict)]
        return ids

    def botoes(self, para, texto, botoes):
        """O texto com botões de resposta embaixo (até 3, como Sim e Não: [(id, título)]). O corpo de uma mensagem com botões é
        curto: o que passar vai antes, em texto. Devolve os ids das mensagens."""
        pedacos = partes(para_whatsapp(texto), self._size("letras_com_botoes")) or ["?"]
        ids = self.texto(para, "\n\n".join(pedacos[:-1])) if len(pedacos) > 1 else []
        try:
            r = self._pedir("POST", f"{self.numero_id}/messages", {
                "messaging_product": "whatsapp", "recipient_type": "individual", "to": so_digitos(para), "type": "interactive",
                "interactive": {"type": "button", "body": {"text": pedacos[-1]},
                                "action": {"buttons": [{"type": "reply", "reply": {"id": i, "title": t[:20]}} for i, t in botoes[:3]]}}})
        except ErroWhatsApp as e:
            if not self._shrink("letras_com_botoes", e, len(pedacos[-1])):
                raise
            return ids + self.botoes(para, pedacos[-1], botoes)
        return ids + [m.get("id") for m in r.get("messages") or [] if isinstance(m, dict)]

    def lida(self, msg_id, digitando=True):
        """Os dois tracinhos azuis e o "digitando..." enquanto a IA pensa (some com a resposta ou em 25 s)."""
        corpo = {"messaging_product": "whatsapp", "status": "read", "message_id": msg_id}
        if digitando:
            corpo["typing_indicator"] = {"type": "text"}
        return self._pedir("POST", f"{self.numero_id}/messages", corpo)

    def midia(self, media_id):
        """O arquivo que a pessoa mandou (foto, PDF, áudio): a Meta dá um endereço que vale 5 minutos e só abre com o
        token. Devolve (bytes, tipo)."""
        info = self._pedir("GET", str(media_id))
        url, tipo = info.get("url"), str(info.get("mime_type") or "").split(";")[0].strip().lower()
        if not url:
            raise ErroWhatsApp("A Meta não deu o arquivo. Mande de novo, por favor.")
        if int(info.get("file_size") or 0) > MAX_MIDIA:
            raise ErroWhatsApp("O arquivo passa de 20 MB: mande um menor.")
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                dados = r.read(MAX_MIDIA + 1)
                if r.length and len(dados) <= MAX_MIDIA:  # Com um limite, o read não reclama do arquivo que chegou pela metade
                    raise http.client.IncompleteRead(dados, r.length)
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            raise ErroWhatsApp("A Meta não deu o arquivo. Mande de novo, por favor.", tecnico=f"Não consegui baixar o arquivo da Meta ({getattr(e, 'reason', e)}).") from None
        if len(dados) > MAX_MIDIA:
            raise ErroWhatsApp("O arquivo passa de 20 MB: mande um menor.")
        return dados, tipo

    # os nomes que o incoming.py usa, os mesmos do telegram.py
    def send_text(self, to, text):
        return self.texto(to, text)

    def send_buttons(self, to, text, buttons):
        return self.botoes(to, text, buttons)

    def download(self, file):
        return self.midia(file)

    def typing(self, to):
        """O «digitando…» daqui já foi com o lida e dura 25 segundos."""
        return contextlib.nullcontext()

    def conferir(self, segredo=""):
        """O número e o nome que aparecem no WhatsApp (confere o ID e o token). Com a chave secreta, ela também: o appsecret_proof (HMAC-SHA256 do
        token com a chave), que a Meta recusa quando a chave não é a do app do token."""
        prova = f"&appsecret_proof={hmac.new(segredo.encode(), self.token.encode(), hashlib.sha256).hexdigest()}" if segredo else ""
        r = self._pedir("GET", f"{self.numero_id}?fields=display_phone_number,verified_name{prova}")
        return {"numero": r.get("display_phone_number") or "", "nome": r.get("verified_name") or ""}

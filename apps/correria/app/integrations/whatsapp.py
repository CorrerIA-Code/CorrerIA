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
from shared import api_versions, key_domains

GRAPH = "https://graph.facebook.com/{v}"  # a versão vem da tabela (shared/api_versions.py)
SPARE, SHORTEST = 96, 200  # letras: a folga de cada mensagem (um emoji conta como mais de uma) e o menor pedaço
# Como a Meta diz que o texto passou do tamanho; o número, quando ela o escreve, é o que vale
TOO_LONG = re.compile(r"at most (?P<n>\d{2,6}) char|too long|longer than|exceed\w*.{0,60}\b(?:length|characters)|\bmax(?:imum)?\b.{0,60}\b(?:length|characters)", re.I)


DIMENSION = "O WhatsApp não aceitou o tamanho da mensagem."
NO_ANSWER = "A Meta não respondeu. Espere um pouco e tente de novo."


def accepted(field):
    """O tamanho que o WhatsApp aceita (tabela service-limits)."""
    from data import tables  # aqui dentro: o settings lê o endereço da Meta deste arquivo
    return tables.service_limit("whatsapp", field)


class WhatsAppError(messengers.MessengerError):
    """str(e): a frase para a pessoa. e.tecnico: o que veio da rede ou da Meta, só para o registro do app."""
    def __init__(self, msg, code=None, technical=""):
        super().__init__(msg, code, technical)
        self.code, self.technical = self.code, self.technical


ERRORS = service_errors.WHATSAPP  # {código: a frase}, da tabela

# A chave secreta que não é a do app do token. Com ela, a Meta manda as mensagens, mas a assinatura não confere e o CorrerIA não responde; o Conferir
# com a Meta manda o appsecret_proof, que a Meta recusa com esta chave
WRONG_SECRET = "A chave secreta não é a do app do token. Copie de novo na Meta, em Configurações do app › Básico."


def signature_ok(secret, body, header):
    """X-Hub-Signature-256: sha256=<HMAC-SHA256 do corpo, com a chave secreta do aplicativo>."""
    if not secret or not header or not str(header).startswith("sha256="):
        return False
    awaited = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    # em bytes: no compare_digest de texto, um cabeçalho com uma letra fora do ASCII dá TypeError
    return hmac.compare_digest(awaited.encode(), str(header)[7:].strip().lower().encode("utf-8", "replace"))


def messages(body):
    """As mensagens recebidas no que a Meta mandou: (id do número que recebeu, mensagem, nome no perfil de quem mandou)."""
    if not isinstance(body, dict) or body.get("object") != "whatsapp_business_account":
        return
    for input_data in body.get("entry") or []:
        for change_info in (input_data or {}).get("changes") or []:
            if (change_info or {}).get("field") != "messages":
                continue
            v = change_info.get("value") or {}
            number_id = str((v.get("metadata") or {}).get("phone_number_id") or "")
            names = {str(c.get("wa_id")): ((c.get("profile") or {}).get("name") or "") for c in v.get("contacts") or [] if isinstance(c, dict)}
            for m in v.get("messages") or []:
                if isinstance(m, dict) and m.get("id") and m.get("from"):
                    yield number_id, m, names.get(str(m.get("from")), "")


def forwarded(m):
    """A pessoa encaminhou esta mensagem de outra conversa."""
    c = m.get("context") if isinstance(m.get("context"), dict) else {}
    return bool(c.get("forwarded") or c.get("frequently_forwarded"))


def failures(body):
    """Os avisos de mensagem que não chegou (statuses com failed): (para quem, texto do erro)."""
    if not isinstance(body, dict):
        return
    for input_data in body.get("entry") or []:
        for change_info in (input_data or {}).get("changes") or []:
            for st in ((change_info or {}).get("value") or {}).get("statuses") or []:
                if isinstance(st, dict) and st.get("status") == "failed":
                    error = (st.get("errors") or [{}])[0] or {}
                    yield str(st.get("recipient_id") or ""), service_errors.of_whatsapp(error) or "Não chegou."


def message_text(m):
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


def button_change(m):
    """O código da mudança do Sim ou do Não que a pessoa tocou («sim:1a2b3c»); vazio num texto ou noutro botão."""
    i = m.get("interactive") if isinstance(m.get("interactive"), dict) else {}
    return str((i.get("button_reply") or {}).get("id") or "").partition(":")[2]


def to_whatsapp(text):
    """O texto das IAs (com **negrito** e títulos) no jeito do WhatsApp (*negrito*, sem títulos nem links em markdown)."""
    t = str(text or "").replace("\r\n", "\n")
    t = re.sub(r"\*\*(.+?)\*\*", r"*\1*", t)
    t = re.sub(r"__(.+?)__", r"_\1_", t)
    t = re.sub(r"(?m)^#{1,6}\s+(.+)$", r"*\1*", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r"\1 (\2)", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def parts(text, limit):
    """Texto longo em pedaços que cabem numa mensagem, quebrando de preferência entre parágrafos."""
    t = str(text or "").strip()
    out = []
    while len(t) > limit:
        cutoff = t.rfind("\n\n", 0, limit)
        if cutoff < limit // 2:
            cutoff = t.rfind("\n", 0, limit)
        if cutoff < limit // 2:
            cutoff = t.rfind(" ", 0, limit)
        if cutoff < limit // 2:
            cutoff = limit
        out.append(t[:cutoff].rstrip())
        t = t[cutoff:].lstrip()
    if t:
        out.append(t)
    return out


def only_digits(n):
    return re.sub(r"\D", "", str(n or ""))


def canonical(n):
    """O número para comparar: só dígitos e, no Brasil, sem o 9 do celular (o WhatsApp manda alguns números sem ele)."""
    d = only_digits(n)
    if d.startswith("55") and len(d) == 13 and d[4] == "9":
        d = d[:4] + d[5:]
    return d


def same_number(a, b):
    return bool(only_digits(a)) and canonical(a) == canonical(b)


class WhatsApp:
    """A conta do WhatsApp Business: o ID do número de telefone e o token (de um Usuário do sistema, que não vence)."""

    def __init__(self, number_id, token, base=GRAPH, timeout=20):
        self.number_id, self.token, self.base, self.timeout = str(number_id or ""), str(token or ""), base.rstrip("/"), timeout
        self.smaller = {}  # {o tipo da mensagem: o tamanho que a Meta aceitou, menor que o da tabela}

    def _size(self, kind):
        return min(accepted(kind) - (SPARE if kind == "letras" else 0), self.smaller.get(kind, 10**6))

    def _shrink(self, kind, error, length):
        """A Meta recusou pelo tamanho? Guarda um menor e devolve se dá para mandar de novo."""
        said = TOO_LONG.search(error.technical)
        if not said or length <= SHORTEST:
            return False
        number = int(said["n"] or 0)
        self.smaller[kind] = max(SHORTEST, number if SHORTEST <= number < length else length // 2)
        return True

    def _ask_for(self, method, full_path, body=None):
        if not self.number_id or not self.token:
            raise WhatsAppError("Falta configurar o WhatsApp (ID do número e token).")
        req = urllib.request.Request(f"{api_versions.address('meta_graph', self.base)}/{full_path}", method=method,
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        try:
            with key_domains.open_with_key("meta", req, timeout=self.timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                error = (json.loads(e.read() or b"{}").get("error") or {})
            except (ValueError, http.client.HTTPException, OSError):
                error = {}
            code = error.get("code")
            if "appsecret_proof" in str(error.get("message") or ""):
                raise WhatsAppError(WRONG_SECRET, code) from None
            big = TOO_LONG.search(str(error.get("message") or ""))
            raise WhatsAppError(DIMENSION if big else service_errors.of_whatsapp(error) or NO_ANSWER, code,
                               f"A Meta respondeu {e.code}: {error.get('message') or 'sem dizer o motivo'}") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            raise WhatsAppError(NO_ANSWER, technical=f"Não consegui falar com a Meta ({getattr(e, 'reason', e)}).") from None

    def text(self, to, text):
        """Manda o texto (em pedaços, se for longo); devolve os ids das mensagens."""
        ids, still_missing = [], parts(to_whatsapp(text), self._size("letras"))
        while still_missing:
            p = still_missing.pop(0)
            try:
                r = self._ask_for("POST", f"{self.number_id}/messages", {"messaging_product": "whatsapp", "recipient_type": "individual",
                                                                         "to": only_digits(to), "type": "text", "text": {"preview_url": False, "body": p}})
            except WhatsAppError as e:
                if not self._shrink("letras", e, len(p)):
                    raise
                still_missing = [x for integer in (p, *still_missing) for x in parts(integer, self._size("letras"))]
                continue
            ids += [m.get("id") for m in r.get("messages") or [] if isinstance(m, dict)]
        return ids

    def buttons(self, to, text, buttons):
        """O texto com botões de resposta embaixo (como Sim e Não: [(id, título)]; quantos e de que tamanho, a tabela service-limits diz). O corpo de uma mensagem com botões é
        curto: o que passar vai antes, em texto. Devolve os ids das mensagens."""
        chunks = parts(to_whatsapp(text), self._size("letras_com_botoes")) or ["?"]
        ids = self.text(to, "\n\n".join(chunks[:-1])) if len(chunks) > 1 else []
        try:
            r = self._ask_for("POST", f"{self.number_id}/messages", {
                "messaging_product": "whatsapp", "recipient_type": "individual", "to": only_digits(to), "type": "interactive",
                "interactive": {"type": "button", "body": {"text": chunks[-1]},
                                "action": {"buttons": [{"type": "reply", "reply": {"id": i, "title": t[:accepted("letras_do_botao")]}} for i, t in buttons[:accepted("botoes")]]}}})
        except WhatsAppError as e:
            if not self._shrink("letras_com_botoes", e, len(chunks[-1])):
                raise
            return ids + self.buttons(to, chunks[-1], buttons)
        return ids + [m.get("id") for m in r.get("messages") or [] if isinstance(m, dict)]

    def read(self, msg_id, typing=True):
        """Os dois tracinhos azuis e o "digitando..." enquanto a IA pensa (some com a resposta ou em 25 s)."""
        body = {"messaging_product": "whatsapp", "status": "read", "message_id": msg_id}
        if typing:
            body["typing_indicator"] = {"type": "text"}
        return self._ask_for("POST", f"{self.number_id}/messages", body)

    def media(self, media_id):
        """O arquivo que a pessoa mandou (foto, PDF, áudio): a Meta dá um endereço que vale 5 minutos e só abre com o
        token. Devolve (bytes, tipo)."""
        info = self._ask_for("GET", str(media_id))
        url, kind = info.get("url"), str(info.get("mime_type") or "").split(";")[0].strip().lower()
        if not url:
            raise WhatsAppError("A Meta não deu o arquivo. Mande de novo, por favor.")
        mb = accepted("arquivo_mb")
        most, too_big = mb * 1024 * 1024, f"O arquivo passa de {mb} MB: mande um menor."
        if int(info.get("file_size") or 0) > most:
            raise WhatsAppError(too_big)
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}"})
        try:
            with key_domains.open_with_key("meta", req, timeout=60) as r:
                data = r.read(most + 1)
                if r.length and len(data) <= most:  # Com um limite, o read não reclama do arquivo que chegou pela metade
                    raise http.client.IncompleteRead(data, r.length)
        except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
            raise WhatsAppError("A Meta não deu o arquivo. Mande de novo, por favor.", technical=f"Não consegui baixar o arquivo da Meta ({getattr(e, 'reason', e)}).") from None
        if len(data) > most:
            raise WhatsAppError(too_big)
        return data, kind

    # os nomes que o incoming.py usa, os mesmos do telegram.py
    def send_text(self, to, text):
        return self.text(to, text)

    def send_buttons(self, to, text, buttons):
        return self.buttons(to, text, buttons)

    def download(self, file):
        return self.media(file)

    def typing(self, to):
        """O «digitando…» daqui já foi com o lida e dura 25 segundos."""
        return contextlib.nullcontext()

    def check(self, secret=""):
        """O número e o nome que aparecem no WhatsApp (confere o ID e o token). Com a chave secreta, ela também: o appsecret_proof (HMAC-SHA256 do
        token com a chave), que a Meta recusa quando a chave não é a do app do token."""
        proof = f"&appsecret_proof={hmac.new(secret.encode(), self.token.encode(), hashlib.sha256).hexdigest()}" if secret else ""
        r = self._ask_for("GET", f"{self.number_id}?fields=display_phone_number,verified_name{proof}")
        return {"numero": r.get("display_phone_number") or "", "nome": r.get("verified_name") or ""}

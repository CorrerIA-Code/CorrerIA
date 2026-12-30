"""Faturas por e-mail: a escuta do evento imap_content, que a integração IMAP do Home Assistant manda a cada e-mail novo, e as regras de
quem é fatura. O PDF, as senhas e a IA ficam no bill_emails.py. A conexão é a do voice_input.py (WsConnection), que fica aberta e reconecta sozinha."""
import base64
import binascii
import email.utils
import quopri
import re
import threading
import time
import unicodedata
from datetime import datetime

from shared import voice_input
from shared import ws_ha

EVENT = "imap_content"


def _strip_accent(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def pdf_attachment(parts):
    """(chave da parte, nome do arquivo) do primeiro PDF anexado, ou (None, None). partes vem do evento ou do imap.fetch: {"1": {"content_type":
    "application/pdf", "filename": "fatura.pdf"},...}."""
    if not isinstance(parts, dict):
        return None, None
    for key, p in parts.items():
        if not isinstance(p, dict):
            continue
        kind = str(p.get("content_type") or "").lower()
        name = str(p.get("filename") or "")
        if kind == "application/pdf" or name.lower().endswith(".pdf"):
            return str(key), name or "fatura.pdf"
    return None, None


def decode(data, encoding):
    """Os bytes de uma parte do e-mail (o imap.fetch_part devolve como veio no e-mail: base64, de costume)."""
    cte = str(encoding or "").strip().lower()
    data = str(data or "")
    if cte == "base64":
        try:
            return base64.b64decode(re.sub(r"\s+", "", data), validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("O anexo do e-mail veio estragado.") from None
    if cte == "quoted-printable":
        return quopri.decodestring(data.encode("latin-1", "replace"))
    return data.encode("latin-1", "replace")  # 7bit, 8bit, binary


def address(sender):
    """Só o endereço: "Banco Azul <fatura@bancoazul.com.br>" → "fatura@bancoazul.com.br"."""
    m = re.search(r"<([^<>@\s]+@[^<>\s]+)>", str(sender or ""))
    if m:
        return m.group(1).lower()
    m = re.search(r"[^\s<>\"']+@[^\s<>\"']+", str(sender or ""))
    return m.group(0).lower() if m else str(sender or "").strip().lower()


def sender_name(sender):
    """O nome de quem mandou ("Banco Azul <...>" → "Banco Azul"); sem nome, o endereço."""
    t = str(sender or "").strip()
    m = re.match(r'^\s*"?([^"<]+?)"?\s*<', t)
    return m.group(1).strip() if m else address(t)


def clean_sender(text):
    """Um remetente para cadastrar: o endereço, ou a parte depois do @ (ex. bancoazul.com.br), sem espaços."""
    t = address(text) if "<" in str(text or "") else str(text or "").strip().lower()
    t = re.sub(r"\s+", "", t).lstrip("@")
    return t[:80]


# o que no assunto (ou no nome do PDF) diz que é conta: fatura, boleto, recibo, cobrança, nota fiscal e assinatura
WORDS = ("fatura", "boleto", "recibo", "receipt", "invoice", "cobranca", "nota fiscal", "assinatura", "subscription",
            "renovacao", "renewal", "mensalidade")


def home(src, r):
    """O endereço é o remetente r: o endereço inteiro ou o fim dele (bancoazul.com.br, ou um subdomínio)."""
    return bool(r) and (src == r or src.endswith("@" + r) or src.endswith("." + r))


def rule_def(sender, rule_list):
    """A regra do remetente (Sempre é um fixo ou Nunca considerar), ou None; a mais precisa vale (o endereço inteiro
    sobre o domínio)."""
    src = address(sender)
    found = [r for r in rule_list or [] if isinstance(r, dict) and home(src, r.get("de"))]
    return max(found, key=lambda r: len(r["de"]), default=None)


def is_statement(sender, subject, file, senders, rule_list=None):
    """É e-mail de conta? A regra do remetente vale primeiro (Sempre é um fixo: sim; Nunca considerar: não). Com
    remetentes cadastrados, o endereço de quem mandou tem um deles (o endereço inteiro ou o fim, como bancoazul.com.br);
    sem nenhum, uma das PALAVRAS no assunto ou no nome do PDF."""
    rg = rule_def(sender, rule_list)
    if rg:
        return rg.get("acao") == "fixo"
    src = address(sender)
    item_list = [clean_sender(r) for r in senders or [] if str(r or "").strip()]
    if item_list:
        return any(home(src, r) for r in item_list)
    t = _strip_accent(f"{subject} {file}")
    return any(p in t for p in WORDS)


def key(ev):
    """O que identifica um e-mail (o Home Assistant manda o último de novo quando reinicia)."""
    return f"{ev.get('entry_id') or ''}|{ev.get('uid') or ''}|{str(ev.get('subject') or '')[:60]}"


def _key_date(d):
    """A data do e-mail num jeito só (a hora como está escrita, até o segundo, sem o fuso: a data guardada é cortada e
    pode ter ficado sem ele), venha ela em ISO ou no formato do cabeçalho."""
    s = str(d or "").strip()
    if not s:
        return ""
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = email.utils.parsedate_to_datetime(s)
        except (TypeError, ValueError, IndexError):
            return s[:40]
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def content_key(entry, sender, data, subject, file=""):
    """O mesmo e-mail mesmo com outro número: o aviso do Home Assistant e o Procurar faturas agora não numeram igual, e o número muda quando
    um e-mail da pasta é apagado ou movido. Pela conta, o remetente, a data e o assunto (sem a data, o nome do anexo); vazio sem a conta."""
    if not entry:
        return ""
    return "|".join(("c", str(entry), address(sender), _key_date(data) or "a:" + str(file or "")[:80], _strip_accent(subject)[:60]))


class Listener:
    """Fica escutando o evento imap_content no WebSocket do Home Assistant enquanto ligada() disser que sim; cada um vai para
    on_receive(dados do evento), numa linha de execução própria. Caiu, reconecta sozinha (de 5 s até 5 min). conectada diz se está
    escutando agora. Para outro evento: pedido diz o que escutar (None: nada; mudou, conecta de novo), dados(evento) tira o que interessa
    dele, e on_enable roda a cada conexão."""

    def __init__(self, url, token, on_receive, is_enabled, log, waits=60, open_=None, delay=5, name="E-mail", request=None, data=None, on_enable=None):
        self.url, self.token, self.on_receive, self.is_enabled, self.log, self.waits = url, token, on_receive, is_enabled, log, waits
        self.delay, self.name = delay, name
        self.request = request or (lambda: {"type": "subscribe_events", "event_type": EVENT})
        self.data = data or (lambda event: event.get("data") or {})
        self.on_enable = on_enable
        self.open_ = open_ or (lambda: ws_ha.WsConnection(self.url, self.token, timeout=15))
        self.is_connected = False
        self.error = ""
        self._stop = threading.Event()
        self._wakes = threading.Event()
        self._thread = None

    def begin(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop_run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._wakes.set()

    def wake_up(self):
        """Acabou de ligar (ou a tela quer saber agora): conecta sem esperar a próxima volta."""
        self._wakes.set()

    def _wait(self, s):
        self._wakes.wait(s)
        self._wakes.clear()

    def _loop_run(self):
        delay = self.delay
        while not self._stop.is_set():
            if not self._is_on():
                self.is_connected = False
                self._wait(self.waits)
                continue
            try:
                self._listen()
                delay = self.delay
            except Exception as e:  # noqa: BLE001  (caiu: tenta de novo daqui a pouco)
                if str(e) != self.error:
                    self.log(f"{self.name}: sem a conexão com o Home Assistant:", e)
                self.error = str(e)
                self.is_connected = False
                self._wait(delay)
                delay = min(delay * 2, self.delay * 60)

    def _is_on(self):
        try:
            return bool(self.is_enabled())
        except Exception:  # noqa: BLE001
            return False

    def _listen(self):
        request = self.request()
        if not request:
            self._wait(self.waits)
            return
        c = self.open_()
        try:
            c.submit({"id": 1, **request})
            m = c.read(self.waits)
            if not m or m.get("id") != 1 or m.get("type") != "result":
                raise voice_input.ErroVoz("O Home Assistant não respondeu.")
            if not m.get("success"):
                raise voice_input.ErroVoz((m.get("error") or {}).get("message") or "O Home Assistant recusou o pedido.")
            self.is_connected, self.error = True, ""
            if self.on_enable:
                threading.Thread(target=self._receive, args=(None,), daemon=True).start()
            n, seen, ping = 2, time.monotonic(), None
            step = max(0.05, min(self.waits, 15))
            while not self._stop.is_set():
                m = c.read(step)
                now = time.monotonic()
                if m is None:
                    if not self._is_on() or self.request() != request:
                        return
                    # um ping de tempos em tempos: uma conexão que caiu calada aparece aqui
                    if ping is not None and now - ping > step * 2:
                        raise voice_input.ErroVoz("O Home Assistant parou de responder.")
                    if ping is None and now - seen > self.waits:
                        c.submit({"id": n, "type": "ping"})
                        n, ping = n + 1, now
                    continue
                seen, ping = now, None
                if m.get("type") == "event" and m.get("id") == 1:
                    data = self.data(m.get("event") or {})
                    if isinstance(data, dict):
                        threading.Thread(target=self._receive, args=(data,), daemon=True).start()
        finally:
            self.is_connected = False
            c.close()

    def _receive(self, data):
        try:
            self.on_enable() if data is None else self.on_receive(data)
        except Exception as e:  # noqa: BLE001
            self.log(f"{self.name}:", e)

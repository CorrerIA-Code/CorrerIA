"""As faturas por e-mail sem o Home Assistant: o app abre a caixa de entrada (IMAP, só com TLS) com o e-mail e a senha de app que
a pessoa digita na tela, e avisa cada e-mail novo com PDF no mesmo formato do evento imap_content (emails.py).

Só lê: a pasta abre em EXAMINE e as partes vêm com BODY.PEEK, então nada muda na caixa, nem o «não lido». As contas ficam em /data/caixa_email.json
(600), fora do banco e das exportações; a senha nunca volta para a tela, nem vai para o registro ou para um erro."""
import email
import email.header
import email.utils
import imaplib
import json
import re
import secrets
import ssl
import threading
import contextlib

from services import mail_servers

WAITING = 300           # de quanto em quanto tempo olha a caixa (s)
MAX_ACCOUNTS = 5
MAX_BYTES = 30_000_000  # um e-mail maior que isto não é uma fatura
PER_TIME = 200          # os e-mails novos de cada olhada; o resto fica para a seguinte
RETURN = 30             # a pasta que o provedor refez (outro UIDVALIDITY): quantos olha de novo
RE_EMAIL = re.compile(r"[^\s@<>\"]+@([a-z0-9-]+(?:\.[a-z0-9-]+)+)", re.I)
RE_SERVER = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")
RE_PDF = re.compile(rb'"pdf"|\.pdf|"octet-stream"', re.I)


class Err(ValueError):
    """recusada: o provedor não aceitou a senha (só a pessoa resolve). sem_senha: ele não aceita nenhuma."""

    def __init__(self, sentence, refused=False, sem_senha=False):
        super().__init__(sentence)
        self.refused, self.sem_senha = refused, sem_senha


def _text(v):
    """Um campo do cabeçalho em texto (=?UTF-8?…?= aberto)."""
    v = " ".join(str(v or "").split())
    try:
        return str(email.header.make_header(email.header.decode_header(v)))
    except (LookupError, ValueError, email.errors.HeaderParseError):
        return v


def _data(v):
    try:
        return email.utils.parsedate_to_datetime(str(v)).isoformat()
    except (TypeError, ValueError, IndexError):
        return ""


def event(entry, uid, raw):
    """O e-mail no formato do imap_content do Home Assistant; as partes numeradas na ordem do walk."""
    m = email.message_from_bytes(raw)
    parts = {str(i): {"content_type": p.get_content_type(), "filename": _text(p.get_filename())} for i, p in enumerate(m.walk()) if not p.is_multipart()}
    return {"entry_id": entry, "uid": str(uid), "sender": _text(m["From"]), "subject": _text(m["Subject"]), "date": _data(m["Date"]), "parts": parts}


def _takes_password(connection):
    """O servidor diz, antes do login, se aceita uma senha: o que só deixa entrar pela página do provedor traz o LOGINDISABLED."""
    offers = set(getattr(connection, "capabilities", ()))
    return "LOGINDISABLED" not in offers or "AUTH=PLAIN" in offers


def _connect(server):
    return imaplib.IMAP4_SSL(server, mail_servers.port_of(server), ssl_context=ssl.create_default_context(), timeout=25)


class Folder:
    """A caixa de entrada aberta, só para ler. Use com o with."""

    def __init__(self, account, connect):
        serv = account["servidor"]
        try:
            self.c = connect(serv)
        except (OSError, imaplib.IMAP4.error):
            raise Err(f"Não consegui abrir o servidor {serv}. Confira o nome e tente de novo.") from None
        try:
            if not _takes_password(self.c):
                raise Err(mail_servers.no_password_text(account["email"]), refused=True, sem_senha=True)
            try:
                self.c.login(account["email"], account["senha"])
            except imaplib.IMAP4.abort:
                raise
            except (imaplib.IMAP4.error, UnicodeError):
                raise Err(mail_servers.refused_text(account["email"]), refused=True) from None
            t, d = self.c.select("INBOX", readonly=True)
            if t != "OK":
                raise Err("O provedor não deixou abrir a caixa de entrada.")
            self.total = int((d[0] or b"0").decode())
            self.validity = int(((self.c.response("UIDVALIDITY")[1] or [None])[0] or b"0").decode())
        except (OSError, imaplib.IMAP4.error):
            self.close()
            raise Err(f"O servidor {serv} parou de responder. O GerencIA tenta de novo daqui a pouco.") from None
        except Err:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        with contextlib.suppress(OSError, imaplib.IMAP4.error):
            self.c.logout()

    def _uid(self, *args):
        t, d = self.c.uid(*args)
        return [x for x in d or [] if x] if t == "OK" else []

    def latest(self, n):
        """Os uid dos n e-mails mais novos, do mais antigo para o mais novo."""
        if not self.total:
            return []
        d = self.c.fetch(f"{max(1, self.total - n + 1)}:*", "(UID)")[1]
        return sorted(int(m.group(1)) for x in d or [] if isinstance(x, bytes) and (m := re.search(rb"UID (\d+)", x)))

    def after(self, uid):
        """Os uid que chegaram depois deste ("n:*" traz sempre o último, mesmo o já visto)."""
        d = self._uid("SEARCH", None, f"UID {uid + 1}:*")
        return sorted(u for u in (int(x) for x in b" ".join(d).split()) if u > uid)

    def raw(self, uid):
        """O e-mail inteiro, sem marcar como lido; None se saiu da caixa."""
        return next((x[1] for x in self._uid("FETCH", str(uid), "(BODY.PEEK[])") if isinstance(x, tuple)), None)

    def has_pdf(self, uid):
        """Pela estrutura, sem baixar o e-mail: pode ter um PDF anexado? O grande demais fica de fora."""
        t = b" ".join(b" ".join(x) if isinstance(x, tuple) else x for x in self._uid("FETCH", str(uid), "(RFC822.SIZE BODYSTRUCTURE)"))
        m = re.search(rb"RFC822\.SIZE (\d+)", t)
        return bool(RE_PDF.search(t)) and int(m.group(1) if m else 0) <= MAX_BYTES


def join_accounts(old, new):
    """As contas dos dois arquivos; a que está nos dois fica como se escreveu por último."""
    late = [c for c in new.get("contas") or [] if isinstance(c, dict)]
    emails = {c.get("email") for c in late}
    return {**old, "contas": [c for c in old.get("contas") or [] if not isinstance(c, dict) or c.get("email") not in emails] + late}


class Mailboxes:
    """As contas de e-mail digitadas na tela e a volta que olha cada uma. gravar(texto) guarda o arquivo; log não recebe senha nem assunto."""

    def __init__(self, file, write, log, connect=None):
        self.file, self.write, self.log, self.connect = file, write, log, connect or _connect
        self.errors = {}  # id → a frase do último erro, só na memória
        self._lock = threading.RLock()
        self._wakes = threading.Event()
        self._thread = None

    # ---- o arquivo
    def accounts(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                b = json.load(f)
        except (OSError, ValueError):
            return []
        return [c for c in (b.get("contas") if isinstance(b, dict) else None) or [] if isinstance(c, dict) and c.get("id") and c.get("senha")]

    def _store(self, accounts):
        self.write(json.dumps({"contas": accounts}, ensure_ascii=False))

    def _do_change(self, cid, **fields):
        with self._lock:
            L = self.accounts()
            for c in L:
                if c["id"] == cid:
                    c.update(fields)
                    self._store(L)

    def account(self, cid):
        return next((c for c in self.accounts() if c["id"] == cid), None)

    def has(self, entry):
        return str(entry or "").startswith("caixa-")

    @staticmethod
    def _servidor(c):
        """O que a pessoa escreveu; senão, o da tabela de hoje, e o guardado quando a tabela não conhece o provedor."""
        return c["servidor"] if c.get("servidor_proprio") else mail_servers.server_for(c["email"]) or c["servidor"]

    @staticmethod
    def _refusal(c):
        """Por que a conta parou: o provedor não aceita mais senha nenhuma, ou esta não vale."""
        gone = c.get("sem_senha") or (mail_servers.refuses_password(c["email"]) and not c.get("servidor_proprio"))
        return mail_servers.no_password_text(c["email"]) if gone else mail_servers.refused_text(c["email"])

    def marcar_proprios(self):
        """As contas guardadas antes de existir a tabela: o servidor diferente do dela é o que a pessoa escreveu."""
        with self._lock:
            L = self.accounts()
            if any("servidor_proprio" not in c for c in L):
                self._store([{**c, "servidor_proprio": c.get("servidor_proprio", c.get("servidor") != mail_servers.server_for(c["email"]))} for c in L])

    def public_item(self):
        """Para a tela: sem a senha. servidor: só o que a pessoa escreveu."""
        return [{"id": c["id"], "nome": c["email"], "ok": not c.get("recusada") and not self.errors.get(c["id"]), "recusada": c.get("recusada") is True,
                 "servidor": c["servidor"] if c.get("servidor_proprio") else "", "erro": self._refusal(c) if c.get("recusada") else self.errors.get(c["id"], "")} for c in self.accounts()]

    # ---- a tela
    def enable(self, c):
        """Testa o e-mail e a senha e guarda. O mesmo e-mail de novo troca a senha dele."""
        end = str(c.get("email") or "").strip().lower()
        m = RE_EMAIL.fullmatch(end)
        if not m or len(end) > 120:
            raise Err("Escreva o e-mail inteiro, como ana@exemplo.com.")
        before, da_tabela = next((x for x in self.accounts() if x["email"] == end), {}), mail_servers.server_for(end)
        # o que a pessoa escreveu, agora ou antes, vale mais que o da tabela
        serv = str(c.get("servidor") or "").strip().lower() or (before.get("servidor") if before.get("servidor_proprio") else "") or da_tabela or before.get("servidor") or ""
        own = serv != da_tabela
        if mail_servers.refuses_password(end) and not own:
            raise Err(mail_servers.no_password_text(end))
        password = str(c.get("senha") or "").strip()
        if re.fullmatch(r"[a-z]{4}(\s[a-z]{4}){3}", password):  # o Google mostra a senha de app em quatro grupos
            password = re.sub(r"\s", "", password)
        if not password or len(password) > 200:
            raise Err("Escreva a senha do e-mail." if mail_servers.find(end).get("senha") == "conta" else "Cole a senha de app.")
        if not RE_SERVER.fullmatch(serv):
            raise Err("Escreva o servidor IMAP do seu e-mail, como imap.exemplo.com.br. O provedor informa na ajuda dele.")
        if not before and len(self.accounts()) >= MAX_ACCOUNTS:
            raise Err(f"São até {MAX_ACCOUNTS} contas.")
        new_one = {"id": before.get("id") or "caixa-" + secrets.token_hex(6), "email": end, "senha": password, "servidor": serv, "servidor_proprio": own}
        with Folder(new_one, self.connect) as p:
            new_one.update(validade=p.validity, ultimo=(p.latest(1) or [0])[-1])
        if before.get("validade") == new_one["validade"]:
            new_one["ultimo"] = before.get("ultimo", new_one["ultimo"])  # os que chegaram com a senha recusada ainda valem
        with self._lock:
            self._store([x for x in self.accounts() if x["email"] != end] + [new_one])
        self.errors.pop(new_one["id"], None)
        self._wakes.set()
        return new_one["id"]

    def remove(self, cid):
        with self._lock:
            L = self.accounts()
            if not any(c["id"] == cid for c in L):
                raise Err("Esta conta não está mais aqui.")
            self._store([c for c in L if c["id"] != cid])
        self.errors.pop(cid, None)

    # ---- a leitura
    def _with(self, cid, make):
        """fazer(pasta, conta) com a caixa aberta; o erro fica na tela até a próxima vez que der certo."""
        c = self.account(cid)
        if not c:
            raise Err("Esta conta de e-mail não está mais ligada.")
        if c.get("recusada"):
            raise Err(self._refusal(c), refused=True)
        c = {**c, "servidor": self._servidor(c)}
        try:
            with Folder(c, self.connect) as p:
                r = make(p, c)
        except (OSError, imaplib.IMAP4.error):
            self.errors[cid] = f"O servidor {c['servidor']} parou de responder. O GerencIA tenta de novo daqui a pouco."
            raise Err(self.errors[cid]) from None
        except Err as e:
            if e.refused:  # não insiste: muitas tentativas com a senha errada bloqueiam a conta
                self._do_change(cid, recusada=True, **({"sem_senha": True} if e.sem_senha else {}))
            else:
                self.errors[cid] = str(e)
            raise
        self.errors.pop(cid, None)
        return r

    @staticmethod
    def _events(p, cid, uids, seen=lambda: None):
        """Os e-mails com PDF, no formato do imap_content. A leitura pela IA fica para depois da caixa fechada: ela demora."""
        L = []
        for u in uids:
            b = p.raw(u) if p.has_pdf(u) else None
            if b:
                L.append(event(cid, u, b))
            seen()
        return L

    def newest_items(self, cid, n, seen=lambda: None):
        """Os e-mails com PDF entre os n mais novos, do mais novo para o mais antigo; visto a cada um que olhou."""
        return self._with(cid, lambda p, _c: self._events(p, cid, reversed(p.latest(n)), seen))

    def look_at(self, cid, arrived):
        """Os que chegaram desde a última olhada; devolve quantos tinham PDF."""
        def make(p, c):
            if c.get("validade") == p.validity:
                new_ones = p.after(int(c.get("ultimo") or 0))[:PER_TIME]
            else:
                new_ones = p.latest(RETURN)
            return self._events(p, cid, new_ones), (new_ones or [0])[-1], p.validity, bool(new_ones) or c.get("validade") != p.validity
        events, last, validity, changed = self._with(cid, make)
        for ev in events:
            try:
                arrived(ev)
            except Exception as e:  # noqa: BLE001  (um e-mail com problema não segura os outros)
                self.log("E-mail: a fatura que chegou:", type(e).__name__)
        if changed:
            self._do_change(cid, ultimo=last, validade=validity)
        return len(events)

    def part(self, cid, uid, part):
        """Os bytes de um anexo."""
        def make(p, _c):
            b = p.raw(int(uid))
            parts = list(email.message_from_bytes(b).walk()) if b else []
            if not 0 <= int(part) < len(parts):
                raise Err("Este e-mail não está mais na caixa de entrada.")
            return parts[int(part)].get_payload(decode=True) or b""
        try:
            return self._with(cid, make)
        except Err as e:
            if "não está mais na caixa" in str(e):
                self.errors.pop(cid, None)  # é do e-mail, não da conta
            raise

    # ---- a volta
    def begin(self, is_enabled, arrived, waits=WAITING):
        self.marcar_proprios()
        if not (self._thread and self._thread.is_alive()):
            self._thread = threading.Thread(target=self._loop_run, args=(is_enabled, arrived, waits), daemon=True)
            self._thread.start()

    def wake_up(self):
        self._wakes.set()

    def one_lap(self, is_enabled, arrived):
        try:
            if not is_enabled():
                return
        except Exception:  # noqa: BLE001  (os dados que não abriram agora)
            return
        for c in self.accounts():
            if c.get("recusada"):
                continue
            try:
                self.look_at(c["id"], arrived)
            except Exception as e:  # noqa: BLE001  (uma conta com problema não para as outras)
                self.log("E-mail: a caixa de entrada:", e if isinstance(e, Err) else type(e).__name__)

    def _loop_run(self, is_enabled, arrived, waits):
        while True:
            self.one_lap(is_enabled, arrived)
            self._wakes.wait(waits)
            self._wakes.clear()

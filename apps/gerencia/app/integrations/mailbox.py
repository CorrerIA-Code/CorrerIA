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

ESPERA = 300           # de quanto em quanto tempo olha a caixa (s)
MAX_CONTAS = 5
MAX_BYTES = 30_000_000  # um e-mail maior que isto não é uma fatura
POR_VEZ = 200          # os e-mails novos de cada olhada; o resto fica para a seguinte
VOLTA = 30             # a pasta que o provedor refez (outro UIDVALIDITY): quantos olha de novo
RE_EMAIL = re.compile(r"[^\s@<>\"]+@([a-z0-9-]+(?:\.[a-z0-9-]+)+)", re.I)
RE_SERVIDOR = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)+")
RE_PDF = re.compile(rb'"pdf"|\.pdf|"octet-stream"', re.I)


class Erro(ValueError):
    """recusada: o provedor não aceitou a senha (só a pessoa resolve). sem_senha: ele não aceita nenhuma."""

    def __init__(self, frase, recusada=False, sem_senha=False):
        super().__init__(frase)
        self.recusada, self.sem_senha = recusada, sem_senha


def _texto(v):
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


def evento(entry, uid, bruto):
    """O e-mail no formato do imap_content do Home Assistant; as partes numeradas na ordem do walk."""
    m = email.message_from_bytes(bruto)
    partes = {str(i): {"content_type": p.get_content_type(), "filename": _texto(p.get_filename())} for i, p in enumerate(m.walk()) if not p.is_multipart()}
    return {"entry_id": entry, "uid": str(uid), "sender": _texto(m["From"]), "subject": _texto(m["Subject"]), "date": _data(m["Date"]), "parts": partes}


def _takes_password(connection):
    """O servidor diz, antes do login, se aceita uma senha: o que só deixa entrar pela página do provedor traz o LOGINDISABLED."""
    offers = set(getattr(connection, "capabilities", ()))
    return "LOGINDISABLED" not in offers or "AUTH=PLAIN" in offers


def _conectar(servidor):
    return imaplib.IMAP4_SSL(servidor, mail_servers.port_of(servidor), ssl_context=ssl.create_default_context(), timeout=25)


class Pasta:
    """A caixa de entrada aberta, só para ler. Use com o with."""

    def __init__(self, conta, conectar):
        serv = conta["servidor"]
        try:
            self.c = conectar(serv)
        except (OSError, imaplib.IMAP4.error):
            raise Erro(f"Não consegui abrir o servidor {serv}. Confira o nome e tente de novo.") from None
        try:
            if not _takes_password(self.c):
                raise Erro(mail_servers.no_password_text(conta["email"]), recusada=True, sem_senha=True)
            try:
                self.c.login(conta["email"], conta["senha"])
            except imaplib.IMAP4.abort:
                raise
            except (imaplib.IMAP4.error, UnicodeError):
                raise Erro(mail_servers.refused_text(conta["email"]), recusada=True) from None
            t, d = self.c.select("INBOX", readonly=True)
            if t != "OK":
                raise Erro("O provedor não deixou abrir a caixa de entrada.")
            self.total = int((d[0] or b"0").decode())
            self.validade = int(((self.c.response("UIDVALIDITY")[1] or [None])[0] or b"0").decode())
        except (OSError, imaplib.IMAP4.error):
            self.fechar()
            raise Erro(f"O servidor {serv} parou de responder. O GerencIA tenta de novo daqui a pouco.") from None
        except Erro:
            self.fechar()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()

    def fechar(self):
        with contextlib.suppress(OSError, imaplib.IMAP4.error):
            self.c.logout()

    def _uid(self, *args):
        t, d = self.c.uid(*args)
        return [x for x in d or [] if x] if t == "OK" else []

    def ultimos(self, n):
        """Os uid dos n e-mails mais novos, do mais antigo para o mais novo."""
        if not self.total:
            return []
        d = self.c.fetch(f"{max(1, self.total - n + 1)}:*", "(UID)")[1]
        return sorted(int(m.group(1)) for x in d or [] if isinstance(x, bytes) and (m := re.search(rb"UID (\d+)", x)))

    def depois(self, uid):
        """Os uid que chegaram depois deste ("n:*" traz sempre o último, mesmo o já visto)."""
        d = self._uid("SEARCH", None, f"UID {uid + 1}:*")
        return sorted(u for u in (int(x) for x in b" ".join(d).split()) if u > uid)

    def bruto(self, uid):
        """O e-mail inteiro, sem marcar como lido; None se saiu da caixa."""
        return next((x[1] for x in self._uid("FETCH", str(uid), "(BODY.PEEK[])") if isinstance(x, tuple)), None)

    def tem_pdf(self, uid):
        """Pela estrutura, sem baixar o e-mail: pode ter um PDF anexado? O grande demais fica de fora."""
        t = b" ".join(b" ".join(x) if isinstance(x, tuple) else x for x in self._uid("FETCH", str(uid), "(RFC822.SIZE BODYSTRUCTURE)"))
        m = re.search(rb"RFC822\.SIZE (\d+)", t)
        return bool(RE_PDF.search(t)) and int(m.group(1) if m else 0) <= MAX_BYTES


def join_accounts(old, new):
    """As contas dos dois arquivos; a que está nos dois fica como se escreveu por último."""
    late = [c for c in new.get("contas") or [] if isinstance(c, dict)]
    emails = {c.get("email") for c in late}
    return {**old, "contas": [c for c in old.get("contas") or [] if not isinstance(c, dict) or c.get("email") not in emails] + late}


class Caixas:
    """As contas de e-mail digitadas na tela e a volta que olha cada uma. gravar(texto) guarda o arquivo; log não recebe senha nem assunto."""

    def __init__(self, arq, gravar, log, conectar=None):
        self.arq, self.gravar, self.log, self.conectar = arq, gravar, log, conectar or _conectar
        self.erros = {}  # id → a frase do último erro, só na memória
        self._trava = threading.RLock()
        self._acorda = threading.Event()
        self._thread = None

    # ---- o arquivo
    def contas(self):
        try:
            with open(self.arq, encoding="utf-8") as f:
                b = json.load(f)
        except (OSError, ValueError):
            return []
        return [c for c in (b.get("contas") if isinstance(b, dict) else None) or [] if isinstance(c, dict) and c.get("id") and c.get("senha")]

    def _guardar(self, contas):
        self.gravar(json.dumps({"contas": contas}, ensure_ascii=False))

    def _mudar(self, cid, **campos):
        with self._trava:
            L = self.contas()
            for c in L:
                if c["id"] == cid:
                    c.update(campos)
                    self._guardar(L)

    def conta(self, cid):
        return next((c for c in self.contas() if c["id"] == cid), None)

    def tem(self, entry):
        return str(entry or "").startswith("caixa-")

    @staticmethod
    def _servidor(c):
        """O que a pessoa escreveu; senão, o da tabela de hoje, e o guardado quando a tabela não conhece o provedor."""
        return c["servidor"] if c.get("servidor_proprio") else mail_servers.server_for(c["email"]) or c["servidor"]

    @staticmethod
    def _recusa(c):
        """Por que a conta parou: o provedor não aceita mais senha nenhuma, ou esta não vale."""
        gone = c.get("sem_senha") or (mail_servers.refuses_password(c["email"]) and not c.get("servidor_proprio"))
        return mail_servers.no_password_text(c["email"]) if gone else mail_servers.refused_text(c["email"])

    def marcar_proprios(self):
        """As contas guardadas antes de existir a tabela: o servidor diferente do dela é o que a pessoa escreveu."""
        with self._trava:
            L = self.contas()
            if any("servidor_proprio" not in c for c in L):
                self._guardar([{**c, "servidor_proprio": c.get("servidor_proprio", c.get("servidor") != mail_servers.server_for(c["email"]))} for c in L])

    def publico(self):
        """Para a tela: sem a senha. servidor: só o que a pessoa escreveu."""
        return [{"id": c["id"], "nome": c["email"], "ok": not c.get("recusada") and not self.erros.get(c["id"]), "recusada": c.get("recusada") is True,
                 "servidor": c["servidor"] if c.get("servidor_proprio") else "", "erro": self._recusa(c) if c.get("recusada") else self.erros.get(c["id"], "")} for c in self.contas()]

    # ---- a tela
    def ligar(self, c):
        """Testa o e-mail e a senha e guarda. O mesmo e-mail de novo troca a senha dele."""
        end = str(c.get("email") or "").strip().lower()
        m = RE_EMAIL.fullmatch(end)
        if not m or len(end) > 120:
            raise Erro("Escreva o e-mail inteiro, como ana@exemplo.com.")
        antes, da_tabela = next((x for x in self.contas() if x["email"] == end), {}), mail_servers.server_for(end)
        # o que a pessoa escreveu, agora ou antes, vale mais que o da tabela
        serv = str(c.get("servidor") or "").strip().lower() or (antes.get("servidor") if antes.get("servidor_proprio") else "") or da_tabela or antes.get("servidor") or ""
        proprio = serv != da_tabela
        if mail_servers.refuses_password(end) and not proprio:
            raise Erro(mail_servers.no_password_text(end))
        senha = str(c.get("senha") or "").strip()
        if re.fullmatch(r"[a-z]{4}(\s[a-z]{4}){3}", senha):  # o Google mostra a senha de app em quatro grupos
            senha = re.sub(r"\s", "", senha)
        if not senha or len(senha) > 200:
            raise Erro("Escreva a senha do e-mail." if mail_servers.find(end).get("senha") == "conta" else "Cole a senha de app.")
        if not RE_SERVIDOR.fullmatch(serv):
            raise Erro("Escreva o servidor IMAP do seu e-mail, como imap.exemplo.com.br. O provedor informa na ajuda dele.")
        if not antes and len(self.contas()) >= MAX_CONTAS:
            raise Erro(f"São até {MAX_CONTAS} contas.")
        nova = {"id": antes.get("id") or "caixa-" + secrets.token_hex(6), "email": end, "senha": senha, "servidor": serv, "servidor_proprio": proprio}
        with Pasta(nova, self.conectar) as p:
            nova.update(validade=p.validade, ultimo=(p.ultimos(1) or [0])[-1])
        if antes.get("validade") == nova["validade"]:
            nova["ultimo"] = antes.get("ultimo", nova["ultimo"])  # os que chegaram com a senha recusada ainda valem
        with self._trava:
            self._guardar([x for x in self.contas() if x["email"] != end] + [nova])
        self.erros.pop(nova["id"], None)
        self._acorda.set()
        return nova["id"]

    def tirar(self, cid):
        with self._trava:
            L = self.contas()
            if not any(c["id"] == cid for c in L):
                raise Erro("Esta conta não está mais aqui.")
            self._guardar([c for c in L if c["id"] != cid])
        self.erros.pop(cid, None)

    # ---- a leitura
    def _com(self, cid, fazer):
        """fazer(pasta, conta) com a caixa aberta; o erro fica na tela até a próxima vez que der certo."""
        c = self.conta(cid)
        if not c:
            raise Erro("Esta conta de e-mail não está mais ligada.")
        if c.get("recusada"):
            raise Erro(self._recusa(c), recusada=True)
        c = {**c, "servidor": self._servidor(c)}
        try:
            with Pasta(c, self.conectar) as p:
                r = fazer(p, c)
        except (OSError, imaplib.IMAP4.error):
            self.erros[cid] = f"O servidor {c['servidor']} parou de responder. O GerencIA tenta de novo daqui a pouco."
            raise Erro(self.erros[cid]) from None
        except Erro as e:
            if e.recusada:  # não insiste: muitas tentativas com a senha errada bloqueiam a conta
                self._mudar(cid, recusada=True, **({"sem_senha": True} if e.sem_senha else {}))
            else:
                self.erros[cid] = str(e)
            raise
        self.erros.pop(cid, None)
        return r

    @staticmethod
    def _eventos(p, cid, uids, visto=lambda: None):
        """Os e-mails com PDF, no formato do imap_content. A leitura pela IA fica para depois da caixa fechada: ela demora."""
        L = []
        for u in uids:
            b = p.bruto(u) if p.tem_pdf(u) else None
            if b:
                L.append(evento(cid, u, b))
            visto()
        return L

    def mais_novos(self, cid, n, visto=lambda: None):
        """Os e-mails com PDF entre os n mais novos, do mais novo para o mais antigo; visto a cada um que olhou."""
        return self._com(cid, lambda p, _c: self._eventos(p, cid, reversed(p.ultimos(n)), visto))

    def olhar(self, cid, chegou):
        """Os que chegaram desde a última olhada; devolve quantos tinham PDF."""
        def fazer(p, c):
            if c.get("validade") == p.validade:
                novos = p.depois(int(c.get("ultimo") or 0))[:POR_VEZ]
            else:
                novos = p.ultimos(VOLTA)
            return self._eventos(p, cid, novos), (novos or [0])[-1], p.validade, bool(novos) or c.get("validade") != p.validade
        eventos, ultimo, validade, mudou = self._com(cid, fazer)
        for ev in eventos:
            try:
                chegou(ev)
            except Exception as e:  # noqa: BLE001  (um e-mail com problema não segura os outros)
                self.log("E-mail: a fatura que chegou:", type(e).__name__)
        if mudou:
            self._mudar(cid, ultimo=ultimo, validade=validade)
        return len(eventos)

    def parte(self, cid, uid, parte):
        """Os bytes de um anexo."""
        def fazer(p, _c):
            b = p.bruto(int(uid))
            partes = list(email.message_from_bytes(b).walk()) if b else []
            if not 0 <= int(parte) < len(partes):
                raise Erro("Este e-mail não está mais na caixa de entrada.")
            return partes[int(parte)].get_payload(decode=True) or b""
        try:
            return self._com(cid, fazer)
        except Erro as e:
            if "não está mais na caixa" in str(e):
                self.erros.pop(cid, None)  # é do e-mail, não da conta
            raise

    # ---- a volta
    def iniciar(self, ligada, chegou, espera=ESPERA):
        self.marcar_proprios()
        if not (self._thread and self._thread.is_alive()):
            self._thread = threading.Thread(target=self._laco, args=(ligada, chegou, espera), daemon=True)
            self._thread.start()

    def acordar(self):
        self._acorda.set()

    def uma_volta(self, ligada, chegou):
        try:
            if not ligada():
                return
        except Exception:  # noqa: BLE001  (os dados que não abriram agora)
            return
        for c in self.contas():
            if c.get("recusada"):
                continue
            try:
                self.olhar(c["id"], chegou)
            except Exception as e:  # noqa: BLE001  (uma conta com problema não para as outras)
                self.log("E-mail: a caixa de entrada:", e if isinstance(e, Erro) else type(e).__name__)

    def _laco(self, ligada, chegou, espera):
        while True:
            self.uma_volta(ligada, chegou)
            self._acorda.wait(espera)
            self._acorda.clear()

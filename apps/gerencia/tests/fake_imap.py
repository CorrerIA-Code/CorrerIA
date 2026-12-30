"""Um servidor IMAP de mentira, só com o que o mailbox.py usa. Recusa tudo o que mudaria a caixa: SELECT, STORE e o BODY sem PEEK."""
import re
import socketserver
import threading
from email.message import EmailMessage


def message(src="Banco Azul <fatura@bancoazul.com.br>", subject="Sua fatura de novembro", pdf=None, file="fatura-nov.pdf", data="Sat, 07 Nov 2026 08:30:00 -0300", kind="pdf"):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = src, "ana@exemplo.com", subject
    if data:
        m["Date"] = data
    m.set_content("Segue em anexo.")
    if pdf is not None:
        m.add_attachment(pdf, maintype="application", subtype=kind, filename=file)
    return m.as_bytes()


class FakeImap:
    def __init__(self, email="ana@exemplo.com", password="abcdefghijklmnop"):
        self.email, self.password = email, password
        self.box = {}       # uid → bytes
        self.validity = 7
        self.requests = []
        self.fall_in = ""     # o comando em que a ligação cai
        self.no_box = False
        self.oferece = "IMAP4rev1"  # o que ele diz que aceita, antes do login
        outside = self

        class One(socketserver.StreamRequestHandler):
            def says(self, *rows):
                for l in rows:
                    self.wfile.write(l if isinstance(l, bytes) else l.encode() + b"\r\n")

            def handle(self):
                self.says("* OK pronto")
                for row in self.rfile:
                    tag, _, rest = row.decode().strip().partition(" ")
                    outside.requests.append(re.sub(r"(LOGIN \S+) .*", r"\1", rest))
                    if outside.fall_in and rest.startswith(outside.fall_in):
                        return
                    if not self.answer(tag, rest):
                        return

            def answer(self, tag, r):
                uids = sorted(outside.box)
                if r == "CAPABILITY":
                    self.says(f"* CAPABILITY {outside.oferece}", f"{tag} OK feito")
                elif r.startswith("LOGIN "):
                    correct = r.split(" ", 2)[1].strip('"') == outside.email and r.split(" ", 2)[2].strip('"') == outside.password
                    self.says(f"{tag} OK feito" if correct else f"{tag} NO [AUTHENTICATIONFAILED] Invalid credentials (Failure)")
                elif r.startswith("EXAMINE "):
                    if outside.no_box:
                        self.says(f"{tag} NO fechada")
                    else:
                        self.says(f"* {len(uids)} EXISTS", f"* OK [UIDVALIDITY {outside.validity}] ok", f"{tag} OK [READ-ONLY] aberta")
                elif m := re.fullmatch(r"FETCH (\d+):\* \(UID\)", r):
                    self.says(*[f"* {i} FETCH (UID {u})" for i, u in enumerate(uids, 1) if i >= int(m.group(1))], f"{tag} OK feito")
                elif m := re.fullmatch(r"UID SEARCH UID (\d+):\*", r):
                    self.says("* SEARCH " + " ".join(str(u) for u in uids if u >= int(m.group(1)) or u == uids[-1]), f"{tag} OK feito")
                elif m := re.fullmatch(r"UID FETCH (\d+) \(RFC822.SIZE BODYSTRUCTURE\)", r):
                    b = outside.box.get(int(m.group(1)))
                    if b:
                        attachment = b'("APPLICATION" "PDF" ("NAME" "f") NIL NIL "BASE64" 9)' if b"application/pdf" in b else b""
                        attachment += b'("APPLICATION" "OCTET-STREAM" ("NAME" {5}\r\nx.pdf) NIL NIL "BASE64" 9)' if b"application/octet-stream" in b else b""
                        self.says(b"* 1 FETCH (UID %s RFC822.SIZE %d BODYSTRUCTURE ((\"TEXT\" \"PLAIN\" NIL NIL NIL \"7BIT\" 9 1)%s \"MIXED\"))\r\n" % (m.group(1).encode(), len(b), attachment))
                    self.says(f"{tag} OK feito")
                elif m := re.fullmatch(r"UID FETCH (\d+) \(BODY.PEEK\[\]\)", r):
                    b = outside.box.get(int(m.group(1)))
                    if b:
                        self.says(b"* 1 FETCH (UID %s BODY[] {%d}\r\n%s)\r\n" % (m.group(1).encode(), len(b), b))
                    self.says(f"{tag} OK feito")
                elif r == "LOGOUT":
                    self.says("* BYE tchau", f"{tag} OK feito")
                    return False
                else:
                    self.says(f"{tag} BAD {r}")
                return True

        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), One)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, args=(0.05,), daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

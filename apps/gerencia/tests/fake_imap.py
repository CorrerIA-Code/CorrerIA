"""Um servidor IMAP de mentira, só com o que o mailbox.py usa. Recusa tudo o que mudaria a caixa: SELECT, STORE e o BODY sem PEEK."""
import re
import socketserver
import threading
from email.message import EmailMessage


def mensagem(de="Banco Azul <fatura@bancoazul.com.br>", assunto="Sua fatura de novembro", pdf=None, arquivo="fatura-nov.pdf", data="Sat, 07 Nov 2026 08:30:00 -0300", tipo="pdf"):
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = de, "ana@exemplo.com", assunto
    if data:
        m["Date"] = data
    m.set_content("Segue em anexo.")
    if pdf is not None:
        m.add_attachment(pdf, maintype="application", subtype=tipo, filename=arquivo)
    return m.as_bytes()


class ImapFalso:
    def __init__(self, email="ana@exemplo.com", senha="abcdefghijklmnop"):
        self.email, self.senha = email, senha
        self.caixa = {}       # uid → bytes
        self.validade = 7
        self.pedidos = []
        self.cair_em = ""     # o comando em que a ligação cai
        self.sem_caixa = False
        self.oferece = "IMAP4rev1"  # o que ele diz que aceita, antes do login
        fora = self

        class Um(socketserver.StreamRequestHandler):
            def diz(self, *linhas):
                for l in linhas:
                    self.wfile.write(l if isinstance(l, bytes) else l.encode() + b"\r\n")

            def handle(self):
                self.diz("* OK pronto")
                for linha in self.rfile:
                    tag, _, resto = linha.decode().strip().partition(" ")
                    fora.pedidos.append(re.sub(r"(LOGIN \S+) .*", r"\1", resto))
                    if fora.cair_em and resto.startswith(fora.cair_em):
                        return
                    if not self.responder(tag, resto):
                        return

            def responder(self, tag, r):
                uids = sorted(fora.caixa)
                if r == "CAPABILITY":
                    self.diz(f"* CAPABILITY {fora.oferece}", f"{tag} OK feito")
                elif r.startswith("LOGIN "):
                    certo = r.split(" ", 2)[1].strip('"') == fora.email and r.split(" ", 2)[2].strip('"') == fora.senha
                    self.diz(f"{tag} OK feito" if certo else f"{tag} NO [AUTHENTICATIONFAILED] Invalid credentials (Failure)")
                elif r.startswith("EXAMINE "):
                    if fora.sem_caixa:
                        self.diz(f"{tag} NO fechada")
                    else:
                        self.diz(f"* {len(uids)} EXISTS", f"* OK [UIDVALIDITY {fora.validade}] ok", f"{tag} OK [READ-ONLY] aberta")
                elif m := re.fullmatch(r"FETCH (\d+):\* \(UID\)", r):
                    self.diz(*[f"* {i} FETCH (UID {u})" for i, u in enumerate(uids, 1) if i >= int(m.group(1))], f"{tag} OK feito")
                elif m := re.fullmatch(r"UID SEARCH UID (\d+):\*", r):
                    self.diz("* SEARCH " + " ".join(str(u) for u in uids if u >= int(m.group(1)) or u == uids[-1]), f"{tag} OK feito")
                elif m := re.fullmatch(r"UID FETCH (\d+) \(RFC822.SIZE BODYSTRUCTURE\)", r):
                    b = fora.caixa.get(int(m.group(1)))
                    if b:
                        anexo = b'("APPLICATION" "PDF" ("NAME" "f") NIL NIL "BASE64" 9)' if b"application/pdf" in b else b""
                        anexo += b'("APPLICATION" "OCTET-STREAM" ("NAME" {5}\r\nx.pdf) NIL NIL "BASE64" 9)' if b"application/octet-stream" in b else b""
                        self.diz(b"* 1 FETCH (UID %s RFC822.SIZE %d BODYSTRUCTURE ((\"TEXT\" \"PLAIN\" NIL NIL NIL \"7BIT\" 9 1)%s \"MIXED\"))\r\n" % (m.group(1).encode(), len(b), anexo))
                    self.diz(f"{tag} OK feito")
                elif m := re.fullmatch(r"UID FETCH (\d+) \(BODY.PEEK\[\]\)", r):
                    b = fora.caixa.get(int(m.group(1)))
                    if b:
                        self.diz(b"* 1 FETCH (UID %s BODY[] {%d}\r\n%s)\r\n" % (m.group(1).encode(), len(b), b))
                    self.diz(f"{tag} OK feito")
                elif r == "LOGOUT":
                    self.diz("* BYE tchau", f"{tag} OK feito")
                    return False
                else:
                    self.diz(f"{tag} BAD {r}")
                return True

        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Um)
        self.srv.daemon_threads = True
        self.porta = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, args=(0.05,), daemon=True).start()

    def fechar(self):
        self.srv.shutdown()
        self.srv.server_close()

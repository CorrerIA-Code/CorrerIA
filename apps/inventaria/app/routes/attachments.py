"""Rotas: os anexos, a nota e o notebook."""
import os
from shared import pdf
import re
import urllib.request

from data import store
from integrations import notebook
from services import attachments as services_attachments, email_receipt
import settings
from shared import safe_files


def r_nota_procurar(h, iid, query):
    h.send_json(email_receipt.nota_procurar(iid, h.headers.get("X-Remote-User-Id") or "", (h.read_body() or {}).get("procurar")))


def r_nota_pegar(h, iid, query):
    h.send_json(email_receipt.nota_pegar(iid, h.headers.get("X-Remote-User-Id") or "", (h.read_body() or {}).get("email")))


def r_anexo_novo(h, iid, query):
    nome = str((query.get("nome") or [""])[0])
    try:
        dado = h.read_raw(settings.ANEXO_MAX)
    except settings.ApiError as e:
        if e.status == 413:
            raise settings.ApiError(413, "Cada anexo vai até 15 MB.") from None
        raise
    it = services_attachments.anexo_guardar(iid, dado, nome)
    h.send_json({"item": it, "rev": store.STORE.data["rev"]}, 201)


def r_anexo_baixar(h, iid, file, query):
    _, a = services_attachments.anexo_achar(iid, file)
    with open(os.path.join(settings.ANEXOS_DIR, file), "rb") as fh:
        body = fh.read()
    nome = a["nome"]
    ascii_nome = re.sub(r'[^A-Za-z0-9._ -]+', "_", nome) or f"anexo.{settings.ANEXO_EXT[a['tipo']]}"
    disp = f"attachment; filename=\"{ascii_nome}\"; filename*=UTF-8''{urllib.parse.quote(nome)}"
    h.send_bytes(200, body, a["tipo"], {"Content-Disposition": disp, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


def r_anexo_apagar(h, iid, file, query):
    h.read_body()
    if not settings.ANEXO_FILE.fullmatch(file or ""):
        raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
    it = services_attachments.anexo_apagar(iid, file)
    h.send_json({"item": it, "rev": store.STORE.data["rev"]})


def r_nota_menor(h, iid, file, query):
    """A nota em imagem, para o Relatório para o seguro na tela: a cópia menor, ou a própria enquanto ela não existe."""
    _, a = services_attachments.anexo_achar(iid, file)
    if a["tipo"] == "application/pdf":
        raise settings.ApiError(404, "Este anexo é um PDF.")
    p = services_attachments.nota_menor(file)
    if os.path.isfile(p):
        h.send_file(p, "image/jpeg")
    else:
        h.send_file(os.path.join(settings.ANEXOS_DIR, file), a["tipo"])


def r_nota_menor_guardar(h, iid, file, query):
    _, a = services_attachments.anexo_achar(iid, file)
    dado = h.read_raw(services_attachments.NOTA_MENOR_MAX)
    info = pdf.jpeg_info(dado)
    if a["tipo"] == "application/pdf" or not info or max(info[:2]) > services_attachments.NOTA_MENOR_LADO:
        raise settings.ApiError(400, "Esta cópia da nota não serve: use um JPG menor.")
    p = services_attachments.nota_menor(file)
    try:
        with open(p + ".tmp", "wb") as out:
            out.write(dado)
        os.replace(p + ".tmp", p)
    except OSError as e:
        safe_files.apagar(p + ".tmp")
        raise settings.nao_gravou(e) from e
    h.send_json({"ok": True}, 201)


def r_anexo_ler(h, iid, file, query):
    h.read_body()
    h.send_json(services_attachments.ai_ler_anexo(iid, file))


def r_anexo_notebook(h, iid, file, query):
    h.read_body()
    h.send_json(notebook.nb_mandar(iid, file))


def r_notebook(h, query):
    h.send_json(notebook.nb_info())

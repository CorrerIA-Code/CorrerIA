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


def r_invoice_search(h, iid, query):
    h.send_json(email_receipt.invoice_search(iid, h.headers.get("X-Remote-User-Id") or "", (h.read_body() or {}).get("procurar")))


def r_invoice_grab(h, iid, query):
    h.send_json(email_receipt.invoice_grab(iid, h.headers.get("X-Remote-User-Id") or "", (h.read_body() or {}).get("email")))


def r_attachment_new(h, iid, query):
    name = str((query.get("nome") or [""])[0])
    try:
        datum = h.read_raw(settings.ATTACHMENT_MAX)
    except settings.ApiError as e:
        if e.status == 413:
            raise settings.ApiError(413, "Cada anexo vai até 15 MB.") from None
        raise
    it = services_attachments.attachment_store(iid, datum, name)
    h.send_json({"item": it, "rev": store.STORE.data["rev"]}, 201)


def r_attachment_download(h, iid, file, query):
    _, a = services_attachments.attachment_find(iid, file)
    with open(os.path.join(settings.ATTACHMENTS_DIR, file), "rb") as fh:
        body = fh.read()
    name = a["nome"]
    ascii_name = re.sub(r'[^A-Za-z0-9._ -]+', "_", name) or f"anexo.{settings.ATTACHMENT_EXT[a['tipo']]}"
    disp = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{urllib.parse.quote(name)}"
    h.send_bytes(200, body, a["tipo"], {"Content-Disposition": disp, "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


def r_attachment_delete(h, iid, file, query):
    h.read_body()
    if not settings.ATTACHMENT_FILE.fullmatch(file or ""):
        raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
    it = services_attachments.attachment_delete(iid, file)
    h.send_json({"item": it, "rev": store.STORE.data["rev"]})


def r_smaller_invoice(h, iid, file, query):
    """A nota em imagem, para o Relatório para o seguro na tela: a cópia menor, ou a própria enquanto ela não existe."""
    _, a = services_attachments.attachment_find(iid, file)
    if a["tipo"] == "application/pdf":
        raise settings.ApiError(404, "Este anexo é um PDF.")
    p = services_attachments.small_invoice(file)
    if os.path.isfile(p):
        h.send_file(p, "image/jpeg")
    else:
        h.send_file(os.path.join(settings.ATTACHMENTS_DIR, file), a["tipo"])


def r_smaller_invoice_store(h, iid, file, query):
    _, a = services_attachments.attachment_find(iid, file)
    datum = h.read_raw(services_attachments.SMALL_INVOICE_MAX)
    info = pdf.jpeg_info(datum)
    if a["tipo"] == "application/pdf" or not info or max(info[:2]) > services_attachments.SMALL_INVOICE_SIDE:
        raise settings.ApiError(400, "Esta cópia da nota não serve: use um JPG menor.")
    p = services_attachments.small_invoice(file)
    try:
        with open(p + ".tmp", "wb") as out:
            out.write(datum)
        os.replace(p + ".tmp", p)
    except OSError as e:
        safe_files.delete(p + ".tmp")
        raise settings.did_not_write(e) from e
    h.send_json({"ok": True}, 201)


def r_attachment_read(h, iid, file, query):
    h.read_body()
    h.send_json(services_attachments.ai_read_attachment(iid, file))


def r_attachment_notebook(h, iid, file, query):
    h.read_body()
    h.send_json(notebook.nb_send(iid, file))


def r_notebook(h, query):
    h.send_json(notebook.nb_info())

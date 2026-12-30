"""As senhas dos PDFs dos bancos, e abrir um PDF com elas."""
import contextlib
import json
import os
import secrets
import threading

from helpers import locked_pdf
from integrations import bill_emails
import settings
from shared import safe_files

PASSWORDS_PATH = os.path.join(settings.DATA_DIR, "senhas_pdf.json")  # fora do gerencia.json: não vai nas exportações nem para a tela
_passwords_lock = threading.Lock()


class PdfPasswordError(ValueError):
    """O PDF tem senha e nenhuma abriu: a tela pede a senha (codigo senha_pdf)."""
    code = "senha_pdf"


def pdf_passwords():
    try:
        item_list = safe_files.read_json(PASSWORDS_PATH).get("senhas") or []
    except (OSError, ValueError, AttributeError):
        return []
    return [x for x in item_list if isinstance(x, dict) and isinstance(x.get("senha"), str) and x.get("id")]


def _mask(password):
    return "••••" + (password[-2:] if len(password) >= 4 else "")


def list_passwords():
    """Para a tela: o nome e só o fim da senha (••••45)."""
    return [{"id": x["id"], "nome": x.get("nome") or "Senha", "fim": _mask(x["senha"])} for x in pdf_passwords()]


def new_password(name, password):
    name, password = str(name or "").strip()[:40], str(password or "").strip()[:64]
    if not password:
        raise ValueError("Digite a senha.")
    with _passwords_lock:
        item_list = pdf_passwords()
        is_equal = next((x for x in item_list if x["senha"] == password), None)
        if is_equal:  # a mesma senha: só troca o nome
            is_equal["nome"] = name or is_equal.get("nome") or "Senha"
        else:
            if len(item_list) >= 20:
                raise ValueError("Já são 20 senhas. Apague uma antes.")
            item_list.append({"id": secrets.token_hex(4), "nome": name or f"Senha {len(item_list) + 1}", "senha": password})
        safe_files.write(PASSWORDS_PATH, json.dumps({"senhas": item_list}, ensure_ascii=False, indent=1), 0o600)
    return list_passwords()


def delete_password(sid):
    with _passwords_lock:
        item_list = [x for x in pdf_passwords() if x["id"] != sid]
        safe_files.write(PASSWORDS_PATH, json.dumps({"senhas": item_list}, ensure_ascii=False, indent=1), 0o600)
    return list_passwords()


def open_pdf(raw, typed_text="", stash=False, file_name=""):
    """O PDF sem senha para a IA: tenta a senha digitada agora e as cadastradas. Com guardar, a digitada que abriu
    entra nas senhas cadastradas (para as próximas faturas)."""
    if not locked_pdf.has_password(raw):
        return raw
    typed_text = str(typed_text or "").strip()[:64]
    registered_ones = [x["senha"] for x in pdf_passwords()]
    try:
        is_open = locked_pdf.open_(raw, ([typed_text] if typed_text else []) + registered_ones)
    except locked_pdf.WrongPassword:
        if registered_ones or typed_text:
            settings.log("PDF com senha: nenhuma senha serviu ·", locked_pdf.protection(raw))
        raise PdfPasswordError("Senha errada para este PDF." if typed_text else "Nenhuma das senhas cadastradas abre este PDF."
                           if registered_ones else "Este PDF tem senha.") from None
    except locked_pdf.InvalidPdf as e:
        settings.log("PDF com senha: não consegui abrir ·", locked_pdf.protection(raw), "·", e)
        raise ValueError("Não consegui abrir este PDF com senha. Tente um print da fatura.") from None
    if typed_text and stash and typed_text not in registered_ones:
        with contextlib.suppress(locked_pdf.WrongPassword, locked_pdf.InvalidPdf, ValueError):  # só guarda se foi ela que abriu (as cadastradas sozinhas podiam abrir)
            locked_pdf.open_(raw, [typed_text])
            new_password(f"Da fatura {os.path.splitext(str(file_name))[0]}"[:40] if file_name else "", typed_text)
            # as outras faturas do e-mail que esperavam a senha (a do mês passado, a do outro cartão) tentam de novo
            threading.Thread(target=bill_emails.reread_emails_with_password, daemon=True).start()
    return is_open

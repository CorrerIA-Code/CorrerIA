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

SENHAS_ARQ = os.path.join(settings.DATA_DIR, "senhas_pdf.json")  # fora do gerencia.json: não vai nas exportações nem para a tela
_trava_senhas = threading.Lock()


class ErroSenhaPdf(ValueError):
    """O PDF tem senha e nenhuma abriu: a tela pede a senha (codigo senha_pdf)."""
    codigo = "senha_pdf"


def senhas_pdf():
    try:
        lista = safe_files.ler_json(SENHAS_ARQ).get("senhas") or []
    except (OSError, ValueError, AttributeError):
        return []
    return [x for x in lista if isinstance(x, dict) and isinstance(x.get("senha"), str) and x.get("id")]


def _mascara(senha):
    return "••••" + (senha[-2:] if len(senha) >= 4 else "")


def senhas_listar():
    """Para a tela: o nome e só o fim da senha (••••45)."""
    return [{"id": x["id"], "nome": x.get("nome") or "Senha", "fim": _mascara(x["senha"])} for x in senhas_pdf()]


def senha_nova(nome, senha):
    nome, senha = str(nome or "").strip()[:40], str(senha or "").strip()[:64]
    if not senha:
        raise ValueError("Digite a senha.")
    with _trava_senhas:
        lista = senhas_pdf()
        igual = next((x for x in lista if x["senha"] == senha), None)
        if igual:  # a mesma senha: só troca o nome
            igual["nome"] = nome or igual.get("nome") or "Senha"
        else:
            if len(lista) >= 20:
                raise ValueError("Já são 20 senhas. Apague uma antes.")
            lista.append({"id": secrets.token_hex(4), "nome": nome or f"Senha {len(lista) + 1}", "senha": senha})
        safe_files.gravar(SENHAS_ARQ, json.dumps({"senhas": lista}, ensure_ascii=False, indent=1), 0o600)
    return senhas_listar()


def senha_apagar(sid):
    with _trava_senhas:
        lista = [x for x in senhas_pdf() if x["id"] != sid]
        safe_files.gravar(SENHAS_ARQ, json.dumps({"senhas": lista}, ensure_ascii=False, indent=1), 0o600)
    return senhas_listar()


def abrir_pdf(bruto, digitada="", guardar=False, nome_arquivo=""):
    """O PDF sem senha para a IA: tenta a senha digitada agora e as cadastradas. Com guardar, a digitada que abriu
    entra nas senhas cadastradas (para as próximas faturas)."""
    if not locked_pdf.tem_senha(bruto):
        return bruto
    digitada = str(digitada or "").strip()[:64]
    cadastradas = [x["senha"] for x in senhas_pdf()]
    try:
        aberto = locked_pdf.abrir(bruto, ([digitada] if digitada else []) + cadastradas)
    except locked_pdf.SenhaErrada:
        if cadastradas or digitada:
            settings.log("PDF com senha: nenhuma senha serviu ·", locked_pdf.protecao(bruto))
        raise ErroSenhaPdf("Senha errada para este PDF." if digitada else "Nenhuma das senhas cadastradas abre este PDF."
                           if cadastradas else "Este PDF tem senha.") from None
    except locked_pdf.PdfInvalido as e:
        settings.log("PDF com senha: não consegui abrir ·", locked_pdf.protecao(bruto), "·", e)
        raise ValueError("Não consegui abrir este PDF com senha. Tente um print da fatura.") from None
    if digitada and guardar and digitada not in cadastradas:
        with contextlib.suppress(locked_pdf.SenhaErrada, locked_pdf.PdfInvalido, ValueError):  # só guarda se foi ela que abriu (as cadastradas sozinhas podiam abrir)
            locked_pdf.abrir(bruto, [digitada])
            senha_nova(f"Da fatura {os.path.splitext(str(nome_arquivo))[0]}"[:40] if nome_arquivo else "", digitada)
            # as outras faturas do e-mail que esperavam a senha (a do mês passado, a do outro cartão) tentam de novo
            threading.Thread(target=bill_emails.reler_emails_com_senha, daemon=True).start()
    return aberto

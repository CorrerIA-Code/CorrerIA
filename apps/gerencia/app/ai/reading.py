"""Ler com IA: a fatura, o extrato, o print, a foto, a mensagem."""
import base64
import json
import os
import re
import time

from services import subscription_tips
from integrations import brasilapi
from services import bank_statement
from services import rate_opportunities
from ai import long_reading
from ai import prompts, requests_gerencia as requests, usage
from data import store
from helpers import pdf_passwords
from integrations import home_assistant, page_browser
from services import investment_offers, savings_tips
import settings
from shared import ai_errors
from shared.text_sizes import NAME

ATTACHMENT_EXT = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def attachment_mime(b):
    """O tipo do arquivo pelos primeiros bytes: PDF, JPG, PNG ou WebP (o resto, None)."""
    if b[:4] == b"%PDF":
        return "application/pdf"
    if b[:2] == b"\xff\xd8":
        return "image/jpeg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "image/webp"
    return None


SHORT_REQUEST = ("Responda de forma bem curta: o JSON numa linha só, sem espaços, só os campos com valor, a descrição com até "
                "30 caracteres e sem explicar nada.")
MSG_LIMIT = ("A resposta da IA passou do limite de tamanho dela no Home Assistant. No Claude: Configurações › Dispositivos e "
              "serviços › Anthropic › a tarefa de IA › engrenagem; desligue as configurações recomendadas e aumente o máximo "
              "de tokens da resposta (o raciocínio também gasta desse limite).")


def is_output_limit(e):
    return ai_errors.kind(getattr(e, "technical", "") or e) == ai_errors.ANSWER


def read_bank_statement(body):
    """O arquivo do extrato ou da fatura (OFX ou CSV), sem IA: as linhas para conferir, como as do Ler com IA. Nada
    dele fica guardado."""
    try:
        data = base64.b64decode(str(body.get("b64") or "").split(",", 1)[-1], validate=True)
    except (ValueError, TypeError):
        raise ValueError("Arquivo inválido.") from None
    read_data, d = bank_statement.read(data), store.load()
    bank = prompts.seen_bank({"banco": read_data["banco"], "banco_codigo": read_data["banco_codigo"]}, d)
    if not bank:  # o CSV não diz de que banco é: o cadastrado que aparece no nome do arquivo
        name, short = brasilapi._norm(body.get("nome")), lambda b: re.sub(r"\bbanco\b", "", brasilapi._norm(b.get("nome"))).strip()
        bank = next((str(b["nome"]) for b in d["bancos"] if len(short(b)) > 2 and short(b) in name), "")
    return {"lancamentos": [dict(x, banco=bank) for x in bank_statement.to_check(read_data)], "investimentos": []}


class NoAttachment(ValueError):
    """A IA não leu o arquivo; o texto tirado dele ainda pode servir."""


def _with_text(ask, files, text, pdf):
    try:
        return ask(files, text)
    except NoAttachment as e:
        extra = prompts.pdf_text(pdf) if pdf else ""
        if not extra:
            raise ValueError(str(e)) from None
        return ask([], (text + "\n" + extra).strip())


def ai_read(body):
    d = store.load()
    if not usage.is_ai_enabled(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    mode = body.get("modo") if body.get("modo") in ("caixa", "holerite", "invest") else "auto"
    photo = str(body.get("foto") or "")
    text = str(body.get("texto") or "").strip()
    # Digitalizar com IA manda as páginas fotografadas juntas (anexos); o resto, um arquivo só (anexo)
    attachments = body.get("anexos") if isinstance(body.get("anexos"), list) else [body.get("anexo") or {}]
    files = []  # [(bytes, mime)]
    if photo:
        if not (settings.RE_PHOTO.fullmatch(photo) and os.path.isfile(os.path.join(settings.PHOTOS, photo))):
            raise ValueError("A imagem não foi encontrada. Envie de novo.")
        with open(os.path.join(settings.PHOTOS, photo), "rb") as f:
            files.append((f.read(), "image/jpeg"))
    else:
        for attachment in attachments:
            if not (isinstance(attachment, dict) and attachment.get("b64")):
                continue
            try:
                b = base64.b64decode(str(attachment["b64"]).split(",", 1)[-1], validate=True)
            except (ValueError, TypeError):
                raise ValueError("Arquivo inválido.") from None
            m = attachment_mime(b)
            if not m:
                raise ValueError("Envie uma imagem (JPG, PNG ou WebP) ou um PDF.")
            files.append((b, m))
    if len(files) > 1 and any(m == "application/pdf" for _, m in files):
        raise ValueError("Envie um PDF por vez.")
    if files and files[0][1] == "application/pdf":  # fatura com senha: abre com a digitada ou as cadastradas
        files[0] = (pdf_passwords.open_pdf(files[0][0], body.get("senha"), body.get("guardar_senha") is True, body.get("nome_arquivo")), "application/pdf")
    raw, mime = files[0] if files else (None, None)
    if not raw and not text:
        raise ValueError("Envie uma imagem, um PDF ou cole um texto.")
    clear = prompts.ai_clean_cash if mode == "caixa" else prompts.ai_clean
    balances = mode == "auto" and bool(body.get("saldos"))
    investments_only = mode == "auto" and not balances and bool(body.get("so_invest"))
    person = str(body.get("pessoa") or "").strip()[:NAME] or None
    # o que veio do microfone conta como Falar no Uso da IA, como no InventarIA; o resto do jeito automático, como Ler com IA
    usage_kind = "fala" if body.get("fala") and mode != "holerite" and not raw else "saldos" if balances else "ler" if mode == "auto" else mode
    if settings.IA_MOCK:
        time.sleep(1.2)
        usage.record_usage(usage_kind, "ai_task.simulada", 1800, 600, len(files), 1.2, "ok")
        if mode == "holerite":
            return {"holerite": prompts.ai_clean_payslip(json.loads(json.dumps(prompts.AI_SIMULATED_PAYSLIP))), "entidade": "ai_task.simulada"}
        if mode == "auto":
            simple = investments_only and re.search(r"\d", text) and not re.search(r"apliquei|investi|aplica[çc]", text, re.I)
            yes = prompts.simulated_ai_balances(text, d, person) if balances or simple else prompts.simulated_ai_auto(text, "invest" if investments_only else body.get("dica"), d)
            r = prompts._balances_only(prompts.ai_clean_auto(json.loads(json.dumps(yes)), d), balances)
            if investments_only:
                r["lancamentos"] = []
            return dict(r, entidade="ai_task.simulada")
        return {"itens": clear(json.loads(json.dumps(prompts.AI_SIMULATED_CASH if mode == "caixa" else prompts.AI_SIMULATED)), d),
                "entidade": "ai_task.simulada"}
    compacts = [False]
    ent = requests.ai_entity(d, "fotos" if raw else "conversa")  # Com anexo, a IA de ler fotos e PDFs

    def call_fn(some, txt, before=""):
        """some: os arquivos deste pedido; before: o que já foi lido, quando ele continua uma resposta que não coube."""
        with_attachment = bool(some)
        instr = prompts.ia_prompt(d, mode, with_attachment, txt, balances, person, investments_only)
        if before:
            instr += "\n" + before
        if compacts[0]:
            instr += "\n" + SHORT_REQUEST
        if len(some) > 1:
            instr += "\nAs imagens anexadas são páginas do mesmo documento, em ordem: leia todas e não repita o que aparecer em duas."
        payload = {"task_name": "GerencIA: " + ("atualizar investimentos" if balances else "ler " + {"caixa": "lançamentos", "holerite": "recibo de pagamento", "auto": "lançamentos e investimentos"}.get(mode, "investimentos")),
                   "instructions": instr}
        e = requests.ai_entity(d, "fotos" if with_attachment else "conversa")
        if e:
            payload["entity_id"] = e
        res = requests.ai_call(usage_kind, payload, len(some), timeout=240, files=some)
        data = ((res or {}).get("service_response") or {}).get("data")
        if data is None:
            raise ValueError("A IA não devolveu resposta.")
        return data

    def ask(some, txt, before=""):
        try:
            return call_fn(some, txt, before)
        except home_assistant.HaError as e:
            if not is_output_limit(e):
                raise
            # a resposta passou do limite de tamanho da IA (no Claude, o máximo de tokens): de novo, pedindo curta
            settings.log("IA: a resposta passou do limite; tentando de novo, mais curta")
            compacts[0] = True
            try:
                return call_fn(some, txt, before)
            except home_assistant.HaError as e2:
                raise ValueError(MSG_LIMIT if is_output_limit(e2) else str(e2)) from None

    def ask_or_say(some, txt, before=""):
        """O erro da IA como a pessoa o lê; o PDF que ela não aceita vai de novo, só com o texto dele."""
        try:
            return ask(some, txt, before)
        except home_assistant.HaError as e:
            # O Claude e o Gemini do CorrerIA leem PDF: o erro é outro, dito como veio (o limite de uso e o Home Assistant parado também: pedir de novo
            # só com o texto não ajuda)
            if isinstance(e, requests.CentralError) or e.is_muted or ai_errors.is_quota(e.technical):
                raise ValueError(str(e)) from None
            raise NoAttachment(str(e) + (" Essa IA pode não aceitar PDF; tente um print da fatura." if mime == "application/pdf" else "")) from None

    if mode == "holerite":
        data = _with_text(ask_or_say, files, text, raw if mime == "application/pdf" else None)
        return {"holerite": prompts.ai_clean_payslip(prompts.extract_json(data)), "entidade": ent or "padrão do Home Assistant"}
    parts = [(some, text) for some in long_reading.pages(files)] if files else [([], t) for t in long_reading.text_parts(text)]
    try:
        data, missing = long_reading.read_all(parts, ask_or_say)
    except NoAttachment as e:
        extra = prompts.pdf_text(raw) if mime == "application/pdf" else ""
        if not extra:
            raise ValueError(str(e)) from None
        data, missing = long_reading.read_all([([], t) for t in long_reading.text_parts((text + "\n" + extra).strip())], ask_or_say)
    more = {"faltou": long_reading.notice(missing)} if missing else {}
    if mode == "auto":
        r = prompts._balances_only(prompts.ai_clean_auto(data, d), balances)
        if investments_only:
            r["lancamentos"] = []
        return dict(r, entidade=ent or "padrão do Home Assistant", **more)
    return {"itens": clear(data, d), "entidade": ent or "padrão do Home Assistant", **more}


# ---------------------------------------------------------------- ler benefícios com a IA (Mais › Benefícios)

def _attachments(body, several_pdf=False):
    """Os arquivos que a tela mandou (anexo ou anexos, em base64): [(bytes, mime)]; o PDF com senha abre com as cadastradas. several_pdf: a Conversa
    aceita vários PDFs junto com as fotos; a leitura dos benefícios, um PDF por vez."""
    item_list = body.get("anexos") if isinstance(body.get("anexos"), list) else [body.get("anexo") or {}]
    files = []
    for attachment in item_list:
        if not (isinstance(attachment, dict) and attachment.get("b64")):
            continue
        try:
            b = base64.b64decode(str(attachment["b64"]).split(",", 1)[-1], validate=True)
        except (ValueError, TypeError):
            raise ValueError("Arquivo inválido.") from None
        m = attachment_mime(b)
        if not m:
            raise ValueError("Envie uma imagem (JPG, PNG ou WebP) ou um PDF.")
        files.append((b, m))
    if not several_pdf and len(files) > 1 and any(m == "application/pdf" for _, m in files):
        raise ValueError("Envie um PDF por vez.")
    return [(pdf_passwords.open_pdf(b), m) if m == "application/pdf" else (b, m) for b, m in files]


def ai_task(d, usage_kind, name, instructions, files=(), timeout=240, usage_info=None):
    """Uma tarefa de IA com anexos (pelo caminho único, ia_chamar: a pasta media do Home Assistant ou, pelo CorrerIA, em
    base64). uso: a IA de qual uso (ai_entity); sem ele, a de fotos com anexo e a de conversar sem."""
    payload, research = {"task_name": name, "instructions": instructions}, False
    if usage_info == "pesquisa":
        research = requests.ai_research(d, payload)  # Pelo CorrerIA, com o pesquisar
    else:
        ent = requests.ai_entity(d, usage_info or ("fotos" if files else "conversa"))
        if ent:
            payload["entity_id"] = ent
    res = requests.ai_call(usage_kind, payload, len(files), timeout=timeout, files=files, do_research=research)
    data = ((res or {}).get("service_response") or {}).get("data")
    if data is None:
        raise ValueError("A IA não devolveu resposta.")
    return data


def _texto_da_pagina(url, page):
    """O texto de uma página que abriu. A que só se monta num navegador, pelo Leitor de página do CorrerIA."""
    diz_algo = lambda t: len(re.findall(r"[A-Za-zÀ-ÿ]", t)) >= 40
    text = subscription_tips.html_text(page)
    if page_browser.needs_browser(page):
        try:
            text = subscription_tips.html_text(page_browser.read(url))
        except page_browser.Unread as e:
            if not diz_algo(text):  # o pouco que a leitura simples trouxe continua valendo
                raise ValueError(f"{e} {'Ou tente' if e.reason == 'off' else 'Tente'} um print dela.") from None
    if not diz_algo(text):
        raise ValueError("A página não mostrou o texto. Tente um print dela.")
    return text


def _ai_source(body, label, empty=False):
    """O que a pessoa mandou para a IA ler: (dados, texto, anexos, endereço). O endereço da página vira o texto dela.
    vazio: pode não vir nada (a IA usa o que sabe, como os benefícios só com o banco e o nível)."""
    d = store.load()
    if not usage.is_ai_enabled(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    text = str(body.get("texto") or "").strip()
    files = _attachments(body)
    url = ""
    if text and not files and not re.search(r"\s", text):
        if re.fullmatch(r"(?i)(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?", text):  # o endereço sem o https://
            text = "https://" + text
        url = rate_opportunities.clean_url(text)
        if not url and re.match(r"(?i)[a-z]+:", text):
            raise ValueError("Cole um endereço que comece com https://.")
    if url:
        try:
            with investment_offers._open_url(url) as r:
                page = r.read(4 * 1024 * 1024).decode(r.headers.get_content_charset() or "utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            settings.log(f"{label}: não abriu", url, e)
            raise ValueError("Não consegui abrir a página. Tente um print dela.") from None
        text = _texto_da_pagina(url, page)
    if not files and not text and not empty:
        raise ValueError("Envie um print, uma foto ou um PDF, ou cole o texto ou o endereço da página.")
    if not savings_tips.is_ai_available(d):
        raise ValueError(settings.NO_AI + " Veja como configurar em Mais › Configurações › Integrações › IA.")
    return d, text, files, url

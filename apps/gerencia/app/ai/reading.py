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
from ai import prompts, requests_gerencia as requests, usage
from data import store
from helpers import pdf_passwords
from integrations import home_assistant, page_browser
from services import investment_offers, savings_tips
import settings

EXT_ANEXO = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def mime_anexo(b):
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


# a resposta da IA passou do limite de tamanho (no Claude do Home Assistant: "reached the output token limit")
_LIMITE_RE = re.compile(r"output token limit|max_tokens|maximum (number of )?tokens|token limit|limite de tokens", re.I)
PEDIDO_CURTO = ("Responda de forma bem curta: o JSON numa linha só, sem espaços, só os campos com valor, a descrição com até "
                "30 caracteres e sem explicar nada.")
MSG_LIMITE = ("A resposta da IA passou do limite de tamanho dela no Home Assistant. No Claude: Configurações › Dispositivos e "
              "serviços › Anthropic › a tarefa de IA › engrenagem; desligue as configurações recomendadas e aumente o máximo "
              "de tokens da resposta (o raciocínio também gasta desse limite).")


def e_limite_saida(e):
    return bool(_LIMITE_RE.search(getattr(e, "tecnico", "") or str(e)))


def extrato_ler(corpo):
    """O arquivo do extrato ou da fatura (OFX ou CSV), sem IA: as linhas para conferir, como as do Ler com IA. Nada
    dele fica guardado."""
    try:
        dados = base64.b64decode(str(corpo.get("b64") or "").split(",", 1)[-1], validate=True)
    except (ValueError, TypeError):
        raise ValueError("Arquivo inválido.") from None
    lido, d = bank_statement.ler(dados), store.ler()
    banco = prompts.banco_visto({"banco": lido["banco"], "banco_codigo": lido["banco_codigo"]}, d)
    if not banco:  # o CSV não diz de que banco é: o cadastrado que aparece no nome do arquivo
        nome, curto = brasilapi._norm(corpo.get("nome")), lambda b: re.sub(r"\bbanco\b", "", brasilapi._norm(b.get("nome"))).strip()
        banco = next((str(b["nome"]) for b in d["bancos"] if len(curto(b)) > 2 and curto(b) in nome), "")
    return {"lancamentos": [dict(x, banco=banco) for x in bank_statement.para_conferir(lido)], "investimentos": []}


def ia_ler(corpo):
    d = store.ler()
    if not usage.ia_ligada(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    modo = corpo.get("modo") if corpo.get("modo") in ("caixa", "holerite", "invest") else "auto"
    foto = str(corpo.get("foto") or "")
    texto = str(corpo.get("texto") or "").strip()[:12000]
    # Digitalizar com IA manda as páginas fotografadas juntas (anexos); o resto, um arquivo só (anexo)
    anexos = corpo.get("anexos") if isinstance(corpo.get("anexos"), list) else [corpo.get("anexo") or {}]
    arquivos = []  # [(bytes, mime)]
    if foto:
        if not (settings.RE_FOTO.fullmatch(foto) and os.path.isfile(os.path.join(settings.FOTOS, foto))):
            raise ValueError("A imagem não foi encontrada. Envie de novo.")
        with open(os.path.join(settings.FOTOS, foto), "rb") as f:
            arquivos.append((f.read(), "image/jpeg"))
    else:
        for anexo in anexos[:6]:
            if not (isinstance(anexo, dict) and anexo.get("b64")):
                continue
            try:
                b = base64.b64decode(str(anexo["b64"]).split(",", 1)[-1], validate=True)
            except (ValueError, TypeError):
                raise ValueError("Arquivo inválido.") from None
            m = mime_anexo(b)
            if not m:
                raise ValueError("Envie uma imagem (JPG, PNG ou WebP) ou um PDF.")
            arquivos.append((b, m))
    if len(arquivos) > 1 and any(m == "application/pdf" for _, m in arquivos):
        raise ValueError("Envie um PDF por vez.")
    if arquivos and arquivos[0][1] == "application/pdf":  # fatura com senha: abre com a digitada ou as cadastradas
        arquivos[0] = (pdf_passwords.abrir_pdf(arquivos[0][0], corpo.get("senha"), corpo.get("guardar_senha") is True, corpo.get("nome_arquivo")), "application/pdf")
    bruto, mime = arquivos[0] if arquivos else (None, None)
    if not bruto and not texto:
        raise ValueError("Envie uma imagem, um PDF ou cole um texto.")
    limpar = prompts.ia_limpar_caixa if modo == "caixa" else prompts.ia_limpar
    saldos = modo == "auto" and bool(corpo.get("saldos"))
    so_invest = modo == "auto" and not saldos and bool(corpo.get("so_invest"))
    pessoa = str(corpo.get("pessoa") or "").strip()[:60] or None
    # o que veio do microfone conta como Falar no Uso da IA, como no InventarIA; o resto do jeito automático, como Ler com IA
    tipo_uso = "fala" if corpo.get("fala") and modo != "holerite" and not bruto else "saldos" if saldos else "ler" if modo == "auto" else modo
    if settings.IA_MOCK:
        time.sleep(1.2)
        usage.registrar_uso(tipo_uso, "ai_task.simulada", 1800, 600, len(arquivos), 1.2, "ok")
        if modo == "holerite":
            return {"holerite": prompts.ia_limpar_holerite(json.loads(json.dumps(prompts.IA_SIMULADA_HOLERITE))), "entidade": "ai_task.simulada"}
        if modo == "auto":
            simples = so_invest and re.search(r"\d", texto) and not re.search(r"apliquei|investi|aplica[çc]", texto, re.I)
            sim = prompts.ia_simulada_saldos(texto, d, pessoa) if saldos or simples else prompts.ia_simulada_auto(texto, "invest" if so_invest else corpo.get("dica"), d)
            r = prompts._so_saldos(prompts.ia_limpar_auto(json.loads(json.dumps(sim)), d), saldos)
            if so_invest:
                r["lancamentos"] = []
            return dict(r, entidade="ai_task.simulada")
        return {"itens": limpar(json.loads(json.dumps(prompts.IA_SIMULADA_CAIXA if modo == "caixa" else prompts.IA_SIMULADA)), d),
                "entidade": "ai_task.simulada"}
    compacta = [False]
    ent = requests.ia_ent(d, "fotos" if bruto else "conversa")  # Com anexo, a IA de ler fotos e PDFs

    def chamar(com_anexo, txt):
        instr = prompts.ia_prompt(d, modo, com_anexo, txt, saldos, pessoa, so_invest)
        if compacta[0]:
            instr += "\n" + PEDIDO_CURTO
        if com_anexo and len(arquivos) > 1:
            instr += "\nAs imagens anexadas são páginas do mesmo documento, em ordem: leia todas e não repita o que aparecer em duas."
        payload = {"task_name": "GerencIA: " + ("atualizar investimentos" if saldos else "ler " + {"caixa": "lançamentos", "holerite": "recibo de pagamento", "auto": "lançamentos e investimentos"}.get(modo, "investimentos")),
                   "instructions": instr}
        e = requests.ia_ent(d, "fotos" if com_anexo else "conversa")
        if e:
            payload["entity_id"] = e
        res = requests.ia_chamar(tipo_uso, payload, len(arquivos) if com_anexo else 0, timeout=240, arquivos=arquivos if com_anexo else ())
        dados = ((res or {}).get("service_response") or {}).get("data")
        if dados is None:
            raise ValueError("A IA não devolveu resposta.")
        return dados

    try:
        try:
            dados = chamar(bool(bruto), texto)
        except home_assistant.ErroHA as e:
            if not e_limite_saida(e):
                raise
            # a resposta passou do limite de tamanho da IA (no Claude, o máximo de tokens): de novo, pedindo curta
            settings.log("IA: a resposta passou do limite; tentando de novo, mais curta")
            compacta[0] = True
            try:
                dados = chamar(bool(bruto), texto)
            except home_assistant.ErroHA as e2:
                raise ValueError(MSG_LIMITE if e_limite_saida(e2) else str(e2)) from None
    except home_assistant.ErroHA as e:
        # O Claude e o Gemini do CorrerIA leem PDF: o erro é outro, dito como veio (o limite de uso e o Home Assistant parado também: pedir de novo
        # só com o texto não ajuda)
        if isinstance(e, requests.ErroCentral) or str(e) in (home_assistant.IA_COTA, home_assistant.HA_MUDO):
            raise ValueError(str(e)) from None
        # IA que não aceita PDF: tenta de novo só com o texto tirado do arquivo
        extra = prompts.pdf_texto(bruto) if mime == "application/pdf" else ""
        if not extra:
            raise ValueError(str(e) + (" Essa IA pode não aceitar PDF; tente um print da fatura." if mime == "application/pdf" else "")) from None
        try:
            dados = chamar(False, (texto + "\n" + extra).strip())
        except home_assistant.ErroHA as e2:
            raise ValueError(str(e2)) from None
    if modo == "holerite":
        return {"holerite": prompts.ia_limpar_holerite(prompts.extrair_json(dados)), "entidade": ent or "padrão do Home Assistant"}
    if modo == "auto":
        r = prompts._so_saldos(prompts.ia_limpar_auto(prompts.extrair_json(dados), d), saldos)
        if so_invest:
            r["lancamentos"] = []
        return dict(r, entidade=ent or "padrão do Home Assistant")
    return {"itens": limpar(prompts.extrair_json(dados), d), "entidade": ent or "padrão do Home Assistant"}


# ---------------------------------------------------------------- ler benefícios com a IA (Mais › Benefícios)

def _anexos(corpo, maximo=4, varios_pdf=False):
    """Os arquivos que a tela mandou (anexo ou anexos, em base64): [(bytes, mime)]; o PDF com senha abre com as cadastradas. varios_pdf: a Conversa
    aceita vários PDFs junto com as fotos; a leitura dos benefícios, um PDF por vez."""
    lista = corpo.get("anexos") if isinstance(corpo.get("anexos"), list) else [corpo.get("anexo") or {}]
    arquivos = []
    for anexo in lista[:maximo]:
        if not (isinstance(anexo, dict) and anexo.get("b64")):
            continue
        try:
            b = base64.b64decode(str(anexo["b64"]).split(",", 1)[-1], validate=True)
        except (ValueError, TypeError):
            raise ValueError("Arquivo inválido.") from None
        m = mime_anexo(b)
        if not m:
            raise ValueError("Envie uma imagem (JPG, PNG ou WebP) ou um PDF.")
        arquivos.append((b, m))
    if not varios_pdf and len(arquivos) > 1 and any(m == "application/pdf" for _, m in arquivos):
        raise ValueError("Envie um PDF por vez.")
    return [(pdf_passwords.abrir_pdf(b), m) if m == "application/pdf" else (b, m) for b, m in arquivos]


def ia_tarefa(d, tipo_uso, nome, instrucoes, arquivos=(), timeout=240, uso=None):
    """Uma tarefa de IA com anexos (pelo caminho único, ia_chamar: a pasta media do Home Assistant ou, pelo CorrerIA, em
    base64). uso: a IA de qual uso (ia_ent); sem ele, a de fotos com anexo e a de conversar sem."""
    payload, pesq = {"task_name": nome, "instructions": instrucoes}, False
    if uso == "pesquisa":
        pesq = requests.ia_pesquisar(d, payload)  # Pelo CorrerIA, com o pesquisar
    else:
        ent = requests.ia_ent(d, uso or ("fotos" if arquivos else "conversa"))
        if ent:
            payload["entity_id"] = ent
    res = requests.ia_chamar(tipo_uso, payload, len(arquivos), timeout=timeout, arquivos=arquivos, pesquisar=pesq)
    dados = ((res or {}).get("service_response") or {}).get("data")
    if dados is None:
        raise ValueError("A IA não devolveu resposta.")
    return dados


def _texto_da_pagina(url, pagina):
    """O texto de uma página que abriu. A que só se monta num navegador, pelo Leitor de página do CorrerIA."""
    diz_algo = lambda t: len(re.findall(r"[A-Za-zÀ-ÿ]", t)) >= 40
    texto = subscription_tips.html_texto(pagina)
    if page_browser.needs_browser(pagina):
        try:
            texto = subscription_tips.html_texto(page_browser.read(url))
        except page_browser.Unread as e:
            if not diz_algo(texto):  # o pouco que a leitura simples trouxe continua valendo
                raise ValueError(f"{e} {'Ou tente' if e.reason == 'off' else 'Tente'} um print dela.") from None
    if not diz_algo(texto):
        raise ValueError("A página não mostrou o texto. Tente um print dela.")
    return texto


def _fonte_ia(corpo, rotulo, vazio=False):
    """O que a pessoa mandou para a IA ler: (dados, texto, anexos, endereço). O endereço da página vira o texto dela.
    vazio: pode não vir nada (a IA usa o que sabe, como os benefícios só com o banco e o nível)."""
    d = store.ler()
    if not usage.ia_ligada(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    texto = str(corpo.get("texto") or "").strip()[:20000]
    arquivos = _anexos(corpo)
    url = ""
    if texto and not arquivos and not re.search(r"\s", texto):
        if re.fullmatch(r"(?i)(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?", texto):  # o endereço sem o https://
            texto = "https://" + texto
        url = rate_opportunities.limpar_url(texto)
        if not url and re.match(r"(?i)[a-z]+:", texto):
            raise ValueError("Cole um endereço que comece com https://.")
    if url:
        try:
            with investment_offers._abrir_url(url) as r:
                pagina = r.read(4 * 1024 * 1024).decode(r.headers.get_content_charset() or "utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            settings.log(f"{rotulo}: não abriu", url, e)
            raise ValueError("Não consegui abrir a página. Tente um print dela.") from None
        texto = _texto_da_pagina(url, pagina)
    if not arquivos and not texto and not vazio:
        raise ValueError("Envie um print, uma foto ou um PDF, ou cole o texto ou o endereço da página.")
    if not savings_tips.ia_disponivel(d):
        raise ValueError(settings.SEM_IA + " Veja como configurar em Mais › Configurações › Integrações › IA.")
    return d, texto, arquivos, url

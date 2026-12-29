"""As faturas que chegam por e-mail."""
import base64
import os
import re
import secrets
import threading
import time
from shared import voice_input

from integrations import notify_gerencia as avisos
from integrations import mailbox
from services import calc
from integrations import emails
from helpers import locked_pdf
from ai import reading, usage
from data import backup, store
from helpers import pdf_passwords
from integrations import card_purchases, home_assistant, open_finance, unread_purchases
from services import savings_tips
import settings
from shared import ws_ha
from shared import misnamed_files
from shared import safe_files
import contextlib

# ---------------------------------------------------------------- rotina

# As faturas por e-mail. A integração IMAP do Home Assistant avisa cada e-mail novo (evento imap_content); o app escuta pelo WebSocket
# (emails.Escuta), pega o PDF (imap.fetch_part), abre com as senhas cadastradas e lê com a IA. A fatura lida espera a conferência na tela:
# nada é lançado sozinho. Fica no banco (o `faturas`) e os PDFs em /data/emails, fora das exportações; os mais velhos saem sozinhos.
EMAILS_PDF = os.path.join(settings.DATA_DIR, "emails")
EMAILS_MAX = 30          # os últimos e-mails com PDF guardados
EMAILS_VISTOS = 600      # os já recebidos, pelo número e pelo conteúdo (o Home Assistant manda o último de novo quando reinicia)
EMAIL_ESTADOS = ("lendo", "conferir", "senha", "erro", "fora", "feito", "ignorado")
RE_EMAIL_ID = re.compile(r"^[0-9a-f]{12}$")
EMAIL_SIMULADO = {}      # só com a IA simulada (testes e prévia): uid -> bytes do PDF
_trava_emails = threading.RLock()  # RLock: o email_resto lê e muda (o _email_mudar) com ela
_contas_imap = {"t": 0.0, "v": None}


def emails_ler():
    try:
        e = store.BANCO.ler("faturas")
    except (OSError, ValueError):
        e = {}
    if not isinstance(e, dict):
        e = {}
    itens = [x for x in e.get("itens") or [] if isinstance(x, dict) and RE_EMAIL_ID.match(str(x.get("id") or ""))
             and x.get("estado") in EMAIL_ESTADOS]
    vistos = [x for x in e.get("vistos") or [] if isinstance(x, str)][-EMAILS_VISTOS:]
    return {"itens": _sem_repetidos(itens), "vistos": vistos}


def _chave_item(x):
    return x.get("ck") or emails.chave_conteudo(x.get("entry"), x.get("de"), x.get("data"), x.get("assunto"), x.get("arquivo"))


# O mesmo e-mail guardado duas vezes (o aviso do Home Assistant e o Procurar faturas agora já deram números diferentes a ele): fica um só, o
# que andou mais (já lançado, para conferir…), e o PDF do outro sai
_ORDEM_ESTADO = {"feito": 0, "conferir": 1, "senha": 2, "lendo": 3, "fora": 4, "ignorado": 5, "erro": 6}


def _sem_repetidos(itens):
    melhor = {}
    for k, x in enumerate(itens):
        ck = _chave_item(x) if x.get("origem") not in backup.FORA_DO_EMAIL else ""
        if ck and (ck not in melhor or _ORDEM_ESTADO.get(x.get("estado"), 9) < _ORDEM_ESTADO.get(itens[melhor[ck]].get("estado"), 9)):
            melhor[ck] = k
    fica = set(melhor.values())
    out = []
    for k, x in enumerate(itens):
        ck = _chave_item(x) if x.get("origem") not in backup.FORA_DO_EMAIL else ""
        if not ck or k in fica:
            out.append(x)
        else:
            _email_apagar_pdf(x["id"])
    return out


def _emails_gravar(e):
    store.BANCO.gravar("faturas", e)


def _email_pdf(eid):
    return os.path.join(EMAILS_PDF, eid + ".pdf")


def _email_apagar_pdf(eid):
    with contextlib.suppress(OSError):
        os.remove(_email_pdf(eid))


def emails_carimbo():
    """Muda quando os e-mails ou os avisos do banco não entendidos mudam: a tela pede a lista de novo (pelo /api/rev, a cada 20 s)."""
    return f"{store.BANCO.vez('faturas')}{unread_purchases.stamp()}"


def _chegou_depois(it, vistas):
    """As linhas que entraram com a janela de conferir aberta (depois das `vistas`): os números delas."""
    n = len(((it.get("resultado") or {}).get("lancamentos")) or [])
    return set(range(vistas, n)) if it.get("origem") in backup.QUE_CRESCEM and isinstance(vistas, int) and not isinstance(vistas, bool) and 0 < vistas < n else set()


def email_fecha(eid, estado, vistas=None):
    """Lançada ou ignorada, e sai da conferência; a compra do cartão que a pessoa não viu fica."""
    with _trava_emails:
        it = next((x for x in emails_ler()["itens"] if x["id"] == eid), None)
        if it and it.get("estado") == "conferir" and _chegou_depois(it, vistas):
            return email_resto(eid, [], [], vistas=vistas)
        return _email_mudar(eid, estado=estado, erro="")


def email_resto(eid, lancamentos, investimentos, sem_fixo=False, vistas=None):
    """Lançou parte da fatura: ela fica para conferir só com as linhas que sobraram (os números delas na leitura). Sem
    nenhuma, está lançada. sem_fixo: o fixo do remetente já foi lançado, o resto não vai para ele."""
    idx = lambda v: {k for k in v if isinstance(k, int) and not isinstance(k, bool)} if isinstance(v, list) else set()  # noqa: E731
    with _trava_emails:  # lê e grava de uma vez: outra mudança no meio (a leitura que termina, outro Lançar) não se perde
        it = next((x for x in emails_ler()["itens"] if x["id"] == eid), None)
        if not it or it.get("estado") != "conferir" or not isinstance(it.get("resultado"), dict):
            raise ValueError("Esse e-mail não está mais aqui.")
        r = it["resultado"]
        li, ii = idx(lancamentos) | _chegou_depois(it, vistas), idx(investimentos)
        L = [x for k, x in enumerate(r.get("lancamentos") or []) if k in li]
        I = [x for k, x in enumerate(r.get("investimentos") or []) if k in ii]
        if not L and not I:
            return _email_mudar(eid, estado="feito", erro="")
        novo = dict(r, lancamentos=L, investimentos=I)
        if sem_fixo:
            novo["sem_fixo"] = True
        return _email_mudar(eid, se="conferir", resultado=novo)


def _email_mudar(eid, se=None, **campos):
    """Muda um e-mail guardado; lançado ou ignorado, o PDF e o que a IA leu saem. se: só muda se ainda estiver nesse
    estado (a leitura que termina depois de você lançar ou ignorar não volta o e-mail para conferir)."""
    with _trava_emails:
        e = emails_ler()
        it = next((x for x in e["itens"] if x["id"] == eid), None)
        if not it:
            raise ValueError("Esse e-mail não está mais aqui.")
        if se and it["estado"] != se:
            return dict(it)
        it.update(campos)
        if it["estado"] in ("feito", "ignorado"):
            it.pop("resultado", None)
            _email_apagar_pdf(eid)
        _emails_gravar(e)
        return dict(it)


def email_publico(it):
    """O que a tela vê de um e-mail (sem o id da conta nem o da mensagem)."""
    r = {k: it.get(k) or "" for k in ("id", "assunto", "data", "recebido_em", "arquivo", "estado", "erro")}
    r["origem"] = it["origem"] if it.get("origem") in backup.FORA_DO_EMAIL else "email"
    if r["origem"] in backup.FORA_DO_EMAIL:  # quem mandou, pelo nome da pessoa no Home Assistant
        r["de"], r["endereco"] = str(it.get("de") or ""), ""
    else:
        r["de"], r["endereco"] = emails.nome_remetente(it.get("de")), emails.endereco(it.get("de"))
    if it.get("estado") == "conferir":
        r["resultado"] = it.get("resultado") or {"lancamentos": [], "investimentos": []}
    return r


def _email_simulado():
    return settings.IA_MOCK and not os.environ.get("GERENCIA_HA_WS")


def contas_imap(forcar=False):
    """As contas de e-mail da integração IMAP do Home Assistant: [{"id", "nome", "ok"}] (None: não consegui ver)."""
    if _email_simulado():
        return [{"id": "imap-simulado", "nome": "ana@exemplo.com", "ok": True}]
    if not settings.TOKEN:
        return None
    if not forcar and _contas_imap["v"] is not None and time.time() - _contas_imap["t"] < 300:
        return _contas_imap["v"]
    try:
        r = ws_ha.perguntar(settings.HA_WS, settings.TOKEN, {"type": "config_entries/get", "domain": "imap"}) or []
        v = [{"id": str(x.get("entry_id") or ""), "nome": str(x.get("title") or "E-mail"), "ok": x.get("state") == "loaded"}
             for x in r if isinstance(x, dict) and x.get("domain", "imap") == "imap"]
    except Exception as e:  # noqa: BLE001
        settings.log("E-mail: não consegui ver as contas do Home Assistant:", e)
        v = None
    _contas_imap.update(t=time.time(), v=v)
    return v


def emails_estado(forcar=False):
    """Para a tela: ligado, se está escutando o Home Assistant, as contas de e-mail e os e-mails com PDF recebidos."""
    d = store.ler()
    ligado = d["ajustes"].get("email") is True and usage.ia_ligada(d)
    if ligado and ESCUTA and not ESCUTA.conectada:
        ESCUTA.acordar()
    return {"ligado": ligado,
            "conectada": ligado and (_email_simulado() or bool(ESCUTA and ESCUTA.conectada)),
            "contas": contas_imap(forcar) if ligado else None,
            "caixas": CAIXAS.publico() if ligado else [],
            "procura": dict(PROCURA),
            **({"compras": card_purchases.compras_estado(d, forcar)} if d["ajustes"].get("compras") is True else {}),
            **({"bancos": open_finance.BANCOS.estado()} if d["ajustes"].get("openfinance") is True else {}),
            "itens": open_finance.bancos_parados(d) + [email_publico(x) for x in emails_ler()["itens"] if not _email_nunca(x, d)]}


def emails_pendentes(d):
    """Os e-mails e as fotos pelo WhatsApp que o Início mostra nos Avisos (emailsPendentes na tela), para o CronologIA."""
    aj, ia = d["ajustes"], usage.ia_ligada(d)
    vale = {"celular": aj.get("compras") is True, "banco": aj.get("openfinance") is True, "email": ia and aj.get("email") is True,
            "whatsapp": ia and (aj.get("email") is True or aj.get("correria") is True)}
    if not any(vale.values()):
        return []
    return open_finance.bancos_parados(d) + [x for x in (email_publico(it) for it in emails_ler()["itens"] if not _email_nunca(it, d))
            if x["estado"] in ("conferir", "senha", "lendo", "erro") and vale[x["origem"]]]


def _email_nunca(it, d):
    """O e-mail é de um remetente marcado Nunca considerar (os que chegaram antes da regra somem também)."""
    if it.get("origem") in backup.FORA_DO_EMAIL:
        return False
    rg = emails.regra(it.get("de"), d["ajustes"].get("email_remetentes"))
    return bool(rg and rg["acao"] == "nunca")


def email_chegou(ev, avisar=True):
    """O evento imap_content (ou um e-mail achado pelo Procurar faturas agora): um e-mail com PDF fica guardado; o de
    fatura (do remetente cadastrado ou, sem nenhum, com fatura no assunto) é lido com a IA. Devolve o id guardado, ou
    None (sem PDF, desligado ou já visto)."""
    d = store.ler()
    aj = d["ajustes"]
    if aj.get("email") is not True or not usage.ia_ligada(d):
        return None
    parte, arquivo = emails.anexo_pdf(ev.get("parts"))
    if parte is None or not ev.get("uid") or not ev.get("entry_id"):
        return None
    k = emails.chave(ev)
    ck = emails.chave_conteudo(ev.get("entry_id"), ev.get("sender"), str(ev.get("date") or "")[:40], ev.get("subject"), arquivo)
    rg = emails.regra(ev.get("sender"), aj.get("email_remetentes"))
    fatura = emails.e_fatura(ev.get("sender"), ev.get("subject"), arquivo, aj.get("email_de"), aj.get("email_remetentes"))
    with _trava_emails:
        e = emails_ler()
        igual = next((x for x in e["itens"] if ck and _chave_item(x) == ck), None)
        if igual is not None and igual.get("estado") == "erro" and str(igual.get("uid")) != str(ev["uid"]):
            # o mesmo e-mail, que não deu para abrir pelo outro número: tenta por este
            igual.update(uid=str(ev["uid"]), parte=parte, chave=k, ck=ck, estado="lendo" if fatura else "fora", erro="")
            e["vistos"] = (e["vistos"] + [k])[-EMAILS_VISTOS:]
            _emails_gravar(e)
            refazer = igual["id"]
        elif k in e["vistos"] or (ck and (ck in e["vistos"] or igual is not None)):
            return None  # já visto, mesmo que com outro número
        else:
            refazer = None
            e["vistos"] = (e["vistos"] + [k] + ([ck] if ck else []))[-EMAILS_VISTOS:]
            if rg and rg["acao"] == "nunca":  # Nunca considerar: nem entra nos Recebidos
                _emails_gravar(e)
                settings.log(f"E-mail de {emails.endereco(ev.get('sender'))}: nunca considerar")
                return None
            it = {"id": secrets.token_hex(6), "chave": k, "ck": ck, "entry": str(ev["entry_id"]), "uid": str(ev["uid"]), "parte": parte,
                  "de": str(ev.get("sender") or "")[:200], "assunto": str(ev.get("subject") or "")[:200],
                  "data": str(ev.get("date") or "")[:25], "recebido_em": settings.agora_iso(), "arquivo": str(arquivo)[:120],
                  "estado": "lendo" if fatura else "fora", "erro": ""}
            e["itens"].insert(0, it)
            for velho in e["itens"][EMAILS_MAX:]:
                _email_apagar_pdf(velho["id"])
            e["itens"] = e["itens"][:EMAILS_MAX]
            _emails_gravar(e)
    if refazer:
        settings.log(f"E-mail de {emails.endereco(ev.get('sender'))}: lendo de novo, pelo número {ev['uid']}")
        if fatura:
            email_ler(refazer, avisar=avisar)
        return refazer
    settings.log(f"E-mail de {emails.endereco(it['de'])} com PDF:", "lendo a fatura" if fatura else "não é de fatura")
    if fatura:
        email_ler(it["id"], avisar=avisar)
    return it["id"]


# Procurar faturas agora: o Home Assistant só avisa os e-mails que chegam; para os que já estão na caixa de entrada, o app abre os mais
# novos pela ação imap.fetch. A integração IMAP numera os e-mails da pasta (o "uid" dela é o número da mensagem: 1 é o mais antigo), então o
# app acha o último e volta dali.
PROCURAR_N = 30           # os e-mails mais novos de cada conta
PROCURA = {"rodando": False, "vistos": 0, "total": 0, "pdfs": 0, "achados": 0, "erro": "", "etapa": "", "fim": None}
_trava_procura = threading.Lock()
CAIXA_SIMULADA = []       # só com a IA simulada: a caixa de entrada de mentira (testes e prévia)


def _imap_fetch(entry, n):
    """O e-mail número n da pasta (imap.fetch: remetente, assunto, data e as partes), ou None se não existe."""
    if _email_simulado():
        return dict(CAIXA_SIMULADA[n - 1]) if entry == "imap-simulado" and 1 <= n <= len(CAIXA_SIMULADA) else None
    try:
        res = home_assistant.ha_request("POST", "/services/imap/fetch?return_response", {"entry": entry, "uid": str(n)}, timeout=60)
    except home_assistant.ErroHA:
        return None
    r = (res or {}).get("service_response") or {}
    return r if isinstance(r, dict) and (r.get("subject") or r.get("sender") or r.get("date")) else None


def _ultimo_email(entry, palpite=1):
    """O número do e-mail mais novo: dobra a partir do palpite até passar do fim e depois divide ao meio (cada passo
    abre um e-mail; uns 30 passos para uma caixa de 20 mil). 0: a pasta está vazia."""
    a = max(1, int(palpite or 1))
    if _imap_fetch(entry, a):
        b = a * 2
        while b < 10 ** 7 and _imap_fetch(entry, b):
            a, b = b, b * 2
    else:
        if a == 1 or not _imap_fetch(entry, 1):
            return 0
        a, b = 1, a
    while b - a > 1:
        m = (a + b) // 2
        if _imap_fetch(entry, m):
            a = m
        else:
            b = m
    return a


def _procurar_um(ev):
    if emails.anexo_pdf(ev.get("parts"))[0] is None:
        return
    PROCURA["pdfs"] += 1
    eid = email_chegou(ev, avisar=False)
    it = next((x for x in emails_ler()["itens"] if x["id"] == eid), None) if eid else None
    if it and it["estado"] != "fora":
        PROCURA["achados"] += 1


def _procurar(contas):
    try:
        for c in contas:
            if CAIXAS.tem(c["id"]):  # A caixa de entrada aberta daqui
                PROCURA["etapa"] = f"Abrindo os e-mails de {c['nome']}…"
                for ev in CAIXAS.mais_novos(c["id"], PROCURAR_N, lambda: PROCURA.update(vistos=PROCURA["vistos"] + 1)):
                    _procurar_um(ev)
                continue
            PROCURA["etapa"] = f"Achando o e-mail mais novo de {c['nome']}…"
            numeros = [int(x["uid"]) for x in emails_ler()["itens"] if x.get("entry") == c["id"] and str(x.get("uid") or "").isdigit()]
            ultimo = _ultimo_email(c["id"], max(numeros or [1]))
            PROCURA["etapa"] = f"Abrindo os e-mails de {c['nome']}…"
            for n in range(ultimo, max(0, ultimo - PROCURAR_N), -1):
                r = _imap_fetch(c["id"], n)
                PROCURA["vistos"] += 1
                if not r or emails.anexo_pdf(r.get("parts"))[0] is None:
                    continue
                _procurar_um({"entry_id": c["id"], "uid": str(r.get("uid") or n), "sender": r.get("sender"), "subject": r.get("subject"),
                              "date": r.get("date"), "parts": r.get("parts")})
    except Exception as e:  # noqa: BLE001  (em segundo plano: o erro aparece no cartão)
        settings.log("E-mail: procurar faturas:", e)
        PROCURA["erro"] = str(e) if isinstance(e, (ValueError, home_assistant.ErroHA)) else "Não consegui procurar."
    finally:
        PROCURA.update(rodando=False, etapa="", fim=settings.agora_iso())
        settings.log("E-mail: procurar faturas:", PROCURA["vistos"], "e-mails abertos,", PROCURA["pdfs"], "com PDF,", PROCURA["achados"], "de fatura")


def email_procurar():
    """Procurar faturas agora (Mais › Configurações › Integrações › Faturas por e-mail): em segundo plano."""
    d = store.ler()
    if d["ajustes"].get("email") is not True or not usage.ia_ligada(d):
        raise ValueError("Ligue Ler as faturas do e-mail.")
    contas = [c for c in (contas_imap(forcar=True) or []) + CAIXAS.publico() if c.get("ok")]
    if not contas:
        raise ValueError("Nenhuma conta de e-mail funcionando.")
    with _trava_procura:
        if not PROCURA["rodando"]:
            PROCURA.update(rodando=True, vistos=0, total=PROCURAR_N * len(contas), pdfs=0, achados=0, erro="", etapa="Começando…", fim=None)
            threading.Thread(target=_procurar, args=(contas,), daemon=True).start()
    return emails_estado()


def _email_baixar(it):
    """Os bytes do PDF anexado: da caixa de entrada aberta daqui ou pela ação imap.fetch_part do Home Assistant."""
    if CAIXAS.tem(it["entry"]):
        bruto = CAIXAS.parte(it["entry"], it["uid"], it["parte"])
    elif settings.IA_MOCK and it["uid"] in EMAIL_SIMULADO:
        return EMAIL_SIMULADO[it["uid"]]
    else:
        res = home_assistant.ha_request("POST", "/services/imap/fetch_part?return_response", {"entry": it["entry"], "uid": it["uid"], "part": it["parte"]}, timeout=60)
        r = (res or {}).get("service_response") or {}
        bruto = emails.decodificar(r.get("part_data"), r.get("content_transfer_encoding"))
    if not bruto.startswith(b"%PDF"):
        raise ValueError("O anexo do e-mail não é um PDF.")
    return bruto


def email_ler(eid, avisar=True, se=None):
    """Pega o PDF do e-mail (guarda uma cópia), abre com as senhas cadastradas e lê com a IA: fica em conferir, senha
    (nenhuma senha cadastrada abriu) ou erro. Lida, avisa no celular de quem foi escolhido. se: só se ainda estiver nesse estado."""
    it = _email_mudar(eid, se=se, estado="lendo", erro="")
    if it["estado"] != "lendo":
        return it  # Lançada ou ignorada antes de a leitura começar
    try:
        if os.path.isfile(_email_pdf(eid)):
            with open(_email_pdf(eid), "rb") as f:
                bruto = f.read()
        else:
            bruto = _email_baixar(it)
            os.makedirs(EMAILS_PDF, exist_ok=True)
            with open(_email_pdf(eid), "wb") as f:
                f.write(bruto)
        r = reading.ia_ler({"modo": "auto", "dica": "caixa", "nome_arquivo": it["arquivo"],
                    "anexo": {"b64": "data:application/pdf;base64," + base64.b64encode(bruto).decode()}})
        lanc, invs = r.get("lancamentos") or [], r.get("investimentos") or []
        if not lanc and not invs:
            return _email_mudar(eid, se="lendo", estado="erro", erro="A IA não encontrou lançamentos neste PDF.")
        it = _email_mudar(eid, se="lendo", estado="conferir", resultado={"lancamentos": lanc, "investimentos": invs})
    except pdf_passwords.ErroSenhaPdf as e:
        return _email_mudar(eid, se="lendo", estado="senha", erro=str(e))
    except Exception as e:  # noqa: BLE001  (lendo em segundo plano: qualquer erro vira o aviso do e-mail)
        settings.log("E-mail:", e)
        msg = str(e) if isinstance(e, (ValueError, home_assistant.ErroHA, voice_input.ErroVoz)) else ""
        return _email_mudar(eid, se="lendo", estado="erro", erro=msg or "Não consegui ler.")
    if avisar and it["estado"] == "conferir":
        avisar_fatura(it)
    return it


def email_ler_depois(eid, se=None):
    """Ler de novo (ou ler um que não parecia fatura) sem segurar a tela: a IA pode levar um minuto. se: só se ainda estiver nesse estado,
    porque a fatura pode ter sido lançada enquanto a senha era testada."""
    with _trava_emails:  # olha e muda de uma vez
        if se and not any(x["id"] == eid and x["estado"] == se for x in emails_ler()["itens"]):
            return
        _email_mudar(eid, estado="lendo", erro="")
    threading.Thread(target=email_ler, args=(eid,), kwargs={"se": "lendo"}, daemon=True).start()


def reler_emails_com_senha():
    """Uma senha nova pode abrir as faturas que esperavam a senha: as que alguma senha cadastrada abre são lidas de
    novo (as outras continuam esperando, sem piscar "lendo"). Com a IA desligada, nada."""
    if not usage.ia_ligada(store.ler()):
        return
    cadastradas = [x["senha"] for x in pdf_passwords.senhas_pdf()]
    for it in emails_ler()["itens"]:
        if it["estado"] != "senha" or not cadastradas:
            continue
        try:
            with open(_email_pdf(it["id"]), "rb") as f:
                locked_pdf.abrir(f.read(), cadastradas)
        except (OSError, locked_pdf.SenhaErrada, locked_pdf.PdfInvalido):
            continue
        email_ler_depois(it["id"], se="senha")


def email_pdf_arquivo(eid):
    """O PDF de um e-mail recebido, como arquivo: (bytes, tipo, nome). O nome é o do anexo, só com letras, números e - _."""
    if not RE_EMAIL_ID.match(str(eid or "")) or not os.path.isfile(_email_pdf(eid)):
        raise ValueError("O PDF desse e-mail não está mais aqui.")
    it = next((x for x in emails_ler()["itens"] if x["id"] == eid), {})
    nome = re.sub(r"[^\w.-]+", "-", str(it.get("arquivo") or "fatura.pdf"), flags=re.ASCII).strip("-.") or "fatura"
    with open(_email_pdf(eid), "rb") as f:
        return f.read(), "application/pdf", nome if nome.lower().endswith(".pdf") else nome + ".pdf"


def email_pdf_b64(eid):
    if not RE_EMAIL_ID.match(str(eid or "")) or not os.path.isfile(_email_pdf(eid)):
        raise ValueError("O PDF desse e-mail não está mais aqui.")
    it = next((x for x in emails_ler()["itens"] if x["id"] == eid), {})
    with open(_email_pdf(eid), "rb") as f:
        return {"b64": "data:application/pdf;base64," + base64.b64encode(f.read()).decode(), "nome": it.get("arquivo") or "fatura.pdf"}


def _resumo_fatura(it):
    # o pagamento da própria fatura não conta (fica desmarcado na conferência)
    lanc = calc.sem_pagamentos_fatura((it.get("resultado") or {}).get("lancamentos") or [])
    total = sum(float(x.get("valor") or 0) * (1 if x.get("tipo") == "despesa" else -1) for x in lanc if isinstance(x, dict))
    n = len(lanc) or len((it.get("resultado") or {}).get("investimentos") or [])
    txt = f"{n} {'lançamento' if n == 1 else 'lançamentos'}" if lanc else f"{n} {'investimento' if n == 1 else 'investimentos'}"
    return txt + (f" · {calc.fmt_brl(total)}" if lanc and total > 0 else "")


def avisar_fatura(it):
    """A fatura lida vai para os celulares de quem foi escolhido (Mais › Configurações › Opções)."""
    aj = store.ler()["ajustes"]
    if aj.get("email_aviso") is not True or not aj.get("email_para"):
        return 0
    try:
        alvos = []
        for pessoa in savings_tips.AVISOS.pessoas():
            if pessoa["id"] in aj["email_para"]:
                alvos += [c for c in pessoa["celulares"] if c not in alvos]
    except Exception as e:  # noqa: BLE001
        settings.log("Aviso de fatura: não consegui ver as pessoas da casa:", e)
        return 0
    texto = avisos.texto_faturas([{"de": emails.nome_remetente(it.get("de")), "resumo": _resumo_fatura(it)}])
    return savings_tips.AVISOS.enviar(alvos, texto, "gerencia-email-" + it["id"], grupo="gerencia-email", canal="Faturas do e-mail") if alvos else 0


def email_simular(c):
    """Só com a IA simulada (testes e prévia): um e-mail com PDF chega como se viesse do Home Assistant."""
    if not settings.IA_MOCK:
        raise ValueError("Só nos testes.")
    try:
        b = base64.b64decode(str(c.get("b64") or "").split(",", 1)[-1], validate=True)
    except (ValueError, TypeError):
        raise ValueError("Arquivo inválido.") from None
    uid = str(len(EMAIL_SIMULADO) + 1)
    EMAIL_SIMULADO[uid] = b
    arquivo = str(c.get("arquivo") or "fatura.pdf")
    ev = {"entry_id": "imap-simulado", "uid": uid, "sender": str(c.get("de") or ""), "subject": str(c.get("assunto") or ""),
          "date": settings.agora_iso(), "parts": {"0": {"content_type": "text/plain"}, "1": {"content_type": "application/pdf", "filename": arquivo}}}
    if c.get("caixa"):  # já estava na caixa de entrada: o Procurar faturas agora acha
        CAIXA_SIMULADA.append(ev)
        return {"ok": True, "numero": len(CAIXA_SIMULADA)}
    threading.Thread(target=email_chegou, args=(ev,), daemon=True).start()
    return {"ok": True}


def _email_ligado():
    d = store.ler()
    return d["ajustes"].get("email") is True and usage.ia_ligada(d)


ESCUTA = emails.Escuta(settings.HA_WS, settings.TOKEN, email_chegou, _email_ligado, settings.log) if settings.TOKEN else None
# Sem o Home Assistant, a caixa de entrada aberta daqui, com a senha de app digitada na tela (mailbox.py)
CAIXAS_ARQ = os.path.join(settings.DATA_DIR, "caixa_email.json")
misnamed_files.take_back(CAIXAS_ARQ, os.path.join(settings.DATA_DIR, "mailbox.json"), mailbox.join_accounts, log=settings.log)
CAIXAS = mailbox.Caixas(CAIXAS_ARQ, lambda t: safe_files.gravar(CAIXAS.arq, t, 0o600), settings.log)


def caixa_mudar(c):
    """O cartão Faturas por e-mail: liga uma conta (ou troca a senha dela), ou tira."""
    if c.get("tirar"):
        CAIXAS.tirar(str(c["tirar"]))
    else:
        CAIXAS.ligar(c)
    return emails_estado()

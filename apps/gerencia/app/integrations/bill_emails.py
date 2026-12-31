"""As faturas que chegam por e-mail."""
import base64
import os
import re
import secrets
import threading
import time
from shared import voice_input

from integrations import notify_gerencia as notices
from integrations import mailbox
from services import calc
from integrations import emails
from helpers import locked_pdf
from ai import reading, usage
from data import backup, store
from helpers import pdf_passwords
from integrations import card_purchases, home_assistant, open_finance, unread_purchases
from services import savings_tips
from services.number_options import NUMBERS
import settings
from shared import house_numbers
from shared import ws_ha
from shared import misnamed_files
from shared import safe_files
import contextlib

# ---------------------------------------------------------------- rotina

# As faturas por e-mail. A integração IMAP do Home Assistant avisa cada e-mail novo (evento imap_content); o app escuta pelo WebSocket
# (emails.Escuta), pega o PDF (imap.fetch_part), abre com as senhas cadastradas e lê com a IA. A fatura lida espera a conferência na tela:
# nada é lançado sozinho. Fica no banco (o `faturas`) e os PDFs em /data/emails, fora das exportações. O que espera a pessoa fica até ela resolver.
EMAILS_PDF = os.path.join(settings.DATA_DIR, "emails")
SEEN_EMAILS = 600      # os já recebidos, pelo número e pelo conteúdo (o Home Assistant manda o último de novo quando reinicia)
EMAIL_STATES = ("lendo", "conferir", "senha", "erro", "fora", "feito", "ignorado")
SETTLED = ("fora", "feito", "ignorado")  # os que não esperam ninguém: só estes saem, os mais velhos primeiro
RE_EMAIL_ID = re.compile(r"^[0-9a-f]{12}$")
SIMULATED_EMAIL = {}      # só com a IA simulada (testes e prévia): uid -> bytes do PDF
_emails_lock = threading.RLock()  # RLock: o email_rest lê e muda (o _email_change) com ela
_imap_accounts = {"t": 0.0, "v": None}


def read_emails():
    try:
        e = store.DATABASE.read("faturas")
    except (OSError, ValueError):
        e = {}
    if not isinstance(e, dict):
        e = {}
    items = [x for x in e.get("itens") or [] if isinstance(x, dict) and RE_EMAIL_ID.match(str(x.get("id") or ""))
             and x.get("estado") in EMAIL_STATES]
    seen_items = [x for x in e.get("vistos") or [] if isinstance(x, str)][-SEEN_EMAILS:]
    return {"itens": _dedupe(items), "vistos": seen_items}


def _item_key(x):
    return x.get("ck") or emails.content_key(x.get("entry"), x.get("de"), x.get("data"), x.get("assunto"), x.get("arquivo"))


# O mesmo e-mail guardado duas vezes (o aviso do Home Assistant e o Procurar faturas agora já deram números diferentes a ele): fica um só, o
# que andou mais (já lançado, para conferir…), e o PDF do outro sai
_STATE_ORDER = {"feito": 0, "conferir": 1, "senha": 2, "lendo": 3, "fora": 4, "ignorado": 5, "erro": 6}


def _dedupe(items):
    best = {}
    for k, x in enumerate(items):
        ck = _item_key(x) if x.get("origem") not in backup.OUTSIDE_EMAIL else ""
        if ck and (ck not in best or _STATE_ORDER.get(x.get("estado"), 9) < _STATE_ORDER.get(items[best[ck]].get("estado"), 9)):
            best[ck] = k
    stays = set(best.values())
    out = []
    for k, x in enumerate(items):
        ck = _item_key(x) if x.get("origem") not in backup.OUTSIDE_EMAIL else ""
        if not ck or k in stays:
            out.append(x)
        else:
            _email_delete_pdf(x["id"])
    return out


def _write_emails(e):
    store.DATABASE.write("faturas", e)


def keep_latest(e):
    """Tira os já resolvidos que passam do que a casa escolheu guardar (0: todos), com o PDF. O que falta conferir nunca sai."""
    keep, settled, stay = house_numbers.get(NUMBERS, store.load()["ajustes"], "email_guardar"), 0, []
    for x in e["itens"]:  # do mais novo ao mais velho
        settled += x.get("estado") in SETTLED
        if x.get("estado") in SETTLED and keep and settled > keep:
            _email_delete_pdf(x["id"])
        else:
            stay.append(x)
    e["itens"] = stay


def _email_pdf(eid):
    return os.path.join(EMAILS_PDF, eid + ".pdf")


def _email_delete_pdf(eid):
    with contextlib.suppress(OSError):
        os.remove(_email_pdf(eid))


def emails_stamp():
    """Muda quando os e-mails ou os avisos do banco não entendidos mudam: a tela pede a lista de novo (pelo /api/rev, a cada 20 s)."""
    return f"{store.DATABASE.occasion('faturas')}{unread_purchases.stamp()}"


def _arrived_after(it, sights):
    """As linhas que entraram com a janela de conferir aberta (depois das `vistas`): os números delas."""
    n = len(((it.get("resultado") or {}).get("lancamentos")) or [])
    return set(range(sights, n)) if it.get("origem") in backup.THAT_GROW and isinstance(sights, int) and not isinstance(sights, bool) and 0 < sights < n else set()


def email_close(eid, state, sights=None):
    """Lançada ou ignorada, e sai da conferência; a compra do cartão que a pessoa não viu fica."""
    with _emails_lock:
        it = next((x for x in read_emails()["itens"] if x["id"] == eid), None)
        if it and it.get("estado") == "conferir" and _arrived_after(it, sights):
            return email_rest(eid, [], [], sights=sights)
        return _email_change(eid, estado=state, erro="")


def email_rest(eid, entries, investments, no_recurring=False, sights=None):
    """Lançou parte da fatura: ela fica para conferir só com as linhas que sobraram (os números delas na leitura). Sem
    nenhuma, está lançada. sem_fixo: o fixo do remetente já foi lançado, o resto não vai para ele."""
    idx = lambda v: {k for k in v if isinstance(k, int) and not isinstance(k, bool)} if isinstance(v, list) else set()  # noqa: E731
    with _emails_lock:  # lê e grava de uma vez: outra mudança no meio (a leitura que termina, outro Lançar) não se perde
        it = next((x for x in read_emails()["itens"] if x["id"] == eid), None)
        if not it or it.get("estado") != "conferir" or not isinstance(it.get("resultado"), dict):
            raise ValueError("Esse e-mail não está mais aqui.")
        r = it["resultado"]
        li, ii = idx(entries) | _arrived_after(it, sights), idx(investments)
        L = [x for k, x in enumerate(r.get("lancamentos") or []) if k in li]
        I = [x for k, x in enumerate(r.get("investimentos") or []) if k in ii]
        if not L and not I:
            return _email_change(eid, estado="feito", erro="")
        new_item = dict(r, lancamentos=L, investimentos=I)
        if no_recurring:
            new_item["sem_fixo"] = True
        return _email_change(eid, se="conferir", resultado=new_item)


def _email_change(eid, se=None, **fields):
    """Muda um e-mail guardado; lançado ou ignorado, o PDF e o que a IA leu saem. se: só muda se ainda estiver nesse
    estado (a leitura que termina depois de você lançar ou ignorar não volta o e-mail para conferir)."""
    with _emails_lock:
        e = read_emails()
        it = next((x for x in e["itens"] if x["id"] == eid), None)
        if not it:
            raise ValueError("Esse e-mail não está mais aqui.")
        if se and it["estado"] != se:
            return dict(it)
        it.update(fields)
        if it["estado"] in ("feito", "ignorado"):
            it.pop("resultado", None)
            _email_delete_pdf(eid)
        _write_emails(e)
        return dict(it)


def public_email(it):
    """O que a tela vê de um e-mail (sem o id da conta nem o da mensagem)."""
    r = {k: it.get(k) or "" for k in ("id", "assunto", "data", "recebido_em", "arquivo", "estado", "erro")}
    r["origem"] = it["origem"] if it.get("origem") in backup.OUTSIDE_EMAIL else "email"
    if r["origem"] in backup.OUTSIDE_EMAIL:  # quem mandou, pelo nome da pessoa no Home Assistant
        r["de"], r["endereco"] = str(it.get("de") or ""), ""
    else:
        r["de"], r["endereco"] = emails.sender_name(it.get("de")), emails.address(it.get("de"))
    if it.get("estado") == "conferir":
        r["resultado"] = it.get("resultado") or {"lancamentos": [], "investimentos": []}
    return r


def _simulated_email():
    return settings.IA_MOCK and not os.environ.get("GERENCIA_HA_WS")


def imap_accounts(force=False):
    """As contas de e-mail da integração IMAP do Home Assistant: [{"id", "nome", "ok"}] (None: não consegui ver)."""
    if _simulated_email():
        return [{"id": "imap-simulado", "nome": "ana@exemplo.com", "ok": True}]
    if not settings.TOKEN:
        return None
    if not force and _imap_accounts["v"] is not None and time.time() - _imap_accounts["t"] < 300:
        return _imap_accounts["v"]
    try:
        r = ws_ha.ask(settings.HA_WS, settings.TOKEN, {"type": "config_entries/get", "domain": "imap"}) or []
        v = [{"id": str(x.get("entry_id") or ""), "nome": str(x.get("title") or "E-mail"), "ok": x.get("state") == "loaded"}
             for x in r if isinstance(x, dict) and x.get("domain", "imap") == "imap"]
    except Exception as e:  # noqa: BLE001
        settings.log("E-mail: não consegui ver as contas do Home Assistant:", e)
        v = None
    _imap_accounts.update(t=time.time(), v=v)
    return v


def emails_state(force=False):
    """Para a tela: ligado, se está escutando o Home Assistant, as contas de e-mail e os e-mails com PDF recebidos."""
    d = store.load()
    is_enabled = d["ajustes"].get("email") is True and usage.is_ai_enabled(d)
    if is_enabled and LISTENING and not LISTENING.is_connected:
        LISTENING.wake_up()
    return {"ligado": is_enabled,
            "conectada": is_enabled and (_simulated_email() or bool(LISTENING and LISTENING.is_connected)),
            "contas": imap_accounts(force) if is_enabled else None,
            "caixas": MAILBOXES.public_item() if is_enabled else [],
            "procura": dict(SEARCH),
            **({"compras": card_purchases.shopping_state(d, force)} if d["ajustes"].get("compras") is True else {}),
            **({"bancos": open_finance.BANKS_OPEN_FINANCE.state()} if d["ajustes"].get("openfinance") is True else {}),
            "itens": open_finance.stalled_banks(d) + [public_email(x) for x in read_emails()["itens"] if not _email_never(x, d)]}


def _origins_on(d):
    """De onde vem cada papel para conferir, e se a opção dele está ligada (o pendingEmails da tela)."""
    aj, ia = d["ajustes"], usage.is_ai_enabled(d)
    return {"celular": aj.get("compras") is True, "banco": aj.get("openfinance") is True, "email": ia and aj.get("email") is True,
            "whatsapp": ia and (aj.get("email") is True or aj.get("correria") is True)}


def pending_emails(d):
    """Os e-mails e as fotos pelo WhatsApp que o Início mostra nos Avisos (pending_emails na tela), para o CronologIA."""
    is_valid = _origins_on(d)
    if not any(is_valid.values()):
        return []
    return open_finance.stalled_banks(d) + [x for x in (public_email(it) for it in read_emails()["itens"] if not _email_never(it, d))
            if x["estado"] in ("conferir", "senha", "lendo", "erro") and is_valid[x["origem"]]]


def _email_never(it, d):
    """O e-mail é de um remetente marcado Nunca considerar (os que chegaram antes da regra somem também)."""
    if it.get("origem") in backup.OUTSIDE_EMAIL:
        return False
    rg = emails.rule_def(it.get("de"), d["ajustes"].get("email_remetentes"))
    return bool(rg and rg["acao"] == "nunca")


def email_arrived(ev, notify=True):
    """O evento imap_content (ou um e-mail achado pelo Procurar faturas agora): um e-mail com PDF fica guardado; o de
    fatura (do remetente cadastrado ou, sem nenhum, com fatura no assunto) é lido com a IA. Devolve o id guardado, ou
    None (sem PDF, desligado ou já visto)."""
    d = store.load()
    aj = d["ajustes"]
    if aj.get("email") is not True or not usage.is_ai_enabled(d):
        return None
    part, file = emails.pdf_attachment(ev.get("parts"))
    if part is None or not ev.get("uid") or not ev.get("entry_id"):
        return None
    k = emails.key(ev)
    ck = emails.content_key(ev.get("entry_id"), ev.get("sender"), str(ev.get("date") or "")[:40], ev.get("subject"), file)
    rg = emails.rule_def(ev.get("sender"), aj.get("email_remetentes"))
    statement = emails.is_statement(ev.get("sender"), ev.get("subject"), file, aj.get("email_de"), aj.get("email_remetentes"))
    with _emails_lock:
        e = read_emails()
        is_equal = next((x for x in e["itens"] if ck and _item_key(x) == ck), None)
        if is_equal is not None and is_equal.get("estado") == "erro" and str(is_equal.get("uid")) != str(ev["uid"]):
            # o mesmo e-mail, que não deu para abrir pelo outro número: tenta por este
            is_equal.update(uid=str(ev["uid"]), parte=part, chave=k, ck=ck, estado="lendo" if statement else "fora", erro="")
            e["vistos"] = (e["vistos"] + [k])[-SEEN_EMAILS:]
            _write_emails(e)
            redo = is_equal["id"]
        elif k in e["vistos"] or (ck and (ck in e["vistos"] or is_equal is not None)):
            return None  # já visto, mesmo que com outro número
        else:
            redo = None
            e["vistos"] = (e["vistos"] + [k] + ([ck] if ck else []))[-SEEN_EMAILS:]
            if rg and rg["acao"] == "nunca":  # Nunca considerar: nem entra nos Recebidos
                _write_emails(e)
                settings.log(f"E-mail de {emails.address(ev.get('sender'))}: nunca considerar")
                return None
            it = {"id": secrets.token_hex(6), "chave": k, "ck": ck, "entry": str(ev["entry_id"]), "uid": str(ev["uid"]), "parte": part,
                  "de": str(ev.get("sender") or "")[:200], "assunto": str(ev.get("subject") or "")[:200],
                  "data": str(ev.get("date") or "")[:25], "recebido_em": settings.now_iso(), "arquivo": str(file)[:120],
                  "estado": "lendo" if statement else "fora", "erro": ""}
            e["itens"].insert(0, it)
            keep_latest(e)
            _write_emails(e)
    if redo:
        settings.log(f"E-mail de {emails.address(ev.get('sender'))}: lendo de novo, pelo número {ev['uid']}")
        if statement:
            email_read(redo, notify=notify)
        return redo
    settings.log(f"E-mail de {emails.address(it['de'])} com PDF:", "lendo a fatura" if statement else "não é de fatura")
    if statement:
        email_read(it["id"], notify=notify)
    return it["id"]


# Procurar faturas agora: o Home Assistant só avisa os e-mails que chegam; para os que já estão na caixa de entrada, o app abre os mais
# novos pela ação imap.fetch. A integração IMAP numera os e-mails da pasta (o "uid" dela é o número da mensagem: 1 é o mais antigo), então o
# app acha o último e volta dali.
SEARCH_N = 30           # os e-mails mais novos de cada conta
SEARCH = {"rodando": False, "vistos": 0, "total": 0, "pdfs": 0, "achados": 0, "erro": "", "etapa": "", "fim": None}
_search_lock = threading.Lock()
SIMULATED_INBOX = []       # só com a IA simulada: a caixa de entrada de mentira (testes e prévia)


def _imap_fetch(entry, n):
    """O e-mail número n da pasta (imap.fetch: remetente, assunto, data e as partes), ou None se não existe."""
    if _simulated_email():
        return dict(SIMULATED_INBOX[n - 1]) if entry == "imap-simulado" and 1 <= n <= len(SIMULATED_INBOX) else None
    try:
        res = home_assistant.ha_request("POST", "/services/imap/fetch?return_response", {"entry": entry, "uid": str(n)}, timeout=60)
    except home_assistant.HaError as e:
        if e.said is None:  # não respondeu: não é o fim da pasta, e a procura diz isso em vez de acabar sem nada
            raise
        return None
    r = (res or {}).get("service_response") or {}
    return r if isinstance(r, dict) and (r.get("subject") or r.get("sender") or r.get("date")) else None


def _last_email(entry, guess=1):
    """O número do e-mail mais novo: dobra a partir do palpite até passar do fim e depois divide ao meio (cada passo
    abre um e-mail; uns 30 passos para uma caixa de 20 mil). 0: a pasta está vazia."""
    a = max(1, int(guess or 1))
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


def _search_one(ev):
    if emails.pdf_attachment(ev.get("parts"))[0] is None:
        return
    SEARCH["pdfs"] += 1
    eid = email_arrived(ev, notify=False)
    it = next((x for x in read_emails()["itens"] if x["id"] == eid), None) if eid else None
    if it and it["estado"] != "fora":
        SEARCH["achados"] += 1


def _search_account(c):
    if MAILBOXES.has(c["id"]):  # A caixa de entrada aberta daqui
        SEARCH["etapa"] = f"Abrindo os e-mails de {c['nome']}…"
        for ev in MAILBOXES.newest_items(c["id"], SEARCH_N, lambda: SEARCH.update(vistos=SEARCH["vistos"] + 1)):
            _search_one(ev)
        return
    SEARCH["etapa"] = f"Achando o e-mail mais novo de {c['nome']}…"
    numbers = [int(x["uid"]) for x in read_emails()["itens"] if x.get("entry") == c["id"] and str(x.get("uid") or "").isdigit()]
    last = _last_email(c["id"], max(numbers or [1]))
    SEARCH["etapa"] = f"Abrindo os e-mails de {c['nome']}…"
    for n in range(last, max(0, last - SEARCH_N), -1):
        r = _imap_fetch(c["id"], n)
        SEARCH["vistos"] += 1
        if not r or emails.pdf_attachment(r.get("parts"))[0] is None:
            continue
        _search_one({"entry_id": c["id"], "uid": str(r.get("uid") or n), "sender": r.get("sender"), "subject": r.get("subject"),
                      "date": r.get("date"), "parts": r.get("parts")})


def _search_for(accounts):
    try:
        for c in accounts:
            try:
                _search_account(c)
            except Exception as e:  # noqa: BLE001  (em segundo plano: o erro aparece no cartão, e a conta seguinte não espera por esta)
                settings.log("E-mail: procurar faturas:", c["nome"], e)
                said = str(e) if isinstance(e, (ValueError, home_assistant.HaError)) else "Não consegui procurar."
                SEARCH["erro"] = SEARCH["erro"] or (said if len(accounts) == 1 else f"{c['nome']}: {said}")
    finally:
        SEARCH.update(rodando=False, etapa="", fim=settings.now_iso())
        settings.log("E-mail: procurar faturas:", SEARCH["vistos"], "e-mails abertos,", SEARCH["pdfs"], "com PDF,", SEARCH["achados"], "de fatura")


def email_search():
    """Procurar faturas agora (Mais › Configurações › Integrações › Faturas por e-mail): em segundo plano."""
    d = store.load()
    if d["ajustes"].get("email") is not True or not usage.is_ai_enabled(d):
        raise ValueError("Ligue Ler as faturas do e-mail.")
    accounts = [c for c in (imap_accounts(force=True) or []) + MAILBOXES.public_item() if c.get("ok")]
    if not accounts:
        raise ValueError("Nenhuma conta de e-mail funcionando.")
    with _search_lock:
        if not SEARCH["rodando"]:
            SEARCH.update(rodando=True, vistos=0, total=SEARCH_N * len(accounts), pdfs=0, achados=0, erro="", etapa="Começando…", fim=None)
            threading.Thread(target=_search_for, args=(accounts,), daemon=True).start()
    return emails_state()


def _email_download(it):
    """Os bytes do PDF anexado: da caixa de entrada aberta daqui ou pela ação imap.fetch_part do Home Assistant."""
    if MAILBOXES.has(it["entry"]):
        raw = MAILBOXES.part(it["entry"], it["uid"], it["parte"])
    elif settings.IA_MOCK and it["uid"] in SIMULATED_EMAIL:
        return SIMULATED_EMAIL[it["uid"]]
    else:
        res = home_assistant.ha_request("POST", "/services/imap/fetch_part?return_response", {"entry": it["entry"], "uid": it["uid"], "part": it["parte"]}, timeout=60)
        r = (res or {}).get("service_response") or {}
        raw = emails.decode(r.get("part_data"), r.get("content_transfer_encoding"))
    if not raw.startswith(b"%PDF"):
        raise ValueError("O anexo do e-mail não é um PDF.")
    return raw


def email_read(eid, notify=True, se=None):
    """Pega o PDF do e-mail (guarda uma cópia), abre com as senhas cadastradas e lê com a IA: fica em conferir, senha
    (nenhuma senha cadastrada abriu) ou erro. Lida, avisa no celular de quem foi escolhido. se: só se ainda estiver nesse estado."""
    it = _email_change(eid, se=se, estado="lendo", erro="")
    if it["estado"] != "lendo":
        return it  # Lançada ou ignorada antes de a leitura começar
    try:
        if os.path.isfile(_email_pdf(eid)):
            with open(_email_pdf(eid), "rb") as f:
                raw = f.read()
        else:
            raw = _email_download(it)
            os.makedirs(EMAILS_PDF, exist_ok=True)
            with open(_email_pdf(eid), "wb") as f:
                f.write(raw)
        r = reading.ai_read({"modo": "auto", "dica": "caixa", "nome_arquivo": it["arquivo"],
                    "anexo": {"b64": "data:application/pdf;base64," + base64.b64encode(raw).decode()}})
        entry, invs = r.get("lancamentos") or [], r.get("investimentos") or []
        if not entry and not invs:
            return _email_change(eid, se="lendo", estado="erro", erro="A IA não encontrou lançamentos neste PDF.")
        it = _email_change(eid, se="lendo", estado="conferir", resultado={"lancamentos": entry, "investimentos": invs, **({"faltou": r["faltou"]} if r.get("faltou") else {})})
    except pdf_passwords.PdfPasswordError as e:
        return _email_change(eid, se="lendo", estado="senha", erro=str(e))
    except Exception as e:  # noqa: BLE001  (lendo em segundo plano: qualquer erro vira o aviso do e-mail)
        settings.log("E-mail:", e)
        msg = str(e) if isinstance(e, (ValueError, home_assistant.HaError, voice_input.ErroVoz)) else ""
        return _email_change(eid, se="lendo", estado="erro", erro=msg or "Não consegui ler.")
    if notify and it["estado"] == "conferir":
        notify_statement(it)
    return it


def email_read_later(eid, se=None):
    """Ler de novo (ou ler um que não parecia fatura) sem segurar a tela: a IA pode levar um minuto. se: só se ainda estiver nesse estado,
    porque a fatura pode ter sido lançada enquanto a senha era testada."""
    with _emails_lock:  # olha e muda de uma vez
        if se and not any(x["id"] == eid and x["estado"] == se for x in read_emails()["itens"]):
            return
        _email_change(eid, estado="lendo", erro="")
    threading.Thread(target=email_read, args=(eid,), kwargs={"se": "lendo"}, daemon=True).start()


def reread_emails_with_password():
    """Uma senha nova pode abrir as faturas que esperavam a senha: as que alguma senha cadastrada abre são lidas de
    novo (as outras continuam esperando, sem piscar "lendo"). Com a IA desligada, nada; com as Faturas por e-mail desligadas, as do
    e-mail ficam como estão."""
    d = store.load()
    if not usage.is_ai_enabled(d):
        return
    is_valid = _origins_on(d)
    registered_ones = [x["senha"] for x in pdf_passwords.pdf_passwords()]
    for it in read_emails()["itens"]:
        if it["estado"] != "senha" or not registered_ones or not is_valid[public_email(it)["origem"]]:
            continue
        try:
            with open(_email_pdf(it["id"]), "rb") as f:
                locked_pdf.open_(f.read(), registered_ones)
        except (OSError, locked_pdf.WrongPassword, locked_pdf.InvalidPdf):
            continue
        email_read_later(it["id"], se="senha")


def email_pdf_file(eid):
    """O PDF de um e-mail recebido, como arquivo: (bytes, tipo, nome). O nome é o do anexo, só com letras, números e - _."""
    if not RE_EMAIL_ID.match(str(eid or "")) or not os.path.isfile(_email_pdf(eid)):
        raise ValueError("O PDF desse e-mail não está mais aqui.")
    it = next((x for x in read_emails()["itens"] if x["id"] == eid), {})
    name = re.sub(r"[^\w.-]+", "-", str(it.get("arquivo") or "fatura.pdf"), flags=re.ASCII).strip("-.") or "fatura"
    with open(_email_pdf(eid), "rb") as f:
        return f.read(), "application/pdf", name if name.lower().endswith(".pdf") else name + ".pdf"


def email_pdf_b64(eid):
    if not RE_EMAIL_ID.match(str(eid or "")) or not os.path.isfile(_email_pdf(eid)):
        raise ValueError("O PDF desse e-mail não está mais aqui.")
    it = next((x for x in read_emails()["itens"] if x["id"] == eid), {})
    with open(_email_pdf(eid), "rb") as f:
        return {"b64": "data:application/pdf;base64," + base64.b64encode(f.read()).decode(), "nome": it.get("arquivo") or "fatura.pdf"}


def _statement_summary(it):
    # o pagamento da própria fatura não conta (fica desmarcado na conferência)
    entry = calc.without_statement_payments((it.get("resultado") or {}).get("lancamentos") or [])
    total = sum(float(x.get("valor") or 0) * (1 if x.get("tipo") == "despesa" else -1) for x in entry if isinstance(x, dict))
    n = len(entry) or len((it.get("resultado") or {}).get("investimentos") or [])
    txt = f"{n} {'lançamento' if n == 1 else 'lançamentos'}" if entry else f"{n} {'investimento' if n == 1 else 'investimentos'}"
    return txt + (f" · {calc.fmt_brl(total)}" if entry and total > 0 else "")


def notify_statement(it):
    """A fatura lida vai para os celulares de quem foi escolhido (Mais › Configurações › Opções)."""
    aj = store.load()["ajustes"]
    if aj.get("email_aviso") is not True or not aj.get("email_para"):
        return 0
    try:
        targets = []
        for person in savings_tips.TIP_NOTICES.people_list():
            if person["id"] in aj["email_para"]:
                targets += [c for c in person["celulares"] if c not in targets]
    except Exception as e:  # noqa: BLE001
        settings.log("Aviso de fatura: não consegui ver as pessoas da casa:", e)
        return 0
    text = notices.statements_text([{"de": emails.sender_name(it.get("de")), "resumo": _statement_summary(it)}])
    return savings_tips.TIP_NOTICES.submit(targets, text, "gerencia-email-" + it["id"], group="gerencia-email", channel="Faturas do e-mail") if targets else 0


def simulate_email(c):
    """Só com a IA simulada (testes e prévia): um e-mail com PDF chega como se viesse do Home Assistant."""
    if not settings.IA_MOCK:
        raise ValueError("Só nos testes.")
    try:
        b = base64.b64decode(str(c.get("b64") or "").split(",", 1)[-1], validate=True)
    except (ValueError, TypeError):
        raise ValueError("Arquivo inválido.") from None
    uid = str(len(SIMULATED_EMAIL) + 1)
    SIMULATED_EMAIL[uid] = b
    file = str(c.get("arquivo") or "fatura.pdf")
    ev = {"entry_id": "imap-simulado", "uid": uid, "sender": str(c.get("de") or ""), "subject": str(c.get("assunto") or ""),
          "date": settings.now_iso(), "parts": {"0": {"content_type": "text/plain"}, "1": {"content_type": "application/pdf", "filename": file}}}
    if c.get("caixa"):  # já estava na caixa de entrada: o Procurar faturas agora acha
        SIMULATED_INBOX.append(ev)
        return {"ok": True, "numero": len(SIMULATED_INBOX)}
    threading.Thread(target=email_arrived, args=(ev,), daemon=True).start()
    return {"ok": True}


def _email_enabled():
    d = store.load()
    return d["ajustes"].get("email") is True and usage.is_ai_enabled(d)


LISTENING = emails.Listener(settings.HA_WS, settings.TOKEN, email_arrived, _email_enabled, settings.log) if settings.TOKEN else None
# Sem o Home Assistant, a caixa de entrada aberta daqui, com a senha de app digitada na tela (mailbox.py)
CAIXAS_ARQ = os.path.join(settings.DATA_DIR, "caixa_email.json")
misnamed_files.take_back(CAIXAS_ARQ, os.path.join(settings.DATA_DIR, "mailbox.json"), mailbox.join_accounts, log=settings.log)
MAILBOXES = mailbox.Mailboxes(CAIXAS_ARQ, lambda t: safe_files.write(MAILBOXES.file, t, 0o600), settings.log)


def box_change(c):
    """O cartão Faturas por e-mail: liga uma conta (ou troca a senha dela), ou tira."""
    if c.get("tirar"):
        MAILBOXES.remove(str(c["tirar"]))
    else:
        MAILBOXES.enable(c)
    return emails_state()

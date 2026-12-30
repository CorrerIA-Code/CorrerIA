"""Os anexos de um item: guardar, ler com IA e a faxina dos que sobraram."""
from shared import safe_files, central_ai
import os
import re
import secrets
import time
from datetime import date

from ai import conversation, requests_inventaria as requests, usage
from data import clean, files as files_mod, restore, store
from helpers import dates, text_inventaria as text
from services import enabled, news
import settings
import contextlib

# ---------------------------------------------------------------------------
# HTTP


# Os anexos: a nota fiscal, a garantia e o manual de um item da casa ou de um bem; a escritura, o IPVA, o seguro e o CRLV de um bem; o
# recibo de um vendido. Até 6 por item, de até 15 MB cada, PDF ou foto (JPG, PNG, WebP), conferidos pelos primeiros bytes. O arquivo fica em
# /data/anexos com um nome sorteado (600); o item guarda {file, nome, tipo, tam, em} (e nb: quando foi mandado ao Gemini Notebook). Só com a
# opção Anexos, desligada de início. O app não lê nem guarda o número de série que estiver no arquivo.


def attachments_enabled() -> bool:
    """A opção Anexos (Mais › Configurações › Opções), desligada de início; só vale com os itens da casa ou os bens."""
    return store.STORE.settings.get("anexos") is True and (enabled.items_enabled() or enabled.assets_enabled())


def loose_attachments(it, files=None) -> None:
    """Os arquivos que ficaram sem item: a data deles vira hoje, e a varredura os tira depois de LOOSE_ATTACHMENT_DAYS. Nunca
    derruba o pedido."""
    names = set(files or ()) | {a["file"] for a in clean.clean_attachments((it or {}).get("anexos"))}
    if not names:
        return
    usage_info = store.STORE.attachments_in_use()
    for f in names - usage_info:
        with contextlib.suppress(OSError):
            os.utime(os.path.join(settings.ATTACHMENTS_DIR, f))


def attachments_sweep(now=None) -> int:
    """Tira os anexos que nenhum item usa há mais de LOOSE_ATTACHMENT_DAYS (como o sweep_photos do ResolvIA). Devolve quantos."""
    if store.STORE.bad:  # Sem os dados, nenhum anexo parece ter dono
        return 0
    try:
        names = os.listdir(settings.ATTACHMENTS_DIR)
    except OSError:
        return 0
    with store.STORE.lock:
        usage_info = store.STORE.attachments_in_use() | store.STORE.deleted.attachments(now)
    limit = (now or time.time()) - settings.LOOSE_ATTACHMENT_DAYS * 86400
    n = 0
    for f in names:
        p = os.path.join(settings.ATTACHMENTS_DIR, f)
        with contextlib.suppress(OSError):
            if (settings.ATTACHMENT_FILE.fullmatch(f) and f not in usage_info or f.endswith(".tmp")) and os.path.getmtime(p) < limit:
                os.unlink(p)
                n += 1
    sweep_small_invoices()
    return n


# a cópia menor de uma nota anexada em imagem, a que entra no Relatório para o seguro (insurance.py). Quem faz é a tela (o lower_sec da tela),
# antes de baixar o PDF: o servidor não mexe em imagem. Fica no tmp, fora do backup, porque dá para refazer
SMALL_INVOICE = re.compile(r"nota-([a-f0-9]{24})\.jpg")
SMALL_INVOICE_MAX, SMALL_INVOICE_SIDE = 1536 * 1024, 4000


def small_invoice(file: str) -> str:
    return os.path.join(settings.TMP_DIR, f"nota-{file.split('.')[0]}.jpg")


def sweep_small_invoices() -> None:
    """As cópias das notas cujo anexo já saiu."""
    with contextlib.suppress(OSError):
        alive_items = {f.split(".")[0] for f in os.listdir(settings.ATTACHMENTS_DIR)}
        for n in os.listdir(settings.TMP_DIR):
            m = SMALL_INVOICE.fullmatch(n)
            if m and m[1] not in alive_items:
                safe_files.delete(os.path.join(settings.TMP_DIR, n))


LOOSE_PHOTOS = os.path.join(settings.DATA_DIR, "fotos-soltas.json")
PHOTO_IN_JSON = re.compile('"(' + settings.SAFE_FILE.pattern + ')"')


def sweep_photos(now=None) -> int:
    """As fotos que ninguém usa saem depois de LOOSE_ATTACHMENT_DAYS, como os anexos, para os backups não crescerem com elas. Em uso: a que
    aparece em qualquer .json da pasta de dados e do history ou no banco. Os dias contam de quando ela foi vista solta (o
    fotos-soltas.json): a data do arquivo é a da foto. A de quem está nos Apagados fica até ele fazer 30 dias. Devolve quantas saíram."""
    if store.STORE.bad:
        return 0
    now = now or time.time()
    used, loose_items = set(), files_mod.read_json_ok(LOOSE_PHOTOS) or {}
    deleted_rows = store.STORE.deleted.photos(PHOTO_IN_JSON)
    try:
        for doc in store.DOCS:  # Os Apagados, à parte
            if doc != "apagados" and store.DATABASE.exists(doc):
                used.update(PHOTO_IN_JSON.findall(store.DATABASE.text(doc)))
        for folder in (settings.DATA_DIR, settings.HISTORY_DIR):
            for n in os.listdir(folder):
                if (".json" in n or ".db.corrompido-" in n) and n not in (os.path.basename(LOOSE_PHOTOS), os.path.basename(settings.DELETED_FILE)):
                    with open(os.path.join(folder, n), encoding="utf-8", errors="replace") as f:
                        used.update(PHOTO_IN_JSON.findall(f.read()))
        names = {n for d in (settings.PHOTOS_DIR, settings.THUMBS_DIR) for n in os.listdir(d) if settings.SAFE_FILE.fullmatch(n)}
    except (OSError, ValueError) as e:  # sem ler tudo, não dá para dizer que ninguém usa
        settings.log.warning("Fotos soltas: não conferi agora: %s", e)
        return 0
    since, they_left = {}, 0
    for n in names - used:
        seen = deleted_rows.get(n) or (loose_items.get(n) if isinstance(loose_items, dict) else None)
        since[n] = min(int(seen), int(now)) if isinstance(seen, (int, float)) and seen > 0 else int(now)
        if now - since[n] > settings.LOOSE_ATTACHMENT_DAYS * 86400:
            for d in (settings.PHOTOS_DIR, settings.THUMBS_DIR):
                safe_files.delete(os.path.join(d, n))
            del since[n]
            they_left += 1
    if since != loose_items:
        try:
            files_mod.write_json_atomic(LOOSE_PHOTOS, since)
        except OSError as e:
            settings.log.warning("Fotos soltas: não gravei a lista: %s", e)
    return they_left


CLEANUP_TICK = 3600


def housekeeping(now=None) -> None:
    """As fotos e os anexos que ninguém usa há 30 dias saem do disco, e os Apagados que fizeram 30 dias, da lista. Um importar
    em andamento espera: as fotos dele chegam antes do inventário que as usa."""
    with restore.MEDIA_LOCK:
        attachments_sweep(now)
        sweep_photos(now)
        store.STORE.deleted.clean(now)


def cleanup_loop():
    """Uma vez por dia. E a cópia do dia do banco."""
    day = date.today()
    while True:
        try:
            store.DATABASE.daily_backup()
        except Exception:  # noqa: BLE001
            settings.log.exception("A cópia do dia do banco")
        time.sleep(CLEANUP_TICK)
        if date.today() == day:
            continue
        day = date.today()
        try:
            housekeeping()
        except Exception:  # noqa: BLE001
            settings.log.exception("As fotos e os anexos soltos")


def attachment_store(iid: str, datum: bytes, name: str) -> dict:
    """POST /api/items/<id>/anexos (o arquivo cru no corpo; o nome na ?nome=): confere e guarda. Devolve o item."""
    if not attachments_enabled():
        raise settings.ApiError(409, "Os anexos estão desligados. Para usar, ligue Anexos em Mais › Configurações › Opções.")
    kind = clean.file_kind(datum)
    if not kind:
        raise settings.ApiError(400, "Use um PDF ou uma foto em JPG, PNG ou WebP.")
    if len(datum) > settings.ATTACHMENT_MAX:
        raise settings.ApiError(413, "Cada anexo vai até 15 MB.")
    with store.STORE.lock:
        it = store.STORE.attachment_owner(iid)
        if len(clean.clean_attachments(it.get("anexos"))) >= settings.ATTACHMENTS_MAX:
            raise settings.ApiError(400, f"Cada item tem até {settings.ATTACHMENTS_MAX} anexos. Apague um antes.")
    os.makedirs(settings.ATTACHMENTS_DIR, exist_ok=True)
    f = f"{secrets.token_hex(12)}.{settings.ATTACHMENT_EXT[kind]}"
    p = os.path.join(settings.ATTACHMENTS_DIR, f)
    try:
        fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(datum)
        os.replace(p + ".tmp", p)
    except OSError as e:
        safe_files.delete(p + ".tmp")
        raise settings.did_not_write(e) from e
    meta = {"file": f, "nome": clean.attachment_name(name, kind), "tipo": kind, "tam": len(datum), "em": dates.now_iso()}
    try:
        return store.STORE.add_attachment(iid, meta)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(p)
        raise


def attachment_find(iid: str, file: str) -> tuple:
    """(o item, o anexo) de um pedido; 404 se não há."""
    if not settings.ATTACHMENT_FILE.fullmatch(file or ""):
        raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
    with store.STORE.lock:
        it = store.STORE.attachment_owner(iid)
        a = next((x for x in clean.clean_attachments(it.get("anexos")) if x["file"] == file), None)
    if not a or not os.path.isfile(os.path.join(settings.ATTACHMENTS_DIR, file)):
        raise settings.ApiError(404, "Este anexo não existe mais. Atualize a página.")
    return it, a


def attachment_delete(iid: str, file: str) -> dict:
    with store.STORE.lock:
        it = store.STORE.del_attachment(iid, file)
        used = file in store.STORE.attachments_in_use()
    if not used:  # o Apagar do anexo pede a confirmação antes: o arquivo sai na hora
        with contextlib.suppress(OSError):
            os.unlink(os.path.join(settings.ATTACHMENTS_DIR, file))
        safe_files.delete(small_invoice(file))
    return it


# -- Ler com a IA: sugestões (a data da compra, o valor, a loja e o fim da garantia) que a pessoa confere campo a campo
ATTACHMENT_SUG = ("comprado_em", "valor", "loja", "garantia_ate")
LONG_NUM = re.compile(r"\d(?:[\s.\-/]?\d){6,}")  # 7 dígitos ou mais (série, IMEI, telefone, CPF, CNPJ, conta, boleto): saem
FORBIDDEN_WORD = re.compile(r"\b(?:imei|s[eé]rie|serial|sn|cpf|cnpj|tel(?:efone)?|fone|celular|cart[aã]o|conta|ag[eê]ncia|boleto)\b", re.I)
MOCK_ATTACHMENT = {"comprado_em": "2026-03-14", "valor": "1.899,90", "loja": "Loja Exemplo CNPJ 12.345.678/0001-90",
              "garantia_ate": "14/03/2027", "numero_serie": "SN4455667788", "imei": "111111111111111",
              "observacao": "Série ABC123456789"}


def attachment_prompt(it: dict, room: dict | None) -> str:
    well = bool(room and room.get("kind") == "bens")
    return "\n".join([
        (f"Leia o arquivo anexado ao {'bem' if well else 'item'} «{it.get('name', '')}» do inventário da casa (uma nota fiscal, "
        "um cupom, um certificado de garantia, um manual, um recibo ou um documento do bem)."),
        "Devolva só um JSON, com o que estiver escrito no arquivo:",
        '{"comprado_em": "AAAA-MM-DD", "valor": 0, "loja": "", "garantia_ate": "AAAA-MM-DD"}',
        "- comprado_em: a data da compra (a da emissão da nota).",
        "- valor: o valor pago por este item, em reais (só o número).",
        "- loja: só o nome da loja, sem CNPJ, endereço ou telefone.",
        "- garantia_ate: o último dia da garantia, se o arquivo disser (a data, ou a da compra mais o prazo, como 12 meses).",
        "O que não estiver no arquivo fica vazio (ou 0): não invente.",
        ("Nunca extraia nem devolva número de série, IMEI, telefone, CPF, CNPJ, número de cartão ou de conta, nem a linha "
        "digitável de um boleto. Só as quatro chaves acima."),
    ])


def attachment_suggestions(obj) -> dict:
    """Só as quatro chaves, limpas: o resto (série, IMEI, observações) sai; números longos saem da loja."""
    obj = obj if isinstance(obj, dict) else {}
    out = {}
    today = news.news_today().isoformat()
    d = clean.attachment_day(obj.get("comprado_em"))
    if d and d <= today:
        out["comprado_em"] = d
    d = clean.attachment_day(obj.get("garantia_ate"))
    if d:
        out["garantia_ate"] = d
    v = obj.get("valor")
    try:
        v = 0 if isinstance(v, bool) else text.parse_value(v) if isinstance(v, str) else float(v or 0)
    except (settings.ApiError, TypeError, ValueError):
        v = 0
    if 0 < v <= 1e9:
        out["valor"] = round(v, 2)
    shop = FORBIDDEN_WORD.split(LONG_NUM.sub(" ", str(obj.get("loja") or "")))[0]
    shop = " ".join(re.sub(r"[\x00-\x1f]+", " ", shop).split()).strip(" -–—,.;:/")[:60]
    if shop and re.search(r"[A-Za-zÀ-ÿ]", shop):
        out["loja"] = shop
    return out


def ai_read_attachment(iid: str, file: str) -> dict:
    """POST /api/items/<id>/anexos/<file>/ler: a IA lê o anexo e devolve {sugestoes}; nada é gravado (a pessoa confere)."""
    requests.need_ai_on()
    if not attachments_enabled():
        raise settings.ApiError(409, "Os anexos estão desligados. Para usar, ligue Anexos em Mais › Configurações › Opções.")
    it, a = attachment_find(iid, file)
    room = store.STORE.room(it.get("room"))
    prompt = attachment_prompt(it, room)
    entity = requests.photo_entity()
    kind = "anexo_bem" if (room or {}).get("kind") == "bens" else "anexo"  # «Anexos de bens» e «Anexos de itens»
    if requests.mocked(entity):
        with usage.AiCall(kind, "ai_task.simulado", prompt, images=1) as call:
            time.sleep(0.4)
            call.answer(MOCK_ATTACHMENT)
        return {"sugestoes": attachment_suggestions(MOCK_ATTACHMENT), "entity": "ai_task.simulado", "example": True}
    if not settings.SUPERVISOR_TOKEN and not central_ai.is_central(entity):
        raise settings.ApiError(503, restore.NO_API)
    with open(os.path.join(settings.ATTACHMENTS_DIR, file), "rb") as fh:
        datum = fh.read()
    with usage.AiCall(kind, entity, prompt, images=1) as call:
        res = conversation.chat_with_files(prompt, entity, [(datum, a["tipo"], a["nome"])], task="InventarIA: ler anexo")
        if res is None:
            call.result = "formato"
            raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(res)
        try:
            parsed = requests.extract_json(res)
        except settings.ApiError:
            call.result = "formato"
            raise
    return {"sugestoes": attachment_suggestions(parsed), "entity": entity or "padrão do Home Assistant"}

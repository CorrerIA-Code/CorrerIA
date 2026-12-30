"""A limpeza de cada campo do inventário: o que vem da tela, de um arquivo ou da IA."""
import os
import re
from datetime import date, datetime, timedelta

from integrations import ha_devices
from ai import web_search
from integrations import fipe
from services import merge_rules
from services import item_energy
from services import spare_parts
from data import store
from helpers import dates, text_inventaria as text_mod
from services import news
import settings
import contextlib


def clean_brands(v) -> dict:
    """O lastSeqs (o maior número já usado de cada código de cômodo): só {CÓDIGO: número > 0}."""
    out = {}
    if isinstance(v, dict):
        for k, n in v.items():
            if isinstance(k, str) and k and isinstance(n, int) and not isinstance(n, bool) and n > 0:
                out[k.upper()[:8]] = n
    return out


def default_cats() -> list[dict]:
    return with_colors([{"id": k, "name": v} for k, v in settings.CATS.items()])


def with_colors(cats: list[dict], gray=lambda c: c["id"] in ("outros", settings.CONS_OTHERS)) -> list[dict]:
    """Toda categoria tem uma cor da paleta. A que não tem ganha a primeira que nenhuma outra usa, na ordem (sem
    o Grafite, que é o de Outros); acabadas, a paleta recomeça. A conta é sempre a mesma para a mesma lista.
    Os cômodos também (rooms_with_color); `cinza` diz quem fica no Grafite."""
    used = {c.get("cor") for c in cats if c.get("cor") in settings.COLORS}
    free_list = [k for k in settings.COLORS[:-1] if k not in used]
    back = 0
    for c in cats:
        if c.get("cor") in settings.COLORS:
            continue
        if gray(c):
            c["cor"] = "grafite"
        elif free_list:
            c["cor"] = free_list.pop(0)
        else:
            c["cor"], back = settings.COLORS[back % (len(settings.COLORS) - 1)], back + 1
    return cats


def rooms_with_color(rooms: list[dict]) -> list[dict]:
    """
    todo cômodo tem uma cor da paleta, com a conta das categorias (with_colors), na ordem da lista. As áreas (Bens,
    Consumíveis) ficam no Grafite, como Outros. Muda a lista no lugar: a cor dada fica gravada."""
    return with_colors([r for r in rooms if isinstance(r, dict) and r.get("id") is not None], gray=lambda r: bool(r.get("kind")))


def anos_ok(v) -> bool:
    return type(v) is int and 1 <= v <= settings.ANOS_MAX


def clean_cats(raw) -> list[dict] | None:
    """Categorias da casa (editáveis em Mais > Categorias), na ordem; anos: quanto dura um item dela, se a casa mudou. "outros" sempre existe: é para onde vão os itens."""
    out, seen = [], set()
    for c in raw if isinstance(raw, list) else []:
        if isinstance(c, dict):
            cid, name = str(c.get("id") or ""), " ".join(str(c.get("name") or "").split())[:60]
            if settings.SAFE_CAT.fullmatch(cid) and name and cid not in seen:
                out.append({"id": cid, "name": name, **({"cor": c["cor"]} if c.get("cor") in settings.COLORS else {}), **({"anos": c["anos"]} if anos_ok(c.get("anos")) else {})})
                seen.add(cid)
    if not out:
        return None
    if "outros" not in seen:
        out.append({"id": "outros", "name": "Outros"})
    return with_colors(out)


def clean_cons_cats(raw) -> list[dict] | None:
    """As categorias dos consumíveis, na ordem; os ids começam por "c-" e "c-outros" sempre existe."""
    out, seen = [], set()
    for c in raw if isinstance(raw, list) else []:
        if isinstance(c, dict):
            cid, name = str(c.get("id") or ""), " ".join(str(c.get("name") or "").split())[:60]
            if cid.startswith("c-") and settings.SAFE_CAT.fullmatch(cid) and name and cid not in seen:
                out.append({"id": cid, "name": name, **({"cor": c["cor"]} if c.get("cor") in settings.COLORS else {})})
                seen.add(cid)
    if not out:
        return None
    if settings.CONS_OTHERS not in seen:
        out.append({"id": settings.CONS_OTHERS, "name": "Outros"})
    return with_colors(out)


def clean_dur(v) -> int:
    """A duração estimada de um consumível, em dias (0: sem duração)."""
    try:
        n = int(float(str(v).replace(",", ".")))
    except (TypeError, ValueError):
        return 0
    return n if 0 < n <= 3650 else 0


# O gosto de um consumível, {v: "amei" ou "odiei", por: o porquê (opcional), at: quando, by: quem marcou}. Fica com o consumível também arquivado (é
# para saber o que vale comprar de novo); vai ao EconomIA em /api/integracao/consumiveis (gostos).
TASTES = {"amei": "Amei", "odiei": "Odiei"}
MAX_WHY = 300


def clean_taste(v) -> dict | None:
    """O gosto guardado (ou vindo do Desfazer e da cópia), limpo; None quando não vale."""
    if not isinstance(v, dict) or v.get("v") not in TASTES:
        return None
    out = {"v": v["v"]}
    by = " ".join(str(v.get("por") or "").split())[:MAX_WHY]
    if by:
        out["por"] = by
    for k in ("at", "by"):
        if isinstance(v.get(k), str) and v[k].strip():
            out[k] = v[k].strip()[:40]
    return out


# As marcas e os produtos odiados, fora do inventário (data["odiados"]: [{id, tipo: marca ou produto, nome, por?, at?, by?}]). O EconomIA nunca
# sugere uma oferta com eles (vão em /api/integracao/consumiveis, odiados), e a IA daqui também não.
DISLIKED_KINDS = {"marca": "Marca", "produto": "Produto"}
MAX_DISLIKED = 200
MAX_DISLIKED_NAME = 80
ID_DISLIKED = re.compile(r"[A-Za-z0-9_-]{1,40}")


def clean_disliked(v) -> dict | None:
    """Uma marca ou um produto odiado, limpo; None quando não vale."""
    if not isinstance(v, dict) or v.get("tipo") not in DISLIKED_KINDS or not ID_DISLIKED.fullmatch(str(v.get("id") or "")):
        return None
    name = " ".join(str(v.get("nome") or "").split())[:MAX_DISLIKED_NAME]
    if not name:
        return None
    out = {"id": str(v["id"]), "tipo": v["tipo"], "nome": name}
    by = " ".join(str(v.get("por") or "").split())[:MAX_WHY]
    if by:
        out["por"] = by
    for k in ("at", "by"):
        if isinstance(v.get(k), str) and v[k].strip():
            out[k] = v[k].strip()[:40]
    return out


def clean_disliked_ones(v) -> list:
    """A lista guardada (ou do arquivo importado): sem os que não valem e sem repetidos (o mesmo id, ou o mesmo tipo e nome)."""
    out, ids, names = [], set(), set()
    for o in v if isinstance(v, list) else []:
        o = clean_disliked(o)
        if o and o["id"] not in ids and (o["tipo"], text_mod.fold(o["nome"])) not in names:
            ids.add(o["id"])
            names.add((o["tipo"], text_mod.fold(o["nome"])))
            out.append(o)
    return out[:MAX_DISLIKED]


# As marcas e os produtos amados que não são um consumível daqui (data["amados"], o mesmo formato e as mesmas regras dos odiados). Chegam
# pelo POST /api/integracao/gostos do EconomIA ou pelo Amar marca ou produto da tela
TASTE_LIST = {"amei": "amados", "odiei": "odiados"}


def disliked_txt(o) -> str:
    """«a marca Rex (cheiro forte)», para a IA."""
    return f"{'a marca' if o['tipo'] == 'marca' else 'o produto'} {o['nome']}" + (f" ({o['por']})" if o.get("por") else "")


def disliked_at(text, disliked=None) -> dict | None:
    """O odiado cujo nome aparece no texto (palavras inteiras, sem acento nem maiúscula): «Sabão Rex 1 kg» tem a marca Rex."""
    t = f" {re.sub(r'[^a-z0-9]+', ' ', text_mod.fold(text or ''))} "
    for o in store.STORE.disliked() if disliked is None else disliked:
        n = re.sub(r"[^a-z0-9]+", " ", text_mod.fold(o["nome"])).strip()
        if n and f" {n} " in t:
            return o
    return None


MAX_SOLD = 500  # Os Vendidos guardados (os mais antigos saem)


def clean_sale(v, before=None):
    """O À venda de um item da casa ou de um bem:
    None, False ou "" tira; true ou {price?, note?} põe (o preço pedido é opcional; `at` é desde quando)."""
    if v in (None, False, "", 0):
        return None
    d = v if isinstance(v, dict) else {}
    before = before if isinstance(before, dict) else {}
    # O Desfazer do Tirar da venda manda o at anterior: o À venda volta com o mesmo desde quando
    back = d.get("at") if isinstance(d.get("at"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}T[0-9:.+\-Z]{5,40}", d["at"]) else ""
    out = {"at": str(before.get("at") or back or dates.now_iso())}
    price = text_mod.parse_value(d.get("price")) if "price" in d else before.get("price") or 0
    if price:
        out["price"] = price
    note = text(d.get("note"), 200, "observação da venda") if "note" in d else str(before.get("note") or "")
    if note:
        out["note"] = note
    return out


def clean_sold(item_list) -> list:
    """Os Vendidos de um arquivo: só o que parece um item vendido (id, nome e quando)."""
    out, seen_items = [], set()
    for i in item_list if isinstance(item_list, list) else []:
        if isinstance(i, dict) and i.get("id") and i.get("name") and i["id"] not in seen_items and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(i.get("soldAt") or "")):
            seen_items.add(i["id"])
            out.append(i)
    return out[-MAX_SOLD:]


def clean_warranty(v) -> str:
    """A Garantia até de um item da casa ou de um bem: AAAA-MM-DD (aceita DD/MM/AAAA); vazio tira; outra coisa, 400."""
    s = str(v or "").strip()
    if not s:
        return ""
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        s = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    try:
        d = date.fromisoformat(s)
    except ValueError:
        raise settings.ApiError(400, "Garantia até: uma data, como 31/12/2027.") from None
    if not 2000 <= d.year <= 2100:
        raise settings.ApiError(400, "Garantia até: um ano de 2000 a 2100.")
    return d.isoformat()


def clean_arrived(v) -> str:
    """o dia em que chegou o que foi comprado pela internet: AAAA-MM-DD (aceita DD/MM/AAAA), até hoje (com um dia
     de folga, como no emprestado); vazio tira."""
    s = str(v or "").strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        s = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    try:
        day = date.fromisoformat(s).isoformat() if s else ""
    except ValueError:
        raise settings.ApiError(400, "Comprei pela internet: o dia em que chegou, como 20/12/2026.") from None
    if day > (max(news.news_today(), date.today()) + timedelta(days=1)).isoformat():
        raise settings.ApiError(400, "O dia em que chegou não pode ser no futuro.")
    if day and day < "2000-01-01":
        raise settings.ApiError(400, "Comprei pela internet: um ano a partir de 2000.")
    return day


# ---- Emprestado para, de um item da casa ou de um bem: lentTo (com quem está) e lentAt (desde quando). O inventário lembra os últimos
# nomes (lentNames), as sugestões do campo.
LENT_NAMES = 8


def clean_lent(v) -> str:
    return text(" ".join(str(v or "").split()), 60, "Emprestado para")


def clean_lent_at(v) -> str:
    """AAAA-MM-DD (aceita DD/MM/AAAA), até hoje (com um dia de folga: o dia é o do relógio de quem empresta); vazio, ""."""
    s = str(v or "").strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        s = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    try:
        day = date.fromisoformat(s).isoformat() if s else ""
    except ValueError:
        raise settings.ApiError(400, "Emprestado desde: uma data, como 20/12/2026.") from None
    if day > (max(news.news_today(), date.today()) + timedelta(days=1)).isoformat():
        raise settings.ApiError(400, "O dia do empréstimo não pode ser no futuro.")
    if day and day < "2000-01-01":
        raise settings.ApiError(400, "Emprestado desde: um ano a partir de 2000.")
    return day


def clean_lent_names(v) -> list[str]:
    out, seen_items = [], set()
    for n in v if isinstance(v, list) else []:
        n = " ".join(n.split())[:60] if isinstance(n, str) else ""
        if n and text_mod.fold(n) not in seen_items:
            seen_items.add(text_mod.fold(n))
            out.append(n)
    return out[:LENT_NAMES]


def _file_loan(it) -> None:
    """Num .json feito à mão: sem um nome de verdade, sem o empréstimo; sem uma data que valha, a de hoje."""
    who = " ".join(it["lentTo"].split())[:60] if isinstance(it.get("lentTo"), str) else ""
    since = it.pop("lentAt", None)
    it.pop("lentTo", None)
    if who:
        try:
            day = clean_lent_at(since)
        except settings.ApiError:
            day = ""
        it["lentTo"], it["lentAt"] = who, day or news.news_today().isoformat()


def _file_device(it, enabled: set) -> None:
    """Num .json feito à mão, a pilha e os aparelhos do Home Assistant como o app os grava; cada aparelho num item só."""
    ha, battery = [x for x in ha_devices.clean_ha(it.pop("ha", None)) if x not in enabled], ha_devices.clean_battery(it.pop("pilha", None))
    enabled.update(ha)
    meter_dev = item_energy.clean_meter(it.pop("medidor", None))
    it.update({k: v for k, v in (("ha", ha), ("pilha", battery), ("medidor", meter_dev if meter_dev not in enabled else "")) if v})
    if meter_dev:
        enabled.add(meter_dev)


def _file_parts(it) -> None:
    """Num .json feito à mão, o que o item usa como o app grava."""
    with_ = spare_parts.clean(it.pop("pecas", None))
    if with_:
        it["pecas"] = with_


def lent_txt(it) -> str:
    """«com Beto desde 20/12/2026»; em casa, ""."""
    return f"com {it['lentTo']} desde {dates.br_day(it.get('lentAt'))}" if (it or {}).get("lentTo") else ""


def clean_expiry(v) -> str:
    """a validade de um consumível: AAAA-MM-DD (aceita DD/MM/AAAA); vazio tira; outra coisa, 400."""
    day = attachment_day(v)
    if str(v or "").strip() and not day:
        raise settings.ApiError(400, "Validade: uma data, como 31/12/2027.")
    return day


def clean_batch(v) -> str:
    """o lote escrito na embalagem (num código GS1, até 20 letras e números)."""
    return " ".join(text(v, 40, "lote").split())


def clean_fipe(v, year=None):
    """O código FIPE e o ano-modelo de um veículo: «001234-5 2020» (como a tela manda) ou o código com o ano à parte.
    Vazio tira: ("", 0). Sem o código ou sem o ano, 400."""
    s = str(v or "").strip()
    if not s:
        return "", 0
    code_id, a = fipe.separate(s)
    a = fipe.year(year) if year not in (None, "") else a
    if not code_id or not a or a == 32000:
        raise settings.ApiError(400, "Tabela FIPE: o código e o ano do veículo, como 001234-5 2020.")
    return code_id, a


def text(v, limit: int, field: str, required=False) -> str:
    s = "" if v is None else str(v).strip()
    if required and not s:
        raise settings.ApiError(400, f"Preencha o campo {field}.")
    if len(s) > limit:
        raise settings.ApiError(400, f"O campo {field} passou do limite de {limit} caracteres.")
    return s


def photo_exists(name: str) -> bool:
    return bool(settings.SAFE_FILE.fullmatch(name or "")) and os.path.isfile(os.path.join(settings.PHOTOS_DIR, name))


def clean_photos(v) -> list[str]:
    if v is None:
        return []
    if not isinstance(v, list):
        raise settings.ApiError(400, "Lista de fotos inválida.")
    out = []
    for name in v:
        if not isinstance(name, str) or not photo_exists(name):
            raise settings.ApiError(400, "Uma das fotos não foi encontrada. Envie a foto de novo.")
        if name not in out:
            out.append(name)
    if len(out) > 12:
        raise settings.ApiError(400, "Use no máximo 12 fotos por item.")
    return out


def clean_photo_src(v, photos: list[str]) -> dict:
    """De onde veio cada foto tirada da internet: {foto: endereço da página}. Só fotos que o item ainda tem."""
    if not isinstance(v, dict):
        return {}
    return {k: u for k, u in v.items()
            if k in photos and isinstance(u, str) and u.startswith(("https://", "http://")) and len(u) <= 1000}


def file_kind(datum: bytes) -> str:
    """O tipo pelos primeiros bytes (não pelo nome): PDF, JPG, PNG ou WebP; outro, vazio."""
    if datum[:5] == b"%PDF-":
        return "application/pdf"
    if datum[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if datum[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if datum[:4] == b"RIFF" and datum[8:12] == b"WEBP":
        return "image/webp"
    return ""


def attachment_name(v, kind="") -> str:
    """O nome que a pessoa vê (o do arquivo dela): uma linha, sem barras nem caracteres de controle, até 80."""
    s = re.sub(r"[\x00-\x1f\x7f/\\]+", " ", str(v or ""))
    s = " ".join(s.split())[:80].strip(" .")
    return s or ("documento.pdf" if kind == "application/pdf" else "foto." + settings.ATTACHMENT_EXT.get(kind, "jpg"))


def clean_attachments(v) -> list:
    """Os anexos de um item como o app grava (de um .json importado também): só os de nome sorteado e tipo conhecido."""
    out, seen_items = [], set()
    for a in v if isinstance(v, list) else []:
        f = str(a.get("file") or "") if isinstance(a, dict) else ""
        kind = a.get("tipo") if isinstance(a, dict) and isinstance(a.get("tipo"), str) else ""
        if not settings.ATTACHMENT_FILE.fullmatch(f) or f in seen_items or settings.ATTACHMENT_EXT.get(kind) != f.rsplit(".", 1)[1]:
            continue
        seen_items.add(f)
        try:
            size = max(0, min(settings.ATTACHMENT_MAX, int(a.get("tam") or 0)))
        except (TypeError, ValueError):
            size = 0
        x = {"file": f, "nome": attachment_name(a.get("nome"), kind), "tipo": kind, "tam": size, "em": str(a.get("em") or "")[:40]}
        if isinstance(a.get("nb"), str) and a["nb"]:
            x["nb"] = a["nb"][:40]
        out.append(x)
    return out[:settings.ATTACHMENTS_MAX]


def _file_card(i: dict) -> None:
    """O Comprei no cartão, num .json importado: um que não se lê sai."""
    with contextlib.suppress(settings.ApiError):
        store.Store._card(i, i.pop("card", None) or "", free=True)


def _beside_file(i: dict) -> None:
    """Quem o Juntar pôs neste item (juntar.clean_joined), num .json importado."""
    item_list = merge_rules.clean_joined(i.pop("joined", None))
    if item_list:
        i["joined"] = item_list
    names = merge_rules.clean_names(i.pop("oldNames", None), i.get("name"))
    if names:
        i["oldNames"] = names


def by_name(items, name) -> list:
    """Os itens com este nome (sem acento nem maiúscula); sem nenhum, os que receberam um com este nome no Juntar ou se chamavam assim (os
    consumíveis)."""
    key = text_mod.fold(" ".join(str(name or "").split()))
    if not key:
        return []
    return ([i for i in items if text_mod.fold(" ".join(str(i.get("name") or "").split())) == key]
            or [i for i in items if key in map(text_mod.fold, other_names(i))])


def other_names(it) -> list:
    """Por que outros nomes este item responde: os de quem o Juntar pôs nele e, num consumível, os que ele já teve."""
    return merge_rules.clean_names([*(it.get("oldNames") or []), *(j["name"] for j in merge_rules.clean_joined(it.get("joined")))], it.get("name"), 20)


def _file_attachments(i: dict) -> None:
    item_list = clean_attachments(i.get("anexos"))
    if item_list:
        i["anexos"] = item_list
    else:
        i.pop("anexos", None)


def attachment_day(v) -> str:
    """Uma data lida (AAAA-MM-DD ou DD/MM/AAAA), de 2000 a 2100; outra coisa, vazio."""
    s = str(v or "").strip()[:10] if re.match(r"\d{4}-", str(v or "").strip()) else str(v or "").strip()
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        s = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    try:
        d = date.fromisoformat(s)
    except ValueError:
        return ""
    return d.isoformat() if 2000 <= d.year <= 2100 else ""


def with_hour(v) -> str:
    """Uma data com a hora e o fuso, como o app grava; outra coisa, vazio."""
    try:
        return v if isinstance(v, str) and 19 < len(v) <= 40 and datetime.fromisoformat(v).tzinfo else ""
    except ValueError:
        return ""


def brand_model(v, field: str) -> str:
    """A marca ou o modelo do item: uma linha, até 60 letras; nunca um número de série, um IMEI ou um telefone."""
    if web_search.forbidden(v):
        raise settings.ApiError(400, f"{field} não pode ter número de série, IMEI ou telefone.")
    return web_search.cleaned(v)


def clean_manual(v) -> dict | None:
    """O link do manual guardado no item ({url, titulo, em}), só http ou https."""
    if not isinstance(v, dict):
        return None
    url = str(v.get("url") or "").strip()
    if not re.fullmatch(r"https?://[^\s<>\"']{4,600}", url):
        return None
    return {"url": url, "titulo": " ".join(str(v.get("titulo") or "").split())[:160] or web_search.site_of(url), "em": str(v.get("em") or "")[:40]}

"""A Tabela FIPE de um veículo."""
import re
import threading
from datetime import datetime, timedelta

from integrations import fipe
from data import files, store
from services import enabled
import settings

_fipe_lock = threading.Lock()
_lists = {}  # {(tipo, marca, modelo, ano): (quando, a resposta)}


def _plain(text):
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def _from_spare(code_id, year, saved):
    """(as linhas, os anos) pela segunda fonte, com as guardadas dos outros anos. Um modelo diferente do guardado não vale."""
    lines, years = fipe.consultar_reserva(code_id, year)
    known = next((x["modelo"] for x in saved if x.get("modelo")), "")
    if known and _plain(known) != _plain(lines[0]["modelo"]):
        settings.log.info("Tabela FIPE: a segunda fonte deu outro modelo para o %s", code_id)
        raise fipe.NoResponse
    return [*lines, *(x for x in saved if x["ano"] != lines[0]["ano"])], sorted({*years, *(x["ano"] for x in saved)})


def fipe_rows(code_id: str, year: int = 0) -> dict:
    """{linhas, anos, em: {ano: o dia}} do código na Tabela FIPE: o que está guardado, se tem menos de FIPE_DAYS dias; senão consulta, e a segunda fonte entra quando
    a primeira não responde. Sem resposta das duas, vale o guardado (mesmo velho); sem nenhum, o erro da consulta."""
    with _fipe_lock:
        d = files.read_json(settings.FIPE_FILE, None)
        d = d if isinstance(d, dict) else {}
        g = d.get(code_id) if isinstance(d.get(code_id), dict) else {}
        saved, dates = g.get("linhas") or [], dict(g.get("dias") or {})
        dates = {str(x["ano"]): dates.get(str(x["ano"])) or g.get("em") or "" for x in saved}
        g = {**g, "linhas": saved, "dias": dates, "anos": g.get("anos") or sorted({x["ano"] for x in saved})}
        if saved and _is_new(dates.get(str(year)) if g.get("reserva") and year in g["anos"] else g.get("em")):
            return g
        now, spare = datetime.now().isoformat(timespec="seconds"), False
        try:
            try:
                rows = fipe.query(code_id)
                years = sorted({x["ano"] for x in rows})
            except fipe.NoResponse:
                (rows, years), spare = _from_spare(code_id, year, saved), True
        except fipe.Err as e:
            if saved:
                return g
            raise settings.ApiError(502 if isinstance(e, fipe.NoResponse) else 404, str(e)) from None
        read_now = {rows[0]["ano"]} if spare else {x["ano"] for x in rows}
        d[code_id] = g = {"em": now, "linhas": rows, "anos": years, "dias": {str(x["ano"]): now if x["ano"] in read_now else dates[str(x["ano"])] for x in rows}, **({"reserva": True} if spare else {})}
        for k in sorted(d, key=lambda k: d[k].get("em") or "")[:-60]:  # no máximo 60 códigos guardados
            d.pop(k, None)
        files.write_json_atomic(settings.FIPE_FILE, d)
        return g


def _is_new(day):
    try:
        return datetime.now() - datetime.fromisoformat(day or "") < timedelta(days=settings.FIPE_DAYS)
    except ValueError:
        return False


def fipe_of(code_id: str, year: int) -> dict:
    """{codigo, ano, valor, marca, modelo, combustivel, mes, anos, lido?}: o valor do ano-modelo na tabela de agora (valor 0 e a
    lista dos anos quando o código não tem aquele ano). lido: o dia da leitura, quando ela é velha porque nenhuma fonte respondeu."""
    found = fipe_rows(code_id, year)
    rows, x = found["linhas"], fipe.of_year(found["linhas"], year) or {}
    day = found["dias"].get(str(year)) or ""
    return {"codigo": code_id, "ano": year, "valor": x.get("valor") or 0, "marca": (x or rows[0])["marca"], "modelo": (x or rows[0])["modelo"],
            "combustivel": x.get("combustivel") or "", "mes": (x or rows[0])["mes"], "anos": [a for a in found["anos"] if a != fipe.ZERO_KM],
            **({"lido": day[:10]} if x and not _is_new(day) else {})}


def _on():
    if not enabled.assets_enabled():  # Com Usar bens desligado, nenhum pedido à Tabela FIPE
        raise settings.ApiError(409, "Os bens estão desligados. Para usar, ligue Usar bens em Mais › Configurações › Opções.")


def choose(kind: str, *chosen):
    """As marcas, os modelos, os anos ou o veículo escolhido (fipe.choose). As listas mudam uma vez por mês: valem FIPE_DAYS dias, e a velha serve quando nenhuma fonte
    responde."""
    key, now = (kind, *chosen), datetime.now()
    kept = _lists.get(key)
    if kept and now - kept[0] < timedelta(days=settings.FIPE_DAYS):
        return kept[1]
    try:
        found = fipe.choose(kind, *chosen)
    except fipe.Err as e:
        if kept:
            return kept[1]
        raise settings.ApiError(502 if isinstance(e, fipe.NoResponse) else 400, str(e)) from None
    if len(chosen) == 2:  # o zero quilômetro não é um ano: o veículo da casa tem o ano-modelo dele
        found = sorted((x for x in found if fipe.year(x["id"].split("-")[0]) not in (0, fipe.ZERO_KM)), key=lambda x: x["id"], reverse=True)
    _lists[key] = (now, found)
    return found


def r_choose(h, query):
    _on()
    asked = [(query.get(k) or [""])[0] for k in ("marca", "modelo", "ano")]
    chosen = asked[:asked.index("")] if "" in asked else asked
    found = choose((query.get("tipo") or [""])[0], *chosen)
    h.send_json({"itens": found} if isinstance(found, list) else found)


def fipe_item(iid: str) -> dict:
    _on()
    it = store.STORE.item(str(iid or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if not it.get("fipe"):
        raise settings.ApiError(400, "Esse item não tem o código da Tabela FIPE.")
    return fipe_of(it["fipe"], int(it.get("fipeYear") or 0))


def r_fipe(h, query):
    h.send_json(fipe_item((query.get("item") or [""])[0]))

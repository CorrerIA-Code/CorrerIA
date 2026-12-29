"""A Tabela FIPE de um veículo."""
import re
import threading
from datetime import datetime, timedelta

from integrations import fipe
from data import files, store
from services import enabled
import settings

_fipe_lock = threading.Lock()


def _plain(text):
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def _from_spare(cod, year, saved):
    """(as linhas, os anos) pela segunda fonte, com as guardadas dos outros anos. Um modelo diferente do guardado não vale."""
    lines, years = fipe.consultar_reserva(cod, year)
    known = next((x["modelo"] for x in saved if x.get("modelo")), "")
    if known and _plain(known) != _plain(lines[0]["modelo"]):
        settings.log.info("Tabela FIPE: a segunda fonte deu outro modelo para o %s", cod)
        raise fipe.SemResposta
    return [*lines, *(x for x in saved if x["ano"] != lines[0]["ano"])], sorted({*years, *(x["ano"] for x in saved)})


def fipe_linhas(cod: str, ano: int = 0) -> dict:
    """{linhas, anos, em: {ano: o dia}} do código na Tabela FIPE: o que está guardado, se tem menos de FIPE_DIAS dias; senão consulta, e a segunda fonte entra quando
    a primeira não responde. Sem resposta das duas, vale o guardado (mesmo velho); sem nenhum, o erro da consulta."""
    with _fipe_lock:
        d = files.read_json(settings.FIPE_FILE, None)
        d = d if isinstance(d, dict) else {}
        g = d.get(cod) if isinstance(d.get(cod), dict) else {}
        saved, dates = g.get("linhas") or [], dict(g.get("dias") or {})
        dates = {str(x["ano"]): dates.get(str(x["ano"])) or g.get("em") or "" for x in saved}
        g = {**g, "linhas": saved, "dias": dates, "anos": g.get("anos") or sorted({x["ano"] for x in saved})}
        if saved and _is_new(dates.get(str(ano)) if g.get("reserva") and ano in g["anos"] else g.get("em")):
            return g
        now, spare = datetime.now().isoformat(timespec="seconds"), False
        try:
            try:
                linhas = fipe.consultar(cod)
                years = sorted({x["ano"] for x in linhas})
            except fipe.SemResposta:
                (linhas, years), spare = _from_spare(cod, ano, saved), True
        except fipe.Erro as e:
            if saved:
                return g
            raise settings.ApiError(502 if isinstance(e, fipe.SemResposta) else 404, str(e)) from None
        read_now = {linhas[0]["ano"]} if spare else {x["ano"] for x in linhas}
        d[cod] = g = {"em": now, "linhas": linhas, "anos": years, "dias": {str(x["ano"]): now if x["ano"] in read_now else dates[str(x["ano"])] for x in linhas}, **({"reserva": True} if spare else {})}
        for k in sorted(d, key=lambda k: d[k].get("em") or "")[:-60]:  # no máximo 60 códigos guardados
            d.pop(k, None)
        files.write_json_atomic(settings.FIPE_FILE, d)
        return g


def _is_new(day):
    try:
        return datetime.now() - datetime.fromisoformat(day or "") < timedelta(days=settings.FIPE_DIAS)
    except ValueError:
        return False


def fipe_de(cod: str, ano: int) -> dict:
    """{codigo, ano, valor, marca, modelo, combustivel, mes, anos, lido?}: o valor do ano-modelo na tabela de agora (valor 0 e a
    lista dos anos quando o código não tem aquele ano). lido: o dia da leitura, quando ela é velha porque nenhuma fonte respondeu."""
    found = fipe_linhas(cod, ano)
    linhas, x = found["linhas"], fipe.do_ano(found["linhas"], ano) or {}
    day = found["dias"].get(str(ano)) or ""
    return {"codigo": cod, "ano": ano, "valor": x.get("valor") or 0, "marca": (x or linhas[0])["marca"], "modelo": (x or linhas[0])["modelo"],
            "combustivel": x.get("combustivel") or "", "mes": (x or linhas[0])["mes"], "anos": [a for a in found["anos"] if a != fipe.ZERO_KM],
            **({"lido": day[:10]} if x and not _is_new(day) else {})}


def fipe_item(iid: str) -> dict:
    if not enabled.bens_enabled():  # Com Usar bens desligado, nenhum pedido à Tabela FIPE
        raise settings.ApiError(409, "Os bens estão desligados. Para usar, ligue Usar bens em Mais › Configurações › Opções.")
    it = store.STORE.item(str(iid or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if not it.get("fipe"):
        raise settings.ApiError(400, "Esse item não tem o código da Tabela FIPE.")
    return fipe_de(it["fipe"], int(it.get("fipeYear") or 0))


def r_fipe(h, query):
    h.send_json(fipe_item((query.get("item") or [""])[0]))

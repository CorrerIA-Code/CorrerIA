"""A Tabela FIPE de um veículo."""
import threading
from datetime import datetime, timedelta

from integrations import fipe
from data import files, store
from services import enabled
import settings

_fipe_lock = threading.Lock()


def fipe_linhas(cod: str) -> list:
    """As linhas do código na Tabela FIPE: as guardadas, se têm menos de FIPE_DIAS dias; senão consulta. Sem resposta, valem
    as guardadas (mesmo velhas); sem nenhuma, o erro da consulta."""
    with _fipe_lock:
        d = files.read_json(settings.FIPE_FILE, None)
        d = d if isinstance(d, dict) else {}
        g = d.get(cod) if isinstance(d.get(cod), dict) else {}
        try:
            novo = datetime.now() - datetime.fromisoformat(g.get("em") or "") < timedelta(days=settings.FIPE_DIAS)
        except ValueError:
            novo = False
        if novo and g.get("linhas"):
            return g["linhas"]
        try:
            linhas = fipe.consultar(cod)
        except fipe.Erro as e:
            if g.get("linhas"):
                return g["linhas"]
            raise settings.ApiError(502 if "respondeu" in str(e) else 404, str(e)) from None
        d[cod] = {"em": datetime.now().isoformat(timespec="seconds"), "linhas": linhas}
        for k in sorted(d, key=lambda k: d[k].get("em") or "")[:-60]:  # no máximo 60 códigos guardados
            d.pop(k, None)
        files.write_json_atomic(settings.FIPE_FILE, d)
        return linhas


def fipe_de(cod: str, ano: int) -> dict:
    """{codigo, ano, valor, marca, modelo, combustivel, mes, anos}: o valor do ano-modelo na tabela de agora (valor 0 e a
    lista dos anos quando o código não tem aquele ano)."""
    linhas = fipe_linhas(cod)
    x = fipe.do_ano(linhas, ano) or {}
    return {"codigo": cod, "ano": ano, "valor": x.get("valor") or 0, "marca": (x or linhas[0])["marca"], "modelo": (x or linhas[0])["modelo"],
            "combustivel": x.get("combustivel") or "", "mes": (x or linhas[0])["mes"], "anos": sorted({l["ano"] for l in linhas if l["ano"] != 32000})}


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

"""Os apagados dos últimos dias."""
from datetime import datetime

from data import backup, store
from routes import options
from services import enabled
import settings

# ---- Dados › Apagados
def apagados_lista() -> list[dict]:
    """Os dos últimos 30 dias, o mais novo primeiro: {id, tipo, item (o id dele), nome, comodo, area, em, junto}. O nome do
    cômodo é o de agora, se ele ainda existe."""
    with store.STORE.lock:
        out = []
        for x in store.STORE.apagados.fora():
            room = store.STORE.room(x["dado"].get("room")) if x["tipo"] == "item" else None
            out.append({"id": x["id"], "tipo": x["tipo"], "item": x["dado"]["id"], "nome": str(x["dado"]["name"]), "comodo": (room or {}).get("name") or x.get("comodo") or "",
                        "area": x.get("area") or "", "em": datetime.fromtimestamp(x["em"]).astimezone().isoformat(timespec="seconds"), "junto": x.get("junto") is True})
        return out


def trazer_de_volta(aid) -> dict:
    """O Trazer de volta da tela e do CorrerIA. A área dele desligada nas Opções liga junto: sem ela, ele não apareceria."""
    with store.STORE.lock:
        out = store.STORE.trazer_de_volta(aid)
        out["rev"] = store.STORE.data["rev"]
        area = (store.STORE.room((out.get("item") or {}).get("room")) or {}).get("kind") or "itens"
    if out["tipo"] != "vendido" and not {"itens": enabled.itens_enabled, "bens": enabled.bens_enabled, "consumiveis": enabled.consumiveis_enabled}[area]():
        try:
            options.aplicar_ajustes({area: True})
            out["ligou"] = f"Liguei {dict(backup.PARTES)[area]}."
        except settings.ApiError as e:  # a opção não gravou: o item já voltou
            settings.log.warning("Apagados: não liguei %s: %s", area, e.msg)
    return out

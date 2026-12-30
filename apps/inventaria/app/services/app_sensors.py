"""Quais sensores da casa dizem o app aberto em cada celular. Quem escolhe é a pessoa, nas Opções; a sugestão sai do que o sensor diz: o pacote de um aplicativo do Android, com o
nome dele junto. O nome do sensor não decide nada."""
import re

from integrations import home_assistant
from data import store
import settings

PKG_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")  # com.amazon.dee.app
SENSOR_RE = re.compile(r"sensor\.[a-z0-9_]{1,200}")
CHOICE = "news_sensores"  # nos ajustes: [o id de cada um]; sem ela, a escolha da versão de antes ainda não veio
MAX_SENSORS = 40


def app_label(attrs) -> str:
    """O nome do app que o sensor manda junto (Label), quando vem."""
    if isinstance(attrs, dict):
        for k in ("Label", "label", "app_label", "App label"):
            if isinstance(attrs.get(k), str) and attrs[k].strip():
                return " ".join(attrs[k].split())[:80]
    return ""


def clean_choice(value) -> list[str]:
    return list(dict.fromkeys(x for x in value if isinstance(x, str) and SENSOR_RE.fullmatch(x)))[:MAX_SENSORS]


def _people(states, reg) -> dict:
    """{o aparelho: as pessoas que ele rastreia}."""
    device_of = {str(e.get("entity_id") or ""): e.get("device_id") for e in reg if e.get("device_id")}
    out = {}
    for st in states:
        if re.fullmatch(r"person\.[a-z0-9_]+", str(st.get("entity_id") or "")):
            a = st.get("attributes") or {}
            for t in a.get("device_trackers") if isinstance(a.get("device_trackers"), list) else []:
                if t in device_of:
                    out.setdefault(device_of[t], []).append(str(a.get("friendly_name") or st["entity_id"][7:]))
    return out


# ---- só a mudança: até a 1.262, o sensor era achado pelo nome que o aplicativo do Home Assistant dá a ele

OLD_NAME = re.compile(r"sensor\.[a-z0-9_]+_(last_used_app|ultimo_app_usado|ultimo_aplicativo_usado)")


def old_choice(states, reg) -> list[str]:
    found = [str(e.get("entity_id") or "") for e in reg if e.get("platform") == "mobile_app" and str(e.get("unique_id") or "").endswith("last_used_app") and not e.get("disabled_by")]
    return clean_choice(found + [str(st["entity_id"]) for st in states if OLD_NAME.fullmatch(str(st.get("entity_id") or ""))])


def _chosen(states, reg, answered) -> list[str]:
    """Os escolhidos. Quem já usava: os que eram achados pelo nome ficam escolhidos, uma vez só e com a lista do Home Assistant inteira."""
    kept = store.STORE.settings.get(CHOICE)
    if isinstance(kept, list):
        return clean_choice(kept)
    found = old_choice(states, reg)
    if answered:
        store.STORE.settings[CHOICE] = found
        store.STORE.save_settings()
    return found


def read_house() -> tuple[list[dict], dict]:
    """([{entity, nome, agora, pessoas, on, sugestao, sumiu?}], os estados de agora {entity_id: estado}): os escolhidos e os que dizem o pacote de um aplicativo."""
    states = home_assistant.ha_request("GET", "/states", timeout=15) or []
    states = [s for s in states if isinstance(s, dict)] if isinstance(states, list) else []
    try:
        reg = home_assistant.ha_ws({"type": "config/entity_registry/list"}, timeout=15)
    except (settings.ApiError, OSError, ValueError):
        reg = None
    entries = [e for e in reg if isinstance(e, dict)] if isinstance(reg, list) else []
    chosen, people = _chosen(states, entries, isinstance(reg, list)), _people(states, entries)
    device_of = {str(e.get("entity_id") or ""): e.get("device_id") for e in entries}
    by_id = {str(s.get("entity_id") or ""): s for s in states}
    out = []
    for eid, st in by_id.items():
        says_app = SENSOR_RE.fullmatch(eid) and PKG_RE.fullmatch(str(st.get("state") or ""))
        if eid in chosen or says_app:
            a = st.get("attributes") or {}
            label = app_label(a)
            out.append({"entity": eid, "nome": str(a.get("friendly_name") or eid)[:120], "agora": label or (str(st.get("state") or "") if says_app else ""), "pessoas": people.get(device_of.get(eid), []),
                        "on": eid in chosen, "sugestao": bool(says_app and label)})
    out += [{"entity": eid, "nome": eid, "agora": "", "pessoas": [], "on": True, "sugestao": False, "sumiu": True} for eid in chosen if eid not in by_id]
    return sorted(out, key=lambda x: (not x["on"], not x["sugestao"], x["nome"].lower())), by_id

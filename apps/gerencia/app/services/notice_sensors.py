"""Qual sensor da casa traz o aviso do banco. Quem escolhe é a pessoa, na tela; a sugestão sai do que o sensor é: os campos que o próprio Android põe num aviso (o título, o
texto e o aplicativo que o mandou), nunca o nome dele."""
import re

from shared.text import fold_keep_spaces


SENSOR = re.compile(r"sensor\.[a-z0-9_]{1,200}")
NOTICE = ("android.title", "android.text")  # os extras de um aviso, no Android
EMPTY = ("", "unknown", "unavailable")
MAX_CHOICES, MAX_TEXT = 40, 120
NUMBER = re.compile(r"[-+]?\d+([.,]\d+)?|\d{4}-\d\d-\d\dT.*")


def clean_choices(value):
    """{o sensor: de quem é}: "" é o dono do celular."""
    return {k: " ".join(str(v or "").split())[:40] for k, v in list(value.items())[:MAX_CHOICES] if isinstance(k, str) and SENSOR.fullmatch(k)}


def is_notice(state):
    a = state.get("attributes") if isinstance(state.get("attributes"), dict) else {}
    return bool(a.get("package")) and any(k in a for k in NOTICE)


def _is_text(state):
    """Um sensor que diz uma frase, não um número, uma hora nem uma lista fechada."""
    a = state.get("attributes") if isinstance(state.get("attributes"), dict) else {}
    return not a.get("unit_of_measurement") and not a.get("device_class") and not a.get("state_class") and not NUMBER.fullmatch(str(state.get("state") or ""))


def candidates(states, owners):
    """Os sensores que servem: [{"ent", "nome", "agora", "pessoa", "sugestao"}], os que já trouxeram um aviso primeiro."""
    out = []
    for s in states or []:
        ent = str(s.get("entity_id") or "") if isinstance(s, dict) else ""
        if not SENSOR.fullmatch(ent) or not (is_notice(s) or _is_text(s)):
            continue
        now = str(s.get("state") or "")
        out.append({"ent": ent, "nome": str((s.get("attributes") or {}).get("friendly_name") or ent)[:120], "agora": "" if now in EMPTY else " ".join(now.split())[:MAX_TEXT],
                    "pessoa": owners.get(ent, ""), "sugestao": is_notice(s)})
    return sorted(out, key=lambda x: (not x["sugestao"], fold_keep_spaces(x["nome"]), x["ent"]))


# ---- só a mudança: até a 1.248, o sensor era achado pelo nome que o aplicativo do Home Assistant dá a ele

OLD_ID, OLD_NAME = "last_notification", re.compile(r"sensor\.[a-z0-9_]+_(?:last_notification|ultima_notificacao)")


def old_choice(registry, states, left_out):
    """O que quem já usava tinha: os sensores com o nome de sempre, menos os celulares deixados de fora."""
    found = [e.get("entity_id") for e in registry or [] if isinstance(e, dict) and e.get("platform") == "mobile_app" and str(e.get("unique_id") or "").endswith(OLD_ID) and not e.get("disabled_by")]
    found += [s.get("entity_id") for s in states or [] if isinstance(s, dict) and OLD_NAME.fullmatch(str(s.get("entity_id") or ""))]
    return clean_choices({ent: "" for ent in dict.fromkeys(found) if ent not in left_out})

"""Os avisos no celular do CorrerIA. O aparelho de cada rastreador vem de um modelo (POST /api/template), que também dá o nome que a
pessoa pôs no aparelho; o resto é o shared/phone_notice.py."""
import json
import re

from shared import phone_notice

TRACKER_RE = re.compile(r"^device_tracker\.[a-z0-9_]+$")
APP_NOTICE, NOTICE_ICON = "CorrerIA", "mdi:lightning-bolt"
# o nome do aparelho de cada rastreador e se ele é do app Home Assistant (o identificador mobile_app)
MODEL = ("{% set o = namespace(l=[]) %}{% for t in T %}{% set d = device_id(t) %}"
          "{% set o.l = o.l + [[t, (device_attr(d, 'name_by_user') or device_attr(d, 'name')) if d else none, "
          "(device_attr(d, 'identifiers') | map('first') | list) if d else []]] %}{% endfor %}{{ o.l | tojson }}")


def model(trackers):
    return "{% set T = " + json.dumps(sorted(t for t in trackers if TRACKER_RE.match(t))) + " %}" + MODEL


def devices(response):
    """{rastreador: {"nome", "app"} ou None (sem aparelho)} a partir da resposta do modelo; None se ela não serve."""
    try:
        v = json.loads(response) if isinstance(response, str) else response
    except ValueError:
        return None
    if not isinstance(v, list):
        return None
    out = {}
    for x in v:
        if isinstance(x, list) and len(x) == 3 and isinstance(x[0], str):
            out[x[0]] = {"nome": str(x[1]), "app": "mobile_app" in (x[2] or [])} if x[1] else None
    return out


def people_list(states, ha_services, render):
    """[{"id": "person.ana", "nome", "usuario", "celulares": [...]}], pelo nome. render(modelo) devolve o texto do POST /api/template (ou
    lança: aí vale o id do rastreador)."""
    folks = [s for s in states or [] if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("person.")]
    all_items, ap = {str(t) for s in folks for t in ((s.get("attributes") or {}).get("device_trackers") or [])}, None
    if all_items:
        try:
            ap = devices(render(model(all_items)))
        except Exception:  # noqa: BLE001  (sem o modelo: pelo id do rastreador)
            ap = None
    return [{"id": p["id"], "nome": p["nome"], "usuario": p["user_id"], "celulares": p["celulares"]} for p in phone_notice.of_states(folks, ha_services, ap)]


def app_title(title):
    return phone_notice.app_title(APP_NOTICE, title)


def body(title, message, tag, url=None, group="correria-rondas", channel="Rondas"):
    return phone_notice.body(APP_NOTICE, NOTICE_ICON, title, message, tag, url, group, channel)

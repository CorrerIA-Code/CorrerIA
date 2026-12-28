"""Os avisos no celular do CorrerIA. O aparelho de cada rastreador vem de um modelo (POST /api/template), que também dá o nome que a
pessoa pôs no aparelho; o resto é o shared/aviso_celular.py."""
import json
import re

from shared import aviso_celular
from shared.aviso_celular import celulares, slug  # noqa: F401

RASTREADOR_RE = re.compile(r"^device_tracker\.[a-z0-9_]+$")
APP_AVISO, ICONE_AVISO = "CorrerIA", "mdi:lightning-bolt"
# o nome do aparelho de cada rastreador e se ele é do app Home Assistant (o identificador mobile_app)
MODELO = ("{% set o = namespace(l=[]) %}{% for t in T %}{% set d = device_id(t) %}"
          "{% set o.l = o.l + [[t, (device_attr(d, 'name_by_user') or device_attr(d, 'name')) if d else none, "
          "(device_attr(d, 'identifiers') | map('first') | list) if d else []]] %}{% endfor %}{{ o.l | tojson }}")


def modelo(rastreadores):
    return "{% set T = " + json.dumps(sorted(t for t in rastreadores if RASTREADOR_RE.match(t))) + " %}" + MODELO


def aparelhos(resposta):
    """{rastreador: {"nome", "app"} ou None (sem aparelho)} a partir da resposta do modelo; None se ela não serve."""
    try:
        v = json.loads(resposta) if isinstance(resposta, str) else resposta
    except ValueError:
        return None
    if not isinstance(v, list):
        return None
    out = {}
    for x in v:
        if isinstance(x, list) and len(x) == 3 and isinstance(x[0], str):
            out[x[0]] = {"nome": str(x[1]), "app": "mobile_app" in (x[2] or [])} if x[1] else None
    return out


def pessoas(estados, servicos_ha, render):
    """[{"id": "person.ana", "nome", "usuario", "celulares": [...]}], pelo nome. render(modelo) devolve o texto do POST /api/template (ou
    lança: aí vale o id do rastreador)."""
    gente = [s for s in estados or [] if isinstance(s, dict) and str(s.get("entity_id", "")).startswith("person.")]
    todos, ap = {str(t) for s in gente for t in ((s.get("attributes") or {}).get("device_trackers") or [])}, None
    if todos:
        try:
            ap = aparelhos(render(modelo(todos)))
        except Exception:  # noqa: BLE001  (sem o modelo: pelo id do rastreador)
            ap = None
    return [{"id": p["id"], "nome": p["nome"], "usuario": p["user_id"], "celulares": p["celulares"]} for p in aviso_celular.dos_estados(gente, servicos_ha, ap)]


def titulo_do_app(titulo):
    return aviso_celular.titulo_do_app(APP_AVISO, titulo)


def corpo(titulo, mensagem, tag, url=None, grupo="correria-rondas", canal="Rondas"):
    return aviso_celular.corpo(APP_AVISO, ICONE_AVISO, titulo, mensagem, tag, url, grupo, canal)

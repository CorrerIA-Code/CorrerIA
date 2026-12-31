"""O quadro como a tela pede: as páginas, os modelos, o álbum e as mudanças."""

from datetime import datetime
from integrations import apps
from integrations import house_assist
import context
from services import config
from services import home_alerts
from services import parcels
from services import state
import settings
from board import catalog
from board import settings as board_settings
from board import apps as board_apps
from board import pages
from board import photos
from board import states
from board import energy
from board import feeds
from board import leisure
from board import nasa
from board import now
from board import preview


def _board_readings(uses):
    """O que as listas prontas leem dos apps: {chave: o que veio}, ou None. usa(*prontas): alguma lista é de uma delas."""
    of_apps = uses("atencao", *[m[0] for m in catalog.BOARD_MODELS if m[3] and m[0] not in catalog.EXTRAS and m[0] not in board_apps.HOME_Q])
    apps_ = feeds.apps_board() if of_apps else None
    extras = [t for t in catalog.EXTRAS if uses(t)]  # O Combustível e o Saldo e mês leem outra ferramenta do app
    if extras:
        apps_ = {**(apps_ or {}), **feeds.extras_board(extras)}
    if uses("rondas"):
        apps_ = {**(apps_ or {}), "correria:rondas": feeds.rounds_board()}
    if uses("encomendas"):
        apps_ = {**(apps_ or {}), "correria:encomendas": parcels.board_lines()}
    if uses("assuntos"):
        apps_ = {**(apps_ or {}), "correria:assuntos": leisure.followed_topics()}
    if uses("fotos"):
        apps_ = {**(apps_ or {}), "correria:fotos": photos.summary()}
    if uses("nasa"):
        apps_ = {**(apps_ or {}), "correria:nasa": nasa.PHOTO.page()}
    if uses("saude"):
        apps_ = {**(apps_ or {}), "correria:saude": now.health_board()}
    if uses("cotas"):  # Limites das integrações de todos os apps
        apps_ = {**(apps_ or {}), "correria:cotas": feeds.quotas_board()}
    if uses(*board_apps.HOME_Q):  # Os quadros dos números dos apps, da mesma leitura guardada
        apps_ = {**(apps_ or {}), "correria:casa": feeds.home_board()}
    if uses("casa_em_dia"):  # Onde está o último backup
        apps_ = {**(apps_ or {}), "casa:backup": energy.backup_board(), "casa:urgente": home_alerts.urgent_fix(), "casa:urgente_sem_ler": home_alerts.urgent_stale_since()}
    return apps_


def _board_of(q, est, map_data, every_one=False, visit=False):
    """As páginas das listas ligadas (todas: também com o quadro da Tela cheia desligado, para os Gráficos). A Energia do Home Assistant, a previsão
    do tempo e o agora dos apps só são lidos quando alguma lista ligada usa."""
    # A lista de um recurso desligado no app fica guardada, mas não vira página
    apps_list = context.APPS.item_list()
    q = dict(q, listas=[dict(l, ligada=False) if l["ligada"] and board_disabled(l.get("pronta"), apps_list) else l for l in q["listas"]])
    enabled_list = [l for l in q["listas"] if l["ligada"]]
    uses = lambda *ps: any(l.get("pronta") in ps for l in enabled_list)  # noqa: E731
    apps_ = _board_readings(uses)
    if visit:
        apps_ = catalog.now_with_visit(apps_)
    elif visit_now(config.load_config()):  # os Gráficos e a Prévia: só as linhas da família saem
        apps_ = catalog.now_with_visit(apps_, catalog.FAMILY_KIND)
    if uses("energia_hoje"):  # O histórico dos medidores de energia do Home Assistant
        apps_ = {**(apps_ or {}), "casa:energia_hoje": energy.energy_board_today()}
    if uses("agua_hoje"):  # O mesmo para os medidores de água
        apps_ = {**(apps_ or {}), "casa:agua_hoje": energy.energy_board_today("water")}
    if uses("energia_mes"):  # As estatísticas do mês (o recorder do Home Assistant, pelo WebSocket)
        apps_ = {**(apps_ or {}), "casa:energia_mes": energy.energy_board_month(est)}
    if uses("gas_hoje"):
        apps_ = {**(apps_ or {}), "casa:gas_hoje": energy.energy_board_today("gas")}
    if uses("solar"):
        apps_ = {**(apps_ or {}), "casa:solar": energy.solar_board()}
    return pages.board_pages(dict(q, ligado=True) if every_one else q, est, map_data, states.energy_board(est) if uses("energia", "comodos") else [],
                          states.weather_forecast(est) if uses("tempo") else None, apps_, context.AIR.now() if uses("tempo") else None)


def _board_app(kind):
    """O app de onde vem um quadro pronto; "" no da casa."""
    return catalog.MODEL[kind][3] if kind in catalog.MODEL else catalog.ONLY_WITH.get(kind, "").split(".")[0]


PHOTOS_PANEL = (1, 261, 0)  # a versão a partir da qual o painel da CronologIA desenha uma foto


def without_photo_panel():
    """Por que a Tela cheia daqui não mostra as fotos; "" quando mostra."""
    return "" if (settings.DEV and not settings.TOKEN) or state.panel_version() >= PHOTOS_PANEL else "Precisa do CronologIA 1.261.0 ou mais novo."


# O quadro que é do próprio CorrerIA: sem a opção dele, sai do Novo quadro, e o que já existe diz por quê
ONLY_PANEL = "Só aparece na Tela cheia, com o Quadro no painel ligado."
OWN_DISABLED = {"rondas": "As Rondas estão desligadas.", "encomendas": "As Encomendas estão desligadas.", "fotos": ONLY_PANEL, "nasa": ONLY_PANEL}


def board_disabled(kind, item_list=None):
    """O quadro pronto cujo recurso está desligado no app (quadro.SO_COM e o recursos do correria.json)."""
    item_list = context.APPS.item_list() if item_list is None else item_list
    if _board_app(kind) in apps.outside():
        return True
    if kind == "por_fazer":
        return bool(feeds.nothing_to_do(item_list))
    if kind == "rondas":
        return not config.enabled_rounds()
    if kind == "encomendas":
        return not parcels.has_parcels()
    if kind in ("fotos", "nasa") and not photos.panel_shows_boards(config.load_config()):
        return True
    if kind == "assuntos":
        return not leisure.topics_enabled()
    if kind == "fotos":
        return bool(without_photo_panel())
    return not apps.feature_enabled(item_list, catalog.ONLY_WITH.get(kind, ""))


def why_disabled(kind, name, item_list):
    """(por que o quadro pronto não aparece, se ele sai também do Novo quadro)."""
    if kind == "por_fazer":
        return feeds.nothing_to_do(item_list), True
    if kind == "fotos" and photos.panel_shows_boards(config.load_config()):
        return without_photo_panel(), False
    return (OWN_DISABLED[kind], True) if kind in OWN_DISABLED else (f"Desligado no {name}.", False)


def board_models():
    """O catálogo dos quadros prontos: [{tipo, nome, sub, app, disponivel}]. porque: «App desligado» (o app sem o CorrerIA ligado) ou
    «Desligado no <app>» (o recurso dele desligado lá); a lista que já estava no quadro fica, com o porquê. fora: o que nem aparece no
    Novo quadro quando não está disponível."""
    item_list = context.APPS.item_list()
    enabled, names, out = {a["app"] for a in item_list}, {k: n for k, n, _ in apps.FAMILY}, []
    for t, n, sub, app in catalog.BOARD_MODELS:
        if app in apps.outside():  # Nem aparece no Novo quadro; na lista que já existe, o porquê
            out.append({"tipo": t, "nome": n, "sub": sub, "app": app, "disponivel": False, "porque": f"O {names[app]} não está liberado para você.", "fora": True})
            continue
        no_app = bool(app) and app not in enabled and not (settings.DEV and not settings.TOKEN)
        why, gone = (f"Módulo desligado: o {names.get(app, app)} sem o CorrerIA ligado.", t == "por_fazer") if no_app else why_disabled(t, names.get(app) or 'CorrerIA', item_list) if board_disabled(t, item_list) else ("", False)
        out.append({"tipo": t, "nome": n, "sub": sub, "app": app, "disponivel": not why, "porque": why, **({"fora": True} if gone else {})})
    return out


def visit_now(c):
    """Há visita em casa: alguém tocou no botão hoje (passou da meia-noite, tudo volta)."""
    return c["visita_on"] and c["visita"] == datetime.now().strftime("%Y-%m-%d")


def board_pages():
    c = config.load_config()
    q, on = c["quadro"], c["quadro"]["ligado"] and c["quadros_on"]  # Os Quadros desligados, nada no painel
    est, map_data = states.board_states() if on else ([], {})
    vis = visit_now(c)
    return {"ligado": on, "trocas": q["trocas"], "visita": vis,
            "paginas": pages.for_screen(_board_of(catalog.with_visit(q) if vis else q, est, map_data, visit=vis)) if on else []}


DISABLED_BOARDS = "Os Quadros estão desligados (Configurações › Opções › Quadros; ou correria_mudar_opcoes com quadros true, se a pessoa pedir)."


def board_text():
    if not config.load_config()["quadros_on"]:
        return DISABLED_BOARDS
    est, map_data = states.board_states()
    # O texto vai para a IA (também pelo MCP): só o que está exposto ao Assist (a previsão do tempo fica)
    try:
        ok = states.exposed_assist()
    except Exception as e:  # noqa: BLE001
        settings.log(f"Quadros: não consegui ver o que está exposto ao Assist ({e}).")
        raise ValueError(house_assist.NO_ANSWER) from e
    if ok is not None:
        est = [x for x in est if x.get("entity_id") in ok or str(x.get("entity_id", "")).startswith("weather.")]
    q = config.load_config()["quadro"]
    # E o Atenção agora, que lê os apps e não é de um só, e os que leem outra ferramenta do app (o Saldo e mês, a Lista de compras): a IA lia «nada
    # para mostrar agora»
    outside = {t for t in (*catalog.ONLY_WITH, *OWN_DISABLED, "por_fazer", "assuntos", "fotos") if board_disabled(t)}
    ready = {l.get("pronta") for l in q["listas"]} - outside
    of_apps = any(p == "atencao" or p in catalog.MODEL and catalog.MODEL[p][3] for p in ready)
    read_items = {**((feeds.apps_board() or {}) if of_apps else {}), **(_board_readings(lambda *ps: any(p in ready for p in ps)) or {})}
    return pages.text(q, est, map_data, states.energy_board(est), states.weather_forecast(est), read_items or None, {a["app"] for a in context.APPS.item_list()}, outside, context.AIR.now(wait="tempo" in ready))


def _preview_or_nothing(l, lid):
    """Sem nada na casa, a página com a casa inventada; sem ela também, o Nada para mostrar agora."""
    p = preview.board_sample(l, lid)
    return {"pagina": p, "exemplo": True} if p else {"vazio": preview.NOTHING_NOW}


def board_change(args):
    """correria_mudar_quadro: ValueError diz o que vale (a IA lê e tenta de novo)."""
    if not config.load_config()["quadros_on"]:
        raise ValueError(DISABLED_BOARDS)
    if isinstance(args, dict) and (args.get("album") or args.get("fotos_de") == photos.FROM_FOLDER):
        photos.check_source({"pronta": "fotos", "album": args.get("album"), "origem": "" if args.get("album") else photos.FROM_FOLDER})
    est = states.board_states()[0]
    with settings.LOCK:  # na vez, como o salvar_config: a tela e a IA podem mudar juntas
        c = config.load_config()
        c["quadro"], txt = board_settings.do_change(c["quadro"], args if isinstance(args, dict) else {}, est)
        config.write_config(c)
    photos.PHOTO_ALBUM.wakes.set()
    nasa.PHOTO.wake.set()
    return txt

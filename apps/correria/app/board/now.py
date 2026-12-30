"""O Agora: as linhas do que pede atenção em cada app."""

import json
import re
import threading
import time
from datetime import datetime
from integrations import apps
from services import indicators
import context
from services import config
import settings
from board import catalog
from board import lines
from board import flights
from board import states
from board import feeds
from board import screen


# A tela Agora: as listas ligadas do Quadro e, no alto, Hoje nos apps, a ferramenta de leitura `agora` de cada app ({linhas: [{texto,
# detalhe?, tom?: atrasado|hoje}], total?}), sem a IA. Guardado 60 s, para a casa toda.
NOW_SEC = 5  # duas telas abertas juntas leem uma vez só; quem recarrega a página recebe o de agora
# O CronologIA e o InventarIA mandam até 40 de cada tipo, e um quadro mostra só um tipo: ficam todas aqui, e só o Hoje nos apps corta em 8
NOW_ROWS = 300
TODAY_ROWS = 8
_now_cache = {"t": 0.0, "v": None}
_now_of = {}  # {os apps que a pessoa não abre: o mesmo guardado, sem eles}


def _one_row(v, n=90):
    return " ".join(str(v or "").split())[:n]


def tool_accepted(app, name, field):
    """A ferramenta do app tem esse campo na entrada? Sem a lista, não. A falta de resposta guardada não decide: pergunta de novo, porque o
    app pode ter acabado de voltar."""
    try:
        cache = 0 if isinstance(context.APPS.kept(app), apps.NoResponse) else 60
        f = next((x for x in context.APPS.tools(app, cache)["ferramentas"] if x["nome"] == name), None)
    except Exception:  # noqa: BLE001 (sem a lista, vale o de antes: quem chama usa a ferramenta e ouve o erro dela)
        return False
    return bool(f and field in (f["entrada"].get("properties") or {}))


def clear_now(v):
    """O que a ferramenta agora de um app devolveu, só o que vale ({linhas, total}); None quando não é o formato."""
    if not isinstance(v, dict) or not isinstance(v.get("linhas"), list):
        return None
    rows = []
    for l in v["linhas"]:
        t = _one_row(l.get("texto")) if isinstance(l, dict) else ""
        if not t:
            continue
        d, hue = _one_row(l.get("detalhe")), l.get("tom") if l.get("tom") in ("atrasado", "hoje") else ""
        kind = l.get("tipo") if isinstance(l.get("tipo"), str) and re.fullmatch(r"[a-z_]{1,20}", l["tipo"]) else ""
        # O que o botão da linha abre no app (o tipo de um dos novos dele, pelo Adicionar: as Horas do GerencIA)
        new_item = l.get("novo") if isinstance(l.get("novo"), str) and re.fullmatch(r"[a-z_]{1,20}", l["novo"]) else ""
        rows.append({"texto": t, **({"detalhe": d} if d else {}), **({"tom": hue} if hue else {}), **({"tipo": kind} if kind else {}),
                       **({"novo": new_item} if new_item else {})})
        if len(rows) >= NOW_ROWS:
            break
    tot = v.get("total")
    total = tot if isinstance(tot, int) and not isinstance(tot, bool) and tot >= len(rows) else len(rows)
    # Do total do InventarIA, quantos são notas por lançar e novidades para ler, com os dois primeiros nomes de cada: vão para o quadro
    # InventarIA: por fazer, e o Consumíveis e garantias não os conta no «E mais». Os nomes saem de todas as linhas que o app mandou: as
    # notas e as novidades vêm no fim, depois das NOW_ROWS que ficam aqui
    make = {}
    for k, field, kinds in (("notas", "notas_por_lancar", ("nota",)), ("novidades", "novidades_para_ler", ("recall", "novidade"))):
        n = v.get(field)
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            continue
        dele = [l for l in v["linhas"] if isinstance(l, dict) and l.get("tipo") in kinds and _one_row(l.get("texto"))]
        names = list(dict.fromkeys(_one_row(l["texto"], 40) for l in dele))[:2]
        make[k] = {"n": min(n, 9999), **({"nomes": names} if names else {}), **({"recall": True} if any(l["tipo"] == "recall" for l in dele) else {})}
    other_items = sum(x["n"] for x in make.values())
    return {"linhas": rows, "total": min(total, 9999), **({"outros": min(other_items, 9999), "por_fazer": make} if make else {})}


def clear_scoreboard(v):
    """O placar da CronologIA (a ferramenta placar): {periodo, pessoas: [{nome, pontos}], lider, premio?}; None sem ele."""
    if not isinstance(v, dict) or not isinstance(v.get("pontos"), dict):
        return None
    people_list = [{"nome": _one_row(n, 40), "pontos": p} for n, p in v["pontos"].items()
               if _one_row(n, 40) and isinstance(p, (int, float)) and not isinstance(p, bool)][:8]
    if not people_list:
        return None
    per = v.get("periodo") if isinstance(v.get("periodo"), dict) else {}
    out = {"periodo": _one_row(per.get("nome"), 40), "pessoas": people_list, "lider": _one_row(v.get("lider"), 40)}
    if _one_row(v.get("premio"), 120):
        out["premio"] = _one_row(v.get("premio"), 120)
    return out


def _read_json(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def now_apps(person, scoreboard=False, so=None, muted_list=None):
    """Hoje nos apps e o placar da CronologIA: (apps, placar), perguntando a todos de uma vez, cada um com até 8 segundos. O placar vem no
    agora da CronologIA ou, sem ele ali, da ferramenta placar. so: só esse app (a prévia do Placar). mudos: o dicionário que recebe {app:
    nome} de quem não respondeu; o app sem a ferramenta não entra."""
    requests, without = [], {}
    for a in context.APPS.item_list():
        if so and a["app"] != so:
            continue
        try:
            tools = {f["nome"]: f for f in context.APPS.tools(a)["ferramentas"]}
        except Exception:  # noqa: BLE001 (o app fora do ar fica de fora)
            without[a["app"]] = a["nome"]
            continue
        if "agora" in tools:
            # As vacinas e os documentos só vêm para quem pede: um CorrerIA que não os esconde da visita não pede
            asks_family = a["app"] == "cronologia" and "familia" in ((tools["agora"].get("entrada") or {}).get("properties") or {})
            requests.append((a, "agora", {"familia": True} if asks_family else {}))
        elif scoreboard and a["app"] == "cronologia" and "placar" in tools:
            requests.append((a, "placar", {"limite": 1}))
    res = {}

    def ask_for(x):
        a, name, args = x
        try:
            res[(a["app"], name)] = _read_json(context.APPS.use(a, name, args, person, "CorrerIA", timeout=8))
        except Exception as e:  # noqa: BLE001
            settings.log(f"Agora: {a['nome']} não respondeu ({e})")
    ts = [threading.Thread(target=ask_for, args=(x,), daemon=True) for x in requests]
    for t in ts:
        t.start()
    for t in ts:
        t.join(10)
    apps_ = []
    for a, name, _ in requests:
        v = clear_now(res.get((a["app"], name))) if name == "agora" else None
        if v is not None:
            apps_.append({"app": a["app"], "nome": a["nome"], **v, **({"abrir": apps.panel_of(a)} if apps.panel_of(a) else {})})
        elif name == "agora":
            without[a["app"]] = a["nome"]
    if muted_list is not None:
        muted_list.update(without)
    of_now = res.get(("cronologia", "agora"))
    if screen.board_disabled("placar"):  # As Recompensas desligadas na CronologIA, sem placar
        return apps_, None
    return apps_, clear_scoreboard(of_now.get("placar") if isinstance(of_now, dict) else res.get(("cronologia", "placar")))


def home_charts(force=False):
    """GET /api/casa/graficos: {graficos, em}. Os cinco gráficos da casa (indicadores.tela), dos números que cada app
    manda (guardados 10 minutos), com o «Abrir o <app>» pelo endereço dele no Home Assistant."""
    t = context.IND.all_items(force=force)
    links = {a["app"]: (a["painel"], a["nome"]) for a in context.APPS.item_list() if a.get("painel")}
    return {"graficos": indicators.screen(t, links), "em": datetime.now().astimezone().isoformat(timespec="seconds")}


def health_board(wait=False):
    """A nota da casa (o indicadores.saude), da leitura guardada do home_board. E os mudos, quem não respondeu."""
    t = feeds.home_board(wait)
    return {**(indicators.health(t["apps"]) or {}), "mudos": indicators.muted_list(t)} if t else None


def now_data(person, force=False):
    """GET /api/agora: {paginas (as listas ligadas do Quadro, o Placar com os pontos), apps, em_dia, sem_resposta?}."""
    now, no = time.time(), apps.outside()
    cache = _now_of.setdefault(no, {"t": 0.0, "v": None}) if no else _now_cache  # Um guardado para quem abre os mesmos apps
    if not force and cache["v"] is not None and now - cache["t"] < NOW_SEC:
        return cache["v"]
    c = config.load_config()
    q = c["quadro"]
    est, map_data = states.board_states() if c["quadros_on"] else ([], {})
    pgs = [p for p in screen._board_of(q, est, map_data, every_one=True) if not p.get("fixo") and not p.get("fotos") and not p.get("nasa")] if c["quadros_on"] else []  # Os Quadros desligados, nenhum; Os da CronologIA só na Tela cheia
    muted_list = {}
    apps_list, scoreboard = now_apps(person, scoreboard=any(p.get("placar") for p in pgs), muted_list=muted_list)
    if not no:
        feeds._store_apps(apps_list, muted_list)  # Os quadros prontos dos apps aproveitam
    if screen.visit_now(c):
        apps_list = [catalog.now_with_visit({a["app"]: a}, catalog.FAMILY_KIND)[a["app"]] for a in apps_list]
    pgs =[dict(p, placar=scoreboard) if p.get("placar") else p for p in pgs if not p.get("placar") or scoreboard]
    quotas_lst = feeds.quotas_board(force=force)  # Cartão Limites das integrações direto nos Gráficos (igual ao quadro)
    # Com algum app ligado, o cartão aparece mesmo sem nenhuma cota lida, dizendo por quê (os apps ainda não responderam, ou nenhum tem chave)
    quotas_page = {"id": "cotas", "titulo": "Limites das integrações",
                 "linhas": flights._quotas(quotas_lst) if quotas_lst else [lines._nothing("Vendo os limites dos módulos…" if feeds._quotas_cache["indo"] or feeds._quotas_cache["v"] is None
                                                                                   else "Nenhum módulo mandou os limites")],
                 "estilo": "proprio", "vis": "barras", "ic": "sensor"} if quotas_lst or apps_list or context.APPS.item_list() else None
    v = {"paginas": pgs, "apps": [dict(a, linhas=a["linhas"][:TODAY_ROWS]) for a in apps_list if a["linhas"]],
         "em_dia": [a["nome"] for a in apps_list if not a["linhas"]],
         **({"sem_resposta": f"{lines.did_not_answer(sorted(muted_list.values()))}."} if muted_list else {}),
         **({"cotas": quotas_page} if quotas_page else {}),
         "em": datetime.now().astimezone().isoformat(timespec="seconds")}
    cache.update(t=now, v=v)
    return v

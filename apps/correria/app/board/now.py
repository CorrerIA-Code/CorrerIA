"""O Agora: as linhas do que pede atenção em cada app."""

import json
import re
import threading
import time
from datetime import datetime
from integrations import apps
from services import indicadores
import context
from services import config
import settings
from board import lines
from board import flights
from board import states
from board import feeds
from board import screen


# A tela Agora. As listas ligadas do Quadro (o Tempo, a energia, os sensores e o Placar, este pela ferramenta placar da CronologIA) e, no alto, Hoje
# nos apps: a ferramenta de leitura `agora` de cada app ({linhas: [{texto, detalhe?, tom?: atrasado|hoje}], total?}), sem a IA. Guardado 60 s (a casa
# toda).
AGORA_SEG = 25  # A tela pede a cada 30 s e sempre recebe o de agora (era 60: até um minuto e meio de atraso)
# Eram 8 linhas para tudo, e um quadro que mostra só um tipo (as Manutenções, as Garantias) dizia que não havia nenhuma quando ela vinha depois da
# oitava. O CronologIA e o InventarIA mandam até 40 de cada tipo: ficam todas, e só o Hoje nos apps corta em 8
AGORA_LINHAS = 300
HOJE_LINHAS = 8
_agora_cache = {"t": 0.0, "v": None}
_agora_de = {}  # {os apps que a pessoa não abre: o mesmo guardado, sem eles}


def _uma_linha(v, n=90):
    return " ".join(str(v or "").split())[:n]


def ferramenta_aceita(app, nome, campo):
    """A ferramenta do app tem esse campo na entrada? Sem a lista (o app fora do ar ou de antes), não. A falta de
    resposta guardada não decide: pergunta de novo (a nota em 3 vezes, lançada logo que o GerencIA voltava, perdia um centavo)."""
    try:
        cache = 0 if isinstance(context.APPS.guardado(app), apps.SemResposta) else 60
        f = next((x for x in context.APPS.ferramentas(app, cache)["ferramentas"] if x["nome"] == nome), None)
    except Exception:  # noqa: BLE001 (sem a lista, vale o de antes: quem chama usa a ferramenta e ouve o erro dela)
        return False
    return bool(f and campo in (f["entrada"].get("properties") or {}))


def limpar_agora(v):
    """O que a ferramenta agora de um app devolveu, só o que vale ({linhas, total}); None quando não é o formato."""
    if not isinstance(v, dict) or not isinstance(v.get("linhas"), list):
        return None
    linhas = []
    for l in v["linhas"]:
        t = _uma_linha(l.get("texto")) if isinstance(l, dict) else ""
        if not t:
            continue
        d, tom = _uma_linha(l.get("detalhe")), l.get("tom") if l.get("tom") in ("atrasado", "hoje") else ""
        tipo = l.get("tipo") if isinstance(l.get("tipo"), str) and re.fullmatch(r"[a-z_]{1,20}", l["tipo"]) else ""
        # O que o botão da linha abre no app (o tipo de um dos novos dele, pelo Adicionar: as Horas do GerencIA)
        novo = l.get("novo") if isinstance(l.get("novo"), str) and re.fullmatch(r"[a-z_]{1,20}", l["novo"]) else ""
        linhas.append({"texto": t, **({"detalhe": d} if d else {}), **({"tom": tom} if tom else {}), **({"tipo": tipo} if tipo else {}),
                       **({"novo": novo} if novo else {})})
        if len(linhas) >= AGORA_LINHAS:
            break
    tot = v.get("total")
    total = tot if isinstance(tot, int) and not isinstance(tot, bool) and tot >= len(linhas) else len(linhas)
    # Quantos do total são notas por lançar e novidades para ler (o InventarIA 1.215.0): o quadro Consumíveis e garantias não conta esses no «E
    # mais»: e cada um deles, com os dois primeiros nomes, para o quadro InventarIA: por fazer. Os nomes saem de todas as linhas que o app mandou: as
    # notas e as novidades vêm no fim, depois das AGORA_LINHAS que ficam aqui
    fazer = {}
    for k, campo, tipos in (("notas", "notas_por_lancar", ("nota",)), ("novidades", "novidades_para_ler", ("recall", "novidade"))):
        n = v.get(campo)
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            continue
        dele = [l for l in v["linhas"] if isinstance(l, dict) and l.get("tipo") in tipos and _uma_linha(l.get("texto"))]
        nomes = list(dict.fromkeys(_uma_linha(l["texto"], 40) for l in dele))[:2]
        fazer[k] = {"n": min(n, 9999), **({"nomes": nomes} if nomes else {}), **({"recall": True} if any(l["tipo"] == "recall" for l in dele) else {})}
    outros = sum(x["n"] for x in fazer.values())
    return {"linhas": linhas, "total": min(total, 9999), **({"outros": min(outros, 9999), "por_fazer": fazer} if fazer else {})}


def limpar_placar(v):
    """O placar da CronologIA (a ferramenta placar): {periodo, pessoas: [{nome, pontos}], lider, premio?}; None sem ele."""
    if not isinstance(v, dict) or not isinstance(v.get("pontos"), dict):
        return None
    pessoas = [{"nome": _uma_linha(n, 40), "pontos": p} for n, p in v["pontos"].items()
               if _uma_linha(n, 40) and isinstance(p, (int, float)) and not isinstance(p, bool)][:8]
    if not pessoas:
        return None
    per = v.get("periodo") if isinstance(v.get("periodo"), dict) else {}
    out = {"periodo": _uma_linha(per.get("nome"), 40), "pessoas": pessoas, "lider": _uma_linha(v.get("lider"), 40)}
    if _uma_linha(v.get("premio"), 120):
        out["premio"] = _uma_linha(v.get("premio"), 120)
    return out


def _ler_json(texto):
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return None


def agora_apps(pessoa, placar=False, so=None, mudos=None):
    """Hoje nos apps (os que têm a ferramenta agora) e o placar da CronologIA: (apps, placar). Os apps de uma vez, cada um com até 8 segundos. O
    placar vem no agora da CronologIA 1.126.0; numa de antes, pela ferramenta placar. so: só esse app (a prévia do Placar pergunta só à
    CronologIA). mudos: o dicionário que recebe {app: nome} de quem não respondeu; o app de antes, sem a ferramenta, não entra."""
    pedidos, sem = [], {}
    for a in context.APPS.lista():
        if so and a["app"] != so:
            continue
        try:
            nomes = {f["nome"] for f in context.APPS.ferramentas(a)["ferramentas"]}
        except Exception:  # noqa: BLE001 (o app fora do ar fica de fora)
            sem[a["app"]] = a["nome"]
            continue
        if "agora" in nomes:
            pedidos.append((a, "agora", {}))
        elif placar and a["app"] == "cronologia" and "placar" in nomes:
            pedidos.append((a, "placar", {"limite": 1}))
    res = {}

    def pedir(x):
        a, nome, args = x
        try:
            res[(a["app"], nome)] = _ler_json(context.APPS.usar(a, nome, args, pessoa, "CorrerIA", timeout=8))
        except Exception as e:  # noqa: BLE001
            settings.log(f"Agora: {a['nome']} não respondeu ({e})")
    ts = [threading.Thread(target=pedir, args=(x,), daemon=True) for x in pedidos]
    for t in ts:
        t.start()
    for t in ts:
        t.join(10)
    apps_ = []
    for a, nome, _ in pedidos:
        v = limpar_agora(res.get((a["app"], nome))) if nome == "agora" else None
        if v is not None:
            apps_.append({"app": a["app"], "nome": a["nome"], **v, **({"abrir": apps.painel_de(a)} if apps.painel_de(a) else {})})
        elif nome == "agora":
            sem[a["app"]] = a["nome"]
    if mudos is not None:
        mudos.update(sem)
    do_agora = res.get(("cronologia", "agora"))
    if screen.quadro_desligado("placar"):  # As Recompensas desligadas na CronologIA, sem placar
        return apps_, None
    return apps_, limpar_placar(do_agora.get("placar") if isinstance(do_agora, dict) else res.get(("cronologia", "placar")))


def casa_graficos(forcar=False):
    """GET /api/casa/graficos: {graficos, em}. Os cinco gráficos da casa (indicadores.tela), dos números que cada app
    manda (guardados 10 minutos), com o «Abrir o <app>» pelo endereço dele no Home Assistant."""
    t = context.IND.todos(forcar=forcar)
    links = {a["app"]: (a["painel"], a["nome"]) for a in context.APPS.lista() if a.get("painel")}
    return {"graficos": indicadores.tela(t, links), "em": datetime.now().astimezone().isoformat(timespec="seconds")}


def quadro_saude(esperar=False):
    """A nota da casa (o indicadores.saude), da leitura guardada do quadro_casa. E os mudos, quem não respondeu."""
    t = feeds.quadro_casa(esperar)
    return {**(indicadores.saude(t["apps"]) or {}), "mudos": indicadores.mudos(t)} if t else None


def agora_dados(pessoa, forcar=False):
    """GET /api/agora: {paginas (as listas ligadas do Quadro, o Placar com os pontos), apps, em_dia, sem_resposta?}."""
    agora, nao = time.time(), apps.fora()
    cache = _agora_de.setdefault(nao, {"t": 0.0, "v": None}) if nao else _agora_cache  # Um guardado para quem abre os mesmos apps
    if not forcar and cache["v"] is not None and agora - cache["t"] < AGORA_SEG:
        return cache["v"]
    c = config.ler_config()
    q = c["quadro"]
    est, mapa = states.quadro_estados() if c["quadros_on"] else ([], {})
    pags = [p for p in screen._quadro_de(q, est, mapa, todas=True) if not p.get("fixo") and not p.get("fotos")] if c["quadros_on"] else []  # Os Quadros desligados, nenhum; Os da CronologIA só na Tela cheia
    mudos = {}
    lista_apps, placar = agora_apps(pessoa, placar=any(p.get("placar") for p in pags), mudos=mudos)
    if not nao:
        feeds._guardar_apps(lista_apps, mudos)  # Os quadros prontos dos apps aproveitam
    pags =[dict(p, placar=placar) if p.get("placar") else p for p in pags if not p.get("placar") or placar]
    cotas_lst = feeds.quadro_cotas(forcar=forcar)  # Cartão Cotas das integrações direto nos Gráficos (igual ao quadro)
    # Com algum app ligado, o cartão aparece mesmo sem nenhuma cota lida, dizendo por quê (os apps ainda não responderam, ou nenhum tem chave)
    cotas_pag = {"id": "cotas", "titulo": "Cotas das integrações",
                 "linhas": flights._cotas(cotas_lst) if cotas_lst else [lines._nada("Lendo as cotas dos apps…" if feeds._cotas_cache["indo"] or feeds._cotas_cache["v"] is None
                                                                                   else "Nenhum app mandou as cotas")],
                 "estilo": "proprio", "vis": "barras", "ic": "sensor"} if cotas_lst or lista_apps or context.APPS.lista() else None
    v = {"paginas": pags, "apps": [dict(a, linhas=a["linhas"][:HOJE_LINHAS]) for a in lista_apps if a["linhas"]],
         "em_dia": [a["nome"] for a in lista_apps if not a["linhas"]],
         **({"sem_resposta": f"{lines.nao_respondeu(sorted(mudos.values()))}."} if mudos else {}),
         **({"cotas": cotas_pag} if cotas_pag else {}),
         "em": datetime.now().astimezone().isoformat(timespec="seconds")}
    cache.update(t=agora, v=v)
    return v

"""O andamento de cada dia: o que cada um viu, para os números e para o O que está parado."""
from datetime import datetime, timedelta

from services import title_rules as R
from data import store
import settings

# ---------------------------------------------------------------- O log do andamento (o O que está parado e os indicadores)
PROG_DIAS = 400


def prog_ler():
    """O log do andamento: {versao, dias: {AAAA-MM-DD: {ep: {id: episódios}, pg: {id: páginas}}}}, dos últimos 400 dias."""
    try:
        p = store.BANCO.ler("andamento")
    except (OSError, ValueError):
        return {"versao": 1, "dias": {}}
    return p if isinstance(p.get("dias"), dict) else {"versao": 1, "dias": {}}


def prog_posicoes(d):
    """{id: (situação, posição)}: o episódio em que cada série parou ((temp, ep)) e a página de cada livro."""
    out = {}
    for t in d.get("titulos") or []:
        if t.get("tipo") == "serie":
            out[t["id"]] = (t.get("situacao"), (int(t.get("temp") or 0), int(t.get("ep") or 0)), *([sorted(t.get("quem") or [])] if t.get("cada") is not None else []))
        elif t.get("tipo") == "livro":
            out[t["id"]] = (t.get("situacao"), int(t.get("pagina") or 0))
    return out


def prog_andou(antes, d):
    """O que andou de antes (o prog_posicoes da lista no disco) para d: {ep: {id: episódios}, pg: {id: páginas}}. Conta o
    que continua em andamento e o último episódio de uma série que acabou (um só); o Já vi de uma série pela metade, o Lido
    e o título novo não contam."""
    out = {"ep": {}, "pg": {}}
    for t in d["titulos"]:
        a = antes.get(t["id"])
        if not a:
            continue
        if t["tipo"] == "serie":
            if len(a) > 2 and a[2] != sorted(t["quem"]):
                continue  # Com o Cada um no seu, quem entra ou sai de Quem muda o episódio da casa, e ninguém viu nada
            n = R.eps_entre(t.get("temporadas"), a[1], (t["temp"], t["ep"]))
            if n and (t["situacao"] == "quero" or (a[0] == "quero" and n == 1)):
                out["ep"][t["id"]] = n
        elif t["tipo"] == "livro" and t["situacao"] == "quero" and (t.get("pagina") or 0) > a[1]:
            out["pg"][t["id"]] = t["pagina"] - a[1]
    return out


def prog_registrar(d):
    """O que andou desde a gravação de antes vai para o dia de hoje no andamento (o documento do banco, com 400
    dias). Nunca segura a gravação da lista."""
    try:
        andou = prog_andou(prog_posicoes(store.BANCO.ler("dados")), d)
        if not andou["ep"] and not andou["pg"]:
            return
        p = prog_ler()
        hoje = settings.agora_iso()[:10]
        dia = p["dias"].setdefault(hoje, {})
        for k, xs in ((k, xs) for k, xs in andou.items() if xs):
            soma = dia.setdefault(k, {})
            for tid, n in xs.items():
                soma[tid] = soma.get(tid, 0) + n
        corte = (datetime.fromisoformat(hoje) - timedelta(days=PROG_DIAS)).date().isoformat()
        p.update(versao=1, dias={k: v for k, v in p["dias"].items() if k > corte})
        store.BANCO.gravar("andamento", p)
    except FileNotFoundError:  # a primeira gravação de uma casa nova: não há lista de antes para comparar
        return
    except Exception as e:  # noqa: BLE001 (o arquivo de antes estragado, um título torto: a lista grava do mesmo jeito)
        settings.log("Andamento:", type(e).__name__, e)


def prog_desfazer(era, t):
    """O Desfazer de um episódio (ou de uma página): o que tinha andado de era até t sai do dia de hoje."""
    try:
        andou = prog_andou(prog_posicoes({"titulos": [era]}), {"titulos": [t]})
        p = prog_ler()
        dia = p["dias"].get(settings.agora_iso()[:10]) or {}
        for k, xs in andou.items():
            for tid, n in xs.items():
                resta = (dia.get(k) or {}).get(tid, 0) - n
                if resta > 0:
                    dia[k][tid] = resta
                elif tid in (dia.get(k) or {}):
                    del dia[k][tid]
        if andou["ep"] or andou["pg"]:
            store.BANCO.gravar("andamento", p)
    except Exception as e:  # noqa: BLE001 (o log do andamento nunca segura a lista)
        settings.log("Andamento:", type(e).__name__, e)


def prog_somar(dias, sinal):
    """Os episódios de uma importação ({dia: {id: quantos}}) entram no andamento (sinal 1), cada um no dia em que foi visto, ou saem
    dele, no Desfazer (sinal -1)."""
    try:
        p, corte = prog_ler(), (datetime.fromisoformat(settings.agora_iso()[:10]) - timedelta(days=PROG_DIAS)).date().isoformat()
        for dia, xs in dias.items():
            if dia <= corte:
                continue
            soma = p["dias"].setdefault(dia, {}).setdefault("ep", {})
            for tid, n in xs.items():
                soma[tid] = soma.get(tid, 0) + sinal * n
                if soma[tid] <= 0:
                    del soma[tid]
        store.BANCO.gravar("andamento", p)
    except Exception as e:  # noqa: BLE001 (o log do andamento nunca segura a lista)
        settings.log("Andamento:", type(e).__name__, e)

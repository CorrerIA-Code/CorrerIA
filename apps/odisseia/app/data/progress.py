"""O andamento de cada dia: o que cada um viu, para os números e para o O que está parado."""
from datetime import datetime, timedelta

from services import title_rules as R
from services.number_options import NUMBERS
from shared import house_numbers
from data import store
import settings

# ---------------------------------------------------------------- O log do andamento (o O que está parado e os indicadores)


def progress_read():
    """O log do andamento: {versao, dias: {AAAA-MM-DD: {ep: {id: episódios}, pg: {id: páginas}}}}, dos dias que a casa escolheu guardar."""
    try:
        p = store.DATABASE.read("andamento")
    except (OSError, ValueError):
        return {"versao": 1, "dias": {}}
    return p if isinstance(p.get("dias"), dict) else {"versao": 1, "dias": {}}


def progress_positions(d):
    """{id: (situação, posição)}: o episódio em que cada série parou ((temp, ep)) e a página de cada livro."""
    out = {}
    for t in d.get("titulos") or []:
        if t.get("tipo") == "serie":
            out[t["id"]] = (t.get("situacao"), (int(t.get("temp") or 0), int(t.get("ep") or 0)), *([sorted(t.get("quem") or [])] if t.get("cada") is not None else []))
        elif t.get("tipo") == "livro":
            out[t["id"]] = (t.get("situacao"), int(t.get("pagina") or 0))
    return out


def progress_advanced(before, d):
    """O que andou de antes (o progress_positions da lista no disco) para d: {ep: {id: episódios}, pg: {id: páginas}}. Conta o
    que continua em andamento e o último episódio de uma série que acabou (um só); o Já vi de uma série pela metade, o Lido
    e o título novo não contam."""
    out = {"ep": {}, "pg": {}}
    for t in d["titulos"]:
        a = before.get(t["id"])
        if not a:
            continue
        if t["tipo"] == "serie":
            if len(a) > 2 and a[2] != sorted(t["quem"]):
                continue  # Com o Cada um no seu, quem entra ou sai de Quem muda o episódio da casa, e ninguém viu nada
            n = R.eps_between(t.get("temporadas"), a[1], (t["temp"], t["ep"]))
            if n and (t["situacao"] == "quero" or (a[0] == "quero" and n == 1)):
                out["ep"][t["id"]] = n
        elif t["tipo"] == "livro" and t["situacao"] == "quero" and (t.get("pagina") or 0) > a[1]:
            out["pg"][t["id"]] = t["pagina"] - a[1]
    return out


def _cutoff():
    """O último dia que já não fica: antes dele, o andamento passou do prazo da casa ("": fica para sempre)."""
    keep = house_numbers.get(NUMBERS, store._choices(), "historico_dias")
    return (datetime.fromisoformat(settings.now_iso()[:10]) - timedelta(days=keep)).date().isoformat() if keep else ""


def progress_record(d):
    """O que andou desde a gravação de antes vai para o dia de hoje no andamento (o documento do banco, com
    os dias que a casa escolheu guardar). Nunca segura a gravação da lista."""
    try:
        advanced = progress_advanced(progress_positions(store.DATABASE.read("dados")), d)
        if not advanced["ep"] and not advanced["pg"]:
            return
        p = progress_read()
        today = settings.now_iso()[:10]
        day = p["dias"].setdefault(today, {})
        for k, xs in ((k, xs) for k, xs in advanced.items() if xs):
            total = day.setdefault(k, {})
            for tid, n in xs.items():
                total[tid] = total.get(tid, 0) + n
        cutoff = _cutoff()
        p.update(versao=1, dias={k: v for k, v in p["dias"].items() if k > cutoff})
        store.DATABASE.write("andamento", p)
    except FileNotFoundError:  # a primeira gravação de uma casa nova: não há lista de antes para comparar
        return
    except Exception as e:  # noqa: BLE001 (o arquivo de antes estragado, um título torto: a lista grava do mesmo jeito)
        settings.log("Andamento:", type(e).__name__, e)


def progress_undo(was, t):
    """O Desfazer de um episódio (ou de uma página): o que tinha andado de era até t sai do dia de hoje."""
    try:
        advanced = progress_advanced(progress_positions({"titulos": [was]}), {"titulos": [t]})
        p = progress_read()
        day = p["dias"].get(settings.now_iso()[:10]) or {}
        for k, xs in advanced.items():
            for tid, n in xs.items():
                remains = (day.get(k) or {}).get(tid, 0) - n
                if remains > 0:
                    day[k][tid] = remains
                elif tid in (day.get(k) or {}):
                    del day[k][tid]
        if advanced["ep"] or advanced["pg"]:
            store.DATABASE.write("andamento", p)
    except Exception as e:  # noqa: BLE001 (o log do andamento nunca segura a lista)
        settings.log("Andamento:", type(e).__name__, e)


def progress_add(days, signal):
    """Os episódios de uma importação ({dia: {id: quantos}}) entram no andamento (sinal 1), cada um no dia em que foi visto, ou saem
    dele, no Desfazer (sinal -1)."""
    try:
        p, cutoff = progress_read(), _cutoff()
        for day, xs in days.items():
            if day <= cutoff:
                continue
            total = p["dias"].setdefault(day, {}).setdefault("ep", {})
            for tid, n in xs.items():
                total[tid] = total.get(tid, 0) + signal * n
                if total[tid] <= 0:
                    del total[tid]
        store.DATABASE.write("andamento", p)
    except Exception as e:  # noqa: BLE001 (o log do andamento nunca segura a lista)
        settings.log("Andamento:", type(e).__name__, e)

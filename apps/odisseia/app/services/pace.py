"""No seu ritmo, acaba em 9 dias. O log do andamento diz quantas páginas e quantos episódios cada título andou em cada dia. Daqui sai quanto
ele anda por dia, no último mês, e, com o que falta, em quantos dias acaba; com um dia para terminar, quanto por dia. A tela faz a mesma
conta com o `ritmo` do estado."""
import math
from datetime import date, timedelta

from services import title_rules as R

DIALOG, MINIMUM, MAXIMUM = 28, 3, 365  # os dias que contam; quantos precisam ter passado; acima disso, o app não palpita


def measure(prog, today):
    """{id: quantas páginas ou episódios por dia}. O primeiro dia marcado é o ponto de partida (a página 120 de quem começou a marcar no meio
    do livro não é ritmo): conta o que andou depois dele, pelos dias que passaram até hoje."""
    since, until, advanced = (today - timedelta(days=DIALOG)).isoformat(), today.isoformat(), {}
    for day in sorted(prog.get("dias") or {}):
        if since <= day <= until and isinstance(prog["dias"][day], dict):
            for k in ("ep", "pg"):
                for tid, n in (prog["dias"][day].get(k) or {}).items():
                    advanced.setdefault(tid, []).append((day, n))
    out = {}
    for tid, xs in advanced.items():
        days, n = (today - date.fromisoformat(xs[0][0])).days, sum(q for _, q in xs[1:])
        if days >= MINIMUM and n > 0:
            out[tid] = round(n / days, 3)
    return out


def missing(t):
    """Quantas páginas (de um livro em Lendo) ou quantos episódios que já saíram (de uma série em andamento); 0: nada, ou o app não sabe."""
    if t["tipo"] == "livro":
        return max(0, (t.get("paginas") or 0) - t["pagina"]) if R.is_reading(t) else 0
    return (R.still_missing(t) or 0) if t["tipo"] == "serie" and R.in_progress(t) and t.get("cada") is None else 0


def sentences(t, pace, today):
    """«no ritmo da casa, acaba em 9 dias» e «para terminar até 31/01/2027, 12 páginas por dia», o que houver."""
    n, r, end, out = missing(t), (pace or {}).get(t["id"]), t.get("terminar"), []
    if not n:
        return out
    days = math.ceil(n / r) if r else 0
    if 0 < days <= MAXIMUM:
        out.append(f"no ritmo da casa, {'acaba' if t['tipo'] == 'livro' or t.get('fim') else 'fica em dia'} em {days} {'dia' if days == 1 else 'dias'}")
    if end and end >= today:
        k, unit = math.ceil(n / ((date.fromisoformat(end) - date.fromisoformat(today)).days + 1)), ("página", "páginas") if t["tipo"] == "livro" else ("episódio", "episódios")
        out.append(f"para terminar até {R.br_date(end)}, {k} {unit[0] if k == 1 else unit[1]} por dia")
    return out

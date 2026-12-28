"""No seu ritmo, acaba em 9 dias.

O log do andamento (/data/andamento.json, do server.py) diz quantas páginas e quantos episódios cada título andou em cada dia. Daqui sai quanto ele
anda por dia, no último mês, e, com o que falta, em quantos dias acaba. Com um dia para terminar, quanto por dia. A tela faz a mesma conta com o
`ritmo` do estado. Só biblioteca padrão."""
import math
from datetime import date, timedelta

from services import regras as R

JANELA, MINIMO, MAXIMO = 28, 3, 365  # os dias que contam; quantos precisam ter passado; acima disso, o app não palpita


def medir(prog, hoje):
    """{id: quantas páginas ou episódios por dia}. O primeiro dia marcado é o ponto de partida (a página 120 de quem começou a marcar no meio
    do livro não é ritmo): conta o que andou depois dele, pelos dias que passaram até hoje."""
    desde, ate, andou = (hoje - timedelta(days=JANELA)).isoformat(), hoje.isoformat(), {}
    for dia in sorted(prog.get("dias") or {}):
        if desde <= dia <= ate and isinstance(prog["dias"][dia], dict):
            for k in ("ep", "pg"):
                for tid, n in (prog["dias"][dia].get(k) or {}).items():
                    andou.setdefault(tid, []).append((dia, n))
    out = {}
    for tid, xs in andou.items():
        dias, n = (hoje - date.fromisoformat(xs[0][0])).days, sum(q for _, q in xs[1:])
        if dias >= MINIMO and n > 0:
            out[tid] = round(n / dias, 3)
    return out


def falta(t):
    """Quantas páginas (de um livro em Lendo) ou quantos episódios que já saíram (de uma série em andamento); 0: nada, ou o app não sabe."""
    if t["tipo"] == "livro":
        return max(0, (t.get("paginas") or 0) - t["pagina"]) if R.lendo(t) else 0
    return (R.faltam(t) or 0) if t["tipo"] == "serie" and R.em_andamento(t) and t.get("cada") is None else 0


def frases(t, ritmo, hoje):
    """«no ritmo da casa, acaba em 9 dias» e «para terminar até 31/01/2027, 12 páginas por dia», o que houver."""
    n, r, fim, out = falta(t), (ritmo or {}).get(t["id"]), t.get("terminar"), []
    if not n:
        return out
    dias = math.ceil(n / r) if r else 0
    if 0 < dias <= MAXIMO:
        out.append(f"no ritmo da casa, {'acaba' if t['tipo'] == 'livro' or t.get('fim') else 'fica em dia'} em {dias} {'dia' if dias == 1 else 'dias'}")
    if fim and fim >= hoje:
        k, un = math.ceil(n / ((date.fromisoformat(fim) - date.fromisoformat(hoje)).days + 1)), ("página", "páginas") if t["tipo"] == "livro" else ("episódio", "episódios")
        out.append(f"para terminar até {R.data_br(fim)}, {k} {un[0] if k == 1 else un[1]} por dia")
    return out

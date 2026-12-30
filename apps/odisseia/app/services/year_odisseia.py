"""O que a casa concluiu num ano, para a
página do CorrerIA: os títulos com a data de quando foram concluídos, os episódios e as páginas.
O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n}, mais: [frase]}."""
from datetime import date

from services import title_rules as R
from reports import report_odisseia as report


def _thousand(n):
    return f"{n:,}".replace(",", ".")


def of_home(d, year, people_list=(), prog=None, today=None):
    today = today or date.today()
    a, base = str(year), R.visible(d)
    seen_items = [t for t in base if t["situacao"] == "visto" and str(t.get("visto_em") or "")[:4] == a]
    days = [str(t.get(k) or "")[:10] for t in base for k in ("criado", "visto_em") if t.get(k)]
    start = max(min(days, default=today.isoformat()), f"{a}-01-01")
    months, by, genres = {}, {}, {}
    names = {p["id"]: p["nome"].split(" ")[0] for p in people_list} if d["ajustes"].get("quem") is not False and len(people_list) > 1 else {}
    for t in seen_items:
        m = t["visto_em"][:7]
        months[m] = months.get(m, 0) + 1
        for q in dict.fromkeys(t.get("quem") or []):
            if q in names:
                by[names[q]] = by.get(names[q], 0) + 1
        for g in t.get("generos") or []:
            genres[g] = genres.get(g, 0) + 1
    lig, more = R.enabled_kinds(d), []
    if len({t["tipo"] for t in seen_items}) > 1:
        more.append(f"{report._by_kind(seen_items)}.")
    eps = sum(n for m, n in report.episodes_per_month(prog).items() if m[:4] == a) if "serie" in lig else 0
    if eps:
        more.append(f"{_thousand(eps)} {'episódio visto' if eps == 1 else 'episódios vistos'}.")
    pg = sum(n for t in base if t["tipo"] == "livro" for m, n in (t.get("paginas_mes") or {}).items() if m[:4] == a)
    if pg:
        more.append(f"{_thousand(pg)} {'página lida' if pg == 1 else 'páginas lidas'}.")
    if genres:
        g = min(genres, key=lambda x: (-genres[x], x))
        if genres[g] > 1:
            more.append(f"O gênero do ano foi {g}, com {genres[g]} títulos.")
    return {"app": "odisseia", "ano": year, "desde": start, "ate": today.isoformat() if today.year == year else f"{a}-12-31",
            "feito": {"n": len(seen_items), "um": "título concluído", "muitos": "títulos concluídos"}, "pessoas": by, "meses": months, "mais": more}

"""O que a casa concluiu num ano, para a
página do CorrerIA: os títulos com a data de quando foram concluídos, os episódios e as páginas.
O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n}, mais: [frase]}."""
from datetime import date

from services import title_rules as R
from reports import report_odisseia as relatorio


def _mil(n):
    return f"{n:,}".replace(",", ".")


def da_casa(d, ano, pessoas=(), prog=None, hoje=None):
    hoje = hoje or date.today()
    a, base = str(ano), R.visiveis(d)
    vistos = [t for t in base if t["situacao"] == "visto" and str(t.get("visto_em") or "")[:4] == a]
    dias = [str(t.get(k) or "")[:10] for t in base for k in ("criado", "visto_em") if t.get(k)]
    inicio = max(min(dias, default=hoje.isoformat()), f"{a}-01-01")
    meses, por, generos = {}, {}, {}
    nomes = {p["id"]: p["nome"].split(" ")[0] for p in pessoas} if d["ajustes"].get("quem") is not False and len(pessoas) > 1 else {}
    for t in vistos:
        m = t["visto_em"][:7]
        meses[m] = meses.get(m, 0) + 1
        for q in dict.fromkeys(t.get("quem") or []):
            if q in nomes:
                por[nomes[q]] = por.get(nomes[q], 0) + 1
        for g in t.get("generos") or []:
            generos[g] = generos.get(g, 0) + 1
    lig, mais = R.tipos_ligados(d), []
    if len({t["tipo"] for t in vistos}) > 1:
        mais.append(f"{relatorio._por_tipo(vistos)}.")
    eps = sum(n for m, n in relatorio.episodios_por_mes(prog).items() if m[:4] == a) if "serie" in lig else 0
    if eps:
        mais.append(f"{_mil(eps)} {'episódio visto' if eps == 1 else 'episódios vistos'}.")
    pg = sum(n for t in base if t["tipo"] == "livro" for m, n in (t.get("paginas_mes") or {}).items() if m[:4] == a)
    if pg:
        mais.append(f"{_mil(pg)} {'página lida' if pg == 1 else 'páginas lidas'}.")
    if generos:
        g = min(generos, key=lambda x: (-generos[x], x))
        if generos[g] > 1:
            mais.append(f"O gênero do ano foi {g}, com {generos[g]} títulos.")
    return {"app": "odisseia", "ano": ano, "desde": inicio, "ate": hoje.isoformat() if hoje.year == ano else f"{a}-12-31",
            "feito": {"n": len(vistos), "um": "título concluído", "muitos": "títulos concluídos"}, "pessoas": por, "meses": meses, "mais": mais}

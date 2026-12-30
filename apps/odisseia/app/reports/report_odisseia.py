"""Os Gráficos e o Relatório da jornada: a mesma conta para as duas telas, o PDF (o app do Home Assistant no Android não imprime) e a
ferramenta graficos do CorrerIA. Só os títulos à vista: os tipos ligados e, sem o Guardar o que foi concluído, nada do que foi concluído."""
from shared import pdf_parts
import math
import re
from datetime import date, datetime, timedelta
from itertools import groupby

from shared import pdf
from services import title_rules as R

# o período: um título entra pela data dele, a de quando foi concluído (visto) ou, no Quero ver, a de quando entrou na lista: as opções do Período da
# família, na ordem de todos os apps, e o Outro, com as duas datas escolhidas (de e ate)
DATE_RANGES = {"mes": "Este mês", "mes-passado": "Mês passado", "90d": "Últimos 3 meses", "ano": "Este ano", "12m": "Último ano",
            "tudo": "Tudo", "outro": "Outro"}
DATES = "Diga o começo e o fim do período em de e ate (AAAA-MM-DD); sem o ate, vale até hoje."
MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
LONG_MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
TOP = 10  # as linhas de um gráfico (os gêneros, as plataformas)
KIND_IC = {"serie": "tv", "filme": "film", "jogo": "gamepad", "livro": "book-open"}
NAMES = {"serie": "Séries", "filme": "Filmes", "jogo": "Jogos", "livro": "Livros"}
# Um cartão de cada tipo
OF_THEM = {"serie": "das séries", "filme": "dos filmes", "jogo": "dos jogos", "livro": "dos livros"}
WHERE_TITLE = {"serie": "Onde assisto as séries", "filme": "Onde assisto os filmes", "jogo": "Plataformas dos jogos"}
WHO_TITLE = {"serie": "Quem vê mais séries", "filme": "Quem vê mais filmes", "jogo": "Quem joga mais", "livro": "Quem lê mais"}
WHO_ONE = {"serie": "Quem vê as séries", "filme": "Quem vê os filmes", "jogo": "Quem joga", "livro": "Quem lê"}
PERSON_COLOR = ["azul", "rosa", "verde", "laranja", "lilas", "turquesa", "ouro", "coral", "menta", "indigo", "vermelho"]  # pela ordem da casa
MEASURE_UNIT = {"serie": ["série", "séries"], "filme": ["filme", "filmes"], "jogo": ["jogo", "jogos"], "livro": ["livro", "livros"]}
ORDER = list(R.KINDS)  # a ordem dos tipos da tela (filmes, séries, jogos e livros, a mesma em todas)
# a cor de cada categoria no PDF: a da paleta da família que se lê no branco (o ink do PALETA do palette.js)
COLORS = {"vermelho": "#C42A1F", "coral": "#B23909", "laranja": "#A34A07", "ouro": "#8A6100", "verde": "#3F7A17", "menta": "#0E7A57",
         "turquesa": "#0B7285", "azul": "#0B67A8", "indigo": "#3D4BC2", "lilas": "#6D3FD6", "rosa": "#BE185D", "grafite": "#4E5560"}


def iso_date(v):
    """A data escrita AAAA-MM-DD, ou None."""
    try:
        return date.fromisoformat(v) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v or "")) else None
    except ValueError:
        return None


def limits(date_range, today, src="", until=""):
    """O primeiro e o último dia do período (AAAA-MM-DD). None: sem começo (o Tudo) ou até hoje. No Outro, as duas datas escolhidas: sem o ate, ou
    com um depois de hoje, até hoje."""
    if date_range == "mes":
        return today.replace(day=1).isoformat(), None
    if date_range == "mes-passado":
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1).isoformat(), end.isoformat()
    if date_range == "90d":
        return (today - timedelta(days=89)).isoformat(), None
    if date_range == "ano":
        return date(today.year, 1, 1).isoformat(), None
    if date_range == "12m":
        a, m = divmod(today.year * 12 + today.month - 1 - 11, 12)
        return date(a, m + 1, 1).isoformat(), None
    if date_range == "outro":
        ini, end = iso_date(src), iso_date(until) if until else today
        if not ini or not end:
            raise ValueError(DATES)
        end = min(end, today)
        if ini > end:
            raise ValueError("O começo do período (de) precisa ser antes do fim (ate) e até hoje.")
        return ini.isoformat(), end.isoformat()
    return None, None


def dates_text(src, until, today):
    """O Outro pelo nome das datas, como na tela (o dates_text da tela): «1 a 15 de dez», «23 dez a 5 jan»; um dia só,
    «15 de dez»; com o ano quando não é o de agora."""
    a, b = date.fromisoformat(src), date.fromisoformat(until)
    year = lambda x, before: "" if x.year == today.year else f"{before}{x.year}"  # noqa: E731
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day}{'' if a == b else f' a {b.day}'} de {MONTHS[b.month - 1]}{year(b, ' de ')}"
    return " a ".join(f"{x.day} {MONTHS[x.month - 1]}{year(x, ' ')}" for x in (a, b))


def date_of(t):
    """A data do título para o período: a de quando foi concluído; no Quero ver (ou sem ela), a de quando entrou."""
    return (t.get("visto_em") if t["situacao"] == "visto" else "") or str(t.get("criado") or "")[:10]


def plural(n, one, several):
    return f"{n} {one if n == 1 else several}"


def _br(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso and len(iso) >= 10 else ""


def _count(pairs):
    """[(nome, extra)] → as linhas do mais comum para o menos (no empate, pelo nome), cada uma {nome, n}."""
    c = {}
    for name in pairs:
        c[name] = c.get(name, 0) + 1
    return [{"nome": k, "n": v} for k, v in sorted(c.items(), key=lambda kv: (-kv[1], R.strip_accent(kv[0])))]


def _months(ini, until):
    """Os meses dos gráficos de um mês a mês: os do período, até 12 (Tudo: os 12 últimos). ate: o último dia (uma data)."""
    end = until.year * 12 + until.month - 1
    first = end - 11 if not ini else max(end - 11, int(ini[:4]) * 12 + int(ini[5:7]) - 1)
    return [f"{k // 12:04d}-{k % 12 + 1:02d}" for k in range(first, end + 1)]


# Os Gráficos dizem o que pede atenção, cada um com a frase do bom ou do ruim: a fila cresce ou diminui, o que está parado, há quanto tempo
# a lista Quero espera e os jogos sem plataforma. As plataformas e as categorias ficam só no Relatório da jornada (o rel de cada gráfico);
# os gêneros, nos dois. O andamento de cada dia vem do log (/data/andamento.json)
STOPPED = 30  # sem andar há 30 dias: parado
STALE = 183  # na lista há mais de 6 meses
RANGES = [(30, "Até 1 mês"), (91, "1 a 3 meses"), (183, "3 a 6 meses"), (365, "6 meses a 1 ano"), (None, "Mais de 1 ano")]
REPORT_ONLY = ("plataformas_", "categorias")
QUEUE = "Entraram e concluídos"
MAX_STALLED = 8  # as linhas do cartão (a frase conta todos)


def _days(iso, today):
    try:
        return max(0, (today - date.fromisoformat(str(iso)[:10])).days)
    except ValueError:
        return 0


def time_txt(n):
    """45 → «45 dias»; 75 → «2 meses»; 400 → «1 ano»."""
    if n < 60:
        return plural(n, "dia", "dias")
    if n < 365:
        return f"{n // 30} meses"
    return plural(n // 365, "ano", "anos")


def _log_days(prog):
    days = (prog or {}).get("dias")
    return {k: v for k, v in days.items() if isinstance(v, dict)} if isinstance(days, dict) else {}


def last_progress(prog):
    """O log do andamento ({dias: {AAAA-MM-DD: {ep: {id: n}, pg: {id: n}}}}) → {id: o último dia em que andou}."""
    out = {}
    for day, v in sorted(_log_days(prog).items()):
        for k in ("ep", "pg"):
            out.update(dict.fromkeys(v.get(k) if isinstance(v.get(k), dict) else {}, day))
    return out


def _fits(day, cuts):
    """O dia está no período do Outro? (corta: as duas datas; None: nos outros períodos, os meses contam inteiros)"""
    return not cuts or cuts[0] <= day <= cuts[1]


def clipped(cuts, today):
    """Os meses que as datas do Outro não pegam inteiros (AAAA-MM)."""
    if not cuts:
        return set()
    src, until = (date.fromisoformat(x) for x in cuts)
    return ({cuts[0][:7]} if src.day > 1 else set()) | ({cuts[1][:7]} if until != today and (until + timedelta(days=1)).day > 1 else set())


def pages_per_month(books, prog, months, cuts=None, today=None):
    """{AAAA-MM: as páginas lidas no mês}, pelo paginas_mes de cada livro; o mês que as datas do Outro cortam, só com os dias
    delas (o log do andamento)."""
    out = {m: sum((t.get("paginas_mes") or {}).get(m, 0) for t in books) for m in months}
    ids, cutoff = {t["id"] for t in books}, clipped(cuts, today) & set(months)
    out.update(dict.fromkeys(cutoff, 0))
    for day, v in _log_days(prog).items() if cutoff else ():
        if day[:7] in cutoff and _fits(day, cuts):
            pg = v.get("pg") if isinstance(v.get("pg"), dict) else {}
            out[day[:7]] += sum(n for i, n in pg.items() if i in ids and isinstance(n, int) and not isinstance(n, bool))
    return out


def episodes_per_month(prog, cuts=None):
    """{AAAA-MM: os episódios vistos no mês}, pelo log do andamento."""
    out = {}
    for day, v in _log_days(prog).items():
        if not _fits(day, cuts):
            continue
        ep = v.get("ep") if isinstance(v.get("ep"), dict) else {}
        out[day[:7]] = out.get(day[:7], 0) + sum(n for n in ep.values() if isinstance(n, int) and not isinstance(n, bool))
    return out


STILL_QUEUE = "O gráfico aparece quando um título entrar na lista ou for concluído."
NOTHING_IN_PERIOD = "Nada nesse período."  # Num período que já acabou, não há o que esperar


def still(k, icon_name, title, text):
    """O gráfico ainda sem dados, com a frase de quando aparece no lugar do desenho."""
    return {"k": k, "icone": icon_name, "titulo": title, "vazio": text, "linhas": [], "total": 0, "sinal": "neutro"}


def month_by_month(k, icon_name, title, by_month, months, measure_unit, still_txt, open_items):
    """As colunas de um mês a mês (os episódios, as páginas) com o sinal de subir ou cair: o último mês fechado contra o de antes. Sem nada
    no período, a frase de quando aparece. abertos: os meses que ainda não fecharam (o de agora) ou que as datas do Outro cortam: ficam
    fora da comparação."""
    cols = [{"mes": m, "rotulo": MONTHS[int(m[5:7]) - 1], "ano": m[:4], "n": by_month.get(m, 0)} for m in months]
    if not any(c["n"] for c in cols):
        return still(k, icon_name, title, still_txt)
    g = {"k": k, "icone": icon_name, "titulo": title, "total": sum(c["n"] for c in cols), "colunas": cols, "sinal": "neutro"}
    closed = [c for c in cols if c["mes"] not in open_items]
    if len(closed) >= 2:
        a, b = closed[-1], closed[-2]
        diff = a["n"] - b["n"]
        name = f"{LONG_MONTHS[int(a['mes'][5:7]) - 1]}"
        g["frase"] = f"Em {name}, {plural(a['n'], *measure_unit)}: " + (
            f"{diff} a mais que no mês antes." if diff > 0 else f"{-diff} a menos que no mês antes." if diff < 0 else "o mesmo do mês antes.")
        g["sinal"] = "bom" if diff > 0 else "ruim" if diff < 0 else "neutro"
    return g


def people_colors(people_list):
    """{id: a cor}: a da pessoa na CronologIA (a mesma da bolinha dela na lista) ou, sem ela, a da ordem da casa entre
    as que ninguém de lá tem (a conta do person_color da tela)."""
    used = {p["cor"] for p in people_list if p.get("cor") in COLORS}
    free_list = [c for c in PERSON_COLOR if c not in used] or PERSON_COLOR
    without = [p["id"] for p in people_list if p.get("cor") not in COLORS]
    return {p["id"]: p["cor"] if p.get("cor") in COLORS else free_list[without.index(p["id"]) % len(free_list)] for p in people_list}


def queue(base, months, cuts=None, empty=STILL_QUEUE):
    """Entraram e concluídos (até a 0.73, Fila × concluídos): de cada mês, quantos entraram na lista e quantos foram
    concluídos. O que entrou já concluído (no mesmo dia) não passou pela fila. A frase: a fila cresceu (ruim), diminuiu (bom)
    ou ficou igual."""
    ent, leaves = dict.fromkeys(months, 0), dict.fromkeys(months, 0)
    for t in base:
        c = str(t.get("criado") or "")[:10]
        v = str(t.get("visto_em") or "") if t["situacao"] == "visto" else ""
        if t["situacao"] == "visto" and (not v or v == c):  # Sem o dia (a lista colada no Importar o que já vi) também não passou
            continue
        if c[:7] in ent and _fits(c, cuts):
            ent[c[:7]] += 1
        if v[:7] in leaves and _fits(v, cuts):
            leaves[v[:7]] += 1
    e, s = sum(ent.values()), sum(leaves.values())
    if not e and not s:  # Sem nada no período, a frase de quando aparece
        return still("fila", "calendar-days", QUEUE, empty)
    diff = e - s
    sentence = f"{plural(e, 'entrou', 'entraram')} e {plural(s, 'foi concluído', 'foram concluídos')}: " + (
        f"a fila cresceu {diff}." if diff > 0 else f"a fila diminuiu {-diff}." if diff < 0 else "a fila ficou do mesmo tamanho.")
    return {"k": "fila", "icone": "calendar-days", "titulo": QUEUE, "total": s, "entraram": e, "dupla": True,
            "frase": sentence, "sinal": "ruim" if diff > 0 else "bom" if diff < 0 else "neutro",
            "colunas": [{"mes": m, "rotulo": MONTHS[int(m[5:7]) - 1], "ano": m[:4], "n": leaves[m], "entrou": ent[m]} for m in months]}


def idle(base, prog, today):
    """As séries e os livros em andamento sem andar há PARADO dias ou mais, o mais parado primeiro; e quantos estão em
    andamento. O último avanço é o do log do andamento; antes dele, a última mudança do título (ou quando entrou)."""
    last = last_progress(prog)
    walking = [t for t in base if R.in_progress(t) or R.is_reading(t)]
    xs = []
    for t in walking:
        n = _days(last.get(t["id"]) or str(t.get("atualizado") or t.get("criado") or "")[:10], today)
        if n >= STOPPED:
            xs.append({"id": t["id"], "nome": t["nome"], "tipo": t["tipo"], "icone": KIND_IC[t["tipo"]], "dias": n, "ha": time_txt(n),
                       "onde": R.ep_txt(t["temp"], t["ep"]) if t["tipo"] == "serie" else f"p. {t['pagina']}"})
    xs.sort(key=lambda x: (-x["dias"], R.strip_accent(x["nome"])))
    return xs, len(walking)


def stopped(base, prog, today):
    """O que está parado: a frase (ruim se algum não anda há mais de um mês) e os mais parados."""
    xs, a = idle(base, prog, today)
    if not a:
        return None
    n = len(xs)
    if not n:
        sentence = "O que está em andamento andou no último mês." if a == 1 else f"Os {a} em andamento andaram no último mês."
    else:
        who = ("O que está em andamento não anda" if a == 1 else f"Os {a} em andamento não andam" if n == a
                else f"{n} de {a} em andamento não {'anda' if n == 1 else 'andam'}")
        sentence = who + " há mais de um mês: continue ou largue."
    return {"k": "parado", "icone": "clock", "titulo": "O que está parado", "total": a, "n": n, "parados": xs[:MAX_STALLED],
            "frase": sentence, "sinal": "ruim" if n else "bom"}


def age(base, today, one=""):
    """Há quanto tempo a lista Quero espera: o que está em Quero (sem o que está em andamento e o que ainda não saiu), por
    faixa desde que entrou. A frase: metade ou mais há mais de 6 meses (ruim); até um quarto (bom)."""
    hj = today.isoformat()
    xs = [t for t in base if t["situacao"] == "quero" and not R.in_progress(t) and not R.is_reading(t) and not str(t.get("data") or "") > hj]
    if not xs:
        return None
    cont, stale_list = [0] * len(RANGES), 0
    for t in xs:
        n = _days(t.get("criado"), today)
        stale_list += n > STALE
        cont[next(i for i, (lim, _r) in enumerate(RANGES) if lim is None or n <= lim)] += 1
    total = len(xs)
    they_wait = f"{stale_list} de {total} {'espera' if stale_list == 1 else 'esperam'} há mais de 6 meses"
    if stale_list * 2 >= total:
        sentence, signal = they_wait + ": veja se ainda interessam.", "ruim"
    elif stale_list * 4 <= total:
        sentence, signal = ("Nenhum espera há mais de 6 meses." if not stale_list else f"Só {they_wait}."), "bom"
    else:
        sentence, signal = they_wait + ".", "neutro"
    return {"k": "idade", "icone": "hourglass", "titulo": "Há quanto tempo esperam",
            "total": total, "velhos": stale_list, "frase": sentence, "sinal": signal,
            "linhas": [dict({"nome": label_text, "n": cont[i]}, **({"cor": "laranja"} if lim is None or lim > STALE else {}))
                       for i, (lim, label_text) in enumerate(RANGES)]}


def data(d, date_range="tudo", kind="", people_list=(), today=None, items=False, now=None, prog=None, src="", until=""):
    """O que os Gráficos e o Relatório mostram. pessoas: [{id, nome}] da casa; itens: a lista dos títulos (o Mostrar itens);
    prog: o log do andamento (o O que está parado); de e ate: as datas do Outro."""
    today = today or date.today()
    date_range = date_range if date_range in DATE_RANGES else "tudo"
    lig = [k for k in ORDER if k in R.enabled_kinds(d)]
    kind = kind if kind in lig else ""
    stashes = R.store_completed(d)
    ini, end = limits(date_range, today, src, until)
    per_name = dates_text(ini, end, today) if date_range == "outro" else DATE_RANGES[date_range]
    ts = [t for t in R.visible(d) if (not kind or t["tipo"] == kind) and (not ini or date_of(t) >= ini) and (not end or date_of(t) <= end)]
    one = kind or (lig[0] if len(lig) == 1 else "")
    status_name = (lambda k: R.status_name(one, k)) if one else (lambda k: {"quero": "Quero", "visto": "Concluídos"}[k])
    i_want = [t for t in ts if t["situacao"] == "quero"]
    seen_items = [t for t in ts if t["situacao"] == "visto"]
    seeing = [t for t in ts if R.in_progress(t)]
    is_reading = [t for t in ts if R.is_reading(t)]  # Os livros em Lendo também estão em andamento
    playing = [t for t in ts if R.playing(t)]  # E os jogos em Jogando
    ongoing = len(seeing) + len(is_reading) + len(playing)
    months = _months(ini, date.fromisoformat(end) if end else today)
    cuts = (ini, end) if date_range == "outro" else None
    open_items = clipped(cuts, today) | {today.isoformat()[:7]}
    ran_out = bool(end) and end < today.isoformat()
    pgs = pages_per_month([t for t in R.visible(d) if t["tipo"] == "livro"], prog, months, cuts, today) if kind in ("", "livro") else {}
    # de cada número, o nome em cima e, embaixo, uma linha curta (quanto de cada tipo está no gráfico Por tipo)
    numbers = [{"k": "lista", "icone": "list", "nome": "Na lista", "valor": len(ts), "sub": "" if date_range == "tudo" else per_name.lower()},
               {"k": "quero", "icone": "bookmark", "nome": status_name("quero"), "valor": len(i_want),
                "sub": plural(ongoing, "em andamento", "em andamento") if ongoing else ""}]
    if stashes:  # sem guardar o que foi concluído, nada do que foi concluído aparece
        numbers.append({"k": "concluidos", "icone": "visto", "nome": "Concluídos" if not one else R.status_name(one, "visto"), "valor": len(seen_items),
                        "sub": f"de {plural(len(ts), 'título', 'títulos')}", "de": len(ts), "parte": pdf_parts.part(len(seen_items), len(ts))})
    if kind == "livro":  # Num livro, o Lendo e as páginas lidas no período
        read_items = sum(pgs.values())
        numbers.append({"k": "andamento", "icone": "book-open", "nome": "Lendo", "valor": len(is_reading),
                        "sub": plural(read_items, "página lida", "páginas lidas") if read_items else ""})
    elif kind == "jogo":
        numbers.append({"k": "andamento", "icone": "play", "nome": "Jogando", "valor": len(playing), "sub": ""})
    elif set(lig) & {"serie", "livro", "jogo"} and kind in ("", "serie"):
        missing = sum(R.still_missing(t) or 0 for t in seeing)
        numbers.append({"k": "andamento", "icone": "play", "nome": "Em andamento", "valor": ongoing,
                        "sub": plural(missing, "episódio para ver", "episódios para ver") if missing else ""})
    charts = []

    def chart(k, icon_name, title, rows, **extra):
        if rows:
            charts.append(dict({"k": k, "icone": icon_name, "titulo": title, "linhas": rows, "total": len(ts)}, **extra))
    base = [t for t in R.visible(d) if not kind or t["tipo"] == kind]  # Os sinais de agora, sem o período
    for g in (queue(base, months, cuts, NOTHING_IN_PERIOD if ran_out else STILL_QUEUE) if stashes else None, stopped(base, prog, today), age(base, today, one)):
        if g:  # a fila precisa do que foi concluído: sem guardar, não aparece
            charts.append(g)
    if "serie" in lig and kind in ("", "serie"):  # Os episódios vistos em cada mês (pelo log do andamento)
        charts.append(month_by_month("episodios", "tv", "Episódios por mês", episodes_per_month(prog, cuts), months, ("episódio", "episódios"),
                                  NOTHING_IN_PERIOD if ran_out else "O gráfico aparece quando um episódio for marcado como visto.", open_items))
    if not kind and len(lig) > 1:
        chart("tipos", "layers", "Por tipo", [{"nome": NAMES[k], "n": n, "icone": KIND_IC[k], "tipo": k}
                                               for k in lig for n in [sum(1 for t in ts if t["tipo"] == k)] if n])
    if any(pgs.values()):  # O quanto a página andou nos livros em Lendo, mês a mês; Com o sinal
        charts.append(month_by_month("paginas", "book-open", "Páginas lidas por mês", pgs, months, ("página", "páginas"), "", open_items))
    by_kind = {k: [t for t in ts if t["tipo"] == k] for k in lig if not kind or k == kind}
    for k, xs in by_kind.items():  # os gêneros, um cartão de cada tipo (em português: o regras.generos_pt)
        chart("generos_" + k, KIND_IC[k], "Gêneros " + OF_THEM[k], _count(g for t in xs for g in dict.fromkeys(t.get("generos") or []))[:TOP], total=len(xs))
    for k, xs in by_kind.items():  # onde a casa joga ou assiste (a escolhida na ficha; sem ela, a única que há), nunca onde saiu
        where = [R.where_to_watch(t) for t in xs] if k != "livro" else []
        if any(where):
            without = sum(1 for o in where if not o)
            chart("plataformas_" + k, KIND_IC[k], WHERE_TITLE[k], _count(o for o in where if o)[:TOP]
                    + ([{"nome": "Sem plataforma" if k == "jogo" else "Sem serviço", "n": without, "cor": ""}] if without else []), total=len(xs))
    cats = {c["id"]: c for k in d["categorias"] for c in d["categorias"][k]}
    if cats:
        with_ = _count(t["categoria"] for t in ts if t.get("categoria") in cats)
        rows = sorted(({"nome": cats[x["nome"]]["nome"], "n": x["n"], "cor": cats[x["nome"]]["cor"]} for x in with_), key=lambda l: (-l["n"], R.strip_accent(l["nome"])))
        without = sum(1 for t in ts if t.get("categoria") not in cats)
        if rows:
            chart("categorias", "tag", "Categorias", rows + ([{"nome": "Sem categoria", "n": without, "cor": ""}] if without else []))
    if d["ajustes"].get("quem") is not False and len(people_list) > 1:  # quem vê mais, de cada tipo (o placar; uma pessoa só, sem placar)
        names = {p["id"]: p["nome"].split(" ")[0] for p in people_list}
        color = people_colors(people_list)
        for k, xs in by_kind.items():
            rows = [{"nome": names[x["nome"]], "id": x["nome"], "n": x["n"], "pcor": color[x["nome"]]} for x in _count(q for t in xs for q in dict.fromkeys(t.get("quem") or []) if q in names)]
            mx = max([x["n"] for x in rows] or [0])
            for x in rows:
                x["lider"] = len(rows) > 1 and x["n"] == mx and sum(1 for y in rows if y["n"] == mx) < len(rows)
            chart("quem_" + k, KIND_IC[k], WHO_TITLE[k] if len(rows) > 1 else WHO_ONE[k], rows, total=len(xs), placar=True, unidade=MEASURE_UNIT[k])
    for g in charts:  # a parte de cada linha, a mesma na tela e no PDF; Os que ficam só no Relatório
        g["rel"] = g["k"].startswith(REPORT_ONLY)
        for x in g.get("linhas", []):
            x["parte"] = pdf_parts.part(x["n"], g["total"])
    alerts = []  # Os jogos sem plataforma (com mais de uma para escolher): a ficha diz onde a casa joga
    without = sorted((t for t in base if t["tipo"] == "jogo" and not R.where_to_watch(t) and len(R.where_options(t)) > 1), key=lambda t: R.strip_accent(t["nome"]))
    if without:
        alerts.append({"k": "sem_plataforma", "icone": "gamepad", "titulo": "Jogos sem plataforma", "n": len(without),
                        "texto": f"{plural(len(without), 'jogo sem plataforma', 'jogos sem plataforma')}: diga na ficha onde a casa joga.",
                        "titulos": [{"id": t["id"], "nome": t["nome"]} for t in without[:MAX_STALLED]]})
    now = now or datetime.now()
    # de e ate: as datas do que está na tela, com que o Outro abre (no Tudo, do título mais antigo até hoje)
    out = {"periodo": date_range, "periodo_nome": per_name, "inicio": ini, "tipo": kind, "tipos": lig, "historico": stashes,
           "de": ini or min([x for x in map(date_of, ts) if iso_date(x)] + [today.isoformat()]), "ate": end or today.isoformat(),
           "contagem": plural(len(ts), "título", "títulos") + ("" if date_range == "tudo" else f" · {per_name.lower()}"),
           "quando": now.strftime("%d/%m/%Y às %H:%M"), "dia": now.strftime("%Y-%m-%d"), "numeros": numbers, "graficos": charts,
           "alertas": alerts}
    if items:
        cat_name = {c["id"]: (c["nome"], c["cor"]) for c in cats.values()}
        out["itens"] = []
        for k in lig:
            xs = sorted((t for t in ts if t["tipo"] == k), key=lambda t: (t["situacao"] != "quero", R.strip_accent(t["nome"])))
            if xs:
                out["itens"].append({"tipo": k, "nome": NAMES[k], "icone": KIND_IC[k], "titulos": [{
                    "id": t["id"], "nome": t["nome"], "ano": t.get("ano") or "", "situacao": "Lendo" if R.is_reading(t) else R.status_name(k, t["situacao"]),
                    "visto": t["situacao"] == "visto",
                    "ep": R.ep_txt(t["temp"], t["ep"]) if R.in_progress(t) else f"p. {t['pagina']}" + (f"/{t['paginas']}" if t.get("paginas") else "") if R.is_reading(t) else "",
                    "categoria": cat_name.get(t.get("categoria"), ("", ""))[0], "cor": cat_name.get(t.get("categoria"), ("", ""))[1],
                    "data": _br(date_of(t))} for t in xs]})
    return out


def text(r):
    """Os números e os gráficos em texto (a ferramenta graficos do CorrerIA)."""
    rows = [f"OdisseIA em números ({r['periodo_nome'].lower()}{', ' + NAMES[r['tipo']].lower() if r['tipo'] else ''}): {r['contagem'].split(' · ')[0]}."]
    for n in r["numeros"]:
        rows.append(f"- {n['nome']}: {n['valor']}" + (f" ({n['sub']})" if n.get("sub") else ""))
    for a in r.get("alertas") or []:
        rows.append(f"Atenção: {a['texto']} ({', '.join(x['nome'] for x in a['titulos'])})")
    for g in r["graficos"]:
        if g.get("vazio"):  # O gráfico ainda sem dados fica só na tela (nada para a IA ler)
            continue
        if g.get("dupla"):
            rows.append(f"{g['titulo']} (entraram/concluídos): " + ", ".join(f"{c['rotulo']}/{c['ano'][2:]} {c['entrou']}/{c['n']}" for c in g["colunas"]))
        elif "colunas" in g:
            rows.append(f"{g['titulo']}: " + ", ".join(f"{c['rotulo']}/{c['ano'][2:]} {c['n']}" for c in g["colunas"]))
        elif "parados" in g:
            rows.append(f"{g['titulo']}: " + ("; ".join(f"{x['nome']} ({x['onde']}, há {x['ha']})" for x in g["parados"]) or "nada"))
        else:
            rows.append(f"{g['titulo']}: " + ", ".join(f"{x['nome']} {x['n']}" for x in g["linhas"]))
        if g.get("frase"):
            rows[-1] += f" — {g['frase']}"
    return "\n".join(rows)


# A ferramenta indicadores do CorrerIA (o CorrerIA monta os gráficos da casa e, a pedido, a Conversa analisa)
QUESTIONS = {"fila": "Se a lista cresce ou diminui: quantos títulos entraram e quantos foram concluídos em cada mês",
             "parado": "O que está em andamento (séries e livros) e não anda há mais de um mês, e há quantos dias",
             "idade": "Há quanto tempo os títulos da lista esperam, por faixa (o que espera há mais de 6 meses talvez não interesse mais)",
             "tipos": "Quantos títulos de cada tipo há na lista", "paginas": "Quantas páginas a casa leu em cada mês",
             "episodios": "Quantos episódios a casa viu em cada mês",
             "generos": "Quantos títulos há de cada gênero, em cada tipo (os maiores)",
             "quem": "Quem da casa vê, joga ou lê mais"}


def _by_kind(ts):
    return ", ".join(plural(n, *MEASURE_UNIT[k]) for k in ORDER for n in [sum(1 for t in ts if t["tipo"] == k)] if n) or "nenhum"


def compact_charts(r):
    """Os números de cada gráfico dos Gráficos (sem os do Relatório), curtos (até 24 pontos), para a Conversa analisar."""
    out = []
    for g in r["graficos"]:
        if g["rel"] or g.get("vazio"):
            continue
        if g.get("dupla"):
            series = [{"mes": c["mes"], "entraram": c["entrou"], "concluidos": c["n"]} for c in g["colunas"]]
        elif "parados" in g:
            series = [{"titulo": x["nome"], "tipo": x["tipo"], "onde": x["onde"], "dias": x["dias"]} for x in g["parados"]]
        elif "colunas" in g:
            series = [{"mes": c["mes"], "n": c["n"]} for c in g["colunas"]]
        else:
            series = [{"pessoa" if g.get("placar") else "nome": x["nome"], "n": x["n"]} for x in g["linhas"]]
        out.append({"id": g["k"], "titulo": g["titulo"], "pergunta": QUESTIONS.get(g["k"].split("_")[0], g["titulo"]),
                    "sinal": g.get("sinal", "neutro"), "serie": series[:24]})
    return out


def indicators(d, people_list=(), today=None, prog=None, with_charts=False):
    """{app, em, itens, mensal[, pessoas][, graficos]}: os sinais de agora (ruim, bom ou neutro), os 12 meses e, com graficos,
    os números de cada gráfico dos Gráficos. Só o que está à vista: os tipos ligados e, sem guardar o que foi concluído,
    nada concluído (nem a fila, que precisa dele)."""
    today = today or date.today()
    r = data(d, "12m", "", people_list, today, prog=prog)
    g = {x["k"]: x for x in r["graficos"]}
    lig, stashes = r["tipos"], r["historico"]
    base = R.visible(d)
    walking = [t for t in base if R.in_progress(t) or R.is_reading(t)]
    ids_in_progress = {t["id"] for t in walking}
    i_want = [t for t in base if t["situacao"] == "quero" and t["id"] not in ids_in_progress]
    xs, _a = idle(base, prog, today)
    items = [{"id": "fila", "titulo": "Na fila", "valor": len(i_want), "unidade": "títulos", "sinal": "neutro", "detalhe": _by_kind(i_want)}]
    month = today.isoformat()[:7]
    f = g.get("fila")
    if stashes:
        c = f["colunas"][-1] if f.get("colunas") else {"entrou": 0, "n": 0}
        diff = c["entrou"] - c["n"]
        items.append({"id": "fila_mes", "titulo": "A fila neste mês", "valor": diff, "unidade": "títulos",
                      "sinal": "ruim" if diff > 0 else "bom" if diff < 0 else "neutro",
                      "detalhe": f"{plural(c['entrou'], 'entrou', 'entraram')} e {plural(c['n'], 'foi concluído', 'foram concluídos')}"})
    if "serie" in lig or "livro" in lig:
        items.append({"id": "em_andamento", "titulo": "Em andamento", "valor": len(walking), "unidade": "títulos", "sinal": "neutro",
                      "detalhe": _by_kind(walking)})
        items.append({"id": "parados", "titulo": "Parados há mais de um mês", "valor": len(xs), "unidade": "títulos",
                      "sinal": "ruim" if xs else "bom", "detalhe": ", ".join(f"{x['nome']} ({x['ha']})" for x in xs[:3]) or "nada parado"})
    if "idade" in g:
        i = g["idade"]
        items.append({"id": "quero_velhos", "titulo": "Esperando há mais de 6 meses", "valor": i["velhos"], "unidade": "títulos",
                      "sinal": i["sinal"], "detalhe": f"de {i['total']} na lista"})
    eps = episodes_per_month(prog)
    if "serie" in lig:
        ant = _months(None, today)[-2]
        items.append({"id": "episodios_mes", "titulo": "Episódios vistos no mês", "valor": eps.get(month, 0), "unidade": "episódios",
                      "sinal": "neutro", "detalhe": f"{eps.get(ant, 0)} no mês passado"})
    if "jogo" in lig:
        a = next((x for x in r["alertas"] if x["k"] == "sem_plataforma"), None)
        items.append({"id": "sem_plataforma", "titulo": "Jogos sem plataforma", "valor": a["n"] if a else 0, "unidade": "jogos",
                      "sinal": "ruim" if a else "bom", "detalhe": ", ".join(x["nome"] for x in a["titulos"][:3]) if a else "todos com plataforma"})
    pgs = {}
    for t in base:
        if t["tipo"] == "livro":
            for m, n in (t.get("paginas_mes") or {}).items():
                pgs[m] = pgs.get(m, 0) + n
    monthly = []
    for m in _months(None, today):
        x = {"mes": m}
        if stashes:
            c = next((c for c in f.get("colunas") or [] if c["mes"] == m), None)
            x.update(entraram=c["entrou"] if c else 0, concluidos=c["n"] if c else 0)
        if "serie" in lig:
            x["episodios"] = eps.get(m, 0)
        if "livro" in lig:
            x["paginas"] = pgs.get(m, 0)
        if m == month:
            x["parcial"] = True
        monthly.append(x)
    while len(monthly) > 1 and not any(v for k, v in monthly[0].items() if k != "mes"):
        monthly.pop(0)  # os meses antes do app
    out = {"app": "odisseia", "em": today.isoformat(), "itens": items, "mensal": monthly}
    if d["ajustes"].get("quem") is not False and len(people_list) > 1:
        names = {p["id"]: p["nome"].split(" ")[0] for p in people_list}
        idle_ids = {x["id"] for x in xs}
        # O feitas_30_dias (o que cada um concluiu nos últimos 30 dias) divide a Carga por pessoa do CorrerIA; sem guardar o que foi concluído, não
        # vai
        out["pessoas"] = {n: dict({"fila": 0, "em_andamento": 0, "parados": 0}, **({"feitas_30_dias": 0} if stashes else {})) for n in names.values()}
        since = (today - timedelta(days=30)).isoformat()
        for t in base:
            for q in dict.fromkeys(t.get("quem") or []):
                if q in names:
                    p = out["pessoas"][names[q]]
                    p["fila"] += t["situacao"] == "quero" and t["id"] not in ids_in_progress
                    p["em_andamento"] += t["id"] in ids_in_progress
                    p["parados"] += t["id"] in idle_ids
                    if stashes:
                        p["feitas_30_dias"] += t["situacao"] == "visto" and (t.get("visto_em") or "") >= since
    if with_charts:
        out["graficos"] = compact_charts(r)
    return out


def file_name(r):
    return f"relatorio-da-jornada-{r['dia']}.pdf"


# os ícones da tela (os do IC da tela), para o PDF ficar igual
ICON_SET = {
    "list": '<path d="M3 5h.01"/><path d="M3 12h.01"/><path d="M3 19h.01"/><path d="M8 5h13"/><path d="M8 12h13"/><path d="M8 19h13"/>',
    "bookmark": '<path d="M19 21l-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
    "visto": '<circle cx="12" cy="12" r="10"/><path d="m16 9-5.5 5.5L8 12"/>',
    "play": '<path d="M7 4.5v15a1 1 0 0 0 1.5.9l12-7.5a1 1 0 0 0 0-1.8l-12-7.5A1 1 0 0 0 7 4.5z"/>',
    "layers": '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/><path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12"/><path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17"/>',
    "calendar": '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/>',
    "sparkles": '<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z"/><path d="M20 2v4"/><path d="M22 4h-4"/><circle cx="4" cy="20" r="2"/>',
    "tv": '<path d="m17 2-5 5-5-5"/><rect width="20" height="15" x="2" y="7" rx="2"/>',
    "tag": '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/><circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
    "film": '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 7.5h4M3 12h18M3 16.5h4M17 7.5h4M17 16.5h4"/>',
    "gamepad": '<line x1="6" x2="10" y1="11" y2="11"/><line x1="8" x2="8" y1="9" y2="13"/><line x1="15" x2="15.01" y1="12" y2="12"/><line x1="18" x2="18.01" y1="10" y2="10"/><path d="M17.32 5H6.68a4 4 0 0 0-3.978 3.59c-.006.052-.01.101-.017.152C2.604 9.416 2 14.456 2 16a3 3 0 0 0 3 3c1 0 1.5-.5 2-1l1.414-1.414A2 2 0 0 1 9.828 16h4.344a2 2 0 0 1 1.414.586L17 18c.5.5 1 1 2 1a3 3 0 0 0 3-3c0-1.545-.604-6.584-.685-7.258-.007-.05-.011-.1-.017-.151A4 4 0 0 0 17.32 5z"/>',
    "book-open": '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "hourglass": '<path d="M5 22h14"/><path d="M5 2h14"/><path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22"/><path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2"/>',
    "calendar-days": '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M8 13h.01"/><path d="M12 13h.01"/><path d="M16 13h.01"/><path d="M8 17h.01"/><path d="M12 17h.01"/><path d="M16 17h.01"/>',
}
SIGNAL = {"ruim": "#C42A1F", "bom": "#3F7A17"}  # A cor da frase de cada gráfico (o neutro, a cinza)
LIN_G = 24  # a altura de cada linha de um gráfico de barras


LIN_F = 11  # A altura de cada linha da frase


def pdf_sentence(g, iw):
    """As linhas da frase do gráfico no PDF (até 3)."""
    return pdf.break_text(g["frase"], iw, 8.5)[:3] if g.get("frase") else []


def height(g, iw=203.5):
    """A altura do cartão de um gráfico no PDF (iw: a largura de dentro do cartão)."""
    f = len(pdf_sentence(g, iw)) * LIN_F + (4 if g.get("frase") else 0)
    if g.get("vazio"):
        return 34 + len(pdf.break_text(g["vazio"], iw, 8.5)[:3]) * LIN_F + 8
    if "colunas" in g:
        return 34 + f + 104 + 6 + (14 if g.get("dupla") else 0)
    if "parados" in g:
        return 34 + f + len(g["parados"]) * LIN_G + (14 if g["n"] > len(g["parados"]) else 0) + 4
    return 34 + f + len(g["linhas"]) * LIN_G + 4


def sort_cards(ids, was_saved):
    """Os cartões na ordem guardada, como o sort_cards da tela: um que ela não tem entra no lugar de sempre."""
    pos = {k: i for i, k in enumerate(was_saved)}
    out = sorted((k for k in ids if k in pos), key=pos.get)
    for i, k in enumerate(ids):
        if k not in pos:
            out.insert(min(i, len(out)), k)
    return out


def generate_pdf(r, color="#B99BFF", ink=None, order=(), hidden_items=()):
    """O PDF do relatório, com os mesmos cartões da tela. cor: a cor do app (#rrggbb); tinta: a cor do app que se lê no branco; ordem e
    ocultos: os da Ordem dos cartões do Relatório."""
    A = pdf.rgb_color(color if re.fullmatch(r"#[0-9a-fA-F]{6}", color or "") else "#B99BFF")
    T = pdf.rgb_color(ink) if re.fullmatch(r"#[0-9a-fA-F]{6}", ink or "") else tuple(c * 0.55 for c in A)
    FG, MUT, LIN, LIN2 = pdf.rgb_color("#141a22"), pdf.rgb_color("#5b6573"), pdf.rgb_color("#e3e7ec"), pdf.rgb_color("#eef1f4")
    title = "Relatório"
    doc = pdf.Document(title + " · OdisseIA", "OdisseIA")
    M = 40
    W = doc.page_width - 2 * M
    END = doc.page_height - 64  # o pé: uma linha e a marca CorrerIA Code
    y = [M]
    light = pdf_parts.hue(A, 0.16)

    def app_icon(x, top, s):
        """O ícone do app: o quadrado de cantos redondos na cor do app, um pouco virado, com o play escuro."""
        c0, u, ang = (x + s / 2, top + s / 2), s / 64, math.radians(-8)

        def spins(px, py):
            dx, dy = (px - 32) * u, (py - 32) * u
            return (c0[0] + dx * math.cos(ang) - dy * math.sin(ang), c0[1] + dx * math.sin(ang) + dy * math.cos(ang))
        quad = []
        for cx, cy, a0 in ((43, 43, 0), (21, 43, 90), (21, 21, 180), (43, 21, 270)):
            for j in range(7):
                t = math.radians(a0 + j * 15)
                quad.append(spins(cx + 13 * math.cos(t), cy + 13 * math.sin(t)))
        doc.polygon(quad, A)
        doc.polygon([(x + 26 * u, top + 20 * u), (x + 46 * u, top + 32 * u), (x + 26 * u, top + 44 * u)], pdf.rgb_color("#1a1206"))

    def new_item():
        doc.add_new_page()
        y[0] = M
        with doc.artifact():
            doc.text(M, y[0] + 10, title + " · OdisseIA", 9, False, MUT)
        y[0] += 26

    def fits(h):
        if y[0] + h > END:
            new_item()

    y[0] = pdf_parts.top_edge(doc, M, W, A, T, "Odisse", "filmes, séries, jogos e livros", title, [f"{r['contagem']} · {r['quando']}"], lambda _doc, x, top, size, _color: app_icon(x, top, size), y[0]) + 14

    def numbers(ns):
        """Os números: o ícone num quadrado na cor do app e o nome em cima, o número embaixo (como na tela)."""
        fits(66)
        gap = 10
        tw = (W - gap * (len(ns) - 1)) / len(ns)
        for k, n in enumerate(ns):
            x = M + k * (tw + gap)
            doc.rectangle(x, y[0], tw, 66, border=LIN, radius=8)
            doc.board_icon(x + 10, y[0] + 9, 17, ICON_SET[n["icone"]], T, light)
            doc.begin("P")
            doc.text(x + 33, y[0] + 21, pdf.cut(n["nome"], tw - 43, 9), 9, False, MUT)
            doc.text(x + 12, y[0] + 45, str(n["valor"]), 17, True, FG)
            if n.get("de"):  # quantos de quantos: a barra fina do feito sobre o total
                bx, bw = x + 12 + pdf.width(str(n["valor"]), 17, True) + 10, tw - 34 - pdf.width(str(n["valor"]), 17, True)
                doc.rectangle(bx, y[0] + 38, bw, 4, background=LIN2, radius=2)
                doc.rectangle(bx, y[0] + 38, max(2, bw * n["valor"] / n["de"]), 4, background=A, radius=2)
            if n.get("sub"):
                doc.text(x + 12, y[0] + 58, pdf.cut(n["sub"], tw - 24, 7.5), 7.5, False, MUT)
            doc.end()
        y[0] += 80

    def chart(g, x, top, w, h):
        doc.rectangle(x, top, w, h, border=LIN, radius=8)
        ix, iw = x + 12, w - 24
        doc.board_icon(ix, top + 7, 17, ICON_SET[g["icone"]], T, light)
        doc.text(ix + 24, top + 20, pdf.cut(g["titulo"], iw - 24, 12.5, True), 12.5, True, FG, tag="H2")
        cy = top + 32
        rows_f = pdf_sentence(g, iw)
        doc.begin("P")
        for j, ln in enumerate(rows_f):  # A frase do bom ou do ruim, na cor do sinal
            doc.text(ix, cy + 8 + j * LIN_F, ln, 8.5, g["sinal"] != "neutro", pdf.rgb_color(SIGNAL[g["sinal"]]) if g["sinal"] in SIGNAL else MUT)
        doc.end()
        cy += len(rows_f) * LIN_F + (4 if rows_f else 0)
        if g.get("vazio"):  # O gráfico ainda sem dados
            with doc.tag("P"):
                for j, ln in enumerate(pdf.break_text(g["vazio"], iw, 8.5)[:3]):
                    doc.text(ix, cy + 8 + j * LIN_F, ln, 8.5, False, MUT)
            return
        if "parados" in g:  # O que está parado, o mais parado primeiro
            for x in g["parados"]:
                side = f"{x['onde']} · há {x['ha']}"
                lw = pdf.width(side, 8.5) + 10
                with doc.tag("P"):
                    doc.text(ix, cy + 13, pdf.cut(x["nome"], iw - lw, 9.5, True), 9.5, True, FG)
                    doc.text(ix + iw, cy + 13, side, 8.5, False, MUT, "direita")
                doc.row(ix, cy + LIN_G - 2, ix + iw, cy + LIN_G - 2, LIN2, 0.6)
                cy += LIN_G
            if g["n"] > len(g["parados"]):
                doc.text(ix, cy + 10, f"e mais {g['n'] - len(g['parados'])}", 8, False, MUT)
            return
        if g.get("dupla"):  # A fila × concluídos, as duas barras de cada mês e a legenda
            cs = g["colunas"]
            mx = max([c["n"] for c in cs] + [c["entrou"] for c in cs] + [1])
            cw = iw / len(cs)
            base = cy + 82
            ENT = pdf_parts.hue(MUT, 0.45)
            doc.begin("Figure", alt=f"{g['titulo']}: " + "; ".join(f"{c['rotulo']}, {plural(c['entrou'], 'entrou', 'entraram')} e {plural(c['n'], 'concluído', 'concluídos')}" for c in cs))
            for k, c in enumerate(cs):
                bw = cw * 0.3
                for j, (v, cl) in enumerate(((c["entrou"], ENT), (c["n"], A))):
                    bx = ix + k * cw + cw * 0.17 + j * (bw + cw * 0.06)
                    doc.rectangle(bx, cy + 20, bw, 62, background=LIN2, radius=2)
                    if v:
                        doc.rectangle(bx, base - v / mx * 62, bw, v / mx * 62, background=cl, radius=2)
                doc.text(ix + k * cw + cw / 2, base + 12, c["rotulo"], 7.5, False, MUT, "centro")
            doc.end()
            lx = ix
            for name, v, cl in (("Entraram", g["entraram"], ENT), ("Concluídos", g["total"], A)):
                doc.rectangle(lx, base + 21, 8, 8, background=cl, radius=2)
                t = f"{name} {v}"
                doc.text(lx + 12, base + 28, t, 8, False, FG)
                lx += 12 + pdf.width(t, 8) + 14
            return
        if "colunas" in g:
            cs = g["colunas"]
            mx = max([c["n"] for c in cs] + [1])
            cw = iw / len(cs)
            base = cy + 82
            doc.begin("Figure", alt=f"{g['titulo']}: " + "; ".join(f"{c['rotulo']}, {c['n']}" for c in cs))
            for k, c in enumerate(cs):
                bx, bw = ix + k * cw + cw * 0.2, cw * 0.6
                bh = (c["n"] / mx) * 62 if c["n"] else 0
                doc.rectangle(bx, cy + 20, bw, 62, background=LIN2, radius=3)
                if bh:
                    doc.rectangle(bx, base - bh, bw, bh, background=A, radius=3)
                if c["n"]:
                    doc.text(bx + bw / 2, cy + 13, str(c["n"]), 9, True, FG, "centro")
                doc.text(bx + bw / 2, base + 12, c["rotulo"], 7.5, False, MUT, "centro")
            doc.end()
            return
        mx = max([l["n"] for l in g["linhas"]] + [1])
        if g.get("placar"):  # Quem vê mais, a bolinha na cor da pessoa com a inicial, a conta e a barra; o da frente marcado
            for l in g["linhas"]:
                cl = pdf.rgb_color(COLORS[l["pcor"]])
                doc.rectangle(ix, cy + 1, 16, 16, background=cl, radius=8)
                with doc.artifact():
                    doc.text(ix + 8, cy + 12.5, l["nome"][:1].upper(), 8.5, True, (1, 1, 1), "centro")
                val = plural(l["n"], *g["unidade"])
                nw = pdf.width(pdf.cut(l["nome"], iw - 120, 9.5, True), 9.5, True)
                doc.begin("P")
                doc.text(ix + 22, cy + 9, pdf.cut(l["nome"], iw - 120, 9.5, True), 9.5, True, FG)
                if l.get("lider"):
                    doc.text(ix + 28 + nw, cy + 9, "na frente", 7.5, True, T)
                doc.text(ix + iw, cy + 9, val, 9.5, True, FG, "direita")
                doc.end()
                if len(g["linhas"]) > 1:
                    doc.rectangle(ix + 22, cy + 13.5, iw - 22, 4, background=LIN2, radius=2)
                    doc.rectangle(ix + 22, cy + 13.5, max(2, (iw - 22) * l["n"] / mx), 4, background=cl, radius=2)
                cy += LIN_G
            return
        for l in g["linhas"]:
            val, pv = str(l["n"]), l["parte"]
            vw = max(pdf.width(val, 10, True), pdf.width(pv, 7.5)) + 10
            with doc.tag("P"):
                doc.text(ix, cy + 9, pdf.cut(l["nome"], iw - vw - 4, 9.5, True), 9.5, True, FG)
                doc.text(ix + iw, cy + 9, val, 10, True, FG, "direita")
                doc.text(ix + iw, cy + 18.5, pv, 7, False, MUT, "direita")
            bw = iw - vw
            doc.rectangle(ix, cy + 13.5, bw, 4, background=LIN2, radius=2)
            cl = pdf.rgb_color(COLORS[l["cor"]]) if l.get("cor") in COLORS else MUT if "cor" in l else A
            if l["n"]:  # A faixa vazia (a idade da lista) fica sem barra
                doc.rectangle(ix, cy + 13.5, max(2, bw * l["n"] / mx), 4, background=cl, radius=2)
            cy += LIN_G

    START = M + 26
    cw = (W - 12) / 2
    orange = pdf.rgb_color(COLORS["laranja"])

    def alert(a):
        """O aviso (os jogos sem plataforma), como na tela."""
        names = ", ".join(x["nome"] for x in a["titulos"]) + (", …" if a["n"] > len(a["titulos"]) else ".")
        txt = [(ln, True) for ln in pdf.break_text(a["texto"], W - 24, 9.5, True)[:1]] + [(ln, False) for ln in pdf.break_text(names, W - 24, 9)[:2]]
        hh = 12 + len(txt) * 13
        fits(hh)
        doc.rectangle(M, y[0], W, hh, border=orange, background=pdf_parts.hue(orange, 0.07), radius=8)
        with doc.tag("P"):
            for j, (ln, neg) in enumerate(txt):
                doc.text(M + 12, y[0] + 19 + j * 13, ln, 9.5 if neg else 9, neg, FG if neg else MUT)
        y[0] += hh + 12

    def charts(gs):
        """Os gráficos seguidos, em duas colunas (o mosaico); um sozinho entre dois cartões largos, na largura toda, como na tela."""
        if len(gs) == 1:
            h = height(gs[0], W - 24)
            fits(h)
            chart(gs[0], M, y[0], W, h)
            y[0] += h + 18
            return
        page_no, background = 0, y[0]
        for g, (p, c, top, h) in zip(gs, pdf_parts.mosaic([height(g, cw - 24) for g in gs], y[0], END, START)):
            while page_no < p:
                new_item()
                page_no, background = page_no + 1, y[0]
            chart(g, M + c * (cw + 12), top, cw, h)
            background = max(background, top + h + 12)
        y[0] = background + 6

    def item_list(s):
        """Do Mostrar itens, os títulos de um tipo."""
        fits(80)
        x_year, x_status, x_data = M + W - 250, M + W - 196, M + W

        def head(cont=False):
            doc.board_icon(M, y[0], 18, ICON_SET[s["icone"]], T, light)
            doc.text(M + 26, y[0] + 14, s["nome"] + (" (continuação)" if cont else ""), 14, True, FG, tag="H2")
            doc.text(M + W, y[0] + 14, plural(len(s["titulos"]), "título", "títulos"), 9, False, MUT, "direita")
            doc.row(M, y[0] + 24, M + W, y[0] + 24, A, 1.5)
            y[0] += 32
            if not cont:
                doc.begin("Table")
            doc.begin("TR", cell="TH")
            for xx, t, al in ((M, "TÍTULO", "esquerda"), (x_year, "ANO", "esquerda"), (x_status, "SITUAÇÃO", "esquerda"), (x_data, "DESDE", "direita")):
                doc.text(xx, y[0] + 6, t, 7, True, MUT, al, space=0.6)
            doc.end()
            y[0] += 10
        head()
        for t in s["titulos"]:
            name = pdf.break_text(t["nome"], x_year - M - 12, 10.5)[:2]
            hh = 10 + len(name) * 13 + (10 if t["categoria"] else 0)
            if y[0] + hh > END:
                new_item()
                with doc.artifact():  # o título e as colunas de novo são só para os olhos
                    head(True)
            doc.begin("TR", "TD")
            for j, ln in enumerate(name):
                doc.text(M, y[0] + 15 + j * 13, ln, 10.5, False, FG)
            if t["categoria"]:
                doc.rectangle(M, y[0] + 9 + len(name) * 13, 5, 5, background=pdf.rgb_color(COLORS.get(t["cor"], "#5b6573")), radius=2.5)
                doc.text(M + 9, y[0] + 14 + len(name) * 13, t["categoria"], 8, False, MUT)
            doc.end()
            doc.text(x_year, y[0] + 15, str(t["ano"]), 9.5, False, FG)
            doc.text(x_status, y[0] + 15, t["situacao"] + (f" · {t['ep']}" if t["ep"] else ""), 9.5, t["visto"], T if t["visto"] else FG)
            doc.text(x_data, y[0] + 15, t["data"], 9, False, MUT, "direita")
            doc.end()
            y[0] += hh
            doc.row(M, y[0], M + W, y[0], LIN2, 0.6)
        doc.end()  # a tabela
        y[0] += 18

    # Os cartões na ordem da casa, sem os escondidos, como na tela; os gráficos seguidos ficam juntos no mosaico
    card_list = {"resumo": (numbers, r["numeros"]), **{a["k"]: (alert, a) for a in r.get("alertas") or []}, **{g["k"]: (charts, g) for g in r["graficos"]},
               **{"itens_" + s["tipo"]: (item_list, s) for s in r.get("itens") or []}}
    ids = [k for k in sort_cards(list(card_list), order) if k not in hidden_items]
    for draws, group in groupby((card_list[k] for k in ids), key=lambda c: c[0]):
        xs = [x for _f, x in group]
        if draws is charts:
            charts(xs)
        else:
            for x in xs:
                draws(x)
    empty = not r.get("itens") and all(g.get("vazio") for g in r["graficos"])  # Só os gráficos ainda sem dados: o aviso também
    if empty or not ids:
        doc.text(M, y[0] + 12, "Nenhum título nesse período." if empty else "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.", 11, False, MUT)

    pdf_parts.foot(doc, M, M + W, A, T)
    return doc.bytes()

"""O ano da casa: um cartão por app, na tela e no PDF. Cada app conta o ano dele na ferramenta `indicadores`, com o argumento `ano` (e o
`dinheiro`, nos que têm valores): {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n}, mais:
[frase][, dinheiro: [frase]]}.

`OAno.todos` pergunta a todos de uma vez e guarda a resposta por 10 minutos (quem não sabe responder fica em `faltam`); os valores em
reais só são pedidos com a chave da tela ligada; `proprio` conta as rondas daqui; `generate_pdf` desenha a mesma página."""
from shared import pdf_parts
import json
import re
import threading
import time
from datetime import date, datetime

from services import indicators as I
from shared import pdf
from reports import report_correria as report

CACHE = 600
TITLE = "O ano da casa"
# os ícones dos apps (os da tela), para o PDF ficar igual à tela
ICON_SET = {
    "cronologia": '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M8 13h.01"/><path d="M12 13h.01"/><path d="M16 13h.01"/><path d="M8 17h.01"/><path d="M12 17h.01"/><path d="M16 17h.01"/>',
    "resolvia": '<path d="M13 5h8"/><path d="M13 12h8"/><path d="M13 19h8"/><path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/>',
    "gerencia": report.ICON_SET["wallet"],
    "inventario": '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><polyline points="3.29 7 12 12 20.71 7"/><path d="m7.5 4.27 9 5.15"/>',
    "economia": '<path d="M12 17V7"/><path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8"/><path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z"/>',
    "memoria": '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    "odisseia": '<path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/><path d="m6.2 5.3 3.1 3.9"/><path d="m12.4 3.4 3.1 4"/><path d="M3 11h18v8a2 2 0 01-2 2H5a2 2 0 01-2-2Z"/>',
    "correria": '<path d="M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719"/>',
}
_is_int = lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0  # noqa: E731
thousands = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731


def check(year, today=None):
    """O ano pedido (texto ou nada): de 2000 ao de hoje. Fora disso, ValueError."""
    today = today or date.today()
    if year in (None, ""):
        return today.year
    if not re.fullmatch(r"\d{4}", str(year)) or not 2000 <= int(year) <= today.year:
        raise ValueError(f"Escolha um ano até {today.year}.")
    return int(year)


def clear(r, app, year):
    """O cartão do app, só com o que é do formato; None quando ele respondeu outra coisa."""
    f = r.get("feito") if isinstance(r, dict) else None
    if not isinstance(f, dict) or not _is_int(f.get("n")) or r.get("ano") != year:
        return None
    dic = lambda v: v if isinstance(v, dict) else {}  # noqa: E731
    sentences = lambda v, n: [t for t in (I._txt(x, 160).strip() for x in (v if isinstance(v, list) else [])[:n]) if t]  # noqa: E731
    months = [0] * 12
    for m, n in dic(r.get("meses")).items():
        if _is_int(n) and re.fullmatch(rf"{year}-(0[1-9]|1[0-2])", str(m)):
            months[int(m[5:7]) - 1] = n
    people_list = sorted(((I._txt(k, 40), n) for k, n in dic(r.get("pessoas")).items() if _is_int(n) and n and I._txt(k, 40)), key=lambda x: (-x[1], x[0]))
    since = str(r.get("desde") or "")
    out = {"app": app["app"], "nome": app["nome"], "n": f["n"], "unidade": I._txt(f.get("um" if f["n"] == 1 else "muitos"), 40), "meses": months,
           "pessoas": [list(x) for x in people_list[:8]], "mais": sentences(r.get("mais"), 4), "dinheiro": sentences(r.get("dinheiro"), 3),
           "desde": since if re.fullmatch(rf"{year}-\d\d-\d\d", since) else ""}
    larger = max(months)
    if sum(1 for n in months if n) > 1 and months.count(larger) == 1:  # num empate, ninguém é campeão
        out["campeao"] = [I.MONTHS[months.index(larger)], larger]
    return out


def own(history_log, names, year, today=None):
    """As rondas feitas no ano, no mesmo formato dos apps."""
    today, a = today or date.today(), str(year)
    days = [str(x.get("em") or "")[:10] for x in history_log]
    xs = [x for x in history_log if str(x.get("em") or "")[:4] == a]
    months, people_list, by = {}, {}, {}
    for x in xs:
        months[x["em"][:7]] = months.get(x["em"][:7], 0) + 1
        if x.get("pessoa"):
            people_list[str(x["pessoa"])] = people_list.get(str(x["pessoa"]), 0) + 1
        by[x["ronda"]] = by.get(x["ronda"], 0) + 1
    more = []
    if len(by) > 1:
        r = min(by, key=lambda k: (-by[k], str(names.get(k) or k)))
        more.append(f"A ronda do ano foi {names.get(r) or r}: {by[r]} {'vez' if by[r] == 1 else 'vezes'}.")
    return {"ano": year, "desde": max(min(days, default=today.isoformat()), f"{a}-01-01"), "feito": {"n": len(xs), "um": "ronda feita", "muitos": "rondas feitas"},
            "pessoas": people_list, "meses": months, "mais": more}


class YearInReview:
    def __init__(self, ind, log, now=time.time):
        self.ind, self.log, self.now = ind, log, now
        self._stored = {}  # (app, ano, dinheiro) -> (quando, cartão)

    def _src(self, a, fields, year, money):
        money = money and "dinheiro" in fields
        g = self._stored.get((a["app"], year, money))
        if g and self.now() - g[0] < CACHE:
            return g[1]
        txt = self.ind.apps.use(a, I.TOOL, {"ano": year, **({"dinheiro": True} if money else {})}, {}, "CorrerIA", timeout=self.ind.timeout)
        try:
            r = clear(json.loads(txt), a, year)
        except ValueError:
            r = None
        if r is None:
            raise I.FormatError(f"{I.o_app(a, True)} mandou o ano num formato que não conheço.")
        self._stored[(a["app"], year, money)] = (self.now(), r)
        return r

    def all_items(self, year, money=False, from_here=None):
        """{ano, antes, apps: [os cartões com algo no ano], vazios: [nome], faltam: [porquê]}; antes: o ano anterior também tem algo. daqui: o
        proprio, com as Rondas ligadas."""
        with_, still_missing = self.ind.sources()
        res, errors, ts = {}, {}, []
        stale = lambda a: {"app": a["app"], "nome": a["nome"], "velho": True, "porque": f"Atualize {I.o_app(a)} para ver o ano dele."}  # noqa: E731
        still_missing = [stale(f) if f.get("velho") else f for f in still_missing]

        def ask_for(a, fields):
            try:
                res[a["app"]] = self._src(a, fields, year, money)
            except Exception as e:  # noqa: BLE001 (o app fora do ar fica de fora, com o porquê)
                errors[a["app"]] = e
                self.log(f"O ano da casa: {a['nome']} não respondeu ({e})")
        for a in list(with_):
            f = next(x for x in self.ind.apps.tools(a)["ferramentas"] if x["nome"] == I.TOOL)
            fields = f["entrada"].get("properties") or {}
            if "ano" not in fields:
                with_.remove(a)
                still_missing.append(stale(a))
                continue
            ts.append(threading.Thread(target=ask_for, args=(a, fields), daemon=True))
        for t in ts:
            t.start()
        for t in ts:
            t.join(self.ind.timeout + 5)
        card_list = [res[a["app"]] for a in with_ if a["app"] in res]
        for a in with_:
            if a["app"] not in res:
                e = errors.get(a["app"])
                still_missing.append({"app": a["app"], "nome": a["nome"],
                               **({"porque": str(e)} if isinstance(e, I.FormatError) else {"mudo": True, "porque": f"{I.o_app(a, True)} não respondeu agora."})})
        if from_here:
            card_list.append(clear(from_here, {"app": "correria", "nome": "CorrerIA"}, year))
        has = lambda c: bool(c["n"] or c["mais"] or c["dinheiro"])  # noqa: E731
        return {"ano": year, "antes": any(c["desde"] == f"{year}-01-01" for c in card_list), "apps": [c for c in card_list if has(c)],
                "vazios": [c["nome"] for c in card_list if not has(c)],
                "faltam": [t.replace("os números deles", "o ano deles") for t in I.whys(still_missing)]}


def rows(c):
    """As linhas do cartão embaixo do número, na ordem da tela: [(o que é, texto)]."""
    out = []
    if c.get("campeao"):
        out.append(("campeao", f"O mês campeão foi {c['campeao'][0]}, com {thousands(c['campeao'][1])}."))
    out += [("mais", t) for t in c["mais"]] + [("dinheiro", t) for t in c["dinheiro"]]
    if c["pessoas"]:
        out.append(("pessoas", " · ".join(f"{n} {thousands(v)}" for n, v in c["pessoas"])))
    if c["desde"] and c["desde"][5:] != "01-01":
        out.append(("desde", f"Contado desde {report._br(date.fromisoformat(c['desde']))}."))
    return out


def generate_pdf(data, color="#FF5A4F", now=None, with_ai=True):
    """A página em A4, em duas colunas: um cartão por app, como a tela."""
    now = now or datetime.now()
    rgb_color = report.pdf_color(color)
    ink, muted, line, bg = (pdf.rgb_color(x) for x in ("#151922", "#667085", "#E2E6EC", "#EEF1F6"))
    T, light = tuple(c * 0.62 for c in rgb_color), tuple(1 - 0.14 * (1 - c) for c in rgb_color)
    doc = pdf.Document(title=f"{TITLE} {data['ano']} · CorrerIA", author="CorrerIA")
    M = 42.0
    W, end, gap = doc.page_width - 2 * M, doc.page_height - 64, 14
    cw = (W - gap) / 2
    y = report.top_edge(doc, M, M, W, rgb_color, f"{TITLE} · {data['ano']}", [now.strftime("%d/%m/%Y às %H:%M")], with_ai)
    cols = [y, y]
    for c in data["apps"]:
        ls = [ln for k, t in rows(c) for ln in pdf.break_text(t, cw - 28, 9.5)]
        bars = sum(1 for n in c["meses"] if n) > 1
        h = 68 + (50 if bars else 0) + 13.5 * len(ls) + (10 if ls else 2)
        k = 0 if cols[0] <= cols[1] else 1
        if cols[k] + h > end:
            k = 1 - k
        if cols[k] + h > end:
            doc.add_new_page()
            with doc.artifact():
                doc.text(M, M + 10, f"{TITLE} · {data['ano']} · CorrerIA", 9, False, muted)
            cols, k = [M + 26, M + 26], 0
        x, y = M + k * (cw + gap), cols[k]
        doc.rectangle(x, y, cw, h, border=line, background=(1, 1, 1), esp=0.8, radius=10)
        doc.board_icon(x + 14, y + 13, 19, ICON_SET[c["app"]] if c["app"] in ICON_SET else report.ICON_SET["check"], T, light)
        name = c["nome"]
        with doc.tag("H2"):
            doc.text(x + 40, y + 27, name[:-2], 12.5, True, ink)
            doc.text(x + 40 + pdf.width(name[:-2], 12.5, True), y + 27, name[-2:], 12.5, True, T)
        n = thousands(c["n"])
        with doc.tag("P"):
            doc.text(x + 14, y + 57, n, 22, True, ink)
            doc.text(x + 14 + pdf.width(n, 22, True) + 6, y + 57, c["unidade"], 10, False, muted)
        yy = y + 68
        if bars:
            mx, bw = max(c["meses"]), (cw - 28 - 11 * 4) / 12
            months = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
            doc.begin("Figure", alt="Por mês: " + "; ".join(f"{m}, {v}" for m, v in zip(months, c["meses"]) if v))
            for i, v in enumerate(c["meses"]):
                bx, alt = x + 14 + i * (bw + 4), max(2, 30 * v / mx) if v else 1
                doc.rectangle(bx, yy + 30 - alt, bw, alt, background=rgb_color if v else bg, radius=min(2, alt / 2))
                doc.text(bx + bw / 2, yy + 40, "JFMAMJJASOND"[i], 7, False, muted, "centro")
            doc.end()
            yy += 50
        for ln in ls:
            doc.text(x + 14, yy + 9, ln, 9.5, False, ink)
            yy += 13.5
        cols[k] = y + h + gap
    if not data["apps"]:
        doc.text(M, y + 10, f"Nada registrado em {data['ano']}.", 10, False, muted)
    pdf_parts.foot(doc, M, M + W, rgb_color, tuple(c * 0.62 for c in rgb_color))
    return doc.bytes()

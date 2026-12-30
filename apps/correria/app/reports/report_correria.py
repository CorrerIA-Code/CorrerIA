"""O relatório das rondas: os dados para a tela e o PDF A4, no padrão da família. Os gráficos da casa são os da tela Gráficos: o servidor
manda em dados["casa"] o que o indicadores.tela devolve, e o PDF desenha cada um como a tela, com a frase na cor do sinal."""
from shared import pdf_parts
import math
from datetime import date, datetime, timedelta
from functools import partial

from shared import pdf
from shared.card_order import in_saved_order

WHAT_IT_IS, WITHOUT_AI = "os módulos na Conversa, no WhatsApp e em outras IAs", "os módulos num lugar só"  # O mesmo da tela (whatItIs)
# O raio da marca, num quadrado de 24, e os ícones da tela do relatório (os mesmos da tela), para o PDF ficar igual à tela
ICON_SET = {
    "ronda": '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "casa": '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "gauge": '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    "activity": '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>',
    "trending-up": '<path d="M16 7h6v6"/><path d="m22 7-8.5 8.5-5-5L2 17"/>',
    "wallet": '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/><path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>',
    "hourglass": '<path d="M5 22h14"/><path d="M5 2h14"/><path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22"/><path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2"/>',
}
# O ícone de cada gráfico da casa (o HOME_IC da tela)
HOME_IC = {"saude_da_casa": "activity", "carga_por_pessoa": "users", "o_que_piorou": "trending-up", "orcamento_realizado": "wallet",
           "acaba_14_dias": "hourglass"}


def ring_svg(done, total):
    """O anel do «Quantos de quantos» em 24 x 24: o fundo e o feito, a partir do alto, no sentido do relógio."""
    p = 0 if total <= 0 else max(0.0, min(1.0, done / total))
    if p >= 0.9999:
        return '<circle cx="12" cy="12" r="10"/>'
    if p <= 0:
        return ""
    a = math.radians(-90 + 360 * p)
    return f'<path d="M12 2A10 10 0 {1 if p > 0.5 else 0} 1 {12 + 10 * math.cos(a):.3f} {12 + 10 * math.sin(a):.3f}"/>'

# Os nomes da família, na ordem dela, os mesmos da tela (REL_DATE_RANGES da tela) e do PDF; e o Outro, com as duas datas
DATE_RANGES = {"7d": "Últimos 7 dias", "mes": "Este mês", "mes-passado": "Mês passado", "30d": "Últimos 30 dias", "90d": "Últimos 3 meses", "tudo": "Tudo"}


def _br(d):
    if isinstance(d, datetime):
        d = d.date()
    return d.strftime("%d/%m/%Y") if isinstance(d, date) else str(d or "")


def _time(iso):
    try:
        dt = datetime.fromisoformat(str(iso))
        return dt.strftime("%d/%m/%Y %H:%M"), dt.date()
    except ValueError:
        return str(iso or "")[:16], None


def range_period(key="30d", now=None, src="", until=""):
    """(o primeiro dia ou None, o último, o texto que diz o período): «Últimos 30 dias · 24/11/2026 a 23/12/2026», «Tudo» ou, no
    outro (de e ate, AAAA-MM-DD), só as datas. ValueError quando elas não são um período."""
    today = (now or datetime.now()).date()
    ini, end = today - timedelta(days=29), today
    if key == "outro":
        try:
            ini, end = date.fromisoformat(str(src)[:10]), date.fromisoformat(str(until)[:10])
        except ValueError:
            raise ValueError("Escolha o De e o Até do período.") from None
        if ini > end:
            raise ValueError("O De precisa ser antes do Até.")
    elif key == "7d":
        ini = today - timedelta(days=6)
    elif key == "mes":
        ini = today.replace(day=1)
    elif key == "mes-passado":
        end = today.replace(day=1) - timedelta(days=1)
        ini = end.replace(day=1)
    elif key == "90d":
        ini = today - timedelta(days=89)
    elif key == "tudo":
        return None, today, DATE_RANGES["tudo"]
    dates = _br(ini) if ini == end else f"{_br(ini)} a {_br(end)}"
    return ini, end, dates if key == "outro" else f"{DATE_RANGES.get(key, DATE_RANGES['30d'])} · {dates}"


HISTORY_PAGE = 120  # as do histórico que vêm de início; o historico_total diz quantas há


def report_data(history_log, devs_list, with_due_date, due_dates=None, rounds_names=None, date_range="30d", round_id="", now=None, src="", until="", how_many=0):
    """Os dados do relatório das rondas. com_prazo: as rondas e os cômodos que têm prazo, [{ronda, nome, onde, dias, prazo, atrasada}] (o
    rounds_with_due_date). de e ate: as datas do período «outro»; how_many: quantas do histórico vêm, além das HISTORY_PAGE."""
    now = now or datetime.now()
    ini, end, text = range_period(date_range, now, src, until)
    due_dates = due_dates or {}
    names = dict(rounds_names or {})
    for r in devs_list or []:
        if r.get("id"):
            names.setdefault(r["id"], r.get("nome") or r["id"])

    options = [{"id": r["id"], "nome": r.get("nome") or r["id"]} for r in (devs_list or []) if r.get("id")]
    known_items = {o["id"] for o in options}
    for x in history_log or []:
        rid = str(x.get("ronda") or "")
        if rid and rid not in known_items:
            options.append({"id": rid, "nome": names.get(rid, rid)})
            known_items.add(rid)

    filtered_hist = []
    by_round_map = {}
    by_room_map = {}
    by_person_map = {}
    questions_total = 0
    first = None  # o dia da primeira ronda do Tudo: é com ele que o Outro abre o De

    for x in reversed(history_log or []):
        rid = str(x.get("ronda") or "")
        if round_id and rid != round_id:
            continue
        when_txt, dt = _time(x.get("em"))
        if dt is None:
            continue
        if ini and dt < ini:
            continue
        if end and dt > end:
            continue
        first = min(first or dt, dt)
        where = str(x.get("onde") or "")
        person = str(x.get("pessoa") or "").strip() or "Sem nome"
        qst = int(x.get("perguntas") or 0)
        questions_total += qst
        name_r = names.get(rid, rid or "Ronda")
        filtered_hist.append({
            "ronda": rid,
            "nome": name_r,
            "onde": where,
            "em": str(x.get("em") or ""),
            "quando": when_txt,
            "pessoa": person,
            "perguntas": qst,
        })
        rr = by_round_map.setdefault(rid, {"id": rid, "nome": name_r, "vezes": 0, "ultima": when_txt, "prazo": int(due_dates.get(rid, 0) or 0)})
        rr["vezes"] += 1
        if where:
            rc = by_room_map.setdefault(where, {"nome": where, "vezes": 0, "ultima": when_txt})
            rc["vezes"] += 1
        rp = by_person_map.setdefault(person, {"nome": person, "vezes": 0})
        rp["vezes"] += 1

    in_arow = [a for a in (with_due_date or []) if not round_id or a.get("ronda") == round_id]
    filtered_behind = [
        {
            "ronda": a.get("ronda") or "",
            "nome": a.get("nome") or names.get(a.get("ronda") or "", a.get("ronda") or "Ronda"),
            "onde": a.get("onde") or "",
            "dias": a.get("dias"),
            "prazo": int(a.get("prazo") or 0),
        }
        for a in in_arow
        if a.get("atrasada")
    ]

    by_round = sorted(by_round_map.values(), key=lambda i: (-i["vezes"], i["nome"].lower()))
    by_room = sorted(by_room_map.values(), key=lambda i: (-i["vezes"], i["nome"].lower()))
    by_person = sorted(by_person_map.values(), key=lambda i: (-i["vezes"], i["nome"].lower()))

    return {
        "periodo": {
            "chave": date_range,
            "texto": text,
            "de": (ini or first or end).isoformat(),
            "ate": end.isoformat(),
        },
        "ronda": round_id,
        "ronda_nome": names.get(round_id, "Todas as rondas") if round_id else "Todas as rondas",
        "opcoes": options,
        "resumo": {
            "feitas": len(filtered_hist),
            "atrasadas": len(filtered_behind),
            "em_dia": len(in_arow) - len(filtered_behind),  # só das que têm prazo
            "com_prazo": len(in_arow),
            "comodos": len(by_room),
            "perguntas": questions_total,
        },
        "atrasadas": filtered_behind,
        "por_ronda": by_round,
        "por_comodo": by_room,
        "por_pessoa": by_person,
        "historico": filtered_hist[:max(HISTORY_PAGE, how_many)],
        "historico_total": len(filtered_hist),
    }


# A Ordem dos cartões do Relatório. Os cartões na ordem de sempre; os gráficos da casa (casa:<id>) entram antes do Histórico
CARDS = ("resumo", "atrasadas", "rondas", "comodos", "pessoas", "historico")
NO_CARDS = "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões."  # a mesma frase da tela, e a dos outros apps


def pdf_color(color):
    return pdf.rgb_color(color if str(color or "").startswith("#") and len(str(color)) == 7 else "#FF5A4F")


def top_edge(doc, M, y, W, rgb_color, title, parts, with_ai=True):
    """O cartão do alto do Relatório e do O ano da casa. partes: a contagem, o período e quando, em duas linhas quando não cabem numa."""
    rows = [""]
    for p in filter(None, parts):
        together = f"{rows[-1]} · {p}" if rows[-1] else p
        if rows[-1] and pdf.width(together, 10) > W - 100:
            rows.append(p)
        else:
            rows[-1] = together
    return pdf_parts.top_edge(doc, M, W, rgb_color, tuple(c * 0.62 for c in rgb_color), "Correr", WHAT_IT_IS if with_ai else WITHOUT_AI, title, rows,
                           lambda d, x, top, size, color: pdf_parts.brand(d, x + size / 2, top + size / 2, color, 2.8), y) + 14


def generate_pdf(data, color="#FF5A4F", now=None, order=(), hidden_items=(), with_ai=True):
    """Gera o PDF A4 do relatório das rondas usando pdf.Documento. ordem e ocultos: a Ordem dos cartões da tela."""
    now = now or datetime.now()
    rgb_color = pdf_color(color)
    ink = pdf.rgb_color("#151922")
    muted = pdf.rgb_color("#667085")
    line = pdf.rgb_color("#E2E6EC")
    bar_bg = pdf.rgb_color("#EEF1F6")
    danger = pdf.rgb_color("#C62828")

    T = tuple(c * 0.62 for c in rgb_color)  # o IA do nome, um tom mais escuro da cor do app

    doc = pdf.Document(title="Relatório · CorrerIA", author="CorrerIA")  # Só «Relatório», como no alto
    M = 42.0
    W = doc.page_width - 2 * M
    BOTTOM = doc.page_height - 64
    y = M

    def fits(h):
        nonlocal y
        if y + h > BOTTOM:
            doc.add_new_page()
            with doc.artifact():
                doc.text(M, M + 10, "Relatório · CorrerIA", 9, False, muted)  # Da segunda folha em diante, de que relatório é
            y = M + 26

    per = data["periodo"]
    done_list = data["resumo"]["feitas"]
    countdown = f"{done_list} {'ronda feita' if done_list == 1 else 'rondas feitas'}"
    # O título, o mesmo nome da tela
    y = top_edge(doc, M, y, W, rgb_color, "Relatório", [data["ronda_nome"] if data.get("ronda") else "", countdown, per["texto"], now.strftime("%d/%m/%Y às %H:%M")], with_ai)

    # cada número no cartão dele, como na tela: o ícone num quadrado na cor do app (o atrasado em vermelho) e o nome em cima,
    # o número embaixo e a linha pequena; o Em dia com o anel das que têm prazo
    r = data["resumo"]
    kpis = [
        ("Rondas feitas", str(r["feitas"]), f"{r['perguntas']} {'etapa' if r['perguntas'] == 1 else 'etapas'}"),
        ("Atrasadas", str(r["atrasadas"]), "precisa de atenção" if r["atrasadas"] == 1 else "precisam de atenção" if r["atrasadas"]
         else "tudo em dia" if r["com_prazo"] else "nenhum prazo vencido"),
        ("Em dia", str(r["em_dia"]), f"de {r['com_prazo']} com prazo" if r["com_prazo"] else "nenhuma com prazo"),
        ("Cômodos", str(r["comodos"]), "checados no período"),
    ]
    light = tuple(1 - 0.14 * (1 - c) for c in rgb_color)
    light_p = tuple(1 - 0.12 * (1 - c) for c in danger)
    kw = (W - 24) / 4
    icon_list = ("ronda", "alert", "check", "casa")

    def numbers():
        nonlocal y
        fits(82)
        for i, (lbl, val, sub) in enumerate(kpis):
            x = M + i * (kw + 8)
            bad = lbl == "Atrasadas" and r["atrasadas"]
            doc.rectangle(x, y, kw, 66, border=line, background=(1, 1, 1), esp=0.7, radius=8)
            doc.board_icon(x + 10, y + 9, 17, ICON_SET[icon_list[i]], danger if bad else T, light_p if bad else light)
            doc.begin("P")
            doc.text(x + 33, y + 21, pdf.cut(lbl, kw - 43, 8.5), size=8.5, color=muted)
            doc.text(x + 10, y + 45, val, size=16, bold=True, color=danger if bad else ink)
            doc.text(x + 10, y + 58, pdf.cut(sub, kw - 20, 8), size=8, color=muted)
            doc.end()
            if lbl == "Em dia" and r["com_prazo"]:
                tot = r["com_prazo"]
                ax, ay, side = x + kw - 10 - 30, y + 27, 30
                doc.icon_name(ax, ay, side, '<circle cx="12" cy="12" r="10"/>', line, 3)
                done = ring_svg(r["em_dia"], tot)
                if done:
                    doc.icon_name(ax, ay, side, done, danger if r["atrasadas"] else pdf.rgb_color("#1a7f37"), 3)
                t = f"{r['em_dia']}/{tot}"
                with doc.artifact():  # o mesmo número, dentro do anel
                    doc.text(ax + side / 2, ay + side / 2 + 2.6, t, 7 if len(t) > 5 else 7.6, True, ink, "centro")
        y += 82

    def section(title, icon_name="ronda", first=24):
        nonlocal y
        fits(38 + first)  # O título da seção nunca fica sozinho no pé da folha
        y += 4
        doc.board_icon(M, y, 19, ICON_SET[icon_name], T, light)
        doc.text(M + 26, y + 14, title, size=12.5, bold=True, color=ink, tag="H2")
        doc.row(M, y + 24, M + W, y + 24, color=line, esp=0.7)
        y += 34

    def late():
        nonlocal y
        section("Rondas atrasadas", "alert")
        doc.begin("L")
        for a in data["atrasadas"]:
            fits(22)
            doc.begin("LI", "LBody")
            name = f"{a['nome']} — {a['onde']}" if a["onde"] else a["nome"]
            days_text = "nunca feita" if a["dias"] is None else f"há {a['dias']} dias (prazo {a['prazo']} d)"
            doc.text(M, y + 10, pdf.cut(name, W - 150, 9.5, True), size=9.5, bold=True, color=ink)
            doc.text(M + W, y + 10, days_text, size=9, bold=True, color=danger, align="direita")
            doc.end(2)
            y += 18
        doc.end()
        y += 6

    def bars(title, item_list, icon_name):
        nonlocal y
        section(title, icon_name)
        mx = max(1, *(i["vezes"] for i in item_list))
        doc.begin("L")
        for i in item_list:
            fits(24)
            doc.begin("LI", "LBody")
            label_text = f"{i['vezes']}x" + (f" · última {i['ultima'][:10]}" if i.get("ultima") else "")
            doc.text(M, y + 9, pdf.cut(i["nome"], W - 130, 9.5, True), size=9.5, bold=True, color=ink)
            doc.text(M + W, y + 9, label_text, size=9, bold=True, color=ink, align="direita")
            doc.rectangle(M, y + 13, W, 5, background=bar_bg, radius=2.5)
            bw = max(4, round((i["vezes"] / mx) * W))
            doc.rectangle(M, y + 13, bw, 5, background=rgb_color, radius=2.5)
            doc.end(2)
            y += 24
        doc.end()
        y += 6

    # Os gráficos da casa, como nos Gráficos (o HOME_BODY da tela): o título com o ícone, a frase com a bolinha na cor do sinal e as linhas de
    # cada um; sem os números, o porquê
    good = pdf.rgb_color("#1a7f37")
    signal_color = {"bom": good, "ruim": danger}

    def why(txt):
        nonlocal y
        rows = pdf.break_text(txt, W - 16, 8.8)
        fits(len(rows) * 12 + 4)
        doc.icon_name(M, y + 1.5, 10, ICON_SET["info"], muted, 2)
        doc.begin("P")
        for ln in rows:
            doc.text(M + 16, y + 9.5, ln, 8.8, color=muted)
            y += 12
        doc.end()
        y += 3

    def sentence(txt, signal):
        nonlocal y
        rows = pdf.break_text(txt, W - 14, 9.6)
        fits(len(rows) * 13 + 6)
        doc.rectangle(M + 1, y + 3.5, 6, 6, background=signal_color.get(signal, muted), radius=3)
        doc.begin("P")
        for ln in rows:
            doc.text(M + 14, y + 10, ln, 9.6, color=ink)
            y += 13
        doc.end()
        y += 6

    def value_row(title, sub, value, bad=False):
        nonlocal y
        fits(28 if sub else 19)
        vw = pdf.width(value, 9.5, True)
        doc.begin("P")
        doc.text(M, y + 10, pdf.cut(title, W - vw - 20, 9.5, True), 9.5, True, ink)
        doc.text(M + W, y + 10, value, 9.5, True, danger if bad else ink, "direita")
        if sub:
            doc.text(M, y + 21.5, pdf.cut(sub, W - vw - 20, 8.3), 8.3, color=muted)
        doc.end()
        y += 28 if sub else 19

    def rail(x, w, n, mx, color):
        doc.rectangle(x, y, w, 5, background=bar_bg, radius=2.5)
        if mx > 0 and n > 0:
            doc.rectangle(x, y, max(3, round(n / mx * w)), 5, background=color, radius=2.5)

    def sub_of(x):
        return " · ".join(s for s in (x.get("nome"), x.get("detalhe")) if s)

    def health_body(g):
        nonlocal y
        fits(36)
        note = str(g["nota"])
        with doc.tag("P"):
            doc.text(M, y + 26, note, 28, True, signal_color.get(g["sinal"], ink))
            doc.text(M + pdf.width(note, 28, True) + 6, y + 26, "de 100", 10, color=muted)
        y += 38
        for a in g["apps"]:
            fits(20)
            txt = f"{a['ruins']} de {a['total']} {'pede' if a['ruins'] == 1 else 'pedem'} atenção" if a["ruins"] else "tudo bem"
            with doc.tag("P"):
                doc.text(M, y + 9, pdf.cut(a["nome"], 104, 9.5, True), 9.5, True, ink)
                doc.text(M + W, y + 9, txt, 8.5, False, muted, "direita")
            yb, y = y, y + 4.5
            rail(M + 112, W - 112 - 140, a["total"] - a["ruins"], a["total"], rgb_color if a["ruins"] else good)
            y = yb + 20
        if g["linhas"]:
            fits(10)
            doc.row(M, y + 2, M + W, y + 2, color=line, esp=0.6)
            y += 10
            for x in g["linhas"]:
                value_row(x["titulo"], sub_of(x), x["valor"], True)

    def payload_body(g):
        nonlocal y
        done_list = [sum(x["valor"] for x in p["numeros"] if x["id"] == "feitas_30_dias") for p in g["pessoas"]]
        mx = max([0, *done_list])
        for p, f in zip(g["pessoas"], done_list):
            rows = pdf.break_text(p["texto"], W, 8.3)
            fits(16 + len(rows) * 11)
            doc.begin("P")
            doc.text(M, y + 9, pdf.cut(p["nome"], 104, 9.5, True), 9.5, True, ink)
            if mx:
                yb, y = y, y + 4.5
                rail(M + 112, W - 112, f, mx, rgb_color)
                y = yb
            y += 15
            for ln in rows:
                doc.text(M, y + 8, ln, 8.3, color=danger if p.get("atrasadas") else muted)
                y += 11
            doc.end()
            y += 5

    def budget_body(g):
        nonlocal y
        for x in g["linhas"]:
            fits(34)
            mx = max(x["realizado"], x["orcamento"])
            doc.begin("P")
            doc.text(M, y + 9, pdf.cut(x["titulo"], 104, 9.5, True), 9.5, True, ink)
            yb, y = y, y + 4.5
            rail(M + 112, W - 112, x["realizado"], mx, danger if x["acima"] else rgb_color)
            if mx:
                ox = M + 112 + round(x["orcamento"] / mx * (W - 112))
                doc.rectangle(ox - 0.8, y - 2.5, 1.6, 10, background=ink)
            y = yb + 15
            txt = f"{x['texto_realizado']} de {x['texto_orcamento']}" + "".join(f" · {o['nome']}: {o['valor']}" for o in x.get("outros") or [])
            doc.text(M + 112, y + 8, pdf.cut(txt, W - 112, 8.3), 8.3, color=danger if x["acima"] else muted)
            doc.end()
            y += 19
        fits(16)
        doc.rectangle(M + 2, y + 2, 1.6, 9, background=ink)
        with doc.artifact():  # a legenda do risco, que o leitor de tela não vê
            doc.text(M + 10, y + 9.5, "a média do gasto da casa nos 3 últimos meses", 8.3, color=muted)
        y += 16

    def home_chart(g):
        nonlocal y
        fits(100)  # o título, a frase e o começo do gráfico na mesma folha
        doc.board_icon(M, y, 17, ICON_SET[HOME_IC.get(g["id"], "gauge")], T, light)
        doc.text(M + 24, y + 12.5, pdf.cut(g["titulo"], W - 24, 11, True), 11, True, ink, tag="H3")
        y += 26
        if g.get("vazio"):
            for v in g["vazio"]:
                why(v)
        else:
            if g.get("frase"):
                sentence(g["frase"], g.get("sinal"))
            if g["id"] == "saude_da_casa":
                health_body(g)
            elif g["id"] == "carga_por_pessoa":
                payload_body(g)
            elif g["id"] == "orcamento_realizado":
                budget_body(g)
            elif g["id"] == "o_que_piorou":
                for x in g["linhas"]:
                    value_row(x["titulo"], x["nome"], f"de {x['antes']} para {x['agora']}", True)
            else:  # acaba_14_dias
                for x in g.get("linhas") or []:
                    value_row(x["titulo"], sub_of(x), x["valor"], x.get("sinal") == "ruim")
        for v in g.get("faltam") or []:
            why(v)
        y += 12

    def history_log():
        nonlocal y
        section(f"Histórico ({data['historico_total']})", "clock")
        doc.begin("L")
        for h in data["historico"]:
            row = f"{h['quando']} — {h['nome']}" + (f" ({h['onde']})" if h["onde"] else "") + f" · {h['pessoa']}"
            rows = pdf.break_text(row, W, 9.2)
            fits(len(rows) * 13 + 4)
            doc.begin("LI", "LBody")
            for ln in rows:
                doc.text(M, y + 9, ln, size=9.2, color=ink)
                y += 13
            doc.end(2)
            y += 2
        doc.end()
        left = data["historico_total"] - len(data["historico"])
        if left > 0:
            fits(17)
            doc.text(M, y + 9, f"e mais {left}, de antes dessas", size=9.2, color=ink)
            y += 15

    # Os cartões que têm o que mostrar, na ordem da tela e sem os escondidos. Os gráficos da casa que ficam juntos vão embaixo de um título só
    of_home = {f"casa:{g['id']}": g for g in data.get("casa") or []}
    sections = {"resumo": numbers}
    if data["atrasadas"]:
        sections["atrasadas"] = late
    for card, title, item_list, icon_name in (("rondas", "Por ronda", data["por_ronda"], "ronda"), ("comodos", "Por cômodo", data["por_comodo"], "casa"),
                                         ("pessoas", "Por pessoa", data["por_pessoa"] if len(data["por_pessoa"]) > 1 else [], "users")):
        if item_list:
            sections[card] = partial(bars, title, item_list, icon_name)
    if data["historico"]:
        sections["historico"] = history_log
    gap = [x for x in in_saved_order([*CARDS[:-1], *of_home, CARDS[-1]], order) if x not in hidden_items and (x in sections or x in of_home)]
    for before, x in zip(["", *gap], gap):
        if x in sections:
            sections[x]()
            continue
        if before not in of_home:
            section("Gráficos da casa", "gauge", 100)
        home_chart(of_home[x])
    if not gap:
        doc.text(M, y + 10, NO_CARDS, 10, False, muted)

    pdf_parts.foot(doc, M, M + W, rgb_color, tuple(c * 0.62 for c in rgb_color))
    return doc.bytes()

"""O ano da casa: um cartão por app, na tela e no PDF. Cada app conta o ano dele na ferramenta `indicadores`, com o argumento `ano` (e o
`dinheiro`, nos que têm valores): {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n}, mais:
[frase][, dinheiro: [frase]]}.

`OAno.todos` pergunta a todos de uma vez e guarda a resposta por 10 minutos (quem não sabe responder fica em `faltam`); os valores em
reais só são pedidos com a chave da tela ligada; `proprio` conta as rondas daqui; `gerar_pdf` desenha a mesma página."""
from shared import pdf_parts
import json
import re
import threading
import time
from datetime import date, datetime

from services import indicators as I
from shared import pdf
from reports import report_correria as relatorio

CACHE = 600
TITULO = "O ano da casa"
# os ícones dos apps (os da tela), para o PDF ficar igual à tela
ICONES = {
    "cronologia": '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M8 13h.01"/><path d="M12 13h.01"/><path d="M16 13h.01"/><path d="M8 17h.01"/><path d="M12 17h.01"/><path d="M16 17h.01"/>',
    "resolvia": '<path d="M13 5h8"/><path d="M13 12h8"/><path d="M13 19h8"/><path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/>',
    "gerencia": relatorio.ICONES["wallet"],
    "inventario": '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"/><path d="M12 22V12"/><polyline points="3.29 7 12 12 20.71 7"/><path d="m7.5 4.27 9 5.15"/>',
    "economia": '<path d="M12 17V7"/><path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8"/><path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z"/>',
    "memoria": '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    "odisseia": '<path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/><path d="m6.2 5.3 3.1 3.9"/><path d="m12.4 3.4 3.1 4"/><path d="M3 11h18v8a2 2 0 01-2 2H5a2 2 0 01-2-2Z"/>',
    "correria": '<path d="M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719"/>',
}
_inteiro = lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0  # noqa: E731
milhar = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731


def conferir(ano, hoje=None):
    """O ano pedido (texto ou nada): de 2000 ao de hoje. Fora disso, ValueError."""
    hoje = hoje or date.today()
    if ano in (None, ""):
        return hoje.year
    if not re.fullmatch(r"\d{4}", str(ano)) or not 2000 <= int(ano) <= hoje.year:
        raise ValueError(f"Escolha um ano até {hoje.year}.")
    return int(ano)


def limpar(r, app, ano):
    """O cartão do app, só com o que é do formato; None quando ele respondeu outra coisa."""
    f = r.get("feito") if isinstance(r, dict) else None
    if not isinstance(f, dict) or not _inteiro(f.get("n")) or r.get("ano") != ano:
        return None
    dic = lambda v: v if isinstance(v, dict) else {}  # noqa: E731
    frases = lambda v, n: [t for t in (I._txt(x, 160).strip() for x in (v if isinstance(v, list) else [])[:n]) if t]  # noqa: E731
    meses = [0] * 12
    for m, n in dic(r.get("meses")).items():
        if _inteiro(n) and re.fullmatch(rf"{ano}-(0[1-9]|1[0-2])", str(m)):
            meses[int(m[5:7]) - 1] = n
    pessoas = sorted(((I._txt(k, 40), n) for k, n in dic(r.get("pessoas")).items() if _inteiro(n) and n and I._txt(k, 40)), key=lambda x: (-x[1], x[0]))
    desde = str(r.get("desde") or "")
    out = {"app": app["app"], "nome": app["nome"], "n": f["n"], "unidade": I._txt(f.get("um" if f["n"] == 1 else "muitos"), 40), "meses": meses,
           "pessoas": [list(x) for x in pessoas[:8]], "mais": frases(r.get("mais"), 4), "dinheiro": frases(r.get("dinheiro"), 3),
           "desde": desde if re.fullmatch(rf"{ano}-\d\d-\d\d", desde) else ""}
    maior = max(meses)
    if sum(1 for n in meses if n) > 1 and meses.count(maior) == 1:  # num empate, ninguém é campeão
        out["campeao"] = [I.MESES[meses.index(maior)], maior]
    return out


def proprio(historico, nomes, ano, hoje=None):
    """As rondas feitas no ano, no mesmo formato dos apps."""
    hoje, a = hoje or date.today(), str(ano)
    dias = [str(x.get("em") or "")[:10] for x in historico]
    xs = [x for x in historico if str(x.get("em") or "")[:4] == a]
    meses, pessoas, por = {}, {}, {}
    for x in xs:
        meses[x["em"][:7]] = meses.get(x["em"][:7], 0) + 1
        if x.get("pessoa"):
            pessoas[str(x["pessoa"])] = pessoas.get(str(x["pessoa"]), 0) + 1
        por[x["ronda"]] = por.get(x["ronda"], 0) + 1
    mais = []
    if len(por) > 1:
        r = min(por, key=lambda k: (-por[k], str(nomes.get(k) or k)))
        mais.append(f"A ronda do ano foi {nomes.get(r) or r}: {por[r]} {'vez' if por[r] == 1 else 'vezes'}.")
    return {"ano": ano, "desde": max(min(dias, default=hoje.isoformat()), f"{a}-01-01"), "feito": {"n": len(xs), "um": "ronda feita", "muitos": "rondas feitas"},
            "pessoas": pessoas, "meses": meses, "mais": mais}


class OAno:
    def __init__(self, ind, log, agora=time.time):
        self.ind, self.log, self.agora = ind, log, agora
        self._guardado = {}  # (app, ano, dinheiro) -> (quando, cartão)

    def _de(self, a, campos, ano, dinheiro):
        dinheiro = dinheiro and "dinheiro" in campos
        g = self._guardado.get((a["app"], ano, dinheiro))
        if g and self.agora() - g[0] < CACHE:
            return g[1]
        txt = self.ind.apps.usar(a, I.FERRAMENTA, {"ano": ano, **({"dinheiro": True} if dinheiro else {})}, {}, "CorrerIA", timeout=self.ind.timeout)
        try:
            r = limpar(json.loads(txt), a, ano)
        except ValueError:
            r = None
        if r is None:
            raise I.ErroFormato(f"{I.o_app(a, True)} mandou o ano num formato que não conheço.")
        self._guardado[(a["app"], ano, dinheiro)] = (self.agora(), r)
        return r

    def todos(self, ano, dinheiro=False, daqui=None):
        """{ano, antes, apps: [os cartões com algo no ano], vazios: [nome], faltam: [porquê]}; antes: o ano anterior também tem algo. daqui: o
        proprio, com as Rondas ligadas."""
        com, faltam = self.ind.fontes()
        res, erros, ts = {}, {}, []
        velho = lambda a: {"app": a["app"], "nome": a["nome"], "velho": True, "porque": f"Atualize {I.o_app(a)} para ver o ano dele."}  # noqa: E731
        faltam = [velho(f) if f.get("velho") else f for f in faltam]

        def pedir(a, campos):
            try:
                res[a["app"]] = self._de(a, campos, ano, dinheiro)
            except Exception as e:  # noqa: BLE001 (o app fora do ar fica de fora, com o porquê)
                erros[a["app"]] = e
                self.log(f"O ano da casa: {a['nome']} não respondeu ({e})")
        for a in list(com):
            f = next(x for x in self.ind.apps.ferramentas(a)["ferramentas"] if x["nome"] == I.FERRAMENTA)
            campos = f["entrada"].get("properties") or {}
            if "ano" not in campos:
                com.remove(a)
                faltam.append(velho(a))
                continue
            ts.append(threading.Thread(target=pedir, args=(a, campos), daemon=True))
        for t in ts:
            t.start()
        for t in ts:
            t.join(self.ind.timeout + 5)
        cartoes = [res[a["app"]] for a in com if a["app"] in res]
        for a in com:
            if a["app"] not in res:
                e = erros.get(a["app"])
                faltam.append({"app": a["app"], "nome": a["nome"],
                               **({"porque": str(e)} if isinstance(e, I.ErroFormato) else {"mudo": True, "porque": f"{I.o_app(a, True)} não respondeu agora."})})
        if daqui:
            cartoes.append(limpar(daqui, {"app": "correria", "nome": "CorrerIA"}, ano))
        tem = lambda c: bool(c["n"] or c["mais"] or c["dinheiro"])  # noqa: E731
        return {"ano": ano, "antes": any(c["desde"] == f"{ano}-01-01" for c in cartoes), "apps": [c for c in cartoes if tem(c)],
                "vazios": [c["nome"] for c in cartoes if not tem(c)],
                "faltam": [t.replace("os números deles", "o ano deles") for t in I.porques(faltam)]}


def linhas(c):
    """As linhas do cartão embaixo do número, na ordem da tela: [(o que é, texto)]."""
    out = []
    if c.get("campeao"):
        out.append(("campeao", f"O mês campeão foi {c['campeao'][0]}, com {milhar(c['campeao'][1])}."))
    out += [("mais", t) for t in c["mais"]] + [("dinheiro", t) for t in c["dinheiro"]]
    if c["pessoas"]:
        out.append(("pessoas", " · ".join(f"{n} {milhar(v)}" for n, v in c["pessoas"])))
    if c["desde"] and c["desde"][5:] != "01-01":
        out.append(("desde", f"Contado desde {relatorio._br(date.fromisoformat(c['desde']))}."))
    return out


def gerar_pdf(dados, cor="#FF5A4F", agora=None):
    """A página em A4, em duas colunas: um cartão por app, como a tela."""
    agora = agora or datetime.now()
    cor_rgb = relatorio.cor_do_pdf(cor)
    ink, muted, line, bg = (pdf.cor_rgb(x) for x in ("#151922", "#667085", "#E2E6EC", "#EEF1F6"))
    T, claro = tuple(c * 0.62 for c in cor_rgb), tuple(1 - 0.14 * (1 - c) for c in cor_rgb)
    doc = pdf.Documento(titulo=f"{TITULO} {dados['ano']} · CorrerIA", autor="CorrerIA")
    M = 42.0
    W, fim, vao = doc.largura_pagina - 2 * M, doc.altura_pagina - 64, 14
    cw = (W - vao) / 2
    y = relatorio.alto(doc, M, M, W, cor_rgb, f"{TITULO} · {dados['ano']}", [agora.strftime("%d/%m/%Y às %H:%M")])
    cols = [y, y]
    for c in dados["apps"]:
        ls = [ln for k, t in linhas(c) for ln in pdf.quebrar(t, cw - 28, 9.5)]
        barras = sum(1 for n in c["meses"] if n) > 1
        h = 68 + (50 if barras else 0) + 13.5 * len(ls) + (10 if ls else 2)
        k = 0 if cols[0] <= cols[1] else 1
        if cols[k] + h > fim:
            k = 1 - k
        if cols[k] + h > fim:
            doc.nova_pagina()
            with doc.artifact():
                doc.texto(M, M + 10, f"{TITULO} · {dados['ano']} · CorrerIA", 9, False, muted)
            cols, k = [M + 26, M + 26], 0
        x, y = M + k * (cw + vao), cols[k]
        doc.retangulo(x, y, cw, h, borda=line, fundo=(1, 1, 1), esp=0.8, raio=10)
        doc.icone_quadro(x + 14, y + 13, 19, ICONES[c["app"]] if c["app"] in ICONES else relatorio.ICONES["check"], T, claro)
        nome = c["nome"]
        with doc.tag("H2"):
            doc.texto(x + 40, y + 27, nome[:-2], 12.5, True, ink)
            doc.texto(x + 40 + pdf.largura(nome[:-2], 12.5, True), y + 27, nome[-2:], 12.5, True, T)
        n = milhar(c["n"])
        with doc.tag("P"):
            doc.texto(x + 14, y + 57, n, 22, True, ink)
            doc.texto(x + 14 + pdf.largura(n, 22, True) + 6, y + 57, c["unidade"], 10, False, muted)
        yy = y + 68
        if barras:
            mx, bw = max(c["meses"]), (cw - 28 - 11 * 4) / 12
            meses = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
            doc.begin("Figure", alt="Por mês: " + "; ".join(f"{m}, {v}" for m, v in zip(meses, c["meses"]) if v))
            for i, v in enumerate(c["meses"]):
                bx, alt = x + 14 + i * (bw + 4), max(2, 30 * v / mx) if v else 1
                doc.retangulo(bx, yy + 30 - alt, bw, alt, fundo=cor_rgb if v else bg, raio=min(2, alt / 2))
                doc.texto(bx + bw / 2, yy + 40, "JFMAMJJASOND"[i], 7, False, muted, "centro")
            doc.end()
            yy += 50
        for ln in ls:
            doc.texto(x + 14, yy + 9, ln, 9.5, False, ink)
            yy += 13.5
        cols[k] = y + h + vao
    if not dados["apps"]:
        doc.texto(M, y + 10, f"Nada registrado em {dados['ano']}.", 10, False, muted)
    pdf_parts.pe(doc, M, M + W, cor_rgb, tuple(c * 0.62 for c in cor_rgb))
    return doc.bytes()

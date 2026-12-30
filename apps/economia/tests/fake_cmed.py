"""A página e a planilha da Anvisa de mentira: o mesmo cabeçalho da de verdade, com laboratórios, marcas, códigos e preços inventados. Serve o teste
das contas (test_cmed.py) e o da tela (e2e/ec_generic_drugs.py)."""
import io
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape

TAX_RATES = ("12", "17", "17,5", "18", "19", "19,5", "20", "20,5", "21", "22", "22,5", "23")
TAXES = ("Sem Impostos", *(f"{a} %{end}" for a in ("0", *TAX_RATES) for end in (("",) if a == "0" else ("", "  ALC"))))
HEADER = ("SUBSTÂNCIA", "CNPJ", "LABORATÓRIO", "CÓDIGO GGREM", "REGISTRO", "EAN 1", "EAN 2", "EAN 3", "PRODUTO", "APRESENTAÇÃO", "CLASSE TERAPÊUTICA",
             "TIPO DE PRODUTO (STATUS DO PRODUTO)", "REGIME DE PREÇO", *(f"PF {i}" for i in TAXES), *(f"PMC {i}" for i in TAXES), "RESTRIÇÃO HOSPITALAR", "CAP", "CONFAZ 87",
             "ICMS 0%", "ANÁLISE RECURSAL", "LISTA DE CONCESSÃO DE CRÉDITO TRIBUTÁRIO (PIS/COFINS)", "COMERCIALIZAÇÃO 2025", "TARJA", "DESTINAÇÃO COMERCIAL\xa0")
LABS = {"LUME": "11.111.111/0001-11", "SERRA AZUL": "22.222.222/0001-22", "BOA VISTA": "33.333.333/0001-33", "SOLARIS": "44.444.444/0001-44", "AURORA": "55.555.555/0001-55"}
RED_F, WITHOUT = "Tarja Vermelha", "Tarja Sem Tarja"


def code_id(n):
    """Um código de barras inventado, com o dígito que confere."""
    d = f"789000000{n:03d}"
    return d + str(-sum(int(x) * (3 if i % 2 else 1) for i, x in enumerate(d)) % 10)


def row(subst, lab, product, pres, kind, pmc, ean="", stripe_band=RED_F, regime="Regulado", hosp="Não", icms0="Não", was_sold="Sim"):
    """Uma linha da planilha; pmc: o preço máximo com 17% de ICMS (o de cada alíquota sai dele; o de 12% é 5 reais menor)."""
    def price(tax):
        if not pmc:
            return "    -     "
        a = float(tax.split(" ")[0].replace(",", ".")) if tax[0].isdigit() else 0
        return f"{pmc + (a - 17):.2f}".replace(".", ",")
    vals = {"SUBSTÂNCIA": subst, "CNPJ": LABS[lab], "LABORATÓRIO": f"{lab} FARMACÊUTICA LTDA", "CÓDIGO GGREM": "500000000000000", "REGISTRO": "1000000000000", "EAN 1": ean or "    -     ",
            "EAN 2": "    -     ", "EAN 3": "    -     ", "PRODUTO": product, "APRESENTAÇÃO": pres, "CLASSE TERAPÊUTICA": "X0X - CLASSE INVENTADA", "TIPO DE PRODUTO (STATUS DO PRODUTO)": kind,
            "REGIME DE PREÇO": regime, **{f"PF {i}": price(i) for i in TAXES}, **{f"PMC {i}": price(i) for i in TAXES}, "RESTRIÇÃO HOSPITALAR": hosp, "CAP": "Não", "CONFAZ 87": "Não",
            "ICMS 0%": icms0, "ANÁLISE RECURSAL": "", "LISTA DE CONCESSÃO DE CRÉDITO TRIBUTÁRIO (PIS/COFINS)": "Positiva", "COMERCIALIZAÇÃO 2025": was_sold, "TARJA": stripe_band, "DESTINAÇÃO COMERCIAL\xa0": "Comercial"}
    return [vals[c] for c in HEADER]


COM30, COM60 = "50 MG COM REV CT BL AL PLAS OPC X 30", "50 MG COM REV CT BL AL PLAS OPC X 60"
ROWS = [
    row("LOSARTANA POTÁSSICA", "SOLARIS", "COZALUME", COM30, "Novo", 78.2, code_id(1)),
    row("LOSARTANA POTÁSSICA", "SOLARIS", "COZALUME", COM60, "Novo", 150, code_id(2)),
    *(row("LOSARTANA POTÁSSICA", lab, "LOSARTANA POTÁSSICA", COM30, "Genérico", 38.2 + i, code_id(10 + i)) for i, lab in enumerate(("LUME", "SERRA AZUL", "BOA VISTA"))),
    row("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", COM60, "Genérico", 74, code_id(20)),
    row("LOSARTANA POTÁSSICA", "AURORA", "LOSARTANA POTÁSSICA", COM30, "Genérico", 38.2, code_id(21), was_sold="Não"),
    row("LOSARTANA POTÁSSICA", "AURORA", "ZARTALUME", COM30, "Similar", 44),
    row("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", "100 MG COM REV CT BL AL PLAS OPC X 30", "Genérico", 60),
    row("LOSARTANA POTÁSSICA;HIDROCLOROTIAZIDA", "LUME", "LOSARTANA POTÁSSICA + HIDROCLOROTIAZIDA", "50 MG + 12,5 MG COM REV CT BL AL PLAS OPC X 30", "Genérico", 55),
    row("DIPIRONA MONOIDRATADA", "LUME", "DIPIRONA MONOIDRATADA", "500 MG/ML SOL OR CT FR GOT PLAS OPC X 20 ML", "Genérico", 19, code_id(30), WITHOUT, "Liberado"),
    row("DIPIRONA MONOIDRATADA", "SERRA AZUL", "DIPIRONA MONOIDRATADA", "500 MG/ML SOL OR CT FR GOT PLAS OPC X 20 ML", "Genérico", 19, "", WITHOUT, "Liberado"),
    row("DIPIRONA MONOIDRATADA", "SOLARIS", "NOVALUME", "1 G COM CT BL AL PLAS OPC X 10", "Novo", 25, code_id(31), WITHOUT, "Liberado"),
    row("DIPIRONA MONOIDRATADA", "BOA VISTA", "DIPIRONA", "500 MG/ML SOL INJ CX 100 AMP VD X 2 ML", "Genérico", 200, "", RED_F, hosp="Sim"),
    row("CLORIDRATO DE METFORMINA", "SOLARIS", "GLIFALUME XR", "500 MG COM LIB PROL CT BL AL PLAS OPC X 30", "Novo", 12, code_id(40)),
    row("CLORIDRATO DE METFORMINA", "LUME", "CLORIDRATO DE METFORMINA", "500 MG COM LIB PROL CT BL AL PLAS OPC X 30", "Genérico", 9),
    row("CLORIDRATO DE METFORMINA", "LUME", "CLORIDRATO DE METFORMINA", "500 MG COM REV CT BL AL PLAS OPC X 30", "Genérico", 8, icms0="Sim", ean=code_id(41)),
    row("AMOXICILINA TRI-HIDRATADA;CLAVULANATO DE POTÁSSIO", "LUME", "AMOXICILINA + CLAVULANATO DE POTÁSSIO", "(875,0 + 125,0) MG COM REV CT BL AL X 14", "Genérico", 90),
    row("OMEPRAZOL", "SOLARIS", "LOSELUME", "20 MG CAP GEL DURA LIB RETARD CT FR PLAS OPC X 28", "Novo", 120, code_id(50)),
    row("CETOCONAZOL", "LUME", "CETOCONAZOL", "20 MG/G CREM DERM CT BG AL X 30 G", "Genérico", 22, stripe_band=WITHOUT),
    row("SULFATO INVENTADO", "LUME", "FRASCO LUME", "KIT COM 3 PARTES", "Específico", 10),
]


def spreadsheet(rows=None, header=HEADER, texts=True):
    """Os bytes do xlsx: a aba de cima, sem o cabeçalho, e a Lista PMC. textos=False: cada texto na própria célula."""
    item_list, where = [], {}

    def cel(v, col, n):
        ref = ""
        while col >= 0:
            ref, col = chr(65 + col % 26) + ref, col // 26 - 1
        if v is None or v == "":
            return f'<c r="{ref}{n}" s="2"/>'
        if not texts:
            return f'<c r="{ref}{n}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
        if v not in where:
            where[v] = len(item_list)
            item_list.append(v)
        return f'<c r="{ref}{n}" s="1" t="s"><v>{where[v]}</v></c>'

    def tab(ls):
        body = "".join(f'<row r="{n}" spans="1:74">' + "".join(cel(v, c, n) for c, v in enumerate(ln)) + "</row>" for n, ln in enumerate(ls, 1))
        return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{body}</sheetData></worksheet>'
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", tab([["Secretaria Executiva"], ["Lista inventada"]]))
        z.writestr("xl/worksheets/sheet2.xml", tab([header, *(ROWS if rows is None else rows)]))
        if texts:
            z.writestr("xl/sharedStrings.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<sst>' + "".join(f"<si><t>{escape(x)}</t></si>" for x in item_list) + "</sst>")
    return b.getvalue()


class Anvisa:
    """with Anvisa as a: a.pagina é o endereço da página de mentira. a.versao, a.arquivo, a.robots e a.codigo mudam o que ela responde; a.pedidos."""

    def __init__(self, port=0):
        self.version, self.file, self.robots, self.code, self.requests, self.no_link = "20261224_112947124", spreadsheet(), "User-agent: *\nAllow: /\n", 200, [], False
        me = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                me.requests.append(self.path)
                if self.path == "/robots.txt":
                    return self.send(200, me.robots.encode(), "text/plain")
                if self.path == "/cmed/precos":
                    stale = "/cmed/precos/arquivos/lista_pmc_20260110_101010101.xlsx/@@download/file"
                    return self.send(me.code, ("<html><body>" + ("" if me.no_link else f'<a href="{stale}">PMC - xls</a><a href="/cmed/precos/arquivos/lista_pmc_{me.version}.xlsx/@@download/file">PMC - xls</a>'
                                                  '<a href="https://outro.exemplo/lista_pmc_20991231_000000000.xlsx">xls</a>') + "</body></html>").encode(), "text/html")
                return self.send(200, me.file, "application/octet-stream") if me.version in self.path else self.send(404, b"", "text/plain")

            def send(self, code_id, datum, kind):
                self.send_response(code_id)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(datum)))
                self.end_headers()
                self.wfile.write(datum)

            def log_message(self, *a):
                pass
        self.srv = ThreadingHTTPServer(("127.0.0.1", port), H)
        self.page = f"http://127.0.0.1:{self.srv.server_port}/cmed/precos"

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()


if __name__ == "__main__":  # python fake_cmed.py arquivo: a planilha de mentira num arquivo
    with open(sys.argv[1], "wb") as f:
        f.write(spreadsheet())

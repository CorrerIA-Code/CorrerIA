"""A página e a planilha da Anvisa de mentira: o mesmo cabeçalho da de verdade, com laboratórios, marcas, códigos e preços inventados. Serve o teste
das contas (test_cmed.py) e o da tela (e2e/ec_generic_drugs.py)."""
import io
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.sax.saxutils import escape

ALIQUOTAS = ("12", "17", "17,5", "18", "19", "19,5", "20", "20,5", "21", "22", "22,5", "23")
IMPOSTOS = ("Sem Impostos", *(f"{a} %{fim}" for a in ("0", *ALIQUOTAS) for fim in (("",) if a == "0" else ("", "  ALC"))))
CABECALHO = ("SUBSTÂNCIA", "CNPJ", "LABORATÓRIO", "CÓDIGO GGREM", "REGISTRO", "EAN 1", "EAN 2", "EAN 3", "PRODUTO", "APRESENTAÇÃO", "CLASSE TERAPÊUTICA",
             "TIPO DE PRODUTO (STATUS DO PRODUTO)", "REGIME DE PREÇO", *(f"PF {i}" for i in IMPOSTOS), *(f"PMC {i}" for i in IMPOSTOS), "RESTRIÇÃO HOSPITALAR", "CAP", "CONFAZ 87",
             "ICMS 0%", "ANÁLISE RECURSAL", "LISTA DE CONCESSÃO DE CRÉDITO TRIBUTÁRIO (PIS/COFINS)", "COMERCIALIZAÇÃO 2025", "TARJA", "DESTINAÇÃO COMERCIAL\xa0")
LABS = {"LUME": "11.111.111/0001-11", "SERRA AZUL": "22.222.222/0001-22", "BOA VISTA": "33.333.333/0001-33", "SOLARIS": "44.444.444/0001-44", "AURORA": "55.555.555/0001-55"}
VERMELHA, SEM = "Tarja Vermelha", "Tarja Sem Tarja"


def cod(n):
    """Um código de barras inventado, com o dígito que confere."""
    d = f"789000000{n:03d}"
    return d + str(-sum(int(x) * (3 if i % 2 else 1) for i, x in enumerate(d)) % 10)


def linha(subst, lab, produto, apres, tipo, pmc, ean="", tarja=VERMELHA, regime="Regulado", hosp="Não", icms0="Não", vendido="Sim"):
    """Uma linha da planilha; pmc: o preço máximo com 17% de ICMS (o de cada alíquota sai dele; o de 12% é 5 reais menor)."""
    def preco(imposto):
        if not pmc:
            return "    -     "
        a = float(imposto.split(" ")[0].replace(",", ".")) if imposto[0].isdigit() else 0
        return f"{pmc + (a - 17):.2f}".replace(".", ",")
    vals = {"SUBSTÂNCIA": subst, "CNPJ": LABS[lab], "LABORATÓRIO": f"{lab} FARMACÊUTICA LTDA", "CÓDIGO GGREM": "500000000000000", "REGISTRO": "1000000000000", "EAN 1": ean or "    -     ",
            "EAN 2": "    -     ", "EAN 3": "    -     ", "PRODUTO": produto, "APRESENTAÇÃO": apres, "CLASSE TERAPÊUTICA": "X0X - CLASSE INVENTADA", "TIPO DE PRODUTO (STATUS DO PRODUTO)": tipo,
            "REGIME DE PREÇO": regime, **{f"PF {i}": preco(i) for i in IMPOSTOS}, **{f"PMC {i}": preco(i) for i in IMPOSTOS}, "RESTRIÇÃO HOSPITALAR": hosp, "CAP": "Não", "CONFAZ 87": "Não",
            "ICMS 0%": icms0, "ANÁLISE RECURSAL": "", "LISTA DE CONCESSÃO DE CRÉDITO TRIBUTÁRIO (PIS/COFINS)": "Positiva", "COMERCIALIZAÇÃO 2025": vendido, "TARJA": tarja, "DESTINAÇÃO COMERCIAL\xa0": "Comercial"}
    return [vals[c] for c in CABECALHO]


COM30, COM60 = "50 MG COM REV CT BL AL PLAS OPC X 30", "50 MG COM REV CT BL AL PLAS OPC X 60"
LINHAS = [
    linha("LOSARTANA POTÁSSICA", "SOLARIS", "COZALUME", COM30, "Novo", 78.2, cod(1)),
    linha("LOSARTANA POTÁSSICA", "SOLARIS", "COZALUME", COM60, "Novo", 150, cod(2)),
    *(linha("LOSARTANA POTÁSSICA", lab, "LOSARTANA POTÁSSICA", COM30, "Genérico", 38.2 + i, cod(10 + i)) for i, lab in enumerate(("LUME", "SERRA AZUL", "BOA VISTA"))),
    linha("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", COM60, "Genérico", 74, cod(20)),
    linha("LOSARTANA POTÁSSICA", "AURORA", "LOSARTANA POTÁSSICA", COM30, "Genérico", 38.2, cod(21), vendido="Não"),
    linha("LOSARTANA POTÁSSICA", "AURORA", "ZARTALUME", COM30, "Similar", 44),
    linha("LOSARTANA POTÁSSICA", "LUME", "LOSARTANA POTÁSSICA", "100 MG COM REV CT BL AL PLAS OPC X 30", "Genérico", 60),
    linha("LOSARTANA POTÁSSICA;HIDROCLOROTIAZIDA", "LUME", "LOSARTANA POTÁSSICA + HIDROCLOROTIAZIDA", "50 MG + 12,5 MG COM REV CT BL AL PLAS OPC X 30", "Genérico", 55),
    linha("DIPIRONA MONOIDRATADA", "LUME", "DIPIRONA MONOIDRATADA", "500 MG/ML SOL OR CT FR GOT PLAS OPC X 20 ML", "Genérico", 19, cod(30), SEM, "Liberado"),
    linha("DIPIRONA MONOIDRATADA", "SERRA AZUL", "DIPIRONA MONOIDRATADA", "500 MG/ML SOL OR CT FR GOT PLAS OPC X 20 ML", "Genérico", 19, "", SEM, "Liberado"),
    linha("DIPIRONA MONOIDRATADA", "SOLARIS", "NOVALUME", "1 G COM CT BL AL PLAS OPC X 10", "Novo", 25, cod(31), SEM, "Liberado"),
    linha("DIPIRONA MONOIDRATADA", "BOA VISTA", "DIPIRONA", "500 MG/ML SOL INJ CX 100 AMP VD X 2 ML", "Genérico", 200, "", VERMELHA, hosp="Sim"),
    linha("CLORIDRATO DE METFORMINA", "SOLARIS", "GLIFALUME XR", "500 MG COM LIB PROL CT BL AL PLAS OPC X 30", "Novo", 12, cod(40)),
    linha("CLORIDRATO DE METFORMINA", "LUME", "CLORIDRATO DE METFORMINA", "500 MG COM LIB PROL CT BL AL PLAS OPC X 30", "Genérico", 9),
    linha("CLORIDRATO DE METFORMINA", "LUME", "CLORIDRATO DE METFORMINA", "500 MG COM REV CT BL AL PLAS OPC X 30", "Genérico", 8, icms0="Sim", ean=cod(41)),
    linha("AMOXICILINA TRI-HIDRATADA;CLAVULANATO DE POTÁSSIO", "LUME", "AMOXICILINA + CLAVULANATO DE POTÁSSIO", "(875,0 + 125,0) MG COM REV CT BL AL X 14", "Genérico", 90),
    linha("OMEPRAZOL", "SOLARIS", "LOSELUME", "20 MG CAP GEL DURA LIB RETARD CT FR PLAS OPC X 28", "Novo", 120, cod(50)),
    linha("CETOCONAZOL", "LUME", "CETOCONAZOL", "20 MG/G CREM DERM CT BG AL X 30 G", "Genérico", 22, tarja=SEM),
    linha("SULFATO INVENTADO", "LUME", "FRASCO LUME", "KIT COM 3 PARTES", "Específico", 10),
]


def planilha(linhas=None, cabecalho=CABECALHO, textos=True):
    """Os bytes do xlsx: a aba de cima, sem o cabeçalho, e a Lista PMC. textos=False: cada texto na própria célula."""
    lista, onde = [], {}

    def cel(v, col, n):
        ref = ""
        while col >= 0:
            ref, col = chr(65 + col % 26) + ref, col // 26 - 1
        if v is None or v == "":
            return f'<c r="{ref}{n}" s="2"/>'
        if not textos:
            return f'<c r="{ref}{n}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
        if v not in onde:
            onde[v] = len(lista)
            lista.append(v)
        return f'<c r="{ref}{n}" s="1" t="s"><v>{onde[v]}</v></c>'

    def aba(ls):
        corpo = "".join(f'<row r="{n}" spans="1:74">' + "".join(cel(v, c, n) for c, v in enumerate(ln)) + "</row>" for n, ln in enumerate(ls, 1))
        return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{corpo}</sheetData></worksheet>'
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", aba([["Secretaria Executiva"], ["Lista inventada"]]))
        z.writestr("xl/worksheets/sheet2.xml", aba([cabecalho, *(LINHAS if linhas is None else linhas)]))
        if textos:
            z.writestr("xl/sharedStrings.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<sst>' + "".join(f"<si><t>{escape(x)}</t></si>" for x in lista) + "</sst>")
    return b.getvalue()


class Anvisa:
    """with Anvisa as a: a.pagina é o endereço da página de mentira. a.versao, a.arquivo, a.robots e a.codigo mudam o que ela responde; a.pedidos."""

    def __init__(self, porta=0):
        self.versao, self.arquivo, self.robots, self.codigo, self.pedidos, self.sem_link = "20261224_112947124", planilha(), "User-agent: *\nAllow: /\n", 200, [], False
        eu = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                eu.pedidos.append(self.path)
                if self.path == "/robots.txt":
                    return self.manda(200, eu.robots.encode(), "text/plain")
                if self.path == "/cmed/precos":
                    velho = "/cmed/precos/arquivos/lista_pmc_20260110_101010101.xlsx/@@download/file"
                    return self.manda(eu.codigo, ("<html><body>" + ("" if eu.sem_link else f'<a href="{velho}">PMC - xls</a><a href="/cmed/precos/arquivos/lista_pmc_{eu.versao}.xlsx/@@download/file">PMC - xls</a>'
                                                  '<a href="https://outro.exemplo/lista_pmc_20991231_000000000.xlsx">xls</a>') + "</body></html>").encode(), "text/html")
                return self.manda(200, eu.arquivo, "application/octet-stream") if eu.versao in self.path else self.manda(404, b"", "text/plain")

            def manda(self, cod, dado, tipo):
                self.send_response(cod)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(dado)))
                self.end_headers()
                self.wfile.write(dado)

            def log_message(self, *a):
                pass
        self.srv = ThreadingHTTPServer(("127.0.0.1", porta), H)
        self.pagina = f"http://127.0.0.1:{self.srv.server_port}/cmed/precos"

    def __enter__(self):
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()


if __name__ == "__main__":  # python fake_cmed.py arquivo: a planilha de mentira num arquivo
    with open(sys.argv[1], "wb") as f:
        f.write(planilha())

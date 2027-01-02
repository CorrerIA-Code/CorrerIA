"""O robô das tabelas (tools/tables/robot), com páginas, PDFs e um GitHub de mentira: a lista da Farmácia Popular só entra conferida, a vigia abre uma issue por
mudança, e o que vem da internet nunca vira comando."""
import contextlib
import datetime
import http.client
import http.server
import io
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile
import threading
import unittest
import unittest.mock as mock
import urllib.error
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROBOT, TABLES = os.path.join(ROOT, "tools", "tables", "robot"), os.path.join(ROOT, "shared", "tables")
sys.path[:0] = [ROBOT, os.path.dirname(ROBOT)]
import airports  # noqa: E402
import deliver  # noqa: E402
import fetch  # noqa: E402
import issues  # noqa: E402
import open_sources  # noqa: E402
import popular_pharmacy as pharmacy  # noqa: E402
import update  # noqa: E402
import watch  # noqa: E402

FOOTER = "C:\\Casa\\Lista - EAN Novembro - 2026 Atualizada em 13/11/2026\n"
TEXT = ("Página 1 de 2\nPRODUTO INDICAÇÃO\nCÓDIGO DE\nBARRAS\nLOSARTANA POTÁSSICA 50MG HIPERTENSÃO 7891317425869\n"
        "DAPAGLIFLOZINA 10 MG\nDIABETES MELLITUS + DOENÇA\nCARDIOVASCULAR\n7896004778846\nLista de Medicamentos\n" + FOOTER + "\f"
        "Página 2 de 2\nINSULINA HUMANA 100UI/ML DIABETES 7896382700583\nLOSARTANA POTÁSSICA 50MG HIPERTENSÃO 5000456095373\n" + FOOTER)
with open(os.path.join(TABLES, "service-addresses.json"), encoding="utf-8") as _f:
    ADDRESSES = json.load(_f)["data"]
with open(os.path.join(TABLES, "api-versions.json"), encoding="utf-8") as _f:
    VERSIONS = json.load(_f)["data"]
START, YEARS = pharmacy.START, pharmacy.START + "/codigos-de-barras"


def ean(n):
    code = f"789{n:09d}"
    return next(code + str(d) for d in range(10) if pharmacy.is_ean(code + str(d)))


def catalog(count=30, month="2026-10", day="2026-10-16", codes=3, first=0):
    """Uma lista inventada: count remédios, cada um com codes códigos."""
    return {"mes": month, "atualizada": day, "remedios": [{"nome": f"Remédio {i:03d} 50 mg", "para": "asma", "codigos": [ean(i * 10 + c) for c in range(codes)]} for i in range(first, first + count)]}


def as_text(data):
    year, month, day = data["atualizada"].split("-")
    return "".join(f"{r['nome'].upper()} ASMA {c}\n" for r in data["remedios"] for c in r["codigos"]) + f"Atualizada em {day}/{month}/{year}\n"


def pages(**extra):
    """As páginas do programa: {endereço: os links dela}."""
    site = {START: ["/saude/pt-br/composicao/sectics/farmacia-popular/codigos-de-barras", f"{START}/publicacoes", "https://outro.exemplo.org/farmacia-popular/codigos-de-barras"],
            YEARS: [f"{YEARS}/2025", f"{YEARS}/2026"],
            f"{YEARS}/2025": [f"{YEARS}/2025/lista-de-medicamentos-pfpb-ean-outubro-2025.pdf/view"],
            f"{YEARS}/2026": [f"{YEARS}/2026/lista-de-medicamentos-ean-{m}-2026.pdf/view" for m in ("marco", "outubro", "junho")] + [f"{YEARS}/2026/lista-de-fraldas-geriatricas-ean-novembro-2026.pdf/view"],
            f"{START}/publicacoes": []}
    site.update({START + k: v for k, v in extra.get("more", {}).items()})
    asked = []

    def get(url):
        asked.append(url)
        if site.get(url) is None:
            raise fetch.FetchError("o site respondeu 404")
        return "".join(f'<a href="{x}">x</a>' for x in site[url])
    get.asked = asked
    return get


class ReadTest(unittest.TestCase):
    def test_a_tabela_do_pdf(self):
        data, wrong = pharmacy.read_list(TEXT)
        self.assertEqual((data["mes"], data["atualizada"], wrong), ("2026-11", "2026-11-13", ["5000456095373"]))
        self.assertEqual(data["remedios"], [
            {"nome": "Dapagliflozina 10 mg", "para": "diabetes mellitus com doença cardiovascular", "codigos": ["7896004778846"]},
            {"nome": "Insulina humana 100 UI/ml", "para": "diabetes", "codigos": ["7896382700583"]},
            {"nome": "Losartana potássica 50 mg", "para": "hipertensão", "codigos": ["7891317425869"]}])

    def test_os_jeitos_que_o_ministerio_ja_escreveu(self):
        data, _ = pharmacy.read_list("DAPAGLIFLOZINA 10 MG DIABETES MELLITUS + DOENÇA 7896004778846\nBECLOMETASONA 0,05 MG RINIITE 7891317425869\nhttps://exemplo Atualizada em 18/06/2026\n")
        self.assertEqual((data["mes"], [r["para"] for r in data["remedios"]]), ("2026-06", ["rinite", "diabetes mellitus com doença cardiovascular"]))

    def test_o_que_nao_entende_nao_entra(self):
        for bad, why in ((TEXT.replace("Atualizada", "Feita"), "o dia"), (TEXT.replace("50MG HIPERTENSÃO", "50MG GRIPE"), "indicação"), (TEXT.replace("50MG HIPERTENSÃO", "50MG ANEMIA"), "indicação"),
                         (TEXT.replace("7896382700583", "789638"), "sem código"), (TEXT.replace("7896382700583", "7891317425869"), "repetido"),
                         (TEXT.replace("7896382700583", "78963827005834"), "Nem todos"), (FOOTER, "Nem todos"), ("INSULINA DIABETES REGULAR DIABETES 7896382700583\n" + FOOTER, "Duas linhas")):
            with self.subTest(why), self.assertRaisesRegex(pharmacy.WrongList, why):
                pharmacy.read_list(bad)

    def test_a_tabela_de_hoje_se_escreve_igual(self):
        path = os.path.join(ROOT, "shared", "tables", "popular-pharmacy.json")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        table = json.loads(text)
        self.assertEqual(pharmacy.dump(table), text)
        self.assertTrue(all(pharmacy.is_ean(c) for c in pharmacy.codes_of(table["data"])))
        self.assertLessEqual({r["para"] for r in table["data"]["remedios"]}, set(pharmacy.INDICATIONS.values()))


class FindTest(unittest.TestCase):
    def test_o_pdf_mais_novo(self):
        get = pages()
        self.assertEqual(pharmacy.find_newest(get), (f"{YEARS}/2026/lista-de-medicamentos-ean-outubro-2026.pdf", (2026, 10)))
        self.assertTrue(all(u.startswith(START) for u in get.asked), "nenhuma página de outro site")
        self.assertNotIn(f"{YEARS}/2025", get.asked)

    def test_em_janeiro_a_pasta_nova_esta_vazia(self):
        get = pages(more={"/codigos-de-barras": [f"{YEARS}/2026", f"{YEARS}/2027"], "/codigos-de-barras/2027": []})
        self.assertEqual(pharmacy.find_newest(get)[1], (2026, 10))

    def test_a_pagina_que_mudou_de_lugar(self):
        get = pages(more={"": [f"{START}/publicacoes", f"{START}/lista-nova"], "/lista-nova": [f"{START}/arquivos/medicamentos-ean-dezembro-de-2026-1.pdf"]})
        self.assertEqual(pharmacy.find_newest(get), (f"{START}/arquivos/medicamentos-ean-dezembro-de-2026-1.pdf", (2026, 12)))
        with self.assertRaisesRegex(pharmacy.WrongList, "Não achei"):
            pharmacy.find_newest(pages(more={"": []}))
        with self.assertRaises(fetch.FetchError):
            pharmacy.find_newest(pages(more={"": None}))


class ChangeTest(unittest.TestCase):
    OLD = {"name": "popular-pharmacy", "updated": "2026-10-16", "source": START, "about": "Exemplo", "data": catalog()}

    def run_with(self, text):
        return pharmacy.update(self.OLD, "2026-12-30", pages(more={"/codigos-de-barras/2026": [f"{YEARS}/2026/lista-de-medicamentos-ean-dezembro-2026.pdf"]}), lambda url: text)

    def test_a_igual_nao_muda_nada(self):
        table, said, url = pharmacy.update(self.OLD, "2026-12-30", pages(), lambda url: as_text(self.OLD["data"]))
        self.assertIsNone(table)
        self.assertIn("30 remédios, 90 códigos (0 novos, 0 saíram)", said)
        self.assertTrue(url.endswith("outubro-2026.pdf"))

    def test_a_nova_entra_com_o_dia_de_hoje(self):
        new = catalog(33, "2026-12", "2026-12-10", first=2)
        table, said, _ = self.run_with(as_text(new))
        self.assertEqual(table, {**self.OLD, "updated": "2026-12-30", "data": new})
        self.assertIn("(15 novos, 6 saíram)", said)
        self.assertEqual(json.loads(pharmacy.dump(table)), table)

    def test_a_fralda_e_o_absorvente_ficam(self):
        """A regra deles não vem do PDF: a lista nova não a leva embora."""
        others = [{"id": "fralda", "nome": "Fralda geriátrica", "quem": "quem precisa", "levar": ["CPF."], "pagina": START}]
        old = {**self.OLD, "data": {**self.OLD["data"], "outros": others}}
        self.assertIsNone(pharmacy.update(old, "2026-12-30", pages(), lambda url: as_text(self.OLD["data"]))[0])
        table = pharmacy.update(old, "2026-12-30", pages(more={"/codigos-de-barras/2026": [f"{YEARS}/2026/lista-de-medicamentos-ean-dezembro-2026.pdf"]}), lambda url: as_text(catalog(33, "2026-12", "2026-12-10", first=2)))[0]
        self.assertEqual(table["data"]["outros"], others)
        self.assertEqual(json.loads(pharmacy.dump(table)), table)

    def test_o_bom_senso(self):
        for new, why in ((catalog(30, "2026-11", "2026-11-10"), "O arquivo diz 12/2026"), (catalog(20, "2026-12", "2026-12-10"), "Só 20"), (catalog(45, "2026-12", "2026-12-10"), "entram 45"),
                         (catalog(30, "2026-12", "2026-12-10", first=11), "saem 33"), (catalog(30, "2026-12", "2026-12-10", codes=1), "saem 60")):
            with self.subTest(why), self.assertRaisesRegex(pharmacy.WrongList, why) as raised:
                self.run_with(as_text(new))
            self.assertTrue(raised.exception.url.endswith(".pdf"))
        wrong = "".join(f"REMÉDIO {i:03d} 50 MG ASMA 789000000{i:03d}{(int(ean(i)[12]) + 1) % 10}\n" for i in range(500, 510))
        with self.assertRaisesRegex(pharmacy.WrongList, "10 códigos com o dígito errado"):
            self.run_with(wrong + as_text(catalog(30, "2026-12", "2026-12-10")))
        with self.assertRaisesRegex(pharmacy.WrongList, "mais velha que a nossa"):
            pharmacy.check_change(catalog(30, "2026-06", "2026-06-18"), [], self.OLD["data"], (2026, 6))


class FetchTest(unittest.TestCase):
    def setUp(self):
        self.reply, self.asked, self.robots = (200, b"ola", {}), [], b""
        test = self

        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/robots.txt":
                    code, body, headers = (200, test.robots, {}) if test.robots else (404, b"", {})
                else:
                    test.asked.append((self.path, self.headers["User-Agent"]))
                    code, body, headers = test.reply(len(test.asked)) if callable(test.reply) else test.reply
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                with contextlib.suppress(OSError):
                    self.wfile.write(body)

            def log_message(self, *a):
                pass
        site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        self.url = f"http://127.0.0.1:{site.server_address[1]}/"
        for name, value in (("HOSTS", {"127.0.0.1", "127.0.0.2"}), ("SCHEMES", {"http"}), ("RETRY_WAIT", (0, 0)), ("LOST", {}), ("RULES", {})):
            patch = mock.patch.object(fetch, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_baixa_e_diz_quem_e(self):
        self.assertEqual(fetch.page(self.url), "ola")
        self.assertIn("CorrerIA-tables", self.asked[0][1])

    def test_so_os_sites_da_lista(self):
        for url in ("https://outro.exemplo.org/", "http://127.0.0.1@outro.exemplo.org/", "file:///etc/passwd", "ftp://127.0.0.1/"):
            with self.subTest(url), self.assertRaisesRegex(fetch.FetchError, "não está na lista"):
                fetch.download(url)
        self.reply = (302, b"", {"Location": "http://localhost:1/"})
        with self.assertRaisesRegex(fetch.FetchError, "outro site"):
            fetch.download(self.url)

    def test_a_site_that_starts_to_refuse_robots_is_not_read_anymore(self):
        self.robots = b"User-agent: *\nDisallow: /br\n"
        self.assertEqual(fetch.page(self.url), "ola")
        with self.assertRaisesRegex(fetch.FetchError, "robots.txt"):
            fetch.page(self.url + "br/streaming")
        self.assertEqual([path for path, _ in self.asked], ["/"], "a página proibida nem é pedida")
        fetch.RULES.clear()
        with mock.patch.object(fetch, "FOR_PROGRAMS", {"127.0.0.1"}):
            self.assertEqual(fetch.page(self.url + "br/api"), "ola", "a API que o dono oferece para programas")
        for answer in (b"<html>Desculpe</html>", b"User-agent: Outro\nDisallow: /\n"):
            fetch.RULES.clear()
            self.robots = answer
            self.assertEqual(fetch.page(self.url + "br/streaming"), "ola")

    def test_os_limites_e_as_tentativas(self):
        self.reply = (200, b"x" * 200_000, {})
        with self.assertRaisesRegex(fetch.FetchError, "grande demais"):
            fetch.download(self.url, 100_000)
        with mock.patch.object(fetch, "TOTAL_TIME", -1), self.assertRaisesRegex(fetch.FetchError, "demorou"):
            fetch.download(self.url)
        self.asked.clear()
        self.reply = lambda n: (503, b"", {}) if n < 3 else (200, b"voltou", {})
        self.assertEqual(fetch.download(self.url), b"voltou")
        self.asked.clear()
        self.reply = (404, b"", {})
        with self.assertRaisesRegex(fetch.FetchError, "404"):
            fetch.download(self.url)
        self.assertEqual(len(self.asked), 1, "o que não existe não se pede de novo")

    def test_a_pagina_que_veio_pela_metade_nao_entra(self):
        half = (200, b"o comeco", {"Content-Length": "5000"})
        self.reply = lambda n: half if n < 3 else (200, b"inteira", {"Content-Length": "7"})
        self.assertEqual(fetch.download(self.url), b"inteira", "a conexão que caiu no meio é tentada de novo")
        self.reply = half
        with self.assertRaisesRegex(fetch.FetchError, "IncompleteRead"):
            fetch.download(self.url)
        self.assertEqual(fetch.download(self.url, 4, only_start=True), b"o co", "quem só quer o começo já tem o que pediu")
        with mock.patch.object(fetch, "_read", side_effect=http.client.IncompleteRead(b"")), self.assertRaises(fetch.FetchError):
            fetch.download(self.url)

    def test_um_site_fora_do_ar_nao_segura_os_outros(self):
        self.reply = (503, b"", {})
        with mock.patch.object(fetch, "SITE_TIME", 0), self.assertRaisesRegex(fetch.FetchError, "503"):
            fetch.download(self.url)
        self.assertEqual(len(self.asked), 1, "gastou o tempo dele: uma tentativa só")
        fetch.LOST["127.0.0.1"] = fetch.SITE_TIME
        fetch.RULES |= {"127.0.0.1": None, "127.0.0.2": None}
        with mock.patch.object(fetch, "_read", side_effect=TimeoutError) as read:
            for url in (self.url, "http://127.0.0.2/"):
                with self.assertRaisesRegex(fetch.FetchError, "TimeoutError"):
                    fetch.download(url)
        self.assertEqual([c.args[2:] for c in read.call_args_list], [(fetch.SHORT_TIMEOUT, fetch.SHORT_TOTAL)] + [(fetch.TIMEOUT, fetch.TOTAL_TIME)] * 3, "o outro site tem as 3 dele")
        self.reply = (200, b"voltou", {})
        self.assertEqual(fetch.download(self.url), b"voltou", "a página que responde entra, mesmo no fim do tempo")
        self.assertLess(fetch.LOST["127.0.0.1"], fetch.SITE_TIME + 1, "a demora de quem respondeu não conta")

    def test_o_texto_de_um_elemento(self):
        page = '<div>fora<div id="content-core"><p>um<br>dois<script>x()</script><b>três</p><img src=a></div>depois</div>'
        self.assertEqual(fetch.element_text(page, "content-core").split(), ["um", "dois", "três"])
        with self.assertRaisesRegex(fetch.WrongPage, "mudou de forma"):
            fetch.element_text(page, "outro")

    def test_o_que_nao_e_pdf(self):
        with self.assertRaisesRegex(fetch.FetchError, "não é um PDF"):
            fetch.pdf_text(b"<html>", True)

    @unittest.skipUnless(shutil.which("pdftotext"), "sem o pdftotext")
    def test_o_pdf(self):
        stream = b"BT /F1 12 Tf 72 700 Td (Texto de exemplo) Tj ET"
        body = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
                b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 5 0 R>>>>/Contents 4 0 R>>endobj\n"
                b"4 0 obj<</Length " + str(len(stream)).encode() + b">>stream\n" + stream + b"\nendstream endobj\n5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n")
        self.assertIn("Texto de exemplo", fetch.pdf_text(body, True))
        with mock.patch.object(fetch, "TEXT_BYTES", 4), self.assertRaisesRegex(fetch.FetchError, "não consegui ler"):
            fetch.pdf_text(body, True)
        with self.assertRaisesRegex(fetch.FetchError, "não consegui ler"):
            fetch.pdf_text(b"%PDF-1.4\nnada", False)


def sheet(columns):
    texts = ["LISTA DE PREÇOS", "SUBSTÂNCIA", *columns]
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{t}</t></si>" for t in texts) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", '<sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row></sheetData>')
        z.writestr("xl/worksheets/sheet2.xml", '<sheetData><row r="1">' + "".join(f'<c r="A{i}" s="1" t="s"><v>{i}</v></c>' for i in range(1, len(texts))) + "</row></sheetData>")
    return data.getvalue()


class WatchBase(unittest.TestCase):
    SOURCES = {"vaccines": "https://www.gov.br/vacinas-2026.pdf", "service-limits": "https://developers.google.com/limites", "google-limits": "https://developers.google.com/maps/billing-and-pricing/pricing", "giveaway-stores": "https://www.gamerpower.com/api-read", "service-errors": "https://learn.microsoft.com/codigos", "known-networks": "https://platform.claude.com/enderecos", "investment-tax": "https://exemplo.gov.br/lei", "income-tax": watch.RECIPE + "/2026", "health-plan": "https://www.gov.br/ans/reembolso", "card-iof": "https://www2.camara.leg.br/decreto", "savings-rule": "https://www2.camara.leg.br/lei", "age-ratings": "https://www.gov.br/mj/legislacao", "robot-walls": "https://developers.cloudflare.com/x/", "speech-privacy": "https://ai.google.dev/gemini-api/terms", "medicine-icms": watch.CMED, "domestic-worker": "https://www.gov.br/esocial/noticia", "peak-hours": "https://www.gov.br/aneel",
               "allergens": "https://www.gov.br/anvisa/rotulagem", "consumer-law": "https://www2.camara.leg.br/consumidor", "receipt-portals": "https://nfce.encat.org/consulta/",
               "push-services": "https://chromium.googlesource.com/x", "service-addresses": "https://github.com/CorrerIA-Code/.github/x", "api-versions": "https://github.com/CorrerIA-Code/.github/y"}
    ANEEL = "https://www.gov.br/aneel/pt-br/centrais-de-conteudos/relatorios-e-indicadores/tarifas-e-informacoes-economico-financeiras"
    ENCAT = "https://nfce.encat.org/desenvolvedor/qrcode/"
    QUESTIONS = "Sumário\n17. Como foi definida a lista dos principais alimentos alergênicos? ... 19\n18. Como faço ... 20\n\f17. Como foi definida a lista dos principais alimentos\nalergênicos?\nSão estes: leite, ovo.\n\f18. Como faço para pedir\n"
    MANUAL = "https://www.gov.br/esocial/pt-br/empregador-domestico/manual-do-empregador-domestico"

    def setUp(self):
        columns = [f"PMC {r} %" for r in ("0", "12", "17", "17,5", "20,5")] + ["PMC 17 %  ALC", "PF 18 %"]
        self.site = {watch.CMED: b'<a href="/anvisa/x/lista_pmc_20261224_112947124.xlsx/@@download/file">', "https://www.gov.br/anvisa/x/lista_pmc_20261224_112947124.xlsx/@@download/file": sheet(columns),
                     START: "<p>Ter idade igual ou superior a 60 (sessenta) anos ou ser pessoa com deficiência.</p><p>Apresentar prescrição, laudo ou atestado médico que indique a necessidade do uso de fralda geriátrica.</p>".encode(),
                     "https://www.gov.br/saude/pt-br/composicao/saps/dignidade-menstrual": "<p>Pessoas entre 10 e 49 anos. A autorização sai no aplicativo Meu SUS Digital.</p>".encode(),
                     "https://www.gov.br/saude/pt-br/vacinacao/publicacoes": '<a href="/saude/instrucao-normativa-do-calendario-2026.pdf/view"><a href="/saude/outra">'.encode(),
                     next(url for name, _, _, url, _ in watch.PAGES if name == "allergens-list"): b"%PDF alergias",
                     self.ENCAT: "<table><tr><th>Estado</th><th>Endereço</th></tr><tr><td>Acre</td><td><a>nota.ac.gov.br</a></td></tr></table><table><tr><td>teste</td></tr></table>".encode(),
                     watch.RECIPE: f'<a href="{watch.RECIPE}/2026">'.encode(),
                     watch.RECIPE + "/2026": '<i>Rendimentos de Capital</i><div id="content-core"><p>Dedução anual por dependente: R$ 2.275,08</p><p>Limite anual de despesa com instrução: R$ 3.561,50</p><h2>Tabela de Redução Anual</h2><h2>Rendimentos de Capital</h2><p>22,5% até 180 dias.</p><p>15,0% depois.</p><h2>Participação nos Lucros</h2></div>'.encode(),
                     "https://brasilindicadores.com.br/icms/": ("<table><tr><th>UF</th></tr>" + "".join(f"<tr><td>{s}</td><td>18%</td></tr>" for s in watch.STATES) + "</table>").encode(),
                     self.ANEEL: '<a href="https://outro/"><b>Bandeiras</b></a> <a class="x" href="https://app.powerbi.com/view?r=abc&amp;p=1"><span>Postos Tarifários</span> das Distribuidoras</a>'.encode(),
                     self.SOURCES["health-plan"]: "<main><p>A operadora deverá concluir a análise e efetuar o pagamento do reembolso no prazo máximo de 30 dias, contados da data da solicitação de reembolso pelo beneficiário.</p></main>".encode(),
                     self.SOURCES["speech-privacy"]: ("<p>When you use Unpaid Services, Google uses the content you submit to improve its products, consistent with our <a>Policy</a>. To help, human reviewers may read your input. "
                                                      "When you use Paid Services, Google doesn't use your prompts to improve our products.</p>").encode(),
                     self.SOURCES["service-limits"]: ("<td>CreateSource</td><td>20 requests per minute (RPM) per user</td><p>Maximum inline text_content payload size 1,000,000 bytes (1 MB)</p>"
                                                      "<p>Maximum uploaded file size (<code>UploadSource</code>) 200 MiB (209,715,200 bytes)</p>").encode(),
                     "https://developers.google.com/maps/documentation/places/web-service/text-search?hl=en": b"<p>If pageSize is greater than 20, the API returns at most <code>20</code> results on each page.</p><p>Text Search (New) returns a maximum of 60 results across all pages, although</p>",
                     "https://developers.google.com/maps/documentation/places/web-service/nearby-search?hl=en": b"<p>Must be between 1 and 20 (default) inclusive.</p>",
                     "https://developers.google.com/maps/documentation/routes/usage-and-billing?hl=en": b"<li>Maximum allowed number of intermediate waypoints per <code>ComputeRoutes</code> request is 25.</li><li>Maximum allowed total number of elements per <code>ComputeRouteMatrix</code> request otherwise is 625.</li>",
                     "https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/components/recorder/db_schema.py": b"MAX_STATE_ATTRS_BYTES = 16384\nMAX_EVENT_DATA_BYTES = 32768",
                     self.SOURCES["giveaway-stores"]: b"<h2>Platforms Available</h2> PC (pc) Steam (steam) Epic Games Store (epic-games-store) itch.io (itchio) Loja da Lua (loja-da-lua) <h2>Giveaway Types</h2>",
                     "https://brave.com/search/api/": b"<p>Capacity</p> <b>50 queries per second</b><p>Capacity 2 queries per second</p>",
                     "https://docs.tavily.com/documentation/api-reference/endpoint/search.md": b"A list of domains to include. Maximum 300 domains. To exclude: Maximum 150 domains.",
                     "https://developers.openai.com/api/docs/guides/tools-web-search.md": b"Use up to 100 `allowed_domains` or up to 100 `blocked_domains`.",
                     "https://docs.tavily.com/documentation/api-reference/endpoint/usage.md": b"key: usage: limit: plan_usage: plan_limit: plan_usage:",
                     "https://serpapi.com/mercado-libre-search-api": b'<pre>"options": [ { "name": "Novo",\n "value": "ITEM_CONDITION:1" }, { "name": "Usado", "value": "ITEM_CONDITION:2" }, { "name": "Marca", "value": "BRAND:3" }]</pre>',
                     "https://claude.com/docs/connectors/building/authentication.md": b"register exactly this: https://claude.ai/api/mcp/auth_callback. Again, `https://claude.ai/api/mcp/auth_callback`",
                     "https://core.telegram.org/bots/api": b"<td>Text of the message to be sent, 1-4096 characters after entities parsing</td><p>For the moment, bots can download files of up to 20MB in size.</p>",
                     self.SOURCES["service-errors"]: "".join(f"<tr><td>{code}</td><td>O que este código do exemplo quer dizer.</td></tr>" for code in ("AADSTS50194", "AADSTS650059", "AADSTS700016", "AADSTS7000218")).encode(),
                     "https://developers.google.com/workspace/drive/api/guides/handle-errors": b"<code>rateLimitExceeded</code> <code>storageQuotaExceeded</code> <code>rateLimitExceeded</code>",
                     self.SOURCES["known-networks"]: ("<p>Outbound IP addresses : leia. Inbound IP addresses: 160.79.200.0/23</p><h2>Outbound IP addresses</h2><p>IPv4</p><code>160.79.104.0/21</code><code>153.61.208.0/20</code>"
                                                      "<h3>Which traffic uses which range</h3><code>153.61.216.0/21</code>").encode(),
                     "https://www.cloudflare.com/ips-v4": b"173.245.48.0/20\n103.21.244.0/22\n", "https://www.cloudflare.com/ips-v6": b"2400:cb00::/32\n2a06:98c0::/29\n",
                     self.SOURCES["robot-walls"]: b"<p>The page will have the <code>cf-mitigated</code> header present and set to <code>challenge</code>. For the cf-mitigated header, challenge is the only valid value.</p>",
                     **{next(url for name, _, _, url, _ in watch.PAGES if name == page): text for page, text in (
                         ("calendar-errors", b'"reason": "rateLimitExceeded" "reason": "quotaExceeded"'),
                         ("peak-length", "<li>Horário (posto) de ponta: período diário de 3h consecutivas, com exceção</li>".encode()),
                         ("safe-browsing-credit", b'<p>with a link to the <a href="/safe-browsing/v4/advisory">Safe Browsing Advisory</a>.</p>'),
                         ("push-chrome", b'const char kEndpoint[] = "https://fcm.googleapis.com/fcm/send/"; const char kWeb[] = "https://fcm.googleapis.com/wp/";'), ("push-firefox", b'pref("dom.push.serverURL", "wss://push.services.mozilla.com/");'),
                         ("map-servers", b"<code>https://mapa.exemplo.org/api/interpreter</code> <code>https://outro.exemplo.org/api/interpreter</code> https://mapa.exemplo.org/api/interpreter"),
                         ("map-terms", ("<h2>Darf ich den Dienst kommerziell nutzen?</h2><p>Ja. Mehr.</p><h2>Brauche ich einen API-Schlüssel?</h2><p>Nein. Ein User-Agent ist gern gesehen.</p><h2>Was gilt als faire Nutzung?</h2>"
                                        "<p>Klein.</p><h2>Daten</h2><h3>Welcher Endpunkt?</h3><h3>Welche Limits gibt es?</h3><p>bis zu 4</p><p>Dein Kontingent</p>").encode()),
                         ("map-terms-spare", b"<h2>4. User Obligations</h2><p>Be Kind.</p><h2>7. Reliability</h2>"),
                         ("open-facts-api", b"| **v3** (latest: **v3.6**) | Current | see |\n| **v2** | Deprecated | x |\n- 15 req/min/IP address for all read product queries (`GET`)\n- 10 req/min/IP address for all search queries"),
                         ("open-facts-changes", "### 2026-11 — Product version 1004 — API version 3.6 (no change)\n\nx\n\n### 2026-02 — API version 3.5".encode()), ("si5-api", b'{"title": "SI5 Global API",\n "version": "1.0.0", "d": "Free plan: 30 lookups per day with a free token. X"}'),
                         ("parcel-couriers", b'<pre>{ "id": "correios", "name": "Correios", "required_headers": [] }, { "id": "jtexpress", "name": "J&amp;T Express", "required_headers": ["X-Tracking-Document"] }</pre>'),
                         ("parcel-api", "<p>Todos ficam sob o prefixo de versão <code>/v1</code> .</p><p>No plano, o primeiro item é a atribuição ao site. Não esconda. A conta pode perder as chaves de API.</p>".encode()),
                         ("parcel-errors", b"<td>401</td><td>invalid_api_key</td><td>403</td><td>account_suspended</td>"), ("parcel-plans", "| Plano | Preço/mês | Requisições/mês | Limite |\n| Básico | R$ 0 | 500 | Não informado |".encode()),
                         ("claude-version", b"anthropic-version: 2023-06-01"), ("claude-web-search", b"web_search_20260209"), ("claude-tool-search", b"tool_search_tool_bm25_20251119"), ("claude-fallback", b"betas=[\"server-side-fallback-2026-07-01\"]"),
                         ("brapi-plan", "<p>Gratuito</p> · <p>R$ 0 /mês</p> <p>para testar, 1 ativo por requisição</p> · <p>15 mil por mês</p> ·".encode()), ("pluggy-news", "<b>v 2026.12</b> Publicado 1 de dezembro de 2026".encode()),
                         ("push-mozilla", b"POST https://updates.push.services.mozilla.com/wpush/v1/..."), ("push-windows", b'<DNS FQDN="*.notify.windows.com"/>'.replace(b"<", b"&lt;")), ("push-safari", b'{"code":"https:\\/\\/*.push.apple.com"}'))},
                     self.SOURCES["age-ratings"]: "<p>Atualizado em 19/01/2026</p><b>Portaria MJSP nº 1.048, de 2025</b>: baixar <b>Portaria MJ nº 502 de 2021</b> e a Portaria MJ nº 502 de 2021".encode(),
                     self.SOURCES["savings-rule"]: "<p>II - como remuneração adicional, por juros de:</p><p>a) 1% ao mês; ou</p><p>b) metade da Selic, nos demais casos. Outro artigo.</p>".encode(),
                     self.SOURCES["card-iof"]: ("<p>V - cartão emitido no exterior: zero;</p><p>VII - nas operações de câmbio destinadas a compras no exterior, observado o disposto no inciso VIII: 3,5% (três e meio); <i>(redação dada "
                                                "pelo Decreto nº 1)</i></p><p>VIII - nas operações da União: zero;</p>").encode(),
                     self.MANUAL: "<p>aquele que presta serviços de forma contínua, por mais de 2 (dois) dias por semana.</p><p>O DAE emitido dentro do prazo normal virá com a data <b>(até dia 20 do mês seguinte, antecipado no caso de dia não útil)</b>.</p>".encode(),
                     self.SOURCES["consumer-law"]: ("<style>p{}</style>" + "".join(f"<p>Art. {n}. O prazo de {n} dias é o do exemplo inventado para este teste.</p>" for n in range(25, 52))).encode(),
                     self.SOURCES["vaccines"]: b"%PDF"}
        self.pdf = "Instrução de 2026\nA dose aos 2 meses.\n   1\f2\nOutra dose aos 4 meses.\nImpresso em 29/12/2026 10:22\n"
        patch = mock.patch.object(fetch, "pdf_text", lambda data, layout: self.QUESTIONS if b"alergias" in data else self.pdf)
        patch.start()
        self.addCleanup(patch.stop)

    def get(self, url, limit=0):
        if url not in self.site:
            raise fetch.FetchError("o site respondeu 404")
        return self.site[url]


class WatchTest(WatchBase):
    def read(self):
        return watch.read_all(self.SOURCES, get=self.get)

    def test_o_que_cada_pagina_diz(self):
        texts, failed, wrong = self.read()
        self.assertEqual((failed, wrong), ({}, {}))
        self.assertEqual(texts["vaccines-instruction"], "Instrução de 2026 A dose aos 2 meses.\nOutra dose aos 4 meses.", "sem o número da página nem o dia em que imprimiram")
        self.assertEqual(texts["vaccines-list"], "https://www.gov.br/saude/instrucao-normativa-do-calendario-2026.pdf")
        self.assertEqual(texts["tax-investments"], "Rendimentos de Capital 22,5% até 180 dias.\n15,0% depois.")
        self.assertEqual(texts["tax-education"].strip(), "Dedução anual por dependente: R$ 2.275,08 Limite anual de despesa com instrução: R$ 3.561,50".replace(": ", ":\n"))
        self.assertEqual(texts["icms-columns"].split("\n"), ["PMC 0%", "PMC 12%", "PMC 17%", "PMC 17,5%", "PMC 20,5%"])
        self.assertEqual(len(texts["icms-states"].split("\n")), 27)
        self.assertEqual(texts["health-plan"], "efetuar o pagamento do reembolso no prazo máximo de 30 dias, contados da data da solicitação de reembolso pelo beneficiário")
        self.assertEqual([len(texts[name].split("\n")) for name in ("notebook-limits", "telegram-limits", "microsoft-errors", "google-errors")], [3, 2, 4, 2])
        self.assertIn("1-4096 characters", texts["telegram-limits"])
        self.assertEqual(texts["mercado-livre-condition"], '"name": "Novo", "value": "ITEM_CONDITION:1"\n"name": "Usado", "value": "ITEM_CONDITION:2"')
        self.assertEqual(texts["map-servers"], "https://mapa.exemplo.org/api/interpreter\nhttps://outro.exemplo.org/api/interpreter", "cada servidor uma vez: um novo na wiki vira issue")
        self.assertEqual([len(texts[name].split("\n")) for name in ("map-terms", "map-terms-spare")], [4, 1])
        self.assertEqual(texts["open-facts-api"], "| **v3** (latest: **v3.6**) | Current |\n| **v2** | Deprecated |\n15 req/min/IP address for all read product queries")
        self.assertEqual(texts["open-facts-changes"], "### 2026-11 — Product version 1004 — API version 3.6\n### 2026-02 — API version 3.5")
        self.assertEqual(texts["si5-api"].split("\n")[1], "Free plan: 30 lookups per day with a free token.")
        self.assertEqual(texts["parcel-couriers"].split("\n")[1], '"id": "jtexpress", "name": "J&T Express", "required_headers": ["X-Tracking-Document"]')
        self.assertEqual((texts["parcel-errors"], texts["parcel-plans"]), ("401 invalid_api_key\n403 account_suspended", "| Básico | R$ 0 | 500 | Não informado |"))
        self.assertTrue(texts["parcel-api"].startswith("prefixo de versão /v1\no primeiro item é a atribuição"), texts["parcel-api"])
        self.assertEqual(texts["tavily-usage"], "plan_usage\nplan_limit")
        self.assertEqual([texts[k] for k in ("google-places-page", "google-places-nearby", "google-routes-size", "brave-rate", "sensor-attributes")],
                         ["API returns at most 20 results on each page\nreturns a maximum of 60 results across all pages", "Must be between 1 and 20 (default) inclusive",
                          "intermediate waypoints per ComputeRoutes request is 25\nelements per ComputeRouteMatrix request otherwise is 625", "Capacity 50 queries per second", "MAX_STATE_ATTRS_BYTES = 16384"])
        self.assertEqual((texts["tavily-sites"], texts["openai-sites"]), ("Maximum 300 domains\nMaximum 150 domains", "up to 100 `allowed_domains\nup to 100 `blocked_domains"))
        self.assertEqual(texts["claude-callback"], "https://claude.ai/api/mcp/auth_callback")
        self.assertNotIn("AADSTS700016", texts["microsoft-errors"].split("\n")[0], "cada código só com a explicação dele")
        self.assertEqual((texts["claude-networks"], texts["cloudflare-ipv4"], texts["cloudflare-ipv6"]), ("160.79.104.0/21\n153.61.208.0/20", "173.245.48.0/20\n103.21.244.0/22", "2400:cb00::/32\n2a06:98c0::/29"))
        self.assertEqual(len(texts["gemini-terms"].split("\n")), 3, "o nível grátis, quem pode ler e o nível pago")
        self.assertEqual(texts["age-ratings"], "Portaria MJSP nº 1.048, de 2025\nPortaria MJ nº 502 de 2021")
        self.assertEqual(texts["savings-law"], "como remuneração adicional, por juros de: a) 1% ao mês; ou b) metade da Selic, nos demais casos")
        self.assertTrue(texts["card-iof"].endswith("3,5% (três e meio); (redação dada pelo Decreto nº 1)"), texts["card-iof"])
        self.assertEqual([x.split(". ")[1] for x in texts["consumer-law"].split("\n")], ["26", "49", "50"])
        self.assertEqual(texts["allergens-list"], "17.\nComo foi definida a lista dos principais alimentos alergênicos? São estes:\nleite, ovo.", "a pergunta, e não a linha do sumário")
        self.assertEqual(texts["receipt-portals-qr"], "Estado | Endereço\nAcre | nota.ac.gov.br", "sem a tabela de teste")
        self.assertEqual(texts["peak-hours"], "https://app.powerbi.com/view?r=abc&p=1")
        self.assertEqual(texts["pharmacy-diapers"], "idade igual ou superior a 60 (sessenta) anos ou ser pessoa com deficiência\nprescrição, laudo ou atestado médico que indique a necessidade do uso de fralda geriátrica")
        self.assertEqual(texts["pharmacy-pads"], "10 e 49 anos\nautorização sai no aplicativo Meu SUS Digital")
        self.assertEqual(texts["domestic-worker"], "O DAE emitido dentro do prazo normal virá com a data (até dia 20 do mês seguinte, antecipado no caso de dia não útil\npresta serviços de forma contínua, por mais de 2 (dois) dias por semana")

    def test_uma_pagina_ruim_nao_para_as_outras(self):
        del self.site[watch.RECIPE]
        self.site[self.MANUAL] = b"<p>outro manual</p>"
        self.site[self.ANEEL] = b'<a href="https://outro/">Outro painel</a>'
        self.site[watch.RECIPE + "/2026"] = b'<div id="content-core">outra coisa</div>'
        self.site["https://brasilindicadores.com.br/icms/"] = b"<tr><td>AC</td><td>19%</td></tr>"
        self.site["https://www.gov.br/saude/pt-br/vacinacao/publicacoes"] = b"<html>"
        self.site[watch.CMED] = self.site[self.ENCAT] = b"<html>"
        self.site[self.SOURCES["consumer-law"]] = b"<p>Art. 26. Revogado.</p><p>Art. 27."
        texts, failed, wrong = self.read()
        broken = {"tax-years", "tax-investments", "tax-education", "domestic-worker", "peak-hours", "icms-states", "icms-columns", "cmed-fields", "vaccines-list", "receipt-portals-qr", "consumer-law"}
        self.assertEqual((set(texts), failed, wrong["icms-states"]), ({name for name, *_ in watch.PAGES} - broken, {"tax-years": "o site respondeu 404"}, "achei 1 dos 27 estados"))
        self.assertIn("não achei «Art", wrong["consumer-law"])
        self.assertIn("não achei a planilha", wrong["icms-columns"])
        self.assertIn("não achei a tabela", wrong["receipt-portals-qr"])
        self.assertIn("não achei «Dedução anual", wrong["tax-education"])
        for data, why in ((b"nada", "não abriu"), (sheet(["PMC 17 %"]), "não achei as colunas"), (sheet([]), "não achei as colunas")):
            with self.subTest(why), self.assertRaisesRegex(fetch.WrongPage, why):
                watch.read_price_columns(watch.CMED, lambda url, data=data: data if url.endswith("file") else b'<a href="/lista_pmc_20261224_1.xlsx/@@download/file">')
        page = '<a href="/a/lista_pmvg_1.xlsx">PMVG</a><a href="/a/nova.xlsx/@@download/file">Preço Máximo ao Consumidor</a>'.encode()
        data = sheet(["SUBSTÂNCIA", "EAN 1", "PRODUTO", "TIPO DE PRODUTO (STATUS DO PRODUTO)", "OUTRA", *(f"PMC {r} %" for r in (0, 12, 17, 18, 20))])
        read = lambda reader: reader(watch.CMED, lambda url: data if url.endswith("/a/nova.xlsx/@@download/file") else page)  # noqa: E731
        self.assertEqual(read(watch.read_price_fields).split("\n"), ["SUBSTÂNCIA", "EAN 1", "PRODUTO", "TIPO DE PRODUTO"], "as que o EconomIA lê pelo nome")
        self.assertEqual(read(watch.read_price_columns).split("\n")[0], "PMC 0%", "o nome do arquivo mudou, e o link ainda diz o que é")
        with mock.patch.object(fetch, "pdf_text", side_effect=IndexError):
            self.assertIn("não entendi", self.read()[2]["vaccines-instruction"])

    def test_a_quebra_de_linha_nao_e_mudanca(self):
        self.assertEqual(watch.fingerprint("a b\nc"), watch.fingerprint("a  b c\n"))
        self.assertNotEqual(watch.fingerprint("aos 2 meses"), watch.fingerprint("aos 3 meses"))

    def test_a_diferenca_tem_limite(self):
        lines = watch.difference("", "\n".join(f"{i} " + "x" * 500 for i in range(100))).split("\n")
        self.assertEqual((len(lines), lines[-1]), (41, "… e mais 60 linhas"))
        self.assertLessEqual(max(map(len, lines)), 301)


class UpdateTest(WatchBase):
    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tables, self.out = os.path.join(folder.name, "tables"), os.path.join(folder.name, "out")
        for name, source in self.SOURCES.items():
            update.write(os.path.join(self.tables, f"{name}.json"), json.dumps({"name": name, "updated": "2026-12-01", "source": source, "data": VERSIONS if name == "api-versions" else ADDRESSES}))
        self.table = {"name": "popular-pharmacy", "updated": "2026-10-16", "source": START, "about": "Exemplo", "data": catalog()}
        update.write(os.path.join(self.tables, "popular-pharmacy.json"), pharmacy.dump(self.table))
        self.new = (None, "lista igual", "")

    def run_it(self, day=30, save=True):
        """Uma rodada inteira: (as issues, o que não leu, a frase do commit, o registro)."""
        today, log = f"2026-12-{day}", io.StringIO()
        with contextlib.redirect_stdout(log):
            def pick(table, day):
                if isinstance(self.new, Exception):
                    raise self.new
                return self.new
            found, failed, message = update.run_popular_pharmacy(self.tables, today, save, pick)
            more, unread = update.run_watch(self.tables, today, save, read_all=lambda sources, due: watch.read_all(sources, due, self.get))
        return found + more, failed + unread, message, log.getvalue()

    def files(self):
        return {os.path.relpath(os.path.join(d, n), self.tables).replace("\\", "/"): pathlib.Path(d, n).read_text(encoding="utf-8") for d, _, ns in os.walk(self.tables) for n in ns}

    def test_a_page_of_no_table_says_which_module_reads_it(self):
        self.run_it()
        page = "https://docs.tavily.com/documentation/api-reference/endpoint/usage.md"
        self.site[page] = b"key: usage: plan_usage: plan_limit: free_limit:"
        found = self.run_it(31)[0]
        self.assertEqual([x["title"] for x in found], ["Conferir Tavily: a página oficial mudou"])
        self.assertIn("`apps/correria/app/integrations/tavily.py`", found[0]["body"])
        self.assertIn("blob/main/apps/correria/app/integrations/tavily.py)", found[0]["body"])
        self.assertIn("`python3 tools/test.py correria`", found[0]["body"])
        self.assertIn("+free_limit", found[0]["body"])

    def test_a_primeira_rodada_so_guarda_e_a_mudanca_vira_uma_issue(self):
        before = self.files()
        self.assertEqual(self.run_it(save=False)[0], [])
        self.assertEqual(self.files(), before, "sem o --out, nada é gravado")
        self.assertEqual(self.run_it()[:2], ([], []))
        saved = self.files()
        self.assertEqual(len([n for n in saved if n.startswith("watch/")]), len(watch.PAGES))
        self.assertEqual(self.run_it()[0], [])
        self.assertEqual(self.files(), saved, "nada mudou, nada para o commit")
        self.pdf = self.pdf.replace("aos 4 meses", "aos 5 meses ```@ana")
        found, _, _, log = self.run_it()
        self.assertEqual([x["title"] for x in found], ["Conferir vaccines: a página oficial mudou"])
        self.assertIn(self.SOURCES["vaccines"], found[0]["body"])
        self.assertRegex(found[0]["body"], r"(?s)\n```\n\n### 1\. .+\[a tabela `vaccines`\].+, conferida pela última vez em 01/12/2026\..+### No fim\n", "o passo a passo vem depois do quadro")
        self.assertIn("```diff\n-Outra dose aos 4 meses.\n+Outra dose aos 5 meses '''@ana.\n```", found[0]["body"], "o texto de fora fica preso no bloco")
        self.assertIn("vaccines-instruction: MUDOU", log)
        self.assertEqual(self.files()["vaccines.json"], before["vaccines.json"], "a tabela não muda sozinha")
        self.assertEqual(self.run_it()[0], [], "uma issue só por mudança")

    def test_a_pagina_que_nao_foi_entendida_vira_uma_issue_na_hora(self):
        self.site["https://brasilindicadores.com.br/icms/"] = b"<html>"
        found, failed, _, _ = self.run_it()
        self.assertEqual(([x["title"] for x in found], failed), (["Conferir medicine-icms: não entendi a página oficial"], []))
        self.assertIn("https://brasilindicadores.com.br/icms/", found[0]["body"])
        self.assertIn("achei 0 dos 27 estados", found[0]["body"])
        self.assertEqual(self.run_it()[0][0]["mark"], found[0]["mark"], "a mesma marca: uma issue só")

    def test_o_dia_da_conferencia_mantem_a_acao_ligada(self):
        self.run_it(10)
        state = json.loads(self.files()["watch.json"])
        state["checked"] = "2026-11-30"
        update.write(os.path.join(self.tables, "watch.json"), json.dumps(state))
        self.run_it(28)
        self.assertEqual(json.loads(self.files()["watch.json"])["checked"], "2026-12-28")

    def test_a_lista_nova(self):
        self.new = ({**self.table, "updated": "2026-12-30"}, "lista de 2026-12", "")
        self.assertEqual(self.run_it(save=False)[2], "Farmácia Popular: lista de 2026-12")
        self.assertEqual(json.loads(self.files()["popular-pharmacy.json"])["updated"], "2026-10-16")
        self.run_it()
        self.assertEqual(json.loads(self.files()["popular-pharmacy.json"])["updated"], "2026-12-30")

    def test_a_lista_que_nao_passou(self):
        self.new = pharmacy.WrongList("Não conheço a indicação desta linha:\n::add-mask::x")
        self.new.url = f"{YEARS}/2026/lista.pdf"
        found, failed, _, log = self.run_it()
        self.assertEqual((len(found), failed), (1, []))
        self.assertIn(self.new.url, found[0]["body"])
        self.assertFalse(re.search(r"(?m)^\s*(::|##\[)", log), "o texto de fora não vira ordem para o GitHub")
        self.assertEqual(self.run_it()[0][0]["mark"], found[0]["mark"])
        self.new = fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it()[:2], ([], ["Farmácia Popular: sem resposta (TimeoutError)"]))

    def test_o_programa_inteiro(self):
        def read():
            return {n: pathlib.Path(self.out, n).read_text(encoding="utf-8") for n in sorted(os.listdir(self.out))}
        daily, day, weekly, watched = ([{"mark": "p"}], [], "Preços das IAs: lidos, sem mudança", "resumo\n"), "2026-12-30", ["Farmácia Popular: sem resposta"], []
        google = ([], [], "Limites do Google: videos: 100 → 50")

        class Today(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.fromisoformat(f"{day}T10:00:00")

        def watching(tables, today, save, due):
            watched.append(due("tax-years"))
            return [], []

        def left():
            path = os.path.join(self.tables, "pending.json")
            return json.loads(pathlib.Path(path).read_text(encoding="utf-8")) if os.path.exists(path) else None
        with mock.patch.dict(update.WEEKLY, {update.PHARMACY: lambda *a: ([{"mark": "a"}], weekly, "")}, clear=True), mock.patch.object(update, "run_watch", watching), \
             mock.patch.object(update, "run_open_sources", lambda *a: ([], [], "")), mock.patch.object(update, "run_api_versions", lambda *a: ([], [], "")), mock.patch.object(update, "run_mail_servers", lambda *a: ([], [], "")), mock.patch.object(update, "check_by_hand", lambda *a: []), \
             mock.patch.object(update, "run_official_sites", lambda *a: ([], [], "")), mock.patch.object(update, "run_app_codes", lambda *a: ([], [], "")), \
             mock.patch.object(update, "run_google_limits", lambda *a: google), mock.patch.object(update.datetime, "datetime", Today), \
             mock.patch.object(update, "run_ai_prices", lambda *a: daily), mock.patch.object(update, "run_ai_models", lambda *a: ([], [], "")), contextlib.redirect_stdout(io.StringIO()):
            update.main(["--tables", self.tables])
            self.assertFalse(os.path.exists(self.out))
            update.main(["--tables", self.tables, "--out", self.out])
            r = read()
            self.assertEqual((r["failed.txt"], r["issues.json"], r["message.txt"]), ("", '[{"mark": "p"}, {"mark": "a"}]', "Limites do Google: videos: 100 → 50\n\nPreços das IAs: lidos, sem mudança\n"))
            self.assertIn("- Farmácia Popular: sem resposta, desde 30/12/2026", r["summary.md"], "antes dos 7 dias, só um aviso")
            self.assertEqual((left(), watched), ({"Farmácia Popular": {"since": "2026-12-30"}}, [True, True]))
            # nos dias seguintes, os preços e só quem ficou para trás
            daily, google, day = ([], [], "", ""), ([], [], ""), "2027-01-05"
            update.main(["--tables", self.tables, "--out", self.out, "--daily"])
            self.assertEqual((read()["failed.txt"], read()["issues.json"], watched[-1]), ("", '[{"mark": "a"}]', False))
            day = "2027-01-06"
            update.main(["--tables", self.tables, "--out", self.out, "--daily"])
            self.assertEqual(read()["failed.txt"], "- Farmácia Popular: sem resposta, desde 30/12/2026\n")
            issue = json.loads(read()["issues.json"])[1]
            self.assertEqual((issue["mark"], issue["title"]), ("unread www.gov.br 2027-01-06", "O robô não consegue ler www.gov.br há 7 dias"))
            for part in ("- Farmácia Popular: sem resposta, desde 30/12/2026", START, "o que já está em `tables/popular-pharmacy.json`"):
                self.assertIn(part, issue["body"])
            day = "2027-01-07"
            update.main(["--tables", self.tables, "--out", self.out, "--daily"])
            self.assertEqual(json.loads(read()["issues.json"])[1]["mark"], issue["mark"], "uma issue só, enquanto não voltar")
            weekly = []
            update.main(["--tables", self.tables, "--out", self.out, "--daily"])
            self.assertEqual((left(), read()["message.txt"]), (None, "Tabelas: o que a vigia leu hoje\n"))
            self.assertEqual(json.loads(read()["issues.json"])[1], {"mark": issue["mark"], "close": "O robô voltou a ler www.gov.br em 07/01/2027."})
            update.main(["--tables", self.tables, "--out", self.out, "--daily"])
            self.assertEqual(read()["issues.json"], "[]", "conseguiu: volta a ser só na quarta")

    def test_uma_issue_por_site_que_se_fecha_quando_ele_volta(self):
        pages = {"a": ("https://www.gov.br/a", ("vaccines",)), "b": ("https://www.gov.br/b", ("income-tax",)), "c": ("https://exemplo.org/c", ("ai-prices",))}
        old = {"a": {"since": "2026-12-20", "issue": "2026-12-27"}, "b": {"since": "2026-12-22"}}
        now, late, found, _ = update.settle(old, ["a: x", "b: y", "c: z"], "2026-12-29", pages)
        self.assertEqual((now["b"]["issue"], now["c"], len(late), [x["mark"] for x in found]), ("2026-12-27", {"since": "2026-12-29"}, 2, ["unread www.gov.br 2026-12-27"]))
        self.assertIn("`tables/income-tax.json`, `tables/vaccines.json`", found[0]["body"])
        self.assertEqual([x["mark"] for x in update.settle(now, ["b: y"], "2026-12-30", pages)[2]], ["unread www.gov.br 2026-12-27"], "uma voltou e a outra não: segue a mesma")
        self.assertEqual(update.settle(now, ["c: z"], "2026-12-30", pages)[2], [{"mark": "unread www.gov.br 2026-12-27", "close": "O robô voltou a ler www.gov.br em 30/12/2026."}])
        self.assertEqual(update.settle({"c": now["c"]}, [], "2026-12-30", pages), ({}, [], [], ""), "voltou antes dos 7 dias: nada a dizer")
        self.assertEqual(update.settle({}, ["nova: x"], "2026-12-30", pages)[1:3], ([], []))


class EveryTableTest(unittest.TestCase):
    """Toda tabela que vai para os módulos tem quem a confira: uma página que o robô lê ou vigia, ou uma pessoa, uma vez por ano."""

    def test_nenhuma_tabela_fica_de_fora(self):
        self.assertEqual(update.neglected(TABLES, update.sources(TABLES)), [], "ponha a página dela na vigia (o watch.py) ou o nome em BY_HAND (o update.py)")
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(TABLES, folder, dirs_exist_ok=True)
            for own in deliver.OWN:  # o que o robô anota ao lado das tabelas não é uma delas
                pathlib.Path(folder, own).write_text("{}", encoding="utf-8")
            self.assertEqual(update.neglected(folder, update.sources(folder)), [])

    def test_toda_leitura_diz_a_pagina(self):
        pages, read_by_a_module = update.sources(TABLES), {update.ANDROID, update.MCP, update.CODING, update.HOME_NAMES, update.google_album.NAME, *(name for name, *_ in open_sources.OPEN)}
        self.assertLessEqual({*update.WEEKLY, *(name for name, *_ in watch.PAGES)}, set(pages))
        for name, (url, tables) in pages.items():
            self.assertTrue(url.startswith("https://") and (tables or name in read_by_a_module or any(p[0] == name and "`" in p[2] for p in watch.PAGES)), name)

    def test_a_tabela_sem_robo_e_a_que_ninguem_ligou(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, updated in (("home-limits", "2026-01-10"), ("nova", "2027-01-01"), ("watch", ""), ("pending", ""), *((t, "2027-01-01") for t in WatchBase.SOURCES)):
                update.write(os.path.join(folder, f"{name}.json"), json.dumps({"name": name, "updated": updated, "source": "https://exemplo.org/", "data": VERSIONS if name == "api-versions" else ADDRESSES}))
            pages = update.sources(folder)
            self.assertEqual([x["title"] for x in update.check_by_hand(folder, pages, "2027-01-10")], ["A tabela nova não tem quem a confira"], "no dia em que faz um ano, nada")
            found = update.check_by_hand(folder, pages, "2027-01-11")
            self.assertEqual((found[0]["mark"], found[0]["title"]), ("by-hand home-limits 2026-01-10", "Conferir os limites do ar e da terra dos vasos: mais de um ano sem conferência"))
            self.assertIn("Conferida pela última vez em 10/01/2026", found[0]["body"])

    def test_o_preco_do_whatsapp_se_confere_a_cada_trimestre(self):
        self.assertFalse(any("facebook" in host or "whatsapp" in host for host in fetch.HOSTS), "a Meta não deixa um robô ler as páginas dela")
        with tempfile.TemporaryDirectory() as folder:
            def issues(updated, today):
                update.write(os.path.join(folder, "whatsapp-price.json"), json.dumps({"updated": updated, "data": {"gratis_por_mes": 1000, "dolar_por_resposta": 0.0068}}))
                return [(x["mark"], x["title"]) for x in update.check_by_hand(folder, {}, today)]
            self.assertEqual(issues("2026-12-29", "2026-12-31"), [])
            found = [("by-hand whatsapp-price 2026-12-29", "Conferir o preço do WhatsApp: começou um trimestre")]
            self.assertEqual((issues("2026-12-29", "2027-01-01"), issues("2026-12-29", "2027-03-31")), (found, found), "uma issue só no trimestre")
            self.assertEqual((issues("2027-01-01", "2027-03-31"), len(issues("2027-01-01", "2027-04-01"))), ([], 1))


class IssuesTest(unittest.TestCase):
    ENV = {"GITHUB_REPOSITORY": "Casa/exemplo", "GITHUB_TOKEN": "t", "ASSIGNEE": "ana-exemplo"}

    def run_it(self, todo, kept=(), refuses=False):
        """O que o programa pede ao GitHub: [(caminho, corpo, método)]."""
        asked = []

        def ask(path, token, body=None, method=None):
            self.assertEqual(token, "t")
            if body is None:
                return list(kept) if path.endswith("page=1") else []
            asked.append((path, body, method))
            if refuses and "assignees" in body:
                raise urllib.error.HTTPError(path, 422, "", None, None)
            return {"number": 7}
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(issues, "ask", ask), contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "issues.json")
            update.write(path, json.dumps(todo))
            return issues.main(path, self.ENV), asked

    def kept(self, number, mark, state="open", who=issues.BOT):
        return {"number": number, "state": state, "user": {"login": who}, "body": f"texto\n\n<!-- tables-robot {mark} -->"}

    def test_uma_issue_por_mudanca_com_o_dono_de_responsavel(self):
        todo = [{"mark": f"vaccines {i}", "title": "Mudou", "body": "b"} for i in (1, 2, 3)]
        kept = [{"number": 1, "body": None, "user": None}, self.kept(2, "vaccines 1", "closed"), self.kept(3, "vaccines 3", who="outra-pessoa")] + [{"body": ""}] * 97
        made, asked = self.run_it(todo, kept)
        self.assertEqual((made, [x[1]["body"][-12:] for x in asked]), (2, ["vaccines 2 -->"[-12:], "vaccines 3 -->"[-12:]]), "a fechada não se repete, e a marca de outra pessoa não vale")
        self.assertEqual(asked[0], ("/repos/Casa/exemplo/issues", {"title": "Mudou", "body": "b\n\n<!-- tables-robot vaccines 2 -->", "assignees": ["ana-exemplo"]}, None))
        self.assertEqual(self.run_it([]), (0, []))
        made, asked = self.run_it(todo[:1], refuses=True)
        self.assertEqual((made, [("assignees" in x[1]) for x in asked]), (1, [True, False]), "sem o responsável, a issue nasce do mesmo jeito")
        with self.assertRaises(SystemExit), mock.patch.dict(self.ENV, GITHUB_REPOSITORY="a/b/../c?d"):
            self.run_it(todo)

    def test_a_novidade_do_mesmo_assunto_entra_na_issue_aberta(self):
        """A v3 que passou a funcionar, a v4 que saiu, a revisão do ano que ninguém fez: um assunto, uma issue."""
        todo = [{"mark": "api-versions works cep v3", "follows": "api-versions new cep ", "title": "Já responde bem", "body": "b"}]
        made, asked = self.run_it(todo, [self.kept(12, "api-versions new cep v3"), self.kept(9, "api-versions new cepx v3")])
        self.assertEqual((made, [x[0] for x in asked]), (0, ["/repos/Casa/exemplo/issues/12/comments", "/repos/Casa/exemplo/issues/12"]))
        self.assertEqual((asked[0][1], asked[1][1]["title"], asked[1][2]), ({"body": "b"}, "Já responde bem", "PATCH"))
        self.assertEqual(asked[1][1]["body"], "texto\n\n<!-- tables-robot api-versions new cep v3 -->\n<!-- tables-robot api-versions works cep v3 -->", "com a marca, a semana seguinte não escreve de novo")
        both = {**self.kept(12, "api-versions new cep v3"), "body": asked[1][1]["body"]}
        self.assertEqual(self.run_it(todo, [both]), (0, []))
        for closed in ([], [self.kept(12, "api-versions new cep v3", "closed")]):
            made, asked = self.run_it(todo, closed)
            self.assertEqual((made, asked[0][0]), (1, "/repos/Casa/exemplo/issues"), "a fechada não volta: nasce outra, uma vez")

    def test_a_do_problema_que_passou_se_fecha(self):
        todo = [{"mark": "unread www.gov.br 1", "close": "Voltou."}]
        self.assertEqual(self.run_it(todo, [self.kept(5, "unread www.gov.br 1")]),
                         (0, [("/repos/Casa/exemplo/issues/5/comments", {"body": "Voltou."}, None), ("/repos/Casa/exemplo/issues/5", {"state": "closed"}, "PATCH")]))
        for kept in ([], [self.kept(5, "unread www.gov.br 1", "closed")], [self.kept(5, "unread www.gov.br 1", who="outra-pessoa")]):
            self.assertEqual(self.run_it(todo, kept), (0, []))

    def test_o_pedido_ao_github(self):
        with mock.patch.object(issues.urllib.request, "urlopen", side_effect=lambda *a, **k: contextlib.nullcontext(io.BytesIO(b'{"number": 7}'))) as opened:
            self.assertEqual(issues.ask("/repos/Casa/exemplo/issues", "t", {"title": "a"}), {"number": 7})
            issues.ask("/repos/Casa/exemplo/issues/7", "t", {"state": "closed"}, "PATCH")
        request, second = (c.args[0] for c in opened.call_args_list)
        self.assertEqual((request.full_url, request.get_method(), request.headers["Authorization"]), ("https://api.github.com/repos/Casa/exemplo/issues", "POST", "Bearer t"))
        self.assertEqual(second.get_method(), "PATCH")


class WorkflowTest(unittest.TestCase):
    def test_a_acao_pede_o_minimo(self):
        with open(os.path.join(ROBOT, "tables.yml"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(re.findall(r"(?m)^permissions: (.*)$", text), ["{}"])
        self.assertEqual(re.findall(r"(?m)^      (\w+): write", text), ["contents", "issues", "issues"])
        self.assertEqual(re.findall(r'- cron: "(.+?)"', text), ["40 9 * * *"])
        for used in re.findall(r"uses: (\S+)", text):
            self.assertRegex(used, r"@[0-9a-f]{40}$")
        self.assertNotIn("secrets.", text)
        self.assertEqual(set(re.findall(r"\$\{\{(.+?)\}\}", text)), {" github.token ", " steps.late.outputs.late ", " github.ref_name "}, "nada de fora entra no texto de um comando")
        self.assertEqual([x.strip().split(":")[0] for x in text.splitlines() if "github.ref_name" in x], ["ref"], "o nome do ramo só diz o que baixar")
        self.assertIn("if: always() && needs.update.result != 'success'", text, "o robô que quebrou também vira uma issue")
        for script in re.findall(r"python3 robot/(\S+)", text):
            self.assertTrue(os.path.exists(os.path.join(ROBOT, script)), script)


class TestAirports(unittest.TestCase):
    HEAD = "iata_code,municipality,scheduled_service,iso_country\n"

    def setUp(self):
        self.enough = mock.patch.object(airports, "FEWEST", 3)
        self.enough.start()
        self.addCleanup(self.enough.stop)
        self.table = {"name": "airports", "updated": "2026-10-01", "source": airports.SOURCE, "about": "Exemplo", "data": {}}

    def csv(self, *rows):
        return (self.HEAD + "".join(row + "\n" for row in rows)).encode()

    def test_a_cidade_em_portugues_e_sem_o_bairro(self):
        raw = self.csv("GIG,Rio De Janeiro,yes,BR", 'QAA,"Paris (Orly, Val-de-Marne)",yes,FR', "QAB,London,yes,GB", "QAC,London,yes,CA", "EWR,Newark,yes,US", "QAD,Sem Voo,no,BR", "QAE,,yes,BR", "1AB,Outra,yes,BR")
        self.assertEqual(airports.read(raw), {"EWR": "Nova York", "GIG": "Rio de Janeiro", "QAA": "Paris", "QAB": "Londres", "QAC": "London"})

    def test_a_lista_pela_metade_ou_diferente_nao_entra(self):
        for raw, said in ((self.csv("QAB,London,yes,GB"), "só 1"), (b"code,city\nGRU,Outra\n", "colunas")):
            with self.subTest(said), self.assertRaisesRegex(airports.WrongList, said):
                airports.read(raw)
        self.table["data"] = {f"QA{c}": "Exemplo" for c in "ABCDEFGHIJ"}
        with self.assertRaisesRegex(airports.WrongList, "sumiram"):
            airports.update(self.table, "2026-12-30", lambda *a: self.csv("QAA,Um,yes,BR", "QAB,Dois,yes,BR", "QAC,Tres,yes,BR"))

    def test_uma_rodada(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "airports.json")
            update.write(path, airports.dump(self.table))
            rows = [f"QA{c},Exemplo {c},yes,BR" for c in "ABC"]
            run = lambda day, answer: update.run_airports(folder, day, True, lambda table, today: airports.update(table, today, answer))  # noqa: E731
            self.assertEqual(run("2026-12-30", lambda *a: self.csv(*rows)), ([], [], "Aeroportos: 3 aeroportos, 3 novos, 0 a menos"))
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {**self.table, "updated": "2026-12-30", "data": {"QAA": "Exemplo A", "QAB": "Exemplo B", "QAC": "Exemplo C"}})
            self.assertEqual(run("2026-12-31", lambda *a: self.csv(*rows)), ([], [], ""), "igual: nada a publicar")
            found, failed, message = run("2026-12-31", lambda *a: self.csv(*rows[:2]))
            self.assertEqual((found[0]["title"], failed, message), ("Aeroportos: a lista nova não passou na conferência", [], ""))

            def offline(*a):
                raise fetch.FetchError("sem resposta (TimeoutError)")
            self.assertEqual(run("2026-12-31", offline), ([], ["Aeroportos: sem resposta (TimeoutError)"], ""))


class TestHolidays(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, "shared", "tables", "holidays.json"), encoding="utf-8") as f:
            self.table = json.load(f)

    def answer(self, extra=(), missing=()):
        """O arquivo do projeto da BrasilAPI, com as nossas datas."""
        moving, after, moves = sorted(self.table["data"]["da_pascoa"], key=lambda x: (x["dias"] != 0, x["dias"])), 0, []
        for x in moving:
            step, after = x["dias"] - after, x["dias"]
            moves.append((f"movingDate.setDate(movingDate.getDate() {'-' if step < 0 else '+'} {abs(step)});\n" if step else "") + f"holidays.push({{ name: '{x['nome']}' }});")
        fixed = [x for x in self.table["data"]["fixos"] if x["dia"] not in missing] + [{"dia": d, "nome": n} for d, n in extra]
        row = lambda x: f"['{x['dia']}', '{x['nome']}'],"  # noqa: E731
        page = "const easterDate = 1;\n" + "\n".join(moves) + "\nexport function getNationalHolidays(year) {\n" + "\n".join(row(x) for x in fixed if not x.get("desde"))
        page += "".join(f"\nif (year >= {x['desde']}) {{ fixedHolidays.splice(1, 0, [\n '{x['dia']}',\n '{x['nome']}',\n]); }}" for x in fixed if x.get("desde")) + "\nreturn fixedHolidays.map();"
        return lambda url: page.encode()

    def run_it(self, download):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "holidays.json"), json.dumps(self.table))
            return update.run_holidays(folder, "2026-12-30", True, download)[:2]

    def test_iguais_nada_a_dizer(self):
        self.assertEqual(self.run_it(self.answer()), ([], []))

    def test_uma_data_a_mais_ou_a_menos_vira_uma_issue_so(self):
        found, failed = self.run_it(self.answer(extra=[("07-02", "Feriado novo")], missing=["11-20"]))
        self.assertEqual((len(found), failed, found[0]["title"]), (1, [], "Feriados: a BrasilAPI tem uma data diferente"))
        for line in ("2026-07-02 Feriado novo: só na BrasilAPI", "2028-11-20 Dia da consciência negra: só na nossa tabela"):
            self.assertIn(line, found[0]["body"])
        self.assertEqual(self.run_it(self.answer(extra=[("07-02", "Feriado novo")], missing=["11-20"]))[0][0]["mark"], found[0]["mark"], "a mesma diferença, a mesma issue")

    def test_a_lista_que_nao_veio(self):
        def offline(url):
            raise fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it(offline), ([], ["Feriados: sem resposta (TimeoutError)"]))
        empty = b"const easterDate\nfunction getNationalHolidays\nreturn fixedHolidays"
        for download, said in ((lambda url: empty, "só tem 0"), (lambda url: b"{", "noutro formato")):
            with self.subTest(said):
                found, failed = self.run_it(download)
                self.assertEqual((found[0]["title"], failed), ("Feriados: não entendi a lista da BrasilAPI", []))
                self.assertIn(said, found[0]["body"])


if __name__ == "__main__":
    unittest.main()

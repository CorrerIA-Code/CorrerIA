"""Preços sem IA nas páginas das lojas (schema.org, meta tags, dados embutidos, texto), busca do site com robots.txt,
Shopee Afiliados (assinatura), versões da configuração, uso da IA, exportar e categoria das lojas."""
import hashlib
import http.server
import io
import json
import os
import sys
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from support import APP, FakeStores, exists, clean, server, strip

if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import robots  # noqa: E402

LD = """<html><head><script type="application/ld+json">{"@context":"https://schema.org","@graph":[
 {"@type":"Product","name":"Detergente Ypê Neutro 500ml","offers":{"@type":"Offer","price":"2.39","availability":"https://schema.org/InStock"}},
 {"@type":"Product","name":"Detergente Limpol 500ml","offers":{"@type":"Offer","price":"2.19","availability":"https://schema.org/InStock"}},
 {"@type":"Product","name":"Detergente Esgotado 500ml","offers":{"@type":"Offer","price":"1.99","availability":"https://schema.org/OutOfStock"}}]}
</script></head><body></body></html>"""

TEXT = """<div class="card"><h3>Ração Golden Gatos Castrados 1kg</h3><s>R$ 39,90</s><span>R$ 34,90</span></div>
<div class="card"><h3>Areia Higiênica Pipicat 4kg</h3><span>R$ 21,50</span><small>3x de R$ 7,17</small></div>
<p>Frete grátis acima de R$ 99,00</p>"""


class Base(unittest.TestCase):
    def setUp(self):
        self.stores = FakeStores().__enter__()
        self.S, self.folder, self.log = server(self.stores.env())

    def tearDown(self):
        self.stores.__exit__()
        clean(self.folder)


class StorePages(Base):
    def test_schema_org_em_grafo_sem_esgotado(self):
        ofs = self.S.page_offers(LD)
        self.assertEqual([(o["produto"], o["preco"]) for o in ofs], [("Detergente Ypê Neutro 500ml", 2.39), ("Detergente Limpol 500ml", 2.19)])

    def test_cartoes_de_texto_com_preco_riscado_e_sem_parcela(self):
        ofs = {o["produto"]: o for o in self.S.page_offers(TEXT)}
        self.assertEqual(ofs["Ração Golden Gatos Castrados 1kg"]["preco"], 34.90)
        self.assertEqual(ofs["Ração Golden Gatos Castrados 1kg"]["preco_normal"], 39.90)
        self.assertEqual(ofs["Areia Higiênica Pipicat 4kg"]["preco"], 21.50, "a parcela 3x de R$ 7,17 não é o preço")
        self.assertFalse(any("Frete" in n for n in ofs))

    def test_pagina_de_produto_por_meta_tags(self):
        h = ('<meta property="og:title" content="Fralda Pampers Confort Sec G 46un">'
             '<meta content="89.90" property="product:price:amount"><meta property="product:sale_price:amount" content="79,90">'
             '<meta property="product:availability" content="in stock">')
        r = self.S.page_price(h)
        self.assertEqual((r["nome"], r["preco"]), ("Fralda Pampers Confort Sec G 46un", 79.90), "vale o menor entre preço e promoção")

    def test_busca_do_site_respeita_robots_e_tenta_o_nucleo(self):
        S = self.S
        origin = self.stores.base + "/loja"
        self.stores.pages["/loja/busca"] = (200, LD, "text/html")
        info = {"regras": robots.parse_rules("User-agent: *\nDisallow: /busca\n"), "busca": "/busca?q={}"}
        self.assertEqual(S.site_search(origin, info, "Detergente"), [], "o robots.txt proíbe a busca")
        self.assertFalse(self.stores.requests_of("/loja/busca"))
        info = {"regras": [], "busca": "/busca?q={}"}
        ofs = S.site_search(origin, info, "Detergente Ypê")
        self.assertEqual([o["produto"] for o in ofs], ["Detergente Ypê Neutro 500ml"])

    def test_sem_busca_que_funcione_espera_uma_semana(self):
        S = self.S
        origin = self.stores.base + "/vazia"
        info = {"regras": []}
        self.assertEqual(S.site_search(origin, info, "Leite"), [])
        self.assertIn("sem_busca", info)
        n = len(self.stores.requests)
        self.assertEqual(S.site_search(origin, info, "Leite"), [])
        self.assertEqual(len(self.stores.requests), n, "não tenta de novo antes de uma semana")
        S.site_search(origin, info, "Leite", force=True)
        self.assertGreater(len(self.stores.requests), n)

    def test_procura_catalogo_pelo_endereco(self):
        S = self.S
        urls = ["https://loja.com/detergente-ype-neutro-500ml/p", "https://loja.com/detergente-limpol-500ml/p",
                "https://loja.com/amaciante-comfort-1l/p", "https://loja.com/detergente-ype-neutro-5l/p"]
        r = S.search_catalog(urls, "Detergente Ypê")
        self.assertEqual(r, ["https://loja.com/detergente-ype-neutro-5l/p", "https://loja.com/detergente-ype-neutro-500ml/p"],
                         "do endereço mais curto para o mais longo")
        self.assertEqual(S.search_catalog(urls, "Amaciante ou detergente Limpol"),
                         ["https://loja.com/amaciante-comfort-1l/p", "https://loja.com/detergente-limpol-500ml/p"])


class Shopee(Base):
    def test_assinatura_e_erros(self):
        S = self.S
        with self.assertRaises(S.ShopeeError):
            S.shopee_query("{x}")
        sec = S.secret_keys()
        sec["shopee"] = {"app_id": "18300000001", "secret": "segredo"}
        S.write_secrets(sec)
        S.SHOPEE_API = self.stores.base + "/shopee"
        self.stores.pages["/shopee"] = (200, "{}", "application/json")

        captured = {}

        def post(h, body):
            captured["auth"], captured["corpo"] = h.headers.get("Authorization"), body
            h._out({"data": {"productOfferV2": {"nodes": [{"productName": "Ração Golden 10kg", "priceMin": "129.9"}]}}})
        self.stores._post = post
        nodes = S.shopee_products("Ração Golden")
        self.assertEqual(nodes[0]["productName"], "Ração Golden 10kg")
        cred = dict(x.split("=", 1) for x in captured["auth"].replace("SHA256 ", "").split(", "))
        awaited = hashlib.sha256((cred["Credential"] + cred["Timestamp"] + captured["corpo"] + "segredo").encode()).hexdigest()
        self.assertEqual(cred["Signature"], awaited, "SHA256(app_id + timestamp + corpo + senha)")
        self.assertLess(abs(int(cred["Timestamp"]) - time.time()), 60)


class Versions(Base):
    def test_guarda_lista_e_restaura(self):
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "A"}]})
        n1 = S.store_version("auto", force=True)
        self.assertIsNone(S.store_version("auto"), "menos de 10 minutos depois: não guarda de novo")
        S.write_config({"cep": "2", "lista": []})
        v = S.list_versions()
        self.assertEqual(v[0]["nome"], n1)
        self.assertEqual((v[0]["itens"], v[0]["cep"]), (1, "1"))
        new_item = S.restore_version(n1)
        self.assertEqual(new_item["cep"], "1")
        self.assertTrue(any(x["nome"].endswith("-restaurar.json") for x in S.list_versions()), "guarda a de antes de restaurar")
        with self.assertRaises(S.SearchError):
            S.restore_version("../segredos.json")

    def test_so_as_tres_mais_recentes(self):
        S = self.S
        S.write_config({"cep": "1"})
        os.makedirs(S.VERSIONS, exist_ok=True)
        for i in range(5):
            with open(os.path.join(S.VERSIONS, f"config-2026010{i}-120000-auto.json"), "w") as f:
                f.write("{}")
        S.store_version("auto", force=True)
        self.assertEqual(len(S.list_versions()), S.MAX_VERSIONS)

    def test_as_automaticas_nao_tiram_as_de_antes(self):
        """A revisão completa de 9/12: ficam as 3 automáticas, as 3 de antes de limpar e as 3 de antes do resto, cada uma à parte."""
        S = self.S
        S.write_config({"cep": "1"})
        os.makedirs(S.VERSIONS, exist_ok=True)
        for i, m in enumerate(("zerar", "importar", "restaurar", "limpar")):
            with open(os.path.join(S.VERSIONS, f"config-2026010{i + 1}-120000-{m}.json"), "w") as f:
                f.write("{}")
        for i in range(5):
            with open(os.path.join(S.VERSIONS, f"config-2026020{i + 1}-120000-auto.json"), "w") as f:
                f.write("{}")
        auto = S.store_version("auto", force=True)
        names = [v["nome"] for v in S.list_versions()]
        self.assertEqual(sum(n.endswith("-auto.json") for n in names), S.MAX_VERSIONS)
        self.assertEqual(len(names), S.MAX_VERSIONS + 4, "uma automática não tira nenhuma de antes")
        self.assertIn(auto, names)
        before = S.store_version("importar", force=True)
        names = [v["nome"] for v in S.list_versions()]
        self.assertEqual(sorted(n for n in names if not n.endswith("-auto.json")),
                         ["config-20260102-120000-importar.json", "config-20260103-120000-restaurar.json", "config-20260104-120000-limpar.json", before],
                         "a de antes de limpar conta à parte (1.173.5)")
        self.assertEqual(sum(n.endswith("-auto.json") for n in names), S.MAX_VERSIONS, "a de antes não tira automática")


    def test_sem_pasta_e_nome_estranho(self):
        S = self.S
        self.assertEqual(S.list_versions(), [], "sem nenhuma versão guardada")
        S.write_config({"cep": "1", "lista": ["Café", {"produto": ""}]})
        n = S.store_version("qualquer", force=True)
        self.assertTrue(n.endswith("-auto.json"), "motivo desconhecido vira automática")
        open(os.path.join(S.VERSIONS, "anotacoes.txt"), "w").close()
        open(os.path.join(S.VERSIONS, "config-x.json"), "w").close()
        self.assertEqual([(v["nome"], v["itens"], v["motivo"]) for v in S.list_versions()], [(n, 1, "automática")], "só os arquivos de versão")
        with self.assertRaisesRegex(S.SearchError, "Versão não encontrada."):
            S.restore_version("config-20200101-000000-auto.json")


class Data19(Base):
    """Backup na pasta share, Começar do zero e a planilha do Exportar no Importar."""

    def test_restaurar_e_tudo_ou_nada(self):
        """A revisão completa de 9/12: um arquivo que falha no meio do restaurar, ou o config.json que não grava, e os que
        já tinham mudado voltam como estavam."""
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "Café"}]})
        S.write_json(S.OFFERS, {"gerado_em": "no backup", "categorias": []})
        name = S.create_backup()
        for file in ("comparacoes.json", "precos_dia.json", "pagos.json"):
            S.write_json(os.path.join(S.DATA, file), {"depois": file})
        S.write_json(S.OFFERS, {"gerado_em": "hoje", "categorias": []})
        S.write_config(dict(S.load_config(), cep="2"))

        def state():
            return {a: S.read_json(os.path.join(S.DATA, a)) for a in S.BACKUP_DATA}
        before = state()
        real = S.DATABASE._by

        def failure(c, doc, *a, **k):
            if doc == "uso_ia":
                raise OSError("sem espaço")
            return real(c, doc, *a, **k)
        S.write_json(S.USAGE_FILE, {"dias": {}})
        with unittest.mock.patch.object(S.DATABASE, "_by", side_effect=failure):
            with self.assertRaisesRegex(S.SearchError, "^Não consegui restaurar. Veja se há espaço livre no Home Assistant e tente de novo.$"):
                S.restore_backup(name)
        self.assertEqual(state(), before, "o último não entrou: a lista, as ofertas e os outros ficam como estavam")
        with unittest.mock.patch.object(S, "write_config", side_effect=OSError("disco cheio")):
            with self.assertRaisesRegex(S.SearchError, "^Não consegui restaurar. Veja se há espaço livre no Home Assistant e tente de novo.$"):
                S.restore_backup(name)
        self.assertEqual(state(), before, "o config não gravou: os dados também não mudam")
        self.assertEqual(S.load_config()["cep"], "2")
        S.restore_backup(name)
        self.assertEqual(S.read_json(S.OFFERS)["gerado_em"], "no backup")
        self.assertEqual(S.load_config()["cep"], "1")

    def test_backup_lista_restaura_e_guarda_os_dez_mais_recentes(self):
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "Café"}], "usar_ia": False})
        S.write_json(S.OFFERS, {"gerado_em": "x", "categorias": []})
        Path(os.path.join(S.DATA, "segredos.json")).write_text('{"google": {"key": "segredo"}}')
        self.assertTrue(S.share_ok())
        name = S.create_backup()
        b = S.list_backups()
        self.assertEqual(b[0]["nome"], name)
        self.assertGreater(b[0]["tamanho"], 0)
        with zipfile.ZipFile(os.path.join(S.SHARE, name)) as z:
            self.assertEqual(sorted(z.namelist()), ["config.json", "ofertas.json"], "sem as chaves das integrações")
        S.write_config({"cep": "2", "lista": []})
        strip(S, S.OFFERS)
        new_item = S.restore_backup(name)
        self.assertEqual((new_item["cep"], new_item["lista"][0]["produto"]), ("1", "Café"))
        self.assertTrue(exists(S, S.OFFERS), "o resultado da busca volta junto")
        self.assertTrue(any(v["nome"].endswith("-restaurar.json") for v in S.list_versions()), "antes, uma versão do que existia")
        for i in range(12):
            open(os.path.join(S.SHARE, f"economia-202601{i % 9 + 1:02d}-1200{i:02d}.zip"), "w").close()
        open(os.path.join(S.SHARE, "economia-20261399-000000.zip"), "w").close()  # uma data que não existe: fica de fora
        S.create_backup()
        self.assertEqual(len(S.list_backups()), S.MAX_BACKUPS)
        with self.assertRaisesRegex(S.SearchError, "Backup não encontrado."):
            S.restore_backup("../config.json")
        Path(os.path.join(S.SHARE, "economia-20200101-000000.zip")).write_text("não é zip")
        with self.assertRaisesRegex(S.SearchError, "^Este arquivo não é um backup do EconomIA. Escolha outro backup.$"):
            S.restore_backup("economia-20200101-000000.zip")

    def test_um_backup_que_cresce_demais_ao_abrir_nao_entra(self):
        S = self.S
        S.write_config({"cep": "2", "lista": []})
        name = "economia-20260101-000000.zip"
        self.assertTrue(S.share_ok())  # cria a pasta
        with zipfile.ZipFile(os.path.join(S.SHARE, name), "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("config.json", '{"cep": "1", "lista": []}')
            z.writestr("ofertas.json", "{}" + " " * (3 * 1048576))
        self.assertLess(os.path.getsize(os.path.join(S.SHARE, name)), 8000)
        with unittest.mock.patch.object(S, "MAX_BACKUP", 2 * 1048576), self.assertRaisesRegex(S.SearchError, "^O backup passa de 2 MB depois de aberto, o máximo para restaurar. Escolha outro backup.$"):
            S.restore_backup(name)
        self.assertEqual(S.load_config()["cep"], "2", "nada mudou")
        S.restore_backup(name)  # dentro do limite, entra
        self.assertEqual(S.load_config()["cep"], "1")

    def test_sem_pasta_share(self):
        S = self.S
        S.SHARE = os.path.join(S.DATA, "arquivo")
        open(S.SHARE, "w").close()  # um arquivo no lugar da pasta: não dá para gravar
        self.assertFalse(S.share_ok())
        self.assertEqual(S.list_backups(), [])
        with self.assertRaisesRegex(S.SearchError, "^O EconomIA não consegue gravar na pasta do Home Assistant onde ficam os backups. Confira se há espaço livre"):
            S.create_backup()

    def test_zerar_deixa_so_os_ajustes(self):
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "Café"}], "historico": [{"produto": "Pão"}], "perfil": {"adultos": 3},
                         "usar_ia": False, "sensores": True, "cor": "azul", "cor_dia": False, "opcoes": {"folhetos": False},
                         "reposicao": [{"id": "aaaa1", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": "2026-11-04"}], "repor": {"cronologia": True}})
        S.write_json(S.OFFERS, {"categorias": []})
        new_item = S.reset()
        self.assertEqual({k for k in new_item if k not in ("rev", "atualizado_em")}, {"usar_ia", "sensores", "cor", "cor_dia", "opcoes", "repor"},
                         "1.46.1: a Reposição sai com a lista; as chaves de Opções › Reposição ficam, como as outras opções")
        self.assertFalse(exists(S, S.OFFERS))
        v = S.list_versions()
        self.assertEqual((v[0]["motivo"], v[0]["itens"]), ("antes de começar do zero", 1), "uma versão antes, que traz tudo de volta")

    def test_a_versao_antes_do_zero_traz_de_volta_tudo_o_que_ele_apaga(self):
        """A revisão: o resultado da busca, as comparações, o histórico de preços e o «Você pagou» vão na versão e voltam com ela."""
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "Café"}]})
        data = {"ofertas.json": {"gerado_em": "ontem", "categorias": []}, "comparacoes.json": {"c1": {"ok": True}},
                 "precos_dia.json": {"cafe": {"nome": "Café", "dias": {"2026-11-01": [19.9, "Mercado Sol"]}}},
                 "pagos.json": {"cafe": [["2026-11-01", 18.5, "Mercado Sol"]]}}
        for file, d in data.items():  # o ofertas.json primeiro: ele anota o histórico de preços, que vem depois
            S.write_json(os.path.join(S.DATA, file), d)
        S.store_version("auto", force=True)
        auto = S.list_versions()[0]["nome"]
        self.assertNotIn("_dados", S.read_json(os.path.join(S.VERSIONS, auto)), "a automática continua só com a configuração")
        S.reset()
        self.assertEqual([a for a in data if exists(S, os.path.join(S.DATA, a))], [])
        before_zero = S.list_versions()[0]
        self.assertEqual((before_zero["motivo"], before_zero["itens"]), ("antes de começar do zero", 1))
        new_item = S.restore_version(before_zero["nome"])
        self.assertEqual(new_item["lista"], [{"produto": "Café"}])
        self.assertNotIn("_dados", new_item)
        self.assertNotIn("_dados", S.load_config(), "os dados voltam para os arquivos deles, não para o config.json")
        for file, d in data.items():
            self.assertEqual(S.read_json(os.path.join(S.DATA, file)), d, file)
        # a de antes de restaurar (feita depois do zero, sem os arquivos) volta como era: sem eles
        rest_before = next(v["nome"] for v in S.list_versions() if v["nome"].endswith("-restaurar.json"))
        S.restore_version(rest_before)
        self.assertEqual([a for a in data if exists(S, os.path.join(S.DATA, a))], [])
        self.assertEqual(S.load_config().get("lista"), None)
        self.assertFalse([f for f in os.listdir(S.DATA) if f.endswith(".tmp")])
        # sem poder gravar um dos arquivos: o erro vai para a tela, em português
        S.write_json(S.OFFERS, {"gerado_em": "de novo", "categorias": []})
        S.reset()
        before_zero = next(v["nome"] for v in S.list_versions() if v["nome"].endswith("-zerar.json"))
        real = os.replace

        def failure(a, b, *k):
            if str(b).endswith("economia.db"):
                raise OSError("disco cheio")
            return real(a, b, *k)
        with unittest.mock.patch.object(S.os, "replace", side_effect=failure):
            with self.assertRaisesRegex(S.SearchError, "^Não consegui restaurar. Veja se há espaço livre no Home Assistant e tente de novo.$"):
                S.restore_version(before_zero)

    def test_restaurar_backup_grava_cada_arquivo_inteiro_e_tira_o_que_ele_nao_tem(self):
        """A revisão: o restaurar do backup grava como o resto do app (num arquivo à parte e troca), e o que o backup não
        tem (o histórico de preços de depois dele) sai; a versão de antes de restaurar guarda tudo."""
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "Café"}]})
        S.write_json(S.OFFERS, {"gerado_em": "no backup", "categorias": []})
        name = S.create_backup()
        for file in ("comparacoes.json", "precos_dia.json", "pagos.json"):
            S.write_json(os.path.join(S.DATA, file), {"depois": True})
        S.write_json(S.OFFERS, {"gerado_em": "hoje", "categorias": []})
        real = os.replace

        def failure(a, b, *k):
            if str(b).endswith("economia.db"):
                raise OSError("disco cheio")
            return real(a, b, *k)
        with unittest.mock.patch.object(S.os, "replace", side_effect=failure):
            with self.assertRaisesRegex(S.SearchError, "^Não consegui restaurar. Veja se há espaço livre no Home Assistant e tente de novo.$"):
                S.restore_backup(name)
        self.assertEqual(S.read_json(S.OFFERS)["gerado_em"], "hoje", "o arquivo de antes fica inteiro")
        self.assertFalse([f for f in os.listdir(S.DATA) if f.endswith(".tmp")], "o arquivo à parte não fica")
        S.restore_backup(name)
        self.assertEqual(S.read_json(S.OFFERS)["gerado_em"], "no backup")
        self.assertEqual([a for a in ("comparacoes.json", "precos_dia.json", "pagos.json") if exists(S, os.path.join(S.DATA, a))], [],
                         "o que o backup não tem sai")
        before = next(v["nome"] for v in S.list_versions() if v["nome"].endswith("-restaurar.json"))
        S.restore_version(before)
        self.assertEqual(S.read_json(S.PAID_ALL), {"depois": True}, "a versão de antes de restaurar traz de volta")

    def test_cor_da_casa_so_mexe_na_cor(self):
        S = self.S
        S.write_config({"cep": "1", "lista": [{"produto": "Café"}]})
        rev = S.write_color("magenta", False)
        c = S.load_config()
        self.assertEqual((c["cor"], c["cor_dia"], c["rev"], c["cep"]), ("rosa", False, rev, "1"), "Magenta de antes é Rosa; o resto fica")
        S.write_color("nada", True)
        self.assertEqual((S.load_config()["cor"], S.load_config()["cor_dia"]), ("rosa", True), "uma cor fora da paleta não muda a cor")
        S.write_color(None, None)
        self.assertNotIn("cor", S.load_config())

    def test_planilha_do_exportar_volta_no_importar(self):
        S = self.S
        S.write_config({"lista": [{"produto": "Leite integral", "compras": ["2026-10-01", "2026-10-11"], "qtd": 6}, {"produto": "Café & Cia", "qtd": "x"},
                                   {"produto": "ab"}, {"produto": "Arroz", "qtd": 500}]})
        body, _ = S.export_data("xlsx")
        d = S.read_sheet_file(body)
        self.assertEqual(d["lista"], [{"produto": "Leite integral", "compras": ["2026-10-01", "2026-10-11"], "qtd": 6}, {"produto": "Café & Cia", "compras": []},
                                      {"produto": "Arroz", "compras": []}], "1.14.0: a quantidade vai e volta (fora de 1 a 99, vale 1)")
        self.assertEqual([i["quantidade"] for i in json.loads(S.export_data("json")[0])["lista"]], [6, 1, 1, 1])
        with self.assertRaisesRegex(S.SearchError, "^O arquivo está danificado. Exporte de novo e tente outra vez.$"):
            S.read_sheet_file(b"isto nao e um zip")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:  # Um .zip que não é a planilha
            z.writestr("leia.txt", "oi")
        with self.assertRaisesRegex(S.SearchError, "^Este arquivo não é do EconomIA. Escolha o .json ou a planilha de um Exportar.$"):
            S.read_sheet_file(buf.getvalue())
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:  # outra planilha (texto compartilhado), sem a coluna Produto
            z.writestr("xl/worksheets/sheet1.xml", '<worksheet><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row></sheetData></worksheet>')
            z.writestr("xl/sharedStrings.xml", "<sst><si><t>Nome</t></si></sst>")
        with self.assertRaisesRegex(S.SearchError, "^A planilha não tem a coluna Produto. Use a planilha do Exportar como veio.$"):
            S.read_sheet_file(buf.getvalue())
        # A planilha de poucos KB que cresce demais ao abrir não é lida
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("xl/worksheets/sheet1.xml", "<worksheet>" + " " * (3 * 1048576) + "</worksheet>")
        self.assertLess(len(buf.getvalue()), 8000)
        with unittest.mock.patch.object(S, "MAX_OPEN", 2 * 1048576), self.assertRaisesRegex(S.SearchError, "^O arquivo passa de 2 MB depois de aberto, o máximo para importar.$"):
            S.read_sheet_file(buf.getvalue())
        # e a que se estragou no meio diz isso, em vez de um erro sem explicação
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            when = z.getinfo("xl/worksheets/sheet1.xml").header_offset + 60
        with self.assertRaisesRegex(S.SearchError, "^O arquivo está danificado. Exporte de novo e tente outra vez.$"):
            S.read_sheet_file(body[:when] + b"\xff" * 40 + body[when + 40:])


class AIUsage(Base):
    def test_conta_chamadas_tokens_e_erros(self):
        S = self.S
        S.records_usage("buscar ofertas", "ai_task.claude", 4000, 400, 0, 12.3, "ok")
        S.records_usage("ler encarte", None, 400, 0, 2, 3, "erro")
        S.records_usage("buscar ofertas", "ai_task.claude", 0, 0, 0, 1, "cota")
        r = S.usage_summary()
        h = r["hoje"]
        self.assertEqual((h["chamadas"], h["erros"], h["cota"], h["imagens"]), (3, 1, 1, 2))
        self.assertEqual(h["tokens"], 1100 + 100)
        self.assertEqual(h["ias"]["padrão do Home Assistant"], 1)
        self.assertEqual(len(r["dias"]), 7)
        self.assertEqual(r["ultimas"][0]["resultado"], "cota")


class Export(Base):
    def prepares(self):
        S = self.S
        S.write_config({"cep": "01001000", "raio_km": 5, "categorias": ["mercados"], "lista": [
            {"produto": "Leite integral", "compras": ["2026-10-01", "2026-10-11"]}, {"produto": "Café"}]})
        S.write_json(S.OFFERS, {"gerado_em": "2026-11-02T10:00:00", "categorias": [
            {"id": "mercados", "nome": "Mercados", "singular": "Mercado", "redes": [{"id": "merc-mercado-sol", "nome": "Mercado Sol"}, {"id": "merc-atacado-norte", "nome": "Atacado Norte"}],
             "lojas": [{"rede": "merc-mercado-sol", "distancia_km": 1.0}, {"rede": "merc-atacado-norte", "distancia_km": 2.0}]}],
            "lista": [{"produto": "Leite integral", "precos": {"merc-mercado-sol": 4.89, "merc-atacado-norte": 4.49}}]})

    def test_json(self):
        self.prepares()
        body, _kind = self.S.export_data("json")
        d = json.loads(body)
        self.assertEqual(d["app"], "EconomIA")
        milk = next(i for i in d["lista"] if i["produto"] == "Leite integral")
        self.assertEqual(milk["mais_barato"]["loja"], "Atacado Norte")
        self.assertEqual(milk["economia"], 0.4)

    def test_planilha(self):
        self.prepares()
        body, kind = self.S.export_data("xlsx")
        self.assertIn("spreadsheetml", kind)
        z = zipfile.ZipFile(io.BytesIO(body))
        self.assertIn("xl/worksheets/sheet1.xml", z.namelist())
        sheet = z.read("xl/worksheets/sheet1.xml").decode()
        self.assertIn("Leite integral", sheet)
        self.assertIn("Mercado Sol R$ 4,89", sheet)


    def test_lojas_que_nao_contam(self):
        S = self.S
        S.write_config({"raio_km": "perto", "categorias": ["mercados", "online"], "clubes": ["merc-atacado-norte"],
                         "lojas": {"ignorar": ["merc-ignorada"], "manter": ["merc-mantida"]},
                         "lista": [{"produto": "Leite", "compras": ["2026-10-01", "x", "2026-10-03", "2026-10-08"]}, {"produto": ""}, "Café"]})
        S.write_json(S.OFFERS, {"categorias": ["x", {"id": "mercados", "singular": "Mercado", "redes": [
            {"id": "merc-perto", "nome": "Perto"}, {"id": "merc-longe", "nome": "Longe"}, {"id": "merc-ignorada", "nome": "Ignorada"},
            {"id": "merc-mantida", "nome": "Mantida"}, {"id": "merc-sem-loja", "nome": "Sem loja"}, {"id": "merc-atacado-norte", "nome": "Atacado Norte"}, "y"],
            "lojas": [{"rede": "merc-perto", "distancia_km": 1.0}, {"rede": "merc-longe", "distancia_km": 2.5}, {"rede": "merc-ignorada", "distancia_km": 1.0},
                      {"rede": "merc-mantida", "distancia_km": 9.0}, {"rede": "merc-atacado-norte", "distancia_km": 1.5}, "z"]},
            {"id": "farmacias", "redes": [{"id": "farm-x", "nome": "X"}], "lojas": [{"rede": "farm-x", "distancia_km": 1}]}],
            "lista": [{"produto": "Leite", "precos": {"merc-perto": 5.0, "merc-longe": 4.0, "merc-ignorada": 3.0, "merc-mantida": 4.5,
                                                      "merc-sem-loja": 2.0, "farm-x": 1.0, "merc-desconhecida": 1.5,
                                                      "merc-atacado-norte": {"preco": 6.0, "clube": 4.2}}}]})
        items = json.loads(S.export_data("json")[0])["lista"]
        self.assertEqual([i["produto"] for i in items], ["Leite", "Café"], "sem nome: fica de fora")
        milk = items[0]
        self.assertEqual([(p["loja"], p["preco"]) for p in milk["precos"]], [("Atacado Norte", 4.2), ("Mantida", 4.5), ("Perto", 5.0)],
                         "raio inválido: 2 km; sem a longe, a ignorada, a sem loja, a de categoria desmarcada e a desconhecida; clube do sócio")
        self.assertEqual((milk["compras"], milk["compra_a_cada_dias"], milk["economia"]), (["2026-10-01", "2026-10-03", "2026-10-08"], 4, 0.8))
        self.assertEqual((items[1]["precos"], items[1]["mais_barato"], items[1]["compra_a_cada_dias"]), ([], None, None))


class StoreCategory(Base):
    def test_loja_do_bairro_e_online(self):
        S = self.S
        S.write_json(S.OFFERS, {"categorias": [
            {"id": "mercados", "redes": [{"id": "merc-atacado-norte", "nome": "Atacado Norte"}, {"id": "merc-longe", "nome": "Mercado Longe"},
                                         {"id": "merc-sem", "nome": "Sem Endereço"}],
             "lojas": [{"rede": "merc-atacado-norte", "distancia_km": 4.2}, {"rede": "merc-longe", "distancia_km": 12}, {"rede": "merc-sem", "distancia_km": None}]},
            {"id": "online", "redes": [{"id": "onli-amazon", "nome": "Amazon"}], "lojas": [{"rede": "onli-amazon", "distancia_km": 1}]}]})
        near = S.nearby_stores_cat({"raio_km": 5})
        self.assertEqual(near, {"atacado norte": "mercados"})
        self.assertEqual(S.store_category("Atacado Norte", near), "mercados")
        self.assertEqual(S.store_category("Atacado Norte", near), "mercados", "pelo nome da rede")
        self.assertEqual(S.store_category("Sem Endereço", near), "online", "sem localização = online")
        self.assertEqual(S.store_category("Mercado Longe", near), "online", "fora do raio entrega")


class InternetAddresses(Base):
    """A revisão completa de 9/12: o site da loja, o encarte, o sitemap e as páginas de produto só abrem na internet; cada
    redirecionamento é conferido de novo (só http e https) e a conexão vai no IP conferido."""

    def setUp(self):
        super().setUp()

        class Store(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith("/ir?"):
                    self.send_response(302)
                    self.send_header("Location", self.server.destinations[int(self.path[4:])])
                    self.end_headers()
                    return
                body = ("oi " + (self.headers.get("Host") or "")).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Store)
        self.srv.destinations = []
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.port = self.srv.server_address[1]
        self.S.LOCAL_TEST_NETWORK = False  # aqui, como na casa: a rede da casa não abre

    def go_to(self, base, to):
        """Um endereço da loja que manda para outro."""
        self.srv.destinations.append(to)
        return f"{base}/ir?{len(self.srv.destinations) - 1}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        super().tearDown()

    def test_so_a_internet(self):
        S = self.S
        for u in (f"http://127.0.0.1:{self.port}/ok", "http://10.0.0.5/", "http://169.254.169.254/latest/meta-data",
                  "http://192.168.0.1/", "http://[::1]/", "https://10.0.0.5/"):
            with self.assertRaisesRegex(S.BlockedAddress, "não é um endereço da internet", msg=u):
                S.download(u, 1000, timeout=3)
        with self.assertRaisesRegex(S.BlockedAddress, "não achei o endereço"):
            S.download("http://nao-existe.invalid/", 1000, timeout=3)
        with self.assertRaises(S.BlockedAddress):
            S.download("http://loja:abc/", 1000, timeout=3)
        with self.assertRaisesRegex(S.BlockedAddress, "só http e https"):
            S.download("file:///etc/passwd", 1000)
        with self.assertRaises(S.BlockedAddress):
            S.http_json("http://10.0.0.5/api/checkout/pub/regions")
        with self.assertRaises(S.BlockedAddress):
            S.answer_page(f"http://127.0.0.1:{self.port}/ok")

    def test_cada_redirecionamento_conferido(self):
        S = self.S
        base = f"http://127.0.0.1:{self.port}"
        real = S.checked_ips

        def only_the_store(host, port):  # a loja de mentira vale como da internet; o resto, a conta de verdade
            return ["127.0.0.1"] if port == self.port else real(host, port)
        with unittest.mock.patch.object(S, "checked_ips", side_effect=only_the_store):
            self.assertEqual(S.download(base + "/ok", 1000)[0], f"oi 127.0.0.1:{self.port}".encode())
            self.assertEqual(S.download(self.go_to(base, base + "/ok"), 1000)[0],
                             f"oi 127.0.0.1:{self.port}".encode(), "um redirecionamento para a internet abre")
            for to in ("http://10.1.2.3/painel", "http://192.168.1.1/", "ftp://10.0.0.1/x"):
                with self.assertRaises(S.BlockedAddress, msg=to):
                    S.download(self.go_to(base, to), 1000, timeout=3)
            with self.assertRaises(urllib.error.HTTPError, msg="o urllib já recusa o file"):
                S.download(self.go_to(base, "file:///etc/passwd"), 1000, timeout=3)
            with self.assertRaises(S.BlockedAddress):
                S.answer_page(self.go_to(base, "http://10.1.2.3/"))


if __name__ == "__main__":
    unittest.main()

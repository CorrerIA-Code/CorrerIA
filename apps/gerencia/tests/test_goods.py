"""house_goods.py: os bens do InventarIA, depreciados por categoria (só lê; nada muda lá)."""
import json
import os
import time
import unittest
from datetime import date

from tests.base import FakeServer, temp_folder
from tests.fakes import closed_port
from services import house_goods

ITEMS = [
    {"nome": "Televisão", "categoria": "eletronicos", "comodo": "sala", "valor": 3000, "valor_em": "2025-11-02"},
    {"nome": "Sofá", "categoria": "moveis", "comodo": "sala", "valor": 2000, "valor_em": "2026-11-02"},
    {"nome": "Carro", "categoria": "veiculos", "comodo": "", "valor": 50000, "valor_em": "2024-11-02"},
    {"nome": "Quadro", "categoria": "nova", "comodo": "quarto", "valor": 100, "valor_em": "sem data"},
    {"nome": "Sem valor", "categoria": "moveis", "valor": 0},
    {"nome": "Negativo", "categoria": "moveis", "valor": -5},
]


class TestRatesAndValue(unittest.TestCase):
    def test_taxas_padrao_e_ajustes(self):
        t = house_goods.rates({})
        self.assertEqual((t["imoveis"], t["veiculos"], t["eletronicos"], t["vestuario"]), (0, 15, 20, 25))
        t = house_goods.rates({"bens_taxas": {"moveis": "12.5", "imoveis": -3, "x": 500, "y": -90, "z": "abc", "w": None}})
        self.assertEqual((t["moveis"], t["imoveis"], t["x"], t["y"]), (12.5, -3, 100, -50))
        self.assertNotIn("z", t)
        self.assertNotIn("w", t)
        self.assertEqual(house_goods.rates(None)["outros"], 10)

    def test_valor_hoje(self):
        self.assertAlmostEqual(house_goods.today_value(1000, "2025-11-02", 20, today=date(2026, 11, 2)), 1000 * 0.8 ** (365 / 365.25))
        self.assertEqual(house_goods.today_value(1000, "data ruim", 20), 1000)
        self.assertEqual(house_goods.today_value(1000, "2030-01-01", 20, today=date(2026, 11, 2)), 1000, "data no futuro: não perde")
        self.assertAlmostEqual(house_goods.today_value(1000, "2024-11-02T10:00:00", -10, today=date(2026, 11, 2)), 1000 * 1.1 ** (730 / 365.25), msg="taxa negativa: valoriza")


class TestSummary(unittest.TestCase):
    def setUp(self):
        self.data = {"itens": ITEMS, "comodos": {"sala": "Sala", "quarto": "Quarto"}, "categorias": dict(house_goods.DEFAULT_NAMES, nova="Nova"),
                      "versao": "1.17.0", "lido_em": "2026-11-02T10:00:00"}
        self.r = house_goods.summary(self.data, {"bens_taxas": {"veiculos": 10}}, today=date(2026, 11, 2))

    def test_totais(self):
        r = self.r
        self.assertEqual((r["ok"], r["n"], r["registrado"], r["versao"]), (True, 4, 55100, "1.17.0"))
        tv = 3000 * 0.8 ** (365 / 365.25)
        car = 50000 * 0.9 ** (730 / 365.25)
        self.assertAlmostEqual(r["hoje"], round(tv + 2000 + car + 100, 2), places=1)
        self.assertAlmostEqual(r["perde_ano"], round(tv * 0.2 + 2000 * 0.1 + car * 0.1 + 100 * 0.1, 2), places=1)

    def test_categorias_e_comodos(self):
        cats = {c["id"]: c for c in self.r["categorias"]}
        self.assertEqual(cats["veiculos"]["taxa"], 10, "a taxa ajustada")
        self.assertEqual(cats["nova"]["taxa"], 10, "categoria nova: 10% ao ano")
        self.assertEqual(cats["moveis"]["n"], 1, "sem valor não conta")
        self.assertEqual(self.r["categorias"][0]["id"], "veiculos", "a maior primeiro")
        coms = {c["id"]: c for c in self.r["comodos"]}
        self.assertEqual(coms[""]["nome"], "Sem cômodo")
        self.assertEqual(coms["sala"]["n"], 2)
        self.assertNotIn("registrado", coms["sala"])

    def test_maiores_e_todas(self):
        self.assertEqual([m["nome"] for m in self.r["maiores"]], ["Carro", "Televisão", "Sofá", "Quadro"])
        self.assertEqual(self.r["todas"][0], {"id": "imoveis", "nome": "Imóveis", "taxa": 0})
        self.assertEqual(self.r["todas"][-1]["id"], "nova")

    def test_no_maximo_10_maiores(self):
        data = dict(self.data, itens=[{"nome": f"i{k}", "categoria": "moveis", "valor": k + 1, "valor_em": "2026-11-02"} for k in range(15)])
        self.assertEqual(len(house_goods.summary(data, {}, today=date(2026, 11, 2))["maiores"]), 10)


class TestItemsToday(unittest.TestCase):
    """Todos os itens, um por um, para o Relatório de patrimônio."""

    def setUp(self):
        data = {"itens": ITEMS + [{"nome": "Valor ruim", "categoria": "moveis", "valor": "abc"}],
                 "comodos": {"sala": "Sala", "quarto": "Quarto"}, "categorias": dict(house_goods.DEFAULT_NAMES)}
        self.l = house_goods.items_today(data, {"bens_taxas": {"veiculos": 10}}, today=date(2026, 11, 2))

    def test_so_com_valor_do_maior_para_o_menor(self):
        self.assertEqual([i["nome"] for i in self.l], ["Carro", "Televisão", "Sofá", "Quadro"])

    def test_cada_item(self):
        car, tv, _sofa, board = self.l
        self.assertEqual((car["taxa"], car["categoria_nome"], car["comodo_nome"]), (10, "Veículos", ""), "a taxa ajustada; sem cômodo")
        self.assertAlmostEqual(car["hoje"], 50000 * 0.9 ** (730 / 365.25))
        self.assertEqual((tv["comodo_nome"], tv["valor"], tv["valor_em"]), ("Sala", 3000, "2025-11-02"))
        self.assertEqual((board["categoria_nome"], board["taxa"], board["hoje"]), ("nova", 10, 100), "categoria que não está na lista: o id")

    def test_soma_igual_ao_resumo(self):
        data = {"itens": ITEMS, "comodos": {}, "categorias": dict(house_goods.DEFAULT_NAMES)}
        r = house_goods.summary(data, {}, today=date(2026, 11, 2))
        self.assertAlmostEqual(sum(i["hoje"] for i in house_goods.items_today(data, {}, today=date(2026, 11, 2))), r["hoje"], places=1)

    def test_sem_itens(self):
        self.assertEqual(house_goods.items_today({}, {}), [])


class TestReading(unittest.TestCase):
    def setUp(self):
        self.folder = temp_folder()
        self.file = os.path.join(self.folder, "integracao.json")
        self._file0 = house_goods.FILE_PATH
        house_goods.FILE_PATH = self.file
        self.logs = []
        self.b = house_goods.Assets(self.logs.append)
        self.servers = []

    def tearDown(self):
        house_goods.FILE_PATH = self._file0
        for s in self.servers:
            s.close()

    def server(self, items=ITEMS, categories=None, rooms_status=200):
        body = {"itens": items, "versao": "1.17.0"}
        if categories is not None:
            body["categorias"] = categories
        s = FakeServer({"/api/integracao/itens": (200, body), "/api/integracao/comodos": (rooms_status, {"comodos": [{"id": "sala", "nome": "Sala"}]})})
        self.servers.append(s)
        return s

    def connection(self, **c):
        with open(self.file, "w", encoding="utf-8") as f:
            f.write(c.pop("_texto", None) or json.dumps(c))

    def test_o_patrimonio_conta_a_casa_grande_inteira(self):
        every = [{"id": f"i{k}", "nome": f"Livro {k}", "comodo": "sala", "categoria": "livros", "valor": 10} for k in range(4500)]
        s = self.server()
        src = lambda h: int((h.path.split("?de=") + ["0"])[1])  # noqa: E731
        s.route_list["/api/integracao/itens"] = lambda h, body: (200, {"itens": every[src(h):src(h) + 2000], "total": 4500, "versao": "1.17.0"})
        self.connection(url=s.url, chave="k")
        self.assertEqual(sum(i["valor"] for i in self.b.read()["itens"]), 45000)

    def test_sem_arquivo_ou_arquivo_ruim(self):
        self.assertIsNone(self.b.connection())
        self.connection(_texto="{não é json")
        self.assertIsNone(self.b.connection())
        self.connection(url="http://x")
        self.assertIsNone(self.b.connection(), "sem chave")
        self.connection(chave="k")
        self.assertIsNone(self.b.connection(), "sem endereço")
        self.connection(_texto="[1, 2]")
        self.assertIsNone(self.b.connection())
        with self.assertRaisesRegex(house_goods.AssetsError, "não foi encontrado"):
            self.b.read()

    def test_ler_sem_guardar(self):
        """Os aparelhos das promoções leem sem trocar o que os Bens da casa guardaram."""
        s = self.server()
        self.connection(url=s.url, chave="segredo")
        self.assertEqual(len(self.b.read(stash=False)["itens"]), len(ITEMS))
        self.assertIsNone(self.b.cache, "nada guardado")
        self.b.read()
        n = len(s.requests)
        self.b.read(stash=False)
        self.assertEqual(len(s.requests), n, "com o guardado valendo, usa ele")

    def test_le_com_a_chave_e_guarda_por_10_minutos(self):
        s = self.server(categories={"moveis": "Móveis da casa"})
        self.connection(url=s.url, chave="segredo")
        d = self.b.read()
        self.assertEqual(len(d["itens"]), len(ITEMS))
        self.assertEqual(d["comodos"], {"sala": "Sala"})
        self.assertEqual(d["categorias"], {"moveis": "Móveis da casa"})
        self.assertEqual(d["versao"], "1.17.0")
        method, full_path, hdr, _ = s.requests[0]
        self.assertEqual((method, full_path, hdr["Authorization"], hdr["X-App"]), ("GET", "/api/integracao/itens", "Bearer segredo", "GerencIA"))
        n = len(s.requests)
        self.b.read()
        self.assertEqual(len(s.requests), n, "do cache")
        self.b.read(force=True)
        self.assertEqual(len(s.requests), n * 2, "Atualizar lê de novo")

    def test_sem_categorias_usa_as_de_costume_e_sem_comodos_segue(self):
        s = self.server(rooms_status=500)
        self.connection(url=s.url, chave="k")
        d = self.b.read()
        self.assertEqual(d["categorias"], house_goods.DEFAULT_NAMES)
        self.assertEqual(d["comodos"], {})

    def test_versao_antiga_sem_valores(self):
        s = self.server(items=[{"nome": "x"}])
        self.connection(url=s.url, chave="k")
        with self.assertRaisesRegex(house_goods.AssetsError, "1.16.0 ou mais nova"):
            self.b.read()

    def test_tenta_o_outro_endereco(self):
        s = self.server()
        self.connection(url=f"http://127.0.0.1:{closed_port()}", ip_url=s.url, chave="k")
        self.assertEqual(len(self.b.read()["itens"]), len(ITEMS))

    def test_nenhum_endereco_responde(self):
        """O texto do programa («urlopen error…») vai para o registro; a tela diz só que ele não respondeu."""
        self.connection(url=f"http://127.0.0.1:{closed_port()}", chave="k")
        with self.assertRaises(house_goods.AssetsError) as e:
            self.b.read()
        self.assertEqual(str(e.exception), "O InventarIA não respondeu.")
        self.assertTrue(self.logs[0].startswith("Bens: "), self.logs)

    def test_fechado_vale_a_ultima_leitura(self):
        """Com o InventarIA fechado (uma atualização, o Home Assistant subindo), os bens não saem do Patrimônio: vale a última leitura, também depois
        de o GerencIA reabrir, com o aviso de que dia ela é."""
        file, wrote = os.path.join(self.folder, "bens_lidos.json"), []

        def write(full_path, text):
            wrote.append(full_path)
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(text)
        self.b = house_goods.Assets(self.logs.append, file, write)
        s = self.server()
        self.connection(url=s.url, chave="k")
        bom = self.b.read()
        self.b.read(force=True)
        self.assertEqual(wrote, [file], "nada mudou: não grava de novo")
        self.connection(url=f"http://127.0.0.1:{closed_port()}", chave="k")
        without = self.b.read(force=True)
        self.assertEqual(without, dict(bom, aviso="O InventarIA não respondeu.", lido_em=without["lido_em"]))
        self.assertAlmostEqual(self.b.cache[0], time.time() - house_goods.CACHE_S + 60, delta=30, msg="pergunta de novo em 1 minuto")
        self.assertEqual(self.b.read(), without, "e até lá não pergunta")
        # reaberto com ele fechado: do disco; a leitura dos aparelhos das promoções não guarda
        other = house_goods.Assets(self.logs.append, file, write)
        self.assertEqual(other.read(stash=False)["itens"], bom["itens"])
        self.assertIsNone(other.cache)
        r = house_goods.summary(other.read(), {})
        self.assertEqual((r["ok"], r["n"] > 0, r["aviso"]), (True, True, "O InventarIA não respondeu."))
        d = r["lido_em"]
        self.assertEqual(house_goods.notice_sentence(r), f"O InventarIA não respondeu: os bens da casa são os de {d[8:10]}/{d[5:7]}/{d[:4]}.")
        # voltou: os de agora, sem aviso
        s2 = self.server(items=ITEMS[:1])
        self.connection(url=s2.url, chave="k")
        d = other.read(force=True)
        self.assertEqual((len(d["itens"]), "aviso" in d, len(wrote)), (1, False, 2))
        self.assertEqual(house_goods.notice_sentence(house_goods.summary(d, {})), "")
        # o Começar do zero esquece
        other.forget()
        other.forget()
        self.connection(url=f"http://127.0.0.1:{closed_port()}", chave="k")
        with self.assertRaises(house_goods.AssetsError):
            other.read()

    def test_o_guardado_ruim_ou_sem_disco(self):
        file = os.path.join(self.folder, "bens_lidos.json")
        self.connection(url=f"http://127.0.0.1:{closed_port()}", chave="k")
        for text in ("{não é json", "[1]", '{"itens": {}, "comodos": {}, "categorias": {}}', '{"itens": [], "comodos": [], "categorias": {}}'):
            with open(file, "w", encoding="utf-8") as f:
                f.write(text)
            with self.assertRaises(house_goods.AssetsError, msg=text):
                house_goods.Assets(self.logs.append, file).read()

        def full(full_path, text):
            raise OSError(28, "No space left on device")
        s = self.server()
        self.connection(url=s.url, chave="k")
        self.assertEqual(len(house_goods.Assets(self.logs.append, file, full).read()["itens"]), len(ITEMS), "o disco cheio não tira os bens da tela")
        self.assertIn("No space left", self.logs[-1])

    def test_a_frase(self):
        self.assertEqual([house_goods.notice_sentence(x) for x in (None, {}, {"ok": True}, {"ok": False, "motivo": "x"}, {"ok": False, "fora": True})],
                         ["", "", "", "", "Sem os bens da casa: o InventarIA não respondeu."])


if __name__ == "__main__":
    unittest.main()

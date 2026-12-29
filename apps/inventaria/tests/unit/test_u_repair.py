"""Consertar ou trocar? e o carro do CronologIA na ficha. Tudo inventado."""
import json
import os
import unittest
from datetime import date, timedelta
import unittest.mock as mock

from _boot import UnitBase, server as S

from services import repair_or_replace as C
from ai import tools_inventaria as F
from assistant import values_inventaria as values  # noqa: E402

HOJE = date(2026, 12, 27)
iso = lambda n: (HOJE + timedelta(days=n)).isoformat()  # noqa: E731


class Contas(unittest.TestCase):
    def p(self, preco, **d):
        r = C.palpite(preco, d)
        return (r["acao"], r["motivo"].replace("\u00a0", " ")) if r else None

    def test_tempo_e_idade(self):
        self.assertEqual([C.tempo(n) for n in (0, 1, 7, 12, 14, 36)], ["menos de 1 mês", "1 mês", "7 meses", "1 ano", "1 ano e 2 meses", "3 anos"])
        self.assertEqual(C.idade("2024-12-28", "", HOJE), {"meses": 23, "certa": True, "desde": "2024-12-28"})
        self.assertEqual(C.idade("", "2026-05-01", HOJE), {"meses": 7, "certa": False, "desde": "2026-05-01"})
        self.assertIsNone(C.idade("", "2026-12-20", HOJE))  # cadastrado há uma semana: não diz a idade
        self.assertIsNone(C.idade("2027-01-05", "", HOJE))
        self.assertEqual([C.recente(v, HOJE) for v in (iso(-90), iso(-91), "", None)], [True, False, False, False])

    def test_a_garantia_vem_antes(self):
        gar = {"ate": "2027-03-01", "dias": 64}
        self.assertEqual(self.p(900, garantia=gar, novo={"valor": 500})[0], "garantia")
        self.assertIn("devolver para a loja até 02/01/2027", self.p(50, garantia=gar, prazo={"tipo": "devolver", "ate": "2027-01-02"})[1])
        self.assertIn("reclamar de defeito", self.p(50, garantia={"ate": "2026-01-01", "dias": -360}, prazo={"tipo": "defeito", "ate": "2027-02-02"})[1])
        self.assertEqual(self.p(50, servico={"quem": "Carla", "ate": "2027-01-10"}), ("servico", "O serviço de Carla tem garantia até 10/01/2027, se o problema for o mesmo."))

    def test_contra_um_novo(self):
        novo, velho, moco = {"valor": 1000}, {"meses": 70, "certa": True}, {"meses": 20, "certa": True}
        self.assertEqual(self.p(1200, novo=novo), ("trocar", "O conserto custa mais do que um novo."))
        self.assertEqual(self.p(1000, novo=novo), ("trocar", "O conserto custa o mesmo que um novo."))
        self.assertEqual(self.p(600, novo=novo, vida=10, idade=velho), ("trocar", "O conserto custa 60% de um novo, e o item já passou da metade do que costuma durar: uns 10 anos."))
        self.assertEqual(self.p(600, novo=novo), ("trocar", "O conserto custa 60% de um novo: mais da metade."))
        self.assertEqual(self.p(600, novo=novo, vida=10, idade={"meses": 20, "certa": False})[0], "trocar")  # pelo menos 20 meses não quer dizer novo
        self.assertEqual(self.p(600, novo=novo, vida=10, idade=moco), ("consertar", "O conserto custa 60% de um novo, mas o item tem só 1 ano e 8 meses. O comum é durar uns 10 anos."))
        self.assertEqual(self.p(400, novo=novo, gasto={"valor": 700}), ("trocar", "Somando os R$ 700 já gastos, os consertos passam do preço de um novo."))
        self.assertEqual(self.p(500, novo=novo, vida=10, idade=velho), ("consertar", "O conserto custa 50% de um novo."))
        self.assertEqual(self.p(1, novo=novo)[1], "O conserto custa menos de 1% de um novo.")

    def test_sem_um_novo_contra_o_usado(self):
        self.assertEqual(self.p(300, usado={"valor": 200}), ("trocar", "O conserto custa mais do que o item vale usado."))
        self.assertEqual(self.p(200, usado={"valor": 200}), ("trocar", "O conserto custa o mesmo que o item vale usado."))
        self.assertEqual(self.p(50, usado={"valor": 200}), ("consertar", "O conserto custa 25% do que o item vale usado."))
        self.assertIsNone(self.p(50))


class NoServidor(UnitBase):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(S, "news_today", lambda: HOJE)
        p.start()
        self.addCleanup(p.stop)
        self.store.settings["garantia"] = True

    def novo_item(self, **k):
        return self.store.create_items([{"name": "Lava e seca", "room": "sala", "cat": "utilidades", "qty": "1", **k}], "Ana")[0]

    def test_junta_so_o_que_sabe(self):
        it = self.novo_item(value=1200, details="Nota fiscal · Loja Aurora · 10/03/2018")
        with mock.patch.object(S, "resolvia_consertos", lambda i: [{"nome": "Carla", "valor": 180, "data": iso(-30), "garantia": iso(-1)}, {"nome": "Beto", "valor": None, "data": iso(-60), "garantia": ""}]):
            r = S.conserto_de(it["id"], 600)
        self.assertEqual((r["usado"], r["novo"], r["garantia"], r["prazo"], r["servico"]), ({"valor": 1200.0, "de": "item", "em": ""}, None, None, None, None))
        self.assertEqual((r["idade"], r["gasto"], r["vida"]), ({"meses": 105, "certa": True, "desde": "2018-03-10"}, {"valor": 180, "vezes": 1}, 10))
        self.assertEqual(r["palpite"]["acao"], "consertar")
        self.assertIsNone(S.conserto_de(it["id"])["palpite"])  # sem o preço do conserto, só os números

    def test_o_valor_de_uma_unidade_e_a_garantia(self):
        it = self.novo_item(value=900, qty="3", warranty=iso(10))
        r = S.conserto_de(it["id"], 100)
        self.assertEqual((r["usado"]["valor"], r["garantia"], r["palpite"]["acao"]), (300.0, {"ate": iso(10), "dias": 10}, "garantia"))
        self.store.settings["garantia"] = False
        self.assertEqual(S.conserto_de(it["id"], 100)["garantia"], None)

    def test_o_preco_de_um_novo_da_pesquisa(self):
        it = self.novo_item(value=1200)
        with mock.patch.object(S, "mercado_ligado", lambda: True):
            self.assertTrue(S.conserto_de(it["id"])["pesquisar"])
            for em, novo in ((iso(-10), {"valor": 2500.0, "em": iso(-10)}), (iso(-120), None)):  # um preço de quatro meses atrás não vale mais
                S.write_json_atomic(S.MERC_FILE, {it["id"]: {"at": em + "T10:00:00", "sig": S.item_sig(S.STORE.item(it["id"])), "preco_medio": 800.0, "preco_novo": 2500.0}})
                r = S.conserto_de(it["id"])
                self.assertEqual((r["novo"], r["pesquisar"], r["usado"]["de"]), (novo, not novo, "mercado" if novo else "item"))
        with mock.patch.object(S, "mercado_ligado", lambda: False):
            r = S.conserto_de(it["id"])
            self.assertEqual((r["novo"], r["pesquisar"]), (None, False))

    def test_how_long_each_type_lasts(self):
        """O número que a casa põe vale na hora no palpite e na ferramenta, vai no arquivo e sai com o Voltar ao número de sempre."""
        it = self.novo_item(cat="moveis", arrived="2020-12-27")
        with mock.patch.object(S, "mercado_ligado", lambda: True):
            S.write_json_atomic(S.MERC_FILE, {it["id"]: {"at": iso(-1) + "T10:00:00", "sig": S.item_sig(S.STORE.item(it["id"])), "preco_medio": 300.0, "preco_novo": 1000.0}})
            self.assertEqual((S.conserto_de(it["id"], 600)["vida"], S.conserto_de(it["id"], 600)["palpite"]["acao"]), (10, "trocar"))
            self.store.update_cat("moveis", {"anos": 20})
            self.assertEqual((S.conserto_de(it["id"], 600)["vida"], S.conserto_de(it["id"], 600)["palpite"]["acao"]), (20, "consertar"))
        self.assertEqual(next(c for c in self.store.check_inventory(json.loads(json.dumps(self.store.data)))["cats"] if c["id"] == "moveis")["anos"], 20, "vai no Exportar e no backup")
        self.assertEqual(self.store.update_cat("moveis", {"name": "Móveis da casa"})["anos"], 20, "mudar o nome não mexe nos anos")
        self.assertNotIn("anos", self.store.update_cat("moveis", {"anos": None}))
        self.assertEqual(self.store.update_cat("veiculos", {"anos": 8})["anos"], 8, "uma categoria fixa também")
        for wrong in (0, 101, -1, "20", 2.5, True):
            with self.subTest(wrong), self.assertRaisesRegex(S.ApiError, "de 1 a 100 anos"):
                self.store.update_cat("moveis", {"anos": wrong})
        for cid in ("imoveis", "c-limpeza"):
            with self.subTest(cid), self.assertRaises(S.ApiError):
                self.store.update_cat(cid, {"anos": 5})

    def test_a_category_made_in_the_house(self):
        cat = self.store.create_cat({"name": "Ferramentas"})
        it = self.novo_item(cat=cat["id"], value=100)
        self.assertEqual(S.conserto_de(it["id"])["vida"], 0)
        self.assertIn("Dura 12 anos.", F.chamar("categoria", {"acao": "mudar", "nome": "Ferramentas", "anos": 12}, "Ana"))
        self.assertEqual(S.conserto_de(it["id"])["vida"], 12)
        self.assertEqual(json.loads(F.chamar("opcoes", {}, "Ana"))["quanto_dura_em_anos"]["Ferramentas"], 12)
        self.assertIn("olha só os preços", F.chamar("categoria", {"acao": "mudar", "nome": "Ferramentas", "anos": 0}, "Ana"))
        self.assertIn("Dura 5 anos, o número de sempre.", F.chamar("categoria", {"acao": "mudar", "nome": "Eletrônicos", "anos": 0}, "Ana"))
        self.assertEqual(C.palpite(600, {"novo": {"valor": 1000}, "vida": 1, "idade": {"meses": 5, "certa": True}})["motivo"].split(". ")[1], "O comum é durar 1 ano.")

    def test_a_mesma_busca_traz_o_preco_de_um_novo(self):
        self.assertEqual(S.merc_clean({"preco_medio": 100, "preco_novo": "R$ 1.250,00"})["preco_novo"], 1250.0)
        self.assertNotIn("preco_novo", S.merc_clean({"preco_medio": 100, "preco_novo": 0}))
        self.assertIn('"preco_novo"', S.merc_prompt({"name": "Lava e seca", "cat": "utilidades"}))

    def test_nao_vale_para_consumivel_nem_imovel(self):
        self.store.settings.update(bens=True, consumiveis=True)
        cons = self.store.create_room({"kind": "consumiveis"})
        c = self.store.create_items([{"name": "Detergente", "room": cons["id"]}], "Ana")[0]
        for iid, st in ((c["id"], 400), (self.novo_item(name="Apartamento", cat="imoveis")["id"], 400), ("nada-001", 404)):
            with self.assertRaises(S.ApiError) as e:
                S.conserto_de(iid, 10)
            self.assertEqual(e.exception.status, st)

    def test_a_ferramenta_diz_o_mesmo(self):
        it = self.novo_item(value=1200, warranty=iso(-5), details="Nota fiscal · Loja Aurora · 10/03/2018")
        r = json.loads(F.chamar("consertar_ou_trocar", {"id": it["id"], "preco_conserto": 300}, "Ana"))
        self.assertEqual((r["vale_usado"], r["idade"], r["garantia_ate"], r["palpite"]), (1200.0, "8 anos e 9 meses", iso(-5), {"o_que": "consertar", "motivo": "O conserto custa 25% do que o item vale usado."}))
        for v in (0, "300", True, None):
            with self.assertRaises(values.ErroFerramenta):
                F.chamar("consertar_ou_trocar", {"id": it["id"], "preco_conserto": v}, "Ana")
        nada = self.novo_item(name="Quadro")
        self.assertIn("não há com o que comparar", json.loads(F.chamar("consertar_ou_trocar", {"id": nada["id"], "preco_conserto": 5}, "Ana"))["palpite"])


CARRO = {"nome": "Onix Prata", "nomes": ["Onix Prata", "Carro novo"], "km": 48230, "em": "2026-12-21", "por_mes": 900, "medido": True, "manutencoes": [
    {"nome": "Alinhamento", "data": "2027-07-01T00:00", "por": "tempo", "cada_km": None, "limite_km": None, "cada": "1 ano"},
    {"nome": "Troca de óleo", "data": "2027-02-24", "por": "km", "cada_km": 10000, "limite_km": 50000, "cada": "10.000 km"},
    {"nome": "Sem data", "data": "", "por": "tempo", "limite_km": None}, "lixo", {"nome": ""}]}


class Carro(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["bens"] = True
        self.arq = os.path.join(S.DATA_DIR, "cronologia", "integracao.json")
        os.makedirs(os.path.dirname(self.arq), exist_ok=True)
        for alvo, v in (("CRONOLOGIA_ARQ", self.arq), ("_cr", {"mtime": None, "info": None})):
            p = mock.patch.object(S, alvo, v)
            p.start()
            self.addCleanup(p.stop)
        self.bens = self.store.create_room({"kind": "bens"})["id"]

    def publica(self, carros, **k):
        with open(self.arq, "w", encoding="utf-8") as f:
            json.dump({"app": "CronologIA", "carros": carros, **k}, f)
        S._cr["mtime"] = None

    def novo(self, nome, room=None, cat="veiculos"):
        return self.store.create_items([{"name": nome, "room": room or self.bens, "cat": cat}], "Ana")[0]

    def test_o_carro_do_mesmo_nome(self):
        it, casa, brinquedo = self.novo("onix prata"), self.novo("Onix Prata", cat="imoveis"), self.novo("Onix Prata", "sala", "colecao")
        self.assertEqual(S.cronologia_carros(), {})
        self.publica([CARRO, {"nome": ""}, None])
        self.assertEqual(sorted(S.cronologia_carros()), [it["id"]])  # o veículo, e não a miniatura nem o imóvel
        c = S.carro_de(it["id"])
        self.assertEqual((c["km"], c["em"], c["por_mes"], [(m["nome"], m["data"], m["por"]) for m in c["manutencoes"]]),
                         (48230, "2026-12-21", 900, [("Troca de óleo", "2027-02-24", "km"), ("Alinhamento", "2027-07-01", "tempo")]))
        self.assertNotIn("nomes", c)
        self.assertIsNone(S.carro_de(casa["id"]) or S.carro_de(brinquedo["id"]))
        r = json.loads(F.chamar("ver_item", {"id": it["id"]}, "Ana"))
        self.assertEqual((r["carro"]["km"], r["carro"]["km_em"], r["carro"]["manutencoes"][0]), (48230, "2026-12-21", {"nome": "Troca de óleo", "data": "2027-02-24", "limite_km": 50000, "cada": "10.000 km"}))

    def test_o_nome_de_antes_so_se_o_de_agora_nao_achou(self):
        antigo, atual = self.novo("Carro novo"), self.novo("Onix Prata")
        self.publica([CARRO])
        self.assertEqual(sorted(S.cronologia_carros()), [atual["id"]])
        self.store.update_item(atual["id"], {"name": "Moto azul"}, "Ana")
        self.assertEqual(sorted(S.cronologia_carros()), [antigo["id"]])

    def test_publicado_errado_nao_derruba(self):
        self.novo("Onix Prata")
        for ruim in ("x", {"a": 1}, [1, "b"], [{"nome": "Onix Prata", "nomes": 3, "km": "muitos", "em": 7, "manutencoes": "x"}]):
            self.publica(ruim)
            S.cronologia_carros()
        self.assertEqual(list(S.cronologia_carros().values())[0]["km"], None)

    def test_o_painel_pelo_endereco(self):
        self.publica([CARRO])
        self.assertIsNone(S.cronologia_painel())
        cor = os.path.join(os.path.dirname(self.arq), "correria.json")
        for url, painel in (("http://a1b2c3d4-cronologia:8099", "/app/a1b2c3d4_cronologia"), ("http://192.168.0.9:8099", None), (7, None)):
            with open(cor, "w", encoding="utf-8") as f:
                json.dump({"url": url}, f)
            self.assertEqual(S.cronologia_painel(), painel)
        os.remove(cor)
        self.publica([CARRO], painel="/app/x_cronologia")
        self.assertEqual(S.cronologia_painel(), "/app/x_cronologia")


if __name__ == "__main__":
    unittest.main()

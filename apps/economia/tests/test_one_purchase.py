"""Uma compra é anotada e desfeita por uma função só, e guarda quantos vieram (A lista 74, a Engenharia 1 e 12). A tela junta as mudanças, e o servidor recusa a
versão velha. Casa inventada."""
import random
import unittest
from datetime import datetime, timedelta

from page_functions import HAS_NODE, on_screen
from support import Scenario

TODAY = "2026-11-02"
SOAP = "Sabão em pó"


def day(n):
    return (datetime(2026, 11, 2) + timedelta(days=n)).strftime("%Y-%m-%d")


class OnePurchase(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def house(self, item=None, **kw):
        self.config(**{"lista": [{"produto": SOAP, "compras": [day(-60), day(-30)], **(item or {})}], "correria": True, **kw})
        return self.S.load_config()

    def item(self):
        return self.S.load_config()["lista"][0]

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def test_a_casa_de_antes_ve_os_mesmos_numeros(self):
        """Sem o `levou`, cada compra vale uma unidade: o ritmo é a média dos intervalos, como sempre foi."""
        rhythm = self.S.pace({"compras": [day(-60), day(-30), day(0)]})
        self.assertEqual(rhythm, {"media": 30, "volta": day(30)})
        self.assertIsNone(self.S.pace({"compras": [day(-3)]}))
        self.assertIsNone(self.S.pace({"produto": SOAP}))
        self.assertEqual(self.S.restock_next({"desde": TODAY, "cada": 1, "unidade": "mes"}), "2026-12-02")

    def test_tres_duram_tres_vezes_mais(self):
        self.house({"qtd": 3}, reposicao=[{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": day(-30)}])
        text = self.uses("comprei", produto=SOAP)
        self.assertEqual(self.item()["levou"], {TODAY: {"n": 3}})
        self.assertIn("deve acabar em 90 dia(s)", text)
        self.assertIn(f"volta em {self.S.br_date(day(90))}", text)
        # a compra seguinte acerta a conta: os 3 duraram 60 dias, e não 90
        cfg = self.S.load_config()
        cfg["lista"][0]["compras"].append(day(60))
        self.assertEqual(self.S.pace(cfg["lista"][0]), {"media": 40, "volta": day(60 + 24)}, "120 dias para 5 sabões: 24 cada um")

    def test_o_pacote_maior_dura_mais(self):
        self.house({"escolha": {"rede": "sol", "q": 5, "q_base": 1, "obs": "5 kg"}})
        self.uses("comprei", produto=SOAP)
        self.assertEqual(self.item()["levou"], {TODAY: {"x": 5}})
        self.assertEqual(self.S.pace(self.item())["volta"], day(150))

    def test_o_vendido_por_peso_e_uma_compra(self):
        self.house({"qtd": 2})
        self.uses("comprei", produto=SOAP, quantidade="0,532", preco_pago=10)
        self.assertNotIn("levou", self.item(), "0,532 kg não é meia compra")

    def test_desfazer_devolve_tudo_o_que_a_compra_mudou(self):
        """Erros 103 e 110: o A cada volta ao de antes, e o preço dito junto sai do gasto e dos preços pagos."""
        self.house(opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Semanal"}], reposicao=[{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": day(-30)}])
        cfg = self.S.load_config()
        cfg["lista"][0].update(qtd=2, listas=["sem"])
        self.S.write_config(cfg)
        before = self.S.load_config()
        self.uses("comprei", produto=SOAP, dura_dias=10, preco_pago=20, loja="Mercado Sol")
        bought = self.S.load_config()
        self.assertEqual({k: bought["reposicao"][0][k] for k in ("cada", "desde", "vezes")}, {"cada": 10, "desde": TODAY, "vezes": 2})
        self.assertEqual(self.S.expenses_read()["dias"][TODAY][0]["total"], 20)
        self.assertEqual(self.uses("comprei", produto=SOAP, desfazer=True), f"Desfeita a compra de {SOAP}: volta a faltar. O preço saiu do gasto.")
        after = self.S.load_config()
        for field in ("lista", "listas", "reposicao"):
            self.assertEqual(after[field], [{"comprados": [], **x} if field == "listas" else x for x in before[field]], field)
        self.assertNotIn(TODAY, self.S.expenses_read()["dias"])
        self.assertEqual(self.S.paid_for(SOAP), [])

    def test_desfazer_tira_da_reposicao_o_que_a_compra_criou(self):
        self.house()
        self.uses("comprei", produto=SOAP, dura_dias=10)
        self.assertEqual(len(self.S.load_config()["reposicao"]), 1)
        self.uses("comprei", produto=SOAP, desfazer=True)
        self.assertEqual(self.S.load_config()["reposicao"], [])

    def test_a_compra_antiga_nao_volta_a_reposicao_no_tempo(self):
        """Erro 11: contar à IA uma compra de antes só guarda o dia."""
        self.house({"compras": [day(-60), day(-5)]}, reposicao=[{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": day(-5)}])
        self.uses("comprei", produto=SOAP, data=day(-20))
        cfg = self.S.load_config()
        self.assertEqual((cfg["reposicao"][0]["desde"], cfg["lista"][0]["compras"]), (day(-5), [day(-60), day(-20), day(-5)]))

    def test_o_historico_guarda_a_quantidade_e_a_loja_escolhida(self):
        """Erro 102: tirar e pôr de volta não perde a quantidade, a escolha nem quantos vieram em cada compra."""
        kept = {"qtd": 2, "escolha": {"rede": "sol", "q": None, "obs": ""}, "levou": {day(-30): {"n": 2}}, "setor": "mercados"}
        self.house(kept)
        self.uses("tirar_da_lista", produto=SOAP)
        self.assertEqual({k: self.S.load_config()["historico"][0][k] for k in kept}, kept)
        self.uses("por_na_lista", produto=SOAP)
        item = self.item()
        self.assertEqual({k: item[k] for k in kept}, kept)
        self.assertEqual((item["compras"], self.S.load_config()["historico"]), ([day(-60), day(-30)], []))

    def test_o_item_que_volta_pela_ia_espera_o_preco_novo(self):
        """Erro 107: a mesma marca da tela deixa de fora o preço de antes."""
        self.house()
        self.offers({"versao": 2, "gerado_em": "2026-11-01T10:00:00+00:00", "categorias": [{"id": "mercados", "redes": [{"id": "sol", "nome": "Mercado Sol"}], "lojas": [{"rede": "sol", "distancia_km": 1}]}],
                     "lista": [{"produto": SOAP, "precos": {"sol": 10}, "vistos": {"sol": {"em": "2026-11-01T10:00:00+00:00"}}}]})
        self.assertEqual(self.S.list_data()[0][0]["mais_barato"]["preco"], 10)
        self.uses("tirar_da_lista", produto=SOAP)
        self.uses("por_na_lista", produto=SOAP)
        self.assertIsNone(self.S.list_data()[0][0]["mais_barato"])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class ScreenAndServer(Scenario):
    def setUp(self):
        super().setUp()
        self.today = self.S.today_br()

    def ago(self, n):
        return (datetime.strptime(self.today, "%Y-%m-%d") - timedelta(days=n)).strftime("%Y-%m-%d")

    def test_o_ritmo_e_o_mesmo(self):
        """Erro 88 e A lista 74: em casas sorteadas, a tela e o servidor dizem o mesmo intervalo e o mesmo dia."""
        rnd = random.Random(88)
        items = []
        for k in range(200):
            days = sorted({self.ago(rnd.randint(0, 90)) for _ in range(rnd.randint(1, 6))})
            taken = {d: p for d in days if (p := {f: v for f, v in (("n", rnd.choice([1, 1, 2, 3])), ("x", rnd.choice([1, 1, 0.5, 5]))) if v != 1})}
            items.append({"produto": f"Produto {k}", "compras": days, **({"levou": taken} if taken else {})})
        cfg = self.config(lista=items)
        screen = on_screen({"cfg": cfg, "run": "state.lista.map(function(it){ var r = pace(it); return [r.media || null, r.dias]; })"})[0]
        for item, (media, left) in zip(items, screen, strict=True):
            rhythm = self.S.pace(item)
            self.assertEqual([media, left], [rhythm["media"], self.S.pace_info(item)[0]] if rhythm else [None, None], item)

    def test_a_reposicao_volta_no_mesmo_dia(self):
        rnd, items = random.Random(74), []
        for k in range(120):
            items.append({"id": f"r{k:04d}", "nome": f"Produto {k}", "cada": rnd.randint(1, 40), "unidade": rnd.choice(["dia", "semana", "mes"]), "desde": self.ago(rnd.randint(0, 60)),
                          **({"vezes": v} if (v := rnd.choice([1, 1, 2, 3, 1.5, 0.5])) != 1 else {})})
        cfg = self.config(reposicao=items)
        screen = on_screen({"cfg": cfg, "run": "state.reposicao.map(function(r){ return [r.nome, restockUpcoming(r)]; })"})[0]
        self.assertEqual(screen, [[r["nome"], self.S.restock_next(r)] for r in items])

    def test_a_compra_da_tela_guarda_quantos_vieram(self):
        cfg = self.config(lista=[{"produto": SOAP, "qtd": 3}], reposicao=[{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": self.ago(40)}])
        run = "(function(){ purchaseToday([state.lista[0]]); return [state.lista[0].levou, state.reposicao[0].vezes, state.reposicao[0].desde]; })()"
        self.assertEqual(on_screen({"cfg": cfg, "run": run})[0], [{self.today: {"n": 3}}, 3, self.today])

    def merged(self, base, mine, theirs):
        keep = {"lista": [], "historico": [], "reposicao": [], "listas": []}
        sides = [self.config(**{**keep, **x}) for x in (base, mine, theirs)]
        run = """(function(){ var s = %s.map(function(c){ return backup(normalizes(c)); });
          setBASE(s[0]); setState(normalizes(s[1])); mergeWith(s[2]);
          return {lista: backup(state.lista), historico: backup(state.historico), reposicao: backup(state.reposicao)}; })()""" % self.S.json.dumps(sides)
        return on_screen({"cfg": sides[0], "run": run})[0]

    def test_a_compra_dita_a_ia_nao_traz_de_volta_o_item_tirado(self):
        """Erro 4: a compra vai para o Histórico do item, e a lista fica como a pessoa deixou."""
        item = {"produto": SOAP, "compras": [self.ago(30)], "qtd": 2}
        m = self.merged({"lista": [item]}, {"historico": [{**item, "saiu": self.today}]}, {"lista": [{**item, "compras": [self.ago(30), self.today], "levou": {self.today: {"n": 2}}}]})
        self.assertEqual(m["lista"], [])
        self.assertEqual((m["historico"][0]["compras"], m["historico"][0]["levou"]), ([self.ago(30), self.today], {self.today: {"n": 2}}))

    def test_o_a_cada_mudado_na_tela_fica(self):
        """Erro 3: a compra dita à IA recomeça a contagem, e o intervalo que a pessoa acabou de mudar vale."""
        r = {"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": self.ago(30)}
        m = self.merged({"reposicao": [r]}, {"reposicao": [{**r, "cada": 20}]}, {"reposicao": [{**r, "desde": self.today}]})
        self.assertEqual({k: m["reposicao"][0][k] for k in ("cada", "desde")}, {"cada": 20, "desde": self.today})

    def test_duas_pessoas_compram_e_vale_a_mais_nova(self):
        """Erro 12: a compra marcada sem sinal chega depois, mas é mais antiga."""
        r = {"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": self.ago(30)}
        m = self.merged({"reposicao": [r]}, {"reposicao": [{**r, "desde": self.ago(3), "vezes": 2}]}, {"reposicao": [{**r, "desde": self.today}]})
        self.assertEqual((m["reposicao"][0]["desde"], m["reposicao"][0].get("vezes")), (self.today, None))


if __name__ == "__main__":
    unittest.main()

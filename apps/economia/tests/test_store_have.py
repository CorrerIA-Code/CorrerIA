"""O que a casa tem numa loja: o vale que passa ali e o Só onde passa o vale do Roteiro, a carteirinha do clube, que não sai da casa, e a linha que junta tudo."""
import json
import unittest

from page_functions import WRITTEN, on_screen
from support import Scenario, category

SUN, MOON, FAR = "merc-mercado-sol", "merc-mercado-lua", "merc-atacado-estrela"
CARD = "7891000315507"
PRICES = {"Café Aurora 500 g": {SUN: 20, MOON: 15, FAR: 12}, "Leite Aurora 1 L": {SUN: 6, FAR: 4}, "Arroz Lume 5 kg": {FAR: 25}, "Pilha Norte": {MOON: 9, SUN: 11}}


class StoreHave(Scenario):
    def setUp(self):
        super().setUp()
        self.config(**self.house())
        self.of = {"versao": 2, "gerado_em": self.S.now(), "categorias": [category("mercados", [(SUN, "Mercado Sol", 0.8), (MOON, "Mercado Lua", 1.2), (FAR, "Atacado Estrela", 3)])],
                   "lista": [{"produto": n, "precos": p} for n, p in PRICES.items()]}
        self.offers(self.of)

    def house(self, **kw):
        return {"lista": [{"produto": "Café Aurora 500 g"}, {"produto": "Leite Aurora 1 L"}, {"produto": "Arroz Lume 5 kg"}, {"produto": "Pilha Norte", "escolha": {"rede": MOON}}],
                "categorias": ["mercados"], "raio_km": 5, "correria": True, "roteiro": {"paradas": 2, **kw.pop("roteiro", {})}, "clubes": [SUN], "descontos": {SUN: {"pct": 5, "como": "cartão da loja"}},
                "cupons_meus": [{"id": "meu-1", "rede": SUN, "beneficio": "R$ 10 acima de R$ 150", "criado": "2026-10-01"}, {"id": "meu-2", "rede": SUN, "beneficio": "20%", "usado": "2026-10-02", "criado": "2026-10-01"}],
                "lojas": {"vales": {SUN: ["Alimentação"], MOON: ["Alimentação", "Vale da Ana"]}, "cartoes": {SUN: {"numero": CARD}}}, **kw}

    def page(self, run, cfg=None):
        return on_screen({"cfg": cfg or self.S.load_config(), "of": self.of, "run": run})[0]

    def test_so_onde_passa_o_vale_igual_na_tela_e_no_servidor(self):
        run = "(c => [c.rec.pl.ids, c.rec.pl.total, c.semPreco.map(x => x.it.produto)])(computeRoute())"
        for voucher in ("", "Alimentação", "Vale da Ana"):
            cfg = self.config(**self.house(roteiro={"vale": voucher}))
            plan = self.S.itinerary(self.S.house_prices(), voucher=voucher)
            self.assertEqual(self.page(run, cfg), [plan["lojas"], plan["total"], [t["produto"] for t in plan["sem_preco"]]], voucher)
            if voucher:
                self.assertNotIn(FAR, plan["lojas"])
                self.assertIn("Arroz Lume 5 kg", [t["produto"] for t in plan["sem_preco"]], "o que só há no atacado que não aceita o vale")

    def test_a_loja_escolhida_que_nao_aceita_da_lugar_a_outra(self):
        cfg = self.config(**self.house(lojas={"vales": {SUN: ["Alimentação"]}}))
        plan = self.S.itinerary(self.S.house_prices(), voucher="Alimentação")
        self.assertEqual(next(x["loja"]["rede"] for x in plan["linhas"] if x["item"]["produto"] == "Pilha Norte"), SUN)
        self.assertEqual(cfg["lista"][3]["escolha"], {"rede": MOON}, "a escolha continua guardada")

    def test_o_vale_que_nenhuma_loja_aceita_mais_nao_prende_o_roteiro(self):
        cfg = self.config(**self.house(roteiro={"vale": "Refeição"}))
        self.assertEqual(self.S.vouchers.chosen(cfg), "")
        self.assertEqual(self.page("routeVoucher()", cfg), "")
        self.assertEqual(self.page("voucherNames()"), self.S.vouchers.names(cfg))

    def test_a_ia_marca_e_pergunta(self):
        self.assertIn("aceita vale Alimentação e vale Refeição", self.S.use_tool("mudar_loja", {"loja": "Atacado Estrela", "aceita_vale": ["alimentação", "Refeição"]}))
        self.assertEqual(self.S.load_config()["lojas"]["vales"][FAR], ["Alimentação", "Refeição"], "fica o nome que a casa já usa")
        said = self.S.use_tool("roteiro", {"so_vale": "alimentação"})
        self.assertIn("Só nas lojas onde passa o vale Alimentação.", said)
        with self.assertRaisesRegex(self.S.ToolError, "qual vale"):
            self.S.use_tool("roteiro", {"so_vale": "xyz"})
        self.S.use_tool("mudar_loja", {"loja": "Atacado Estrela", "aceita_vale": []})
        self.assertNotIn(FAR, self.S.load_config()["lojas"]["vales"])

    def test_a_linha_junta_tudo(self):
        self.assertEqual(self.page(f"[haveTxt('{SUN}'), haveTxt('{MOON}'), haveTxt('{FAR}')]"), ["Clube, carteirinha, 5% (cartão da loja), vale Alimentação, 1 cupom", "Vale Alimentação e Vale da Ana", ""])
        self.assertIn("Mercado Sol (Mercado, 0,8 km); a casa tem ali: clube, 5% de desconto, vale Alimentação, 1 cupom", self.S.use_tool("lojas", {}))

    def test_a_janela_traz_cada_parte(self):
        said = self.page(f"({WRITTEN})(haveHtml('{SUN}'))")
        for t in (CARD, "Trocar a carteirinha", "5%, cartão da loja", "Mudar o desconto", "Alimentação", "R$ 10 acima de R$ 150", "Novo cupom", "Já usei"):
            self.assertIn(t, said)
        self.assertNotIn(">20%<", said, "o cupom usado não é mais da casa")
        self.assertIn("Pôr a carteirinha", self.page(f"({WRITTEN})(haveHtml('{FAR}'))"))

    def test_o_numero_da_carteirinha_nao_sai_da_casa(self):
        said = [self.S.chat_context("lista")] + [self.S.use_tool(t, {}) for t in ("lista", "lojas", "roteiro", "opcoes", "agora", "cupons", "indicadores")] + [self.S.use_tool("roteiro", {"so_vale": "alimentação"})]
        self.assertFalse([t[:60] for t in said if CARD in str(t)])
        self.assertFalse([line for line in self.log if CARD in str(line)])

    def test_a_carteirinha_guardada(self):
        bad = {SUN: {"numero": f" {CARD} ", "outra": 1}, MOON: {"numero": "A-1", "qr": True}, FAR: {"numero": ""}, "x": None}
        self.assertEqual(self.page("state.lojas.cartoes", {"lojas": {"cartoes": bad}}), {SUN: {"numero": CARD}, MOON: {"numero": "A-1", "qr": True}})
        both = self.page("mergeThree({lojas:{cartoes:{a:{numero:'1'}}}}, {lojas:{cartoes:{a:{numero:'2'}}}}, {lojas:{cartoes:{a:{numero:'3', qr:true}, b:{numero:'9'}}}})")
        self.assertEqual(both, {"lojas": {"cartoes": {"a": {"numero": "2"}, "b": {"numero": "9"}}}}, "o número de um com o desenho do outro não serve")
        self.assertIn("rect", self.page(f"({WRITTEN})(cardDrawing({json.dumps({'numero': CARD})}))"))


if __name__ == "__main__":
    unittest.main()

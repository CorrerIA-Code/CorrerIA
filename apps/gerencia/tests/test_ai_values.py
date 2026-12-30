"""Os valores que a IA recebe (a Conversa, o WhatsApp e as ferramentas do CorrerIA) são os da tela, com cada opção.

Depois que a IA do InventarIA somou valores diferentes dos da tela, este arquivo confere, para cada investimento e para o patrimônio, que o que vai
para a IA (chat.resumo e as ferramentas resumo e investimentos) é a mesma conta da tela (o calc.py, espelho do app.js; o test_screen_ai_values.py
confere o app.js de verdade):

- o valor de hoje de cada investimento, corrigido pelo rendimento ou o informado (Corrigir valores pelo rendimento);
- a renda variável (estimado) e o parado não mudam; os bens perdem valor, também separados em partes;
- o patrimônio: só o seu, investido mais os bens (os seus do tipo Bens e os do InventarIA, só com Somar os bens ligado
  e o InventarIA respondendo); o dinheiro de outras pessoas fica fora; o rende por mês é só dos investimentos.

Dados inventados (Ana, Beto, Banco Azul), a data fixa."""
import json
import re
import unittest
from datetime import date

from tests.base import import_server
import_server()
from services import calc, month_dates  # noqa: E402
from ai import chat  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402

TODAY = date(2026, 11, 2)
INDICES = {"cdi": 13.65, "selic": 13.75, "ipca": 4.5, "tr": 0.1}
HOME = {"ok": True, "hoje": 25432.17, "registrado": 31000.0, "n": 7}


def investments():
    return [
        {"id": "a", "nome": "CDB Azul", "banco": "b-azul", "tipo": "cdb", "valor": 10000, "data_valor": "2026-05-04", "indexador": "cdi_pct", "taxa": 110, "liquidez": "diaria"},
        {"id": "b", "nome": "Tesouro IPCA+ 2035", "tipo": "tesouro", "valor": 5000, "data_valor": "2026-08-03", "indexador": "ipca_mais", "taxa": 6.2},
        {"id": "c", "nome": "CDB Prefixado", "banco": "b-azul", "tipo": "cdb", "valor": 3000, "data_valor": "2026-02-02", "indexador": "pre", "taxa": 12},
        {"id": "d", "nome": "Poupança", "tipo": "poupanca", "valor": 1500, "data_valor": "2026-10-01", "indexador": "poupanca", "taxa": 0, "liquidez": "diaria"},
        {"id": "e", "nome": "Ações", "tipo": "acoes", "valor": 7000, "data_valor": "2026-01-05", "indexador": "estimado", "taxa": 8},
        {"id": "f", "nome": "Dinheiro parado", "tipo": "conta", "valor": 900, "data_valor": "2026-03-01", "indexador": "parado", "taxa": 0},
        {"id": "g", "nome": "Carro", "tipo": "bens", "valor": 60000, "data_valor": "2025-11-03", "indexador": "deprecia", "taxa": 15, "categoria_bem": "veiculos"},
        {"id": "h", "nome": "Casa da praia", "tipo": "bens", "valor": 320000, "data_valor": "2025-06-02", "indexador": "deprecia", "taxa": 0,
         "partes": [{"categoria": "imoveis", "valor": 300000, "taxa": -3}, {"categoria": "moveis", "valor": 20000, "taxa": 10}]},
        {"id": "t", "nome": "CDB da Carla", "banco": "b-azul", "tipo": "cdb", "valor": 4000, "data_valor": "2026-07-01", "indexador": "cdi_pct", "taxa": 100,
         "titular": "terceiros", "terceiro": "Carla"},
    ]


def data(**settings):
    return {"indices": dict(INDICES), "ajustes": settings, "bancos": [{"id": "b-azul", "nome": "Banco Azul", "contas": []}],
            "investimentos": investments(), "lancamentos": [], "recorrencias": [], "categorias": calc.default_categories()}


def brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def ai_investments(d, assets=None):
    t, changed = F.call_fn("investimentos", {}, d, TODAY, assets=assets)
    assert not changed
    return json.loads(t)


def summary_row(text, name):
    return next(l for l in text.splitlines() if f"| {name} |" in l)


class TodayValue(unittest.TestCase):
    """Cada investimento, como a tela mostra: o valor de hoje é a conta da tela (o today_value do app.js)."""

    def test_corrigido_pelo_rendimento(self):
        d = data(corrigir=True)
        vh = {i["id"]: calc.today_value(i, INDICES, True, TODAY) for i in d["investimentos"]}
        # o que cada um faz desde a data do valor
        for k in "abcd":
            self.assertGreater(vh[k], calc.num(next(i for i in d["investimentos"] if i["id"] == k)["valor"]), f"{k} rende")
        self.assertEqual((vh["e"], vh["f"]), (7000, 900), "a renda variável (estimado) e o parado ficam como informados")
        self.assertLess(vh["g"], 60000, "o carro perde valor")
        days = month_dates.business_days(date(2025, 6, 2), TODAY) / 252
        self.assertAlmostEqual(vh["h"], 300000 * 1.03 ** days + 20000 * 0.9 ** days, places=6, msg="cada parte na taxa dela")
        ia = ai_investments(d)
        self.assertEqual({i["id"]: i["valor_hoje"] for i in ia["investimentos"]}, {k: round(v, 2) for k, v in vh.items()})
        self.assertEqual({i["id"]: i["valor_informado"] for i in ia["investimentos"]}["a"], 10000)
        text = chat.summary(d, TODAY)
        for i in d["investimentos"]:
            self.assertIn(f"| {brl(round(vh[i['id']], 2))} |", summary_row(text, i["nome"]), i["nome"])

    def test_sem_corrigir_o_informado(self):
        d = data(corrigir=False)
        ia = ai_investments(d)
        self.assertEqual({i["id"]: i["valor_hoje"] for i in ia["investimentos"]}, {i["id"]: float(i["valor"]) for i in d["investimentos"]})
        text = chat.summary(d, TODAY)
        self.assertIn("| R$ 10.000,00 |", summary_row(text, "CDB Azul"))
        self.assertIn("| R$ 320.000,00 |", summary_row(text, "Casa da praia"))

    def test_sem_a_opcao_gravada_corrige_como_a_tela(self):
        """O app.js só deixa de corrigir com corrigir === false: sem a opção, ou com null, corrige (antes, null aqui não)."""
        correct = ai_investments(data(corrigir=True))
        self.assertEqual(ai_investments(data()), correct)
        self.assertEqual(ai_investments(data(corrigir=None)), correct)
        self.assertEqual(calc.wealth(data(corrigir=None), TODAY), calc.wealth(data(corrigir=True), TODAY))
        self.assertEqual(chat.summary(data(corrigir=None), TODAY), chat.summary(data(corrigir=True), TODAY))


class Wealth(unittest.TestCase):
    """O patrimônio do placar do Agora: só o seu, investido mais os bens."""

    def screen_account(self, d, home=0.0):
        fix_up = d["ajustes"].get("corrigir", True) is not False
        mine_list = [i for i in d["investimentos"] if i.get("titular") != "terceiros"]
        invested = sum(calc.today_value(i, INDICES, fix_up, TODAY) for i in mine_list if i["tipo"] != "bens")
        assets = home + sum(calc.today_value(i, INDICES, fix_up, TODAY) for i in mine_list if i["tipo"] == "bens")
        month = sum(calc.yields_month(calc.today_value(i, INDICES, fix_up, TODAY), calc.annual_rate(i, INDICES)) for i in mine_list if i["tipo"] != "bens")
        other_ones = sum(calc.today_value(i, INDICES, fix_up, TODAY) for i in d["investimentos"] if i.get("titular") == "terceiros")
        return {"patrimonio": round(invested + assets, 2), "investido": round(invested, 2), "bens": round(assets, 2),
                "de_outras_pessoas": round(other_ones, 2), "rende_por_mes": round(month, 2)}

    def from_ai(self, d, assets=None):
        p = ai_investments(d, assets)["patrimonio"]
        return {k: p[k] for k in ("patrimonio", "investido", "bens", "de_outras_pessoas", "rende_por_mes")}

    def test_com_os_bens_da_casa(self):
        d = data(corrigir=True, bens=True)
        awaited = self.screen_account(d, HOME["hoje"])
        self.assertEqual(self.from_ai(d, HOME), awaited)
        p = ai_investments(d, HOME)["patrimonio"]
        self.assertEqual(p["bens_da_casa"], {"valor_hoje": 25432.17, "itens": 7, "de_onde": "InventarIA, com a depreciação de cada categoria"})
        row = next(l for l in chat.summary(d, TODAY, HOME).splitlines() if l.startswith("Patrimônio"))
        self.assertIn(f"Patrimônio (como na tela; o dinheiro de outras pessoas fica fora): {brl(awaited['patrimonio'])} = investido {brl(awaited['investido'])} + bens {brl(awaited['bens'])}", row)
        self.assertIn("os bens da casa do InventarIA, com o valor de hoje: R$ 25.432,17, 7 itens", row)
        self.assertIn(f"De outras pessoas: {brl(awaited['de_outras_pessoas'])}.", row)
        self.assertIn(f"rendem uns {brl(awaited['rende_por_mes'])} por mês", row)

    def test_o_de_outras_pessoas_e_os_bens_nao_rendem_no_mes(self):
        d = data(corrigir=True)
        p = self.from_ai(d)
        only_mine = [i for i in d["investimentos"] if i.get("titular") != "terceiros" and i["tipo"] != "bens"]
        self.assertAlmostEqual(p["investido"], round(sum(calc.today_value(i, INDICES, True, TODAY) for i in only_mine), 2))
        self.assertGreater(p["de_outras_pessoas"], 4000, "o CDB da Carla, corrigido, à parte")
        self.assertGreater(p["rende_por_mes"], 0)
        no_assets = dict(d, investimentos=[i for i in d["investimentos"] if i["tipo"] != "bens"])
        self.assertEqual(self.from_ai(no_assets)["rende_por_mes"], p["rende_por_mes"], "os bens que perdem valor não descontam do rende por mês")

    def test_somar_os_bens_desligado(self):
        """Mais › Configurações › Integrações › Bens no InventarIA desligado: o patrimônio fica sem os da casa, mesmo que eles cheguem (a tela faz
        igual: assets_on é falso)."""
        d = data(corrigir=True, bens=False)
        self.assertEqual(self.from_ai(d, HOME), self.screen_account(d, 0))
        self.assertNotIn("bens_da_casa", ai_investments(d, HOME)["patrimonio"])
        self.assertNotIn("InventarIA", chat.summary(d, TODAY, HOME))

    def test_inventaria_fora_do_ar_ou_sem_itens(self):
        d = data(corrigir=True)
        without = self.screen_account(d, 0)
        for b in ({"ok": False, "motivo": "O InventarIA não respondeu."}, {"ok": True, "hoje": 900.0, "n": 0}, None, {"ok": False, "desligado": True}):
            self.assertEqual(self.from_ai(d, b), without, b)
        self.assertEqual(calc.wealth(d, TODAY, home_assets=-50)["bens_da_casa"], 0, "um valor negativo não tira do patrimônio")

    def test_inventaria_sem_resposta_a_ia_diz(self):
        """O patrimônio com os bens de antes diz de que dia são; sem nenhuma leitura, que eles ficaram de fora."""
        d = data(corrigir=True)
        for b, sentence in ((dict(HOME, aviso="O InventarIA não respondeu.", lido_em="2026-10-30T21:00:00"), "O InventarIA não respondeu: os bens da casa são os de 30/10/2026."),
                         ({"ok": False, "motivo": "O InventarIA não respondeu.", "fora": True}, "Sem os bens da casa: o InventarIA não respondeu.")):
            self.assertEqual(ai_investments(d, b)["patrimonio"]["aviso"], sentence)
            self.assertIn("\n" + sentence, chat.summary(d, TODAY, b))
            without = data(corrigir=True, bens=False)
            self.assertNotIn("aviso", ai_investments(without, b)["patrimonio"], "desligado: nada")
            self.assertNotIn(sentence, chat.summary(without, TODAY, b))
        self.assertNotIn("aviso", ai_investments(d, HOME)["patrimonio"])

    def test_sem_corrigir(self):
        d = data(corrigir=False)
        p = self.from_ai(d, HOME)
        self.assertEqual(p["investido"], 10000 + 5000 + 3000 + 1500 + 7000 + 900)
        self.assertEqual(p["bens"], round(60000 + 320000 + HOME["hoje"], 2))
        self.assertEqual(p["de_outras_pessoas"], 4000)
        self.assertEqual(p, self.screen_account(d, HOME["hoje"]))

    def test_resumo_da_ferramenta_e_o_da_conversa(self):
        """A ferramenta resumo do CorrerIA é o mesmo texto da Conversa (os mesmos números)."""
        d = data(corrigir=True)
        t, _ = F.call_fn("resumo", {}, d, TODAY, assets=HOME)
        self.assertEqual(t, chat.summary(d, TODAY, HOME))

    def test_so_investimentos_de_outras_pessoas(self):
        d = data(corrigir=True)
        d["investimentos"] = [i for i in d["investimentos"] if i.get("titular") == "terceiros"]
        p = self.from_ai(d)
        self.assertEqual((p["patrimonio"], p["investido"], p["bens"], p["rende_por_mes"]), (0, 0, 0, 0))
        self.assertGreater(p["de_outras_pessoas"], 4000)


class ManyInvestments(unittest.TestCase):
    def test_a_lista_cortada_e_os_totais_de_todos(self):
        """Com mais de 80 investimentos, a Conversa recebe 80 e diz quantos são; o patrimônio conta todos."""
        d = data(corrigir=False)
        d["investimentos"] = [{"id": f"x{k}", "nome": f"CDB {k:03d}", "tipo": "cdb", "valor": 100, "indexador": "parado"} for k in range(90)]
        text = chat.summary(d, TODAY)
        self.assertEqual(len(re.findall(r"^x\d+ \| CDB", text, re.M)), 80)
        self.assertIn("… e mais 10 investimentos (os totais abaixo contam todos) que não couberam aqui (são 90 ao todo).", text)
        self.assertIn("Patrimônio (como na tela; o dinheiro de outras pessoas fica fora): R$ 9.000,00", text)


if __name__ == "__main__":
    unittest.main()

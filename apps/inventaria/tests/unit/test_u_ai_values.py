"""Os valores que a IA recebe (a Conversar e as ferramentas do CorrerIA) são os da tela, com cada opção.

Depois que a Conversar somou valores diferentes dos da tela, este arquivo confere o valor de cada item, o total da casa,
o de cada cômodo e categoria, os Bens à parte e o patrimônio, com:
- Valor de hoje (Mais › Configurações › Integrações › GerencIA) desligado: o valor gravado;
- ligado, com a depreciação do GerencIA: o valor de hoje, pela conta da tela (o today_value do app.js, escrita de novo
  aqui, a mesma do e2e_depreciation.py, que confere a tela), também para uma categoria que valoriza (taxa negativa);
- ligado, mas sem o arquivo do GerencIA: o gravado, como a tela;
- Usar bens desligado: os bens somem de tudo (a tela esconde), sem apagar.
A data fica fixa (04/11/2026). A casa de teste é inventada."""
import json
import os
import tempfile
from datetime import date
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F

TODAY = date(2026, 11, 4)
RATES = {"eletronicos": 20, "moveis": 10, "veiculos": 15, "imoveis": -3}
ANA = {"id": "person.ana", "nome": "Ana"}


class Day(date):
    @classmethod
    def today(cls):
        return TODAY


def screen_account(it, is_enabled=True):
    """O today_value do app.js: o valor perde a taxa da categoria (10 sem ela) por ano, composta, desde a data do valor."""
    v = float(it.get("value") or 0)
    try:
        d0 = date.fromisoformat(str(it.get("valueAt") or it.get("createdAt") or "")[:10])
    except ValueError:
        return v
    if not v or not is_enabled:
        return v
    return v * (1 - RATES.get(it.get("cat") or "outros", 10) / 100) ** (max(0, (TODAY - d0).days) / 365.25)


class Values(UnitBase):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(S, "date", Day),):
            p.start()
            self.addCleanup(p.stop)
        self.file = os.path.join(tempfile.mkdtemp(prefix="inv-ger-"), "integracao.json")
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"app": "gerencia", "depreciacao": RATES}, f)
        p = mock.patch.object(S, "GERENCIA_FILE", self.file)
        p.start()
        self.addCleanup(p.stop)
        S._ger.update(mtime=None, taxas=None)
        self.addCleanup(lambda: S._ger.update(mtime=None, taxas=None))
        self.addCleanup(lambda: [self.store.settings.pop(k, None) for k in ("deprec", "bens")])
        area = self.store.create_room({"kind": "bens"})
        self.store.create_items([
            {"room": area["id"], "name": "Carro hatch", "cat": "veiculos", "value": 60000},
            {"room": area["id"], "name": "Apartamento da praia", "cat": "imoveis", "value": 400000},
        ], None)
        # as datas dos valores: o carro há dois anos, o apartamento há três (valoriza)
        for it in self.store.data["items"]:
            if it["name"] == "Carro hatch":
                it["valueAt"] = "2024-11-04"
            elif it["name"] == "Apartamento da praia":
                it["valueAt"] = "2023-11-04T10:00:00-03:00"
        self.area = area["id"]

    def options(self, deprec=False, assets=True):
        self.store.settings["deprec"] = deprec
        self.store.settings["bens"] = assets
        S._ger.update(mtime=None, taxas=None)

    def tool_def(self, name, args=None):
        return json.loads(F.call_fn(name, args or {}, ANA, "Claude"))

    def home(self):
        return [i for i in self.store.data["items"] if i["room"] != self.area]

    def assets(self):
        return [i for i in self.store.data["items"] if i["room"] == self.area]

    def total(self, its, is_enabled):
        return sum(screen_account(i, is_enabled) for i in its)

    # ---- cada combinação de opções: a Conversar e o resumo do CorrerIA com os números da tela
    def check(self, deprec, assets):
        self.options(deprec, assets)
        is_enabled = deprec
        home, area = self.home(), self.assets() if assets else []
        c = S.chat_context({})
        rooms = sorted((r for r in self.store.data["rooms"] if r.get("kind") != "bens"), key=lambda r: r.get("order", 0))
        self.assertIn(f"Inventário da casa: {len(home)} itens em {len(rooms)} cômodos, total {S._money(self.total(home, is_enabled))}.", c)
        for r in rooms:
            its = [i for i in home if i["room"] == r["id"]]
            self.assertIn(f"{r['code']} {r['name']}: {len(its)} itens, {S._money(self.total(its, is_enabled))}", c, r["name"])
        if assets:
            self.assertIn(f"Bens (o que fica fora de casa, como imóveis e veículos; não é um cômodo): 2 itens, {S._money(self.total(area, is_enabled))}.", c)
            self.assertIn(f"Com eles, o patrimônio é {S._money(self.total(home, is_enabled) + self.total(area, is_enabled))}.", c)
        else:
            self.assertNotIn("Bens (", c)
            self.assertNotIn("Carro hatch", c)
            self.assertNotIn("Apartamento", c)
        self.assertEqual("Os valores são os de hoje, como na tela" in c, is_enabled)
        r = self.tool_def("resumo")
        self.assertAlmostEqual(r["total"], self.total(home + area, is_enabled), delta=0.01)
        self.assertEqual(r["itens"], len(home) + len(area))
        for x in r["comodos"]:
            self.assertAlmostEqual(x["valor"], self.total([i for i in home if i["room"] == x["id"]], is_enabled), delta=0.01, msg=x["nome"])
        for k in r["categorias"]:
            its = [i for i in home + area if (i.get("cat") if i.get("cat") in self.store.cat_map() else "outros") == k["id"]]
            self.assertAlmostEqual(k["valor"], self.total(its, is_enabled), delta=0.01, msg=k["nome"])
        if assets:
            self.assertAlmostEqual(r["bens"]["valor"], self.total(area, is_enabled), delta=0.01)
            self.assertAlmostEqual(r["dentro_de_casa"], self.total(home, is_enabled), delta=0.01)
            self.assertEqual(r["bens"]["por_tipo"], {"Veículos": round(screen_account(area[0], is_enabled), 2), "Imóveis": round(screen_account(area[1], is_enabled), 2)})
        else:
            self.assertNotIn("bens", r)
            self.assertNotIn("dentro_de_casa", r)
        self.assertEqual(r["opcoes"]["bens"], assets)
        return c, r

    def test_desligado_o_valor_gravado(self):
        _c, r = self.check(deprec=False, assets=True)
        self.assertNotIn("valor_gravado", r["mais_valiosos"][0])
        self.assertEqual(r["mais_valiosos"][0]["valor"], 400000, "o apartamento, pelo gravado")

    def test_valor_de_hoje_ligado(self):
        _c, r = self.check(deprec=True, assets=True)
        top = r["mais_valiosos"][0]
        self.assertEqual(top["nome"], "Apartamento da praia")
        self.assertEqual((top["valor"], top["valor_gravado"]), (round(400000 * 1.03 ** (1096 / 365.25), 2), 400000))
        self.assertGreater(top["valor"], top["valor_gravado"], "uma taxa negativa valoriza")
        car = next(i for i in r["mais_valiosos"] if i["nome"] == "Carro hatch")
        self.assertEqual(car["valor"], round(60000 * 0.85 ** (730 / 365.25), 2), "o carro perde 15% ao ano há dois anos")

    def test_usar_bens_desligado(self):
        self.check(deprec=False, assets=False)
        self.check(deprec=True, assets=False)
        b = self.tool_def("buscar_itens", {"texto": "carro"})
        self.assertEqual((b["encontrados"], b["valor_total"]), (0, 0))

    def test_ligado_sem_o_gerencia_fica_o_gravado(self):
        os.remove(self.file)
        self.options(deprec=True, assets=True)
        self.assertFalse(S.deprec_enabled())
        c = S.chat_context({})
        self.assertNotIn("valores são os de hoje", c)
        self.assertIn(f"total {S._money(sum(float(i.get('value') or 0) for i in self.home()))}.", c)
        self.assertNotIn("valores", self.tool_def("resumo"))

    def test_cada_item_e_a_busca(self):
        """O item na tela da ficha, o ver_item e a busca do CorrerIA, com os filtros: o valor e as somas da tela."""
        self.options(deprec=True, assets=True)
        for it in self.store.data["items"]:
            v = self.tool_def("ver_item", {"id": it["id"]})
            self.assertEqual(v["valor"], round(screen_account(it), 2), it["name"])
            self.assertEqual(v["valor_gravado"], round(float(it.get("value") or 0), 2))
            self.assertIn(S._money(screen_account(it)), S.chat_context({"view": "item", "item": it["id"]}), it["name"])
        elm = [i for i in self.store.data["items"] if i.get("cat") == "eletronicos"]
        b = self.tool_def("buscar_itens", {"categoria": "eletronicos", "limite": 100})
        self.assertEqual(b["encontrados"], len(elm))
        self.assertAlmostEqual(b["valor_total"], self.total(elm, True), delta=0.01)
        self.options(deprec=False, assets=True)
        self.assertNotIn("valor_gravado", self.tool_def("ver_item", {"id": elm[0]["id"]}))
        self.assertAlmostEqual(self.tool_def("buscar_itens", {"categoria": "eletronicos", "limite": 100})["valor_total"], self.total(elm, False), delta=0.01)

    def test_sem_valor_ou_data_no_futuro(self):
        self.options(deprec=True, assets=True)
        it = self.home()[0]
        it["value"] = 0
        self.assertEqual(S.item_today(it, S.gerencia_rates()), 0)
        it["value"], it["valueAt"] = 1000, "2027-01-01"
        self.assertEqual(S.item_today(it, S.gerencia_rates()), 1000, "a data do valor no futuro: nada perdido")
        it["valueAt"], it["createdAt"] = "", "sem data"
        self.assertEqual(S.item_today(it, S.gerencia_rates()), 1000)
        self.assertEqual(screen_account(it), 1000)

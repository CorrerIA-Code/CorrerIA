"""As planilhas do Google (integrations/google_sheets.py) no limite: os pedidos que arrumam cada aba, a hora marcada, a fila e o que aparece na tela. Uma conta de mentira, sem rede."""
import json
import os
import types
import unittest
import unittest.mock as mock
from datetime import datetime

from integrations import google_sheets as G
from tests.base import temp_folder

NOW = datetime(2026, 12, 25, 10, 0).timestamp()
DAY = 86400


def tab(i, rows=(), columns=(("Dia", "texto", 90), ("Valor", "texto", 120)), always=False, title="Aba"):
    return types.SimpleNamespace(id=i, rows=list(rows), columns=columns, always=always, title=title)


def made(requests, kind):
    return [r[kind] for r in requests if kind in r]


class TheSheet(unittest.TestCase):
    def test_a_new_tab(self):
        """Uma linha para o título e uma para cada registro, nem uma a mais; e a largura de cada coluna, na coluna dela."""
        r = G.build([tab(202612, [("1", "2"), ("3", "4"), ("5", "6")])], [{"sheetId": 7, "title": "Minha", "index": 0}])
        (add,) = made(r, "addSheet")
        self.assertEqual(add["properties"]["gridProperties"], {"rowCount": 4, "columnCount": 2, "frozenRowCount": 1})
        self.assertEqual([(x["range"]["startIndex"], x["range"]["endIndex"], x["properties"]["pixelSize"]) for x in made(r, "updateDimensionProperties")], [(0, 1, 90), (1, 2, 120)])
        self.assertEqual(len(made(r, "updateCells")), 2, "nada sobrou para apagar")

    def test_where_it_goes(self):
        """Depois da aba de antes dela, na ordem que a planilha mostra, e não na que o Google mandou."""
        sheets = [{"sheetId": 202611, "title": "Novembro", "index": 1}, {"sheetId": 7, "title": "Minha"}]
        (add,) = made(G.build([tab(202611, [("1", "2")]), tab(202612, [("1", "2")])], sheets), "addSheet")
        self.assertEqual(add["properties"]["index"], 2)

    def test_what_was_left(self):
        """Uma linha que sobrou da vez anterior é apagada, e as colunas da pessoa ao lado ficam."""
        for height, erased in ((3, []), (4, [(3, 4)]), (9, [(3, 9)])):
            r = G.build([tab(202612, [("1", "2"), ("3", "4")])], [{"sheetId": 202612, "title": "Dezembro", "index": 0, "gridProperties": {"rowCount": height, "columnCount": 26}}])
            self.assertEqual([(x["range"]["startRowIndex"], x["range"]["endRowIndex"]) for x in made(r, "updateCells") if "range" in x], erased)
            self.assertEqual(made(r, "updateSheetProperties")[0]["properties"]["gridProperties"]["columnCount"], 26)

    def test_the_format_of_a_column(self):
        """O formato do número vale só na coluna dele."""
        kind = next(iter(G.FORMATS))
        r = G.build([tab(202612, [], (("a", "texto", 1), ("b", kind, 1)), always=True)], [])
        self.assertEqual([(x["range"]["startColumnIndex"], x["range"]["endColumnIndex"]) for x in made(r, "repeatCell")], [(1, 2)])


class Base(unittest.TestCase):
    def setUp(self):
        self.now, self.kept, self.asked, self.runs, self.on, self.connected, self.writes = NOW, {}, [], [], True, True, 0
        self.account = mock.Mock(is_connected=lambda: self.connected, ask_for=self.ask, public_item=lambda: {"conectado": True, "vencido": ""}, who=lambda: "ana")
        self.p = G.Spreadsheets(self.account, os.path.join(temp_folder(self), "estado.json"), lambda: json.loads(json.dumps(self.kept)), self.write, lambda: None, log=lambda *a: None, is_enabled=lambda: self.on,
                                now=lambda: self.now, background=self.runs.append)

    def write(self, e):
        self.kept, self.writes = json.loads(json.dumps(e)), self.writes + 1

    def ask(self, method, url, body=None, **k):
        self.asked.append((method, url, body))
        return {"id": "f1", "sheets": [5, {"properties": {"sheetId": 7, "title": "Minha"}}, {"properties": 5}]} if "files(" not in url else {"files": []}


class TheChoices(Base):
    def test_what_was_kept_by_hand(self):
        self.kept = {"blocos": [5, {"id": "a", "nome": "Mercado"}, {"nome": "sem id"}, {"id": "b"}]}
        self.assertEqual(self.p.choices()["blocos"], [{"id": "a", "nome": "Mercado"}, {"id": "b", "nome": "Bloco"}])

    def test_the_mark_of_the_house(self):
        """A marca é sorteada uma vez: com outra, os arquivos de antes não seriam achados no Drive."""
        self.p.choose("bloco:a", True, "  Mercado  ")
        house = self.kept["casa"]
        self.p.choose("bloco:b", True, None)
        self.assertEqual((self.kept["casa"], len(house) >= 8, [b["nome"] for b in self.kept["blocos"]]), (house, True, ["Mercado", "Bloco"]))

    def test_it_starts_only_when_it_can(self):
        """Pedir põe na fila sempre; começar já, só com a opção ligada e a conta conectada."""
        self.p.choose("resumo", True)
        for on, connected, runs in ((True, True, 1), (False, True, 0), (True, False, 0)):
            self.on, self.connected = on, connected
            self.runs.clear()
            self.p.ask_for()
            with mock.patch.object(self.p, "_on_the_spot") as spot, mock.patch.object(self.p, "run_queue"):
                self.p.iteration()
            self.assertEqual((len(self.runs), spot.call_count), (runs, runs), (on, connected))


class TheHour(Base):
    def setUp(self):
        super().setUp()
        self.kept = {"casa": "abc", "listas": ["lancamentos"], "cada": 1, "hora": "06:00"}

    def spot(self, *when):
        self.p._on_the_spot(datetime(*when))
        st = self.p.state()
        return st.get("volta"), bool((st["itens"].get("lancamentos") or {}).get("pendente"))

    def test_once_a_day(self):
        """Feita hoje, só amanhã; mudar a hora para mais tarde não faz rodar de novo no mesmo dia."""
        self.assertEqual(self.spot(2026, 12, 25, 6, 0), ("2026-12-25", False))
        self.kept["hora"] = "22:00"
        self.assertEqual([self.spot(2026, 12, 25, 10, 0), self.spot(2026, 12, 25, 22, 0)], [("2026-12-25", False)] * 2)
        self.assertEqual(self.spot(2026, 12, 26, 21, 59), ("2026-12-25", False))
        self.assertEqual(self.spot(2026, 12, 26, 22, 0), ("2026-12-26", True))

    def test_when_is_the_next(self):
        """Na hora em ponto, a próxima já é a do dia seguinte."""
        for hour, day in ((5, "2026-12-25T06:00"), (6, "2026-12-26T06:00"), (7, "2026-12-26T06:00")):
            self.now = datetime(2026, 12, 25, hour, 0).timestamp()
            self.assertEqual(self.p.next_one(self.p.choices(), {}), day)


class TheGoogle(Base):
    def test_each_service_its_version(self):
        """A planilha vai pela API das planilhas; criar e achar o arquivo, pela do Drive."""
        with mock.patch.object(G.api_versions, "address", lambda name, url: f"{name}:"):
            self.assertEqual([self.p._url(w, "/a") for w in ("sheets", "drive", "subir")], ["google_sheets:/a", "google_drive:/a", "google_drive:/a"])

    def test_the_tab_that_opens(self):
        """Abre na aba do mês; sem ela, na primeira. As linhas tortas da resposta não atrapalham."""
        for tabs, gid in (((202611, 202612), 202612), ((202610, 202611), 202610)):
            item = types.SimpleNamespace(app="gerencia", file="Casa", read=lambda use, today, t=tabs: [tab(i, [("1", "2")]) for i in t])
            with mock.patch.dict(G.L.BY_ID, {"lancamentos": item}), mock.patch.object(self.p, "_use", lambda app: None):
                r = self.p._make("lancamentos")
            self.assertEqual((r["gid"], r["linhas"], r["id"]), (gid, 2, "f1"))
        self.assertEqual([x["properties"]["sheetId"] for x in made(self.asked[-1][2]["requests"], "addSheet")], [202610, 202611])

    def test_the_block_that_changed_its_name(self):
        """Só o bloco que mudou de nome é gravado de novo."""
        self.kept = {"casa": "abc", "blocos": [{"id": "a", "nome": "Mercado"}, {"id": "b", "nome": "Feira"}]}
        for name, writes in (("Mercado", 0), ("Compras", 1)):
            with mock.patch.object(G.html_documents, "read_blocks", lambda use, i, n=name: (n, [])), mock.patch.object(self.p, "_use", lambda app: None), mock.patch.object(self.p, "_document", lambda *a: {}):
                self.p._make("bloco:a")
            self.assertEqual((self.writes, [b["nome"] for b in self.p.choices()["blocos"]]), (writes, [name, "Feira"]))

    def test_what_the_screen_shows(self):
        """A que está sendo feita agora, e o «criou outra» por sete dias."""
        self.p.doing = "lancamentos"
        for age, new in ((0, True), (7 * DAY - 1, True), (7 * DAY + 1, False)):
            items = {"lancamentos": {"nova": self.now - age}}
            self.assertEqual([(x["fazendo"], x["nova"]) for x in (self.p._one("lancamentos", items), self.p._one("itens", items))], [(True, new), (False, False)])
        self.kept = {"listas": ["lancamentos"]}
        self.assertIsNone(json.loads(self.p.text())["arquivos"][0]["atualizada_em"])
        self.p._change_item("lancamentos", em=self.now)
        self.assertEqual(json.loads(self.p.text())["arquivos"][0]["atualizada_em"][:10], "2026-12-25")


if __name__ == "__main__":
    unittest.main()

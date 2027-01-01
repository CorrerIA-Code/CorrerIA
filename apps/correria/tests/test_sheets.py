"""CorrerIA 1.169.0: as listas em planilhas do Google e os documentos (google_sheets.py, sheet_rows.py e html_documents.py), contra um Google
de mentira que faz o batchUpdate inteiro ou não faz nada, e com os apps de uma casa inventada. O que a pessoa vê em cada planilha, o
nome que parece fórmula, as linhas que sobram, a planilha apagada, a queda no meio, a lista que vem cortada, o horário e as falhas."""
import copy
import json
import os
import threading
import unittest
from datetime import date, datetime

from tests.base import temp_folder
from tests.fake_google import CID, SHOPPING, DISABLED_ONE, TODAY, ITEMS, NAMES, SECRET, TASKS, FakeGoogle, sample_home, error
from integrations import apps as A
from helpers import html_documents as D
from integrations import google_account
from integrations import google_sheets as P
from integrations import sheet_rows as L
from board import apps as board_apps


class FakeApps:
    """O apps.Apps de mentira: lista e usar, com as respostas da sample_home."""

    def __init__(self):
        self.home, self.calls, self.outside = sample_home(), [], set()

    def item_list(self):
        return [{"app": a, "nome": NAMES[a]} for a in self.home]

    def use(self, ap, name, args, person, client, maximum=0):
        assert maximum is None and client == "CorrerIA"  # a resposta inteira
        self.calls.append((ap["app"], name, args))
        if ap["app"] in self.outside:
            raise A.NoResponse(f"O {ap['nome']} não respondeu agora.")
        r = self.home[ap["app"]][name]
        r = r(args) if callable(r) else r
        if isinstance(r, tuple):
            raise A.ToolError(r[1])
        return r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)

    def every_one(self):
        return [{"app": {"app": a}, "nome": n} for a, fs in self.home.items() for n in fs]


class Base(unittest.TestCase):
    def setUp(self):
        self.g = FakeGoogle()
        self.addCleanup(self.g.close)
        folder = temp_folder(self)
        self.t, self.kept, self.log, self.is_enabled = [datetime(2026, 12, 25, 15, 0).timestamp()], {}, [], [True]
        self.apps = FakeApps()
        self.account = google_account.Account(os.path.join(folder, "google.json"), log=self.log.append, now=lambda: self.t[0], snooze=lambda s: None)
        self.p = P.Spreadsheets(self.account, os.path.join(folder, "planilhas_estado.json"), lambda: copy.deepcopy(self.kept), self.stash, lambda: self.apps,
                             log=self.log.append, is_enabled=lambda: self.is_enabled[0], summary=lambda now: f"# Casa\n\nFeito em {now:%d/%m}.\n\n- gastos: 10\n  - <b>x</b>",
                             now=lambda: self.t[0], timezone="America/Sao_Paulo", background=lambda f: f())
        self.g.enable(self.account, self.p)
        self.account.save_client(CID, SECRET)
        self.g.enter(self.account)

    def stash(self, d):
        self.kept = copy.deepcopy(d)

    def when(self, *when):
        self.t[0] = datetime(*when).timestamp()

    def one(self, key):
        """Como a tela vê uma lista, o resumo ou um bloco."""
        v = self.p.public_item(self.apps.every_one())
        return v["resumo"] if key == "resumo" else next(x for x in v["listas"] + v["blocos"] if x["id"] == key.replace("bloco:", ""))


class TestLists(Base):
    def test_lancamentos_uma_aba_por_mes(self):
        self.p.choose("lancamentos", True)
        pl = self.g.spreadsheet("Casa — Lançamentos")
        self.assertEqual((pl.title_list(), pl.locale, pl.timezone), (["Novembro 2026", "Dezembro 2026"], "pt_BR", "America/Sao_Paulo"))
        self.assertEqual(pl.view("Novembro 2026")[1][:7], ["08/11/2026", "Mercado Sol", "Gasto", "Mercado", "Banco Lua · Ana", "R$ 245,90", "Pago"])
        ten = pl.view("Dezembro 2026")
        self.assertEqual(ten[0], ["Data", "Descrição", "Tipo", "Categoria", "Conta", "Valor", "Situação", "Data no caixa", "Parcela", "Fixo", "Observação"])
        self.assertEqual([x[1] for x in ten[1:]], ["Aluguel", "=SOMA(A1:A9)", "Conta de telefone", "Internet"])  # do dia 1 ao 31
        self.assertEqual(ten[2][10], "+ um nome que parece fórmula")
        self.assertEqual(ten[3][5:9], ["R$ 89,90", "A pagar", "10/01/2027", "1/2"])
        self.assertEqual((ten[1][9], ten[4][9], ten[1][7]), ("Sim", "Ainda não lançado", "05/12/2026"))
        tab = pl.tabs[202612]
        self.assertEqual((tab["frozenRowCount"], tab["celulas"][0, 0]["negrito"], tab["larguras"][1]), (1, True, 260))
        # o link já vai na aba do mês de hoje, e uma planilha é um batchUpdate só
        u = self.one("lancamentos")
        self.assertEqual((u["on"], u["erro"], u["espera"], u["abrir"]), (True, "", False, "https://docs.google.com/spreadsheets/d/arquivo-inventado-1/edit#gid=202612"))
        self.assertEqual(len(self.g.requests_to(":batchUpdate")), 1)
        self.assertTrue(u["em"].startswith("2026-12-25T15:00"))

    def test_todas_as_outras(self):
        for x in ("investimentos", "itens", "compras", "tarefas", "agenda"):
            self.p.choose(x, True)
        inv = self.g.spreadsheet("Casa — Investimentos").view("Investimentos")
        self.assertEqual(inv[1], ["Reserva", "Banco Lua", "CDB", "Meu", "R$ 10.250,33", "R$ 10.000,00", "01/10/2026", "110% do CDI", "Diária", "15/01/2028", "", "", "", ""])
        self.assertEqual(inv[2][2:4] + inv[2][10:], ["Ações", "Carla", "SOLA3", 10, "R$ 90,00", "ver com a Carla"])
        items = self.g.spreadsheet("Casa — Itens").view("Itens da casa")
        self.assertEqual([x[1] for x in items[1:]], ["Sofá", "Cadeira", "Furadeira"])  # sem o consumível
        self.assertEqual(items[1][5:9], [1, "R$ 2.100,00", "R$ 3.000,00", "01/05/2027"])
        self.assertEqual(items[2][3:8] + items[2][11:], ["Janela", "Móveis", 4, "R$ 800,00", "R$ 800,00", "Sim", "R$ 500,00"])
        self.assertEqual(items[3][6:11], ["", "", "", "Beto", "01/12/2026"])  # sem valor, em branco
        purchases = self.g.spreadsheet("Casa — Lista de compras").view("Lista de compras")
        self.assertEqual(purchases[1], ["Leite integral", 2, "Semanal e Mensal", "Mercado Sol (Centro)", "R$ 5,49", "24/12/2026", "1 L", "R$ 5,49 por litro",
                                      "Mercado Lua R$ 6,00, Atacado (Vila) R$ 7,00", 3, "20/12/2026", 7])
        self.assertEqual((purchases[2][:6], purchases[3][6:]), (["Kit: arroz e feijão", 1, "", "", "", ""], ["500 g", "R$ 37,80 por kg", "", 1, "01/12/2026", ""]))
        tasks = self.g.spreadsheet("Casa — Tarefas").view("Tarefas")
        self.assertEqual(tasks[1], ["Trocar a lâmpada", "Casa", "26/12/2026", "09:30", "", "Toda semana", "Sala, Cozinha", "", 5, ""])
        self.assertEqual((tasks[2][2:5], tasks[2][9], tasks[3][0]), (["20/12/2026", "", "Sim"], "Telefone: •••", "@fazer a lista"))
        calendar = self.g.spreadsheet("Casa — Agenda").view("Próximos 30 dias")
        self.assertEqual([x[3] for x in calendar[1:]], ["Dentista", "Conta de luz", "Viagem"])  # sem a rotina e o remédio
        self.assertEqual(calendar[1][:8], ["26/12/2026", "15:00", "16:00", "Dentista", "", "Beto", "Pessoal", "Rua do Sol, 10"])
        self.assertEqual((calendar[2][8], calendar[3][4], calendar[3][10]), ("R$ 210,40", "02/01/2027", "IMEI do celular: •••"))
        self.assertEqual(len(self.g.files), 5)

    def test_as_linhas_que_sobraram_saem_e_as_abas_da_pessoa_ficam(self):
        self.p.choose("tarefas", True)
        pl = self.g.spreadsheet("Casa — Tarefas")
        pl.tabs[77] = {"title": "Minhas contas", "rowCount": 5, "columnCount": 3, "frozenRowCount": 0, "celulas": {(0, 0): {"valor": "minha"}}, "larguras": {}}
        pl.order.insert(0, 77)
        pl.tabs[1]["title"] = "A fazer"  # a pessoa mudou o nome e a largura, e escreveu ao lado
        pl.tabs[1]["larguras"][0] = 99
        pl.tabs[1]["columnCount"] = 12
        pl.tabs[1]["celulas"][1, 11] = {"valor": "minha nota"}
        self.apps.home["resolvia"]["tarefas"] = {"encontradas": 1, "mostrando": 1, "tarefas": [TASKS[2]]}
        self.p.ask_for()
        pl = self.g.spreadsheet("Casa — Tarefas")
        v = pl.view("A fazer")
        self.assertEqual([v[1][0], v[1][11]], ["@fazer a lista", "minha nota"])
        self.assertEqual(len([k for k, c in pl.tabs[1]["celulas"].items() if k[0] > 1 and "valor" in c]), 0)
        self.assertEqual((pl.title_list(), pl.view("Minhas contas"), pl.tabs[1]["larguras"][0]), (["Minhas contas", "A fazer"], [["minha"]], 99))
        self.assertEqual(len(self.g.files), 1)
        # com mais linhas do que a aba tem, ela cresce
        self.apps.home["resolvia"]["tarefas"] = {"encontradas": 40, "mostrando": 40, "tarefas": [dict(TASKS[2], texto=f"t{i}") for i in range(40)]}
        self.p.ask_for()
        self.assertEqual((len(self.g.spreadsheet("Casa — Tarefas").view("A fazer")), self.g.spreadsheet("Casa — Tarefas").tabs[1]["rowCount"]), (41, 41))
        # a lista vazia: só os títulos
        self.apps.home["resolvia"]["tarefas"] = {"encontradas": 0, "mostrando": 0, "tarefas": []}
        self.p.ask_for()
        self.assertEqual([x for x in self.g.spreadsheet("Casa — Tarefas").view("A fazer")[1:] if any(x[:10])], [])

    def test_a_aba_apagada_volta_e_o_nome_que_a_pessoa_ja_usa(self):
        self.p.choose("tarefas", True)
        pl = self.g.spreadsheet("Casa — Tarefas")
        pl._addSheet({"properties": {"sheetId": 5, "title": "TAREFAS (correria)", "index": 0, "gridProperties": {"rowCount": 2, "columnCount": 1, "frozenRowCount": 0}}})
        pl._deleteSheet({"sheetId": 1})
        pl.tabs[5]["title"] = "tarefas"
        self.p.ask_for()
        self.assertEqual(self.g.spreadsheet("Casa — Tarefas").title_list(), ["Tarefas (CorrerIA)", "tarefas"])
        self.assertEqual(P._free("Tarefas", {"tarefas", "tarefas (correria)"}), "Tarefas (CorrerIA 2)")

    def test_a_virada_do_ano(self):
        self.p.choose("lancamentos", True)
        jan = [{"id": "x", "data": "2027-01-03", "tipo": "gasto", "descricao": "Pão", "valor": 9}, {"id": "y", "data": "2027-03-03", "tipo": "desconto", "descricao": "INSS", "valor": 9, "de": "Salário"},
               {"id": "z", "data": "2026-12-31", "tipo": "gasto", "descricao": "Gelo", "valor": 5}]
        self.apps.home["gerencia"]["lancamentos"] = lambda a: {"encontrados": 1, "mostrando": 1, "lancamentos": [x for x in jan if a["de"] <= x["data"] <= a["ate"]]}
        self.when(2027, 2, 1, 9, 0)
        self.p.ask_for()
        pl = self.g.spreadsheet("Casa — Lançamentos")
        # o ano novo na frente, de janeiro a dezembro; fevereiro, o mês de hoje, mesmo vazio; novembro ficou vazio, e a aba dele só com os títulos
        self.assertEqual(pl.title_list(), ["Janeiro 2027", "Fevereiro 2027", "Março 2027", "Novembro 2026", "Dezembro 2026"])
        self.assertEqual([len(pl.view(x)) for x in pl.title_list()], [2, 1, 2, 1, 2])
        self.assertEqual((pl.view("Dezembro 2026")[1][1], pl.view("Março 2027")[1][10]), ("Gelo", "De Salário"))
        self.assertTrue(self.one("lancamentos")["abrir"].endswith("#gid=202702"))
        self.assertEqual(L.year_months(date(2027, 1, 5))[:4], [(2026, 10), (2026, 11), (2026, 12), (2027, 1)])
        self.assertEqual(len(L.year_months(date(2026, 12, 25))), 12)


class TestTruncated(Base):
    """A ferramenta manda até um tanto por vez: a leitura vai por pedaços, confere a soma, e sem uma linha nada é gravado."""

    def read(self, item_list, app, name, f):
        self.apps.home[app][name] = f
        return L.BY_ID[item_list].read(self.p._use(app), TODAY)

    def no(self, excerpt, *a, after=False):
        with self.assertRaises(L.ListError) as e:
            self.read(*a)
        self.assertIn(excerpt, str(e.exception))
        self.assertEqual(e.exception.after, after)
        return e.exception.step

    def test_um_mes_grande_vai_por_metades(self):
        ls = [{"id": f"d{d}-{i}", "data": f"2026-12-{d:02d}", "descricao": f"{d}-{i}", "valor": 1} for d in range(1, 32) for i in range(40)]

        def f(a):
            v = [x for x in ls if a["de"] <= x["data"] <= a["ate"]]
            return {"encontrados": len(v), "mostrando": min(300, len(v)), "lancamentos": v[:300]}
        ten = self.read("lancamentos", "gerencia", "lancamentos", f)[-1]
        self.assertEqual((ten.title, len(ten.rows), len({x[1] for x in ten.rows})), ("Dezembro 2026", 1240, 1240))

        def day(a, size=1000):
            many = [{"id": f"m{i}", "data": "2026-12-05", "descricao": f"m{i}", "valor": 1} for i in range(2300) if a["de"] <= "2026-12-05" <= a["ate"]]
            start = a.get("a_partir_de", 1) - 1
            return {"encontrados": len(many), "mostrando": len(many[start:start + size]), "lancamentos": many[start:start + size], **({"proximo": start + size + 1} if start + size < len(many) else {})}
        self.assertEqual(len(self.read("lancamentos", "gerencia", "lancamentos", day)[-1].rows), 2300, "mais de 1.000 num dia só: uma parte de cada vez")
        self.no("O dia 22/12/2025 passou do que dá", "lancamentos", "gerencia", "lancamentos", lambda a: {"encontrados": 2000, "mostrando": 1000, "lancamentos": []})

    def test_os_itens_por_comodo_e_por_categoria(self):
        ls = [dict(ITEMS[0], id=f"i{n}", nome=f"Item {n}", comodo="Sala" if n < 30 else "Cozinha", categoria="Móveis" if n % 2 else "Outros") for n in range(40)] + [dict(ITEMS[0], id="carro", comodo="Bens")]

        def f(a, cutoff=20):
            v = [x for x in ls if a.get("comodo") in (None, x["comodo"]) and a.get("categoria") in (None, x["categoria"])]
            return {"encontrados": len(v), "mostrando": min(cutoff, len(v)), "itens": v[:cutoff]}
        self.apps.home["inventario"]["resumo"] = {"comodos": [{"id": "Sala", "nome": "Sala"}, {"id": "Cozinha", "nome": "Cozinha"}, {"nome": "sem id"}], "bens": {"id": "Bens"},
                                                  "categorias": [{"id": "Móveis"}, {"id": "Outros"}]}
        self.assertEqual(len(self.read("itens", "inventario", "buscar_itens", f)[0].rows), 41)
        self.no("O cômodo Sala passou do que dá", "itens", "inventario", "buscar_itens", lambda a: f(a, 10))
        self.apps.home["inventario"]["resumo"] = {"comodos": [{"id": "Sala", "nome": "Sala"}]}  # sem as categorias, não dá para partir
        self.no("O cômodo Sala passou do que dá", "itens", "inventario", "buscar_itens", f)

    def test_as_tarefas_por_lista(self):
        ls = [dict(TASKS[2], id=f"t{n}", lista="casa" if n < 30 else "mercado", **({"prazo": "2026-12-26"} if n % 2 else {})) for n in range(40)]

        def f(a, cutoff=20):
            v = [x for x in ls if a.get("lista") in (None, x["lista"]) and (not a.get("quando") or bool(x.get("prazo")) == (a["quando"] == "com_prazo"))]
            return {"encontradas": len(v), "mostrando": min(cutoff, len(v)), "tarefas": v[:cutoff]}
        self.assertEqual(len(self.read("tarefas", "resolvia", "tarefas", f)[0].rows), 40)
        self.no("A lista Casa passou do que dá", "tarefas", "resolvia", "tarefas", lambda a: f(a, 10))
        self.no("mudou no meio da leitura", "tarefas", "resolvia", "tarefas", lambda a: dict(f(a), encontradas=99) if not a.get("lista") else f(a), after=True)
        self.apps.home["resolvia"]["resumo"] = {"listas": [{"id": "todoist", "nome": "Todoist", "indisponivel": True}]}
        self.assertEqual(self.no("não conseguiu ler a lista Todoist", "tarefas", "resolvia", "tarefas", f, after=True), L.NO_LIST)

    def test_uma_lista_que_caiu_entre_as_leituras(self):
        """O ResolvIA diz quais listas não responderam: sem elas, a planilha fica como estava, na leitura inteira e na por lista."""
        for outside in (["Casa"], "Casa"):
            self.no("O ResolvIA não conseguiu ler a lista Casa. A planilha fica como estava.", "tarefas", "resolvia", "tarefas",
                     {"encontradas": 1, "mostrando": 1, "tarefas": TASKS[:1], "listas_sem_resposta": outside}, after=True)
        self.no("a lista Casa", "tarefas", "resolvia", "tarefas",
                 lambda a: {"encontradas": 2, "mostrando": 1, "tarefas": TASKS[:1], **({"listas_sem_resposta": ["Casa"]} if a.get("lista") else {})}, after=True)

    def test_a_agenda_por_metades_e_o_calendario_que_nao_respondeu(self):
        ls = [{"id": f"e{d}-{i}", "titulo": f"{d}-{i}", "data": f"2027-01-{d:02d}", "dia_todo": True} for d in range(1, 21) for i in range(9)] + [
            {"id": "longo", "titulo": "Férias", "data": "2026-12-30", "ate": "2027-01-20", "dia_todo": True}]

        def f(a):
            v = [x for x in ls if x["data"] <= a["ate"] and x.get("ate", x["data"]) >= a["de"]]
            return {"encontrados": len(v), "mostrando": min(50, len(v)), "eventos": v[:50]}
        rows = self.read("agenda", "cronologia", "agenda", f)[0].rows
        self.assertEqual((len(rows), rows[0][3]), (181, "Férias"))  # o que passa de um pedaço para o outro aparece uma vez
        self.no("O dia 25/12/2026 passou", "agenda", "cronologia", "agenda", lambda a: {"encontrados": 9, "mostrando": 1, "eventos": []})
        for outside in (["Trabalho"], [{"nome": "Trabalho"}], "Trabalho"):
            self.no("O calendário Trabalho não respondeu", "agenda", "cronologia", "agenda", lambda a, x=outside: dict(f(a), calendarios_sem_resposta=x), after=True)

    def test_a_agenda_sem_um_calendario(self):
        """O calendário fora do ar no Home Assistant sai calado da resposta do CronologIA: sem ele, a planilha fica como estava."""
        personal, home = self.apps.home["cronologia"]["calendarios"]["calendarios"]
        self.p.choose("agenda", True)
        pl = self.g.spreadsheet("Casa — Agenda")
        before = pl.view("Próximos 30 dias")
        self.apps.home["cronologia"]["agenda"] = {"encontrados": 0, "mostrando": 0, "eventos": []}
        did_not_read = "O CronologIA ainda não leu os calendários. A planilha fica como estava."
        for r, sentence in (({"calendarios": [dict(personal, fora_do_ar=True), home]}, "O calendário Pessoal não respondeu. A planilha fica como estava. Se o calendário não existe mais, oculte no CronologIA, em Mais › Calendários."),
                         ("Nenhum calendário no Home Assistant.", did_not_read), ({"calendarios": 3}, did_not_read), ({"calendarios": []}, did_not_read)):
            self.apps.home["cronologia"]["calendarios"] = r
            self.p.ask_for(["agenda"])
            self.assertEqual((self.one("agenda")["erro"], self.one("agenda")["espera"], pl.view("Próximos 30 dias")), (sentence, True, before), r)
        self.apps.home["cronologia"]["calendarios"] = (400, "As ferramentas estão desligadas no CronologIA.")  # a recusa diz o que o app disse
        self.p.ask_for(["agenda"])
        self.assertEqual((self.one("agenda")["erro"], self.one("agenda")["espera"]),
                         ("O CronologIA recusou: As ferramentas estão desligadas no CronologIA. Toque em Atualizar agora para tentar de novo. Se continuar, desmarque a lista.", False))
        # escondido no CronologIA, o calendário fora do ar não faz falta
        self.apps.home["cronologia"]["calendarios"] = {"calendarios": [dict(personal, fora_do_ar=True, oculto=True), dict(home, oculto=True)]}
        self.p.ask_for(["agenda"])
        self.assertEqual((self.one("agenda")["erro"], len(pl.view("Próximos 30 dias"))), ("", 1))

    def test_as_tarefas_antes_de_o_resolvia_ler_as_listas(self):
        self.p.choose("tarefas", True)
        before = self.g.spreadsheet("Casa — Tarefas").view("Tarefas")
        self.apps.home["resolvia"] = {"resumo": {"listas": []}, "tarefas": {"encontradas": 0, "mostrando": 0, "tarefas": []}}
        self.p.ask_for(["tarefas"])
        self.assertEqual((self.one("tarefas")["erro"], self.one("tarefas")["espera"], self.g.spreadsheet("Casa — Tarefas").view("Tarefas")),
                         ("O ResolvIA ainda não leu as listas. A planilha fica como estava.", True, before))

    def test_o_fixo_que_o_dia_util_leva_para_o_outro_mes(self):
        """O GerencIA só acha um fixo no período do mês dele: o aluguel de 1/1, adiantado para 31/12, só vem em quem pede janeiro."""
        def f(a):
            v = [{"id": "f1", "data": "2026-12-31", "descricao": "Aluguel", "valor": 1000}] if a["de"] <= "2027-01-01" <= a["ate"] else []
            return {"encontrados": len(v), "mostrando": len(v), "lancamentos": v}
        self.assertEqual([(x.title, [y[1] for y in x.rows]) for x in self.read("lancamentos", "gerencia", "lancamentos", f) if x.rows], [("Dezembro 2026", ["Aluguel"])])

    def test_o_preco_de_uma_busca_de_antes(self):
        """EconomIA 1.153.0: o preço que não veio na última busca diz o dia dele, sem o ano."""
        text = "Lista de compras (1 itens). Preços da última busca, de 22/12/2026.\n- Leite integral: mais barato no Mercado Sol, R$ 5,49{}; comprado 2 vezes, a última em 20/12/2026, a cada 7 dias"
        for rest, day, size, measurement, other_ones in (
                (", visto em 21/12 (Mercado Lua R$ 6,00), 1 L", date(2026, 12, 21), "1 L", "", "Mercado Lua R$ 6,00"),
                (", visto em 21/12, 2 L (R$ 2,75 por litro)", date(2026, 12, 21), "2 L", "R$ 2,75 por litro", ""),
                (", visto em 21/12", date(2026, 12, 21), "", "", ""),
                (", visto em 23/12, 1 L", date(2026, 12, 23), "1 L", "", ""),  # o Buscar de um item só, depois da busca de todos
                (", visto em 30/12, 1 L", date(2025, 12, 30), "1 L", "", ""),
                (" (Mercado Lua R$ 6,00 visto em 21/12, Atacado (Vila) R$ 7,00), 500 ml (R$ 10,98 por litro)", date(2026, 12, 22), "500 ml", "R$ 10,98 por litro",
                 "Mercado Lua R$ 6,00 visto em 21/12, Atacado (Vila) R$ 7,00")):
            row = self.read("compras", "economia", "lista", text.format(rest))[0].rows[0]
            self.assertEqual(row[3:9], ["Mercado Sol", 5.49, day, size, measurement, other_ones], rest)

    def test_varias_unidades_e_o_parecido(self):
        """O Preço é o de cada uma, também quando o EconomIA diz o total ao lado, e o Parecido diz que é um."""
        text = ("Lista de compras (2 itens). Preços da última busca, de 22/12/2026.\n- 3 × Café: mais barato no Amazon, R$ 9,00 (Mercado Sol R$ 14,00), 500 g (R$ 18,00 por kg); "
                "esse é o preço de cada uma, e as 3 unidades dão R$ 27,00\n- Asinha: mais barato no Atacado Norte, R$ 9,00 (Mercado Lua R$ 20,00 de um parecido); "
                "é um parecido: nenhuma loja tem o produto certo")
        rows = self.read("compras", "economia", "lista", text)[0].rows
        self.assertEqual([(r[0], r[1], r[3], r[4], r[8]) for r in rows], [("Café", 3, "Amazon", 9.0, "Mercado Sol R$ 14,00"),
                                                                          ("Asinha", 1, "Atacado Norte (parecido)", 9.0, "Mercado Lua R$ 20,00 de um parecido")])

    def test_a_nota_que_o_app_cortou(self):
        """O app corta a nota em 300 letras, como o JavaScript conta (um emoji vale 2): a planilha põe «…», e a metade do emoji sai."""
        truncated, middle = "🎂" + "x" * 298, "x" * 299 + "\ud83c"
        self.apps.home["resolvia"]["tarefas"] = lambda a: {"encontradas": 3, "mostrando": 3, "tarefas": [dict(TASKS[2], id=str(i), notas=n) for i, n in enumerate((truncated, middle, "curta 🎂"))]}
        self.p.choose("tarefas", True)
        self.assertEqual(self.one("tarefas")["erro"], "")
        self.assertEqual(sorted(x[9] for x in self.g.spreadsheet("Casa — Tarefas").view("Tarefas")[1:]), sorted([truncated + "…", "x" * 299 + "…", "curta 🎂"]))
        self.apps.home["cronologia"]["agenda"] = {"encontrados": 1, "mostrando": 1, "eventos": [
            {"id": "e1", "titulo": "Festa", "data": "2026-12-26", "dia_todo": True, "notas": middle, "local": "Rua " + "y" * 196}]}
        self.p.choose("agenda", True)
        row = self.g.spreadsheet("Casa — Agenda").view("Próximos 30 dias")[1]
        self.assertEqual((self.one("agenda")["erro"], row[7], row[10]), ("", "Rua " + "y" * 196 + "…", "x" * 299 + "…"))

    def test_a_lista_de_compras_que_nao_bate(self):
        for t in (SHOPPING.replace("(3 itens)", "(4 itens)"), "outra coisa", SHOPPING.replace("R$ 5,49 (Mercado Lua", "caro (Mercado Lua"), ""):
            self.no("não entendi", "compras", "economia", "lista", t, after=True)
        self.assertEqual(self.read("compras", "economia", "lista", "A lista de compras está vazia.")[0].rows, [])

    def test_o_item_que_so_tem_preco_num_site_novo(self):
        """O EconomIA deixa esse preço fora do mais barato e o diz assim; a planilha inteira parava de atualizar por causa dele."""
        t = ("Lista de compras (2 itens).\n- Perfume: tamanho 100: fora do mais barato, em site novo: Loja Lua R$ 89,90 (o site existe desde 01/12/2026); já comprado"
             "\n- Leite: sem preço na última busca")
        rows = self.read("compras", "economia", "lista", t)[0].rows
        self.assertEqual([(r[0], r[3], r[4]) for r in rows], [("Perfume: tamanho 100", "", None), ("Leite", "", None)])
        self.assertEqual([x["nome"] for x in board_apps._shopping_list(t)], ["Perfume: tamanho 100", "Leite"], "o quadro também acha o nome inteiro")

    def test_a_resposta_que_nao_e_a_de_sempre(self):
        for r in ("texto", {"investimentos": "x"}, ["x"]):
            self.no("não entendi", "investimentos", "gerencia", "investimentos", r, after=True)

    def test_sem_a_lista_inteira_nada_e_gravado(self):
        self.p.choose("tarefas", True)
        before = self.g.spreadsheet("Casa — Tarefas").view("Tarefas")
        self.apps.home["resolvia"]["tarefas"] = lambda a: {"encontradas": 9999, "mostrando": 1, "tarefas": TASKS[:1]}
        n = len(self.g.requests)
        self.p.ask_for()
        u = self.one("tarefas")
        self.assertIn("passou do que dá para ler de uma vez. A planilha fica como estava. Para tirar este aviso, desmarque a lista.", u["erro"])
        self.assertEqual((u["espera"], bool(u["abrir"]), len(self.g.requests)), (False, True, n))
        self.assertEqual(self.g.spreadsheet("Casa — Tarefas").view("Tarefas"), before)


class TestInGoogle(Base):
    def test_a_planilha_apagada_ou_na_lixeira_vira_outra_e_a_tela_diz(self):
        self.p.choose("tarefas", True)
        self.assertFalse(self.one("tarefas")["nova"])
        self.g.files["arquivo-inventado-1"]["trashed"] = True
        self.p.ask_for()
        u = self.one("tarefas")
        self.assertEqual((u["nova"], "arquivo-inventado-2" in u["abrir"], u["erro"]), (True, True, ""))
        self.g.files.pop("arquivo-inventado-2")
        self.g.files["outra-coisa-da-casa"] = {"marca": "x", "trashed": False, "name": "x"}
        self.p.ask_for()
        self.assertIn("arquivo-inventado-3", self.one("tarefas")["abrir"])
        self.t[0] += 8 * 86400
        self.assertFalse(self.one("tarefas")["nova"])  # uma semana depois, a frase sai

    def test_a_queda_no_meio_nao_cria_duas(self):
        self.g.lose = 1  # o Google criou, e a resposta não chegou
        self.p.choose("tarefas", True)
        u = self.one("tarefas")
        self.assertEqual((u["erro"], u["espera"], u["abrir"]), ("O Google não respondeu agora.", True, ""))
        self.p.iteration()
        self.assertEqual(len(self.g.files), 1)
        self.t[0] += 5 * 60
        self.p.iteration()
        u = self.one("tarefas")
        self.assertEqual((u["erro"], u["espera"], len(self.g.files), u["nova"]), ("", False, 1, False))
        self.assertEqual(self.g.spreadsheet("Casa — Tarefas").title_list(), ["Tarefas"])
        # criou, e a gravação não foi aceita: a próxima vez continua na mesma
        self.g.errors = [(200, {"id": "a", "trashed": False}), (200, {"sheets": []}), (400, {})]
        self.p.ask_for()
        self.assertEqual(self.one("tarefas")["erro"], "O Google recusou (400). Toque em Atualizar agora para tentar de novo.")
        self.p.ask_for()
        self.assertEqual((self.one("tarefas")["erro"], len(self.g.files)), ("", 1))

    def test_o_que_o_google_responde_pela_metade(self):
        self.g.errors = [(200, {"files": ["x", {}]}), (200, {})]
        self.p.choose("tarefas", True)
        self.assertEqual((self.one("tarefas")["erro"], self.one("tarefas")["espera"]), ("O Google não respondeu direito agora.", True))

    def test_a_api_desligada_leva_ao_lugar_certo(self):
        self.g.errors = [(200, {"files": []}), (200, {"id": "nova-de-mentira"}), (403, DISABLED_ONE)]
        self.p.choose("tarefas", True)
        u = self.one("tarefas")
        self.assertEqual(u["erro"], "Falta ativar a API do Google Planilhas. Depois de ativar, espere alguns minutos e toque em Atualizar agora.")
        self.assertEqual((u["link"][0], u["link"][1].split("=")[1], u["espera"]), ("Ativar a API", "sheets.googleapis.com", False))

    def test_o_login_que_venceu_para_tudo_e_volta_sozinho(self):
        self.p.choose("tarefas", True)
        self.p.choose("compras", True)
        self.when(2026, 12, 26, 6, 0)
        self.g.refresh = "outro"
        self.p.iteration()  # marca a primeira volta
        self.when(2026, 12, 27, 6, 0)
        self.p.iteration()
        v = self.p.public_item(self.apps.every_one())
        self.assertEqual((v["conta"]["vencido"], v["conta"]["conectado"]), (google_account.EXPIRED, False))
        self.assertEqual([(x["erro"], x["espera"]) for x in v["listas"] if x["on"]], [("", True), ("", True)])
        n = len(self.g.requests)
        for _ in range(3):
            self.t[0] += 60
            self.p.iteration()
        self.p.ask_for()
        self.assertEqual(len(self.g.requests), n)
        self.g.refresh = "rt-inventado-2"
        self.g.enter(self.account)
        self.p.ask_for()
        v = self.p.public_item(self.apps.every_one())
        self.assertEqual([(x["erro"], x["espera"], x["em"][:16]) for x in v["listas"] if x["on"]], [("", False, "2026-12-27T06:03")] * 2)
        self.assertEqual(len(self.g.files), 2)

    def test_outra_conta_e_outra_casa(self):
        self.p.choose("tarefas", True)
        home = self.kept["casa"]
        self.account.leave()
        self.g.sub, self.g.email = "2002", "beto.inventado@exemplo.com"
        self.g.enter(self.account)
        self.assertEqual(self.one("tarefas")["em"], "")  # a outra conta começa do nada
        self.g.files["arquivo-inventado-1"]["marca"] = "da outra conta"
        self.p.ask_for()
        self.assertEqual((len(self.g.files), self.one("tarefas")["nova"]), (2, False))
        # um backup trazido para outro computador: a mesma casa acha a mesma planilha pela marca
        os.remove(self.p.state_file)
        self.p.ask_for()
        self.assertEqual((len(self.g.files), self.kept["casa"]), (2, home))
        self.kept["casa"] = "outracasa"
        self.assertEqual(self.one("tarefas")["em"], "")


class TestDocuments(Base):
    def test_o_resumo_do_mes_um_documento_por_mes(self):
        self.p.choose("resumo", True)
        d = self.g.find("Casa — Resumo de novembro de 2026")
        self.assertIn("<h1>Casa</h1><p>Feito em 25/12.</p><ul><li>gastos: 10<ul><li>&lt;b&gt;x&lt;/b&gt;</li></ul></li></ul>", d["html"])
        self.assertEqual(self.one("resumo")["abrir"], "https://docs.google.com/document/d/arquivo-inventado-1/edit")
        self.p.iteration()
        self.when(2026, 12, 26, 7, 0)
        self.p.iteration()
        self.assertEqual((d["trocas"], len(self.g.files)), (0, 1))  # no mês, ele não é refeito sozinho
        self.p.ask_for(["resumo"])
        self.assertEqual((d["trocas"], len(self.g.files)), (1, 1))  # a pessoa pediu: o mesmo documento
        self.when(2027, 1, 1, 6, 0)
        self.p.iteration()
        self.assertEqual([a["name"] for a in self.g.files.values()], ["Casa — Resumo de novembro de 2026", "Casa — Resumo de dezembro de 2026"])
        self.assertFalse(self.one("resumo")["nova"])

    def test_um_bloco_do_memoria(self):
        self.assertEqual(self.p.blocks(), [{"id": "b1", "nome": "Mercado", "folhas": 2}, {"id": "b2", "nome": "Receitas da Carla <3", "folhas": 1}])
        self.p.choose("bloco:b1", True, "  Mercado  ")
        d = self.g.find("Casa — Mercado")
        self.assertIn("<title>Mercado</title>", d["html"])
        self.assertIn("<h1>Mercado</h1><h2>Compras do mês</h2><p>☐ leite</p><p>☑ <b>pão</b></p><p>Ver <a href=\"https://exemplo.com/a?x=1&amp;y=2\">a receita</a></p>", d["html"])
        self.assertIn("<p>O preço é &lt; 10 &amp; &gt; 5</p><p>Telefone do João: •••</p>", d["html"])
        self.p.choose("bloco:b2", True, "Outro nome")
        self.assertEqual([b["nome"] for b in self.p.public_item([])["blocos"]], ["Mercado", "Receitas da Carla <3"])  # o nome de agora
        self.assertIn('<span style="color:#0b67a8">Farinha</span> e <span style="font-size:15pt">ovos</span>', self.g.find("Casa — Receitas da Carla <3")["html"])

    def test_o_telefone_e_a_metade_de_um_emoji_nao_vao(self):
        """No nome do bloco, que vira o do arquivo e o título, e no Resumo do mês."""
        read = self.apps.home["memoria"]["ler_bloco"]
        self.apps.home["memoria"]["ler_bloco"] = lambda a: dict(read(a), nome="Marceneiro (11) 9 8888-7777 \ud83c")
        self.p.choose("bloco:b1", True, "Marceneiro")
        self.assertEqual(self.one("bloco:b1")["erro"], "")
        d = self.g.find("Casa — Marceneiro •••")
        self.assertIn("<title>Marceneiro •••</title>", d["html"])
        self.p.summary = lambda now: "# Casa\n\n- Dentista (11) 98888-7777 em 29/12 às 15:00 \ud83c"
        self.p.choose("resumo", True)
        self.assertIn("<li>Dentista ••• em 29/12 às 15:00 </li>", self.g.find("Casa — Resumo de novembro de 2026")["html"])

    def test_o_documento_so_muda_quando_o_texto_muda(self):
        self.p.choose("bloco:b1", True, "Mercado")
        d = self.g.find("Casa — Mercado")
        self.p.iteration()
        self.when(2026, 12, 26, 6, 0)
        self.p.iteration()
        self.assertEqual((d["trocas"], self.one("bloco:b1")["em"][:10]), (0, "2026-12-26"))
        self.apps.home["memoria"]["ler_bloco"] = {"id": "b1", "nome": "Feira", "folhas_no_bloco": 0, "folhas": []}
        self.when(2026, 12, 27, 6, 0)
        self.p.iteration()
        self.assertEqual(d["trocas"], 1)
        self.assertIn("<h1>Feira</h1><p>O bloco está vazio.</p>", d["html"])
        d["trashed"] = True
        self.p.ask_for()
        self.assertEqual((self.one("bloco:b1")["nova"], self.g.find("Casa — Feira")["trocas"]), (True, 0))
        self.apps.home["memoria"]["ler_bloco"] = lambda a: (400, "Bloco não encontrado.")
        self.p.ask_for()
        self.assertEqual((self.one("bloco:b1")["erro"], self.one("bloco:b1")["espera"]), ("O MemorIA recusou: Bloco não encontrado. Toque em Atualizar agora para tentar de novo. Se continuar, desmarque o bloco.", False))

    def test_um_bloco_grande_le_as_folhas_que_faltam(self):
        sheets = {n: f"Folha {n}\n" + "x" * 10 for n in range(1, 6)}
        requested = []

        def read_sheet(a):
            requested.append(a)
            n = a.get("numero") or int(a["folha"][1:])
            return {"id": f"f{n}", "bloco_id": "b1", "n": n, "texto": sheets[n]}
        self.apps.home["memoria"]["ler_folha"] = read_sheet
        self.apps.home["memoria"]["ler_bloco"] = {"id": "b1", "nome": "Mercado", "folhas_no_bloco": 5, "folhas": [
            {"n": 3, "id": "f3", "titulo": "Folha 3"}, {"n": 4, "id": "f4", "texto": "Folha 4… (continua: leia com memoria_ler_folha)"}, {"n": 5, "id": "f5", "texto": sheets[5]}]}
        name, read_items = D.read_blocks(self.p._use("memoria"), "b1")
        self.assertEqual((name, read_items), ("Mercado", [(n, sheets[n]) for n in range(1, 6)]))
        self.assertEqual(requested, [{"bloco": "b1", "numero": 1}, {"bloco": "b1", "numero": 2}, {"folha": "f3"}, {"folha": "f4"}])
        for f, excerpt in ((lambda a: {"bloco_id": "outro", "texto": "x"}, "mudou no meio"), (lambda a: "texto", "não entendi"), (lambda a: {"bloco_id": "b1", "texto": "x" * 1_000_001}, "grande demais")):
            self.apps.home["memoria"]["ler_folha"] = f
            with self.assertRaisesRegex(L.ListError, excerpt):
                D.read_blocks(self.p._use("memoria"), "b1")

    def test_o_texto_grande_demais_e_os_blocos_que_nao_vem(self):
        self.p.summary = lambda now: "x" * (P.MAX_BYTES + 1)
        self.p.choose("resumo", True)
        self.assertEqual(self.one("resumo")["erro"], "O texto é grande demais para um documento do Google. O documento fica como estava. Para tirar este aviso, desmarque o Resumo do mês.")
        self.apps.home["memoria"]["ler_bloco"] = {"id": "b1", "nome": "Mercado", "folhas_no_bloco": 1, "folhas": [{"n": 1, "id": "f1", "texto": "x" * (D.MAX_LETTERS + 1)}]}
        self.p.choose("bloco:b1", True, "Mercado")
        self.assertEqual(self.one("bloco:b1")["erro"], "O bloco é grande demais para um documento do Google. O documento fica como estava. Divida o bloco em dois no MemorIA ou desmarque o bloco.")
        for r in ("texto", {"blocos": 3}, []):
            self.apps.home["memoria"]["resumo"] = r
            with self.assertRaisesRegex(L.ListError, "não entendi"):
                self.p.blocks()
        del self.apps.home["memoria"]
        # no campo dos blocos, o botão é o Tentar de novo: a frase não fala do Atualizar agora
        with self.assertRaisesRegex(L.ListError, "^O MemorIA não está ligado ao CorrerIA. No MemorIA, ligue em Mais › Configurações › Integrações › CorrerIA.$"):
            self.p.blocks()

    def test_as_linhas_em_branco_de_uma_folha(self):
        """Em volta do texto, saem; no meio, ficam."""
        self.assertEqual(D.sheet_html(1, "\nBolo\n\n\nAssar.\n\nEsfriar.\n\n"), "<h2>Bolo</h2><p>Assar.</p><p></p><p>Esfriar.</p>")

    def test_as_marcas_e_os_enderecos(self):
        self.assertEqual(D.row_html("Veja (https://exemplo.com/a_(b)). **a {verde:b}** {roxo:x}"),
                         'Veja (<a href="https://exemplo.com/a_(b)">https://exemplo.com/a_(b)</a>). <b>a <span style="color:#3f7a17">b</span></b> {roxo:x}')
        self.assertEqual(D.row_html("https://exemplo.com/Sol_(estrela)."), '<a href="https://exemplo.com/Sol_(estrela)">https://exemplo.com/Sol_(estrela)</a>.')
        self.assertEqual(D.row_html('[x](javascript:alert(1)) <img src=x onerror="y">'), "[x](javascript:alert(1)) &lt;img src=x onerror=&quot;y&quot;&gt;")
        self.assertEqual(D.without_brands("**Oi {azul:você}** [aqui](https://a.b/c) https://d.e"), "Oi você aqui https://d.e")
        self.assertEqual(D.sheet_html(3, "\n[x] feito\n\n"), "<h2>Folha 3</h2><p>☑ feito</p>")
        self.assertEqual(D.sheet_html(1, " \n"), "")
        self.assertEqual(D.md_html("t", "## A\n- x\n- **y**\nfim").split("<body>")[1], "<h2>A</h2><ul><li>x</li><li><b>y</b></li></ul><p>fim</p></body></html>")


class TestWhatStays(unittest.TestCase):
    def test_so_o_numero_sai(self):
        for before, after in (("Conta de telefone", "Conta de telefone"), ("Telefone sem fio", "Telefone sem fio"), ("ligar (11) 99999-1234 hoje", "ligar ••• hoje"),
                              ("+55 11 99999-1234", "•••"), ("11 99999-1234", "•••"), ("99999-1234", "•••"), ("Telefone da Maria do 3 andar: 3333-4444", "Telefone da Maria do 3 andar: •••"),
                              ("tel. 33334444", "tel. •••"), ("(11) 9 8888-7777", "•••"), ("11 9 8888-7777", "•••"), ("+55 (11) 9 8888-7777", "•••"),
                              ("9 8888-7777", "•••"), ("WhatsApp da Ana: 9 8888 7777", "WhatsApp da Ana: •••"), ("SN: 5CD1234ABC", "SN: •••"),
                              ("Lote 9 2026-2027", "Lote 9 2026-2027"), ("Bloco 12 9 2025 2026", "Bloco 12 9 2025 2026"), ("R$ 12.345,67 em 25/12/2026 às 19:30", "R$ 12.345,67 em 25/12/2026 às 19:30"),
                              ("IMEI 356938035643809", "IMEI •••"), ("35 693803 564380 9", "•••"), ("código 123456789012345", "código 123456789012345"),
                              ("anotar o número de série da TV", "anotar o número de série da TV"), ("Número de série: ABC1234", "Número de série: •••"), ("S/N XK-99812", "S/N •••"),
                              ("Rua do Sol, s/n, 90000-000", "Rua do Sol, s/n, 90000-000"), ("ano letivo 2024-2025", "ano letivo 2024-2025"), ("Pedido 912345678", "Pedido 912345678"),
                              ("Boleto 34191.79001 01043.510047", "Boleto 34191.79001 01043.510047")):
            self.assertEqual(L.strip_numbers(before), after)

    def test_o_telefone_no_meio_da_frase(self):
        """O ponto, a vírgula e a barra da própria frase não seguram o número."""
        for before, after in (("Ligar para a Ana no 11 98888-7777.", "Ligar para a Ana no •••."), ("Dentista, 11 98888-7777, com a Ana", "Dentista, •••, com a Ana"),
                              ("Encanador 3333-4444, e o Beto 98888-7777.", "Encanador •••, e o Beto •••."), ("11 9 8888-7777, amanhã", "•••, amanhã"),
                              ("Ana,98888-7777", "Ana,•••"), ("Ana-98888-7777", "Ana-•••"), ("98888-7777/3333-4444", "•••/•••"), ("3333-4444/98888-7777", "•••/•••"),
                              ("98888 - 7777", "•••"), ("98888\u20137777", "•••"), ("9 8888 7777", "•••"), ("11-98888-7777", "•••"), ("11.98888.7777", "•••"), ("011 98888-7777", "•••"),
                              ("Beto: 9 4123 4567", "Beto: •••"), ("9 88887777", "•••"), ("Consumo 9 1450 1320", "Consumo •••"),  # na dúvida, some
                              ("Número de série: 12345-678", "Número de série: •••"), ("SN: 12345-678", "SN: •••"), ("IMEI 12345-678", "IMEI •••"), ("3333-4444/4445", "•••/4445"),
                              ("https://wa.me/5511988887777", "https://wa.me/•••"), ("tel.3333 4444.", "tel.•••."), ("98888-7777\n22 pregos", "•••\n22 pregos"), ("Quarto 12\n98888-7777", "Quarto 12\n•••")):
            self.assertEqual(L.strip_numbers(before), after)

    def test_o_que_parece_e_nao_e(self):
        for stays in ("ano letivo 2024-2025.", "2024\u20132025", "Rua do Sol, SN - 13000-000", "Rua do Sol, s/n - 13000-000, Campinas", "NF 4321-5678/2026", "Processo 4321-5678/2026.",
                     "7891234567895", "2026-12-25", "10/11/2026 08:00", "4321-5678-9012-3456", "12.345.678/0001-90", "123.456.789-09", "https://loja.exemplo/p/3333-4444", "Faixa 2000 - 3000",
                     "550e8400-e29b-4821-7733-446655440000", "Medidas 190 x 90 x 2000", "Valor 98.888,77", "Nota 000.123.456"):
            self.assertEqual(L.strip_numbers(stays), stays)

    def test_a_serie_sem_o_n_de(self):
        """«Série ABC12345», sem o «nº de», ia inteiro para as planilhas e para o Gemini Notebook. A série da TV e a da escola ficam."""
        for before, after in (("Geladeira, Série ABC12345", "Geladeira, Série •••"), ("série: RZ8N70ABCDE", "série: •••"), ("Série nº 5CD1234ABC.", "Série nº •••."),
                              ("serie no 12345678", "serie no •••"), ("TV, série (12-3456-78), na sala", "TV, série (•••), na sala"), ("Série 2021-33445", "Série •••")):
            self.assertEqual(L.strip_numbers(before), after)
        for stays in ("Ver a série 1883", "Série 90210", "Série 9-1-1", "série S01E02-E03", "série 1x01-1x08", "série 20h30-22h00", "Estreia da série 25/12/2026", "série 2026-12-25",
                     "Estreia da série 10/2026", "série 12-2026, na TV", "Série 25-12-2026", "Série 15-12-10-8 no supino", "Série 11-22-63",
                     "1ª série 2024-2025", "série 1000 Quilos", "uma série de 12 aulas", "Impressora série L3250", "TV da série CU7000", "as séries 12345678"):
            self.assertEqual(L.strip_numbers(stays), stays)

    def test_os_valores(self):
        self.assertEqual([L._num(x) for x in (None, "", True, "2 pares", "3", "3,5", 4, float("nan"))], [None, None, None, None, 3, 3.5, 4, None])
        self.assertEqual([L._day(x) for x in ("2026-02-30", "x", None, "05/01/2027", "2026-12-25 10:00")], [None, None, None, date(2027, 1, 5), date(2026, 12, 25)])
        self.assertEqual([L._time(x) for x in ("", "25:00", "07:30")], [None, None, 450])
        self.assertEqual(len(L._txt("x" * 60_000)), 49_001)
        self.assertEqual(L._txt(" a  b \n c "), "a b\nc")
        self.assertEqual(P.cell(date(2026, 12, 25), L.DATA), {"userEnteredValue": {"numberValue": 46381}})


class TestSchedule(Base):
    def test_todo_dia_na_hora_marcada(self):
        self.p.choose("compras", True)
        self.p.iteration()  # a primeira volta só marca o dia: a lista já foi feita quando a pessoa escolheu
        self.assertEqual(self.p.public_item([])["proxima"], "2026-12-26T06:00")
        n = len(self.g.requests_to(":batchUpdate"))
        for when, done_list in (((2026, 12, 26, 5, 59), 0), ((2026, 12, 26, 6, 0), 1), ((2026, 12, 26, 6, 1), 1), ((2026, 12, 26, 23, 0), 1), ((2026, 12, 29, 9, 0), 2)):
            self.when(*when)
            self.p.iteration()
            self.assertEqual(len(self.g.requests_to(":batchUpdate")) - n, done_list, when)

    def test_de_tantos_em_tantos_dias_e_so_quando_eu_pedir(self):
        self.p.choose("compras", True)
        self.p.when({"cada": 7, "hora": "20:30"})
        self.assertEqual(self.p.public_item([])["proxima"], "2026-12-25T20:30")
        self.p.iteration()  # às 15h, hoje às 20:30 ainda vale
        n = len(self.g.requests_to(":batchUpdate"))
        for when, done_list in (((2026, 12, 25, 20, 30), 1), ((2026, 12, 31, 21, 0), 1), ((2027, 1, 1, 20, 30), 2)):
            self.when(*when)
            self.p.iteration()
            self.assertEqual(len(self.g.requests_to(":batchUpdate")) - n, done_list, when)
        self.p.when({"cada": 0})
        self.when(2027, 3, 1, 21, 0)
        self.p.iteration()
        self.assertEqual((len(self.g.requests_to(":batchUpdate")) - n, self.p.public_item([])["proxima"]), (2, ""))
        for bad in ({"cada": 400}, {"cada": True}, {"cada": "7"}, {"hora": "6"}, {"hora": "06:10"}):
            with self.assertRaises(ValueError):
                self.p.when(bad)

    def test_a_proxima_antes_da_primeira_volta(self):
        self.p.choose("compras", True)
        self.assertEqual(self.p.public_item([])["proxima"], "2026-12-26T06:00")
        self.when(2026, 12, 25, 5, 0)
        self.assertEqual(self.p.public_item([])["proxima"], "2026-12-25T06:00")

    def test_o_app_fora_do_ar_espera_cada_vez_mais(self):
        self.apps.outside.add("economia")
        self.p.choose("compras", True)
        self.p.choose("tarefas", True)  # as outras vão
        wait_list = []
        for _ in range(5):
            u = self.one("compras")
            self.assertEqual((u["erro"], u["espera"]), ("O EconomIA não respondeu agora.", True))
            wait_list.append(round((self.p.state()["itens"]["compras"]["tentar"] - self.t[0]) / 60))
            self.t[0] += wait_list[-1] * 60 - 1
            n = len(self.apps.calls)
            self.p.run_queue()
            self.assertEqual(len(self.apps.calls), n)
            self.t[0] += 1
            self.p.run_queue()
        self.assertEqual(wait_list, [5, 15, 30, 60, 60])
        self.apps.outside.clear()
        self.p.ask_for(["compras"])  # o Atualizar agora não espera
        self.assertEqual((self.one("compras")["erro"], self.one("tarefas")["erro"]), ("", ""))

    def test_desligado_nada_acontece(self):
        self.is_enabled[0] = False
        self.p.choose("compras", True)
        self.p.iteration()
        self.assertEqual((self.g.files, self.one("compras")["espera"]), ({}, True))
        self.is_enabled[0] = True
        self.p.iteration()
        self.assertEqual(len(self.g.files), 1)

    def test_o_erro_que_ninguem_previu(self):
        self.apps.home["economia"]["lista"] = lambda a: 1 / 0
        self.p.choose("compras", True)
        u = self.one("compras")
        self.assertEqual((u["erro"], u["espera"]), ("Não consegui atualizar agora.", True))
        self.assertTrue(any("ZeroDivisionError" in x for x in self.log))

    def test_uma_por_vez(self):
        self.p.occasion.acquire()
        self.p.choose("compras", True)
        self.assertEqual(self.g.files, {})
        self.p.occasion.release()
        self.p.run_queue()
        self.assertEqual(len(self.g.files), 1)
        done = threading.Event()
        P.Spreadsheets(self.account, self.p.state_file, lambda: {}, lambda d: None, lambda: self.apps).background(done.set)
        self.assertTrue(done.wait(5))


class TestChoices(Base):
    def test_marcar_e_desmarcar(self):
        for x in ("tarefas", "compras"):
            self.p.choose(x, True)
        self.assertEqual(self.kept["listas"], ["compras", "tarefas"])  # na ordem da tela
        self.p.choose("compras", False)
        self.assertEqual((self.kept["listas"], len(self.g.files)), (["tarefas"], 2))  # a planilha fica no Drive
        self.p.choose("compras", True)
        self.assertEqual(len(self.g.files), 2)  # e volta a ser a mesma
        self.p.choose("bloco:b1", True, "")
        self.p.choose("bloco:b1", False)
        self.p.choose("resumo", False)
        self.assertEqual((self.kept["blocos"], self.kept["resumo"]), ([], False))
        for bad in ("outra", "", None, "bloco:"):
            with self.assertRaisesRegex(ValueError, "Lista desconhecida"):
                self.p.choose(bad, True)
        self.kept["blocos"] = [{"id": f"x{i}"} for i in range(P.MAX_BLOCKS)]
        with self.assertRaisesRegex(ValueError, "até 50 blocos"):
            self.p.choose("bloco:b1", True)

    def test_so_as_dos_apps_ligados_e_as_ja_marcadas(self):
        v = self.p.public_item(self.apps.every_one())
        self.assertEqual([x["id"] for x in v["listas"]], ["lancamentos", "investimentos", "itens", "compras", "tarefas", "agenda"])
        self.assertEqual(([x["on"] for x in v["listas"]], v["memoria"], v["resumo"]["on"], v["cada"], v["hora"]), ([False] * 6, True, False, 1, "06:00"))
        self.p.choose("compras", True)
        v = self.p.public_item([{"app": {"app": "inventario"}, "nome": "resumo"}])
        self.assertEqual(([x["id"] for x in v["listas"]], v["memoria"]), (["compras"], False))

    def test_o_estado_estragado_recomeca(self):
        for text in ("{", "[]", '{"itens": 3}'):
            with open(self.p.state_file, "w", encoding="utf-8") as f:
                f.write(text)
            self.assertEqual(self.p.state()["itens"], {})
        self.kept.update(cada="x", hora="99", listas=["tarefas", "nada"], blocos="x")
        e = self.p.choices()
        self.assertEqual((e["cada"], e["hora"], e["listas"], e["blocos"]), (1, "06:00", ["tarefas"], []))
        self.p.forget()
        self.p.forget()
        self.assertFalse(os.path.exists(self.p.state_file))
        self.assertEqual(P._iso_day("x"), None)


class TestViaAI(Base):
    def test_ver_e_atualizar_uma(self):
        for x in ("lancamentos", "tarefas", "resumo"):
            self.p.choose(x, True)
        self.p.choose("bloco:b1", True, "Mercado")
        v = json.loads(self.p.text())
        self.assertEqual((v["conectado"], v["atualiza"], [x["nome"] for x in v["arquivos"]]), (True, "todo dia às 06:00", ["Lançamentos", "Tarefas", "Resumo do mês", "Mercado"]))
        self.assertEqual((v["arquivos"][0]["app"], v["arquivos"][0]["tipo"], v["arquivos"][3]["app"], v["arquivos"][3]["tipo"], "app" in v["arquivos"][2]),
                         ("GerencIA", "planilha", "MemorIA", "documento", False))
        self.assertEqual(self.p.refresh("lancamentos"), "Lançamentos: em dia, com 6 linhas. https://docs.google.com/spreadsheets/d/arquivo-inventado-1/edit#gid=202612")
        self.assertIn("Mercado: em dia. https://docs.google.com/document/d/", self.p.refresh("merc"))
        self.assertEqual(self.g.find("Casa — Mercado")["trocas"], 1)
        self.apps.home["resolvia"]["tarefas"] = {"encontradas": 1, "mostrando": 1, "tarefas": TASKS[:1]}
        self.assertIn("com 1 linha.", self.p.refresh("Tarefas"))
        for which, excerpt in (("agenda", "Não achei essa lista. As escolhidas: Lançamentos, Tarefas, Resumo do mês, Mercado"), ("", "Não achei essa lista"), ("m", "Escolha uma só")):
            with self.assertRaisesRegex(ValueError, excerpt):
                self.p.refresh(which)

    def test_o_bloco_com_o_nome_de_uma_lista(self):
        """«Tarefas» é a lista: o bloco do MemorIA com o mesmo nome não impede de atualizá-la pelo nome."""
        read = self.apps.home["memoria"]["ler_bloco"]
        self.apps.home["memoria"]["ler_bloco"] = lambda a: dict(read(a), nome="Tarefas")
        self.p.choose("bloco:b1", True, "Tarefas")
        self.p.choose("tarefas", True)
        self.assertIn("Tarefas: em dia, com 3 linhas. https://docs.google.com/spreadsheets/d/", self.p.refresh("Tarefas"))
        # O bloco com o nome da chave de dentro de uma lista: vale o nome que a pessoa vê
        self.apps.home["memoria"]["ler_bloco"] = lambda a: dict(read(a), nome="Compras")
        self.p.choose("bloco:b1", False)
        self.p.choose("bloco:b1", True, "Compras")
        self.p.choose("compras", True)
        self.assertIn("Compras: em dia. https://docs.google.com/document/d/", self.p.refresh("compras"))
        self.assertIn("Lista de compras: em dia", self.p.refresh("Lista de compras"))

    def test_as_falhas_na_resposta(self):
        with self.assertRaisesRegex(ValueError, "Nenhuma lista foi escolhida"):
            self.p.refresh("tarefas")
        self.p.choose("tarefas", True)
        self.p.when({"cada": 3})
        self.g.errors = [(403, DISABLED_ONE)]
        with self.assertRaisesRegex(ValueError, r"Tarefas: Falta ativar a API do Google Drive\..* https://console.cloud.google.com/flows/enableapi\?apiid=drive.googleapis.com"):
            self.p.refresh("tarefas")
        v = json.loads(self.p.text())
        self.assertEqual((v["atualiza"], v["arquivos"][0]["erro"][:12]), ("a cada 3 dias às 06:00", "Falta ativar"))
        self.apps.outside.add("resolvia")
        with self.assertRaisesRegex(ValueError, "O ResolvIA não respondeu agora"):
            self.p.refresh("tarefas")
        self.assertTrue(json.loads(self.p.text())["arquivos"][0]["na_fila"])
        self.p.when({"cada": 0})
        self.assertEqual(json.loads(self.p.text())["atualiza"], "só quando a pessoa pedir")
        self.p.occasion = type("Ocupada", (), {"acquire": lambda s, timeout=0: False})()
        with self.assertRaisesRegex(ValueError, "sendo atualizadas agora"):
            self.p.refresh("tarefas")
        self.account._expired()
        self.assertEqual(json.loads(self.p.text())["login"], google_account.EXPIRED)
        with self.assertRaisesRegex(ValueError, "O login do Google venceu"):
            self.p.refresh("tarefas")
        self.account.leave()
        with self.assertRaisesRegex(ValueError, "não está na conta do Google"):
            self.p.refresh("tarefas")

    def test_o_link_so_com_um_id_certo(self):
        self.assertEqual([P.Spreadsheets.address(x) for x in ({}, {"id": "a b/c?d=eeee", "em": 1}, {"id": "arquivo-certo"})], ["", "", ""])
        self.assertEqual(P.Spreadsheets.address({"id": "arquivo-certo", "em": 1}), "https://docs.google.com/spreadsheets/d/arquivo-certo/edit")
        self.assertEqual(error(403, "x")[0], 403)


if __name__ == "__main__":
    unittest.main()

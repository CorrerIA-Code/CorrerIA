"""As etapas prontas das rondas e os quadros: o que some com a opção desligada no módulo, o que cada leitura conta, a frase de quando não há
nada e a tela que o Abrir mostra. Dados inventados."""
import json
import unittest
from types import SimpleNamespace

from tests.base import BOARD as board
from tests.test_rounds import Base, S, tool_def
from integrations import air_quality
from services import round_catalog, rounds

CATALOG = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
# A opção do módulo e as etapas que só fazem sentido com ela
STAGES_OF = {
    "resolvia.prazos": ("hoje", "sem_prazo", "semana", "paradas", "tarefas"),
    "resolvia.externos": ("externos",),
    "memoria.categorias": ("sem_categoria",),
    "odisseia.jogos": ("quero_jogar", "jogos_alta"),
    "odisseia.livros": ("quero_ler",),
    "odisseia.historico": ("quem_viu",),
}


def every_tool():
    """Uma casa com todas as ferramentas que as rondas prontas usam."""
    return sorted({f for r in rounds.DEFAULT.values() for e in r["etapas"] for f in rounds.needs_all(e)} | {f for e in CATALOG.values() for f in rounds.needs_all(e)})


def house(features=None):
    apps_ = [{"app": a, "ferramentas": "/f", "recursos": (features or {}).get(a, {})}
             for a in ("cronologia", "resolvia", "memoria", "gerencia", "economia", "inventario", "odisseia")]
    ids = every_tool()
    return SimpleNamespace(every_one=lambda: [{"id": i, "app": {"app": i.split("_")[0]}} for i in ids],
                           apps=SimpleNamespace(item_list=lambda: apps_), use=lambda *a, **k: ("{}", None))


def shown(tool_def_):
    return {e["id"] for r in rounds.available(tool_def_) for e in r["etapas"]}


class TestOptionOff(Base):
    def test_a_etapa_some_com_a_opcao_desligada_no_modulo(self):
        self.addCleanup(rounds.build, {})
        rounds.build({"rondas": {"mteste": {"nome": "Todas", "onde": False, "etapas": [{"id": "jogos_alta", "de": "mais.jogos_alta"}, {"id": "sem_prazo", "de": "mais.sem_prazo"},
                                                                                    {"id": "paradas", "de": "mais.paradas"}]}}})
        with_all = shown(house())
        for key, stages in STAGES_OF.items():
            app, rid = key.split(".")
            without = shown(house({app: {rid: False}}))
            for eid in stages:
                with self.subTest(key, etapa=eid):
                    self.assertIn(eid, with_all, "o módulo que não diz: vale")
                    self.assertIn(eid, shown(house({app: {rid: True}})))
                    self.assertNotIn(eid, without)
            self.assertIn("hoje" if app != "resolvia" else "comece", without, "as outras ficam")

    def test_o_adicionar_etapa_e_a_ia_tambem_escondem(self):
        a = self.enable("resolvia", "ResolvIA", [tool_def("tarefas"), tool_def("resumo")], {})

        def ready():
            S.APPS.item_list(force=True)
            S.APPS._tool_def.clear()
            ed = self.j("/api/rondas/editor")[1]
            week = next(r for r in ed["rondas"] if r["id"] == "semana")
            return {c["de"]: c["ligada"] for c in ed["catalogo"]}, {e["id"]: e["ligada"] for e in week["etapas"]}
        catalog, week = ready()
        self.assertEqual((catalog["mais.hoje"], catalog["mais.externos"], week["hoje"], week["externos"]), (True, True, True, True))
        a.publish(S.SHARE_DIR, "resolvia", features={"prazos": False, "externos": True})
        catalog, week = ready()
        self.assertEqual((catalog["mais.hoje"], catalog["mais.externos"], week["hoje"], week["externos"]), (False, True, False, True))
        listed = S.ready_steps_text({"app": "resolvia"})
        self.assertIn("mais.externos", listed)
        self.assertNotIn("mais.hoje", listed)
        self.assertIn("(o módulo ou a opção dele está desligado)", S.ready_steps_text({"app": "resolvia", "todas": True}))
        self.assertIn("fica guardada", S.view_round_text("semana"))


class TestCatalog(unittest.TestCase):
    def test_a_ronda_da_pessoa_nao_muda_a_pronta(self):
        self.addCleanup(rounds.build, {})
        self.assertIs(rounds.DEFAULT, round_catalog.DEFAULT)
        before = json.dumps(round_catalog.DEFAULT, default=list)
        rounds.build({"rondas": {"semana": {"nome": "A minha", "onde": False, "etapas": [{"id": "hoje", "de": "mais.hoje", "pergunta": "Já deu?"}]}}})
        rounds.ROUNDS["casa"]["etapas"][0]["pergunta"] = "Outra?"
        self.assertEqual([e["pergunta"] for e in rounds.ROUNDS["semana"]["etapas"]], ["Já deu?"], "a mudada só tem o que a pessoa pôs")
        self.assertEqual(json.dumps(round_catalog.DEFAULT, default=list), before)

    def test_cada_etapa_diz_de_onde_veio(self):
        for rid, r in rounds.DEFAULT.items():
            for e in r["etapas"]:
                self.assertEqual((e["orig"], e["da"]), (e["id"], "mais" if e.get("de") else rid))
                self.assertLessEqual(len(r["etapas"]), rounds.MAX_STAGES, "a pessoa consegue salvar a pronta mudada")


class TestNewStages(unittest.TestCase):
    """As funções de dezembro: a etapa só existe com a ferramenta que o módulo publica quando a opção está ligada."""
    PLACE = {"reembolsos": ("financas", "recebidos"), "cardapio": ("semana", "consumiveis_semana"), "cardapio_compras": ("compras", "repor"), "encomendas": ("chegada", None),
             "vacinas": ("mes", "rotinas"), "carros": ("mes", "vacinas"), "documentos": ("viagem", "ferias"), "lendo": ("lazer", "continuar"), "continuacoes": ("lazer", "colecoes"),
             "dividir": ("semana", "por_pessoa")}

    def test_onde_cada_uma_entra(self):
        for eid, (rid, after) in self.PLACE.items():
            ids = [e["id"] for e in rounds.DEFAULT[rid]["etapas"]]
            with self.subTest(eid):
                self.assertEqual(ids.index(eid), ids.index(after) + 1 if after else 0)
                self.assertTrue(CATALOG[eid]["se_tem"], "sem nada para responder, não pergunta")
                self.assertIn(CATALOG[eid]["grupo"], rounds.EMPTY)
        self.assertIn("documentos", [e["id"] for e in rounds.DEFAULT["mes"]["etapas"]])

    def test_some_sem_a_ferramenta_e_aparece_com_ela(self):
        for eid, (rid, _) in self.PLACE.items():
            tool = rounds.needs_all(CATALOG[eid])[-1]
            home = house()
            ids = [f for f in every_tool() if f != tool]
            home.every_one = lambda ids=ids: [{"id": i, "app": {"app": i.split("_")[0]}} for i in ids]
            with self.subTest(eid):
                self.assertIn(eid, {e["id"] for r in rounds.available(house()) if r["id"] == rid for e in r["etapas"]})
                self.assertNotIn(eid, {e["id"] for r in rounds.available(home) if r["id"] == rid for e in r["etapas"]})
        for app, rid, eid in (("gerencia", "reembolsos", "reembolsos"), ("memoria", "cardapio", "cardapio"), ("odisseia", "livros", "lendo"), ("resolvia", "responsaveis", "dividir")):
            self.assertNotIn(eid, shown(house({app: {rid: False}})), eid)

    def test_a_ronda_que_a_pessoa_mudou_nao_ganha_etapa(self):
        self.addCleanup(rounds.build, {})
        rounds.build({"rondas": {"financas": {"nome": "Minhas contas", "onde": False, "etapas": [{"id": "saldo", "de": "mais.saldo"}, {"id": "recebidos", "de": "mais.recebidos"}]}}})
        self.assertEqual([e["id"] for e in rounds.ROUNDS["financas"]["etapas"]], ["saldo", "recebidos"])
        self.assertIn("mais.reembolsos", {c["de"] for c in rounds.catalog()}, "está no Adicionar etapa")

    def test_a_dividir_nao_le_de_novo_e_sai_sem_tarefas(self):
        stages = [e["id"] for e in rounds.DEFAULT["semana"]["etapas"]]
        i = stages.index("por_pessoa")
        self.assertIsNone(rounds.request("semana", "dividir", "", [], 1, 2))
        self.assertNotIn("dividir", rounds.nothing_to_ask("semana", stages, i, 0))
        self.assertIn("dividir", rounds.nothing_to_ask("semana", stages, i, 2))
        self.assertIn("valer true", rounds.context("semana", "dividir", ""))
        self.assertIn("some 1 quando há tarefas sem dono", CATALOG["por_pessoa"]["pedido"], "a casa em que nenhuma tarefa tem dono é a que mais precisa dividir")

    def test_o_link_abre_a_familia(self):
        for eid in ("vacinas", "carros", "documentos"):
            self.assertEqual(rounds.open_("mes", eid, "", {"cronologia": "/app/x"})["href"], "/app/x/mais/avisos")


def one_stage_round(eid, by_room=False):
    """Uma ronda da pessoa com essa etapa só, posta pelo Adicionar etapa."""
    rounds.build({"rondas": {"mteste": {"nome": "A minha", "onde": by_room, "etapas": [{"id": eid, "de": f"mais.{eid}"}]}}})


class TestStagesOfTheOwner(unittest.TestCase):
    """As que entraram nas rondas prontas, as que ficaram só no Adicionar etapa e as que saíram das prontas."""
    READY = {"acerto": ("mes", "faturas_email", ("gerencia_acertar", "gerencia_acerto")),
             "contas_ano": ("mes", "acerto", ("gerencia_contas_do_ano", "gerencia_atualizar_investimento")),
             "encomendas_viagem": ("viagem", "lista_viagem", ("correria_encomendas",)),
             "novidades_assuntos": ("lazer", "continuacoes", ("correria_cuidar_do_assunto", "correria_assuntos_acompanhados"))}
    ONLY_TO_ADD = {"medidas": ("cronologia_anotar_medida", "cronologia_medidas"), "emprestados": ("inventario_editar_item", "inventario_buscar_itens"),
                   "antecipar": ("gerencia_financiamentos",), "no_lugar": ("inventario_conferir_comodo", "inventario_buscar_itens", "inventario_resumo"),
                   "paradas": ("resolvia_editar_tarefa", "resolvia_tarefas"), "mes_fecha": ("gerencia_mes_fecha", "gerencia_previsao_mes"),
                   "beneficios_cartoes": ("gerencia_procurar_beneficios",)}

    def setUp(self):
        self.addCleanup(rounds.build, {})

    def test_onde_cada_uma_entra(self):
        in_ready = {e["id"] for r in rounds.DEFAULT.values() for e in r["etapas"]}
        for eid, (rid, after, needs) in self.READY.items():
            ids = [e["id"] for e in rounds.DEFAULT[rid]["etapas"]]
            with self.subTest(eid):
                self.assertEqual((ids[ids.index(after) + 1], rounds.needs_all(CATALOG[eid]), CATALOG[eid]["se_tem"]), (eid, needs, True))
                self.assertEqual([r for r, x in rounds.DEFAULT.items() if eid in [e["id"] for e in x["etapas"]]], [rid], "só nesta ronda")
        listed = {c["de"] for c in rounds.catalog()}
        for eid, needs in self.ONLY_TO_ADD.items():
            with self.subTest(eid):
                self.assertNotIn(eid, in_ready)
                self.assertIn(f"mais.{eid}", listed, "está no Adicionar etapa")
                self.assertEqual(rounds.needs_all(CATALOG[eid]), needs)

    def test_cada_uma_some_com_o_que_esta_desligado(self):
        rounds.build({"rondas": {"mtodas": {"nome": "Todas", "onde": False, "etapas": [{"id": x, "de": f"mais.{x}"} for x in (*self.READY, *self.ONLY_TO_ADD)]}}})
        everything = (*self.READY, *self.ONLY_TO_ADD)
        self.assertEqual([x for x in everything if x not in shown(house())], [])
        for eid in everything:
            for tool in rounds.needs_all(CATALOG[eid]):
                home = house()
                home.every_one = lambda tool=tool: [{"id": i, "app": {"app": i.split("_")[0]}} for i in every_tool() if i != tool]
                with self.subTest(eid, sem=tool):
                    self.assertNotIn(eid, shown(home))
        for app, off, eid in (("gerencia", {"dividir": False}, "acerto"), ("gerencia", {"contas_do_ano": False}, "contas_ano"), ("gerencia", {"financiamentos": False}, "antecipar"),
                              ("inventario", {"areas": False, "bens": False}, "emprestados")):
            with self.subTest(eid, desligado=off):
                self.assertNotIn(eid, shown(house({app: off})))
        for off in ({"areas": False}, {"bens": False}):
            self.assertIn("emprestados", shown(house({"inventario": off})), "um bem também se empresta")

    def test_a_ronda_que_a_pessoa_mudou_nao_perde_nem_ganha(self):
        mine = {"semana": [("hoje", "mais.hoje"), ("paradas", "mais.paradas")], "financas": [("mes_fecha", "mais.mes_fecha"), ("beneficios_cartoes", "mais.beneficios_cartoes"), ("saldo", "mais.saldo")],
                "mes": [("gastos", "mes.gastos")], "viagem": [("voos", "mais.voos")], "lazer": [("continuar", "mais.continuar")]}
        rounds.build({"rondas": {rid: {"nome": "A minha", "onde": False, "etapas": [{"id": eid, "de": src} for eid, src in stages]} for rid, stages in mine.items()}})
        for rid, stages in mine.items():
            self.assertEqual([e["id"] for e in rounds.ROUNDS[rid]["etapas"]], [eid for eid, _ in stages], rid)
        self.assertEqual(rounds._ready("semana.paradas")["id"], "paradas", "gravada pelo nome da ronda de antes, a etapa ainda se acha")
        self.assertIsNone(rounds._ready("semana.nada"))
        self.assertIsNone(rounds._ready("nada.paradas"))

    def test_o_que_a_etapa_le(self):
        self.assertIn("quem deve a quem", CATALOG["acerto"]["pedido"])
        self.assertIn("TOTAL é 1 se onde_guarda diz um investimento", CATALOG["contas_ano"]["pedido"], "num GerencIA de antes, quem não guarda não ouve a pergunta")
        self.assertIn("Nunca os dois", CATALOG["contas_ano"]["depois"], "o aporte não conta duas vezes")
        trip = CATALOG["encomendas_viagem"]["pedido"]
        self.assertIn("Se houver a ferramenta cronologia_resumo", trip)
        self.assertIn("com a casa vazia", trip)
        self.assertIn("não diga se estão bons nem ruins", CATALOG["medidas"]["pedido"])
        self.assertNotIn("se_tem", CATALOG["medidas"], "a primeira medida também se anota")
        self.assertIn("Nada é gravado", CATALOG["antecipar"]["depois"])
        self.assertEqual((rounds.empty("mes", "acerto", 0), rounds.empty("viagem", "encomendas_viagem", 0), rounds.empty("lazer", "novidades_assuntos", 2)),
                         ("Ninguém deve nada a ninguém.", "Nenhuma encomenda chega com a casa vazia.", "2 novidades no CorrerIA."))

    def test_o_comodo_no_lugar_e_um_por_vez_com_a_lista_inteira(self):
        one_stage_round("no_lugar", by_room=True)
        room = rounds.request("mteste", "no_lugar", "Sala", [], 1, 1)
        self.assertIn("com o cômodo «Sala»", room)
        self.assertIn(rounds.EVERY_ONE, room)
        self.assertNotIn(rounds.AT_MOST, room)
        self.assertEqual(rounds.open_("mteste", "no_lugar", "Sala", {"inventario": "/app/x"})["href"], "/app/x/comodo/Sala")
        one_stage_round("no_lugar")
        free = rounds.request("mteste", "no_lugar", "", [], 1, 1)
        self.assertIn("Um cômodo só: use inventario_resumo", free)
        self.assertNotIn("«»", free)
        self.assertIn(rounds.AT_MOST, rounds.request("casa", "item_novo", "Sala", [], 1, 9), "as outras etapas continuam curtas")
        rounds.build({"rondas": {"mteste": {"nome": "A minha", "onde": False, "etapas": [{"id": "no_lugar", "de": "mais.no_lugar", "pedido": "Só o quarto."}]}}})
        self.assertIn("Só o quarto.", rounds.request("mteste", "no_lugar", "", [], 1, 1), "o que a pessoa escreveu no modo avançado vale")

    def test_os_emprestados_do_comodo(self):
        one_stage_round("emprestados", by_room=True)
        self.assertIn("emprestados true e o cômodo «Sala» e conte", rounds.request("mteste", "emprestados", "Sala", [], 1, 1))
        one_stage_round("emprestados")
        self.assertIn("emprestados true e conte", rounds.request("mteste", "emprestados", "", [], 1, 1))


class TestReadings(unittest.TestCase):
    def test_o_aviso_de_perigo_vem_antes_da_previsao(self):
        p = CATALOG["tempo_hoje"]["pedido"]
        self.assertIn("avisos_de_perigo", p)
        self.assertIn("O TOTAL é 1 se há aviso de perigo", p)
        self.assertNotIn("cronologia_resumo", rounds.needs_all(CATALOG["tempo_hoje"]), "um CronologIA de antes: a etapa continua, só com o tempo")

    def test_a_pilha_e_o_combustivel(self):
        self.assertIn("Se houver a ferramenta inventario_pilhas", CATALOG["baterias"]["pedido"])
        self.assertIn("com qual dos dois abastecer", CATALOG["combustivel"]["pedido"])

    def test_a_correcao_urgente_conta(self):
        p = CATALOG["casa_em_dia"]["pedido"]
        self.assertLess(p.index("a correção urgente"), p.index("as atualizações pendentes"), "ela vem primeiro")
        self.assertIn("mais 1 se há a correção urgente", p)

    def test_o_ar_ruim_conta_como_a_chuva(self):
        fine = {word for _, level, word, _ in air_quality.LEVELS if level in ("good", "moderate")}
        self.assertEqual(fine, {"Boa", "Moderada"}, "as palavras que a leitura do ar usa")
        self.assertIn("se a qualidade do ar não é Boa nem Moderada", CATALOG["tempo_hoje"]["pedido"])

    def test_os_gastos_olham_o_limite_e_estao_na_revisao(self):
        self.assertIn("limite", CATALOG["gastos_mes"]["pedido"])
        ids = [e["id"] for e in rounds.DEFAULT["revisao"]["etapas"]]
        self.assertEqual(ids[ids.index("subiu") + 1], "gastos_mes")
        self.assertIn("o orçamento", rounds.DEFAULT["revisao"]["resumo"])

    def test_os_remedios_da_viagem_pela_conta_do_cronologia(self):
        e = CATALOG["remedios_levar"]
        self.assertIn("Se houver a ferramenta cronologia_remedios_da_viagem", e["pedido"])
        self.assertNotIn("cronologia_remedios_da_viagem", rounds.needs_all(e), "sem ela, a etapa continua")
        self.assertIn("cronologia_cadastros", rounds.needs_all(e))

    def test_para_conferir_nao_diz_so_fatura(self):
        self.assertEqual((CATALOG["faturas_email"]["titulo"], CATALOG["faturas_email"]["pergunta"]), ("Para conferir", "Quer lançar algum desses?"))
        self.assertEqual((rounds.empty("financas", "faturas_email", 0), rounds.empty("financas", "faturas_email", 1)),
                         ("Nada para conferir.", "1 coisa para conferir no GerencIA."))

    def test_todo_grupo_que_le_tem_a_frase_de_quando_nao_ha_nada(self):
        without = {e["grupo"] for r in (*rounds.DEFAULT.values(), *rounds.MORE.values()) for e in r["etapas"] if e.get("pedido")} - set(rounds.EMPTY)
        self.assertEqual(without, set())

    def test_o_abrir_leva_ao_lugar_certo(self):
        panels = {"cronologia": "/app/x_cronologia"}
        self.assertEqual(rounds.open_("viagem", "voos", "", panels)["href"], "/app/x_cronologia/mais/avisos")
        self.assertEqual(rounds.open_("lazer", "lancamentos", "", panels)["href"], "/app/x_cronologia/calendario?aba=calendario")


class TestBoards(unittest.TestCase):
    def test_o_cardapio_da_semana(self):
        days = [("2026-12-30", "Hoje", "Lasanha"), ("2026-12-31", "Amanhã", ""), ("2027-01-01", "Sexta, 01/01", "Pizza")]
        block = lambda name, foods: {"id": name, "bloco": name, "dias": [{"dia": d, "nome": n, "escolha": foods.get(d, "")} for d, n, _ in days]}  # noqa: E731
        text = json.dumps({"blocos": [block("Receitas", {d: x for d, _, x in days})]})
        self.assertEqual([(x["valor"], x["nome"], x.get("tom")) for x in board._week_menu(text)], [("Hoje", "Lasanha", "hoje"), ("Amanhã", "Nada escolhido", None), ("Sexta", "Pizza", None)])
        two = json.dumps({"blocos": [block("Jantar", {"2026-12-30": "Lasanha"}), block("Lanche", {"2026-12-30": "Bolo"})]})
        self.assertEqual(board._week_menu(two)[0]["nome"], "Lasanha, Bolo", "dois blocos com cardápio: as duas comidas no mesmo dia")
        self.assertEqual(board._week_menu(json.dumps({"blocos": [block("Receitas", {})]})), [board._nothing("Nenhuma comida escolhida na semana")])
        for bad in (None, "", "Nenhum bloco com o Cardápio da semana.", "[]", '{"blocos": [3]}'):
            self.assertEqual(board._week_menu(bad), [], bad)
        page = board.board_pages({"ligado": True, "listas": [{"id": "cardapio", "nome": "Cardápio da semana", "pronta": "cardapio", "bloco": "dir_cima", "ligada": True, "sensores": []}]}, [],
                                 apps={"memoria:cardapio": text})[0]
        self.assertEqual((page["vis"], len(page["linhas"])), ("agenda", 3))
        self.assertEqual(board.ONLY_WITH["cardapio"], "memoria.cardapio")
        self.assertLessEqual(len(board.BOARD_MODELS) + len(board.READY_LIST), board.MAX_LIST_COUNT)

    def test_o_combustivel_diz_com_qual_abastecer(self):
        text = ("Preços dos postos em Cidade Exemplo pela pesquisa semanal da ANP (nem todo posto entra toda semana):\n"
                "Gasolina: média R$ 6,190 em 12 postos (coleta de 20/11). Os mais baratos:\n- R$ 5,990: Posto A\nEtanol: média R$ 4,190 em 9 postos (coleta de 20/11). Os mais baratos:\n- R$ 3,990: Posto B")
        self.assertEqual([x["nome"] for x in board.model_rows("combustivel", [], {}, {"economia:combustivel": text})], ["Gasolina", "Etanol"], "um EconomIA de antes, sem a frase")
        text += "\nNa média, o etanol custa 68% da gasolina. No carro desta casa, compensa até 70%: abasteça com etanol."
        self.assertEqual(board.model_rows("combustivel", [], {}, {"economia:combustivel": text})[-1], {"nome": "Abasteça com", "valor": "etanol"})

    def test_o_perigo_do_tempo_pede_atencao_sem_estar_atrasado(self):
        storm = {"texto": "Tempestade: perigo", "detalhe": "até hoje às 18:00", "tom": "atrasado", "tipo": "aviso"}
        late = {"texto": "Vitamina D", "detalhe": "atrasado 2 h", "tom": "atrasado", "tipo": "remedio"}
        got = board._attention({"cronologia": {"linhas": [storm, late], "total": 2}})
        self.assertEqual(([x["nome"] for x in got], got[0]["valor"]), (["Pedem atenção agora", "Tempestade: perigo", "Vitamina D"], "1 atrasado · 1 aviso"))
        self.assertEqual(board._attention({"cronologia": {"linhas": [storm], "total": 1}})[0]["valor"], "1 aviso")

    def test_os_quadros_da_opcao_desligada(self):
        self.assertEqual((board.ONLY_WITH["garantias"], board.ONLY_WITH["atrasadas"]), ("inventario.garantia", "resolvia.prazos"))

    def test_as_atrasadas_sao_so_tarefas(self):
        rows = [{"texto": "Paradas há mais de 30 dias", "detalhe": "Lavar o carro", "tom": "atrasado", "tipo": "aviso"},
                {"texto": "Trocar o filtro", "detalhe": "há 2 dias", "tom": "atrasado", "tipo": "tarefa"},
                {"texto": "Regar as plantas", "detalhe": "hoje", "tom": "hoje", "tipo": "tarefa"}]
        got = board.model_rows("atrasadas", [], {}, {"resolvia": {"nome": "ResolvIA", "linhas": rows, "total": 3}})
        self.assertEqual([x["nome"] for x in got], ["Trocar o filtro"])
        only_notice = board.model_rows("atrasadas", [], {}, {"resolvia": {"nome": "ResolvIA", "linhas": rows[:1], "total": 1}})
        self.assertEqual(only_notice, [board._nothing("Nenhuma atrasada")])

    def test_os_gastos_do_mes_contra_o_limite(self):
        text = json.dumps({"mes": "2026-12", "total": 1700, "categorias": [{"nome": "Mercado", "valor": 900, "limite": 800}, {"nome": "Lazer", "valor": 500, "limite": 500},
                                                                          {"nome": "Casa", "valor": 300}]})
        rows = {x["nome"]: x for x in board._expenses_month(text)}
        self.assertEqual((rows["Mercado"]["valor"], rows["Mercado"]["tom"]), ("R$ 900 de R$ 800", "atrasado"))
        self.assertEqual((rows["Lazer"]["valor"], "tom" in rows["Lazer"]), ("R$ 500 de R$ 500", False), "no limite, não passou")
        self.assertEqual((rows["Casa"]["valor"], rows["Casa"]["n"]), ("R$ 300,00", 300))


if __name__ == "__main__":
    unittest.main()

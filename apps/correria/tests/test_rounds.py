"""Rondas: o roteiro fixo pelos apps dentro da Conversa da tela. Apps de mentira (ResolvIA, InventarIA, EconomIA) e a IA simulada; a casa é inventada
(Sala, Cozinha)."""
import json
import re
import os
import shutil
import threading
import time
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import import_server, FakeApp, delete_folder, spoil, remove, bad
from tests.test_server import request_url
S = import_server()
from integrations import apps  # noqa: E402
from shared import phone_notice  # noqa: E402
from services import rounds  # noqa: E402

OBJ = {"type": "object", "properties": {}}
WITH_ROOM = {"type": "object", "properties": {"comodo": {"type": "string"}}}


def tool_def(name, input_data=OBJ, writes=False):
    return {"nome": name, "titulo": name, "descricao": name, "entrada": input_data, "grava": writes, "apaga": False}


class RoundApp(FakeApp):
    """Um app que responde a cada ferramenta com um texto dele (e o resumo do InventarIA em JSON)."""

    def __init__(self, name, item_list, responses):
        super().__init__(name, tools=item_list)

        def route(h, c):
            if h.command == "GET":
                return 200, {"instrucoes": "", "ferramentas": item_list}
            self.done.append(c)
            r = responses.get(c["nome"])
            return (200, {"texto": r if isinstance(r, str) else json.dumps(r)}) if r is not None else (404, {"erro": "?"})
        self.route_list["/api/integracao/ferramentas"] = route


class Base(unittest.TestCase):
    HDR = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}

    def setUp(self):
        for file in (S.CONFIG_FILE, S.CONVERSATIONS_FILE, S.SCREEN_CHATS_FILE, S.LOG_FILE):
            remove(file)  # o servidor de um teste anterior ainda pode tê-lo aberto (WinError 32)
        delete_folder(S.SHARE_DIR)
        os.makedirs(S.SHARE_DIR)
        S.ACTIVE_ROUNDS.clear()
        for file in (S.ROUNDS_FILE,):
            remove(file)  # o servidor de um teste anterior ainda pode tê-lo aberto (WinError 32)
        S.STATE["rondas_atrasadas"] = None
        rounds.ROOMS = []
        S.write_config({"rondas_on": True, "quadros_on": True})  # As Rondas começam desligadas; aqui, ligadas (e os Quadros)
        self.addCleanup(S.ACTIVE_ROUNDS.clear)
        self.addCleanup(lambda: S._remove_datum(S.ROUNDS_FILE))
        self.addCleanup(S._write_screen, "u-ana", [])
        p = mock.patch.object(S, "APPS", apps.Apps(S.SHARE_DIR, S.log, cache=0))
        p.start()
        self.addCleanup(p.stop)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def enable(self, app, name, item_list, responses):
        a = RoundApp(name, item_list, responses)
        self.addCleanup(a.close)
        a.publish(S.SHARE_DIR, app)
        return a

    def home(self, consumables=True, room_in_resolvia=True):
        self.resolvia = self.enable("resolvia", "ResolvIA", [tool_def("tarefas", WITH_ROOM if room_in_resolvia else OBJ), tool_def("criar_tarefa", writes=True)],
                                   {"tarefas": "2 tarefas: Trocar a lâmpada (hoje); Regar a planta."})
        self.inventaria = self.enable("inventario", "InventarIA", [tool_def("resumo"), tool_def("buscar_itens", WITH_ROOM)],
                                     {"resumo": {"comodos": [{"nome": "Sala"}, {"nome": "Cozinha"}], "opcoes": {"consumiveis": consumables}},
                                      "buscar_itens": "3 itens: Sofá, Mesa, Abajur."})
        self.economia = self.enable("economia", "EconomIA", [tool_def("lista"), tool_def("reposicao")], {"lista": "Na lista: Café, Ração.", "reposicao": "Nada a repor."})

    def j(self, full_path, body=None):
        st, r = request_url(self.url + full_path, "POST" if body is not None else "GET", body, self.HDR)
        return st, json.loads(r)


def with_panel(app, dashboard):
    """Põe o endereço do app no Home Assistant (/app/<slug>) no correria.json dele, como faz o nome da máquina no url."""
    file = os.path.join(S.SHARE_DIR, app, "correria.json")
    with open(file, encoding="utf-8") as f:
        d = json.load(f)
    d["painel"] = dashboard
    with open(file, "w", encoding="utf-8") as f:
        json.dump(d, f)


class TestEditor(Base):
    """As rondas da pessoa ficam por cima das daqui."""

    def setUp(self):
        super().setUp()
        S._remove_datum(S.MINE_FILE)
        S.build_rounds()
        self.addCleanup(lambda: (S._remove_datum(S.MINE_FILE), S.build_rounds()))

    def test_1_58_objetivo_da_ronda(self):
        """O objetivo vem escrito nas prontas, a pessoa muda no editor e a IA lê durante a ronda."""
        self.home()
        self.assertTrue(all(r["resumo"] for r in rounds.DEFAULT.values()), "toda ronda pronta com o objetivo")
        self.assertTrue(all(len(r["resumo"].split()) <= 20 for r in rounds.DEFAULT.values()), "uma frase curta (o «Como escrever»)")
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"nome": "Garagem", "resumo": "  Deixar a  garagem arrumada. ", "onde": False,
                                                                           "etapas": [{"de": "casa.pet"}]}})
        self.assertEqual((st, ed["max"]["objetivo"]), (200, 4_000))
        rid = next(r["id"] for r in ed["rondas"] if r["nome"] == "Garagem")
        self.assertEqual(rounds.ROUNDS[rid]["resumo"], "Deixar a garagem arrumada.")
        self.assertIn("(o objetivo dela: Deixar a garagem arrumada)", rounds.context(rid, rounds.ROUNDS[rid]["etapas"][0]["id"], ""))
        self.assertIn("Objetivo: Deixar a garagem arrumada.", S.view_round_text(rid))
        st, r = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"nome": "Longa", "resumo": "x" * 4_001, "etapas": [{"de": "casa.pet"}]}})
        self.assertEqual((st, r["erro"]), (400, "O objetivo fica com até 4000 letras."))
        # uma pronta mudada com o objetivo de sempre não guarda o objetivo (segue o que vier numa versão nova)
        home = next(r for r in self.j("/api/rondas/editor")[1]["rondas"] if r["id"] == "casa")
        self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"id": "casa", "nome": "Ronda da casa", "resumo": home["resumo"], "onde": True,
                                                                  "etapas": [{"de": e["de"], "id": e["id"]} for e in home["etapas"]]}})
        self.assertNotIn("resumo", S.read_mine()["rondas"]["casa"])
        # pela IA também
        S.edit_round({"acao": "mudar", "ronda": "casa", "objetivo": "Cuidar de um cômodo por vez."})
        self.assertEqual(rounds.ROUNDS["casa"]["resumo"], "Cuidar de um cômodo por vez.")

    def test_a_mesma_ronda_nova_duas_vezes_e_a_etapa_de_nome_repetido(self):
        self.home()
        new_one = {"acao": "nova", "nome": "Ronda da garagem", "etapas": ["casa.pet"]}
        self.assertTrue(S.edit_round(new_one).startswith("Ronda criada: Ronda da garagem"))
        before = set(rounds.ROUNDS)
        self.assertTrue(S.edit_round(new_one).startswith("Essa ronda já existe, igual: Ronda da garagem"), "quebrava, e a IA dizia que não deu")
        self.assertEqual(set(rounds.ROUNDS), before)
        # duas etapas com o mesmo título: saíam as duas, e a resposta dizia só «Ronda mudada»
        stages = lambda: [(e["id"], e["titulo"]) for e in next(x for x in rounds.to_editor() if x["id"] == "casa")["etapas"]]  # noqa: E731
        twice = next(t for _, t in stages() if [x for _, x in stages()].count(t) > 1)
        ids = [i for i, t in stages() if t == twice]
        with self.assertRaisesRegex(ValueError, f"tem {len(ids)} etapas «{twice}»: mande o código de uma"):
            S.edit_round({"acao": "mudar", "ronda": "casa", "tirar": [twice]})
        S.edit_round({"acao": "mudar", "ronda": "casa", "tirar": [ids[0]]})
        self.assertEqual([i for i, t in stages() if t == twice], ids[1:])

    def test_quando_perguntar(self):
        """A frase é da pessoa, mas quem decide é o app, pelos nomes dos cômodos que estão nela."""
        C = ["Sala", "Quarto", "Quarto de hóspedes", "Banheiro", "Cozinha"]
        for sentence, rule_def in (("não perguntar sobre pet shop no cômodo do quarto", {"fora": ["Quarto"]}),
                             ("Só no banheiro e na cozinha", {"so": ["Banheiro", "Cozinha"]}),
                             ("nunca no quarto de hospedes", {"fora": ["Quarto de hóspedes"]}),
                             ("menos na SALA e no Quarto de Hóspedes", {"fora": ["Sala", "Quarto de hóspedes"]}),
                             ("sempre", {}), ("na salada", {}), ("", {})):
            self.assertEqual(rounds.rule_when(sentence, C), rule_def, sentence)
        self.assertTrue(rounds.valid_at({"fora": ["Quarto"]}, "Quarto de hóspedes"))
        self.assertFalse(rounds.valid_at({"fora": ["Quarto"]}, "quarto"))
        self.assertEqual([rounds.valid_at({"so": ["Banheiro"]}, c) for c in ("Banheiro", "Sala", "")], [True, False, True])
        self.home()
        new_one = {"id": "casa", "nome": "Ronda da casa", "onde": True,
                "etapas": [{"de": "casa.feita"}, {"de": "casa.pet", "quando": "Não perguntar na Cozinha"}, {"de": "casa.mercado", "quando": "só na cozinha"}]}
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": new_one})
        self.assertEqual((st, ed["comodos"], ed["max"]["quando"]), (200, ["Sala", "Cozinha"], 4_000))
        self.assertEqual([e["quando"] for e in ed["rondas"][0]["etapas"]], ["", "Não perguntar na Cozinha", "só na cozinha"])
        stored = S.DATABASE.read("rondas_minhas")["rondas"]["casa"]["etapas"]
        self.assertEqual([(e.get("fora"), e.get("so")) for e in stored], [(None, None), (["Cozinha"], None), (None, ["Cozinha"])])
        self.assertEqual(self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})[0], 200)
        self.assertEqual(S.ACTIVE_ROUNDS["u-ana"]["etapas"], ["feita", "pet"], "na Sala: sem o mercado")
        self.j("/api/ronda", {"acao": "sair"})
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Cozinha"})
        self.assertEqual(S.ACTIVE_ROUNDS["u-ana"]["etapas"], ["feita", "mercado"], "na Cozinha: sem o pet shop")
        self.j("/api/ronda", {"acao": "sair"})
        # uma frase sem cômodo nenhum não é guardada: o erro diz o que escrever; numa ronda sem cômodo, o campo não vale
        st, r = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": dict(new_one, etapas=[{"de": "casa.pet", "quando": "de vez em quando"}])})
        self.assertEqual((st, "escreva o nome de um cômodo" in r["erro"]), (400, True))
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"nome": "Sem cômodo", "onde": False, "etapas": [{"de": "casa.pet", "quando": "não na Sala"}]}})
        self.assertEqual((st, ed["rondas"][-1]["etapas"][0]["quando"]), (200, ""))
        # só uma etapa, que não vale no cômodo: a ronda não começa ali
        self.j("/api/rondas/editor", {"acao": "salvar", "ronda": dict(new_one, etapas=[{"de": "casa.pet", "quando": "não na Sala"}])})
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual((st, r["erro"]), (400, "Nenhuma pergunta desta ronda vale neste cômodo."))

    def test_mais_etapas_prontas(self):
        """Etapas prontas que não estão em nenhuma ronda daqui entram no catálogo, com as mesmas regras (uma pergunta só)."""
        self.home()
        self.gerencia = self.enable("gerencia", "GerencIA", [tool_def("investimentos"), tool_def("resumo")], {"investimentos": "2 investimentos: CDB 1.000; Tesouro 2.000."})
        cat = {c["de"]: c for c in self.j("/api/rondas/editor")[1]["catalogo"]}
        self.assertEqual((cat["mais.invest"]["grupo"], cat["mais.invest"]["nome_app"], cat["mais.invest"]["ligada"], cat["mais.bens"]["ligada"], cat["mais.cupons"]["ligada"]),
                         ("Investimentos", "GerencIA", True, False, False), "os Bens só com o Usar bens ligado no InventarIA, como na ronda")
        self.assertNotIn("mais", [r["id"] for r in self.j("/api/rondas/editor")[1]["rondas"]], "não é uma ronda: só etapas para escolher")
        for e in rounds.MORE["mais"]["etapas"]:
            p = e["pergunta"]
            self.assertEqual((p.count("?"), p.endswith("?")), (1, True), p)
            self.assertNotRegex(p, r" ou |,|…", p)
        ids = [c["de"] for c in rounds.catalog()]
        self.assertEqual(len(ids), len(set(ids)))
        # Toda etapa pronta usa uma ferramenta que o app tem de verdade (os nomes conferidos nos repositórios dos apps)
        has = {"gerencia": "resumo lancamentos contas_a_pagar investimentos cadastros lancar novo_investimento novo_fixo ajustar_saldo marcar_pago"
                           " faturas_do_email beneficios oportunidades encerrar_fixo dicas comparar_meses projecao fora_do_padrao",
               "inventario": "resumo buscar_itens novidades cadastrar_itens avaliar recursos buscar_recursos conferir_novidades", "economia": "lista reposicao ofertas roteiro cupons comprei por_na_lista tirar_da_lista historico_precos buscar_agora",
               "resolvia": "resumo tarefas repeticoes comece_por_aqui pontos editar_lista concluir_tarefa criar_tarefa editar_tarefa relatorio",
               "cronologia": "resumo agenda cadastros placar criar_compromisso editar_compromisso pular ferias definir_premio premio_entregue",
               "memoria": "resumo buscar editar_bloco acrescentar editar_categoria nova_folha",
               "odisseia": "resumo buscar marcar lista_pronta proximo_episodio adicionar adicionar_colecao marcar_varios sugerir", "casa": "estado comando historico tempo manutencao",
               "correria": "lembrancas esquecer"}
        has["economia"] += " reposto preco repor combustivel"
        # As conferidas nos repositórios de hoje (InventarIA 1.116.0, GerencIA 1.105.0, CronologIA 1.123.0)
        has["inventario"] += " vendas marcar_vendido receber_venda fipe editar_item"
        has["gerencia"] += " conferir_agora previsao_mes novo_beneficio conta_de_luz cambio"
        has["cronologia"] += " mudar_dia"
        # As leituras novas (GerencIA 1.117.0 e 1.118.0, ResolvIA 2.122.0, MemorIA 1.71.0)
        has["gerencia"] += " metas gastos_mes"
        has["resolvia"] += " por_pessoa"
        has["memoria"] += " lembretes_hoje"
        has["gerencia"] += " horas lancar_horas"  # O Salário por hora (GerencIA 1.150.0)
        # O Procurar dos benefícios e o O mês fecha (GerencIA 1.161.0), o carrinho (EconomIA) e o Apagar várias (ResolvIA)
        has["gerencia"] += " procurar_beneficios mes_fecha"
        has["economia"] += " carrinho"
        has["resolvia"] += " apagar_tarefas"
        has["inventario"] += " amados_e_odiados"  # Os amados e os odiados (InventarIA 1.178.0)
        # O indicadores de cada app, as Rotinas esquecidas e os Anexos (CronologIA 1.191.0 e 1.193.0), o Escolher a marca (EconomIA 1.110.0), as
        # Novidades dos jogos (OdisseIA 0.52.0) e os números da casa daqui
        has["cronologia"] += " indicadores rotinas_esquecidas anexos marcar_feito"
        has["resolvia"] += " indicadores"
        has["memoria"] += " indicadores editar_folha"
        has["gerencia"] += " indicadores"
        has["economia"] += " escolher_marca"
        has["odisseia"] += " indicadores novidades apagar"
        has["correria"] += " indicadores_da_casa cotas"
        # Voos (CronologIA 1.203.0), preço de mercado e gostos (InventarIA 1.191.0/1.194.0) e cotas (CorrerIA 1.143.0)
        has["cronologia"] += " voos"
        has["inventario"] += " preco_mercado gosto_consumivel"
        # As funções de dezembro de 2026, conferidas em cada módulo
        has["gerencia"] += " reembolsos mudar_reembolso"
        has["memoria"] += " cardapio mudar_cardapio por_na_lista"
        has["correria"] += " encomendas mudar_encomenda"
        has["cronologia"] += " vacinas marcar_vacina carros anotar_quilometros documentos guardar_documento"
        has["odisseia"] += " lendo continuacoes"
        has["resolvia"] += " dividir_tarefas"
        # As conferidas no GerencIA 1.250.0, no InventarIA 1.264.7, no CronologIA 1.283.0 e aqui
        has["gerencia"] += " acerto acertar contas_do_ano atualizar_investimento financiamentos"
        has["inventario"] += " conferir_comodo"
        has["cronologia"] += " medidas anotar_medida"
        has["correria"] += " assuntos_acompanhados cuidar_do_assunto"
        for c in rounds.catalog():
            for f in (c["precisa"], *c["tambem"]):
                app, _, name = f.partition("_")
                self.assertIn(name, has[app].split(), c["de"])
        self.assertEqual((cat["mais.novidades"]["nome_app"], cat["mais.manut"]["grupo"], len([c for c in rounds.catalog() if c["de"].startswith("mais.")])), ("InventarIA", "Manutenção", 168))
        for e in rounds.MORE["mais"]["etapas"]:  # o que a IA lê também é de uma ferramenta que o app tem
            for f in re.findall(r"Use ([a-z]+)_([a-z_]+)", e["pedido"] or ""):
                self.assertIn(f[1], has[f[0]].split(), e["id"])
        # as Novidades só com elas ligadas no InventarIA (opcoes.novidades no resumo, InventarIA 1.98.0)
        self.assertEqual(rounds.options({"opcoes": {"novidades": True, "bens": False}}), {"novidades", "garantia"})
        # A etapa Garantias só com o Controlar garantia (InventarIA 1.124.0); sem a chave, num InventarIA de antes, vale
        self.assertEqual(rounds.options({"opcoes": {"novidades": True, "garantia": False}}), {"novidades"})
        self.assertEqual(next(e for e in rounds.MORE["mais"]["etapas"] if e["id"] == "garantias").get("so_com"), "garantia")
        self.assertIn("Use inventario_novidades e conte", rounds.MORE["mais"]["etapas"][16]["pedido"].format(do_comodo=""))
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"nome": "Patrimônio", "onde": False, "etapas": [{"de": "mais.invest"}, {"de": "mais.bens"}]}})
        rid = ed["rondas"][-1]["id"]
        self.assertEqual((st, [e["de"] for e in ed["rondas"][-1]["etapas"]]), (200, ["mais.invest", "mais.bens"]))
        # os bens só com Usar bens ligado no InventarIA (a casa de teste não diz que estão)
        self.assertEqual([e["id"] for x in self.j("/api/rondas")[1]["rondas"] if x["id"] == rid for e in x["etapas"]], ["invest"])
        p = rounds.request(rid, "invest", "", S.TOOL_DEF.every_one(), 1, 1)
        self.assertIn("Use gerencia_investimentos e conte os investimentos", p)
        self.assertNotIn("cômodo «»", rounds.request(rid, "invest", "", S.TOOL_DEF.every_one(), 1, 1))

    def test_rondas_do_patrimonio_e_da_semana(self):
        """Duas rondas daqui, sem cômodo, montadas com as etapas do MAIS (no catálogo cada etapa aparece uma vez só)."""
        self.home()
        self.gerencia = self.enable("gerencia", "GerencIA", [tool_def("investimentos"), tool_def("contas_a_pagar"), tool_def("novo_investimento", writes=True)],
                                   {"investimentos": "TOTAL: 2\n- CDB: 1.000\n- Tesouro: 2.000", "contas_a_pagar": "TOTAL: 0"})
        L = {x["id"]: x for x in self.j("/api/rondas")[1]["rondas"]}
        self.assertEqual((L["patrimonio"]["nome"], L["patrimonio"]["sem_onde"], [e["id"] for e in L["patrimonio"]["etapas"]]),
                         ("Ronda do patrimônio", True, ["invest", "invest_vence", "invest_novo", "valiosos", "sem_valor", "sem_foto", "garantias"]), "sem os bens e as novidades, desligados na casa de teste")
        self.assertEqual((L["semana"]["nome"], [e["id"] for e in L["semana"]["etapas"]]), ("Ronda da semana", ["hoje", "externos", "atrasadas"]), "só as etapas dos apps ligados (aqui, o ResolvIA e o GerencIA)")
        self.assertEqual([e["id"] for e in rounds.DEFAULT["semana"]["etapas"]], ["hoje", "comece", "semana", "velhas", "atrasadas_sobem", "pendencias", "externos", "por_pessoa", "dividir", "agenda_semana", "aniversarios", "manut", "puladas", "esquecidas", "equip_sem_manut",
                                                                         "remedios", "remedio_atraso", "consumiveis_semana", "cardapio", "atrasadas", "horas_mes", "placar", "premio", "premio_entregue", "combustivel"])
        ed = self.j("/api/rondas/editor")[1]
        pat = next(r for r in ed["rondas"] if r["id"] == "patrimonio")
        self.assertEqual((pat["minha"], pat["mudada"], [e["de"] for e in pat["etapas"]][:2]), (False, False, ["mais.invest", "mais.invest_vence"]))
        ids = [c["de"] for c in ed["catalogo"]]
        self.assertEqual((len(ids), [i for i in ids if i.startswith(("patrimonio.", "semana."))]), (len(set(ids)), []))
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "patrimonio"})
        self.assertEqual((st, r["ronda"]["ativa"]["id"], "CDB" in r["mensagens"][-1]["texto"], "Algum investimento mudou de valor?" in r["mensagens"][-1]["texto"]), (200, "patrimonio", True, True))
        self.j("/api/ronda", {"acao": "sair"})
        # mudar uma delas e voltar ao original, como as outras daqui
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"id": "semana", "nome": "Minha semana", "onde": False, "etapas": [{"de": "mais.hoje"}]}})
        without = next(r for r in ed["rondas"] if r["id"] == "semana")
        self.assertEqual((st, without["nome"], without["mudada"]), (200, "Minha semana", True))
        ed = self.j("/api/rondas/editor", {"acao": "restaurar", "id": "semana"})[1]
        self.assertEqual(len(next(r for r in ed["rondas"] if r["id"] == "semana")["etapas"]), 25, "sem as paradas")

    def test_ronda_do_lazer(self):
        """A Ronda do lazer, com as etapas do OdisseIA (sem cômodo); sem o OdisseIA ligado, ela não aparece."""
        self.home()
        self.assertNotIn("lazer", [x["id"] for x in self.j("/api/rondas")[1]["rondas"]], "sem o OdisseIA, sem a ronda")
        self.odisseia = self.enable("odisseia", "OdisseIA", [tool_def("resumo"), tool_def("buscar"), tool_def("lista_pronta"), tool_def("marcar", writes=True), tool_def("proximo_episodio", writes=True)],
                                   {"resumo": "TOTAL: 1\n- Mar de Estrelas: parou em T1 E3, faltam 2", "buscar": "TOTAL: 0", "lista_pronta": "TOTAL: 2\n- Farol Distante · filme\n- Casa no Morro · série"})
        L = {x["id"]: x for x in self.j("/api/rondas")[1]["rondas"]}
        self.assertEqual((L["lazer"]["nome"], L["lazer"]["sem_onde"], [e["id"] for e in L["lazer"]["etapas"]]),
                         ("Ronda do lazer", True, ["continuar", "quero_ver", "quero_jogar", "quero_ler", "em_alta", "estreias"]), "o Vão sair pede o Criar compromisso do CronologIA")
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "lazer"})
        self.assertEqual((st, "Mar de Estrelas" in r["mensagens"][-1]["texto"], "Viu algum episódio novo?" in r["mensagens"][-1]["texto"]), (200, True, True))
        self.j("/api/ronda", {"acao": "sair"})
        self.assertEqual(rounds.empty("lazer", "quero_jogar", 0), "Nenhum jogo em Quero jogar.")
        self.assertEqual(rounds.empty("lazer", "em_alta", 2), "2 títulos no OdisseIA.")

    def test_etapas_de_1_38(self):
        """Mais etapas prontas de cada app e a Ronda dos aparelhos."""
        by_app = {}
        for c in rounds.catalog():
            by_app[c["nome_app"]] = by_app.get(c["nome_app"], 0) + 1
        for app, n in (("Home Assistant", 9), ("MemorIA", 10), ("OdisseIA", 12), ("ResolvIA", 14)):  # «Casa» virou «Home Assistant»
            self.assertGreaterEqual(by_app[app], n, app)
        ap = rounds.DEFAULT["aparelhos"]
        self.assertEqual((ap["nome"], ap["onde"], [e["id"] for e in ap["etapas"]]),
                         ("Ronda dos aparelhos", None, ["ligado", "energia", "energia_ontem", "luzes", "temperatura", "seguranca", "baterias", "sem_resposta", "casa_em_dia", "aspirador", "equip_sem_manut", "recursos"]))
        self.assertIn("Use casa_estado com tipo temperatura e conte", rounds.request("aparelhos", "temperatura", "", [], 1, 1))
        self.assertIn("Use memoria_resumo e conte os blocos que abrem sozinhos", rounds.stage_of("anotacoes", "horarios")["pedido"])
        self.assertEqual(rounds.needs_all(rounds.stage_of("aparelhos", "aspirador")), ("casa_comando", "casa_estado"))
        self.assertEqual((rounds.empty("aparelhos", "baterias", 0), rounds.empty("aparelhos", "luzes", 2), rounds.empty("anotacoes", "horarios", 0)),
                         ("Nenhuma bateria fraca.", "2 luzes acesas no Home Assistant.", "Nenhum bloco encontrado."))
        # só com a ferramenta que a etapa usa: sem o casa_comando (a casa desligada), o aspirador sai; os pontos, só com eles no ResolvIA
        self.home()
        self.enable("resolvia", "ResolvIA", [tool_def("resumo"), tool_def("tarefas"), tool_def("editar_lista", True)], {"resumo": "TOTAL: 2"})
        cat = {c["de"]: c for c in self.j("/api/rondas/editor")[1]["catalogo"]}
        self.assertEqual((cat["mais.listas"]["ligada"], cat["mais.pontos"]["ligada"], cat["mais.externos"]["ligada"]), (True, False, True))

    def test_rondas_e_etapas_de_1_37(self):
        """Cinco rondas novas, mais etapas nas de sempre, a etapa que lê um app e muda outro (as duas ferramentas precisam existir) e o link pelo que
        a etapa lê."""
        P = {r: [e["id"] for e in rounds.DEFAULT[r]["etapas"]] for r in ("dia", "noite", "financas", "anotacoes", "viagem", "compras", "chegada")}
        self.assertEqual(P["dia"], ["tempo_hoje", "temperatura", "agenda_hoje", "lembretes_hoje", "remedio_hoje", "rotinas_atrasadas", "hoje", "comece", "pular", "sai_hoje", "sem_resposta"])
        self.assertEqual(P["noite"], ["ligado", "luzes", "seguranca", "remedio_hoje", "horas_hoje", "agenda_hoje", "sai_hoje", "ver_hoje", "amanha"])
        self.assertEqual(P["financas"][:2], ["faturas_email", "atrasadas"])
        self.assertEqual(P["anotacoes"], ["blocos", "folhas", "horarios", "lembretes_hoje", "sem_horario", "sem_categoria", "parados", "diario", "abre_sem_escrita", "checklists", "arquivados"])
        self.assertEqual(P["viagem"], ["ferias", "documentos", "voos", "contas_viagem", "cambio_viagem", "remedios_levar", "lista_viagem", "encomendas_viagem", "combustivel", "ligado", "luzes", "seguranca", "baterias"])
        self.assertEqual((P["compras"][:2], "cupons" in P["compras"], "reposto" in P["chegada"]), (["lista", "limpar"], True, True))
        # As que passam pela casa no Home Assistant (que está sempre lá) têm pelo menos três perguntas dela, e a do mês, duas
        home = {r: sum(e["app"] == "casa" for e in rounds.DEFAULT[r]["etapas"]) for r in ("dia", "noite", "viagem", "aparelhos", "mes")}
        self.assertEqual(home, {"dia": 3, "noite": 3, "viagem": 4, "aparelhos": 10, "mes": 2})
        self.assertEqual([e["id"] for e in rounds.DEFAULT["mes"]["etapas"]][:8], ["gastos", "contas", "recebidos", "fixos", "saldo", "subiu", "previsao", "faturas_email"])
        for r in rounds.DEFAULT.values():  # a etapa do MAIS numa ronda daqui vem com o de do MAIS, como nas rondas feitas só delas
            for e in r["etapas"]:
                if e.get("de"):
                    self.assertTrue(e["de"].startswith("mais."), e["de"])
        self.assertEqual(rounds.needs_all(rounds.stage_of("lazer", "lancamentos")), ("cronologia_criar_compromisso", "odisseia_resumo"))
        self.home()
        self.enable("odisseia", "OdisseIA", [tool_def("resumo"), tool_def("lista_pronta")], {"resumo": "TOTAL: 0", "lista_pronta": "TOTAL: 0"})
        L = {x["id"]: x for x in self.j("/api/rondas")[1]["rondas"]}
        self.assertNotIn("lancamentos", [e["id"] for e in L["lazer"]["etapas"]], "lê o OdisseIA, mas o lembrete é do CronologIA")
        cat = {c["de"]: c for c in self.j("/api/rondas/editor")[1]["catalogo"]}
        self.assertEqual((cat["mais.lancamentos"]["ligada"], cat["mais.estreias"]["ligada"], cat["mais.lancamentos"]["tambem"]), (False, True, ["odisseia_resumo"]))
        self.enable("cronologia", "CronologIA", [tool_def("criar_compromisso", writes=True), tool_def("agenda"), tool_def("resumo")], {"agenda": "TOTAL: 0", "resumo": "TOTAL: 0"})
        L = {x["id"]: x for x in self.j("/api/rondas")[1]["rondas"]}
        self.assertIn("lancamentos", [e["id"] for e in L["lazer"]["etapas"]])
        self.assertEqual([e["id"] for e in L["dia"]["etapas"]], ["agenda_hoje", "remedio_hoje", "hoje", "sai_hoje"])
        ed = self.j("/api/rondas/editor")[1]
        laz = next(r for r in ed["rondas"] if r["id"] == "lazer")
        self.assertTrue(next(e for e in laz["etapas"] if e["de"] == "mais.lancamentos")["ligada"])
        # o link: a agenda no Calendário, o de hoje no Agora, o placar nas Recompensas
        pn = {"cronologia": "/app/x_cronologia"}
        self.assertEqual((rounds.open_("dia", "agenda_hoje", "", pn)["href"], rounds.open_("dia", "remedio_hoje", "", pn)["href"],
                          rounds.open_("semana", "placar", "", pn)["href"], rounds.open_("semana", "remedios", "", pn)["href"]),
                         ("/app/x_cronologia/calendario?aba=calendario", "/app/x_cronologia", "/app/x_cronologia/mais/recompensas", "/app/x_cronologia/mais/rotinas?aba=rotinas"))
        # o que está ligado: a casa toda à noite, o cômodo na Ronda da casa (quando o casa_estado aceita o cômodo)
        T = [{"id": "casa_estado", "entrada": {"type": "object", "properties": {"busca": {}, "ligados": {}, "comodo": {}}}}]
        self.assertIn("Use casa_estado com ligados true e conte", rounds.request("noite", "ligado", "", T, 1, 4))
        self.assertIn("ligados true do cômodo «Sala» (o campo comodo)", rounds.request("casa", "ligado", "Sala", T, 1, 4))
        self.assertEqual((rounds.empty("noite", "ligado", 0), rounds.empty("financas", "faturas_email", 2)), ("Nada ligado ou aberto.", "2 coisas para conferir no GerencIA."))

    def test_modo_simples_mudar_criar_voltar_e_apagar(self):
        self.home()
        st, ed = self.j("/api/rondas/editor")
        self.assertEqual((st, ed["avancado"], ed["leituras"]), (200, False, []))
        self.assertEqual([r["id"] for r in ed["rondas"]], ["casa", "compras", "chegada", "mes", "patrimonio", "semana", "lazer", "dia", "noite", "financas", "anotacoes", "aparelhos", "viagem", "revisao"])
        home = ed["rondas"][0]
        self.assertEqual((home["minha"], home["mudada"], home["onde"], home["etapas"][0]["de"], home["etapas"][0]["ligada"]), (False, False, True, "casa.feita", True))
        cat = {c["de"]: c for c in ed["catalogo"]}
        self.assertEqual((cat["casa.item_novo"]["nome_app"], cat["casa.item_novo"]["ligada"], cat["mes"+".contas"]["ligada"]), ("InventarIA", True, False))
        # mudar a Ronda da casa: duas etapas, outra ordem, a pergunta de uma com as palavras da pessoa
        new_one = {"id": "casa", "nome": "Ronda da minha casa", "onde": True,
                "etapas": [{"de": "casa.item_novo", "pergunta": "Tem coisa nova aqui em {onde}?"}, {"de": "casa.feita"}]}
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": new_one})
        home = ed["rondas"][0]
        self.assertEqual((st, home["nome"], home["mudada"], [e["id"] for e in home["etapas"]]), (200, "Ronda da minha casa", True, ["item_novo", "feita"]))
        self.assertEqual(rounds.question("casa", "item_novo", "Sala"), "Tem coisa nova aqui em Sala?")
        self.assertEqual(rounds.question("casa", "feita", "Sala"), "Alguma dessas tarefas já foi feita?", "sem pergunta nova, a da etapa pronta")
        self.assertIn("tudo é item da casa do cômodo «Sala»", rounds.context("casa", "item_novo", "Sala"), "as regras da etapa pronta continuam")
        st, r = self.j("/api/rondas")
        self.assertEqual([(x["nome"], len(x["etapas"])) for x in r["rondas"] if x["id"] == "casa"], [("Ronda da minha casa", 2)])
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual((st, r["ronda"]["ativa"]["total"]), (200, 2))
        self.assertIn("Tem coisa nova aqui em Sala?", r["mensagens"][-1]["texto"])
        # uma ronda nova, sem cômodo; a mesma etapa duas vezes ganha outro id; salvar acaba a ronda em andamento
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"nome": "  Garagem  ", "etapas": [{"de": "casa.item_novo"}, {"de": "casa.item_novo", "pergunta": "E na prateleira de {cima}?"}]}})
        my_own = ed["rondas"][-1]
        self.assertEqual((st, my_own["nome"], my_own["minha"], my_own["onde"], [e["id"] for e in my_own["etapas"]]), (200, "Garagem", True, False, ["item_novo", "item_novo_2"]))
        self.assertRegex(my_own["id"], r"^m[0-9a-f]{6}$")
        self.assertEqual(my_own["etapas"][1]["pergunta"], "E na prateleira de {cima}?", "as chaves da pessoa não são campos")
        self.assertEqual(rounds.question(my_own["id"], "item_novo_2", ""), "E na prateleira de {cima}?")
        self.assertEqual(S.ACTIVE_ROUNDS, {})
        # A resposta do Salvar se perdeu e a pessoa tocou de novo: a mesma ronda, não outra; com um nome diferente, outra
        is_equal = {"nome": "Garagem", "etapas": [{"de": "casa.item_novo"}, {"de": "casa.item_novo", "pergunta": "E na prateleira de {cima}?"}]}
        st, once_more = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": is_equal})
        self.assertEqual((st, [r["id"] for r in once_more["rondas"]]), (200, [r["id"] for r in ed["rondas"]]))
        st, another = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": dict(is_equal, nome="Garagem de cima")})
        self.assertEqual((st, len(another["rondas"])), (200, len(ed["rondas"]) + 1))
        self.assertEqual(self.j("/api/rondas/editor", {"acao": "apagar", "id": another["rondas"][-1]["id"]})[0], 200)
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(S.DATABASE.file).st_mode & 0o777), "0o600")
        # o que não vale
        for round_, error in (({"nome": "A", "etapas": [{"de": "casa.feita"}]}, "Dê um nome à ronda."),
                            ({"nome": "Vazia", "etapas": []}, "A ronda precisa de pelo menos uma etapa."),
                            ({"nome": "Duas", "etapas": [{"de": "casa.feita", "pergunta": "Fez? E guardou?"}]}, "Cada etapa é uma pergunta só, terminando com «?»."),
                            ({"nome": "Sem", "etapas": [{"de": "casa.feita", "pergunta": "Conte as tarefas."}]}, "Cada etapa é uma pergunta só, terminando com «?»."),
                            ({"nome": "Curta", "etapas": [{"de": "casa.feita", "pergunta": "Ok?"}]}, "Escreva a pergunta de cada etapa."),
                            ({"nome": "Longa", "etapas": [{"de": "casa.feita", "pergunta": "a" * 4_000 + "?"}]}, "A pergunta fica com até 4000 letras."),
                            ({"nome": "Some", "etapas": [{"de": "casa.nao_existe"}]}, "Essa etapa não existe mais. Tire-a da ronda."),
                            ({"nome": "Torta", "etapas": ["x"]}, "Etapa inválida."),
                            ({"nome": "Livre", "etapas": [{"ferramenta": "inventario_resumo", "titulo": "Resumo", "pergunta": "Tudo certo?"}]}, "Uma etapa livre só no modo avançado."),
                            ({"id": "sumiu", "nome": "Outra", "etapas": [{"de": "casa.feita"}]}, "Essa ronda não existe mais.")):
            self.assertEqual(self.j("/api/rondas/editor", {"acao": "salvar", "ronda": round_}), (400, {"erro": error}), round_["nome"])
        # voltar ao original e apagar: cada um só na sua
        self.assertEqual(self.j("/api/rondas/editor", {"acao": "apagar", "id": "casa"})[0], 400)
        self.assertEqual(self.j("/api/rondas/editor", {"acao": "restaurar", "id": my_own["id"]})[0], 400)
        self.assertEqual(self.j("/api/rondas/editor", {"acao": "outra"}), (400, {"erro": "Pedido inválido."}))
        st, ed = self.j("/api/rondas/editor", {"acao": "restaurar", "id": "casa"})
        self.assertEqual((ed["rondas"][0]["nome"], ed["rondas"][0]["mudada"], len(ed["rondas"][0]["etapas"]) > 5), ("Ronda da casa", False, True))
        st, ed = self.j("/api/rondas/editor", {"acao": "apagar", "id": my_own["id"]})
        self.assertEqual([r["id"] for r in ed["rondas"]], ["casa", "compras", "chegada", "mes", "patrimonio", "semana", "lazer", "dia", "noite", "financas", "anotacoes", "aparelhos", "viagem", "revisao"])
        for n in range(25):  # quantas rondas a pessoa quiser, com quantas perguntas quiser
            st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"nome": f"Mais uma {n}", "etapas": [{"de": "casa.feita", "pergunta": f"Pergunta {i}?"} for i in range(40)]}})
            self.assertEqual(st, 200, ed)
        self.assertEqual((sum(r["nome"].startswith("Mais uma") for r in ed["rondas"]), len(ed["rondas"][-1]["etapas"])), (25, 40))

    def test_modo_avancado_o_que_a_ia_le_e_a_etapa_livre(self):
        self.home()
        st, ed = self.j("/api/rondas/editor", {"acao": "avancado", "liga": True})
        self.assertEqual((st, ed["avancado"]), (200, True))
        read_items = {f["id"]: f for f in ed["leituras"]}
        self.assertEqual((read_items["inventario_resumo"]["nome_app"], "resolvia_criar_tarefa" in read_items), ("InventarIA", False), "só as leituras")
        round_ = {"nome": "Oficina", "onde": True, "etapas": [
            {"de": "casa.item_novo", "pedido": "Conte só as ferramentas {elétricas}."},
            {"ferramenta": "economia_lista", "titulo": "A lista", "pergunta": "Falta comprar alguma coisa para {onde}?", "pedido": "Diga só os 3 primeiros."}]}
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": round_})
        my_own = ed["rondas"][-1]
        rid = my_own["id"]
        self.assertEqual([(e["id"], e.get("de"), e.get("ferramenta"), e["pedido"], e["app"]) for e in my_own["etapas"]],
                         [("item_novo", "casa.item_novo", None, "Conte só as ferramentas {elétricas}.", "InventarIA"), ("livre", None, "economia_lista", "Diga só os 3 primeiros.", "EconomIA")])
        every_one = S.TOOL_DEF.every_one()
        p = rounds.request(rid, "item_novo", "Sala", every_one, 1, 2)
        self.assertIn("Use inventario_buscar_itens do cômodo «Sala» (o campo comodo). Conte só as ferramentas {elétricas}.", p)
        p = rounds.request(rid, "livre", "Sala", every_one, 2, 2)
        self.assertIn("Use economia_lista e conte o que há. Diga só os 3 primeiros.", p)
        self.assertIn("o módulo escreve a pergunta «Falta comprar alguma coisa para Sala?»", p)
        self.assertNotIn("nunca peça valor", rounds.context(rid, "livre", "Sala"), "uma etapa livre não tem as regras de uma pronta")
        # erros do modo avançado
        for stage, error in (({"ferramenta": "nao_existe", "titulo": "X", "pergunta": "Tudo certo?"}, "Escolha o que a IA lê na etapa livre (o módulo precisa estar ligado)."),
                            ({"ferramenta": "economia_lista", "titulo": " ", "pergunta": "Tudo certo?"}, None),
                            ({"de": "casa.feita", "pedido": "a" * 4_001}, "O que a IA lê fica com até 4000 letras.")):
            st, r = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"nome": "Erro", "etapas": [stage]}})
            self.assertEqual((st, r.get("erro")) if error else (st, None), (400, error) if error else (200, None), stage)
        # desligado o modo avançado: o que foi escrito continua valendo, e salvar no modo simples não apaga
        st, ed = self.j("/api/rondas/editor", {"acao": "avancado", "liga": False})
        self.assertEqual(ed["leituras"], [])
        stages = [dict(e, pergunta="Chegou coisa nova?", pedido="") if e["id"] == "item_novo" else e for e in my_own["etapas"]]
        st, ed = self.j("/api/rondas/editor", {"acao": "salvar", "ronda": {"id": rid, "nome": "Oficina", "onde": True, "etapas": stages}})
        once_more = next(r for r in ed["rondas"] if r["id"] == rid)
        self.assertEqual([(e["pergunta"], e["pedido"]) for e in once_more["etapas"]],
                         [("Chegou coisa nova?", "Conte só as ferramentas {elétricas}."), ("Falta comprar alguma coisa para {onde}?", "Diga só os 3 primeiros.")])
        # um app desligado: a etapa fica marcada e fora da ronda de agora
        shutil.rmtree(os.path.join(S.SHARE_DIR, "economia"))
        st, ed = self.j("/api/rondas/editor")
        self.assertEqual([e["ligada"] for e in next(r for r in ed["rondas"] if r["id"] == rid)["etapas"]], [True, False])
        self.assertEqual([len(x["etapas"]) for x in self.j("/api/rondas")[1]["rondas"] if x["id"] == rid], [1])
        # o arquivo estragado ou com uma etapa que sumiu não derruba nada
        rounds.build({"rondas": {"casa": "x", "Ruim!": {}, "mzz": {"nome": "Sumiu", "etapas": [{"de": "casa.nao_existe"}, "x"]}}})
        self.assertEqual(list(rounds.ROUNDS), ["casa", "compras", "chegada", "mes", "patrimonio", "semana", "lazer", "dia", "noite", "financas", "anotacoes", "aparelhos", "viagem", "revisao"])


class TestLinksAndMore(Base):
    """Cada etapa leva o link do app dela, já no lugar; a lista menor que o total termina em «e mais N»."""

    def test_o_endereco_do_app_pelo_nome_da_maquina(self):
        self.assertEqual(apps.panel_of({"url": "http://a1b2c3d4-inventario:8099"}), "/app/a1b2c3d4_inventario")
        self.assertEqual(apps.panel_of({"url": "http://a1b2c3d4-ofertas-do-bairro:8099/"}), "/app/a1b2c3d4_ofertas_do_bairro")
        self.assertEqual(apps.panel_of({"url": "http://127.0.0.1:8191", "painel": "/app/x1_gerencia"}), "/app/x1_gerencia", "o que o app disser vale")
        for outside in ({"url": "http://127.0.0.1:8191"}, {"url": "http://localhost:8099"}, {}):
            self.assertIsNone(apps.panel_of(outside))
        self.assertEqual(apps.panel_of({"url": "http://a-b:1", "painel": "https://outro.site/app/x"}), "/app/a_b", "um painel que não é /app/… não vale")

    def test_o_link_de_cada_etapa(self):
        P = {"inventario": "/app/x_inventario", "resolvia": "/app/x_resolvia", "cronologia": "/app/x_cronologia", "economia": "/app/x_economia"}
        ab = lambda rid, eid, where: rounds.open_(rid, eid, where, P)
        self.assertEqual(ab("casa", "item_novo", "Sala de estar"), {"texto": "Abrir no InventarIA", "href": "/app/x_inventario/comodo/Sala%20de%20estar"})
        self.assertEqual(ab("casa", "cons_novo", "Sala")["href"], "/app/x_inventario/consumiveis")
        self.assertEqual(ab("casa", "feita", "Área de serviço"), {"texto": "Abrir no ResolvIA", "href": "/app/x_resolvia/buscar/comodo/%C3%81rea%20de%20servi%C3%A7o?aba=buscar&comodo=%C3%81rea%20de%20servi%C3%A7o"})
        self.assertEqual(ab("casa", "rotina_nova", "Sala")["href"], "/app/x_cronologia/mais/rotinas/comodo/Sala?aba=rotinas&comodo=Sala")
        self.assertEqual(ab("mes", "rotinas", "")["href"], "/app/x_cronologia/mais/rotinas?aba=rotinas")
        self.assertEqual(ab("casa", "mercado", "Sala")["href"], "/app/x_economia")
        self.assertEqual(ab("mes", "tarefas", "")["href"], "/app/x_resolvia?aba=prazos")
        self.assertEqual(ab("mes", "agenda", "")["href"], "/app/x_cronologia/calendario?aba=calendario")
        self.assertEqual(ab("mes", "itens", "")["href"], "/app/x_inventario")
        self.assertIsNone(ab("mes", "gastos", ""), "sem o endereço do app, sem link")
        self.assertIsNone(rounds.open_("casa", "item_novo", "Sala", {}))

    def test_e_mais_no_fim_da_lista(self):
        t = "Você tem 10 itens.\n\n- Tapete\n- Quadro\n- Mesa\n\n*Chegou algum item novo?*"
        self.assertEqual(rounds.and_more(t, 10), "Você tem 10 itens.\n\n- Tapete\n- Quadro\n- Mesa\n- e mais 7\n\n*Chegou algum item novo?*")
        for is_equal, n in ((t, 3), (t, 2), (t, None), (t, 0), ("Nada aqui.\n\n*Falta algo?*", 4), (t.replace("- Mesa", "- e mais 8"), 10)):
            self.assertEqual(rounds.and_more(is_equal, n), is_equal)

    def test_a_etapa_leva_o_link_e_o_e_mais(self):
        self.home()
        with_panel("resolvia", "/app/x_resolvia")
        with mock.patch.object(S, "answer_ai", return_value=("TOTAL: 5\nVocê tem 5 tarefas.\n- Trocar a lâmpada\n- Regar a planta", ["ResolvIA"], False)):
            st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual(st, 200)
        m = r["mensagens"][-1]
        self.assertEqual(m["abrir"], {"texto": "Abrir no ResolvIA", "href": "/app/x_resolvia/buscar/comodo/Sala?aba=buscar&comodo=Sala"})
        self.assertIn("- Regar a planta\n- e mais 3", m["texto"])
        st, r = self.j("/api/ronda", {"acao": "proxima"})  # Tarefas: Nova é só uma pergunta: sem o botão
        self.assertEqual(r["ronda"]["ativa"]["etapa"], "Nova")
        self.assertNotIn("abrir", r["mensagens"][-1], "uma pergunta só não tem o que abrir")
        st, r = self.j("/api/ronda", {"acao": "proxima"})  # Itens (InventarIA, sem o endereço do app: sem link)
        self.assertNotIn("abrir", r["mensagens"][-1])


    def test_a_ia_que_nao_respondeu_nao_aparece_na_etapa(self):
        """Numa etapa, o «Não consegui responder agora. Pode perguntar de outro jeito?» não faz sentido (quem pergunta é a ronda): fica só a pergunta
        da etapa, com o Abrir no app, e nenhuma pergunta do grupo sai."""
        self.home()
        with_panel("resolvia", "/app/x_resolvia")
        for failure in S.ia.FAILED_MSG:
            S.ACTIVE_ROUNDS.clear()
            with mock.patch.object(S, "answer_ai", return_value=(failure, ["CorrerIA"], False)):
                st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
            self.assertEqual(st, 200)
            m = r["mensagens"][-1]
            # A linha do app diz que a leitura não deu, e a pergunta vem embaixo
            self.assertRegex(m["texto"], r"^Não consegui ler o ResolvIA agora\.\n\n\*[^*\n]+\?\*$")
            self.assertNotIn("Pode perguntar de outro jeito", m["texto"])
            self.assertEqual(m["app"], "ResolvIA")
            self.assertIn("abrir", m)

    def test_a_leitura_sem_texto_ganha_a_linha_do_app(self):
        """A resposta que não deixa texto (só o TOTAL, só a pergunta repetida, nada) ganha a linha do app: nada encontrado, quantos, ou que a leitura
        não deu. Com texto da IA, a linha do app não entra."""
        self.home()
        for response, row in (("TOTAL: 0", "Nenhuma tarefa encontrada."), ("TOTAL: 3", "3 tarefas no ResolvIA."), ("TOTAL: 1", "1 tarefa no ResolvIA."),
                                ("Alguma dessas tarefas já foi feita?", "Não consegui ler o ResolvIA agora."), ("", "Não consegui ler o ResolvIA agora.")):
            S.ACTIVE_ROUNDS.clear()
            with mock.patch.object(S, "answer_ai", return_value=(response, ["ResolvIA"], False)):
                st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
            self.assertEqual(st, 200)
            self.assertTrue(r["mensagens"][-1]["texto"].startswith(row + "\n\n*"), (response, r["mensagens"][-1]["texto"]))
        S.ACTIVE_ROUNDS.clear()
        with mock.patch.object(S, "answer_ai", return_value=("TOTAL: 2\n2 tarefas abertas:\n- Varrer\n- Lavar", ["ResolvIA"], False)):
            r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})[1]
        self.assertTrue(r["mensagens"][-1]["texto"].startswith("2 tarefas abertas:"), "com o texto da IA, sem a linha do app")
        self.assertNotIn("no ResolvIA.", r["mensagens"][-1]["texto"])
        # o nome do que se procura vem do grupo; a etapa livre da pessoa não tem grupo conhecido, e a linha diz o app
        self.assertEqual([rounds.empty("casa", "rotina_nova", n) for n in (0, 2, None)],
                         ["Nenhuma rotina encontrada.", "2 rotinas no CronologIA.", "Não consegui ler o CronologIA agora."])
        self.addCleanup(rounds.build, {})
        rounds.build({"rondas": {"mlivre": {"nome": "Minha", "onde": False, "etapas": [{"id": "livre", "ferramenta": "gerencia_resumo", "app": "gerencia", "nome_app": "GerencIA", "titulo": "O mês",
                                                                                      "pergunta": "Está tudo certo?"}]}}})
        self.assertEqual([rounds.empty("mlivre", "livre", n) for n in (0, 4)], ["Nada encontrado no GerencIA.", "4 resultados no GerencIA."])


class TestLostResponse(Base):
    """O celular bloqueou com a IA pensando, e a resposta não chegou: a tela manda de novo, com o mesmo número."""

    def test_a_ronda_nao_pula_etapa(self):
        self.home()
        with mock.patch.object(S, "answer_ai", return_value=("TOTAL: 5\nVocê tem 5 tarefas.", ["ResolvIA"], False)):
            st, one = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala", "pedido": "n1"})
            self.assertEqual(st, 200, one)
            r = self.j("/api/ronda", {"acao": "proxima", "pedido": "n2"})[1]
            once_more = self.j("/api/ronda", {"acao": "proxima", "pedido": "n2"})[1]
            another = self.j("/api/ronda", {"acao": "proxima", "pedido": "n3"})[1]
        n = lambda x: x["ronda"]["ativa"]["n"]
        self.assertEqual((n(once_more), len(once_more["mensagens"]), once_more["conversa"]), (n(r), len(r["mensagens"]), r["conversa"]))
        self.assertGreater(len(another["mensagens"]), len(r["mensagens"]), "outro número é outra etapa")

    def test_a_mensagem_entra_uma_vez_so(self):
        self.home()
        with mock.patch.object(S, "answer_ai", return_value=("Anotado.", ["ResolvIA"], False)) as ia:
            r = self.j("/api/conversa", {"texto": "põe leite na lista", "pedido": "n1"})[1]
            once_more = self.j("/api/conversa", {"texto": "põe leite na lista", "pedido": "n1"})[1]
        self.assertEqual(ia.call_count, 1)
        self.assertEqual([m["texto"] for m in once_more["mensagens"]], ["põe leite na lista", "Anotado."])
        self.assertEqual((once_more["mensagens"], once_more["conversa"]), (r["mensagens"], r["conversa"]))


class TestFileInRound(Base):
    """No meio de uma ronda o arquivo é da etapa: a ferramenta do app da etapa que o recebe, ou a resposta de que ali não dá. Nunca outro app."""

    PHOTO = {"nome": "foto.jpg", "b64": "data:image/jpeg;base64,/9j/LWZvdG8="}

    def reader(self):
        """Um app que lê fotos e PDFs com a IA dele (como o GerencIA), que não é o da etapa."""
        g = FakeApp("GerencIA")
        self.addCleanup(g.close)
        g.route_list["/api/integracao/conversa"] = lambda h, c: (g.done.append(c), (200, {"resposta": "Não encontrei gastos nem recebimentos na foto."}))[1]
        g.publish(S.SHARE_DIR, "gerencia", route="/api/integracao/conversa")
        file = os.path.join(S.SHARE_DIR, "gerencia", "correria.json")
        with open(file, encoding="utf-8") as f:
            d = json.load(f)
        d.update(anexos=["image/jpeg", "application/pdf"], assunto="finanças: contas, faturas e gastos")
        with open(file, "w", encoding="utf-8") as f:
            json.dump(d, f)
        return g

    def starts(self):
        with mock.patch.object(S, "answer_ai", return_value=("TOTAL: 1\n- Trocar a lâmpada", ["ResolvIA"], False)):
            st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual((st, r["ronda"]["ativa"]["app"]), (200, "ResolvIA"))

    def test_a_etapa_nao_recebe_foto_diz_isso_e_nao_manda_a_outro_app(self):
        self.home()
        g = self.reader()
        self.starts()
        with mock.patch.object(S, "answer_ai") as ia:
            st, r = self.j("/api/conversa", {"texto": "Esse aqui tá cheio também, coloca 6 meses", "anexo": self.PHOTO})
        self.assertEqual(st, 200)
        m = r["mensagens"][-1]
        self.assertEqual((m["texto"], m["app"]), ("Nesta etapa da ronda (ResolvIA) não dá para usar uma foto. Escreva o que você quer fazer aqui.", "ResolvIA"))
        self.assertEqual(g.done, [], "o app que lê fotos não é o da etapa: não recebe nada")
        ia.assert_not_called()
        with mock.patch.object(S, "answer_ai"):
            st, r = self.j("/api/conversa", {"anexo": {"nome": "f.pdf", "b64": "data:application/pdf;base64,JVBERg=="}})
        self.assertIn("não dá para usar um PDF", r["mensagens"][-1]["texto"])
        self.assertEqual(g.done, [])

    def test_a_ferramenta_do_app_da_etapa_recebe_a_foto(self):
        self.home()
        self.resolvia.close()
        self.resolvia = self.enable("resolvia", "ResolvIA", [tool_def("tarefas", WITH_ROOM), dict(tool_def("anexar_foto", writes=True), anexo=["image/jpeg"])], {"tarefas": "1 tarefa."})
        g = self.reader()
        self.addCleanup(S.PHOTOS.clear)
        self.starts()
        with mock.patch.object(S, "answer_ai", return_value=("Vou guardar.", ["ResolvIA"], True)) as ia:
            st, r = self.j("/api/conversa", {"texto": "conta de luz paga, guarda a fatura", "anexo": self.PHOTO})
        self.assertEqual((st, r["mensagens"][-1]["app"]), (200, "ResolvIA"))
        hist = ia.call_args.args[2]
        self.assertIn("A pessoa mandou uma foto junto com esta mensagem, no meio da ronda. Você não vê o arquivo. Ele é desta etapa, do ResolvIA", hist[-1]["texto"])
        self.assertIn("Sala", hist[-2]["texto"], "antes, o contexto da etapa")
        self.assertEqual(g.done, [], "mesmo com a legenda falando de fatura: na ronda, é da etapa")
        self.assertTrue(S.photo_of("tela:" + next(iter(S.ACTIVE_ROUNDS))), "a foto fica à mão para a ferramenta")

    def test_o_leitor_que_e_o_app_da_etapa_le(self):
        self.home()
        g = self.reader()
        self.starts()
        rd = next(iter(S.ACTIVE_ROUNDS.values()))
        for_real = S.rounds.stage_of
        with mock.patch.object(S.rounds, "stage_of", side_effect=lambda rid, eid: dict(for_real(rid, eid), app="gerencia", nome_app="GerencIA")):
            _st, r = self.j("/api/conversa", {"texto": "", "anexo": self.PHOTO})
        self.assertEqual(r["mensagens"][-1]["texto"], "Não encontrei gastos nem recebimentos na foto.")
        self.assertEqual(len(g.done), 1)
        self.assertTrue(rd)

    def test_fora_da_ronda_a_foto_segue_o_app_de_que_a_conversa_falava(self):
        inv = self.enable("inventario", "InventarIA", [tool_def("resumo"), dict(tool_def("cadastrar_por_foto", writes=True), anexo=["image/jpeg"])], {"resumo": {}})
        g = self.reader()
        self.addCleanup(S.PHOTOS.clear)
        with mock.patch.object(S, "answer_ai", return_value=("Cadastrado o Sapólio.", ["InventarIA"], False)) as ia:
            self.j("/api/conversa", {"texto": "cadastra sapólio nos consumíveis"})
            self.j("/api/conversa", {"texto": "Esse aqui também, coloca 6 meses", "anexo": self.PHOTO})
        self.assertEqual(ia.call_count, 2, "a legenda não fala de quem leria: vai para a IA com as ferramentas")
        self.assertEqual(g.done, [])
        # Numa conversa nova, a legenda fala dos consumíveis; nunca vai para quem lê contas
        S._write_screen("_", [])
        for caption in ("Adiciona esse nós consumíveis da lavanderia, 30 dias", "guarda isso aí pra mim"):
            with mock.patch.object(S, "answer_ai", return_value=("Vou cadastrar.", ["InventarIA"], True)) as ia:
                self.j("/api/conversa/nova", {})
                st, r = self.j("/api/conversa", {"texto": caption, "anexo": self.PHOTO})
            self.assertEqual((ia.call_count, r["mensagens"][-1]["app"], g.done), (1, "InventarIA", []), caption)
        # a foto sem legenda nenhuma, numa conversa nova, continua indo para quem lê
        self.j("/api/conversa/nova", {})
        with mock.patch.object(S, "answer_ai") as ia:
            st, r = self.j("/api/conversa", {"texto": "", "anexo": self.PHOTO})
        ia.assert_not_called()
        self.assertEqual(len(g.done), 1)
        # A resposta de quem leu leva os outros apps que recebem esse arquivo, e ele fica à mão; um toque manda para lá, com o app dito à IA
        m = r["mensagens"][-1]
        self.assertEqual((m["app"], m["outros"]), ("GerencIA", [{"app": "inventario", "nome": "InventarIA"}]))
        with mock.patch.object(S, "answer_ai", return_value=("Vou cadastrar.", ["InventarIA"], True)) as ia:
            st, r = self.j("/api/conversa", {"texto": "É para o InventarIA.", "para": "inventario"})
        self.assertEqual((st, len(g.done), r["mensagens"][-1]["app"]), (200, 1, "InventarIA"))
        self.assertNotIn("outros", r["mensagens"][-1])
        hist = ia.call_args.args[2]
        self.assertIn("não era para o módulo que respondeu: é para o InventarIA. Use só as ferramentas do InventarIA que recebem o arquivo", hist[-1]["texto"])
        self.assertTrue(S.photo_of("tela:" + next(k for k in S.PHOTOS if k.startswith("tela:"))[5:]), "o arquivo continua à mão para a ferramenta")
        # um app que não recebe o arquivo, ou sem arquivo à mão: diz, sem chamar ninguém
        S.PHOTOS.clear()
        with mock.patch.object(S, "answer_ai") as ia:
            st, r = self.j("/api/conversa", {"texto": "É para o InventarIA.", "para": "inventario"})
        self.assertEqual((st, r["erro"]), (400, "O arquivo não está mais à mão. Mande de novo, dizendo de que módulo é."))
        ia.assert_not_called()
        g.done.clear()
        self.j("/api/conversa/nova", {})
        with mock.patch.object(S, "answer_ai") as ia:
            self.j("/api/conversa", {"texto": "olha a fatura do cartão", "anexo": self.PHOTO})
        ia.assert_not_called()
        self.assertEqual(len(g.done), 1, "uma fatura continua indo para quem lê faturas")
        self.assertTrue(inv)


class TestRounds(Base):
    def test_sem_apps_nenhuma_ronda(self):
        self.assertEqual(self.j("/api/rondas"), (200, {"ativa": None, "feitos": [], "ultimas": {}, "avisar_dias": 30, "ultimas_de": {}, "prazos": {"casa": 30}, "pulos": {}, "rondas": [], "sem_resposta": [], "atrasados": [], "atrasados_de": [], "aviso": {"pessoas": []}}))
        self.assertIn("não está disponível", self.j("/api/ronda", {"acao": "iniciar", "ronda": "nada", "onde": "Sala"})[1]["erro"])
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual(st, 400)
        self.assertIn("não está disponível", r["erro"])
        self.assertEqual(self.j("/api/ronda", {"acao": "proxima"})[1]["erro"], "Nenhuma ronda em andamento.")

    def test_as_etapas_seguem_o_que_esta_ligado(self):
        self.home()
        r = self.j("/api/rondas")[1]["rondas"]
        self.assertEqual([(x["id"], x["nome"], x["onde"], x["livre"], x["sem_onde"]) for x in r],
                         [("casa", "Ronda da casa", ["Sala", "Cozinha"], False, False), ("compras", "Ronda de compras", [], False, True), ("mes", "Ronda do mês", [], False, True),
                          ("patrimonio", "Ronda do patrimônio", [], False, True), ("semana", "Ronda da semana", [], False, True), ("dia", "Ronda do dia", [], False, True),
                          ("revisao", "Revisão do mês", [], False, True)],
                         "a da chegada pede o Anotar compra do EconomIA, que esta casa de teste não tem")
        self.assertEqual([(e["id"], e["grupo"], e["app"]) for e in r[0]["etapas"]],
                         [("feita", "Tarefas", "ResolvIA"), ("arrumar", "Tarefas", "ResolvIA"),
                          ("item_novo", "Itens", "InventarIA"), ("item_saiu", "Itens", "InventarIA"), ("item_mudou", "Itens", "InventarIA"), ("sem_foto", "Itens", "InventarIA"),
                          ("cons_acabando", "Consumíveis", "InventarIA"), ("cons_novo", "Consumíveis", "InventarIA"),
                          ("mercado", "Compras", "EconomIA"), ("farmacia", "Compras", "EconomIA"), ("pet", "Compras", "EconomIA")])

    def test_1_57_sem_resposta_do_inventaria(self):
        """Com o InventarIA ligado mas sem responder, os cômodos da última leitura boa ou os das rondas de antes, e a tela diz quem não respondeu."""
        self.home()
        home = lambda r: next(x for x in r["rondas"] if x["id"] == "casa")  # noqa: E731
        self.assertEqual(home(self.j("/api/rondas")[1])["onde"], ["Sala", "Cozinha"])
        self.inventaria.close()
        S.APPS._tool_def.clear()
        r = self.j("/api/rondas")[1]
        self.assertEqual((home(r)["onde"], home(r)["livre"], r["sem_resposta"]), (["Sala", "Cozinha"], False, ["InventarIA"]))
        self.assertNotIn("Itens", {e["grupo"] for e in home(r)["etapas"]}, "as perguntas dele ficam de fora")
        rounds.ROOMS = []
        S.note_round("casa", "Quarto", {"nome": "Ana"}, 3)
        S.note_round("casa", "Varanda", {"nome": "Ana"}, 3)
        S.note_round("compras", "", {"nome": "Ana"}, 2)
        self.assertEqual(home(self.j("/api/rondas")[1])["onde"], ["Varanda", "Quarto"], "sem a leitura boa, os das rondas de antes, o mais recente primeiro")

    def test_ronda_pelo_whatsapp(self):
        """«ronda» mostra as rondas, o nome começa, cada etapa vem com Próxima e Sair; o que não é da ronda segue para a IA (None)."""
        self.home()
        S.WA_ROUNDS.clear()
        self.addCleanup(S.WA_ROUNDS.clear)
        ana, src, k = {"id": "person.ana", "nome": "Ana"}, "5511999990001", "wa:" + S.whatsapp.canonical("5511999990001")
        self.assertIsNone(S.whatsapp_round(src, ana, "Quanto gastei?"), "não é das rondas")
        self.assertIsNone(S.whatsapp_round(src, ana, "próxima"), "sem ronda em andamento, próxima é só uma palavra")
        t, b = S.whatsapp_round(src, ana, "Ronda")
        self.assertEqual((t.splitlines()[:3], t.splitlines()[-1], b), (["Qual ronda?", "1. Ronda da casa", "2. Ronda de compras"], "Responda com o número ou o nome.", None))
        t, b = S.whatsapp_round(src, ana, "1")
        self.assertEqual(t.splitlines(), ["Ronda da casa: qual cômodo?", "1. Sala", "2. Cozinha", "Responda com o número ou o nome."])
        self.assertIsNone(S.whatsapp_round(src, ana, "deixa pra depois"), "não é um cômodo: a mensagem segue para a IA")
        self.assertNotIn(k, S.WA_ROUNDS)
        t, b = S.whatsapp_round(src, ana, "ronda da casa na cozinha")
        self.assertTrue(t.startswith("*Cozinha · Tarefas: "), t)
        self.assertEqual(b, S.ROUND_BUTTONS)
        r = S.ACTIVE_ROUNDS[k]
        self.assertEqual((r["id"], r["onde"], r["i"]), ("casa", "Cozinha", 0))
        self.assertIsNone(S.whatsapp_round(src, ana, "sim, a de lavar a louça"), "a resposta da etapa vai para a IA")
        len(r["etapas"])
        t, b = S.whatsapp_round(src, ana, "Próxima")
        self.assertEqual(S.ACTIVE_ROUNDS[k]["i"], 1)
        self.assertIn("(2 de ", t.splitlines()[0])
        self.assertIn("(1 de ", S.whatsapp_round(src, ana, "voltar")[0].splitlines()[0])
        self.assertEqual(S.ACTIVE_ROUNDS[k]["i"], 0)
        for _ in range(60):
            if k not in S.ACTIVE_ROUNDS:
                break
            t, b = S.whatsapp_round(src, ana, "proxima.")
        self.assertEqual((t, b), ("Ronda da casa · Cozinha concluída.", None))
        self.assertEqual(S.latest_rounds().get("Cozinha"), 0, "a ronda feita pelo WhatsApp conta como as da tela")
        # sem cômodo: começa direto; sair; pelo número e pelo nome sem o artigo
        t, b = S.whatsapp_round(src, ana, "fazer a ronda de compras")
        self.assertTrue(t.startswith("*Ronda de compras · "), t)
        self.assertEqual(S.whatsapp_round(src, ana, "Sair da ronda"), ("Saí da Ronda de compras.", None))
        S.whatsapp_round(src, ana, "rondas")
        self.assertTrue(S.whatsapp_round(src, ana, "compras")[0].startswith("*Ronda de compras"))
        S.ACTIVE_ROUNDS[k]["em"] = 0
        self.assertIsNone(S.whatsapp_round(src, ana, "próxima"), "parada há mais de duas horas, a ronda acabou")
        self.assertIn("Não achei essa ronda. As que há:", S.whatsapp_round(src, ana, "ronda da lua")[0])
        self.assertIsNone(S.whatsapp_round(src, ana, "99"), "um número fora da lista não é uma escolha")
        t, _ = S.whatsapp_round(src, ana, "ronda da casa 1")
        self.assertTrue(t.startswith("*Sala · "), t)
        S.ACTIVE_ROUNDS.clear()
        self.assertIn("qual cômodo?", S.whatsapp_round(src, ana, "ronda da casa")[0])
        self.assertTrue(S.whatsapp_round(src, ana, "sala")[0].startswith("*Sala · "))
        self.assertIn("mandando «ronda»", S.rounds_text(ana))

    def test_ronda_pelo_whatsapp_sem_apps(self):
        self.assertIn("Nenhuma ronda disponível", S.whatsapp_round("5511999990001", {"id": "person.ana", "nome": "Ana"}, "ronda")[0])

    def test_cada_etapa_e_uma_pergunta_so(self):
        for r in rounds.ROUNDS.values():
            for e in r["etapas"]:
                p = e["pergunta"]
                self.assertEqual(p.count("?"), 1, p)
                self.assertTrue(p.endswith("?"), p)
                self.assertNotRegex(p, r" ou |,|…", p)
            self.assertEqual(len({e["id"] for e in r["etapas"]}), len(r["etapas"]))
            groups = [e["grupo"] for e in r["etapas"]]
            for g in set(groups):
                first = next(e for e in r["etapas"] if e["grupo"] == g)
                if r["onde"]:
                    self.assertTrue(first["pedido"], "na Ronda da casa, a primeira de cada grupo lê o app")
            self.assertTrue(r["etapas"][0]["pedido"], "toda ronda começa lendo")

    def test_o_texto_da_etapa_vem_arrumado(self):
        """A lista numa linha só vira uma linha por item, a pergunta que a IA repetiu (entre «») sai, e a pergunta da etapa vem no fim, à parte, em
        negrito."""
        a = rounds.tidy("Temos 2 tarefas pendentes: - Tapar buracos da parede - Passar tíner no armário. Nenhuma delas tem prazo definido. "
                           "«Alguma dessas tarefas já foi feita?»", "casa", "feita", "Quarto")
        self.assertEqual(a, "Temos 2 tarefas pendentes:\n\n- Tapar buracos da parede\n- Passar tíner no armário\n\nNenhuma delas tem prazo definido.\n\n"
                            "*Alguma dessas tarefas já foi feita?*")
        self.assertEqual(rounds.tidy("Há 3 itens. Os últimos: Mesa e Abajur. Chegou algum item novo?", "casa", "item_novo", "Sala"),
                         "Há 3 itens. Os últimos: Mesa e Abajur.\n\n*Chegou algum item novo?*")
        self.assertEqual(rounds.tidy("Há 2.\r\n- Um\n- Dois\n\n\n\nFim.", "casa", "arrumar", "Sala"), "Há 2.\n\n- Um\n- Dois\n\nFim.\n\n*Tem algo novo para arrumar?*")
        self.assertEqual(rounds.tidy(None, "casa", "pet", "Sala"), "*Precisa de algo do pet shop?*")
        # A tela já tem o Próxima: o "pode seguir" da IA sai
        self.assertEqual(rounds.tidy("Não há tarefas pendentes neste local. Pode seguir para a próxima etapa.", "casa", "arrumar", "Sala"),
                         "Não há tarefas pendentes neste local.\n\n*Tem algo novo para arrumar?*")
        self.assertNotIn("pode seguir", rounds.request("casa", "feita", "Sala", [], 1, 10))
        p = rounds.request("casa", "feita", "Sala", [], 1, 10)
        self.assertIn("NÃO faça pergunta nenhuma", p)
        self.assertIn("não repita o nome do cômodo", p)
        self.assertIsNone(rounds.request("casa", "arrumar", "Sala", [], 2, 10), "a segunda só pergunta")
        self.assertIn("um por linha", p)

    def test_sem_os_consumiveis_no_inventaria_sem_a_etapa(self):
        self.home(consumables=False)
        self.assertEqual([e["id"] for e in self.j("/api/rondas")[1]["rondas"][0]["etapas"]], ["feita", "arrumar", "item_novo", "item_saiu", "item_mudou", "sem_foto", "mercado", "farmacia", "pet"])

    def test_so_um_app_ligado(self):
        self.enable("economia", "EconomIA", [tool_def("lista")], {"lista": "Na lista: Café."})
        r = self.j("/api/rondas")[1]["rondas"][0]
        self.assertEqual(([e["id"] for e in r["etapas"]], r["onde"], r["livre"]), (["mercado", "farmacia", "pet"], [], True), "sem o InventarIA, a pessoa escreve o cômodo")
        st, c = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "  Varanda  "})
        self.assertEqual((st, c["ronda"]["ativa"]["onde"], c["ronda"]["ativa"]["total"]), (200, "Varanda", 3))

    def test_a_ronda_inteira(self):
        self.home()
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Banheiro"})
        self.assertEqual((st, r["erro"]), (400, "Escolha o cômodo."), "só um cômodo da lista do InventarIA")
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual(st, 200)
        self.assertEqual(r["ronda"]["ativa"], {"id": "casa", "nome": "Ronda da casa", "onde": "Sala", "n": 1, "total": 11, "etapa": "Concluir", "grupo": "Tarefas", "app": "ResolvIA"})
        me, ia_ = r["mensagens"][-2:]
        self.assertEqual((me["papel"], me["texto"], me["ronda"]), ("eu", "Sala · Tarefas: Concluir (1 de 11)", True), "a pessoa vê só o rótulo, não o pedido")
        self.assertIn("Trocar a lâmpada", ia_["texto"])
        self.assertTrue(ia_["texto"].endswith("\n\n*Alguma dessas tarefas já foi feita?*"), ia_["texto"])
        self.assertEqual(self.resolvia.done[-1]["argumentos"], {"comodo": "Sala"}, "o ResolvIA com os cômodos: filtra")
        self.assertEqual(self.j("/api/conversa")[1]["ronda"]["ativa"]["n"], 1, "a conversa leva a ronda em andamento")
        # uma resposta da pessoa segue pela conversa de sempre, e a ronda continua
        seen = []
        real = S.AGENT.answer
        with mock.patch.object(S.AGENT, "answer", lambda h, *a, **k: (seen.append(h), real(h, *a, **k))[1]):
            st, r = self.j("/api/conversa", {"texto": "nada"})
        self.assertEqual(r["ronda"]["ativa"]["etapa"], "Concluir")
        self.assertIn("etapa Concluir", seen[0][-2]["texto"], "a IA sabe de que etapa é a resposta")
        self.assertIn("ResolvIA", seen[0][-2]["texto"])
        self.assertEqual((seen[0][-1]["texto"], r["mensagens"][-2]["texto"]), ("nada", "nada"), "na conversa, só o que a pessoa escreveu")
        n = len(self.resolvia.done)
        r = self.j("/api/ronda", {"acao": "proxima"})[1]  # a segunda do grupo: só a pergunta, sem ler de novo
        self.assertEqual((r["ronda"]["ativa"]["etapa"], r["mensagens"][-2]["texto"]), ("Nova", "Sala · Tarefas: Nova (2 de 11)"))
        self.assertEqual((r["mensagens"][-1]["texto"], r["mensagens"][-1]["app"]), ("*Tem algo novo para arrumar?*", "ResolvIA"))
        self.assertEqual(len(self.resolvia.done), n, "sem chamar o app")
        r = self.j("/api/ronda", {"acao": "voltar"})[1]
        self.assertEqual(r["ronda"]["ativa"]["n"], 1)
        self.assertEqual(self.j("/api/ronda", {"acao": "voltar"})[1]["ronda"]["ativa"]["n"], 1, "na primeira, fica")
        end_list = {"Nova": "Tem algo novo para arrumar?", "Novo": "Chegou algum item novo?", "Descartado": "Algum item foi descartado?",
                "Transferido": "Algum item foi transferido de cômodo?", "Sem foto": "Quer mandar a foto de algum desses itens?", "Acabando": "Algum desses consumíveis precisa repor?", "Consumível novo": "Quer adicionar algum consumível?",
                "Mercado": "Precisa de algo do mercado?", "Farmácia": "Precisa de algo da farmácia?", "Pet shop": "Precisa de algo do pet shop?"}
        for stage, end in end_list.items():
            r = self.j("/api/ronda", {"acao": "proxima"})[1]
            self.assertEqual(r["ronda"]["ativa"]["etapa"], "Novo" if stage == "Consumível novo" else stage)
            self.assertTrue(r["mensagens"][-1]["texto"].endswith(f"*{end}*"), r["mensagens"][-1]["texto"])
            if stage == "Novo":
                self.assertEqual(self.inventaria.done[-1]["argumentos"], {"comodo": "Sala"})
            if stage == "Acabando":
                self.assertEqual(self.inventaria.done[-1]["argumentos"], {}, "os consumíveis não têm cômodo (1.39.0: pelo acaba_em_dias, que a IA simulada não lê)")
            if stage == "Mercado":
                self.assertIn("Café", r["mensagens"][-1]["texto"])
        r = self.j("/api/ronda", {"acao": "proxima"})[1]  # a última: concluída, e a escolha do próximo cômodo
        self.assertIsNone(r["ronda"]["ativa"])
        self.assertEqual((r["ronda"]["feitos"], r["ronda"]["rondas"][0]["onde"]), (["Sala"], ["Sala", "Cozinha"]))
        self.assertEqual([m["texto"] for m in r["mensagens"][-2:]], ["Sala · concluída", "Ronda concluída. Quando quiser, escolha o próximo cômodo."])
        r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Cozinha"})[1]
        self.assertEqual((r["ronda"]["ativa"]["onde"], r["ronda"]["feitos"]), ("Cozinha", ["Sala"]))
        r = self.j("/api/ronda", {"acao": "sair"})[1]
        self.assertIsNone(r["ronda"]["ativa"])
        self.assertEqual(self.j("/api/ronda", {"acao": "dançar"})[1]["erro"], "Nenhuma ronda em andamento.")

    def test_acao_desconhecida_e_o_pendente_da_etapa_anterior(self):
        self.home()
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual(self.j("/api/ronda", {"acao": "dançar"}), (400, {"erro": "acao vale iniciar, proxima, voltar ou sair."}))
        S.store_pending("tela:u-ana", {"chamadas": [], "em": S.now_iso()})
        self.j("/api/ronda", {"acao": "proxima"})
        self.assertFalse(S.read_conversations().get("pendentes", {}).get("tela:u-ana"), "mudou de etapa: o sim da anterior não vale mais")

    def test_outra_conversa_encerra_a_ronda(self):
        self.home()
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.j("/api/conversa/nova", {})
        self.assertIsNone(self.j("/api/conversa")[1]["ronda"]["ativa"])

    def test_resolvia_sem_os_comodos_nao_filtra(self):
        self.home(room_in_resolvia=False)
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual(self.resolvia.done[-1]["argumentos"], {})
        p = rounds.request("casa", "feita", "Sala", S.TOOL_DEF.every_one(), 1, 4)
        self.assertIn("não filtra por cômodo", p)
        self.assertNotIn("o campo comodo", p)

    def test_sem_a_ia_avisa(self):
        self.home()
        with mock.patch.object(S, "answer_ai", lambda *a, **k: None):
            r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})[1]
        self.assertEqual(r["mensagens"][-1]["texto"], "*Alguma dessas tarefas já foi feita?*", "sem a IA, a pergunta sai do mesmo jeito")

    def test_resumo_do_inventaria_com_defeito(self):
        self.enable("inventario", "InventarIA", [tool_def("resumo"), tool_def("buscar_itens", WITH_ROOM)], {"resumo": "não é JSON", "buscar_itens": "nada"})
        r = self.j("/api/rondas")[1]["rondas"][0]
        self.assertEqual(([e["id"] for e in r["etapas"]], r["livre"]), (["item_novo", "item_saiu", "item_mudou", "sem_foto"], True))
        class F:  # o resumo que não é um objeto, ou a ferramenta que erra
            def __init__(self, r): self.r = r
            def use(self, f, a, p, c): return self.r
        T = [{"id": "inventario_resumo"}]
        self.assertEqual(rounds._resumo_inventaria(F(("[1, 2]", None)), T, None), {})
        self.assertEqual(rounds._resumo_inventaria(F((None, "fora do ar")), T, None), {})
        self.assertEqual(rounds._resumo_inventaria(F((None, None)), T, None), {})

class TestMoreRounds(Base):
    """As rotinas (CronologIA) e os consumíveis por cômodo na Ronda da casa; as rondas sem cômodo (compras, chegada das compras e do mês)."""

    def test_rotinas_do_cronologia_depois_das_tarefas(self):
        self.home()
        cron = self.enable("cronologia", "CronologIA", [tool_def("cadastros"), tool_def("agenda")], {"cadastros": "Rotinas: Regar as plantas da sala (toda semana).", "agenda": "Dentista dia 3."})
        e = self.j("/api/rondas")[1]["rondas"][0]["etapas"]
        self.assertEqual([(x["id"], x["grupo"]) for x in e][:6], [("feita", "Tarefas"), ("arrumar", "Tarefas"), ("rotina_nova", "Rotinas"), ("rotina_muda", "Rotinas"),
                                                                  ("rotina_sai", "Rotinas"), ("manut", "Manutenção")])
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.j("/api/ronda", {"acao": "proxima"})
        r = self.j("/api/ronda", {"acao": "proxima"})[1]
        self.assertEqual(r["ronda"]["ativa"]["app"], "CronologIA")
        self.assertIn("Regar as plantas", r["mensagens"][-1]["texto"])
        self.assertTrue(r["mensagens"][-1]["texto"].endswith("*Falta alguma rotina?*"), "a primeira pergunta vale mesmo sem rotina nenhuma")
        self.assertEqual(cron.done[-1]["nome"], "cadastros")
        end_list = [self.j("/api/ronda", {"acao": "proxima"})[1]["mensagens"][-1]["texto"] for _ in range(2)]
        self.assertEqual(end_list, ["*Alguma rotina precisa mudar?*", "*Alguma rotina pode sair?*"], "a IA não disse quantas achou: as perguntas ficam")

    def test_perguntas_inteligentes(self):
        """Sem nada no app, as perguntas que só valem com alguma coisa saem da ronda; com alguma coisa, ficam."""
        self.resolvia = self.enable("resolvia", "ResolvIA", [tool_def("tarefas", WITH_ROOM)], {"tarefas": "Nenhuma tarefa."})
        self.enable("cronologia", "CronologIA", [tool_def("cadastros")], {"cadastros": "Nenhuma rotina de lá."})
        self.enable("inventario", "InventarIA", [tool_def("resumo"), tool_def("buscar_itens", WITH_ROOM)],
                   {"resumo": {"comodos": [{"nome": "Sala"}], "opcoes": {"consumiveis": True}}, "buscar_itens": "0 itens."})
        r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})[1]
        # sem tarefas: nada de "alguma já foi feita?"; a pergunta que vale sempre vem direto ali, na mesma mensagem
        self.assertEqual((r["ronda"]["ativa"]["etapa"], r["ronda"]["ativa"]["n"], r["ronda"]["ativa"]["total"]), ("Nova", 1, 11))
        self.assertEqual(r["mensagens"][-1]["texto"], "Pelo que vi:\nNenhuma tarefa.\n\n*Tem algo novo para arrumar?*")
        self.assertEqual(r["mensagens"][-2]["texto"], "Sala · Tarefas: Nova (1 de 11)")
        self.assertNotIn("TOTAL", r["mensagens"][-1]["texto"])
        seen_items = []
        while True:
            r = self.j("/api/ronda", {"acao": "proxima"})[1]
            if not r["ronda"]["ativa"]:
                break
            seen_items.append((r["ronda"]["ativa"]["grupo"], r["ronda"]["ativa"]["etapa"], r["ronda"]["ativa"]["total"], r["mensagens"][-1]["texto"].split("\n")[-1]))
        self.assertEqual(seen_items, [("Rotinas", "Nova", 9, "*Falta alguma rotina?*"),            # sem rotinas: sem o Mudar e o Tirar
                                  ("Manutenção", "Conferir", 9, "Nenhuma rotina de lá."),  # A etapa que lê e só vale com alguma coisa só conta
                                  ("Itens", "Novo", 7, "*Chegou algum item novo?*"),          # sem itens: sem o Descartado e o Transferido
                                  ("Itens", "Sem foto", 7, "0 itens."),
                                  ("Consumíveis", "Novo", 6, "*Quer adicionar algum consumível?*")])  # nenhum acabando: direto o adicionar
        self.assertIn("0 itens.", r["mensagens"][-3]["texto"])
        self.assertEqual(r["mensagens"][-4]["texto"], "Sala · Consumíveis: Novo (6 de 6)", "o rótulo com a conta do que ficou")
        self.assertEqual(S.rounds_history()[-1]["perguntas"], 6)
        e0 = ["feita", "arrumar", "cons_acabando", "cons_novo", "mercado"]
        self.assertEqual((rounds.merge_with("casa", e0, 0, 0), rounds.merge_with("casa", e0, 2, 0)), (1, 3))
        self.assertEqual((rounds.merge_with("casa", e0, 0, 2), rounds.merge_with("casa", e0, 0, None), rounds.merge_with("casa", e0, 1, 0)), (None, None, None))
        self.assertIsNone(rounds.merge_with("casa", ["cons_acabando", "mercado"], 0, 0), "sem a seguinte no grupo, só conta")
        self.assertIsNone(rounds.merge_with("casa", ["cons_acabando"], 0, 0))
        self.assertEqual(rounds.total("TOTAL: 3\nHá 3."), (3, "Há 3."))
        self.assertEqual(rounds.total("Há 3.\n**TOTAL: 0**"), (0, "Há 3."))
        self.assertEqual(rounds.total("Há 3."), (None, "Há 3."))
        self.assertEqual(rounds.tidy("", "casa", "cons_acabando", "Sala", ask=False), "Nada por aqui.")
        e = ["feita", "arrumar", "item_novo", "item_saiu", "item_mudou", "mercado"]
        self.assertEqual(rounds.nothing_to_ask("casa", e, 2, 2), e, "com itens, tudo fica")
        self.assertEqual(rounds.nothing_to_ask("casa", e, 2, None), e, "sem saber, tudo fica")
        self.assertEqual(rounds.nothing_to_ask("casa", e, 0, 0), e, "o algo novo para arrumar vale sempre")

    def test_rotinas_pelo_comodo(self):
        """O CronologIA 1.108.0 diz os cômodos de cada rotina e filtra por cômodo; a ronda pede assim."""
        self.home()
        cron = self.enable("cronologia", "CronologIA", [tool_def("cadastros", WITH_ROOM)], {"cadastros": "1 rotina: Regar as plantas (toda semana)."})
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.j("/api/ronda", {"acao": "proxima"})
        r = self.j("/api/ronda", {"acao": "proxima"})[1]
        self.assertEqual(r["ronda"]["ativa"]["grupo"], "Rotinas")
        self.assertEqual(cron.done[-1]["argumentos"], {"comodo": "Sala"}, "pede só as do cômodo")
        self.assertIn("Regar as plantas", r["mensagens"][-1]["texto"])
        p = rounds.request("casa", "rotina_nova", "Sala", S.TOOL_DEF.every_one(), 3, 13)
        self.assertIn("o campo comodo", p)
        self.assertIn("em comodos", p)
        stale = rounds.request("casa", "rotina_nova", "Sala", [{"id": "cronologia_cadastros", "entrada": {"properties": {}}}], 3, 13)
        self.assertIn("não filtra por cômodo", stale, "um CronologIA de antes: a IA procura nos comodos e no nome")

    def test_consumiveis_por_comodo(self):
        self.resolvia = self.enable("resolvia", "ResolvIA", [tool_def("tarefas", WITH_ROOM)], {"tarefas": "nada"})
        USED = {"type": "object", "properties": {"comodo": {"type": "string"}, "usado_em": {"type": "string"}}}
        self.enable("inventario", "InventarIA", [tool_def("resumo"), tool_def("buscar_itens", USED)],
                   {"resumo": {"comodos": [{"nome": "Cozinha"}], "opcoes": {"consumiveis": True, "consumiveis_por_comodo": True}}, "buscar_itens": "1 consumível: Detergente."})
        # O garantia vale sem o garantia: false no resumo (um InventarIA de antes da 1.124.0)
        self.assertEqual(self.j("/api/rondas")[1]["rondas"][0]["opcoes"], ["consumiveis", "consumiveis_por_comodo", "garantia"])
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Cozinha"})
        self.assertEqual(S.ACTIVE_ROUNDS["u-ana"]["opcoes"], ["consumiveis", "consumiveis_por_comodo", "garantia"])
        p = rounds.request("casa", "cons_acabando", "Cozinha", S.TOOL_DEF.every_one(), 6, 7, S.ACTIVE_ROUNDS["u-ana"]["opcoes"])
        self.assertIn("usado_em «Cozinha»", p)
        self.assertNotIn("não têm cômodo", p)
        self.assertIn("não têm cômodo", rounds.request("casa", "cons_acabando", "Cozinha", S.TOOL_DEF.every_one(), 6, 7, ["consumiveis"]))

    def test_ronda_de_compras_sem_comodo(self):
        self.home()
        self.economia.close()
        echo = self.enable("economia", "EconomIA", [tool_def("lista"), tool_def("reposicao"), tool_def("ofertas"), tool_def("roteiro"), tool_def("comprei", writes=True)],
                         {"lista": "Na lista: Café, Ração.", "reposicao": "Na hora: Sabão.", "ofertas": "Café 20% no Mercado Exemplo.", "roteiro": "Mercado Exemplo: 2 itens, R$ 30,00."})
        L = {x["id"]: x for x in self.j("/api/rondas")[1]["rondas"]}
        self.assertEqual(list(L), ["casa", "compras", "chegada", "mes", "patrimonio", "semana", "dia", "revisao"], "a do lazer só com o OdisseIA ligado")
        self.assertEqual(([e["id"] for e in L["compras"]["etapas"]], L["compras"]["sem_onde"], L["compras"]["onde"]), (["lista", "repor", "acabando", "ofertas", "roteiro"], True, []))
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "compras", "onde": "tanto faz"})
        self.assertEqual((st, r["ronda"]["ativa"]["onde"], r["ronda"]["ativa"]["total"], r["ronda"]["ativa"]["grupo"]), (200, "", 5, "Lista"))
        self.assertEqual(r["mensagens"][-2]["texto"], "Ronda de compras · Lista: O que falta (1 de 5)")
        self.assertTrue(r["mensagens"][-1]["texto"].endswith("*Falta algo na lista de compras?*"))
        self.assertIn("Café", r["mensagens"][-1]["texto"])
        end_list = []
        for _ in range(4):
            r = self.j("/api/ronda", {"acao": "proxima"})[1]
            end_list.append(r["mensagens"][-1]["texto"].split("*")[-2])
        self.assertEqual(end_list, ["Quer pôr na lista o que está na hora de repor?", "Quer pôr na lista algum consumível que está acabando?",
                                "Quer aproveitar alguma dessas ofertas?", "Vai comprar nessa loja?"])
        self.assertEqual([c["nome"] for c in echo.done], ["lista", "reposicao", "ofertas", "roteiro"])
        r = self.j("/api/ronda", {"acao": "proxima"})[1]
        self.assertEqual([m["texto"] for m in r["mensagens"][-2:]], ["Ronda de compras · concluída", "Ronda de compras concluída."])
        self.assertNotIn("proximo", r["ronda"], "sem cômodo, não há próximo a escolher")
        self.assertEqual([(x["ronda"], x["onde"]) for x in S.rounds_history()], [("compras", "")])
        self.assertEqual(S.latest_rounds(), {}, "não conta como ronda de um cômodo")
        h = self.j("/api/estado")[1]["rondas"]["historico"]
        self.assertEqual([(x["ronda"], x["onde"]) for x in h], [("Ronda de compras", "")])

    def test_1_119_os_amados_na_ronda_de_compras(self):
        """Com o InventarIA que tem os amados e os consumíveis ligados, a Ronda de compras pergunta dos amados depois do Acabando; sem a ferramenta
        ou sem os consumíveis, a etapa não entra."""
        self.home()
        self.inventaria.close()
        inv = self.enable("inventario", "InventarIA", [tool_def("resumo"), tool_def("buscar_itens", WITH_ROOM), tool_def("amados_e_odiados")],
                         {"resumo": {"comodos": [{"nome": "Sala"}], "opcoes": {"consumiveis": True}}, "buscar_itens": "Sabonete Aurora acaba dia 20.",
                          "amados_e_odiados": "TOTAL: 1. Amado: Sabonete Aurora (não resseca). Odiada: a marca Rex."})
        L = {x["id"]: x for x in self.j("/api/rondas")[1]["rondas"]}
        ids = [e["id"] for e in L["compras"]["etapas"]]
        self.assertEqual(ids[ids.index("acabando"):ids.index("acabando") + 2], ["acabando", "amados"], "logo depois do Acabando")
        e = next(e for e in L["compras"]["etapas"] if e["id"] == "amados")
        self.assertEqual((e["titulo"], e["app"]), ("Amados", "InventarIA"))
        self.assertIn("inventario_amados_e_odiados", rounds.request("compras", "amados", "", S.TOOL_DEF.every_one(), 4, 6, ["consumiveis"]))
        self.assertIn("odiados, que não entram na lista", rounds.request("compras", "amados", "", S.TOOL_DEF.every_one(), 4, 6, ["consumiveis"]))
        # sem os consumíveis, não entra
        inv.close()
        self.enable("inventario", "InventarIA", [tool_def("resumo"), tool_def("buscar_itens", WITH_ROOM), tool_def("amados_e_odiados")],
                   {"resumo": {"comodos": [{"nome": "Sala"}], "opcoes": {"consumiveis": False}}, "buscar_itens": "Nada.", "amados_e_odiados": "TOTAL: 0."})
        L = {x["id"]: x for x in self.j("/api/rondas")[1]["rondas"]}
        self.assertNotIn("amados", [e["id"] for e in L["compras"]["etapas"]], "sem os consumíveis, sem os amados")

    def test_chegada_e_mes(self):
        self.home()
        self.economia.close()
        self.enable("economia", "EconomIA", [tool_def("lista"), tool_def("reposicao"), tool_def("comprei", writes=True)], {"lista": "Na lista: Café.", "reposicao": "Sabão a cada 30 dias."})
        self.enable("gerencia", "GerencIA", [tool_def("resumo"), tool_def("contas_a_pagar"), tool_def("lancar", writes=True)], {"resumo": "Entrou 100, saiu 80.", "contas_a_pagar": "Luz dia 10."})
        L = {x["id"]: [e["id"] for e in x["etapas"]] for x in self.j("/api/rondas")[1]["rondas"]}
        self.assertEqual(L["chegada"], ["comprei", "fora", "consumivel", "item", "gasto"][:2] + ["gasto"], "sem o cadastrar do InventarIA, sem as etapas de guardar")
        self.assertEqual(L["mes"], ["gastos", "contas", "tarefas", "itens", "garantias", "repor", "memoria_ia"])  # As garantias
        r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "chegada"})[1]
        self.assertTrue(r["mensagens"][-1]["texto"].endswith("*O que da lista você comprou?*"))
        self.assertIn("dura_dias", rounds.request("chegada", "comprei", "", S.TOOL_DEF.every_one(), 1, 3))
        self.assertIn("dura_dias", rounds.context("chegada", "comprei", ""))
        # Ali tudo é consumível, e a foto é lida como de consumíveis
        c = rounds.context("casa", "cons_novo", "Banheiro")
        self.assertIn("nunca pergunte se é bem ou consumível e nunca peça valor", c)
        self.assertIn("no cômodo «Consumíveis», com usado_em «Banheiro», com duracao_dias", c)
        e = rounds.stage_of("casa", "cons_novo")
        self.assertIn("ao ler, mande consumiveis: true", rounds.attachment_context(e, "image/jpeg"))
        # Cada grupo da Ronda da casa tem o seu contexto fixo; a etapa de pôr consumível na lista de compras não é de cadastrar
        self.assertIn("tudo é tarefa do ResolvIA do cômodo «Sala»: ao criar uma, ligue-a ao cômodo «Sala»", rounds.context("casa", "arrumar", "Sala"))
        self.assertIn("tudo é rotina da casa ou manutenção do CronologIA do cômodo «Sala»", rounds.context("casa", "rotina_nova", "Sala"))
        self.assertIn("tudo é item da casa do cômodo «Sala» (não é consumível nem bem): cadastre no cômodo «Sala»; sem valor dito, cadastre sem valor", rounds.context("casa", "item_novo", "Sala"))
        self.assertIn("para pôr um produto basta o nome; não pergunte preço, marca nem loja", rounds.context("casa", "mercado", "Sala"))
        self.assertNotIn("nunca peça valor", rounds.context("compras", "acabando", ""))
        self.assertIn("nunca peça valor", rounds.context("chegada", "consumivel", ""))
        other = next(x for x in rounds.ROUNDS["casa"]["etapas"] if not rounds.of_consumables(x))
        self.assertNotIn("consumiveis: true", rounds.attachment_context(other, "image/jpeg"))
        self.assertNotIn("nunca peça valor", rounds.context("casa", other["id"], "Banheiro"))
        r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "mes"})[1]
        self.assertEqual((r["ronda"]["ativa"]["nome"], r["mensagens"][-2]["texto"]), ("Ronda do mês", "Ronda do mês · Finanças: Gastos do mês (1 de 7)"))  # + as garantias
        self.assertIn("Entrou 100", r["mensagens"][-1]["texto"])


class TestHistoryAndNotice(Base):
    """A ronda concluída vai para o histórico; um cômodo sem ronda há mais de N dias (15, 30, 45 ou outro) é avisado."""

    def note_down(self, where, days):
        from datetime import datetime, timedelta
        with mock.patch.object(S, "now_iso", lambda: (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")):
            S.note_round("casa", where, {"nome": "Ana"}, 10)

    def test_a_ronda_concluida_fica_no_historico(self):
        self.enable("economia", "EconomIA", [tool_def("lista")], {"lista": "Na lista: Café."})
        self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Varanda"})
        for _ in range(3):
            r = self.j("/api/ronda", {"acao": "proxima"})[1]
        self.assertEqual((r["ronda"]["feitos"], r["ronda"]["ultimas"]), (["Varanda"], {"Varanda": 0}))
        h = S.rounds_history()
        self.assertEqual([(x["ronda"], x["onde"], x["pessoa"], x["perguntas"]) for x in h], [("casa", "Varanda", "Ana", 3)])
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(S.DATABASE.file).st_mode & 0o777), "0o600")
        e = self.j("/api/estado")[1]["rondas"]
        self.assertEqual((e["avisar_dias"], [(x["onde"], x["pessoa"]) for x in e["historico"]]), (30, [("Varanda", "Ana")]))

    def test_todas_as_rondas_feitas_ficam(self):
        """Anos de rondas continuam guardadas, também as da ronda que o módulo não conhece agora; o Relatório traz as primeiras e diz quantas faltam."""
        old = [{"ronda": "apagada" if i == 0 else "casa", "onde": "Sala", "em": f"2024-{1 + i // 60:02d}-01T10:00:00", "pessoa": "Ana", "perguntas": 1} for i in range(700)]
        S.write_file(S.ROUNDS_FILE, json.dumps({"historico": old}))
        S.note_round("casa", "Varanda", None, 1)
        kept = S.read_json(S.ROUNDS_FILE)["historico"]
        self.assertEqual((len(kept), kept[0]["ronda"], kept[-1]["onde"], len(S.rounds_history())), (701, "apagada", "Varanda", 700))
        d = S.report_rounds_data(None, "tudo")
        self.assertEqual((len(d["historico"]), d["historico_total"]), (120, 700))
        self.assertEqual(len(S.report_rounds_data(None, "tudo", how_many=620)["historico"]), 620)
        pdf = S.report.generate_pdf(d)
        self.assertGreater(len(S.report.generate_pdf(dict(d, historico_total=120))), 0)
        self.assertLess(len(S.report.generate_pdf(dict(d, historico_total=120))), len(pdf), "o PDF diz quantas ficaram de fora")

    def test_o_arquivo_com_defeito(self):
        S.write_file(S.ROUNDS_FILE, json.dumps({"historico": [{"onde": "Sala", "em": "ontem", "ronda": "casa"}, "x", {"onde": "Sala"}]}))
        self.assertEqual(S.latest_rounds(), {}, "uma data que não é data não conta")
        S.write_file(S.ROUNDS_FILE, json.dumps({"historico": "x"}))
        self.assertEqual(S.rounds_history(), [])

    def test_atrasados(self):
        self.home()
        self.assertEqual(S.check_rounds(), [], "sem nenhuma ronda ainda, nada a avisar")
        self.note_down("Sala", 40)
        self.note_down("Sala", 31)
        self.note_down("Cozinha", 5)
        self.assertEqual(S.latest_rounds(), {"Sala": 31, "Cozinha": 5}, "a mais nova de cada cômodo")
        self.assertEqual(S.check_rounds(), [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala", "dias": 31, "prazo": 30}])
        r = self.j("/api/rondas")[1]
        self.assertEqual((r["atrasados"], r["avisar_dias"], r["ultimas"]), (["Sala"], 30, {"Sala": 31, "Cozinha": 5}))
        self.assertEqual(self.j("/api/estado")[1]["rondas"]["atrasados"], ["Sala"])
        # O Em dia do Relatório conta só o que tem prazo (os cômodos da Ronda da casa), e não todas as rondas
        self.assertGreater(len(self.j("/api/relatorio")[1]["opcoes"]), 3)
        account = lambda q="": [self.j("/api/relatorio" + q)[1]["resumo"][k] for k in ("em_dia", "com_prazo", "atrasadas")]
        self.assertEqual(account(), [1, 2, 1], "a Cozinha em dia, a Sala atrasada")
        self.assertEqual(self.j("/api/config", {"ronda_prazo": {"ronda": "compras", "dias": 7}})[0], 200)
        self.assertEqual(account(), [1, 3, 2], "a de compras, com prazo e nunca feita, conta como atrasada")
        self.assertEqual((account("?ronda=casa"), account("?ronda=compras")), ([1, 2, 1], [0, 1, 1]))
        self.assertEqual(self.j("/api/config", {"ronda_prazo": {"ronda": "compras", "dias": 0}})[0], 200)
        self.assertEqual(self.j("/api/config", {"ronda_dias": 45})[0], 200)
        self.assertEqual(S.check_rounds(), [])
        self.j("/api/config", {"ronda_dias": 4})  # outro: qualquer número de 1 a 365
        self.assertEqual([a["onde"] for a in S.check_rounds()], ["Sala", "Cozinha"])
        self.j("/api/config", {"ronda_dias": 0})
        self.assertEqual(S.check_rounds(), [], "nunca: sem aviso")
        for bad_value in (366, -1, "30", True, 1.5):
            st, r = self.j("/api/config", {"ronda_dias": bad_value})
            self.assertEqual((st, r["erro"]), (400, "Escolha de 1 a 365 dias, ou nunca."), bad_value)
        self.assertEqual(S.load_config()["ronda_dias"], 0)

    def test_1_138_pular_a_que_vence_hoje(self):
        """Só o que vence hoje; o prazo volta a contar do pulo; o histórico fica como estava."""
        from datetime import datetime, timedelta
        self.addCleanup(lambda: S._remove_datum(S.JUMPS_FILE))
        self.home()
        self.note_down("Sala", 30)
        self.note_down("Cozinha", 10)
        st, r = self.j("/api/rondas/pular", {"ronda": "casa", "onde": ["Cozinha"]})
        self.assertEqual((st, r["erro"]), (400, "Esta ronda não vence hoje."))
        st, r = self.j("/api/rondas/pular", {"ronda": "casa", "onde": ["Sala", "Cozinha"]})
        self.assertEqual((st, r["pulados"], r["volta"], r["pulos"]), (200, ["Sala"], 30, {"casa": {"Sala": 0}}))
        self.assertEqual(self.j("/api/rondas")[1]["pulos"], {"casa": {"Sala": 0}})
        self.assertEqual(S.latest_rounds(), {"Sala": 30, "Cozinha": 10}, "o histórico fica como estava")
        home = [{"id": "casa", "nome": "Ronda da casa", "onde": ["Sala", "Cozinha"]}]
        self.assertEqual(S.all_late(home, datetime.now() + timedelta(days=1)), [], "amanhã a Sala não está atrasada")
        self.assertEqual([(a["onde"], a["dias"]) for a in S.all_late(home, datetime.now() + timedelta(days=31))],
                         [("Sala", 31), ("Cozinha", 41)], "o prazo conta do pulo")
        self.assertEqual(self.j("/api/rondas/pular", {"ronda": "casa", "onde": ["Sala"]})[0], 400, "pulada hoje: não vence mais hoje")
        self.j("/api/config", {"ronda_dias": 0})
        st, r = self.j("/api/rondas/pular", {"ronda": "casa"})
        self.assertEqual((st, r["erro"]), (400, "Esta ronda não tem prazo: não há o que pular."))
        self.assertEqual(self.j("/api/rondas/pular", {"ronda": "nao-existe"})[0], 400)

    def test_comodo_que_nunca_teve_ronda(self):
        self.home()
        self.note_down("Sala", 1)
        self.assertEqual([(a["onde"], a["dias"]) for a in S.check_rounds()], [("Cozinha", None)], "depois da primeira ronda da casa, o que nunca teve conta")

    def test_o_aviso_no_sino(self):
        self.home()
        self.note_down("Sala", 31)
        self.note_down("Cozinha", 2)
        S.save_config({"casa": False})
        sent_posts = []
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "ha_post", lambda route, body: sent_posts.append((route, body))):
            S.check_rounds()
            S.check_rounds()  # a mesma lista: sem repetir
            self.assertEqual(sent_posts, [("/services/persistent_notification/create", {"notification_id": "correria_ronda", "title": "CorrerIA · Ronda da casa",
                                                                                 "message": "Sala está sem ronda há mais de 30 dias."})])
            S.save_config({"ronda_dias": 1})
            S.check_rounds()
            self.assertEqual(sent_posts[-1][1]["message"], "2 cômodos estão sem ronda há mais de 1 dias: Sala, Cozinha.")
            S.save_config({"ronda_dias": 0})
            S.check_rounds()
            self.assertEqual(sent_posts[-1], ("/services/persistent_notification/dismiss", {"notification_id": "correria_ronda"}))


class TestPhoneNotice(Base):
    """O aviso de cômodo sem ronda no celular, como nos outros apps: o horário, quem recebe e o Testar."""
    STATES = [{"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "user_id": "u-ana", "device_trackers": ["device_tracker.celular_da_ana", "device_tracker.roteador"]}},
               {"entity_id": "person.beto", "attributes": {"friendly_name": "Beto", "user_id": "u-beto", "device_trackers": ["device_tracker.celular_do_beto"]}},
               {"entity_id": "person.caio", "attributes": {"friendly_name": "Caio", "user_id": "u-caio", "device_trackers": []}},
               {"entity_id": "light.sala", "attributes": {}}]
    SERVICE_LIST = [{"domain": "light", "services": {"turn_on": {}}},
                {"domain": "notify", "services": {"mobile_app_aparelho_exemplo": {}, "mobile_app_celular_do_beto": {}, "mobile_app_roteador": {}, "notify": {}}}]
    MODEL = [["device_tracker.celular_da_ana", "Aparelho Exemplo", ["mobile_app"]], ["device_tracker.celular_do_beto", "Celular do Beto", ["mobile_app"]],
              ["device_tracker.roteador", "Roteador", ["tplink"]]]

    def ha(self, model=MODEL, refusal=()):
        self.sent_posts = []
        S._phones_cache.update(t=0, v=None)
        self.addCleanup(S._phones_cache.update, {"t": 0, "v": None})
        S.STATE["ronda_avisado"] = None
        S.save_config({"casa": False})

        def text(full_path, body):
            self.requested_model = body["template"]
            if model is None:
                raise OSError("sem modelo")
            return json.dumps(model)

        def post(full_path, body):
            self.sent_posts.append((full_path, body))
            if any(r in full_path for r in refusal):
                raise OSError("recusou")
            return {}
        for name, v in (("TOKEN", "t"), ("ha_get", lambda c, timeout=10: self.STATES if c == "/states" else self.SERVICE_LIST), ("ha_text", text), ("ha_post", post),
                        ("shortcut", lambda host=None: "/app/abc_correria")):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)

    def delay(self, where="Sala", days=40):
        from datetime import datetime, timedelta
        with mock.patch.object(S, "now_iso", lambda: (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")):
            S.note_round("casa", where, {"nome": "Ana"}, 10)

    def gone_notices(self):
        return [(c, x) for c, x in self.sent_posts if "/notify/" in c]

    def test_recado_para_uma_pessoa_da_casa(self):
        """Casa_avisar: um recado para os celulares de uma pessoa (ou de todos, menos de quem manda)."""
        self.ha()
        ana = {"id": "person.ana", "nome": "Ana"}
        self.assertEqual(S.send_message_note("beto", "Cheguei em casa", ana), "Recado enviado para Beto: «Cheguei em casa».")
        c, x = self.gone_notices()[-1]
        self.assertEqual((c, x["title"], x["message"], x["data"]["group"], x["data"]["channel"]),
                         ("/services/notify/mobile_app_celular_do_beto", "CorrerIA · 💬 Recado de Ana", "Cheguei em casa", "correria-recados", "Recados"))
        self.sent_posts.clear()
        self.assertEqual(S.send_message_note("Todos", "Jantar às 20h", ana), "Recado enviado para Beto: «Jantar às 20h».")
        self.assertEqual(S.send_message_note("todos", "Oi"), "Recado enviado para Ana e Beto: «Oi».")
        self.assertEqual(self.gone_notices()[-1][1]["title"], "CorrerIA · 💬 Recado")
        two = [dict(self.STATES[0], entity_id=f"person.{x}", attributes={**self.STATES[0]["attributes"], "friendly_name": f"Maria {x.title()}", "user_id": f"u-{x}"}) for x in ("clara", "eduarda")]
        with mock.patch.object(S, "people_with_phone", return_value=[{"id": x["entity_id"], "nome": x["attributes"]["friendly_name"], "celulares": ["mobile_app_x"]} for x in two]):
            with self.assertRaisesRegex(S.house_assist.HomeError, "Há mais de uma pessoa com esse nome: Maria Clara, Maria Eduarda. Diga qual."):
                S.send_message_note("Maria", "Oi", ana)
        for to, error in (("Dora", "Dora não é uma pessoa da casa. As pessoas: Ana, Beto, Caio."), ("caio", "Caio não tem celular para receber avisos")):
            with self.assertRaisesRegex(S.house_assist.HomeError, error):
                S.send_message_note(to, "oi", ana)
        with mock.patch.object(S, "people_with_phone", lambda force=False: [{"id": "person.ana", "nome": "Ana", "usuario": "u", "celulares": ["mobile_app_x"]}]), \
                self.assertRaisesRegex(S.house_assist.HomeError, "Nenhuma outra pessoa"):
            S.send_message_note("a casa toda", "oi", ana)
        def falls(force=False):
            raise OSError("fora")
        with mock.patch.object(S, "people_with_phone", falls), self.assertRaisesRegex(S.house_assist.HomeError, "Não consegui ver as pessoas"):
            S.send_message_note("Beto", "oi", ana)
        self.ha(refusal=("mobile_app_celular_do_beto",))
        with self.assertRaisesRegex(S.house_assist.HomeError, "não aceitou o recado"):
            S.send_message_note("Beto", "oi", ana)
        # pela ferramenta, com a casa ligada: grava (espera o sim) e leva quem pediu
        S.save_config({"casa": True})
        self.ha()
        S.save_config({"casa": True})
        f = S.TOOL_DEF.find("casa_avisar")
        self.assertTrue(f["grava"])
        self.assertEqual(S.TOOL_DEF.use(f, {"para": "Beto", "mensagem": "Oi"}, ana, "CorrerIA"), ("Recado enviado para Beto: «Oi».", False))
        self.assertEqual(S.TOOL_DEF.use(f, {"para": "Dora", "mensagem": "Oi"}, ana, "CorrerIA")[1], True)

    def test_os_celulares_de_cada_pessoa(self):
        self.ha()
        P = {p["nome"]: p["celulares"] for p in S.people_with_phone()}
        self.assertEqual(P, {"Ana": ["mobile_app_aparelho_exemplo"], "Beto": ["mobile_app_celular_do_beto"], "Caio": []},
                         "pelo nome do aparelho do app Home Assistant; o roteador não é celular")
        self.assertIn('"device_tracker.celular_da_ana"', self.requested_model)
        self.assertEqual(self.j("/api/rondas")[1]["aviso"], {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True},
                                                                       {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False},
                                                                       {"id": "person.caio", "nome": "Caio", "celular": False, "eu": False}]})

    def test_as_pessoas_com_a_cor_da_cronologia(self):
        """A `cor` de cada pessoa vem do `pessoas` do share/cronologia/integracao.json, achada pelo nome (o inteiro ou, senão, o primeiro nome que só
        uma tem); sem achar, sem cor."""
        self.ha()
        folder = os.path.join(S.SHARE_DIR, "cronologia")
        os.makedirs(folder, exist_ok=True)
        file = os.path.join(folder, "integracao.json")
        before = Path(file).read_text(encoding="utf-8") if os.path.exists(file) else None
        self.addCleanup(lambda: remove(file) if before is None else Path(file).write_text(before, encoding="utf-8"))
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "pessoas": [{"nome": "Ana Souza", "pet": False, "cor": "rosa"}, {"nome": "BETO", "pet": False, "cor": "azul"},
                                                        {"nome": "Rex", "pet": True, "cor": "ouro"}]}, f)
        self.assertEqual([p.get("cor") for p in S.people_of_notice("u-ana")["pessoas"]], ["rosa", "azul", None])

    def test_sem_o_modelo_vale_o_id_do_rastreador(self):
        for model in (None, "não é lista"):
            self.ha(model=model)
            P = {p["nome"]: p["celulares"] for p in S.people_with_phone(True)}
            self.assertEqual(P, {"Ana": ["mobile_app_roteador"], "Beto": ["mobile_app_celular_do_beto"], "Caio": []}, model)
        from integrations import notify_correria as notices
        self.assertIsNone(notices.devices("{"))
        self.assertEqual(notices.devices([["device_tracker.x", None, []], "lixo"]), {"device_tracker.x": None})
        self.assertEqual(phone_notice.phones(["device_tracker.x"], {"mobile_app_x"}, {"device_tracker.x": None}), [], "um rastreador sem aparelho não é celular")
        # O navegador que recebe os avisos no site do CorrerIA é um rastreador que o Home Assistant não conhece
        site = "device_tracker.site_a1b2c3d4"
        self.assertEqual(phone_notice.phones([site], {"mobile_app_site_a1b2c3d4"}, {site: None}), ["mobile_app_site_a1b2c3d4"])
        self.assertEqual(phone_notice.slug("Relógio  do Davi"), "relogio_do_davi")
        self.assertEqual((notices.app_title("CorrerIA · Oi"), notices.app_title("")), ("CorrerIA · Oi", "CorrerIA"))

    def test_fora_do_home_assistant(self):
        self.assertEqual(S.people_with_phone(), [])
        self.assertIsNone(S.notify_rounds())
        self.assertEqual(self.j("/api/ronda/testar", {}), (400, {"erro": "Você não é uma pessoa da casa no Home Assistant."}))

    def test_o_horario_e_quem_recebe(self):
        self.assertEqual((S.load_config()["ronda_hora"], S.load_config()["ronda_para"]), ("09:00", []))
        self.assertEqual(self.j("/api/config", {"ronda_hora": "07:30", "ronda_para": ["person.ana", "person.ana", "person.beto"]})[0], 200)
        e = self.j("/api/estado")[1]["rondas"]
        self.assertEqual((e["hora"], e["para"]), ("07:30", ["person.ana", "person.beto"]))
        for bad_value in ("7:30", "07:15", "24:00", "", None):
            self.assertEqual(self.j("/api/config", {"ronda_hora": bad_value}), (400, {"erro": "O horário vale de meia em meia hora (09:00, 09:30…)."}), bad_value)
        for bad_value in ("person.ana", ["ana"], [1], ["person.x"] * 31):
            self.assertEqual(self.j("/api/config", {"ronda_para": bad_value})[1]["erro"], "Quem recebe: escolha pessoas da casa.")
        self.assertEqual(S.load_config()["ronda_hora"], "07:30")

    def test_cada_ronda_tem_o_seu_prazo(self):
        """O prazo é de cada ronda; uma sem cômodo com o aviso ligado conta também quando nunca foi feita, e o texto do aviso diz de qual ronda é."""
        from datetime import datetime, timedelta
        self.home()
        self.assertEqual(S.load_config()["ronda_prazos"], {"casa": 30}, "só a Ronda da casa começa com aviso")
        self.assertEqual(self.j("/api/config", {"ronda_prazo": {"ronda": "nao_existe", "dias": 10}})[0], 400)
        self.assertEqual(self.j("/api/config", {"ronda_prazo": {"ronda": "compras", "dias": 999}})[0], 400)
        st, e = self.j("/api/config", {"ronda_prazo": {"ronda": "compras", "dias": 7}})
        self.assertEqual((st, e["rondas"]["prazos"], e["rondas"]["avisar_dias"]), (200, {"casa": 30, "compras": 7}, 30))
        behind = S.check_rounds()
        self.assertEqual([(a["ronda"], a["onde"], a["dias"], a["prazo"]) for a in behind], [("compras", "", None, 7)], "nunca feita, com o aviso ligado")
        self.assertEqual(S.notice_text(behind), "Ronda de compras: ainda não foi feita.")
        self.assertEqual(self.j("/api/estado")[1]["rondas"]["atrasados"], ["Ronda de compras"])
        self.assertEqual(self.j("/api/estado")[1]["rondas"]["atrasados_de"], [{"ronda": "compras", "onde": ""}])
        for rid, where, days in (("compras", "", 9), ("casa", "Sala", 40), ("casa", "Cozinha", 2)):
            with mock.patch.object(S, "now_iso", lambda d=days: (datetime.now() - timedelta(days=d)).isoformat(timespec="seconds")):
                S.note_round(rid, where, {"nome": "Ana"}, 3)
        behind = S.check_rounds()
        self.assertEqual([(a["ronda"], a["onde"]) for a in behind], [("casa", "Sala"), ("compras", "")])
        self.assertEqual(S.notice_text(behind), "Sala está sem ronda há mais de 30 dias. Ronda de compras: sem fazer há mais de 7 dias.")
        self.assertEqual(S._notice_title(behind), "Rondas")
        # A ferramenta correria_rondas (a IA do WhatsApp, da tela e o MCP): a última vez de cada uma e as atrasadas
        t = S.rounds_text()
        self.assertIn("- Ronda da casa (por cômodo; aviso a cada 30 dias): Sala há 40 dias; Cozinha há 2 dias", t)
        self.assertIn("- Ronda de compras (aviso a cada 7 dias): há 9 dias", t)
        self.assertIn("Atrasadas: Ronda da casa (Sala); Ronda de compras.", t)
        f = S.TOOL_DEF.find("correria_rondas")
        self.assertEqual((f["grava"], S.TOOL_DEF.use(f, {}, {"nome": "Ana"}, "WhatsApp")), (False, (t, False)))
        r = self.j("/api/rondas")[1]
        self.assertEqual((r["ultimas_de"], r["prazos"]), ({"casa": {"Sala": 40, "Cozinha": 2}, "compras": {"": 9}}, {"casa": 30, "compras": 7}))
        # o prazo de antes (ronda_dias) continua valendo como o da Ronda da casa; 0 desliga só a dela
        self.assertEqual(self.j("/api/config", {"ronda_dias": 0})[1]["rondas"]["prazos"], {"casa": 0, "compras": 7})
        self.assertEqual([(a["ronda"], a["onde"]) for a in S.check_rounds()], [("compras", "")])
        self.assertEqual(self.j("/api/config", {"ronda_prazo": {"ronda": "compras", "dias": 0}})[1]["rondas"]["atrasados"], [])

    def test_avisa_uma_vez_por_dia_no_horario(self):
        from datetime import datetime
        self.home()
        self.ha()
        self.delay("Sala", 40)
        self.delay("Cozinha", 2)
        S.save_config({"ronda_hora": "09:30", "ronda_para": ["person.ana", "person.caio"], "ronda_aviso": True})
        self.sent_posts.clear()
        today = datetime.now().replace(hour=9, minute=0)
        self.assertIsNone(S.notify_rounds(today), "antes do horário, nada")
        self.assertEqual(self.gone_notices(), [])
        self.assertEqual(S.notify_rounds(today.replace(minute=30)), 1)
        self.assertEqual(self.gone_notices(), [("/services/notify/mobile_app_aparelho_exemplo", {
            "title": "CorrerIA · 🧭 Ronda da casa", "message": "Sala está sem ronda há mais de 30 dias.",
            "data": {"tag": "correria-ronda", "group": "correria-rondas", "channel": "Rondas", "notification_icon": "mdi:lightning-bolt",
                     "url": "/app/abc_correria", "clickAction": "/app/abc_correria"}})], "só para os celulares de quem recebe")
        self.assertIsNone(S.notify_rounds(today.replace(hour=15)), "uma vez por dia")
        S.STATE["ronda_avisado"] = None  # o app reiniciou: o arquivo lembra
        self.assertIsNone(S.notify_rounds(today.replace(hour=16)))
        self.assertEqual(len(self.gone_notices()), 1)
        self.assertEqual([x["onde"] for x in S.rounds_history()], ["Sala", "Cozinha"], "o histórico continua no arquivo")
        S.note_round("casa", "Sala", {"nome": "Ana"}, 10)
        self.assertEqual(S.read_json(S.ROUNDS_FILE)["avisado"], today.strftime("%Y-%m-%d"), "e anotar uma ronda não esquece o aviso do dia")

    def test_os_modulos_ainda_subindo_nao_gastam_o_aviso_do_dia(self):
        """A casa religou depois do horário: sem os módulos, nada parecia atrasado, e o dia ficava sem o aviso."""
        from datetime import datetime, timedelta
        self.home()
        self.ha()
        self.addCleanup(S.STATE.update, ronda_tentando=None)
        self.delay("Sala", 40)
        S.save_config({"ronda_hora": "09:30", "ronda_para": ["person.ana"], "ronda_aviso": True})
        self.sent_posts.clear()
        base = datetime.now().replace(hour=9, minute=30, second=0)
        with mock.patch.object(type(S.TOOL_DEF), "has", return_value=False):
            self.assertEqual(S.notify_rounds(base), 0)
        self.assertEqual(S.notify_rounds(base + timedelta(minutes=10)), 1)
        self.assertIsNone(S.notify_rounds(base + timedelta(minutes=30)), "uma vez por dia")

    def test_o_aviso_que_falhou_tenta_de_novo(self):
        """O Home Assistant fora do ar no minuto do aviso deixava o dia sem ele; agora tenta a cada 10 minutos, por até 2 horas."""
        from datetime import datetime, timedelta
        self.home()
        self.ha()
        self.addCleanup(S.STATE.update, ronda_tentando=None)
        self.delay("Sala", 40)
        S.save_config({"ronda_hora": "09:30", "ronda_para": ["person.ana"], "ronda_aviso": True})
        self.sent_posts.clear()
        base = datetime.now().replace(hour=9, minute=30, second=0)
        at = lambda n: base + timedelta(minutes=n)
        with mock.patch.object(S, "ha_post", side_effect=OSError("502")):
            self.assertEqual(S.notify_rounds(at(0)), 0)
            self.assertIsNone(S.notify_rounds(at(1)), "não insiste a cada minuto")
        with mock.patch.object(S, "people_with_phone", side_effect=OSError("502")):
            self.assertEqual(S.notify_rounds(at(10)), 0)
        with mock.patch.object(S, "people_with_phone", return_value=[{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": []}]):
            self.assertEqual(S.notify_rounds(at(20)), 0, "acabou de ligar: os celulares ainda não apareceram")
        self.assertEqual(S.notify_rounds(at(30)), 1, "o Home Assistant voltou")
        self.assertIsNone(S.notify_rounds(at(40)), "uma vez por dia")
        self.assertEqual(len(self.gone_notices()), 1)
        S._remove_datum(S.ROUNDS_FILE)
        self.delay("Sala", 40)
        S.STATE["ronda_avisado"] = None
        with mock.patch.object(S, "ha_post", side_effect=OSError("502")):
            self.assertEqual([n for n in range(200) if S.notify_rounds(at(n)) is not None], list(range(0, 121, 10)), "2 horas depois, só amanhã")

    def test_sem_atrasado_sem_quem_recebe_ou_desligado_nao_avisa(self):
        from datetime import datetime
        self.home()
        self.ha()
        half_day = datetime.now().replace(hour=12, minute=0)
        S.save_config({"ronda_para": ["person.ana"], "ronda_aviso": True})
        self.assertEqual(S.notify_rounds(half_day), 0, "nenhum cômodo atrasado")
        S.STATE["ronda_avisado"] = None
        S._remove_datum(S.ROUNDS_FILE)
        self.delay()
        S.save_config({"ronda_para": []})
        self.assertIsNone(S.notify_rounds(half_day), "ninguém recebe")
        S.save_config({"ronda_para": ["person.ana"], "ronda_aviso": False})
        self.assertIsNone(S.notify_rounds(half_day), "1.57.1: o Avisar no celular desligado")
        self.assertEqual(self.j("/api/config", {"ronda_aviso": "sim"})[1]["erro"], "O aviso das rondas liga ou desliga.")
        S.save_config({"ronda_para": ["person.ana"], "ronda_aviso": True, "ronda_dias": 0})
        self.assertIsNone(S.notify_rounds(half_day), "aviso desligado")
        self.assertEqual(self.gone_notices(), [])

    def test_testar_no_meu_celular(self):
        self.ha()
        self.assertEqual(self.j("/api/ronda/testar", {}), (200, {"ok": True, "celulares": 1}))
        c, x = self.gone_notices()[-1]
        self.assertEqual((c, x["title"], x["data"]["tag"]), ("/services/notify/mobile_app_aparelho_exemplo", "CorrerIA · 🧭 Ronda da casa", "correria-ronda-teste"))
        self.HDR = dict(self.HDR, **{"X-Remote-User-Id": "u-caio"})
        self.assertEqual(self.j("/api/ronda/testar", {}), (400, {"erro": "Nenhum celular seu recebe os avisos."}))
        self.HDR = dict(self.HDR, **{"X-Remote-User-Id": "u-ninguem"})
        self.assertEqual(self.j("/api/ronda/testar", {}), (400, {"erro": "Você não é uma pessoa da casa no Home Assistant."}))

    def test_o_home_assistant_recusa(self):
        self.ha(refusal=("/notify/",))
        self.assertEqual(self.j("/api/ronda/testar", {}), (400, {"erro": "O Home Assistant não aceitou o aviso."}))
        with mock.patch.object(S, "ha_get", mock.Mock(side_effect=OSError("fora"))):
            S._phones_cache.update(t=0, v=None)
            self.assertEqual(S.people_of_notice("u-ana"), {"erro": "Não consegui ver as pessoas da casa."})


class TestStages1125(unittest.TestCase):
    """As etapas dos números de cada app (a ferramenta indicadores), das Rotinas esquecidas, dos Anexos, do Escolher a marca e das Novidades dos
    jogos, e a Revisão do mês. Cada uma some com o app, a ferramenta ou o recurso desligado."""
    NEW_LIST = ("puladas", "esquecidas", "remedio_atraso", "boleto", "atrasadas_sobem", "velhas", "diario", "abre_sem_escrita", "checklists",
             "renda", "cartao", "caixa", "sem_marca", "repor_14", "novidades_jogos", "parados_od", "quero_velho", "saude_casa", "piorou_casa")

    class _ToolDef:
        def __init__(self, ids, item_list):
            self._ids, self.apps = ids, type("Apps", (), {"item_list": lambda s: item_list})()

        def every_one(self):
            return [{"id": i} for i in self._ids]

        def use(self, f, args, person, client):  # o inventario_resumo sem as opções (o InventarIA de antes)
            return "{}", None

    @staticmethod
    def _ids_of(*rids):
        out = set()
        for rid in rids:
            for e in rounds.DEFAULT[rid]["etapas"]:
                out.update(rounds.needs_all(e))
        return out

    def _disp(self, ids, item_list):
        return {r["id"]: [e["id"] for e in r["etapas"]] for r in rounds.available(self._ToolDef(ids, item_list))}

    def test_sem_os_aparelhos_da_casa(self):
        """No site sem o Home Assistant, a ronda dos aparelhos some, e o tempo não diz que vem dele."""
        item_list = [{"app": a, "nome": a, "ferramentas": "/f", "recursos": {}} for a in ("cronologia", "inventario", "resolvia")]
        ids = self._ids_of(*rounds.DEFAULT)
        self.assertIn("aparelhos", self._disp(ids, item_list))
        without = self._disp(ids - {"casa_estado", "casa_comando", "casa_historico", "casa_manutencao"}, item_list)
        self.assertNotIn("aparelhos", without)
        for r in rounds.available(self._ToolDef(ids - {"casa_estado", "casa_comando", "casa_historico", "casa_manutencao"}, item_list)):
            self.assertNotIn("Home Assistant", [r["resumo"]] + [e["app"] for e in r["etapas"]], r["id"])

    def test_as_etapas_e_a_revisao_do_mes(self):
        by_id = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        for eid in self.NEW_LIST:
            e = by_id[eid]
            self.assertTrue(e["pedido"] and e.get("se_tem"), eid)
            self.assertIn(e["grupo"], rounds.EMPTY, "cada grupo novo diz o que não achou")
        self.assertEqual(rounds.empty("revisao", "diario", 0), "O diário está em dia.")
        self.assertEqual(rounds.empty("revisao", "puladas", 2), "2 rotinas puladas demais no CronologIA.")
        self.assertEqual({k: by_id[k].get("so_com") for k in ("remedio_atraso", "boleto", "atrasadas_sobem", "novidades_jogos")},
                         {"remedio_atraso": "cronologia.remedios", "boleto": "cronologia.contas", "atrasadas_sobem": "resolvia.prazos",
                          "novidades_jogos": "odisseia.jogos"})
        rv = rounds.DEFAULT["revisao"]
        self.assertEqual((rv["nome"], rv["onde"], [e["id"] for e in rv["etapas"]][:3]), ("Revisão do mês", None, ["saude_casa", "piorou_casa", "caixa"]))
        self.assertEqual(rounds.needs_all(rounds.stage_of("revisao", "puladas")), ("cronologia_editar_compromisso", "cronologia_rotinas_esquecidas"))
        # e nas rondas em que cabem
        for rid, after, ids in (("semana", "semana", ["velhas", "atrasadas_sobem"]), ("financas", "previsao", ["caixa", "renda", "cartao"]),
                                 ("anotacoes", "parados", ["diario", "abre_sem_escrita", "checklists"]), ("lazer", "quero_ler", ["novidades_jogos", "parados_od", "quero_velho"])):
            et = [e["id"] for e in rounds.DEFAULT[rid]["etapas"]]
            self.assertEqual(et[et.index(after) + 1:et.index(after) + 1 + len(ids)], ids, rid)

    def test_some_com_o_que_esta_desligado(self):
        ids = self._ids_of("revisao", "lazer", "compras", "financas")
        apps_ = ("cronologia", "resolvia", "memoria", "gerencia", "economia", "inventario", "odisseia")
        item_list = [{"app": a, "ferramentas": [1]} for a in apps_]
        d = self._disp(ids, item_list)
        self.assertEqual(d["revisao"], [e["id"] for e in rounds.DEFAULT["revisao"]["etapas"] if e["id"] != "consumiveis_semana"],
                         "sem o resumo do InventarIA, sem os consumíveis (a garantia de antes vale)")
        off = {"cronologia": {"remedios": False, "contas": False}, "resolvia": {"prazos": False}, "economia": {"online": False, "repor": False},
                "odisseia": {"jogos": False}}
        d2 = self._disp(ids, [dict(a, recursos=off.get(a["app"], {})) for a in item_list])
        every_one = [x for v in d2.values() for x in v]
        for eid in ("remedio_atraso", "boleto", "atrasadas_sobem", "novidades_jogos"):
            self.assertNotIn(eid, every_one, eid)
        for eid in ("sem_marca", "repor_14"):  # O EconomIA faz as duas com o Online e a Reposição desligados
            self.assertIn(eid, every_one, eid)
        self.assertIn("puladas", d2["revisao"], "as outras ficam")
        # sem a ferramenta, sem a etapa: sem as Rotinas esquecidas (uma CronologIA de antes), sem as puladas e as esquecidas
        d3 = self._disp(ids - {"cronologia_rotinas_esquecidas", "correria_indicadores_da_casa"}, item_list)
        self.assertFalse({"puladas", "esquecidas", "saude_casa", "piorou_casa"} & set(d3["revisao"]))
        # só a etapa daqui (os números da casa), a Revisão não aparece
        self.assertNotIn("revisao", self._disp({"correria_indicadores_da_casa"}, item_list))

    def test_1_125_1_os_argumentos_de_verdade_e_as_garantias(self):
        """O odisseia_buscar só tem quero e visto (os parados vêm do indicadores e do
        resumo); o cronologia_anexos lê um item de cada vez (sem o item, a lista dos que têm anexos); e a Garantias vencendo
        diz a nota fiscal ou a garantia anexada (InventarIA 1.180.0), segue o recursos garantia e está também na Ronda do mês."""
        pa = rounds.stage_of("lazer", "parados_od")
        self.assertEqual(rounds.needs_all(pa), ("odisseia_marcar", "odisseia_indicadores", "odisseia_resumo"))
        self.assertNotIn("odisseia_buscar", pa["pedido"])
        self.assertNotIn("em andamento:", pa["pedido"])
        bo = rounds.stage_of("financas", "boleto")["pedido"]
        self.assertIn("cronologia_anexos sem o item", bo)
        self.assertIn("no máximo 6, use cronologia_anexos com o item", bo)
        ga = rounds.stage_of("mes", "garantias")
        self.assertIn("inventario_anexos, use-a com o id de cada um (no máximo 6)", ga["pedido"])
        et = [e["id"] for e in rounds.DEFAULT["mes"]["etapas"]]
        self.assertEqual(et[et.index("itens") + 1], "garantias")
        self.assertTrue(all(len(e["pedido"] or "") <= rounds.MAX_REQUEST for r in rounds.DEFAULT.values() for e in r["etapas"]))
        # o recursos garantia do InventarIA manda: false tira a etapa, true põe (mesmo sem o resumo do InventarIA dizer)
        self.assertEqual(rounds.with_resources({"garantia"}, [{"app": "inventario", "recursos": {"garantia": False}}]), set())
        self.assertEqual(rounds.with_resources(set(), [{"app": "inventario", "recursos": {"garantia": True}}]), {"garantia"})
        ids = self._ids_of("mes")
        item_list = [{"app": a, "ferramentas": [1]} for a in ("cronologia", "resolvia", "memoria", "gerencia", "economia", "inventario", "odisseia")]
        self.assertIn("garantias", self._disp(ids, item_list)["mes"])
        without = [dict(a, recursos={"garantia": False}) if a["app"] == "inventario" else a for a in item_list]
        self.assertNotIn("garantias", self._disp(ids, without)["mes"])

if __name__ == "__main__":
    unittest.main()


class TestSummary(TestPhoneNotice):
    """O Resumo do dia e o da semana no celular e na Conversa."""

    def prepare(self, response="- 09:00 Dentista\n- **Luz** vence hoje", pending=None, error=None):
        from datetime import datetime
        self.ha()
        self.home()
        self.requests = []
        for file in (S.SUMMARIES_FILE,):
            remove(file)  # o servidor de um teste anterior ainda pode tê-lo aberto (WinError 32)
        self.addCleanup(lambda: os.path.exists(S.SUMMARIES_FILE) and os.remove(S.SUMMARIES_FILE))
        S.STATE["resumo_dia"] = None
        self.addCleanup(S._write_screen, "u-beto", [])

        def answer(hist, person, channel, client, **k):
            self.requests.append((hist[-1]["texto"], person, channel, client))
            if error:
                raise S.ia.AiError(error)
            return {"resposta": response, "pendente": pending or [], "apps": ["CronologIA"]}
        p = mock.patch.object(S.AGENT, "answer", answer)
        p.start()
        self.addCleanup(p.stop)
        self.monday, self.sunday = datetime(2026, 11, 30, 7, 31), datetime(2026, 11, 29, 8, 0)

    def test_desligado_de_inicio_e_o_que_vale(self):
        self.prepare()
        c = S.load_config()
        self.assertEqual((c["resumo"], c["resumo_semana"], c["resumo_hora"], c["resumo_para"]), (False, False, "07:30", []))
        self.assertIsNone(S.notify_summary(self.monday))
        for body, error in (({"resumo": "sim"}, "liga ou desliga"), ({"resumo_semana": 1}, "liga ou desliga"), ({"resumo_hora": "7:10"}, "meia em meia hora"),
                            ({"resumo_para": ["ana"]}, "Quem recebe"), ({"resumo_para": "person.ana"}, "Quem recebe")):
            with self.assertRaisesRegex(ValueError, error):
                S.save_config(body)
        S.save_config({"resumo": True, "resumo_hora": "08:00", "resumo_para": ["person.ana", "person.ana"]})
        _st, e = self.j("/api/estado")
        self.assertEqual(e["resumo"], {"dia": True, "semana": False, "hora": "08:00", "para": ["person.ana"]})
        self.assertIsNone(S.notify_summary(self.monday), "07:31: ainda não é a hora")
        self.assertEqual(self.requests, [])

    def test_o_resumo_do_dia_vai_para_o_celular_e_para_a_conversa(self):
        self.prepare()
        S.save_config({"resumo": True, "resumo_semana": True, "resumo_para": ["person.ana", "person.caio"]})
        self.assertEqual(S.notify_summary(self.monday), 1)
        self.assertEqual(len(self.requests), 1, "segunda: só o do dia; um pedido para a casa")
        text, person, channel, client = self.requests[0]
        self.assertTrue(text.startswith("Monte o resumo de hoje da casa"))
        self.assertIn("não proponha mudança nenhuma", text)
        self.assertEqual((person["nome"], channel, client), ("a casa", "correria", "CorrerIA"))
        (full_path, body), = self.gone_notices()
        self.assertEqual(full_path, "/services/notify/mobile_app_aparelho_exemplo")
        self.assertEqual((body["title"], body["message"]), ("CorrerIA · ☀️ Resumo do dia", "- 09:00 Dentista\n- Luz vence hoje"))
        self.assertEqual((body["data"]["tag"], body["data"]["channel"], body["data"]["group"]), ("correria-resumo-dia", "Resumo", "correria-resumo"))
        m = S.conversation_screen("u-ana")[-1]
        self.assertEqual((m["papel"], m["texto"], m["resumo"]), ("ia", "*Resumo do dia*\n- 09:00 Dentista\n- *Luz* vence hoje", "dia"))
        self.assertEqual(S.conversation_screen("u-caio")[-1]["resumo"], "dia", "sem celular, o resumo fica na Conversa dele")
        self.assertIsNone(S.notify_summary(self.monday), "uma vez por dia")
        S.STATE["resumo_dia"] = None
        self.assertIsNone(S.notify_summary(self.monday), "o app reiniciou: o arquivo diz que já foi")
        self.assertEqual(len(self.requests), 1)

    def test_no_domingo_vai_tambem_o_da_semana(self):
        self.prepare()
        S.save_config({"resumo_semana": True, "resumo_para": ["person.ana"]})
        self.assertIsNone(S.notify_summary(self.monday), "só o da semana ligado: segunda não tem")
        S.save_config({"resumo": True})
        self.assertEqual(S.notify_summary(self.sunday), 2)
        self.assertEqual([p[0][:26] for p in self.requests], ["Monte o resumo de hoje da ", "Monte o resumo da semana d"])
        self.assertEqual([c["title"] for _, c in self.gone_notices()], ["CorrerIA · ☀️ Resumo do dia", "CorrerIA · 🗓️ Resumo da semana"])
        self.assertEqual([m["resumo"] for m in S.conversation_screen("u-ana")], ["dia", "semana"])

    def test_o_que_falhou_na_hora_tenta_de_novo(self):
        """A IA ou o Home Assistant fora do ar no minuto do resumo deixava o dia sem ele. Agora tenta a cada 10 minutos, por até 2 horas, com o texto
        que a IA já escreveu e só para quem ainda não recebeu."""
        from datetime import timedelta
        at = lambda n: self.monday + timedelta(minutes=n)
        in_chat = lambda: len([m for m in S.conversation_screen("u-ana") if m.get("resumo")])
        # a IA fora do ar, e de volta
        self.prepare(error="fora do ar")
        S.save_config({"resumo": True, "resumo_para": ["person.ana"]})
        self.assertEqual(S.notify_summary(at(0)), 0)
        self.assertIsNone(S.notify_summary(at(9)), "não insiste a cada minuto")
        self.assertEqual((len(self.requests), in_chat()), (1, 0))
        with mock.patch.object(S.AGENT, "answer", lambda *a, **k: self.requests.append(a) or {"resposta": "- 09:00 Dentista"}):
            self.assertEqual(S.notify_summary(at(10)), 1)
            self.assertIsNone(S.notify_summary(at(20)), "mandado: só amanhã")
        self.assertEqual((len(self.requests), len(self.gone_notices()), in_chat()), (2, 1, 1))
        # o Home Assistant fora do ar na hora de mandar, e o app reiniciado no meio: o mesmo texto, sem outra chamada à IA
        self.prepare()
        S._write_screen("u-ana", [])
        with mock.patch.object(S, "ha_post", side_effect=OSError("502")):
            self.assertEqual(S.notify_summary(at(0)), 0)
        self.assertEqual(in_chat(), 1, "na Conversa, já está")
        S.STATE["resumo_dia"] = None
        self.assertEqual(S.notify_summary(at(10)), 1)
        self.assertEqual((len(self.requests), len(self.gone_notices()), in_chat()), (1, 1, 1))
        self.assertEqual((S.read_json(S.SUMMARIES_FILE)["texto"], "tentando" in S.read_json(S.SUMMARIES_FILE)), ("- 09:00 Dentista\n- *Luz* vence hoje", False))
        # o Home Assistant fora do ar o tempo todo: tenta por 2 horas, e só amanhã de novo
        self.prepare()
        with mock.patch.object(S, "people_with_phone", side_effect=OSError("502")):
            self.assertEqual([n for n in range(200) if S.notify_summary(at(n)) is not None], list(range(0, 121, 10)))
        self.assertIsNone(S.notify_summary(at(300)))
        self.assertEqual(self.requests, [], "sem ter a quem mandar, não chama a IA")
        # uma resposta que não serve (propôs uma mudança) não é uma falha: não gasta outra chamada
        self.prepare(pending=[{"ferramenta": "resolvia_criar_tarefa"}])
        self.assertEqual(S.notify_summary(at(0)), 0)
        self.assertIsNone(S.notify_summary(at(10)))
        self.assertEqual(len(self.requests), 1)

    def test_1_158_um_erro_no_meio_nao_chama_a_ia_o_dia_inteiro(self):
        """As conversas que não abrem (e sem versão boa) não guardam o resumo: o celular recebe assim mesmo, uma vez só. E um erro
        que ninguém previu conta como falha: tenta por 2 horas, não o dia inteiro."""
        from datetime import timedelta
        at = lambda n: self.monday + timedelta(minutes=n)

        def clear():
            remove(S.CONVERSATIONS_FILE)
            for a in bad(S, "conversas.json"):
                remove(os.path.join(S.DATA_DIR, a))
            S.DID_NOT_OPEN_LIST.clear()
            S.forget_return()  # o aviso ficava na Conversa dos testes seguintes
        remove(S.DATABASE.backup)  # a cópia do dia que outro teste fez é uma versão boa
        self.prepare()
        S.save_config({"resumo": True, "resumo_para": ["person.ana"]})
        self.addCleanup(clear)
        S.record("recebida", "Ana", "bom dia")
        spoil(S, "conversas.json")
        with mock.patch.object(S.backups, "list_items", return_value=[]):
            self.assertEqual(S.notify_summary(at(0)), 1)
            self.assertIsNone(S.notify_summary(at(10)), "mandado: só amanhã")
        self.assertEqual((len(self.requests), len(self.gone_notices())), (1, 1))
        clear()
        self.prepare()
        with mock.patch.object(S, "generate_summary", side_effect=KeyError("um erro do programa")) as g:
            self.assertEqual([n for n in range(0, 600, 5) if S.notify_summary(at(n)) is not None], list(range(0, 121, 10)))
        self.assertEqual(g.call_count, 13)

    def test_a_resposta_que_nao_serve_nao_vira_aviso(self):
        for k in ({"pending": [{"ferramenta": "resolvia_criar_tarefa"}]}, {"response": ""}, {"response": S.ia.FAILED_MSG[0]}, {"error": "fora do ar"}):
            self.prepare(**k)
            S.save_config({"resumo": True, "resumo_para": ["person.ana"]})
            self.assertEqual(S.notify_summary(self.monday), 0, k)
            self.assertEqual(self.gone_notices(), [], k)
            self.assertEqual(S.conversation_screen("u-ana"), [], k)
        self.prepare()
        S.save_config({"resumo": True, "resumo_para": ["person.dora"]})
        self.assertEqual(S.notify_summary(self.monday), 0, "quem recebe não é mais da casa: nem chama a IA")
        self.assertEqual(self.requests, [])
        with mock.patch.object(S.TOOL_DEF, "has", lambda: False):
            self.assertIsNone(S.generate_summary("dia"), "sem app com ferramentas")

    def test_testar_no_meu_celular(self):
        self.prepare()
        st, r = self.j("/api/resumo/testar", {})
        self.assertEqual((st, r["ok"], r["celulares"], r["texto"]), (200, True, 1, "- 09:00 Dentista\n- *Luz* vence hoje"))
        self.assertEqual(len(self.gone_notices()), 1)
        self.assertEqual(S.conversation_screen("u-ana")[-1]["resumo"], "dia")
        with mock.patch.object(S, "generate_summary", lambda t: None):
            self.assertEqual(self.j("/api/resumo/testar", {}), (400, {"erro": "A IA não montou o resumo agora. Confira se há um módulo ligado e a IA do Home Assistant, e tente de novo."}))
        self.ha(refusal=("aparelho_ex",))
        self.assertEqual(self.j("/api/resumo/testar", {})[1], {"erro": "O Home Assistant não aceitou o aviso."})
        for hdr, error in (({"X-Remote-User-Id": "u-caio"}, "Nenhum celular"), ({"X-Remote-User-Id": "u-x"}, "não é uma pessoa da casa")):
            st, r = request_url(self.url + "/api/resumo/testar", "POST", {}, hdr)
            self.assertEqual(st, 400)
            self.assertIn(error, json.loads(r)["erro"])


class TestPurchaseInvoice(Base):
    """A foto de uma nota de compra vai para a IA com as ferramentas (o gasto no GerencIA e os itens no EconomIA)."""

    def test_a_nota_vai_para_a_ia_com_as_ferramentas(self):
        photo = dict(tool_def("ler_arquivo"), anexo=["image/jpeg"])
        self.enable("economia", "EconomIA", [photo, tool_def("comprei", writes=True)], {})
        g = self.enable("gerencia", "GerencIA", [tool_def("lancar", writes=True)], {})
        with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), encoding="utf-8") as f:
            d = json.load(f)
        d.update(rota="/api/integracao/conversa", anexos=["image/jpeg"])
        with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.assertTrue(g)
        self.assertTrue(S.photo_for_tool("Nota fiscal do mercado, lança o gasto", "image/jpeg"))
        self.assertTrue(S.photo_for_tool("a notinha de hoje", "image/jpeg"))
        self.assertFalse(S.photo_for_tool("fatura do cartão para pagar", "image/jpeg"), "a fatura continua com quem lê")
        parts = []
        with mock.patch.object(S.AGENT, "call_ai", lambda instr, *a, **k: parts.append(instr) or {"resposta": "ok"}), mock.patch.object(S.AGENT, "simulated", False):
            S.AGENT.answer([{"papel": "eu", "texto": "a nota do mercado"}], {"id": "", "nome": "Ana"}, "correria", "CorrerIA", photo="nota.jpg, foto")
        self.assertIn("economia_ler_arquivo com nota true", parts[0])
        self.assertIn("gerencia_lancar (uma despesa com o total", parts[0])


class TestStages139(unittest.TestCase):
    """As etapas com as ferramentas novas dos apps."""

    def test_as_etapas_novas_e_onde_ficam(self):
        E = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        for eid in ("consumiveis_semana", "assinaturas_uso", "recursos", "equip_sem_manut", "premio", "premio_entregue"):
            self.assertIn(eid, E)
        self.assertEqual(rounds.needs_all(E["consumiveis_semana"]), ("inventario_buscar_itens", "economia_por_na_lista"))
        self.assertIn("acaba_em_dias 7", E["consumiveis_semana"]["pedido"])
        self.assertEqual(rounds.needs_all(E["assinaturas_uso"]), ("gerencia_encerrar_fixo", "gerencia_cadastros", "odisseia_buscar"))
        self.assertIn("por_servico true", E["assinaturas_uso"]["pedido"])
        self.assertEqual(rounds.needs_all(E["recursos"]), ("inventario_buscar_recursos", "inventario_recursos"))
        self.assertNotEqual(E["premio"]["grupo"], E["premio_entregue"]["grupo"], "o prêmio já definido (TOTAL 0) não tira a pergunta do Entregue")
        P = {r: [e["id"] for e in rounds.DEFAULT[r]["etapas"]] for r in rounds.DEFAULT}
        self.assertEqual(P["casa"][P["casa"].index("manut") + 1], "equip_sem_manut")
        self.assertIn("assinaturas_uso", P["financas"])
        self.assertIn("assinaturas_uso", P["lazer"])
        self.assertEqual(P["patrimonio"][-3:], ["novidades_conferir", "garantias", "recursos"])
        # Mais cinco, cada uma no seu grupo
        for eid, needs, round_ in (("repor_sozinho", ("economia_repor", "economia_reposicao", "inventario_buscar_itens"), "compras"), ("sai_hoje", ("odisseia_resumo",), "noite"),
                                    ("energia_ontem", ("casa_historico",), "aparelhos"), ("dicas", ("gerencia_dicas",), "financas"),
                                    ("novidades_conferir", ("inventario_conferir_novidades", "inventario_novidades"), "patrimonio")):
            self.assertEqual(rounds.needs_all(E[eid]), needs)
            self.assertIn(eid, P[round_], eid)
        self.assertEqual(len({E[x]["grupo"] for x in ("repor_sozinho", "sai_hoje", "energia_ontem", "dicas", "novidades_conferir")}), 5)
        self.assertEqual(P["compras"][P["compras"].index("acabando") + 1], "repor_sozinho")
        self.assertIn("casa_historico com tipo energia e dia ontem", rounds.request("aparelhos", "energia_ontem", "", [], 3, 11))
        self.assertEqual(rounds.empty("noite", "sai_hoje", 0), "Nada sai hoje.")
        # numa ronda por cômodo, a etapa que lê dois apps passa o cômodo aos dois (o criar_compromisso não filtra)
        p = rounds.request("casa", "equip_sem_manut", "Sala", [], 7, 17)
        self.assertEqual(p.count("do cômodo «Sala» (o campo comodo)"), 2)
        self.assertNotIn("cômodo «»", rounds.request("aparelhos", "equip_sem_manut", "", [], 9, 10))
        self.assertIn("/mais/recompensas", rounds.open_("semana", "premio", "", {"cronologia": "/app/x"})["href"])
        self.assertEqual((rounds.empty("semana", "premio", 0), rounds.empty("semana", "premio_entregue", 2)),
                         ("O prêmio do período já está definido.", "2 prêmios para entregar no CronologIA."))
        # os que acabam, pelo acaba_em_dias (o app faz a conta)
        self.assertIn("acaba_em_dias 30", rounds.stage_of("casa", "cons_acabando")["pedido"])
        self.assertIn("acaba_em_dias 15", rounds.stage_of("compras", "acabando")["pedido"])


class TestStages141(unittest.TestCase):
    """Onze etapas, cada uma no seu grupo, com a linha de quando não há nada."""
    NEW_LIST = {"tempo_hoje": ("dia", ("casa_tempo", "cronologia_editar_compromisso")), "casa_em_dia": ("aparelhos", ("casa_manutencao", "resolvia_criar_tarefa")),
             "subiu": ("financas", ("gerencia_comparar_meses",)), "projecao": ("financas", ("gerencia_projecao",)),
             "promocao": ("compras", ("economia_historico_precos",)), "precos_hoje": ("compras", ("economia_buscar_agora", "economia_lista")),
             "memoria_ia": ("mes", ("correria_esquecer", "correria_lembrancas")),
             "pendencias": ("semana", ("resolvia_relatorio",)), "garantias": ("patrimonio", ("inventario_buscar_itens",)),
             "ver_hoje": ("lazer", ("odisseia_sugerir",))}

    def test_onde_ficam_e_o_que_pedem(self):
        E = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        P = {r: [e["id"] for e in v["etapas"]] for r, v in rounds.DEFAULT.items()}
        for eid, (round_, needs) in self.NEW_LIST.items():
            self.assertEqual(rounds.needs_all(E[eid]), needs, eid)
            self.assertIn(eid, P[round_], eid)
            self.assertTrue(E[eid]["se_tem"], eid)
            self.assertNotEqual(rounds.empty(round_, eid, 0), "", eid)
        self.assertEqual(len({E[x]["grupo"] for x in self.NEW_LIST}), len(self.NEW_LIST), "cada uma no seu grupo: o TOTAL 0 de uma não tira outra")
        self.assertIn("subiu", P["mes"])
        # A etapa Fora do padrão (GerencIA 1.97.0), no grupo dela, antes do O que mais subiu
        self.assertEqual((rounds.needs_all(E["fora_do_padrao"]), E["fora_do_padrao"]["grupo"], E["fora_do_padrao"]["se_tem"]), (("gerencia_fora_do_padrao",), "Fora do padrão", True))
        self.assertEqual(P["financas"][P["financas"].index("fora_do_padrao") + 1], "subiu")
        self.assertEqual(rounds.empty("financas", "fora_do_padrao", 0), "Nenhum gasto fora do padrão neste mês.")
        self.assertIn("ver_hoje", P["noite"])
        self.assertEqual(P["compras"][P["compras"].index("ofertas") + 1:][:3], ["promocao", "cupons", "precos_hoje"])
        self.assertEqual(rounds.empty("patrimonio", "garantias", 0), "Nenhuma garantia acaba nos próximos dois meses.")
        self.addCleanup(rounds.build, {})  # as paradas saíram da ronda da semana: ficam numa que a pessoa montou
        rounds.build({"rondas": {"mparadas": {"nome": "Paradas", "onde": False, "etapas": [{"id": "paradas", "de": "mais.paradas"}]}}})
        self.assertEqual(rounds.empty("mparadas", "paradas", 3), "3 tarefas paradas no ResolvIA.")
        self.assertIn("garantia_em_dias 60", rounds.request("patrimonio", "garantias", "", [], 3, 14))
        self.assertIn("na_lista_ha_dias 30", rounds.request("mparadas", "paradas", "", [], 1, 1))


class TestStages149(unittest.TestCase):
    """As etapas do que entrou nos apps hoje."""
    NEW_LIST = {"a_venda": ("patrimonio", ("inventario_marcar_vendido", "inventario_vendas")),
             "vendidos_lancar": ("financas", ("inventario_receber_venda", "inventario_vendas")),
             "fipe": ("patrimonio", ("inventario_editar_item", "inventario_fipe", "inventario_buscar_itens")),
             "cotacoes": ("patrimonio", ("gerencia_conferir_agora", "gerencia_investimentos")), "previsao": ("mes", ("gerencia_previsao_mes",)),
             "conta_luz": ("financas", ("gerencia_conta_de_luz", "casa_estado")), "combustivel": ("viagem", ("economia_combustivel", "resolvia_criar_tarefa")),
             "quero_ler": ("lazer", ("odisseia_marcar",)), "rotinas_atrasadas": ("dia", ("cronologia_mudar_dia", "cronologia_resumo"))}

    def test_onde_ficam_e_o_que_pedem(self):
        E = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        P = {r: [e["id"] for e in v["etapas"]] for r, v in rounds.DEFAULT.items()}
        groups = {}
        for e in rounds.MORE["mais"]["etapas"]:
            groups.setdefault(e["grupo"], []).append(e["id"])
        for eid, (round_, needs) in self.NEW_LIST.items():
            self.assertEqual(rounds.needs_all(E[eid]), needs, eid)
            self.assertIn(eid, P[round_], eid)
            self.assertTrue(E[eid]["se_tem"], eid)
            self.assertEqual(groups[E[eid]["grupo"]], [eid], f"{eid}: o grupo só dele")
            self.assertNotEqual(rounds.empty(round_, eid, 0), "", eid)
        self.assertEqual(rounds.empty("dia", "rotinas_atrasadas", 0), "Nenhuma rotina atrasada.")
        self.assertEqual(rounds.empty("lazer", "quero_ler", 2), "2 livros no OdisseIA.")
        self.assertEqual(E["fipe"]["so_com"], "bens")
        # o benefício novo vem logo depois dos Benefícios, no mesmo grupo e sem pedido (só pergunta)
        self.assertEqual(P["financas"][P["financas"].index("beneficios") + 1], "beneficio_novo")
        self.assertIsNone(rounds.request("financas", "beneficio_novo", "", [], 3, 14))
        self.assertEqual(P["viagem"][P["viagem"].index("contas_viagem") + 1], "cambio_viagem")
        self.assertIn("combustivel", P["semana"])
        self.assertEqual(P["mes"][P["mes"].index("subiu") + 1], "previsao")
        self.assertIn("vendidos_lancar", P["patrimonio"])
        self.assertIn("recebimento_no_gerencia false", rounds.request("financas", "vendidos_lancar", "", [], 3, 14))


class TestStages179(unittest.TestCase):
    """As metas, os gastos por categoria, quem faz o quê, o dia fixo e os lembretes de hoje, cada uma no seu grupo e nas rondas onde fazem sentido."""
    NEW_LIST = {"metas": (("financas",), ("gerencia_metas",)), "gastos_mes": (("financas",), ("gerencia_gastos_mes",)),
             "por_pessoa": (("semana", "mes"), ("resolvia_por_pessoa",)), "dia_fixo": (("mes",), ("resolvia_editar_tarefa", "resolvia_repeticoes")),
             "lembretes_hoje": (("dia", "anotacoes"), ("memoria_editar_bloco", "memoria_lembretes_hoje"))}

    def test_onde_ficam_e_o_que_pedem(self):
        E = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        P = {r: [e["id"] for e in v["etapas"]] for r, v in rounds.DEFAULT.items()}
        groups = {}
        for e in rounds.MORE["mais"]["etapas"]:
            groups.setdefault(e["grupo"], []).append(e["id"])
        for eid, (rs, needs) in self.NEW_LIST.items():
            self.assertEqual(rounds.needs_all(E[eid]), needs, eid)
            for r in rs:
                self.assertIn(eid, P[r], (eid, r))
                self.assertNotEqual(rounds.empty(r, eid, 0), "", eid)
            self.assertTrue(E[eid]["se_tem"], eid)
            self.assertEqual(groups[E[eid]["grupo"]], [eid, "dividir"] if eid == "por_pessoa" else [eid], f"{eid}: o grupo só dele (a Dividir pergunta em cima do que a Quem faz o quê leu)")
            p = E[eid]["pergunta"]
            self.assertEqual((p.count("?"), p.endswith("?"), "," in p, " ou " in p), (1, True, False, False), p)
        self.assertEqual(E["dia_fixo"]["pergunta"], "Alguma tarefa deveria voltar sempre no mesmo dia?")
        self.assertEqual(rounds.empty("semana", "por_pessoa", 2), "2 pessoas com tarefa no ResolvIA.")
        self.assertEqual(rounds.empty("dia", "lembretes_hoje", 0), "Nenhum bloco abre hoje.")
        self.assertEqual(P["financas"][P["financas"].index("beneficio_novo") + 1:][:3], ["metas", "gastos_mes", "fora_do_padrao"])
        self.assertEqual(P["mes"][P["mes"].index("repete") + 1:][:2], ["por_pessoa", "dia_fixo"])
        self.assertIn("repetir_semana", rounds.request("mes", "dia_fixo", "", [], 3, 14))


class TestHours1106(Base):
    """O Salário por hora do GerencIA 1.150.0 nas rondas, só com ele ligado e pronto lá (o Horas trabalhadas nos novos do correria.json)."""

    def gerencia(self, hour_list):
        self.enable("gerencia", "GerencIA", [tool_def("horas"), tool_def("lancar_horas", writes=True)], {"horas": "Horas de dezembro: 16 h."})
        if hour_list:
            file = os.path.join(S.SHARE_DIR, "gerencia", "correria.json")
            with open(file, encoding="utf-8") as f:
                d = json.load(f)
            d["novos"] = [{"tipo": "despesa", "nome": "Despesa", "ic": "minus"}, {"tipo": "horas", "nome": "Horas trabalhadas", "ic": "clock"}]
            with open(file, "w", encoding="utf-8") as f:
                json.dump(d, f)

    def stages(self, rid):
        return next(([e["id"] for e in r["etapas"]] for r in self.j("/api/rondas")[1]["rondas"] if r["id"] == rid), None)

    def test_onde_ficam_e_o_que_pedem(self):
        E = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        P = {r: [e["id"] for e in v["etapas"]] for r, v in rounds.DEFAULT.items()}
        for eid in ("horas_hoje", "horas_mes"):
            self.assertEqual((rounds.needs_all(E[eid]), E[eid]["so_com"]), (("gerencia_lancar_horas", "gerencia_horas"), "horas"), eid)
            p = E[eid]["pergunta"]
            self.assertEqual((p.count("?"), p.endswith("?"), "," in p, " ou " in p), (1, True, False, False), p)
        self.assertEqual(P["noite"][P["noite"].index("remedio_hoje") + 1], "horas_hoje")
        self.assertEqual(P["financas"][P["financas"].index("recebidos") + 1:][:2], ["reembolsos", "horas_mes"])
        self.assertEqual(P["semana"][P["semana"].index("atrasadas") + 1], "horas_mes")
        self.assertTrue(E["horas_hoje"]["se_tem"])
        self.assertFalse(E["horas_mes"].get("se_tem"), "mesmo sem horas no mês, a pergunta vale")
        self.assertEqual((rounds.empty("noite", "horas_hoje", 0), rounds.empty("financas", "horas_mes", 0), rounds.empty("financas", "horas_mes", 3)),
                         ("As horas de hoje já estão lançadas.", "Nenhuma hora lançada neste mês.", "3 dias com horas no GerencIA."))
        self.assertIn("Use gerencia_horas e conte", rounds.request("noite", "horas_hoje", "", [], 5, 9))
        self.assertIn("gerencia_lancar_horas", rounds.context("noite", "horas_hoje", ""))

    def test_so_com_o_salario_por_hora_ligado(self):
        self.gerencia(hour_list=False)
        self.assertIsNone(self.stages("noite"), "sem o Salário por hora, a noite não tem etapa do GerencIA")
        self.assertNotIn("horas", rounds.app_options(S.TOOL_DEF))
        self.gerencia(hour_list=True)
        self.assertEqual(self.stages("noite"), ["horas_hoje"])
        self.assertEqual(self.stages("financas"), ["horas_mes"])
        self.assertIn("horas", next(r for r in self.j("/api/rondas")[1]["rondas"] if r["id"] == "noite")["opcoes"])
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "noite"})
        self.assertEqual((st, r["ronda"]["ativa"]["id"]), (200, "noite"))
        self.assertIn("Quantas horas você trabalhou hoje?", r["mensagens"][-1]["texto"])
        self.j("/api/ronda", {"acao": "sair"})


class TestTools148(Base):
    """As opções, o editor das rondas e o backup também pela IA."""

    def setUp(self):
        super().setUp()
        S._remove_datum(S.MINE_FILE)
        S.build_rounds()
        self.addCleanup(lambda: (S._remove_datum(S.MINE_FILE), S.build_rounds()))
        self.home()
        self.fn = dict((d["nome"], f) for d, f, *_ in S.TOOL_DEF.own)

    def test_opcoes_e_mudar_opcoes(self):
        o = json.loads(self.fn["opcoes"]({}, None))
        self.assertEqual((o["casa"], o["apagar_conversas_dias"], o["resumo_do_dia"], o["pessoas_da_casa"]), (True, 30, False, ["Ana", "Beto"]))
        t = self.fn["mudar_opcoes"]({"resumo_do_dia": True, "horario_resumo": "08:00", "resumo_para": ["ana"], "rondas_para": ["todos"],
                                      "apagar_conversas_dias": 90, "recolher_minutos": 5, "casa": False}, None)
        self.assertEqual(t, "Opções mudadas: a Casa desligada; o Resumo do dia ligado; as conversas paradas saem em 90 dias; "
                            "a Conversa recolhe em 5 min na Tela cheia; o Resumo às 08:00; o Resumo para Ana; o aviso das rondas para Ana, Beto.")
        c = S.load_config()
        self.assertEqual((c["resumo"], c["resumo_hora"], c["resumo_para"], c["ronda_para"], c["casa"]),
                         (True, "08:00", ["person.ana"], ["person.ana", "person.beto"], False))
        self.assertIn("nunca saem", self.fn["mudar_opcoes"]({"apagar_conversas_dias": 0, "casa": True, "resumo_para": []}, None))
        self.assertEqual(json.loads(self.fn["opcoes"]({}, None))["resumo_para"], [])
        # O mesmo Outro da tela pela IA: qualquer número da faixa; fora dela, a resposta diz qual é, e nada muda
        self.assertEqual(self.fn["mudar_opcoes"]({"apagar_conversas_dias": 45, "recolher_minutos": 25}, None),
                         "Opções mudadas: as conversas paradas saem em 45 dias; a Conversa recolhe em 25 min na Tela cheia.")
        for args, error in (({"apagar_conversas_dias": 3651}, "De 1 a 3650 dias, ou 0"), ({"apagar_conversas_dias": "45"}, "De 1 a 3650 dias"),
                           ({"recolher_minutos": 0}, "De 1 a 120 minutos"), ({"recolher_minutos": 121, "apagar_conversas_dias": 7}, "De 1 a 120 minutos")):
            with self.assertRaisesRegex(ValueError, error):
                self.fn["mudar_opcoes"](args, None)
        o = json.loads(self.fn["opcoes"]({}, None))
        self.assertEqual((o["apagar_conversas_dias"], o["recolher_minutos"]), (45, 25))
        self.assertIn("saem em 1 dia.", self.fn["mudar_opcoes"]({"apagar_conversas_dias": 1}, None))
        p = S.CHANGE_OPTIONS_F["entrada"]["properties"]
        self.assertEqual([(p[k]["type"], p[k]["minimum"], p[k]["maximum"]) for k in ("apagar_conversas_dias", "recolher_minutos")], [("integer", 0, 3650), ("integer", 1, 120)])
        for args, error in (({}, "Nada a mudar"), ({"resumo_para": ["Zeca"]}, "não achei «Zeca»"), ({"resumo_para": "Ana"}, "uma lista"),
                           ({"horario_rondas": "08:15"}, "meia em meia"), ({"casa": "sim"}, "true ou false")):
            with self.assertRaisesRegex(ValueError, error):
                self.fn["mudar_opcoes"](args, None)
        # A chave do aviso das rondas no celular
        self.assertEqual(self.fn["mudar_opcoes"]({"aviso_das_rondas": True}, None), "Opções mudadas: o aviso das rondas no celular ligado.")
        self.assertTrue(json.loads(self.fn["opcoes"]({}, None))["aviso_das_rondas"])

    def test_etapas_prontas_e_ver_ronda(self):
        t = self.fn["etapas_prontas"]({}, None)
        self.assertIn("- casa.item_novo · InventarIA · Itens › Novo: «Chegou algum item novo?»", t)
        self.assertNotIn("CronologIA", t, "só as dos apps ligados")
        self.assertIn("(o módulo ou a opção dele está desligado)", self.fn["etapas_prontas"]({"todas": True, "app": "cronologia"}, None))
        self.assertTrue(self.fn["etapas_prontas"]({"busca": "farmácia"}, None).startswith("1 etapa pronta"))
        self.assertEqual(self.fn["etapas_prontas"]({"busca": "nada disso"}, None), "Nenhuma etapa pronta com isso entre os módulos ligados.")
        v = self.fn["ver_ronda"]({"ronda": "da casa"}, None)
        self.assertTrue(v.startswith("Ronda da casa (código casa; pronta; por cômodo; aviso a cada 30 dias):"), v)
        self.assertIn("8. item_novo · InventarIA · Itens › Novo: «Chegou algum item novo?»", v)
        with self.assertRaisesRegex(ValueError, "Não achei a ronda «da lua»"):
            self.fn["ver_ronda"]({"ronda": "da lua"}, None)

    def test_criar_mudar_e_apagar_uma_ronda(self):
        ed = self.fn["editar_ronda"]
        t = ed({"acao": "nova", "nome": "Ronda da manhã", "etapas": [{"etapa": "casa.feita"}, {"etapa": "compras.lista", "pergunta": "Falta café?"}],
                "avisar_dias": 7}, None)
        self.assertEqual(t, "Ronda criada: Ronda da manhã (2 etapas). Aviso: a cada 7 dias.")
        rid, r = S._find_round("manhã")
        self.assertEqual(([e["id"] for e in r["etapas"]], r["etapas"][1]["pergunta"], S.load_config()["ronda_prazos"][rid]), (["feita", "lista"], "Falta café?", 7))
        t = ed({"acao": "mudar", "ronda": "da manhã", "tirar": ["Concluir"], "adicionar": [{"etapa": "casa.farmacia"}],
                "mudar_etapas": [{"etapa": "lista", "pergunta": "Falta pão?"}], "nome": "Ronda cedo"}, None)
        self.assertEqual(t, "Ronda mudada: Ronda cedo (2 etapas).")
        v = self.fn["ver_ronda"]({"ronda": rid}, None)
        self.assertIn("criada por você", v)
        self.assertIn("1. lista · EconomIA · Lista › O que falta: «Falta pão?»", v)
        self.assertIn("2. farmacia · EconomIA · Compras › Farmácia", v)
        self.assertEqual(ed({"acao": "mudar", "ronda": rid, "avisar_dias": 0}, None), "Sem aviso.")
        for args, error in (({"acao": "mudar", "ronda": rid}, "Nada a mudar"),
                           ({"acao": "mudar", "ronda": rid, "tirar": ["Voar"]}, "não tem a etapa «Voar»"),
                           ({"acao": "mudar", "ronda": rid, "mudar_etapas": [{"etapa": "casa.pet"}]}, "para pôr, use adicionar"),
                           ({"acao": "mudar", "ronda": rid, "adicionar": [{"etapa": "Novo"}]}, "Mais de uma etapa pronta se chama «Novo»"),
                           ({"acao": "mudar", "ronda": rid, "adicionar": [{"etapa": "casa.voar"}]}, "Não achei a etapa «casa.voar»"),
                           ({"acao": "mudar", "ronda": rid, "mudar_etapas": [{"etapa": "lista", "pergunta": "Falta pão"}]}, "pergunta"),
                           ({"acao": "voltar_ao_original", "ronda": rid}, "criada por você"),
                           ({"acao": "apagar", "ronda": "casa"}, "vem pronta"),
                           ({"acao": "voltar_ao_original", "ronda": "casa"}, "já está como veio"),
                           ({"acao": "nova", "nome": "X", "etapas": [{"etapa": "casa.feita"}]}, "nome")):
            with self.assertRaisesRegex(ValueError, error):
                ed(args, None)
        self.assertEqual(ed({"acao": "apagar", "ronda": "Ronda cedo"}, None), "Ronda apagada: Ronda cedo.")
        self.assertNotIn(rid, S.rounds.ROUNDS)
        # uma ronda pronta mudada volta ao original
        self.assertEqual(ed({"acao": "mudar", "ronda": "casa", "tirar": ["arrumar"]}, None), f"Ronda mudada: Ronda da casa ({len(S.rounds.DEFAULT['casa']['etapas']) - 1} etapas).")
        self.assertIn("pronta, mudada por você", self.fn["ver_ronda"]({"ronda": "casa"}, None))
        with self.assertRaisesRegex(ValueError, "voltar_ao_original"):
            ed({"acao": "apagar", "ronda": "casa"}, None)
        self.assertEqual(ed({"acao": "voltar_ao_original", "ronda": "casa"}, None), "De volta ao original: Ronda da casa.")
        self.assertEqual(len(S.rounds.ROUNDS["casa"]["etapas"]), len(S.rounds.DEFAULT["casa"]["etapas"]))

    def test_fazer_backup(self):
        t = self.fn["fazer_backup"]({}, None)
        self.assertRegex(t, r"^Backup salvo em share/correria/backups/correria-.+\.zip\.$")
        self.assertIn(t.split("/")[-1][:-1], os.listdir(S.BACKUPS_DIR))
        with mock.patch.object(S.backups, "stash", side_effect=OSError(28, "Sem espaço")):
            with self.assertRaisesRegex(ValueError, "Sem espaço"):
                self.fn["fazer_backup"]({}, None)


class TestOptions150(Base):

    def setUp(self):
        super().setUp()
        self.home()
        self.fn = dict((d["nome"], f) for d, f, *_ in S.TOOL_DEF.own)

    def test_de_inicio_desligadas_e_a_casa_que_ja_usava(self):
        os.remove(S.CONFIG_FILE)
        c = S.load_config()
        self.assertEqual((c["cheia"], c["rondas_on"], c["ia_on"]), (False, False, True), "a Tela cheia e as Rondas desligadas; a IA ligada")
        e = S.app_state()
        self.assertEqual((e["cheia"], e["ia_on"], e["rondas"]["ligado"], e["rondas"]["escolha"]), (False, True, False, False))
        S.migrate_options()
        uncooked = S.read_json(S.CONFIG_FILE)
        self.assertEqual((uncooked["cheia"], uncooked["rondas_on"]), (False, False), "uma casa nova: desligadas")
        os.remove(S.CONFIG_FILE)
        S.migrate_options()
        self.assertFalse(os.path.exists(S.CONFIG_FILE), "sem config, nada a migrar")
        # uma casa que já usava: mexeu no Recolher (a Tela cheia) e já fez uma ronda
        S.write_config({"recolher": 5})
        S.write_file(S.ROUNDS_FILE, json.dumps({"historico": [{"ronda": "casa", "onde": "Sala", "em": "2026-11-20T10:00:00"}]}))
        S.migrate_options()
        c = S.load_config()
        self.assertEqual((c["cheia"], c["rondas_on"]), (True, True))
        S.save_config({"cheia": False})
        S.migrate_options()
        self.assertFalse(S.load_config()["cheia"], "uma vez só: a escolha de depois fica")
        S._remove_datum(S.ROUNDS_FILE)
        S.write_config({"quadro": {"ligado": False}, "ronda_prazos": {"casa": 15}})
        S.migrate_options()
        self.assertEqual((S.load_config()["cheia"], S.load_config()["rondas_on"]), (True, True), "o Quadro mexido e um aviso de ronda ligado")
        S.write_config({"ronda_dias": 0, "ronda_prazos": {}})
        S.migrate_options()
        self.assertFalse(S.load_config()["rondas_on"], "sem ronda feita nem aviso")
        with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
            S.save_config({"rondas_on": "sim"})

    def test_rondas_desligadas_somem_de_tudo(self):
        S.save_config({"rondas_on": False})
        st, r = self.j("/api/ronda", {"acao": "iniciar", "ronda": "casa", "onde": "Sala"})
        self.assertEqual((st, r["erro"]), (400, "As rondas estão desligadas: ligue em Mais › Configurações › Opções."))
        self.assertEqual(self.fn["rondas"]({}, None), S.DISABLED_ROUNDS)
        for name, args in (("etapas_prontas", {}), ("ver_ronda", {"ronda": "casa"}), ("editar_ronda", {"acao": "apagar", "ronda": "casa"})):
            with self.assertRaisesRegex(ValueError, "As Rondas estão desligadas"):
                self.fn[name](args, None)
        k = "wa:" + S.whatsapp.canonical("5511999990001")
        S.ACTIVE_ROUNDS[k] = {"id": "casa", "i": 0, "etapas": [], "onde": "Sala", "em": time.time()}
        self.assertIsNone(S.whatsapp_round("5511999990001", {"nome": "Ana"}, "ronda"), "no WhatsApp, «ronda» segue para a IA")
        self.assertNotIn(k, S.ACTIVE_ROUNDS)
        self.assertEqual(S.check_rounds(), [], "nenhuma ronda atrasada")
        self.assertIsNone(S.notify_rounds(), "nenhum aviso")
        t = self.fn["mudar_opcoes"]({"rondas": True, "tela_cheia": True}, None)
        self.assertEqual(t, "Opções mudadas: a Tela cheia ligada; as Rondas ligadas.")
        o = json.loads(self.fn["opcoes"]({}, None))
        self.assertEqual((o["rondas"], o["tela_cheia"], o["usar_ia"]), (True, True, True))
        self.assertIn("os sensores desligados", self.fn["mudar_opcoes"]({"sensores": False}, None))

    def test_sem_a_ia(self):
        S.save_config({"ia_on": False})
        self.assertFalse(S.enabled_rounds(), "as Rondas leem os apps com a IA")
        self.assertFalse(S.app_state()["rondas"]["ligado"])
        st, r = self.j("/api/conversa", {"texto": "Oi"})
        self.assertEqual((st, r["erro"]), (400, S.AI_DISABLED))
        S.save_config({"resumo": True, "resumo_para": ["person.ana"]})
        with mock.patch.object(S, "TOKEN", "t"):
            self.assertIsNone(S.notify_summary(), "sem a IA, nenhum resumo")
        sent = []
        with mock.patch.object(S, "submit", lambda wa, src, person, text, app, buttons=None: sent.append(text)), \
                mock.patch.object(S, "answer_question", lambda *a: self.fail("não pergunta à IA")):
            S.answer_text(None, "5511999990001", {"nome": "Ana", "id": "person.ana"}, "Quanto gastei?")
        self.assertEqual(sent, [S.AI_DISABLED], "no WhatsApp, a resposta diz que a IA está desligada")
        self.assertIn("A IA do CorrerIA está desligada", S.AI_DISABLED)
        self.assertFalse(json.loads(self.fn["opcoes"]({}, None))["usar_ia"])


class TestStages1117(unittest.TestCase):
    """O Procurar dos benefícios dos cartões e o O mês fecha, só no Adicionar etapa, o Simular carrinho na Ronda de compras e as Tarefas para apagar na
    Ronda do mês."""
    NEW_LIST = {"beneficios_cartoes": (None, None, ("gerencia_procurar_beneficios",)),
             "mes_fecha": (None, None, ("gerencia_mes_fecha", "gerencia_previsao_mes")),
             "carrinho": ("compras", "roteiro", ("economia_carrinho",)),
             "apagar_tarefas": ("mes", "dia_fixo", ("resolvia_apagar_tarefas", "resolvia_tarefas"))}

    def test_onde_ficam_e_o_que_pedem(self):
        E = {e["id"]: e for e in rounds.MORE["mais"]["etapas"]}
        P = {r: [e["id"] for e in v["etapas"]] for r, v in rounds.DEFAULT.items()}
        for eid, (r, before, needs) in self.NEW_LIST.items():
            self.assertEqual(rounds.needs_all(E[eid]), needs, eid)
            if r:
                self.assertEqual(P[r][P[r].index(before) + 1], eid, (eid, r))
                self.assertEqual(rounds.stage_of(r, eid)["de"], f"mais.{eid}")
            p = E[eid]["pergunta"]
            self.assertEqual((p.count("?"), p.endswith("?"), "," in p, " ou " in p), (1, True, False, False), p)
            self.assertIn(needs[0], E[eid]["depois"], "depois da resposta, a ferramenta que muda")
        # os dois ajustes que se faz uma vez só ficam numa ronda que a pessoa montou
        self.addCleanup(rounds.build, {})
        rounds.build({"rondas": {"majustes": {"nome": "Ajustes", "onde": False, "etapas": [{"id": x, "de": f"mais.{x}"} for x in ("beneficios_cartoes", "mes_fecha")]}}})
        # as que só perguntam (o pedido vem da etapa de antes, no mesmo grupo)
        self.assertIsNone(rounds.request("majustes", "beneficios_cartoes", "", [], 1, 2))
        self.assertIsNone(rounds.request("compras", "carrinho", "", [], 11, 11))
        self.assertEqual((E["carrinho"]["grupo"], E["carrinho"]["se_tem"]), ("Onde comprar", True), "sem loja com preço, nem pergunta")
        self.assertEqual(E["beneficios_cartoes"]["grupo"], "Benefícios")
        self.assertNotIn("se_tem", E["beneficios_cartoes"], "sem benefício guardado é quando mais vale procurar")
        # as que leem
        self.assertIn("gerencia_previsao_mes", rounds.request("majustes", "mes_fecha", "", [], 2, 2))
        self.assertIn("na_lista_ha_dias 90", rounds.request("mes", "apagar_tarefas", "", [], 15, 21))
        self.assertEqual(rounds.empty("mes", "apagar_tarefas", 0), "Nenhuma tarefa parada há mais de três meses.")
        self.assertEqual(rounds.empty("mes", "apagar_tarefas", 2), "2 tarefas paradas há mais de três meses no ResolvIA.")
        self.assertEqual(rounds.empty("majustes", "mes_fecha", 0), "Não consegui ver quando o mês do caixa fecha.")
        self.assertIn("resolvia_apagar_tarefas", rounds.context("mes", "apagar_tarefas", ""))
        # as de antes continuam no lugar
        self.assertEqual(P["financas"][P["financas"].index("beneficio_novo") + 1:][:3], ["metas", "gastos_mes", "fora_do_padrao"])
        self.assertEqual(P["mes"][P["mes"].index("repete") + 1:][:2], ["por_pessoa", "dia_fixo"])

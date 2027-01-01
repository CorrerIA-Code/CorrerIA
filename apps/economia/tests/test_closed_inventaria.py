"""O InventarIA fechado (uma atualização, o Home Assistant subindo). Vale o que ele disse por último; a compra e o Desfazer esperam e vão quando ele
abre; e o que se compra anotando por lá recomeça a Reposição daqui. Casa de teste inventada."""
import datetime
import json
import os
import unittest
import urllib.parse
import urllib.request
import unittest.mock as mock

from support import Scenario
from test_api_flows import Server
from test_purchases import InventariaFalso, home

TODAY = "2026-11-02"
AFTER = "O InventarIA não respondeu: a compra fica guardada e vai para lá depois."
CREAM = {"id": "con-001", "nome": "Creme de mãos", "categoria": "Higiene", "duracao_dias": 180, "dura_ate": "2026-10-30"}
STACK = {"id": "con-002", "nome": "Pilhas AA", "categoria": "Pilhas", "duracao_dias": 60, "dura_ate": "2026-11-20"}


class Closed(Scenario):
    def setUp(self):
        super().setUp()
        S = self.S
        self.day = TODAY
        S.today_br = lambda: self.day
        S.INV_PAUSE = 0
        self.inv = InventariaFalso([dict(CREAM), dict(STACK)])
        self.inv.extra = {"gostos": [{"nome": "Sabonete Rex", "gosto": "amei"}], "odiados": [{"tipo": "marca", "nome": "Zeta"}]}
        self.inv.turns_on(S)
        self.addCleanup(self.inv.closes)

    def were(self):
        """O que chegou ao InventarIA: [(a ação, o corpo)]."""
        return [(p["caminho"].rsplit("/", 1)[1], p["corpo"]) for p in self.inv.requests]

    def queue(self):
        return [(x["acao"], x["corpo"]) for x in self.S._inv_queue()]

    def until(self, name="Creme de mãos"):
        return next(c.get("dura_ate") for c in self.S.consumiveis_inventaria()["itens"] if c["nome"] == name)

    def test_1_166_0_a_compra_desfeita_pelo_correria(self):
        """O consumível do InventarIA volta ao Dura até de antes, e só ele."""
        S = self.S
        S.BOUGHT_BEFORE.clear()
        self.config(**home())
        name = "Creme de mãos"
        c = S.load_config()
        c["lista"] = [{"produto": name, "compras": []}]
        S.write_config(c)
        S.use_tool("comprei", {"produto": name}, "CorrerIA")
        self.assertEqual(S.use_tool("comprei", {"produto": name, "desfazer": True}, "CorrerIA"), f"Desfeita a compra de {name}: volta a faltar.")
        self.assertEqual(self.were(), [("comprado", {"nome": "Creme de mãos"}), ("desfazer", {"nome": "Creme de mãos", "dura_ate": "2026-10-30"})])

    def test_vale_o_que_ele_disse_por_ultimo(self):
        S = self.S
        self.config(**home())
        before = S.consumiveis_inventaria()
        self.assertEqual((before["aviso"], [c["nome"] for c in before["itens"]]), ("", ["Creme de mãos", "Pilhas AA"]))
        self.inv.is_muted = True
        now = S.consumiveis_inventaria()
        self.assertEqual((now["itens"], now["gostos"], now["aviso"]), (before["itens"], before["gostos"], "O InventarIA não respondeu."))
        self.assertEqual(S.home_tastes(wait=True)["odiados"], [{"tipo": "marca", "nome": "Zeta"}], "a marca odiada segue fora das ofertas")
        self.assertEqual([c["nome"] for c in S._stored_consumables()], ["Creme de mãos", "Pilhas AA"])
        f = S.restock_sources()["inventario"]
        self.assertEqual((len(f["itens"]), f["aviso"]), (2, "O InventarIA não respondeu."), "as Opções dizem")
        self.day = "2026-11-09"
        self.assertEqual(len(S.consumiveis_inventaria()["itens"]), 2, "7 dias")
        self.day = "2026-11-10"
        self.assertEqual(S.consumiveis_inventaria(), {"itens": [], "aviso": "O InventarIA não respondeu."}, "depois, não vale mais")

    def test_lido_todo_dia_mesmo_sem_mudar_nada(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        with mock.patch.object(S, "_inv_store", wraps=S._inv_store) as g:
            S.consumiveis_inventaria()
            self.assertEqual(g.call_count, 0, "igual, no mesmo dia: nada a gravar")
            self.day = "2026-11-08"
            S.consumiveis_inventaria()
            self.assertEqual(g.call_count, 1)
        self.inv.is_muted, self.day = True, "2026-11-14"
        self.assertEqual(len(S.consumiveis_inventaria()["itens"]), 2, "conta do dia em que ele respondeu, não do dia em que mudou")

    def test_a_compra_espera_e_vai_quando_ele_abre(self):
        S = self.S
        self.config(**home())
        self.assertEqual(self.until(), "2026-10-30")
        self.inv.is_muted = True
        r = S.inventaria_comprado("Creme de mãos", 90)
        self.assertEqual(r, {"ok": False, "dura_ate": "2027-01-31", "aviso": AFTER}, "o Dura até daqui, até ele abrir: 90 dias da compra")
        self.assertEqual(self.until(), "2027-01-31", "e o que acabou sai do Acabando no InventarIA")
        self.assertEqual(S.running_out_consumables(S.load_config(), S._stored_consumables()), [])
        S.inventaria_comprado("Pilhas AA")
        self.assertEqual(self.until("Pilhas AA"), "2027-01-01", "sem a duração dita, a de lá: 60 dias")
        self.assertEqual(self.inv.requests, [])
        self.day, self.inv.is_muted = "2026-11-04", False
        self.inv.consumables[0]["dura_ate"] = "2027-01-31"
        self.assertEqual(self.until(), "2027-01-31")
        self.assertEqual(self.were(), [("comprado", {"nome": "Creme de mãos", "dias": 90, "em": TODAY}), ("comprado", {"nome": "Pilhas AA", "em": TODAY})],
                         "na ordem, com o dia da compra")
        self.assertEqual(self.queue(), [])
        S.consumiveis_inventaria()
        self.assertEqual(len(self.inv.requests), 2, "uma vez só")

    def test_no_mesmo_dia_vai_sem_o_dia_e_na_frente_da_compra_nova(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        S.inventaria_comprado("Creme de mãos")
        self.inv.is_muted = False
        self.assertEqual(S.inventaria_comprado("Pilhas AA"), {"ok": True, "dura_ate": "2027-05-02", "aviso": ""})
        self.assertEqual(self.were(), [("comprado", {"nome": "Creme de mãos"}), ("comprado", {"nome": "Pilhas AA"})])

    def test_calado_nao_espera_de_novo_a_cada_item(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted, S.INV_PAUSE = True, 60
        with mock.patch.object(S, "_inventaria_pede", wraps=S._inventaria_pede) as asks:
            for name in ("Creme de mãos", "Pilhas AA", "Creme de mãos"):
                self.assertEqual(S.inventaria_comprado(name)["aviso"], AFTER)
        self.assertEqual((asks.call_count, len(self.queue())), (1, 3), "três produtos de uma vez: um só espera por ele")

    def test_o_que_ele_recusa_sai_da_fila(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        S.inventaria_comprado("Creme de mãos")
        S.inventaria_comprado("Pilhas AA")
        self.inv.is_muted, self.inv.status = False, 500
        S.consumiveis_inventaria()
        self.assertEqual(len(self.queue()), 2, "ele abriu, mas não gravou: a fila espera")
        self.inv.status = 404
        S.consumiveis_inventaria()
        self.assertEqual(self.queue(), [], "não é mais um consumível de lá: não há o que esperar")
        self.assertEqual(S.inventaria_comprado("Pilhas AA"), {"ok": False, "aviso": ""})
        self.assertEqual(self.queue(), [])

    def test_desfazer_a_compra_que_nem_chegou(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        S.inventaria_comprado("Pilhas AA")
        S.inventaria_comprado("Creme de mãos")
        S.inventaria_comprado("Creme de mãos", 90)  # a duração escolhida depois, da mesma compra
        self.assertEqual(S.inventaria_desfazer("Creme de mãos", "2026-10-30"), {"ok": True, "dura_ate": "2026-10-30", "aviso": ""})
        self.assertEqual((self.until(), self.queue()), ("2026-10-30", [("comprado", {"nome": "Pilhas AA", "em": TODAY})]))
        self.inv.is_muted = False
        S.consumiveis_inventaria()
        self.assertEqual(self.were(), [("comprado", {"nome": "Pilhas AA"})], "o InventarIA nem fica sabendo")

    def test_desfazer_a_compra_que_foi_e_ficou_sem_resposta(self):
        """O InventarIA parou no meio: pode ter recebido a compra, e a atendia ao voltar, já desfeita aqui. O Desfazer vai atrás."""
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        strip = ("desfazer", {"nome": "Creme de mãos", "dura_ate": "2026-10-30", "em": TODAY, "se_chegou": True})
        self.inv.falls = True
        self.assertEqual(S.inventaria_comprado("Creme de mãos")["aviso"], AFTER)
        self.assertEqual((len(self.were()), S._inv_queue()[0]["saiu"]), (1, True))
        self.assertEqual(S.inventaria_desfazer("Creme de mãos", "2026-10-30"), {"ok": True, "dura_ate": "2026-10-30", "aviso": ""})
        self.assertEqual((self.until(), self.queue()), ("2026-10-30", [strip]))
        self.inv.falls = False
        S.consumiveis_inventaria()
        self.assertEqual((self.were()[-1], self.queue()), (("desfazer", {k: v for k, v in strip[1].items() if k != "em"}), []))
        # a que esperava e só ficou sem resposta ao ser mandada de novo; a que nem saiu daqui não leva o Desfazer
        self.inv.is_muted = True
        S.inventaria_comprado("Creme de mãos")
        self.assertNotIn("saiu", S._inv_queue()[0])
        self.inv.is_muted, self.inv.falls = False, True
        S.consumiveis_inventaria()
        S.consumiveis_inventaria()
        self.assertEqual([x.get("saiu") for x in S._inv_queue()], [True])
        S.inventaria_desfazer("Creme de mãos", "2026-10-30")
        self.assertEqual(self.queue(), [strip])
        S.write_json(S.INV_QUEUE, [])
        with mock.patch.object(S, "_NO_PROXY") as px:
            px.open.side_effect = S.urllib.error.URLError("conexão recusada")
            S.inventaria_comprado("Creme de mãos")
        self.assertNotIn("saiu", S._inv_queue()[0])
        S.inventaria_desfazer("Creme de mãos", "2026-10-30")
        self.assertEqual(self.queue(), [])

    def test_desfazer_so_a_segunda_compra_do_dia(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        S.inventaria_comprado("Creme de mãos", 30)
        S.inventaria_comprado("Creme de mãos", 90)
        S.inventaria_desfazer("Creme de mãos", "2026-12-02")
        self.assertEqual((self.until(), self.queue()), ("2026-12-02", [("comprado", {"nome": "Creme de mãos", "dias": 30, "em": TODAY})]))

    def test_desfazer_com_ele_fechado_a_compra_que_chegou(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.assertTrue(S.inventaria_comprado("Creme de mãos")["ok"])
        self.assertEqual(self.until(), "2026-10-30", "a leitura nova traz o de lá")
        self.inv.is_muted = True
        r = S.inventaria_desfazer("Creme de mãos", "")
        self.assertEqual((r, self.until()), ({"ok": False, "dura_ate": "", "aviso": AFTER}, None))
        self.inv.is_muted = False
        S.consumiveis_inventaria()
        self.assertEqual(self.were()[-1], ("desfazer", {"nome": "Creme de mãos", "dura_ate": ""}))

    def test_desligado_nas_opcoes_nada_fica(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        S.inventaria_comprado("Creme de mãos")
        self.assertEqual((os.path.exists(S.INV_READ), os.path.exists(S.INV_QUEUE)), (True, True))
        self.config(**dict(home(), repor={"inventario": False}))
        self.assertEqual((os.path.exists(S.INV_READ), os.path.exists(S.INV_QUEUE)), (False, False))
        self.assertEqual((S._inv_read(), self.queue()), (None, []))

    def test_o_aviso_da_pagina_que_chega_depois(self):
        """Tocado sem conexão, o aviso vem noutra hora, com o dia da compra; e o que ficou sem resposta vem outra vez, com o mesmo k: não vai duas
        vezes ao InventarIA, que apagaria a validade nova."""
        S = self.S
        self.config(**home())
        heard = S.inventaria_comprado("Creme de mãos", None, "2026-10-31", "aviso0001")
        self.assertEqual(self.were(), [("comprado", {"nome": "Creme de mãos", "em": "2026-10-31"})], "o dia da compra")
        self.assertEqual((heard, S.inventaria_comprado("Creme de mãos", None, "2026-10-31", "aviso0001")), ({"ok": True, "dura_ate": "2027-05-02", "aviso": ""},) * 2)
        self.assertEqual(len(self.were()), 1, "o mesmo aviso não vai de novo")
        S.inventaria_desfazer("Creme de mãos", "2026-10-30", "2026-10-31", "aviso0002")
        S.inventaria_desfazer("Creme de mãos", "2026-10-30", "2026-10-31", "aviso0002")
        self.assertEqual(self.were()[1:], [("desfazer", {"nome": "Creme de mãos", "dura_ate": "2026-10-30", "em": "2026-10-31"})])
        S.inventaria_comprado("Creme de mãos", None, "2026-11-05", "aviso0003")
        self.assertEqual(self.were()[2:], [("comprado", {"nome": "Creme de mãos"})], "o aparelho com o relógio adiantado: hoje")
        S.inventaria_comprado("Creme de mãos", None, TODAY, "aviso0004")
        self.assertEqual(len(self.were()), 4, "outra compra é outro aviso")

    def test_o_aviso_repetido_com_ele_fechado(self):
        S = self.S
        self.config(**home())
        self.inv.is_muted = True
        for _ in range(2):
            self.assertEqual(S.inventaria_comprado("Creme de mãos", None, "2026-11-01", "aviso0001")["aviso"], AFTER)
        self.assertEqual(self.queue(), [("comprado", {"nome": "Creme de mãos", "em": "2026-11-01"})])
        S.INV_DONE_MAX = 2
        for n in range(2, 5):
            S.inventaria_comprado("Pilhas AA", None, "", f"aviso000{n}")
        self.assertEqual([*S.read_json(S.INV_DONE)], ["aviso0003", "aviso0004"], "só os últimos ficam")
        S._inv_forget()
        self.assertFalse(os.path.exists(S.INV_DONE), "desligado nas Opções")

    def test_comecar_do_zero_tira_os_dois(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        S.inventaria_comprado("Creme de mãos", None, "", "aviso0001")
        self.assertTrue(os.path.exists(S.INV_DONE))
        S.reset()
        self.assertEqual([os.path.exists(x) for x in (S.INV_READ, S.INV_QUEUE, S.INV_DONE)], [False] * 3)

    def test_sem_poder_guardar(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        with mock.patch.object(S, "write_json", side_effect=OSError("disco cheio")):
            self.assertEqual(S.inventaria_comprado("Creme de mãos"), {"ok": False, "aviso": "O InventarIA não respondeu."}, "não promete o que não guardou")
            self.inv.is_muted, self.day = False, "2026-11-03"
            self.assertEqual(len(S.consumiveis_inventaria()["itens"]), 2, "e a leitura segue valendo")
        with open(S.INV_READ, "w", encoding="utf-8") as f:
            f.write('{"dia": "2026-11-02", "lido": []}')
        self.assertIsNone(S._inv_read(), "um arquivo estragado é como nenhum")

    def test_a_cada_minuto_so_com_algo_esperando(self):
        S = self.S
        self.config(**home())
        S.consumiveis_inventaria()

        class Arrives(Exception):
            pass
        with mock.patch.object(S, "consumiveis_inventaria", wraps=S.consumiveis_inventaria) as le, mock.patch.object(S.time, "sleep", side_effect=Arrives):
            with self.assertRaises(Arrives):
                S.sync_loop()
            self.assertEqual(le.call_count, 0)
            self.inv.is_muted = True
            S.inventaria_comprado("Creme de mãos")
            self.inv.is_muted = False
            with self.assertRaises(Arrives):
                S.sync_loop()
            self.assertEqual((le.call_count, self.were()), (1, [("comprado", {"nome": "Creme de mãos"})]))
            S.inventaria_comprado("Creme de mãos")
            self.inv.is_muted = True
            S.inventaria_comprado("Creme de mãos")
            le.side_effect = ValueError("torto")
            with self.assertRaises(Arrives):
                S.sync_loop()
        self.assertIn("o InventarIA: torto", "\n".join(self.log) if isinstance(self.log, list) else str(self.log))

    def test_ele_voltou_e_a_compra_seguinte_vai_na_hora(self):
        """A pausa depois de um silêncio acaba na primeira resposta: a compra seguinte não fica para depois."""
        S = self.S
        self.config(**home())
        S.INV_PAUSE = 20
        self.inv.is_muted = True
        self.assertEqual(S.inventaria_comprado("Creme de mãos")["aviso"], AFTER)
        self.inv.is_muted = False
        self.assertEqual(S.inventaria_comprado("Pilhas AA")["aviso"], AFTER, "na pausa, sem ter ouvido o InventarIA")
        S.consumiveis_inventaria()
        self.assertEqual([c["nome"] for _, c in self.were()], ["Creme de mãos", "Pilhas AA"])
        self.assertEqual((S.inventaria_comprado("Pilhas AA")["ok"], len(self.were())), (True, 3))

    def test_a_frase_do_correria(self):
        S = self.S
        self.config(**dict(home(), lista=[{"produto": "Creme de mãos Lume 50 g", "compras": []}, {"produto": "Pilhas AA", "compras": []}], historico=[]))
        S.consumiveis_inventaria()
        self.inv.is_muted = True
        text = S.use_tool("comprei", {"produto": "Creme de mãos Lume 50 g"}, "CorrerIA")
        self.assertTrue(text.endswith(" " + AFTER), text)
        self.inv.is_muted = False
        text = S.use_tool("comprei", {"produto": "Pilhas AA"}, "CorrerIA")
        self.assertTrue(text.endswith(" O InventarIA já sabe."), text)
        self.assertEqual([c["nome"] for _, c in self.were()], ["Creme de mãos", "Pilhas AA"])


class Names(Scenario):
    """O item daqui e o consumível de lá, pelos nomes."""

    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.inv = InventariaFalso([{"id": "c1", "nome": "Shampoo Aurora", "duracao_dias": 30}, {"id": "c2", "nome": "Shampoo Aurora Kids", "duracao_dias": 60},
                                    {"id": "c3", "nome": "Creme para mãos", "duracao_dias": 180, "tambem": ["Creme Nuvem", "  ", 7]}])
        self.inv.turns_on(self.S)
        self.addCleanup(self.inv.closes)

    def test_o_consumivel_de_um_item(self):
        S = self.S
        self.config(**home())
        cons = S.consumiveis_inventaria()["itens"]
        self.assertEqual(cons[2]["tambem"], ["Creme Nuvem", "7"])
        name = lambda x: (S.consumable_of(x, cons) or {}).get("nome")  # noqa: E731
        self.assertEqual([name(x) for x in ("shampoo aurora", "Shampoo Aurora Kids 200 ml", "Creme nuvem", "Pão")],
                         ["Shampoo Aurora", "Shampoo Aurora Kids", "Creme para mãos", None])

    def test_o_nome_de_outro_consumivel_nao_e_um_parecido(self):
        """O Shampoo Aurora na lista não é o Shampoo Aurora Kids: o InventarIA dava como na lista, e o Tirar tirava o outro."""
        S = self.S
        self.config(**dict(home(), lista=[{"produto": "Shampoo Aurora", "compras": []}], historico=[{"produto": "Creme Nuvem", "compras": ["2026-10-01"]}], reposicao=[]))
        S.consumiveis_inventaria()
        self.assertEqual((S.purchases_of("Shampoo Aurora")["na_lista"], S.purchases_of("Shampoo Aurora Kids")["na_lista"]), (True, False))
        self.assertEqual(S.shopping_do({"nome": "Shampoo Aurora Kids", "acao": "tirar_lista"})["texto"], "Shampoo Aurora Kids não está na lista.")
        self.assertEqual([i["produto"] for i in S.load_config()["lista"]], ["Shampoo Aurora"])
        d = S.purchases_of("Creme para mãos")
        self.assertEqual((d["item"], d["compras"]), ("Creme Nuvem", ["2026-10-01"]), "o de quem foi juntado, ou o nome de antes")
        S.shopping_do({"nome": "Creme para mãos", "acao": "lista"})
        r = S.shopping_do({"acao": "na_lista", "nomes": ["Shampoo Aurora", "Shampoo Aurora Kids", "Creme para mãos", "Creme para mãos", "", 7]})
        self.assertEqual((r["na_lista"], r["versao"]), (["Shampoo Aurora", "Creme para mãos"], S.VERSION), "o carrinho de todos, de uma vez")
        self.assertEqual(S.shopping_do({"acao": "na_lista"})["na_lista"], [])

    def test_o_remedio_do_cronologia_pode_ser_um_consumivel(self):
        """A Dipirona do CronologIA é a Dipirona 500 mg da lista, mesmo que ela seja também um consumível do InventarIA: o botão de lá dizia que
        faltava pôr, e punha uma segunda. Para o InventarIA, a Dipirona infantil é outro consumível."""
        S = self.S
        self.inv.consumables = [{"id": "d1", "nome": "Dipirona 500 mg"}, {"id": "d2", "nome": "Dipirona infantil"}]
        self.config(**dict(home(), lista=[{"produto": "Dipirona 500 mg", "compras": []}], historico=[], reposicao=[]))
        S.consumiveis_inventaria()
        self.assertEqual([S.purchases_of(n, app=a)["na_lista"] for n, a in (("Dipirona", "CronologIA"), ("Dipirona infantil", "InventarIA"))], [True, False])
        d = S.shopping_do({"nome": "Dipirona", "acao": "lista"}, "CronologIA")
        self.assertEqual((d["na_lista"], len(S.load_config()["lista"])), (True, 1), d["texto"])
        S.shopping_do({"nome": "Dipirona", "acao": "tirar_lista"}, "CronologIA")
        self.assertEqual(S.load_config()["lista"], [])

    def test_a_compra_de_um_nao_recomeca_a_reposicao_do_outro(self):
        """Comprado o Shampoo Aurora Kids, a Reposição do Shampoo Aurora continua contando de antes."""
        S, rep = self.S, {"id": "r1", "nome": "Shampoo Aurora", "cada": 30, "unidade": "dia", "desde": "2026-10-10", "origem": "inventario"}
        names = ("Shampoo Aurora Kids", "Shampoo Aurora Kids 200 ml", "Shampoo", "Creme Nuvem")
        cfg = dict(home(), lista=[{"produto": n, "compras": []} for n in names], historico=[], reposicao=[rep, dict(rep, id="r2", nome="Creme para mãos")])
        for name, since in zip(names, (["2026-10-10"] * 2, ["2026-10-10"] * 2, [TODAY, "2026-10-10"], ["2026-10-10", TODAY])):
            self.config(**cfg)
            text = S.use_tool("comprei", {"produto": name}, "CorrerIA")
            self.assertEqual([r["desde"] for r in S.load_config()["reposicao"]], since, name)
            self.assertEqual("Na Reposição" in text, TODAY in since, text)
            self.assertTrue(text.endswith("O InventarIA já sabe."), text)
            r, back = S._bought_there(dict(S.load_config(), reposicao=[dict(x) for x in cfg["reposicao"]]), name, S.consumiveis_inventaria()["itens"], TODAY)
            self.assertEqual((r is not None, "rep" in back), (TODAY in since,) * 2, "e o concluído na lista do Home Assistant")

    def test_o_parecido_do_consumivel_nao_e_o_produto(self):
        """Comprado o Sabonete Dove (o consumível é o Sabonete), o Sabonete líquido da Reposição continua contando de antes."""
        S, rep = self.S, {"id": "r1", "nome": "Sabonete líquido", "cada": 30, "unidade": "dia", "desde": "2026-10-01"}
        self.inv.consumables = [{"id": "s1", "nome": "Sabonete", "duracao_dias": 30, "tambem": ["Sabão de banho"]}]
        for name, reps, since in (("Sabonete Dove", [rep], ["2026-10-01"]), ("Sabonete Dove", [rep, dict(rep, id="r2", nome="Sabonete")], ["2026-10-01", TODAY]),
                                  ("Sabonete Dove", [dict(rep, nome="Sabão de banho")], [TODAY]), ("Sabão de banho", [rep], [TODAY])):
            self.config(**dict(home(), lista=[{"produto": name, "compras": []}], historico=[], reposicao=reps))
            S.use_tool("comprei", {"produto": name}, "CorrerIA")
            self.assertEqual([r["desde"] for r in S.load_config()["reposicao"]], since, (name, reps))

    def test_o_desfazer_do_tirar_devolve_o_item_como_era(self):
        S, soap = self.S, {"produto": "Sabão em pó", "compras": ["2026-10-01"], "qtd": 3, "setor": "mercados", "listas": ["mensal", "semanal"]}
        cfg = S.load_config()
        S.write_config(dict(cfg, lista=[{"produto": "Arroz", "compras": []}, soap, {"produto": "Café", "compras": []}]))
        before = S.load_config()["lista"]
        S.shopping_do({"nome": "Sabão em pó", "acao": "tirar_lista"})
        self.assertEqual([S.name_of_item(i) for i in S.load_config()["lista"]], ["Arroz", "Café"])
        r = S.shopping_do({"nome": "Sabão em pó", "acao": "lista", "desfazer": True})
        self.assertEqual((r["texto"], r["na_lista"]), ("Sabão em pó voltou para a lista.", True))
        self.assertEqual(S.load_config()["lista"], before, "a quantidade, o setor, as listas e o lugar")
        self.assertEqual([h["produto"] for h in S.load_config().get("historico") or [] if h["produto"] == "Sabão em pó"], [])
        self.assertIn("já está na lista", S.shopping_do({"nome": "Sabão em pó", "acao": "lista", "desfazer": True})["texto"], "uma vez só")
        S.shopping_do({"nome": "Sabão em pó", "acao": "tirar_lista"})
        S._REMOVED_ITEMS["sabao em po"] = (S.time.monotonic() - 1000, *S._REMOVED_ITEMS["sabao em po"][1:])
        self.assertNotIn("voltou", S.shopping_do({"nome": "Sabão em pó", "acao": "lista", "desfazer": True})["texto"], "passou do tempo: entra como novo")

    def test_o_desfazer_do_tirar_nao_perde_as_compras_do_historico(self):
        """O item pedido no Home Assistant entra na lista sem as compras, que seguem no histórico: o Tirar e o Desfazer as apagavam."""
        S, dates = self.S, ["2026-08-10", "2026-09-10", "2026-10-10"]
        S.write_config(dict(S.load_config(), lista=[{"produto": "Detergente Ypê", "compras": ["2026-10-20"], "origem": "ha"}],
                             historico=[{"produto": "Detergente ype", "compras": dates, "saiu": "2026-10-11"}, {"produto": "Arroz", "compras": []}]))
        S.shopping_do({"nome": "Detergente Ypê", "acao": "tirar_lista"})
        S.shopping_do({"nome": "Detergente Ypê", "acao": "lista", "desfazer": True})
        c = S.load_config()
        self.assertEqual((c["lista"][0]["compras"], [h["produto"] for h in c["historico"]]), ([*dates, "2026-10-20"], ["Arroz"]))

    def test_o_comprado_na_rodada_nao_esta_na_lista(self):
        S = self.S
        self.config(**dict(home(), opcoes={"listas": True}, listas=[{"id": "l1", "nome": "Semanal", "comprados": []}],
                           lista=[{"produto": "Shampoo Aurora", "compras": [], "listas": ["l1"]}], historico=[], reposicao=[]))
        self.assertTrue(S.purchases_of("Shampoo Aurora")["na_lista"])
        S.use_tool("comprei", {"produto": "Shampoo Aurora"}, "CorrerIA")
        self.assertFalse(S.purchases_of("Shampoo Aurora")["na_lista"], "já comprado: não falta comprar")
        d = S.shopping_do({"nome": "Shampoo Aurora", "acao": "lista"})
        self.assertEqual((d["texto"], d["na_lista"]), ("Pus Shampoo Aurora na lista Semanal.", True))


class ViaRoute(Server):
    """O que o InventarIA e a página pedem, no servidor de verdade."""
    @classmethod
    def prepares(cls):
        cls.S.write_config(dict(cls.S.load_config(), **dict(home(), lista=[{"produto": "Creme para mãos", "compras": []}], historico=[], reposicao=[])))
        cls.inv = InventariaFalso([dict(CREAM), dict(STACK)])
        cls.inv.turns_on(cls.S)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.inv.closes()

    def little_store(self, body=None, name="", app="InventarIA"):
        """A rota das compras, com a chave: o que o InventarIA (ou o CronologIA) pergunta."""
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/integracao/compras" + ("?" + urllib.parse.urlencode({"nome": name}) if name else ""),
                                     data=json.dumps(body).encode() if body else None,
                                     headers={"Authorization": f"Bearer {self.S.integration_key()}", "Content-Type": "application/json", "X-App": app})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())

    def test_o_que_mudou_la_agora_mesmo(self):
        """O consumível criado ou com outro nome. E o que ficou do Juntar, com o nome que o app já conhecia: a ficha dizia «Fora da lista», e o Pôr
        na lista punha um segundo item."""
        self.inv.consumables = [dict(CREAM, nome="Creme para mãos"), {"id": "c9", "nome": "Hidratante da Ana", "duracao_dias": 60}]
        self.assertEqual([self.little_store(name=n)["na_lista"] for n in ("Creme para mãos", "Hidratante da Ana")], [True, False])
        self.inv.consumables = [{"id": "c9", "nome": "Hidratante da Ana", "duracao_dias": 60, "tambem": ["Creme para mãos"]}]
        self.assertTrue(self.little_store(name="Hidratante da Ana")["na_lista"], "juntados lá")
        self.assertEqual(self.little_store({"nome": "Hidratante da Ana", "acao": "lista"})["texto"], "Creme para mãos já está na lista.")
        self.assertEqual([i["produto"] for i in self.S.load_config()["lista"]], ["Creme para mãos"], "um item só")
        self.inv.consumables = [{"id": "c9", "nome": "Vela Solar", "tambem": ["Creme para mãos"]}, {"id": "c10", "nome": "Hidratante da Ana"}]
        self.assertEqual(self.little_store({"acao": "na_lista", "nomes": ["Vela Solar", "Hidratante da Ana"]})["na_lista"], ["Vela Solar"], "a lista de uma vez")

    def test_o_aviso_da_pagina(self):
        """A página manda o dia da compra (em) e o nome do aviso (k); o que não é nem um nem outro não atrapalha a compra."""
        self.inv.requests.clear()
        yesterday = (datetime.date.fromisoformat(self.S.today_br()) - datetime.timedelta(days=1)).isoformat()
        for route, rest in (("comprado", {}), ("comprado", {}), ("desfeito", {"dura_ate": ""}), ("desfeito", {"dura_ate": ""})):
            st, r = self.asks("POST", "/api/reposicao/" + route, dict(rest, nome="Pilhas AA", em=yesterday, k="pagina01" + route))[:2]
            self.assertEqual((st, r["ok"]), (200, True))
        for bad in ({"em": "ontem", "k": "../x"}, {"em": 7, "k": ["a"]}, {}):
            self.assertEqual(self.asks("POST", "/api/reposicao/comprado", dict(bad, nome="Pilhas AA"))[0], 200)
        self.assertEqual([p["corpo"] for p in self.inv.requests],
                         [{"nome": "Pilhas AA", "em": yesterday}, {"nome": "Pilhas AA", "dura_ate": "", "em": yesterday}] + [{"nome": "Pilhas AA"}] * 3)


class BoughtThere(Scenario):
    """O Comprei anotado no InventarIA também recomeça a Reposição que veio de lá."""

    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.inv = InventariaFalso([dict(CREAM, dura_ate="2027-04-28")])  # comprado em 30/10/2026
        self.inv.turns_on(self.S)
        self.addCleanup(self.inv.closes)

    def rep(self, **x):
        return dict({"id": "r1", "nome": "Creme de mãos", "cada": 6, "unidade": "mes", "desde": "2026-05-01", "origem": "inventario"}, **x)

    def test_conta_da_compra_de_la(self):
        S = self.S
        self.config(**dict(home(), reposicao=[self.rep()]))
        self.assertEqual(S.restock_next(self.rep()), "2026-11-01", "antes de ler o InventarIA, o daqui")
        S.consumiveis_inventaria()
        self.assertEqual((S.restock_since(self.rep()), S.restock_next(self.rep())), ("2026-10-30", "2027-04-30"), "o A cada daqui, contado da compra de lá")
        self.assertFalse(S.restock_in_now(self.rep(), TODAY))
        self.assertEqual(S.restock_since(self.rep(desde="2026-11-01")), "2026-11-01", "o recomeço daqui, mais novo, vale")
        self.assertEqual(S.restock_since({k: v for k, v in self.rep().items() if k != "origem"}), "2026-05-01", "o item da pessoa não olha o InventarIA")
        text = S.use_tool("repor_dias", {"item": "Creme de mãos", "dias": 1}, "CorrerIA")
        self.assertIn("volta a cada 183 dias: a próxima em 01/05/2027", text)
        self.inv.consumables = [dict(CREAM, dura_ate="2027-05-01")]  # 180 dias de 02/11/2026
        S.consumiveis_inventaria()
        self.assertEqual((S.restock_since(self.rep()), S.restock_next(self.rep())), (TODAY, "2027-05-02"), "comprado hoje: já conta de hoje, e sai do Para repor")

    def test_o_mesmo_item_com_outro_nome_la_aparece_uma_vez(self):
        S = self.S
        self.inv.consumables = [dict(CREAM, nome="Creme para mãos", tambem=["Creme de mãos"])]
        self.config(**dict(home(), lista=[], reposicao=[self.rep(cada=5)]))
        self.assertEqual([i["texto"] for i in json.loads(S.use_tool("agora", {}, "CorrerIA"))["linhas"]], ["Creme de mãos"])
        text = S.use_tool("reposicao", {}, "CorrerIA")
        self.assertIn("1 para repor", text)
        self.assertNotIn("Acabando no InventarIA", text)
        self.assertIn("Pus 1 item na lista: Creme de mãos.", S.use_tool("por_acabando", {}, "CorrerIA"))

    def test_sem_a_duracao_ou_com_a_data_no_futuro_vale_o_daqui(self):
        S = self.S
        self.config(**dict(home(), reposicao=[self.rep()]))
        for c in ({"dura_ate": ""}, {"duracao_dias": 0}, {"dura_ate": "2028-01-01"}):
            with self.subTest(c=c):
                self.inv.consumables = [dict(CREAM, dura_ate="2027-04-28", **c)] if "dura_ate" not in c else [dict(CREAM, **c)]
                S.consumiveis_inventaria()
                self.assertEqual(S.restock_since(self.rep()), "2026-05-01")
        self.inv.consumables = []
        S.consumiveis_inventaria()
        self.assertEqual(S.restock_since(self.rep()), "2026-05-01")


if __name__ == "__main__":
    unittest.main()

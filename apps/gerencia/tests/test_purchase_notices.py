"""A compra do cartão pelo aviso do banco: a leitura do aviso, o banco e os celulares. Lojas, finais e valores inventados; os textos seguem o jeito
dos avisos dos bancos daqui."""
import json
import os
import sys
import time
import unittest
import unittest.mock as mock
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from ai import tools_gerencia  # noqa: E402
from assistant import definitions_gerencia, email_bills  # noqa: E402
from services import notice_sensors as NS  # noqa: E402
from services import purchase_notices as C  # noqa: E402
from tests.test_emails import S, ComServidor, WSFalso, esperar  # noqa: E402

TODAY = date(2026, 12, 20)
VALEM = [
    ("Compra no crédito aprovada", "Compra de R$ 25,90 APROVADA em PADARIA LUME para o cartão com final 1234.", "Padaria Lume", 25.9, True, 0),
    ("Compra no débito aprovada", "Compra de R$ 1.025,90 APROVADA em Mercado Solaris", "Mercado Solaris", 1025.9, False, 0),
    ("", "Compra aprovada no cartão final 1234 - MERCADO SOLARIS valor RS 100,00 em 01/02, às 14h20.", "Mercado Solaris", 100, True, 0),
    ("Compra aprovada", "BANCO: COMPRA APROVADA NO CARTAO FINAL 1234 EM 01/02/2026 14:20. VALOR DE R$ 50,00 PADARIA LUME.", "Padaria Lume", 50, True, 0),
    ("", "Compra no cartão final 1234, de R$ 50,00, em 01/02/26, às 14:20, em FARMACIA AURORA, aprovada.", "Farmacia Aurora", 50, True, 0),
    ("Compra no crédito aprovada", "Sua compra no cartão final 1234 no valor de R$ 50,00, dia 01/02/2026 às 14:20, em POSTO DA ANA, foi aprovada.", "Posto da Ana", 50, True, 0),
    ("", "Você fez uma compra de R$ 12,00 em Café do Beto com o cartão final 1234.", "Café do Beto", 12, True, 0),
    ("CAIXA", "Compra aprovada LOJA LUME R$ 80,00 01/02 às 14:20, cartão final 1234", "Loja Lume", 80, True, 0),
    ("Compra aprovada", "R$ 120,00 em 3x em LOJA LUME no cartão final 1234", "Loja Lume", 40, True, 3),
    ("Compra aprovada", "3x de R$ 40,00 em LOJA LUME no crédito", "Loja Lume", 40, True, 3),
    ("Pagamento aprovado", "Você pagou R$ 18,50 em Lanches da Ana", "Lanches da Ana", 18.5, False, 0),
    ("Compra aprovada", "Limite disponível de R$ 900,00. Compra de R$ 30,00 em LIVRARIA AURORA no cartão.", "Livraria Aurora", 30, True, 0),
    ("Compra aprovada", "Compra de R$ 30,00 no cartão final 1234.", "", 30, True, 0),
    ("Compra aprovada", "R$ 45,00 em Bistrô & Cia. Não reconhece a compra? Fale com o banco.", "Bistrô & Cia", 45, True, 0),
    ("", "Compra aprovada na loja Lume: R$ 45,00 no cartão", "Lume", 45, True, 0),
]
NAO_VALEM = [
    ("Compra negada", "Compra de R$ 25,90 negada em PADARIA LUME."), ("Compra não autorizada", "Compra de R$ 25,90 em PADARIA LUME não foi aprovada."),
    ("Estorno", "O estorno da compra de R$ 25,90 em PADARIA LUME foi aprovado."), ("Fatura", "Sua fatura de R$ 900,00 vence amanhã."),
    ("Pix recebido", "Você recebeu R$ 50,00 de Beto."), ("Aproveite", "Compra de R$ 50,00 ou mais ganha cupom."), ("", ""),
    ("Compra aprovada", "Compra de US$ 20,00 em LOJA LUME."), ("Compra aprovada", "Compra de R$ 0,00 em LOJA LUME."), ("Oi", "Vamos à compra do mês? R$ 50,00"),
]


class Compras(unittest.TestCase):
    def test_le_o_aviso_da_compra(self):
        for titulo, texto, loja, valor, cartao, vezes in VALEM:
            with self.subTest(texto=texto):
                self.assertEqual(C.ler(titulo, texto), {"loja": loja, "valor": valor, "cartao": cartao, "parcelas_total": vezes})

    def test_o_que_nao_e_compra_feita(self):
        for titulo, texto in NAO_VALEM:
            with self.subTest(titulo=titulo, texto=texto):
                self.assertIsNone(C.ler(titulo, texto))

    def test_o_banco(self):
        self.assertEqual(C.banco_do_aviso("com.nu.production", ""), "Nubank")
        self.assertEqual(C.banco_do_aviso("com.bancolua.app", "", ["Banco Lua"]), "Banco Lua")
        self.assertEqual(C.banco_do_aviso("com.google.android.apps.messaging", "BANCO LUA: compra aprovada", ["Sol", "Banco Lua"]), "Banco Lua")
        self.assertEqual(C.banco_do_aviso("com.outro", "nada", ["Banco Lua", ""]), "")

    def test_do_sensor(self):
        e = {"entity_id": "sensor.x", "state": "Compra de R$ 25,90 APROVADA em PADARIA LUME", "last_changed": "2026-11-02T12:00:00+00:00",
             "attributes": {"package": "com.nu.production", "android.title": "Compra no crédito aprovada", "post_time": 1793620800000}}
        it = C.do_sensor(e)
        self.assertEqual((it["descricao"], it["valor"], it["banco"], it["cartao"], it["data"][:7]), ("Padaria Lume", 25.9, "Nubank", True, "2026-11"))
        self.assertNotIn("Compra de R$", str(it))  # o texto do aviso não vai junto
        e["attributes"].pop("post_time")
        self.assertEqual(C.do_sensor(e)["data"], "2026-11-02")
        self.assertIsNone(C.do_sensor(dict(e, last_changed="x")))
        self.assertIsNone(C.do_sensor({"state": "Compra"}))
        self.assertIsNone(C.do_sensor(None))

    def test_de_quem_e_o_celular_que_nao_recebe_os_avisos(self):
        reg = [{"entity_id": "device_tracker.site_ab", "device_id": "d1"}, {"entity_id": "sensor.site_ab_last_notification", "device_id": "d1"},
               {"entity_id": "sensor.site_cd_last_notification", "device_id": "d2"}, {"entity_id": "device_tracker.roteador"}, None]
        ana = {"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.site_ab", "device_tracker.roteador"]}}
        beto = {"entity_id": "person.beto", "attributes": {"device_trackers": None}}
        self.assertEqual(C.donos(reg, [beto, ana, {"entity_id": "sun.sun", "attributes": {"device_trackers": ["device_tracker.site_ab"]}}, None]),
                         {"sensor.site_ab_last_notification": "Ana"}, "o outro celular não é de ninguém que se saiba")
        self.assertEqual(C.donos(reg, [{"entity_id": "person.ana", "attributes": {"device_trackers": ["device_tracker.site_ab"]}}]), {"sensor.site_ab_last_notification": "ana"})
        self.assertEqual(C.donos(None, None), {})


ANA, BETO = "sensor.fone_azul_avisos", "sensor.tela_do_beto"  # o nome não diz nada


def aviso(texto="Compra de R$ 25,90 APROVADA em PADARIA LUME para o cartão com final 1234.", ent=ANA, s=0, pacote="com.bancolua.app"):
    ms = int((time.time() + s) * 1000)
    return {"entity_id": ent, "state": texto[:255], "attributes": {"package": pacote, "android.title": "Compra no crédito aprovada", "android.text": texto, "post_time": ms}}


class Servidor(ComServidor):
    def setUp(self):
        super().setUp()
        self.ajustar(email=False, ia=False, compras=True, compras_sensores={ANA: "", BETO: ""})
        with S.TRAVA:
            d = S.ler()
            d["bancos"] = [{"id": "b-lua", "nome": "Banco Lua", "contas": [{"id": "c-beto", "pessoa": "Beto", "cartao": True}, {"id": "c-ana", "pessoa": "Ana", "cartao": True}]}]
            S.salvar(d, versao=False)
        self.house = [{"ent": ANA, "nome": "Fone azul Avisos", "agora": "Compra…", "pessoa": "Ana Maria", "sugestao": True}, {"ent": BETO, "nome": "Tela do Beto", "agora": "", "pessoa": "", "sugestao": False},
                      {"ent": "sensor.impressora", "nome": "Impressora", "agora": "Pronta", "pessoa": "", "sugestao": False}]
        mock.patch.object(S, "notice_sensors_of_house", lambda force=False: self.house).start()
        self.addCleanup(mock.patch.stopall)

    def linhas(self):
        return [x["descricao"] for it in self.itens() for x in (it.get("resultado") or {}).get("lancamentos", [])]

    def test_as_compras_se_juntam_num_item_para_conferir(self):
        um = aviso()
        eid = S.compra_chegou(um)
        self.assertIsNone(S.compra_chegou(um), "o mesmo aviso, de novo (o Home Assistant reiniciou)")
        self.assertEqual(S.compra_chegou(aviso("Compra de R$ 40,00 APROVADA em FARMACIA AURORA", s=5)), eid)
        self.assertIsNone(S.compra_chegou(aviso("Sua fatura vence amanhã", s=9)))
        self.assertIsNone(S.compra_chegou(aviso("Compra de R$ 9,00 APROVADA em LOJA VELHA", s=-90000)), "de ontem para trás, não")
        self.assertEqual(self.linhas(), ["Padaria Lume", "Farmacia Aurora"])
        d = S.ler()
        pend = S.emails_pendentes(d)
        self.assertEqual([(x["origem"], x["de"], x["estado"]) for x in pend], [("celular", "Compras do cartão", "conferir")], "sem a IA ligada")
        self.assertNotIn("APROVADA", json.dumps(self.itens()), "o texto do aviso não se guarda")
        av = S.shared_data.avisos(d, pend)[0]
        self.assertEqual((av["tipo"], av["titulo"], av["texto"], av["valor"]), ("compra", "Compras do cartão", "Para conferir · 2 lançamentos", 65.9))
        self.assertEqual([(i["conta"], i["no_cartao"]) for i in email_bills.linhas_email(d, pend[0]["resultado"])], [("c-ana", True)] * 2, "a conta de quem é o celular")
        self.ajustar(compras=False)
        self.assertEqual((S.emails_pendentes(S.ler()), S.compra_chegou(aviso(s=20))), ([], None))

    def test_o_mesmo_cartao_em_dois_celulares(self):
        S.compra_chegou(aviso())
        self.assertIsNone(S.compra_chegou(aviso(ent=BETO, s=2)))
        self.assertEqual(self.linhas(), ["Padaria Lume"])
        meio = "Compra de R$ 50,00 APROVADA em CANTINA SOLARIS"  # sem o final do cartão, podem ser os dois dividindo a conta
        S.compra_chegou(aviso(meio, s=10)), S.compra_chegou(aviso(meio, ent=BETO, s=11))
        self.assertEqual(self.linhas().count("Cantina Solaris"), 2)
        self.ajustar(compras_sensores={ANA: "", "lixo": "", 3: "x"})
        self.assertEqual(S.ler()["ajustes"]["compras_sensores"], {ANA: ""})
        self.assertIsNone(S.compra_chegou(aviso("Compra de R$ 8,00 APROVADA em LOJA X1", ent=BETO, s=30)))

    def test_a_compra_que_entrou_com_a_janela_aberta_fica(self):
        eid = S.compra_chegou(aviso())
        S.compra_chegou(aviso("Compra de R$ 40,00 APROVADA em FARMACIA AURORA", s=5))
        S.email_fecha(eid, "feito", 1)
        self.assertEqual((self.linhas(), self.itens()[0]["estado"]), (["Farmacia Aurora"], "conferir"))
        S.compra_chegou(aviso("Compra de R$ 41,00 APROVADA em LOJA LUME", s=6)), S.compra_chegou(aviso("Compra de R$ 42,00 APROVADA em LOJA SOL", s=7))
        S.email_resto(eid, [0], [], vistas=2)
        self.assertEqual(self.linhas(), ["Farmacia Aurora", "Loja Sol"])
        S.email_fecha(eid, "ignorado", 2)
        self.assertEqual(self.itens()[0]["estado"], "ignorado")
        self.assertNotEqual(S.compra_chegou(aviso("Compra de R$ 43,00 APROVADA em LOJA LUA", s=8)), eid, "a próxima abre outro")

    def test_pelo_correria(self):
        S.compra_chegou(aviso())
        S.compra_chegou(aviso("Compra de R$ 40,00 APROVADA em FARMACIA AURORA", s=5))
        t, _ = S.ferramenta_email("faturas_do_email", {})
        self.assertIn("Compras do cartão (pelo aviso do banco)", t)
        eid = self.itens()[0]["id"]
        t, _ = S.ferramenta_email("lancar_fatura_do_email", {"id": eid, "linhas": [1]})
        self.assertIn("Lançado das compras do cartão", t)
        self.assertEqual(self.linhas(), ["Farmacia Aurora"])
        l = [x for x in S.ler()["lancamentos"] if x["descricao"] == "Padaria Lume"][-1]
        self.assertEqual((l["valor"], l["conta"], l["cartao"]), (25.9, "c-ana", True))
        t, _ = S.ferramenta_email("ignorar_fatura_do_email", {"id": eid})
        self.assertIn("compras do cartão", t)
        self.assertEqual(S.emails_pendentes(S.ler()), [])

    def test_a_escolha_pela_ia(self):
        with S.TRAVA:
            d = S.ler()
            text, changed = tools_gerencia.chamar("sensores_do_aviso_do_banco", {}, d, TODAY)
            self.assertEqual((changed, "Fone azul Avisos (" + ANA + "), de Ana Maria" in text, "Impressora" in text), (False, True, True))
            self.assertEqual(tools_gerencia.chamar("sensores_do_aviso_do_banco", {"sensor": "impressora", "de_quem": "Beto"}, d, TODAY)[0], "Impressora: traz as compras do aviso do banco.")
            self.assertEqual(d["ajustes"]["compras_sensores"]["sensor.impressora"], "Beto")
            tools_gerencia.chamar("sensores_do_aviso_do_banco", {"sensor": ANA, "usar": False}, d, TODAY)
            self.assertNotIn(ANA, d["ajustes"]["compras_sensores"])
            for wrong in ({"sensor": "geladeira"}, {"sensor": ANA, "usar": False}):
                with self.assertRaises(definitions_gerencia.ErroFerramenta):
                    tools_gerencia.chamar("sensores_do_aviso_do_banco", wrong, d, TODAY)

    def test_a_escuta(self):
        with mock.patch.object(S, "ESCUTA_COMPRAS", None):
            self.ajustar(compras_sensores={BETO: "Beto", "sensor.sumiu": ""})
            state = S.compras_estado(S.ler())
            self.assertEqual([(x["ent"], x["pessoa"], x["dono"], x["on"], x["sugestao"], x.get("sumiu", False)) for x in state["sensores"]],
                             [(ANA, "Ana Maria", "Ana Maria", False, True, False), (BETO, "Beto", "", True, False, False), ("sensor.sumiu", "", "", True, False, True)])
            self.assertEqual([x["ent"] for x in state["outros"]], ["sensor.impressora"])
            self.assertEqual(S.owner_of(BETO), "Beto")
            self.ajustar(compras_sensores={ANA: "", BETO: ""})
        p = S._compras_pedido()
        self.assertEqual((p["type"], p["trigger"]["entity_id"]), ("subscribe_trigger", [ANA, BETO]))
        self.resposta = aviso()
        S.compras_de_agora()
        self.assertEqual([c for _, c, _ in self.pedidos], ["/states/" + ANA, "/states/" + BETO])
        self.assertEqual(self.linhas(), ["Padaria Lume"])
        self.assertEqual(S._compras_dados({"variables": {"trigger": {"to_state": {"a": 1}}}}), {"a": 1})
        self.assertIsNone(S._compras_dados({}))
        self.ajustar(compras_sensores={})
        self.assertIsNone(S._compras_pedido())
        # a Escuta com o pedido dela: liga, trata o de agora e o que chega; mudou o pedido, conecta de novo
        pedidos, chegou, agora = [], [], []
        quer = {"p": None}
        ws = WSFalso(lambda c: pedidos.append(c) or [{"id": 1, "type": "result", "success": True}, {"id": 1, "type": "event", "event": {"variables": {"trigger": {"to_state": {"n": len(pedidos)}}}}}])
        self.addCleanup(ws.fechar)
        e = S.emails.Escuta(ws.url, "token-teste", chegou.append, lambda: True, lambda *a: None, espera=0.1, atraso=0.05, nome="Compras", pedido=lambda: quer["p"],
                            dados=S._compras_dados, ao_ligar=lambda: agora.append(1))
        self.addCleanup(e.parar)
        e.iniciar()
        time.sleep(0.3)
        self.assertEqual(pedidos, [], "sem nenhum celular, nem conecta")
        quer["p"] = {"type": "subscribe_trigger", "n": 1}
        self.assertTrue(esperar(lambda: chegou and agora))
        quer["p"] = {"type": "subscribe_trigger", "n": 2}
        self.assertTrue(esperar(lambda: len(pedidos) >= 2 and pedidos[-1]["n"] == 2))


class NoticeSensors(unittest.TestCase):
    PHONE = {"entity_id": ANA, "state": "Compra aprovada", "attributes": {"friendly_name": "Fone azul Avisos", "package": "com.bancolua.app", "android.title": "Banco Lua"}}
    PRINTER = {"entity_id": "sensor.impressora", "state": "Pronta", "attributes": {"friendly_name": "Impressora"}}

    def setUp(self):
        self.addCleanup(S._house.update, t=0, v=None)
        S._house.update(t=0, v=None)

    def test_a_sugestao_sai_dos_campos_do_aviso(self):
        others = [{"entity_id": "sensor.luz", "state": "12", "attributes": {"unit_of_measurement": "W"}}, {"entity_id": "sensor.hora", "state": "2026-12-20T10:00:00", "attributes": {}},
                  {"entity_id": "sensor.fase", "state": "nova", "attributes": {"device_class": "enum"}}, {"entity_id": "light.sala", "state": "on"}, "lixo", None]
        got = NS.candidates([self.PRINTER, *others, self.PHONE, {"entity_id": "sensor.vazio", "state": "unknown", "attributes": {}}], {ANA: "Ana"})
        self.assertEqual([(x["ent"], x["nome"], x["agora"], x["pessoa"], x["sugestao"]) for x in got],
                         [(ANA, "Fone azul Avisos", "Compra aprovada", "Ana", True), ("sensor.impressora", "Impressora", "Pronta", "", False), ("sensor.vazio", "sensor.vazio", "", "", False)])
        self.assertEqual(NS.candidates(None, {}), [])
        self.assertEqual(NS.clean_choices({ANA: "  Ana   Maria ", "light.x": "", 4: ""}), {ANA: "Ana Maria"})

    def test_quem_ja_usava_nao_perde_nada(self):
        reg = [{"entity_id": "sensor.fone", "platform": "mobile_app", "unique_id": "x_last_notification"}, {"entity_id": "sensor.fora", "platform": "mobile_app", "unique_id": "y_last_notification"},
               {"entity_id": "sensor.desligado", "platform": "mobile_app", "unique_id": "z_last_notification", "disabled_by": "user"}, {"entity_id": "sensor.outro", "platform": "x", "unique_id": "last_notification"}, 3]
        states = [{"entity_id": "sensor.tablet_ultima_notificacao"}, {"entity_id": "sensor.fone"}, None]
        self.assertEqual(NS.old_choice(reg, states, ["sensor.fora"]), {"sensor.fone": "", "sensor.tablet_ultima_notificacao": ""})
        self.assertEqual(NS.old_choice(None, None, []), {})

    def test_a_casa_antiga_e_a_nova(self):
        base = {"ajustes": {"compras": True, "compras_fora": [BETO]}}
        self.assertIsNone(S.normalizar(base)["ajustes"]["compras_sensores"], "a escolha de antes ainda não veio")
        self.assertEqual(S.normalizar({"ajustes": {"compras": False}})["ajustes"]["compras_sensores"], {}, "quem ligar agora escolhe na tela")
        self.assertEqual(S.normalizar({"ajustes": {"compras": True, "compras_sensores": {ANA: "Ana"}}})["ajustes"]["compras_sensores"], {ANA: "Ana"})

    def test_pelos_registros_do_home_assistant(self):
        reg = [{"entity_id": ANA, "platform": "mobile_app", "unique_id": "x_last_notification", "device_id": "d1"}]
        falso = lambda url, token, c: reg if "entity" in c["type"] else [{"id": "d1", "name": "Aparelho da Ana", "name_by_user": "Celular da Ana"}]  # noqa: E731
        pessoas = mock.Mock(pessoas=lambda: [{"nome": "Ana", "celulares": ["mobile_app_aparelho_da_ana"]}])
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S, "IA_MOCK", False):
            self.assertIsNone(S.notice_sensors_of_house())
        antes = S.ler()
        self.addCleanup(lambda: S.salvar(antes, versao=False))
        with S.TRAVA:
            d = S.ler()
            d["ajustes"].update(compras=True, compras_sensores=None)
            S.salvar(d, versao=False)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S.ws_ha, "perguntar", falso), \
                mock.patch.object(S, "AVISOS", pessoas), mock.patch.object(S, "ha_request", lambda *a, **k: [self.PHONE]):
            self.assertEqual(S.chosen_sensors(), {ANA: ""}, "o que era achado pelo nome fica escolhido na primeira leitura")
            self.assertEqual([(x["ent"], x["pessoa"]) for x in S.notice_sensors_of_house()], [(ANA, "Ana")])
            with mock.patch.object(S.ws_ha, "perguntar", side_effect=OSError("caiu")):
                self.assertEqual([len(S.notice_sensors_of_house()), len(S.notice_sensors_of_house(True))], [1, 1], "guardado, e o de antes quando não responde")
            # os avisos desligados no celular: sem o serviço notify, a pessoa vem do rastreador do mesmo aparelho
            reg.append({"entity_id": "device_tracker.celular_da_ana", "platform": "mobile_app", "device_id": "d1"})
            ana = {"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.celular_da_ana"]}}
            with mock.patch.object(S, "AVISOS", mock.Mock(pessoas=lambda: [{"nome": "Ana", "celulares": []}])), mock.patch.object(S, "ha_request", lambda *a, **k: [ana, self.PHONE]):
                self.assertEqual(S.notice_sensors_of_house(True)[0]["pessoa"], "Ana")
        with mock.patch.object(S, "IA_MOCK", True), mock.patch.dict(os.environ):
            os.environ.pop("GERENCIA_HA_WS", None)
            self.assertEqual(S.notice_sensors_of_house()[0]["pessoa"], "Ana")


if __name__ == "__main__":
    unittest.main()

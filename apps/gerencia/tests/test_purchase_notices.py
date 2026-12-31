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
from tests.test_emails import S, WithServer, FakeWS, wait  # noqa: E402

TODAY = date(2026, 12, 20)
ARE_VALID = [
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
NOT_VALID_LIST = [
    ("Compra negada", "Compra de R$ 25,90 negada em PADARIA LUME."), ("Compra não autorizada", "Compra de R$ 25,90 em PADARIA LUME não foi aprovada."),
    ("Estorno", "O estorno da compra de R$ 25,90 em PADARIA LUME foi aprovado."), ("Fatura", "Sua fatura de R$ 900,00 vence amanhã."),
    ("Pix recebido", "Você recebeu R$ 50,00 de Beto."), ("Aproveite", "Compra de R$ 50,00 ou mais ganha cupom."), ("", ""),
    ("Compra aprovada", "Compra de US$ 20,00 em LOJA LUME."), ("Compra aprovada", "Compra de R$ 0,00 em LOJA LUME."), ("Oi", "Vamos à compra do mês? R$ 50,00"),
]


class Shopping(unittest.TestCase):
    def test_le_o_aviso_da_compra(self):
        for title, text, store, value, card, times in ARE_VALID:
            with self.subTest(texto=text):
                self.assertEqual(C.read(title, text), {"loja": store, "valor": value, "cartao": card, "parcelas_total": times})

    def test_os_centavos_que_sobram_do_parcelado(self):
        r = C.read("Compra aprovada", "R$ 100,00 em 3x em LOJA LUME no cartão final 1234")
        self.assertEqual((r["valor"], r["parcelas_total"], r["valor_total"]), (33.33, 3, 100))
        self.assertEqual([C.last_installment(v, 3, w) for v, w in ((33.33, 100), (66.67, 200), (40, 0), (50, 100))], [33.34, 66.66, 40, 50], "sem o preço, ou mudado à mão, igual às outras")

    def test_o_que_nao_e_compra_feita(self):
        for title, text in NOT_VALID_LIST:
            with self.subTest(titulo=title, texto=text):
                self.assertIsNone(C.read(title, text))

    def test_o_banco(self):
        self.assertEqual(C.notice_bank("com.nu.production", ""), "Nubank")
        self.assertEqual(C.notice_bank("com.bancolua.app", "", ["Banco Lua"]), "Banco Lua")
        self.assertEqual(C.notice_bank("com.google.android.apps.messaging", "BANCO LUA: compra aprovada", ["Sol", "Banco Lua"]), "Banco Lua")
        self.assertEqual(C.notice_bank("com.outro", "nada", ["Banco Lua", ""]), "")

    def test_do_sensor(self):
        e = {"entity_id": "sensor.x", "state": "Compra de R$ 25,90 APROVADA em PADARIA LUME", "last_changed": "2026-11-02T12:00:00+00:00",
             "attributes": {"package": "com.nu.production", "android.title": "Compra no crédito aprovada", "post_time": 1793620800000}}
        it = C.of_sensor(e)
        self.assertEqual((it["descricao"], it["valor"], it["banco"], it["cartao"], it["data"][:7]), ("Padaria Lume", 25.9, "Nubank", True, "2026-11"))
        self.assertNotIn("Compra de R$", str(it))  # o texto do aviso não vai junto
        e["attributes"].pop("post_time")
        self.assertEqual(C.of_sensor(e)["data"], "2026-11-02")
        self.assertIsNone(C.of_sensor(dict(e, last_changed="x")))
        self.assertIsNone(C.of_sensor({"state": "Compra"}))
        self.assertIsNone(C.of_sensor(None))

    def test_de_quem_e_o_celular_que_nao_recebe_os_avisos(self):
        reg = [{"entity_id": "device_tracker.site_ab", "device_id": "d1"}, {"entity_id": "sensor.site_ab_last_notification", "device_id": "d1"},
               {"entity_id": "sensor.site_cd_last_notification", "device_id": "d2"}, {"entity_id": "device_tracker.roteador"}, None]
        ana = {"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.site_ab", "device_tracker.roteador"]}}
        beto = {"entity_id": "person.beto", "attributes": {"device_trackers": None}}
        self.assertEqual(C.owners(reg, [beto, ana, {"entity_id": "sun.sun", "attributes": {"device_trackers": ["device_tracker.site_ab"]}}, None]),
                         {"sensor.site_ab_last_notification": "Ana"}, "o outro celular não é de ninguém que se saiba")
        self.assertEqual(C.owners(reg, [{"entity_id": "person.ana", "attributes": {"device_trackers": ["device_tracker.site_ab"]}}]), {"sensor.site_ab_last_notification": "ana"})
        self.assertEqual(C.owners(None, None), {})


ANA, BETO = "sensor.fone_azul_avisos", "sensor.tela_do_beto"  # o nome não diz nada


def notice(text="Compra de R$ 25,90 APROVADA em PADARIA LUME para o cartão com final 1234.", ent=ANA, s=0, package="com.bancolua.app"):
    ms = int((time.time() + s) * 1000)
    return {"entity_id": ent, "state": text[:255], "attributes": {"package": package, "android.title": "Compra no crédito aprovada", "android.text": text, "post_time": ms}}


class Server(WithServer):
    def setUp(self):
        super().setUp()
        self.adjust(email=False, ia=False, compras=True, compras_sensores={ANA: "", BETO: ""})
        with S.LOCK:
            d = S.load()
            d["bancos"] = [{"id": "b-lua", "nome": "Banco Lua", "contas": [{"id": "c-beto", "pessoa": "Beto", "cartao": True}, {"id": "c-ana", "pessoa": "Ana", "cartao": True}]}]
            S.save(d, version=False)
        self.house = [{"ent": ANA, "nome": "Fone azul Avisos", "agora": "Compra…", "pessoa": "Ana Maria", "sugestao": True}, {"ent": BETO, "nome": "Tela do Beto", "agora": "", "pessoa": "", "sugestao": False},
                      {"ent": "sensor.impressora", "nome": "Impressora", "agora": "Pronta", "pessoa": "", "sugestao": False}]
        mock.patch.object(S, "notice_sensors_of_house", lambda force=False: self.house).start()
        self.addCleanup(mock.patch.stopall)

    def rows(self):
        return [x["descricao"] for it in self.items() for x in (it.get("resultado") or {}).get("lancamentos", [])]

    def test_as_compras_se_juntam_num_item_para_conferir(self):
        one = notice()
        eid = S.purchase_arrived(one)
        self.assertIsNone(S.purchase_arrived(one), "o mesmo aviso, de novo (o Home Assistant reiniciou)")
        self.assertEqual(S.purchase_arrived(notice("Compra de R$ 40,00 APROVADA em FARMACIA AURORA", s=5)), eid)
        self.assertIsNone(S.purchase_arrived(notice("Sua fatura vence amanhã", s=9)))
        self.assertIsNone(S.purchase_arrived(notice("Compra de R$ 9,00 APROVADA em LOJA VELHA", s=-90000)), "de ontem para trás, não")
        self.assertEqual(self.rows(), ["Padaria Lume", "Farmacia Aurora"])
        d = S.load()
        pend = S.pending_emails(d)
        self.assertEqual([(x["origem"], x["de"], x["estado"]) for x in pend], [("celular", "Compras do cartão", "conferir")], "sem a IA ligada")
        self.assertNotIn("APROVADA", json.dumps(self.items()), "o texto do aviso não se guarda")
        av = S.shared_data.notices(d, pend)[0]
        self.assertEqual((av["tipo"], av["titulo"], av["texto"], av["valor"]), ("compra", "Compras do cartão", "Para conferir · 2 lançamentos", 65.9))
        self.assertEqual([(i["conta"], i["no_cartao"]) for i in email_bills.email_rows(d, pend[0]["resultado"])], [("c-ana", True)] * 2, "a conta de quem é o celular")
        self.adjust(compras=False)
        self.assertEqual((S.pending_emails(S.load()), S.purchase_arrived(notice(s=20))), ([], None))

    def test_a_conferencia_cheia_abre_outra(self):
        row = {"tipo": "despesa", "descricao": "Padaria Lume", "valor": 5, "data": "2026-11-02", "cartao": True}
        with mock.patch.object(S.card_purchases, "PURCHASES_MAX", 3):
            for _ in range(4):
                S.to_check([dict(row)])
        self.assertEqual([len(x["resultado"]["lancamentos"]) for x in self.items()], [1, 3], "nenhuma compra sai antes de a pessoa conferir")

    def test_o_mesmo_cartao_em_dois_celulares(self):
        S.purchase_arrived(notice())
        self.assertIsNone(S.purchase_arrived(notice(ent=BETO, s=2)))
        self.assertEqual(self.rows(), ["Padaria Lume"])
        middle = "Compra de R$ 50,00 APROVADA em CANTINA SOLARIS"  # sem o final do cartão, podem ser os dois dividindo a conta
        S.purchase_arrived(notice(middle, s=10)), S.purchase_arrived(notice(middle, ent=BETO, s=11))
        self.assertEqual(self.rows().count("Cantina Solaris"), 2)
        self.adjust(compras_sensores={ANA: "", "lixo": "", 3: "x"})
        self.assertEqual(S.load()["ajustes"]["compras_sensores"], {ANA: ""})
        self.assertIsNone(S.purchase_arrived(notice("Compra de R$ 8,00 APROVADA em LOJA X1", ent=BETO, s=30)))

    def test_a_compra_que_entrou_com_a_janela_aberta_fica(self):
        eid = S.purchase_arrived(notice())
        S.purchase_arrived(notice("Compra de R$ 40,00 APROVADA em FARMACIA AURORA", s=5))
        S.email_close(eid, "feito", 1)
        self.assertEqual((self.rows(), self.items()[0]["estado"]), (["Farmacia Aurora"], "conferir"))
        S.purchase_arrived(notice("Compra de R$ 41,00 APROVADA em LOJA LUME", s=6)), S.purchase_arrived(notice("Compra de R$ 42,00 APROVADA em LOJA SOL", s=7))
        S.email_rest(eid, [0], [], sights=2)
        self.assertEqual(self.rows(), ["Farmacia Aurora", "Loja Sol"])
        S.email_close(eid, "ignorado", 2)
        self.assertEqual(self.items()[0]["estado"], "ignorado")
        self.assertNotEqual(S.purchase_arrived(notice("Compra de R$ 43,00 APROVADA em LOJA LUA", s=8)), eid, "a próxima abre outro")

    def test_pelo_correria(self):
        S.purchase_arrived(notice())
        S.purchase_arrived(notice("Compra de R$ 40,00 APROVADA em FARMACIA AURORA", s=5))
        t, _ = S.email_tool("faturas_do_email", {})
        self.assertIn("Compras do cartão (pelo aviso do banco)", t)
        eid = self.items()[0]["id"]
        t, _ = S.email_tool("lancar_fatura_do_email", {"id": eid, "linhas": [1]})
        self.assertIn("Lançado das compras do cartão", t)
        self.assertEqual(self.rows(), ["Farmacia Aurora"])
        l = [x for x in S.load()["lancamentos"] if x["descricao"] == "Padaria Lume"][-1]
        self.assertEqual((l["valor"], l["conta"], l["cartao"]), (25.9, "c-ana", True))
        t, _ = S.email_tool("ignorar_fatura_do_email", {"id": eid})
        self.assertIn("compras do cartão", t)
        self.assertEqual(S.pending_emails(S.load()), [])

    def test_a_escolha_pela_ia(self):
        with S.LOCK:
            d = S.load()
            text, changed = tools_gerencia.call_fn("sensores_do_aviso_do_banco", {}, d, TODAY)
            self.assertEqual((changed, "Fone azul Avisos (" + ANA + "), de Ana Maria" in text, "Impressora" in text), (False, True, True))
            self.assertEqual(tools_gerencia.call_fn("sensores_do_aviso_do_banco", {"sensor": "impressora", "de_quem": "Beto"}, d, TODAY)[0], "Impressora: traz as compras do aviso do banco.")
            self.assertEqual(d["ajustes"]["compras_sensores"]["sensor.impressora"], "Beto")
            tools_gerencia.call_fn("sensores_do_aviso_do_banco", {"sensor": ANA, "usar": False}, d, TODAY)
            self.assertNotIn(ANA, d["ajustes"]["compras_sensores"])
            for wrong in ({"sensor": "geladeira"}, {"sensor": ANA, "usar": False}):
                with self.assertRaises(definitions_gerencia.ToolError):
                    tools_gerencia.call_fn("sensores_do_aviso_do_banco", wrong, d, TODAY)

    def test_a_escuta(self):
        with mock.patch.object(S, "SHOPPING_LISTENING", None):
            self.adjust(compras_sensores={BETO: "Beto", "sensor.sumiu": ""})
            state = S.shopping_state(S.load())
            self.assertEqual([(x["ent"], x["pessoa"], x["dono"], x["on"], x["sugestao"], x.get("sumiu", False)) for x in state["sensores"]],
                             [(ANA, "Ana Maria", "Ana Maria", False, True, False), (BETO, "Beto", "", True, False, False), ("sensor.sumiu", "", "", True, False, True)])
            self.assertEqual([x["ent"] for x in state["outros"]], ["sensor.impressora"])
            self.assertEqual(S.owner_of(BETO), "Beto")
            self.adjust(compras_sensores={ANA: "", BETO: ""})
        p = S._purchases_request()
        self.assertEqual((p["type"], p["trigger"]["entity_id"]), ("subscribe_trigger", [ANA, BETO]))
        self.response = notice()
        S.current_purchases()
        self.assertEqual([c for _, c, _ in self.requests], ["/states/" + ANA, "/states/" + BETO])
        self.assertEqual(self.rows(), ["Padaria Lume"])
        self.assertEqual(S._purchases_data({"variables": {"trigger": {"to_state": {"a": 1}}}}), {"a": 1})
        self.assertIsNone(S._purchases_data({}))
        self.adjust(compras_sensores={})
        self.assertIsNone(S._purchases_request())
        # a Escuta com o pedido dela: liga, trata o de agora e o que chega; mudou o pedido, conecta de novo
        requests, arrived, now = [], [], []
        wants = {"p": None}
        ws = FakeWS(lambda c: requests.append(c) or [{"id": 1, "type": "result", "success": True}, {"id": 1, "type": "event", "event": {"variables": {"trigger": {"to_state": {"n": len(requests)}}}}}])
        self.addCleanup(ws.close)
        e = S.emails.Listener(ws.url, "token-teste", arrived.append, lambda: True, lambda *a: None, waits=0.1, delay=0.05, name="Compras", request=lambda: wants["p"],
                            data=S._purchases_data, on_enable=lambda: now.append(1))
        self.addCleanup(e.stop)
        e.begin()
        time.sleep(0.3)
        self.assertEqual(requests, [], "sem nenhum celular, nem conecta")
        wants["p"] = {"type": "subscribe_trigger", "n": 1}
        self.assertTrue(wait(lambda: arrived and now))
        wants["p"] = {"type": "subscribe_trigger", "n": 2}
        self.assertTrue(wait(lambda: len(requests) >= 2 and requests[-1]["n"] == 2))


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
        self.assertIsNone(S.normalize(base)["ajustes"]["compras_sensores"], "a escolha de antes ainda não veio")
        self.assertEqual(S.normalize({"ajustes": {"compras": False}})["ajustes"]["compras_sensores"], {}, "quem ligar agora escolhe na tela")
        self.assertEqual(S.normalize({"ajustes": {"compras": True, "compras_sensores": {ANA: "Ana"}}})["ajustes"]["compras_sensores"], {ANA: "Ana"})

    def test_pelos_registros_do_home_assistant(self):
        reg = [{"entity_id": ANA, "platform": "mobile_app", "unique_id": "x_last_notification", "device_id": "d1"}]
        fake = lambda url, token, c: reg if "entity" in c["type"] else [{"id": "d1", "name": "Aparelho da Ana", "name_by_user": "Celular da Ana"}]  # noqa: E731
        people_list = mock.Mock(people_list=lambda: [{"nome": "Ana", "celulares": ["mobile_app_aparelho_da_ana"]}])
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S, "IA_MOCK", False):
            self.assertIsNone(S.notice_sensors_of_house())
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        with S.LOCK:
            d = S.load()
            d["ajustes"].update(compras=True, compras_sensores=None)
            S.save(d, version=False)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S.ws_ha, "ask", fake), \
                mock.patch.object(S, "TIP_NOTICES", people_list), mock.patch.object(S, "ha_request", lambda *a, **k: [self.PHONE]):
            self.assertEqual(S.chosen_sensors(), {ANA: ""}, "o que era achado pelo nome fica escolhido na primeira leitura")
            self.assertEqual([(x["ent"], x["pessoa"]) for x in S.notice_sensors_of_house()], [(ANA, "Ana")])
            with mock.patch.object(S.ws_ha, "ask", side_effect=OSError("caiu")):
                self.assertEqual([len(S.notice_sensors_of_house()), len(S.notice_sensors_of_house(True))], [1, 1], "guardado, e o de antes quando não responde")
            # os avisos desligados no celular: sem o serviço notify, a pessoa vem do rastreador do mesmo aparelho
            reg.append({"entity_id": "device_tracker.celular_da_ana", "platform": "mobile_app", "device_id": "d1"})
            ana = {"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.celular_da_ana"]}}
            with mock.patch.object(S, "TIP_NOTICES", mock.Mock(people_list=lambda: [{"nome": "Ana", "celulares": []}])), mock.patch.object(S, "ha_request", lambda *a, **k: [ana, self.PHONE]):
                self.assertEqual(S.notice_sensors_of_house(True)[0]["pessoa"], "Ana")
        with mock.patch.object(S, "IA_MOCK", True), mock.patch.dict(os.environ):
            os.environ.pop("GERENCIA_HA_WS", None)
            self.assertEqual(S.notice_sensors_of_house()[0]["pessoa"], "Ana")


if __name__ == "__main__":
    unittest.main()

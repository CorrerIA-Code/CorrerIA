"""O Encontrar lojas a cada e o Procurar os benefícios a cada, sozinhos no laço do servidor, e o aviso no celular de quem foi escolhido (phone_notices.py,
como no GerencIA). O Home Assistant, o mapa e a IA são de mentira; pessoas, aparelhos e lojas inventados (Ana, Beto, Mercado Exemplo)."""
import json
import os
import types
import unittest
from datetime import datetime, timedelta, timezone

from support import category, clean, clock, exists, server
from test_api_routes import RouteList

STATES = [
    {"entity_id": "person.ana", "attributes": {"friendly_name": "Ana", "user_id": "u-ana", "device_trackers": ["device_tracker.meu_celular"]}},
    {"entity_id": "person.beto", "attributes": {"friendly_name": "Beto", "user_id": "u-beto", "device_trackers": ["device_tracker.roteador_beto"]}},
    {"entity_id": "sensor.qualquer", "attributes": {}},
]
SERVICE_LIST = [{"domain": "notify", "services": {"mobile_app_celular_da_ana": {}, "notify": {}}}]
ENTITIES = {"entities": [{"ei": "device_tracker.meu_celular", "di": "d1"}, {"ei": "device_tracker.roteador_beto", "di": "d3"}]}
DEVICES = [{"id": "d1", "name": "Celular da Ana", "identifiers": [["mobile_app", "abc"]]}, {"id": "d3", "name": "Roteador", "identifiers": [["unifi", "x"]]}]
NOW = datetime(2026, 12, 12, 15, 0, tzinfo=timezone.utc)


def fake_ha(sent, failure=()):
    def rest(method, full_path, body=None):
        if full_path == "/states":
            return STATES
        if full_path == "/services":
            return SERVICE_LIST
        target = full_path.rsplit("/", 1)[1]
        if target in failure:
            raise RuntimeError("recusado")
        sent.append((target, body))
        return []
    return rest


def fake_ws(command):
    return {"config/entity_registry/list_for_display": ENTITIES, "config/device_registry/list": DEVICES}[command["type"]]


def ws_down(command):
    raise OSError("sem o WebSocket")


def offers(*groceries, pharmacies=()):
    return {"categorias": [category("mercados", list(groceries)), category("farmacias", list(pharmacies)), category("online", [("mkt-ml", "Mercado Livre", None)])]}


class Base(unittest.TestCase):
    def setUp(self):
        self.S, self.folder, self.log = server({"SUPERVISOR_TOKEN": "token-de-teste", "ECONOMIA_HOST": "a1b2c3d4-ofertas-do-bairro"})
        self.addCleanup(clean, self.folder)
        from services import phone_notices
        self.A = phone_notices
        self.sent = []
        self.S.NOTICES = phone_notices.Notices(fake_ha(self.sent), fake_ws, self.log.append)
        self.passed = 1000

    def loop(self, seconds=600):
        """Uma volta do laço do servidor, tantos segundos depois."""
        S = self.S
        self.passed += seconds
        for name in ("fuel_right_away", "publishes_list_sensors", "sync_list", "publishes_usage_sensor", "sites_on_the_spot", "cmed_right_away"):
            setattr(S, name, lambda: None)
        S.time = clock(S.time, monotonic=lambda: self.passed)
        S.clock.turn(S.clock.TASKS + S.clock.LIST)

    def pending(self):
        return self.S.read_json(os.path.join(self.S.DATA, "avisos_pendentes.json"))

    def cfg(self, **kw):
        c = {"cep": "00000-000", "raio_km": 2, "categorias": ["mercados", "farmacias", "online"], "online": {"marketplaces": ["mercadolivre"]}}
        c.update(kw)
        self.S.write_json(self.S.CONFIG, c)
        return c


class Texts(Base):
    def test_os_textos_do_aviso(self):
        A = self.A
        self.assertEqual(A.stores_text(["Mercado Exemplo"]), {"title": "🏪 Loja nova perto de casa", "message": "• Mercado Exemplo"})
        t = A.stores_text([f"Loja {i}" for i in range(7)])
        self.assertEqual(t["title"], "🏪 Lojas novas perto de casa: 7")
        self.assertEqual(t["message"].splitlines()[-1], "e mais 2", "até 5 linhas e o resto contado")
        self.assertEqual(A.benefits_text(["Mercado Exemplo: Clube Azul"])["title"], "🎁 Benefício novo de clube")
        self.assertEqual(A.benefits_text(["a", "b"])["title"], "🎁 Benefícios novos de clube: 2 lojas")
        self.assertEqual(A.app_title("🏪 X"), "EconomIA · 🏪 X")
        self.assertEqual(A.app_title("EconomIA · 🏪 X"), "EconomIA · 🏪 X", "o nome do app uma vez só")
        self.assertEqual(A.app_title(""), "EconomIA")
        self.assertEqual(A.app_address("a1b2c3d4-ofertas-do-bairro"), "/app/a1b2c3d4_ofertas_do_bairro")
        self.assertIsNone(A.app_address("meu-computador"), "fora do Home Assistant")

    def test_as_pessoas_e_os_celulares(self):
        A = self.A
        self.assertEqual(A.phone_notice.slug("Relógio da Ana"), "relogio_da_ana")
        self.assertIsNone(A.phone_notice.devices(None, []))
        p = self.S.NOTICES.people_list()
        self.assertEqual([(x["id"], x["nome"], x["celulares"]) for x in p], [("person.ana", "Ana", ["mobile_app_celular_da_ana"]), ("person.beto", "Beto", [])],
                         "o celular pelo aparelho do app, não pelo nome do rastreador; o roteador não é celular")
        self.assertIs(self.S.NOTICES.people_list(), p, "guardado por um minuto")
        without = A.Notices(fake_ha([]), ws_down, self.log.append)
        self.assertEqual(without.people_list()[0]["celulares"], [], "sem os registros, pelo id do rastreador (mobile_app_meu_celular não existe)")
        self.assertTrue(any("sem os registros" in str(m) for m in self.log))
        self.assertEqual(A.phone_notice.phones(["device_tracker.celular_da_ana"], {"mobile_app_celular_da_ana"}), ["mobile_app_celular_da_ana"])

    def test_enviar(self):
        n = self.S.NOTICES.submit(["mobile_app_celular_da_ana"], self.A.stores_text(["Mercado Exemplo"]), "t1", full_path="/mais/lojas")
        self.assertEqual(n, 1)
        target, body = self.sent[0]
        self.assertEqual((target, body["title"]), ("mobile_app_celular_da_ana", "EconomIA · 🏪 Loja nova perto de casa"))
        self.assertEqual(body["data"]["url"], "/app/a1b2c3d4_ofertas_do_bairro/mais/lojas")
        self.assertEqual((body["data"]["notification_icon"], body["data"]["group"]), ("mdi:receipt-text-outline", "economia-lojas"))
        bad = self.A.Notices(fake_ha([], failure=("mobile_app_celular_da_ana",)), fake_ws, self.log.append)
        self.assertEqual(bad.submit(["mobile_app_celular_da_ana"], {"title": "x", "message": "y"}, "t"), 0, "o Home Assistant recusou")


class DueDates(Base):
    def test_a_cada(self):
        S = self.S
        self.assertEqual((S.each_store({"cep": "01001-000"}), S.ben_each({"cep": "01001-000"}), S.each_store({})), (30, 30, 0), "de início, uma vez por mês; antes de a casa dizer onde fica, nada")
        self.assertEqual((S.each_store({"lojas_cada": 15}), S.ben_each({"ben_cada": 60})), (15, 60))
        # Qualquer número de 1 a 365
        self.assertEqual((S.each_store({"lojas_cada": 10}), S.each_store({"lojas_cada": 1}), S.ben_each({"ben_cada": 365})), (10, 1, 365), "o do Outro")
        self.assertEqual((S.each_store({"lojas_cada": 366}), S.each_store({"lojas_cada": -7}), S.each_store({"lojas_cada": True}), S.ben_each({"ben_cada": "x"})),
                         (30, 30, 30, 30), "fora da faixa, o de início")

    def test_as_lojas_dos_beneficios(self):
        S = self.S
        cfg = self.cfg(online={"marketplaces": ["mercadolivre", "amazon"]})
        of = offers(("m-longe", "Mercado Longe Exemplo", 1.8), ("m-perto", "Mercado Perto Exemplo", 0.4), ("m-fora", "Mercado Fora Exemplo", 9),
                     pharmacies=[("f-1", "Farmácia Exemplo", 1.0)])
        S.write_json(S.CLUBS_FILE, {S.store_key("Farmácia Exemplo"): {"clube": "Clube", "em": (NOW - timedelta(days=10)).isoformat()},
                                      S.store_key("Mercado Longe Exemplo"): {"clube": "Clube", "em": (NOW - timedelta(days=40)).isoformat()}})
        self.assertEqual(S.stores_from_benefits(cfg, of, 30, NOW), ["Mercado Perto Exemplo", "Mercado Longe Exemplo", "Mercado Livre", "Amazon"],
                         "da mais perto; a procurada há 10 dias fica, a de 40 dias volta; a longe não é acompanhada; os marketplaces")
        self.assertEqual(S.stores_from_benefits(dict(cfg, categorias=["mercados"]), of, 60, NOW), ["Mercado Perto Exemplo"])
        self.assertEqual(S.stores_from_benefits(dict(cfg, online={"marketplaces": []}), of, 60, NOW), ["Mercado Perto Exemplo"], "1.153.0: todas as lojas online desmarcadas")
        many_list = offers(*[(f"m{i}", f"Mercado {i:02d}", i / 100) for i in range(30)])
        self.assertEqual(len(S.stores_from_benefits(cfg, many_list, 30, NOW)), S.BEN_BATCH)


class StoresAlone(Base):
    def setUp(self):
        super().setUp()
        self.map_data = []
        S = self.S

        def map_data(datum):
            self.map_data.append(datum)
            if self.failure:
                return {"ok": False, "msg": "O mapa não respondeu."}
            S.write_json(S.OFFERS, offers(("m-a", "Mercado Azul Exemplo", 0.5), ("m-n", "Mercado Exemplo Novo", 1.0)))
            S.write_json(S.MAP_STORES, {"em": S.now(), "lojas": []})
            return {"ok": True, "msg": "ok"}
        self.failure = False
        S.refresh_map_stores = map_data
        S.write_json(S.OFFERS, offers(("m-a", "Mercado Azul Exemplo", 0.5)))

    def runs(self):
        t = self.S.stores_on_the_spot(NOW)
        if t:
            t.join(5)
        return t

    def test_desligado_nao_roda(self):
        self.cfg(lojas_em_dia=False)
        self.assertIsNone(self.runs())
        self.assertEqual(self.map_data, [])

    def test_a_loja_nova_vai_para_o_celular(self):
        S = self.S
        self.cfg(lojas_cada=7, lojas_aviso=True, lojas_para=["person.ana", "person.beto"])
        S.write_json(S.MAP_STORES, {"em": (NOW - timedelta(days=8)).isoformat()})
        self.assertIsNotNone(self.runs())
        self.assertEqual(len(self.map_data), 1)
        self.assertEqual([(a, c["title"], c["message"]) for a, c in self.sent],
                         [("mobile_app_celular_da_ana", "EconomIA · 🏪 Loja nova perto de casa", "• Mercado Exemplo Novo")], "a Ana; o Beto não tem celular")
        self.assertFalse(S.ROUTINE["lojas_rodando"])
        self.assertIsNone(S.stores_on_the_spot(datetime.now(timezone.utc)), "o mapa acabou de ser lido")

    def test_o_aviso_que_nenhum_celular_recebeu_sai_de_novo(self):
        S = self.S
        self.cfg(lojas_cada=7, lojas_aviso=True, lojas_para=["person.ana"])
        S.NOTICES = self.A.Notices(fake_ha(self.sent, failure=("mobile_app_celular_da_ana",)), fake_ws, self.log.append)
        self.assertIsNotNone(self.runs())
        self.loop()
        self.assertEqual(self.sent, [], "recusado")
        S.NOTICES = self.A.Notices(fake_ha(self.sent), fake_ws, self.log.append)
        self.loop(60)
        self.assertEqual(self.sent, [], "de 10 em 10 minutos, e não a cada volta do laço")
        self.loop(540)
        self.assertEqual([(a, c["message"]) for a, c in self.sent], [("mobile_app_celular_da_ana", "• Mercado Exemplo Novo")])
        self.loop()
        self.assertEqual((len(self.sent), self.pending()), (1, {}), "uma vez só")

    def test_o_que_ficou_para_tras_vai_com_o_novo_e_tem_prazo(self):
        S = self.S
        self.cfg(lojas_cada=7, lojas_aviso=True, lojas_para=["person.ana"])
        day = lambda n: (datetime.strptime(S.today_br(), "%Y-%m-%d") - timedelta(days=n)).date().isoformat()  # noqa: E731
        file = os.path.join(S.DATA, "avisos_pendentes.json")
        S.write_json(file, {"lojas": {"Mercado Velho Exemplo": day(3), "Mercado Azul Exemplo": day(2)}})
        self.assertIsNotNone(self.runs())
        self.assertEqual([c["message"] for _, c in self.sent], ["• Mercado Azul Exemplo\n• Mercado Exemplo Novo"], "o de três dias atrás já não é novidade")
        S.write_json(file, {"lojas": {"Mercado Azul Exemplo": day(0)}})
        self.cfg(lojas_aviso=False, lojas_para=["person.ana"])
        self.loop()
        self.assertEqual((len(self.sent), self.pending()), (1, {}), "com o aviso desligado, nada fica esperando")

    def test_sem_aviso_e_o_prazo(self):
        S = self.S
        self.cfg(lojas_cada=15, lojas_aviso=False, lojas_para=["person.ana"])
        S.write_json(S.MAP_STORES, {"em": (NOW - timedelta(days=10)).isoformat()})
        self.assertIsNone(self.runs(), "ainda no prazo")
        S.write_json(S.MAP_STORES, {"em": (NOW - timedelta(days=16)).isoformat()})
        self.assertIsNotNone(self.runs())
        self.assertEqual(self.sent, [], "o Avisar no celular desligado")
        self.cfg(lojas_cada=15, lojas_aviso=True, lojas_para=[])
        self.assertEqual(S.notify(S.load_config(), "lojas", {"title": "x", "message": "y"}, "g", "c"), 0, "ninguém escolhido")
        self.cfg(lojas_cada=15, lojas_aviso=True, lojas_para=["person.beto"])
        self.assertEqual(S.notify(S.load_config(), "lojas", {"title": "x", "message": "y"}, "g", "c"), 0, "só quem não tem celular")

        def outside(method, full_path, body=None):
            raise S.SearchError("Não consegui falar com o Home Assistant.")
        S.NOTICES = self.A.Notices(outside, fake_ws, self.log.append)
        self.assertEqual(S.notify(S.load_config(), "lojas", {"title": "x", "message": "y"}, "g", "c"), 0, "o Home Assistant fora")
        self.assertIn("Aviso no celular: Não consegui falar com o Home Assistant.", self.log)

    def test_a_busca_rodando_e_o_mapa_que_falhou(self):
        S = self.S
        self.cfg(lojas_cada=7)
        S.SEARCH["rodando"] = True
        self.addCleanup(S.SEARCH.__setitem__, "rodando", False)
        self.assertIsNone(self.runs(), "uma busca rodando")
        S.SEARCH["rodando"] = False
        self.failure = True
        self.assertIsNotNone(self.runs(), "sem o mapa guardado")
        self.assertEqual(S.ROUTINE["lojas_falhou"], NOW)
        self.assertIn("Encontrar lojas sozinho: O mapa não respondeu.", self.log)
        self.assertIsNone(S.stores_on_the_spot(NOW + timedelta(hours=1)), "espera 6 horas depois da falha")
        self.failure = False
        t = S.stores_on_the_spot(NOW + timedelta(hours=7))
        t.join(5)
        self.assertIsNone(S.ROUTINE["lojas_falhou"])


class AutoBenefits(Base):
    def setUp(self):
        super().setUp()
        S = self.S
        self.requests, self.resp, self.error = [], {}, None

        def club(datum):
            self.requests.append(datum["nome"])
            if self.error:
                raise S.SearchError(self.error)
            r = dict(self.resp.get(datum["nome"]) or {"clube": None, "beneficios": []}, em=S.now(), loja=datum["nome"])
            all_items = S.read_json(S.CLUBS_FILE, {}) or {}
            all_items[S.store_key(datum["nome"])] = r
            S.write_json(S.CLUBS_FILE, all_items)
            return r
        S.club_benefits = club
        S.write_json(S.OFFERS, offers(("m-a", "Mercado Azul Exemplo", 0.5), ("m-v", "Mercado Verde Exemplo", 1.0)))

    def runs(self):
        t = self.S.ben_right_away(NOW)
        if t:
            t.join(5)
        return t

    def test_ben_novos(self):
        S = self.S
        r = {"clube": "Clube Azul", "beneficios": [{"titulo": "Preço de clube"}, {"titulo": "Cashback"}, {"titulo": "Frete grátis"}]}
        self.assertEqual(S.ben_new({}, r), "Clube Azul", "o clube que apareceu")
        self.assertEqual(S.ben_new({"clube": "Clube Azul", "beneficios": [{"titulo": "preço de clube"}]}, r), "Clube Azul · Cashback e mais 1")
        self.assertEqual(S.ben_new({"clube": "Clube Azul", "beneficios": [{"titulo": "Preço de clube"}, {"titulo": "Frete grátis"}]}, r), "Clube Azul · Cashback")
        self.assertEqual(S.ben_new(r, r), "", "nada novo")
        self.assertEqual(S.ben_new({}, {"clube": None}), "", "sem clube")

    def test_uma_vez_por_dia_e_so_com_a_ia(self):
        S = self.S
        self.cfg(ben_cada=30, usar_ia=False)
        self.assertIsNone(self.runs(), "a IA desligada")
        self.cfg(lojas_em_dia=False, ben_cada=30)
        self.assertIsNone(self.runs(), "o Manter as lojas em dia desligado")
        self.cfg(ben_cada=30, ben_aviso=True, ben_para=["person.ana"])
        self.resp = {"Mercado Azul Exemplo": {"clube": "Clube Azul", "beneficios": [{"titulo": "Preço de clube", "detalhe": ""}]}}
        self.assertIsNotNone(self.runs())
        self.assertEqual(self.requests, ["Mercado Azul Exemplo", "Mercado Verde Exemplo", "Mercado Livre"])
        self.assertEqual([(c["title"], c["message"]) for _, c in self.sent], [("EconomIA · 🎁 Benefício novo de clube", "• Mercado Azul Exemplo: Clube Azul")])
        self.assertEqual(S.ROUTINE["ben_dia"], S.today_br())
        self.assertIsNone(self.runs(), "uma vez por dia")
        S.ROUTINE["ben_dia"] = ""
        self.assertIsNone(self.runs(), "todas procuradas há pouco")

    def test_o_beneficio_que_nenhum_celular_recebeu_sai_de_novo(self):
        S = self.S
        self.cfg(ben_cada=30, ben_aviso=True, ben_para=["person.ana"])
        self.resp = {"Mercado Azul Exemplo": {"clube": "Clube Azul", "beneficios": []}}
        S.NOTICES = self.A.Notices(fake_ha(self.sent, failure=("mobile_app_celular_da_ana",)), fake_ws, self.log.append)
        self.assertIsNotNone(self.runs())
        S.NOTICES = self.A.Notices(fake_ha(self.sent), fake_ws, self.log.append)
        self.loop()
        self.assertEqual([c["message"] for _, c in self.sent], ["• Mercado Azul Exemplo: Clube Azul"])

    def test_tres_erros_seguidos_param(self):
        S = self.S
        S.write_json(S.OFFERS, offers(*[(f"m{i}", f"Mercado {i}", i / 10) for i in range(6)]))
        self.cfg(ben_cada=60, ben_aviso=True, ben_para=["person.ana"])
        self.error = "A IA não respondeu."
        self.assertIsNotNone(self.runs())
        self.assertEqual(len(self.requests), 3)
        self.assertEqual(self.sent, [])
        self.assertFalse(S.ROUTINE["ben_rodando"])
        self.assertIn("Benefícios de Mercado 0: A IA não respondeu.", self.log)

    def test_a_cota_acabou(self):
        S = self.S
        self.cfg(ben_cada=90)
        S.write_json(S.CLUBS_FILE, {S.store_key("Mercado Verde Exemplo"): {"clube": "Clube Verde", "em": "2026-12-01"}})
        S.club_benefits = lambda datum: (self.requests.append(datum["nome"]), (_ for _ in ()).throw(S.QuotaError("A cota da IA acabou.")))
        self.assertIsNotNone(self.runs())
        self.assertEqual(self.requests, ["Mercado Azul Exemplo"], "a cota acabou: para na hora")
        self.assertIn("Mercado Verde Exemplo", S.stores_from_benefits(S.load_config(), S.read_json(S.OFFERS, {}), 90, NOW), "a data sem o fuso conta como velha")


class ItemPriceDropped(Base):
    """O Item da lista baixou de preço: depois da busca, uma mensagem só com até 3 itens abaixo da média do histórico; o mesmo preço não avisa de
    novo, nem quando a loja falha uma busca e volta."""

    def setUp(self):
        super().setUp()
        self.today = "2026-12-12"
        self.S.today_br = lambda: self.today

    def assemble(self, **kw):
        self.cfg(**dict(dict(baixou_aviso=True, baixou_para=["person.ana"], lista=[{"produto": p} for p in ("Café 500 g", "Leite integral", "Arroz 5 kg", "Azeite 500 ml", "Banana")]), **kw))

    def search(self, day=None, **price_values):
        """O que a busca deixa gravado: o preço de agora de cada item (no Mercado Azul Exemplo); depois dela, o aviso."""
        S = self.S
        self.today = day or self.today
        names = {"cafe": "Café 500 g", "leite": "Leite integral", "arroz": "Arroz 5 kg", "azeite": "Azeite 500 ml", "banana": "Banana"}
        S.write_json(S.OFFERS, dict(offers(("m-a", "Mercado Azul Exemplo", 0.5)), lista=[{"produto": names[k], "precos": {"m-a": v}} for k, v in price_values.items()]))
        self.sent.clear()
        return [x["produto"] for x in S.notify_what_dropped()]

    def history_log(self, **price_values):
        names = {"cafe": "cafe 500 g", "leite": "leite integral", "arroz": "arroz 5 kg", "azeite": "azeite 500 ml", "banana": "banana"}
        self.S.write_json(self.S.DAY_PRICES, {names[k]: {"nome": names[k], "dias": {f"2026-12-{d:02d}": [v, "Mercado Azul Exemplo"] for d in (2, 5, 8)}} for k, v in price_values.items()})

    def test_uma_mensagem_so_com_os_de_maior_diferenca(self):
        S = self.S
        self.assemble()
        self.history_log(cafe=20, leite=5, arroz=30, azeite=40, banana=7)
        self.assertEqual(self.search(cafe=16, leite=4.9, arroz=20, azeite=36, banana=6), ["Arroz 5 kg", "Café 500 g", "Banana", "Azeite 500 ml"], "o leite, 2% abaixo, não")
        self.assertEqual(len(self.sent), 1)
        target, m = self.sent[0]
        self.assertEqual((target, m["title"]), ("mobile_app_celular_da_ana", "EconomIA · 📉 Itens da lista baixaram de preço: 4"))
        self.assertEqual(m["message"], "• Arroz 5 kg: R$ 20,00 em Mercado Azul Exemplo, 27% abaixo da média\n• Café 500 g: R$ 16,00 em Mercado Azul Exemplo, 16% abaixo da média\n"
                                       "• Banana: R$ 6,00 em Mercado Azul Exemplo, 11% abaixo da média\ne mais 1")
        self.assertEqual((m["data"]["url"], m["data"]["tag"], m["data"]["channel"]), ("/app/a1b2c3d4_ofertas_do_bairro/agora", "economia-precos", "Preços que baixaram"))
        self.assertEqual((self.search(cafe=16, leite=4.9, arroz=20, azeite=36, banana=6), self.sent), ([], []), "a busca seguinte, com os mesmos preços")
        self.assertEqual(self.search(cafe=14, leite=4.9, arroz=21, azeite=36, banana=6), ["Café 500 g"], "mais baixo avisa; mais alto que o do aviso, não")
        self.assertEqual(self.sent[0][1]["title"], "EconomIA · 📉 Item da lista baixou de preço")
        self.assertEqual(S.read_json(S.DROPPED)["cafe 500 g"], {"preco": 14, "visto": "2026-12-12"})

    def test_o_que_subiu_e_voltou(self):
        self.assemble()
        self.history_log(cafe=20)
        self.assertEqual(self.search(cafe=15), ["Café 500 g"])
        self.assertEqual(self.search("2026-12-13", cafe=20), [])
        self.assertEqual(self.search("2026-12-14", cafe=15), [], "a loja falhou uma busca: não é novidade")
        self.assertEqual(self.search("2026-12-15", cafe=20), [])
        self.assertEqual(self.search("2026-12-22", cafe=15), ["Café 500 g"], "uma semana sem o preço baixo: avisa outra vez")
        self.assertEqual(self.search("2027-01-20", cafe=15), [], "o mesmo preço, buscado um mês depois")

    def test_os_prazos_no_dia_exato(self):
        """Faz 7 dias que não se via o preço baixo: avisa outra vez nesse dia, e não na véspera. E 3 dias de preço, com o de hoje, já bastam."""
        S = self.S
        self.assemble()
        for day, says in (("2026-12-18", []), ("2026-12-19", ["Café 500 g"])):
            with self.subTest(day=day):
                S.write_json(S.DROPPED, {})
                self.history_log(cafe=20)
                self.assertEqual(self.search("2026-12-12", cafe=15), ["Café 500 g"])
                self.assertEqual(self.search("2026-12-13", cafe=20), [])
                self.assertEqual(self.search(day, cafe=15), says)
        for before, says in ((1, []), (2, ["Café 500 g"])):
            with self.subTest(before=before):
                S.write_json(S.DROPPED, {})
                S.write_json(S.DAY_PRICES, {"cafe 500 g": {"nome": "Café 500 g", "dias": {f"2026-12-0{d}": [20, "Mercado Azul Exemplo"] for d in range(1, before + 1)}}})
                self.assertEqual(self.search("2026-12-12", cafe=10), says)

    def test_a_porcentagem_da_casa_e_o_centavo_a_menos(self):
        """A média leva o preço de hoje: com três dias a R$ 20,00, R$ 17,45 fica 10% abaixo de R$ 19,36, e R$ 17,60, 9% abaixo de R$ 19,40."""
        S = self.S
        self.assemble(opcoes={"baixou_pct": 10})
        for price, says in ((17.6, []), (17.45, ["Café 500 g"])):
            with self.subTest(price=price):
                self.history_log(cafe=20, leite=5)
                self.assertEqual(self.search(cafe=price), says, "e o leite, sem preço agora, não atrapalha")
        self.assertEqual(self.search(cafe=17.4), ["Café 500 g"], "5 centavos a menos que o do último aviso: avisa")
        self.assertEqual(S.read_json(S.DROPPED)["cafe 500 g"]["preco"], 17.4)

    def test_quem_nao_entra(self):
        S = self.S
        self.history_log(cafe=20, leite=5, arroz=30, azeite=40)
        h = S.read_json(S.DAY_PRICES)
        h["arroz 5 kg"]["dias"] = {"2026-12-02": [30, "Mercado Azul Exemplo"]}
        S.write_json(S.DAY_PRICES, h)
        price_values = dict(cafe=10, leite=3, arroz=15, azeite=20, banana=1)
        all_lists = {"opcoes": {"listas": True}, "listas": [{"id": "s", "nome": "Semanal", "comprados": ["leite integral"]}]}
        self.assemble(lista=[{"produto": "Café 500 g", "compras": ["2026-12-12"]}, {"produto": "Leite integral", "listas": ["s"]}, {"produto": "Arroz 5 kg"}, {"produto": "Banana"}], **all_lists)
        self.assertEqual(self.search(**price_values), [], "o comprado hoje, o comprado na lista pronta, o de 2 dias de preço, o sem histórico e o fora da lista")
        self.assertEqual(self.S.below_average(S.load_config())[1], {"arroz 5 kg", "banana"})
        self.assemble(baixou_aviso=False)
        self.assertEqual((self.search(**price_values), S.read_json(S.DROPPED)), ([], None), "desligada")
        self.assemble(baixou_para=[])
        self.assertEqual((self.search(**price_values), S.read_json(S.DROPPED)), ([], None), "sem ninguém escolhido, nada fica como avisado")
        self.assemble()
        self.assertEqual(self.search(**price_values), ["Azeite 500 ml", "Café 500 g", "Leite integral"], "a mesma diferença: pelo nome")

    def test_o_aviso_que_nao_foi_e_o_que_saiu_da_lista(self):
        S = self.S
        self.assemble()
        self.history_log(cafe=20)
        S.NOTICES = self.A.Notices(fake_ha(self.sent, failure=("mobile_app_celular_da_ana",)), fake_ws, self.log.append)
        self.assertEqual((self.search(cafe=15), S.read_json(S.DROPPED)), ([], None), "o Home Assistant recusou")
        S.NOTICES = self.A.Notices(fake_ha(self.sent), fake_ws, self.log.append)
        self.assertEqual(self.search(cafe=15), ["Café 500 g"], "vai na próxima")
        S.write_json(S.DROPPED, dict(S.read_json(S.DROPPED), estranho=7, leite={"preco": "x"}))
        self.assemble(lista=[{"produto": "Leite integral"}])
        self.assertEqual((self.search(leite=5), S.read_json(S.DROPPED)), ([], {}), "o que saiu da lista é esquecido")
        S.write_json(S.DROPPED, {"torto": 1})
        self.assertEqual((self.search(leite=5), S.read_json(S.DROPPED)), ([], {}))
        self.assertIn("baixou.json", S.BACKUP_FILE)
        S.reset()
        self.assertFalse(exists(S, S.DROPPED), "o Começar do zero apaga")


class Tools(Base):
    def test_o_aviso_do_que_baixou(self):
        """A chave Item da lista baixou de preço, pelo CorrerIA."""
        S = self.S
        self.cfg(baixou_para=["person.ana"])
        uses = lambda name, **a: S.use_tool(name, a, "Claude")  # noqa: E731
        self.assertIs(json.loads(uses("opcoes"))["avisar_item_que_baixou"], False, "desligada de início")
        self.assertEqual(uses("mudar_opcoes", avisar_item_que_baixou=True), "Opções mudadas: avisa os itens da lista que baixaram de preço no celular.")
        self.assertEqual((S.load_config()["baixou_aviso"], json.loads(uses("opcoes"))["avisar_item_que_baixou"]), (True, True))
        self.assertIn("não avisa os itens da lista", uses("mudar_opcoes", avisar_item_que_baixou=False))
        with self.assertRaisesRegex(S.ToolError, "avisar_item_que_baixou: true ou false"):
            uses("mudar_opcoes", avisar_item_que_baixou="talvez")

    def test_opcoes_e_mudar_opcoes(self):
        S = self.S
        self.cfg()
        uses = lambda name, **a: S.use_tool(name, a, "Claude")  # noqa: E731
        t = uses("mudar_opcoes", encontrar_lojas_a_cada_dias=15, beneficios_a_cada_dias=90, avisar_lojas_novas=True, avisar_beneficios_novos=False)
        self.assertEqual(t, "Opções mudadas: avisa as lojas novas no celular; não avisa os benefícios novos no celular; encontrar lojas a cada 15 dias; procurar os benefícios a cada 90 dias.")
        op = json.loads(uses("opcoes"))
        self.assertEqual((op["encontrar_lojas_a_cada_dias"], op["beneficios_a_cada_dias"], op["avisar_lojas_novas"], op["avisar_beneficios_novos"]), (15, 90, True, False))
        self.assertIn("as lojas e os benefícios só quando pedido", uses("mudar_opcoes", encontrar_lojas_a_cada_dias=0))
        self.assertIn("encontrar lojas a cada 10 dias; procurar os benefícios a cada 1 dia", uses("mudar_opcoes", encontrar_lojas_a_cada_dias=10, beneficios_a_cada_dias=1))
        self.assertEqual(json.loads(uses("opcoes"))["encontrar_lojas_a_cada_dias"], 10, "o número livre, como o Outro da tela")
        for args, error in ((dict(encontrar_lojas_a_cada_dias=366), "encontrar_lojas_a_cada_dias: de 1 a 365 dias, ou 0"), (dict(beneficios_a_cada_dias=True), "de 1 a 365 dias"),
                           (dict(avisar_lojas_novas="talvez"), "true ou false")):
            with self.assertRaisesRegex(S.ToolError, error):
                uses("mudar_opcoes", **args)


class Phone(Base):
    def test_pessoas_e_testar(self):
        S = self.S
        self.cfg()
        self.assertEqual(S.notice_people("u-ana"), [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True},
                                                    {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False}])
        self.assertEqual(S.testar_aviso("u-ana", "lojas"), {"enviados": 1})
        self.assertEqual(self.sent[-1][1]["message"], "Exemplo:\n• Mercado Exemplo", "sem lojas, o exemplo")
        S.write_json(S.CLUBS_FILE, {"a": {"clube": "Clube Azul", "loja": "Mercado Azul Exemplo", "em": "2026-12-01"}, "b": {"clube": None}})
        S.testar_aviso("u-ana", "beneficios")
        self.assertEqual((self.sent[-1][1]["message"], self.sent[-1][1]["data"]["tag"]), ("Exemplo:\n• Mercado Azul Exemplo: Clube Azul", "economia-beneficios-teste"))
        S.testar_aviso("u-ana", "baixou")
        self.assertEqual(self.sent[-1][1]["message"], "Exemplo:\n• Café 500 g: R$ 18,90 em Mercado Exemplo, 12% abaixo da média", "nada abaixo da média: o exemplo")
        self.cfg(lista=[{"produto": "Arroz 5 kg"}])
        S.write_json(S.DAY_PRICES, {"arroz 5 kg": {"nome": "Arroz 5 kg", "dias": {f"2026-12-{d:02d}": [30, "Mercado Azul Exemplo"] for d in (2, 5, 8)}}})
        S.write_json(S.OFFERS, dict(offers(("m-a", "Mercado Azul Exemplo", 0.5)), lista=[{"produto": "Arroz 5 kg", "precos": {"m-a": 20}}]))
        S.testar_aviso("u-ana", "baixou")
        m = self.sent[-1][1]
        self.assertEqual((m["message"], m["data"]["tag"], m["data"]["url"]), ("Exemplo:\n• Arroz 5 kg: R$ 20,00 em Mercado Azul Exemplo, 27% abaixo da média", "economia-precos-teste", "/app/a1b2c3d4_ofertas_do_bairro/agora"))
        self.assertIsNone(S.read_json(S.DROPPED), "o Testar não conta como avisado")
        for uid, error in (("u-beto", "Nenhum celular ligado a você"), ("u-outro", "não está ligada a uma pessoa"), (None, "não está ligada a uma pessoa")):
            with self.assertRaisesRegex(S.SearchError, error):
                S.testar_aviso(uid)
        S.NOTICES = self.A.Notices(fake_ha([], failure=("mobile_app_celular_da_ana",)), fake_ws, self.log.append)
        with self.assertRaisesRegex(S.SearchError, "não chegou"):
            S.testar_aviso("u-ana")

    def test_pessoas_com_a_cor_da_cronologia(self):
        """A `cor` de cada pessoa vem do `pessoas` do integracao.json da CronologIA, achada pelo nome (o inteiro ou, senão, o primeiro nome que só
        uma tem); sem achar, sem cor."""
        S = self.S
        self.cfg()
        os.makedirs(os.path.dirname(S.CRONOLOGIA_FILE), exist_ok=True)
        with open(S.CRONOLOGIA_FILE, "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "pessoas": [{"nome": "Ana Souza", "pet": False, "cor": "rosa"}, {"nome": "Rex", "pet": True, "cor": "ouro"}]}, f)
        self.addCleanup(os.remove, S.CRONOLOGIA_FILE)
        self.assertEqual([p.get("cor") for p in S.notice_people("u-ana")], ["rosa", None])

    def test_fora_do_home_assistant(self):
        S = self.S
        S.ha_token = lambda: ""
        for f in (lambda: S.notice_people("u-ana"), lambda: S.testar_aviso("u-ana")):
            with self.assertRaisesRegex(S.SearchError, "Fora do Home Assistant"):
                f()
        self.cfg(lojas_aviso=True, lojas_para=["person.ana"])
        self.assertEqual(S.notify(S.load_config(), "lojas", {"title": "x", "message": "y"}, "g", "c"), 0)


class NoticeRoutes(RouteList):
    def test_as_rotas(self):
        from services import phone_notices
        S, sent = self.S, []
        S.ha_token = lambda: "token-de-teste"
        S.NOTICES = phone_notices.Notices(fake_ha(sent), fake_ws, lambda *a: None)
        st, d = self.asks("GET", "/api/avisos/pessoas", hdr={"X-Remote-User-Id": "u-beto"})
        self.assertEqual((st, [(p["nome"], p["eu"]) for p in d["pessoas"]]), (200, [("Ana", False), ("Beto", True)]))
        self.assertEqual(self.asks("POST", "/api/avisos/testar", {"tipo": "beneficios"}, hdr={"X-Remote-User-Id": "u-ana"}), (200, {"enviados": 1}))
        self.assertEqual(sent[-1][1]["data"]["group"], "economia-beneficios")
        for kind, group in (("baixou", "economia-precos"), ("lojas", "economia-lojas"), (["x"], "economia-lojas")):
            self.assertEqual(self.asks("POST", "/api/avisos/testar", {"tipo": kind}, hdr={"X-Remote-User-Id": "u-ana"})[0], 200)
            self.assertEqual(sent[-1][1]["data"]["group"], group)
        self.assertEqual(self.asks("POST", "/api/avisos/testar", {}, hdr={"X-Remote-User-Id": "u-beto"}), (400, {"erro": "Nenhum celular ligado a você."}))
        S.ha_token = lambda: ""
        self.assertEqual(self.asks("GET", "/api/avisos/pessoas")[1], {"pessoas": None, "erro": "Fora do Home Assistant não dá para avisar no celular."})

        def line_break(force=False):
            raise RuntimeError("caiu")
        S.ha_token = lambda: "token-de-teste"
        S.NOTICES.people_list = line_break
        self.assertEqual(self.asks("GET", "/api/avisos/pessoas")[1], {"pessoas": None, "erro": "Não consegui ver as pessoas da casa."})


class InLoop(Base):
    def test_o_laco_chama_os_dois(self):
        S = self.S
        tickets_list = []
        S.stores_on_the_spot = lambda: tickets_list.append("lojas")

        def line_break():
            raise RuntimeError("caiu")
        S.ben_right_away = line_break
        self.loop()
        self.assertEqual(tickets_list, ["lojas"])
        self.assertIn("benefícios das lojas: caiu", self.log)


if __name__ == "__main__":
    unittest.main()

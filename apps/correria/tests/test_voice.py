"""CorrerIA: o que a voz do Home Assistant vê e muda, o aviso ao Supervisor, a porta com a chave e o cartão. Os apps, o Supervisor e o Home Assistant
são de mentira; casa inventada (Ana, Beto). CORRERIA_PRINTS=<pasta> guarda as fotos."""
import json
import os
import shutil
import unittest
import unittest.mock as mock

from tests.base import FakeApp, FakeServer, says_who_manages, temp_folder
from tests.test_board import Base, S, request_url
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from integrations import apps as A
from ai import tools_correria as F
from ai import house_voice as V
from data import message_log


def f(name, title, description, fields=None, writes=False, deletes=False, missing=(), **more):
    return {"nome": name, "titulo": title, "descricao": description, "grava": writes, "apaga": deletes,
            "entrada": {"type": "object", "properties": fields or {}, "required": list(missing), "additionalProperties": False}, **more}


TXT = {"type": "string"}
CRONOLOGIA = [f("agora", "O que falta hoje", "O que falta hoje na casa."), f("agenda", "Agenda", "Os compromissos.", {"de": TXT}),
              f("vacinas", "Vacinas", "As vacinas da família e as que faltam.", {"pessoa": TXT}), f("medidas", "Medidas", "Peso e pressão."),
              f("dar_pontos", "Dar pontos", "Dá pontos do placar a uma pessoa.", {"pessoa": TXT, "pontos": {"type": "integer"}}, writes=True, missing=["pessoa"]),
              f("mudar_opcoes", "Mudar opções", "Muda as opções.", writes=True), f("marcar_feito", "Marcar feito", "Marca como feito.", {"id": TXT}, writes=True),
              f("apagar_compromisso", "Apagar compromisso", "Apaga.", {"id": TXT}, writes=True, deletes=True)]
ECONOMIA = [f("lista", "Lista de compras", "O que falta comprar. " + "Uma frase comprida demais para a voz. " * 20),
            f("por_na_lista", "Pôr na lista", "Põe itens na lista.", {"itens": {"type": "array", "items": {"type": ["string", "null"], "maxLength": 80}},
                                                                    "quando": {"type": "string", "enum": ["hoje", None], "description": "o dia"}}, writes=True, missing=["itens"])]


class Home(unittest.TestCase):
    """Três apps ligados: CronologIA, EconomIA e GerencIA."""

    def setUp(self):
        self.share = temp_folder(self)
        self.apps = {}
        for app, name, item_list in (("cronologia", "CronologIA", CRONOLOGIA), ("economia", "EconomIA", ECONOMIA), ("gerencia", "GerencIA", None)):
            a = FakeApp(name, item_list)
            self.addCleanup(a.close)
            self.apps[app] = a
            answers = a.route_list["/api/integracao/ferramentas"]
            a.route_list["/api/integracao/ferramentas"] = lambda h, c, r=answers, n=name: r(h, c) if h.command == "GET" or c["nome"] in ("resumo", "lancar", "apagar") else self.done(n, c)
            a.publish(self.share, app)
        self.done_list, self.noted, self.read_set = [], [], []
        self.c = {"voz_muda": False, "voz_fora": ["gerencia"]}
        self.v = V.Tools(F.Tools(A.Apps(self.share, lambda *a: None, cache=0), lambda *a: None), lambda: self.c,
                               note_down=lambda *a: self.noted.append(a), has_read=lambda *a: self.read_set.append(a))

    def done(self, app, c):
        self.done_list.append((app, c["nome"], c["argumentos"], c.get("pessoa")))
        return 200, {"texto": f"{app}: {c['nome']}." + ("\nlinha comprida da resposta" * 400 if c["nome"] == "vacinas" and c["argumentos"].get("pessoa") == "todos" else "")}

    def names(self):
        return [x["id"] for x in self.v.every_one()]


class WhatVoiceSees(Home):
    def test_de_inicio_so_le_e_sem_o_dinheiro(self):
        self.assertEqual(self.names(), ["cronologia_agora", "cronologia_agenda", "economia_lista", "correria_procurar_ferramenta", "correria_usar_ferramenta"])
        t = {x["id"]: x for x in self.v.every_one()}
        self.assertTrue(t["economia_lista"]["descricao"].endswith("para a voz." + V.LISTEN), "a descrição para no fim de uma frase")
        self.assertLessEqual(len(t["economia_lista"]["descricao"]), V.DESCRIPTION_MAX + len(V.LISTEN) + 1)
        self.assertIn("nome de um remédio", t["cronologia_agora"]["descricao"])
        self.assertIn("nos módulos (CronologIA)", t["correria_procurar_ferramenta"]["descricao"])
        self.c["voz_fora"] = []
        self.assertIn("gerencia_resumo", self.names())
        self.c["voz_fora"] = list(V.APPS)
        self.assertEqual(self.names(), [], "sem app nenhum, nem a busca")

    def test_ver_e_mudar_nunca_apaga(self):
        self.c = {"voz_muda": True, "voz_fora": []}
        self.assertEqual(self.names()[3:], ["gerencia_resumo", "economia_por_na_lista", "cronologia_marcar_feito", "gerencia_lancar", "correria_procurar_ferramenta", "correria_usar_ferramenta"])
        for fid in ("cronologia_apagar_compromisso", "cronologia_mudar_opcoes", "cronologia_medidas", "gerencia_apagar"):
            self.assertIsNone(self.v.find(fid), fid)
            text, error = self.v._use_another(fid, {}, {}, V.CLIENT)
            self.assertEqual((text[:26], error), ("Não conheço essa ferramenta"[:26], True))
        uses = next(x for x in self.v.every_one() if x["nome"] == "usar_ferramenta")
        self.assertEqual((uses["age"], uses["grava"]), (True, False), "avisa o Home Assistant de que muda, e quem anota é a de dentro")
        self.assertEqual(self.v.is_muted("gerencia_x"), "")
        self.assertIn("GerencIA", self.v.instructions())

    def test_a_entrada_no_que_o_home_assistant_le(self):
        self.c["voz_muda"] = True
        e = next(x for x in self.v.every_one() if x["id"] == "economia_por_na_lista")["entrada"]
        self.assertEqual(e, {"type": "object", "properties": {"itens": {"type": "array", "items": {"type": "string"}},
                                                             "quando": {"type": "string", "description": "o dia", "enum": ["hoje"]}}, "required": ["itens"]})
        self.assertEqual((V.schema(None), V.schema({"properties": {}}), V.schema({"type": ["null"]})), ({"type": "string"}, {"type": "object", "properties": {}}, {"type": "string"}))
        self.assertEqual(V.is_short("palavra " * 80), ("palavra " * 40).strip() + ".")

    def test_procura_e_usa_outra(self):
        use = lambda name, args: self.v.use(self.v.find(f"correria_{name}"), args, {"id": "person.ana", "nome": "Ana"}, V.CLIENT)
        text, error = use("procurar_ferramenta", {"assunto": "que vacina falta para o Davi?"})
        self.assertFalse(error)
        self.assertTrue(text.startswith("- cronologia_vacinas: As vacinas da família e as que faltam. Argumentos: {"), text)
        self.assertNotIn("dar_pontos", text, "em Só ver, a que muda nem aparece")
        self.assertEqual(use("procurar_ferramenta", {"assunto": "a é o"}), ("Diga o assunto em poucas palavras.", True))
        self.assertEqual(use("procurar_ferramenta", {"assunto": "foguete"})[0], "Nenhuma ferramenta serve para isso. Diga que não dá para responder pela voz.")
        self.assertEqual(use("usar_ferramenta", {"ferramenta": "cronologia_vacinas", "argumentos": '{"pessoa": "Davi"}'}), ("CronologIA: vacinas.", False))
        self.assertEqual(self.done_list[-1], ("CronologIA", "vacinas", {"pessoa": "Davi"}, {"id": "person.ana", "nome": "Ana"}))
        self.assertEqual([(q["id"], x["id"]) for q, x in self.read_set], [("voz", "cronologia_vacinas")])
        text, _ = use("usar_ferramenta", {"ferramenta": "cronologia_vacinas", "argumentos": '{"pessoa": "todos"}'})
        self.assertTrue(len(text) < V.RESPONSE_MAX + 80 and text.endswith("no módulo)"), "a resposta comprida para no fim de uma linha")
        self.assertEqual(use("usar_ferramenta", {"ferramenta": "cronologia_vacinas", "argumentos": "pessoa: Davi"}), ("Não li os argumentos: mande um objeto em JSON.", True))
        self.assertTrue(use("usar_ferramenta", {"ferramenta": "cronologia_dar_pontos", "argumentos": "{}"})[1], "em Só ver, não")
        self.c["voz_muda"] = True
        self.assertEqual(use("usar_ferramenta", {"ferramenta": "cronologia_dar_pontos", "argumentos": '{"pessoa": "Davi", "pontos": {"a": 1}}'})[1], True)
        self.assertEqual(self.noted, [], "o que nem chegou ao app não vai para as Últimas mudanças")
        self.assertEqual(use("usar_ferramenta", {"ferramenta": "cronologia_dar_pontos", "argumentos": '{"pessoa": "Davi", "pontos": 5}'}), ("CronologIA: dar_pontos.", False))
        self.assertEqual([(q["cliente"], x["id"], e) for q, x, _, _, e in self.noted], [(V.CLIENT, "cronologia_dar_pontos", False)])

    def test_as_do_dia_a_dia_existem_nos_apps(self):
        """Um nome trocado num app sumiria da voz sem ninguém ver: a lista contra o CONTRATO dos nomes (app_name) e os apps da voz."""
        for i in V.READ_TOOLS + V.CHANGES:
            self.assertIn(i.split("_", 1)[0], V.APPS)
            self.assertNotIn(i.split("_", 1)[1], V.NEVER)
        self.assertEqual(len(set(V.READ_TOOLS + V.CHANGES)), len(V.READ_TOOLS + V.CHANGES))

    def test_o_pedido_e_a_versao(self):
        c = {"method": "tools/call", "params": {"_meta": {V.USER: "u-ana"}}}
        self.assertEqual([V.request(x) for x in (json.dumps(c).encode(), b'{"method": "tools/list"}', b"[1]", b"x")], [(True, "u-ana"), (False, ""), (False, ""), (False, "")])
        self.assertEqual([V.version_fits(x) for x in ("2026.12.0", "2027.1.2b0", "2026.11.3", "", None)], [True, True, False, True, True])


class TheNotice(unittest.TestCase):
    def setUp(self):
        self.status = 200
        self.sup = FakeServer({"/discovery": lambda h, c: (self.status, {"result": "ok", "data": {"uuid": "ab12"}} if self.status == 200 else {"message": "não"}),
                                  "/discovery/ab12": (200, {"result": "ok"})})
        self.addCleanup(self.sup.close)
        self.file, self.t, self.logs = os.path.join(temp_folder(self), "voz.json"), 1_800_000_000.0, []
        self.l = self.new_one()

    def new_one(self, token="t"):
        return V.Connection(self.file, self.sup.url, token, 8099, lambda *a: self.logs.append(a), now=lambda: self.t, host=lambda: "a1b2c3d4-correria")

    def test_avisa_confere_e_tira(self):
        self.assertFalse(self.l.checks("Bearer "), "sem chave, ninguém entra")
        self.l.take_out()
        self.assertEqual(self.sup.requests, [], "nunca ligou: nada a tirar")
        self.assertTrue(self.l.announce())
        method, full_path, hdr, body = self.sup.requests[-1]
        key = body["config"]["token"]
        self.assertEqual((method, full_path, hdr["Authorization"], body["service"], body["config"]["url"]), ("POST", "/discovery", "Bearer t", "mcp", "http://a1b2c3d4-correria:8099/voz/mcp"))
        self.assertGreater(len(key), 40)
        self.assertEqual([self.l.checks(x) for x in (f"Bearer {key}", key, "Bearer x", "Bearer ção", None)], [True, False, False, False, False])
        # o app abre de novo: a mesma chave, sem confirmar outra vez
        another = self.new_one()
        self.assertFalse(another.notified)
        another.announce()
        self.assertEqual(self.sup.requests[-1][3]["config"]["token"], key)
        self.assertTrue(another.notified)
        another.take_out()
        self.assertEqual(self.sup.requests[-1][:2], ("DELETE", "/discovery/ab12"))
        self.assertEqual((another.checks(f"Bearer {key}"), another.notified), (False, False))
        another.announce()
        self.assertNotEqual(self.sup.requests[-1][3]["config"]["token"], key, "ligar de novo troca a chave")

    def test_o_supervisor_recusa(self):
        self.status = 400
        self.assertFalse(self.l.announce())
        self.assertIn("Tento de novo", self.l.public_item()["erro"])
        self.status = 200
        self.assertTrue(self.l.announce())
        self.assertEqual(self.l.public_item()["erro"], "")
        self.sup.route_list["/discovery"] = (200, {"data": None})
        self.assertFalse(self.new_one().announce(), "sem o número do aviso não dá para tirar depois")
        self.sup.route_list.pop("/discovery/ab12")
        self.l.take_out()
        self.assertIn("não consegui tirar", self.logs[-1][0])
        self.assertFalse(self.new_one("").announce(), "fora do Home Assistant")

    def test_quando_perguntou(self):
        self.l.announce()
        self.assertEqual({k: self.l.public_item()[k] for k in ("ligada", "caiu", "pergunta")}, {"ligada": False, "caiu": False, "pergunta": ""})
        self.l.saw()
        self.l.saw(True)
        p = self.new_one().public_item()
        self.assertEqual((p["ligada"], p["caiu"], p["pergunta"][:4]), (True, False, "2027"), "fica guardado")
        self.t += 4 * 3600
        self.assertTrue(self.l.public_item()["caiu"], "o Home Assistant relê a lista a cada 30 minutos")

    def test_o_arquivo_que_nao_grava(self):
        with mock.patch.object(V.notebook, "write_owner_only", side_effect=OSError("cheio")):
            self.assertTrue(self.l.announce())
        self.assertIn("não consegui guardar", self.logs[-1][0])


class InServer(Base):
    def setUp(self):
        super().setUp()
        self.app = FakeApp("CronologIA", CRONOLOGIA)
        self.addCleanup(self.app.close)
        le = self.app.route_list["/api/integracao/ferramentas"]
        self.app.route_list["/api/integracao/ferramentas"] = lambda h, c: le(h, c) if h.command == "GET" else (200, {"texto": "Pronto."})
        self.app.publish(S.SHARE_DIR, "cronologia")
        self.sup = FakeServer({"/discovery": (200, {"data": {"uuid": "ab12"}}), "/discovery/ab12": (200, {})})
        self.addCleanup(self.sup.close)
        l = V.Connection(os.path.join(S.DATA_DIR, "voz.json"), self.sup.url, "t", 8099, lambda *a: None)
        for name, v in (("VOICE_PT", l), ("ha_version", lambda force=False: self.version)):
            p = mock.patch.object(S, name, v)
            p.start()
            self.addCleanup(p.stop)
        self.version = "2026.12.3"
        S.ACCESSES.forget()
        says_who_manages(self, S)

    def do_change(self, **c):
        st, body = request_url(self.url + "/api/voz/mudar", "POST", c, hdr=self.HDR)
        return st, json.loads(body)

    def calls(self, method, params=None, key=None, status=200):
        st, body = request_url(self.url + V.PATH, "POST", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
                          hdr={"Authorization": f"Bearer {S.VOICE_PT.data().get('chave') if key is None else key}"})
        self.assertEqual(st, status, body)
        return json.loads(body) if body else None

    def test_ligar_perguntar_e_desligar(self):
        self.assertEqual((S.app_state()["voz"]["ligado"], S.handle_voice()), (False, None))
        self.calls("tools/list", key="x", status=404)
        S.VOICE_WAKE.clear()
        self.assertEqual(self.do_change(on=True)[0], 200)
        self.assertTrue(S.VOICE_WAKE.is_set(), "avisa o Home Assistant na hora")
        self.assertIsNone(S.handle_voice())
        self.assertIsNone(S.handle_voice())
        self.assertEqual([p[:2] for p in self.sup.requests], [("POST", "/discovery")], "uma vez só")
        self.calls("tools/list", key="errada", status=401)
        r = self.calls("initialize", {"protocolVersion": "2025-11-25"})["result"]
        self.assertEqual((r["serverInfo"]["title"], "tools" in r["capabilities"]), ("CorrerIA", True))
        self.assertEqual([t["name"] for t in self.calls("tools/list")["result"]["tools"]], ["cronologia_agora", "cronologia_agenda", "correria_procurar_ferramenta", "correria_usar_ferramenta"])
        self.assertEqual((S.app_state()["voz"]["ligada"], S.app_state()["voz"]["pergunta"]), (True, ""))
        with mock.patch.object(S, "ha_people", lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}]):
            self.calls("tools/call", {"name": "correria_procurar_ferramenta", "arguments": {"assunto": "vacina"}, "_meta": {V.USER: "u-ana"}})
            self.assertEqual((S.voice_person("u-ana"), S.voice_person("")), ({"id": "person.ana", "nome": "Ana"}, {}))
        self.calls("tools/call", {"name": "cronologia_agora", "arguments": {}})
        e = S.app_state()["voz"]
        self.assertEqual((e["leu"]["apps"], bool(e["pergunta"])), ([{"nome": "CronologIA", "itens": [["O que falta hoje", 1]]}], True), "a busca de ferramenta não conta")
        S.ACCESSES.stash({V.CON})
        self.assertEqual(self.calls("tools/call", {"name": "cronologia_marcar_feito", "arguments": {"id": "x"}})["error"]["code"], -32602, "em Só ver, ela nem existe")
        self.do_change(muda=True, fora=[])
        self.calls("tools/call", {"name": "cronologia_marcar_feito", "arguments": {"id": "x"}})
        r = S.app_state()["registro_mcp"][0]
        self.assertEqual((r["quem"], r["app"]), ("Voz do Home Assistant", "CronologIA"))
        self.do_change(on=False)
        S.handle_voice()
        self.assertEqual(self.sup.requests[-1][:2], ("DELETE", "/discovery/ab12"))
        self.calls("tools/list", key="x", status=404)

    def test_o_que_recusa(self):
        self.assertEqual(self.do_change(fora=["correria"])[0], 400)
        self.assertEqual(self.do_change(on="sim")[0], 400)
        request_url(self.url + "/api/config", "POST", {"voz_on": True, "voz_muda": True}, hdr=self.HDR)
        self.assertEqual((S.load_config()["voz_on"], S.load_config()["voz_muda"]), (False, False), "só pelo caminho que confere quem administra")
        st, body = request_url(self.url + "/api/voz/mudar", "POST", {"on": True}, hdr={"X-Remote-User-Id": "u-beto"})
        self.assertEqual((st, json.loads(body)["erro"][-22:]), (403, "muda a pergunta por voz."[-22:]))
        self.do_change(on=True)
        S.handle_voice()
        self.assertEqual(request_url(self.url + V.PATH, hdr=self.HDR)[0], 405)
        hdr = {"Authorization": f"Bearer {S.VOICE_PT.data()['chave']}"}
        with mock.patch.object(S, "MAX_MCP", 10):
            self.assertEqual(request_url(self.url + V.PATH, "POST", {"jsonrpc": "2.0"}, hdr=hdr)[0], 413)
        self.assertEqual(request_url(self.url + V.PATH, "POST", {"jsonrpc": "2.0", "method": "notifications/initialized"}, hdr=hdr), (202, b""))

    def test_o_home_assistant_velho_ou_reiniciando(self):
        self.do_change(on=True)
        self.version = ""
        self.assertEqual(S.handle_voice(), 60)
        self.version = "2026.11.2"
        self.assertEqual(S.handle_voice(), 600)
        with mock.patch.dict(S._ha_version, v="2026.11.2"):
            self.assertEqual(S.app_state()["voz"]["versao_velha"], "2026.11.2")
        self.assertEqual(self.sup.requests, [])
        self.version = "2027.1.0"
        self.sup.route_list["/discovery"] = (500, {})
        self.assertEqual(S.handle_voice(), 60)

    def test_o_laco_nao_para(self):
        laps = []

        class To(Exception):
            pass

        def single():
            laps.append(1)
            if len(laps) == 1:
                raise ValueError("x")
            return None
        with mock.patch.object(S, "handle_voice", single), mock.patch.object(S.VOICE_WAKE, "wait", side_effect=[None, To]) as w, self.assertRaises(To):
            S.voice_loop()
        self.assertEqual([c.args for c in w.call_args_list], [(60,), (None,)])

    def test_com_visita_o_dinheiro_fica_de_fora(self):
        self.do_change(fora=[])
        self.assertEqual(S.voice_config(), {"voz_muda": False, "voz_fora": []})
        S.save_config({"visita_on": True})
        S.save_config({"visita": True})
        self.assertEqual(S.voice_config()["voz_fora"], ["gerencia"])


class OnScreen(HomeUpToDate):
    CARD = "#voz"

    def setUp(self):
        super().setUp()
        S.save_config({"voz_on": False, "voz_muda": False, "voz_fora": ["gerencia"]})
        self.addCleanup(lambda: S.save_config({"voz_on": False}))
        self.now = {"ligada": False, "caiu": False, "pergunta": "", "erro": ""}
        for app, name in (("gerencia", "GerencIA"), ("economia", "EconomIA"), ("cronologia", "CronologIA"), ("resolvia", "ResolvIA")):
            a = FakeApp(name)
            self.addCleanup(a.close)
            self.addCleanup(shutil.rmtree, os.path.join(S.SHARE_DIR, app), True)
            a.publish(S.SHARE_DIR, app)
        for where, name, v in ((S.VOICE_PT, "public_item", lambda: dict(self.now)), (S.VOICE_PT, "take_out", lambda: None), (S.VOICE_PT, "announce", lambda: True)):
            p = mock.patch.object(where, name, v)
            p.start()
            self.addCleanup(p.stop)

    def integrations(self):
        self.pg.evaluate("() => { const C = CORRERIA_TESTE; C.S.tela = 'opcoes'; C.S.aba = 'integracoes'; C.render(); }")

    def waits(self, **wants):
        for _ in range(200):
            c = S.load_config()
            if all(c[k] == v for k, v in wants.items()):
                return
            self.pg.wait_for_timeout(20)
        self.assertEqual({k: S.load_config()[k] for k in wants}, wants)

    def refreshes(self):
        self.pg.evaluate("async () => { const C = CORRERIA_TESTE; C.S.e = await (await fetch('api/estado')).json(); C.render(); }")

    def until(self, sel):
        """Rola até o elemento que está na tela agora (ela se redesenha quando o estado chega) e espera a animação dela acabar."""
        self.pg.wait_for_function("(s) => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def test_as_escolhas(self):
        for wid, alt, theme_name in SCREEN_LIST:
            with self.subTest(largura=wid):
                S.save_config({"voz_on": False, "voz_muda": False, "voz_fora": ["gerencia"]})
                self.now.update(ligada=False, caiu=False, pergunta="", erro="")
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.integrations()
                sw = f'{self.CARD} [data-a="voz"]'
                self.assertEqual((self.pg.get_attribute(sw, "aria-checked"), self.pg.locator(f"{self.CARD} .sub-box").count()), ("false", 0), "de início, desligada")
                ids = self.pg.evaluate("() => [...document.querySelectorAll('.cfg-grid .card')].map(x => x.id)")
                self.assertEqual(ids[ids.index("caixas"):][:3], ["caixas", "radio", "voz"])
                self.pg.click(sw)
                self.saw("Perguntar por voz ligado")
                self.pg.wait_for_selector(f"{self.CARD} .instructions")
                self.assertEqual((self.pg.inner_text(f"{self.CARD} .status"), self.pg.locator(f"{self.CARD} .instructions li").count()), ("Falta confirmar no Home Assistant", 4))
                self.assertEqual(self.pg.locator(f'{self.CARD} [data-a="voz-app"]').evaluate_all("b => b.map(x => [x.innerText.trim(), x.getAttribute('aria-pressed')])"), [["CronologIA", "true"], ["ResolvIA", "true"], ["EconomIA", "true"], ["GerencIA", "false"]])
                self.pg.wait_for_timeout(300)
                self.fits()
                self.until(self.CARD)
                self.photo(f"182-voz-{wid}")
                self.pg.click(f'{self.CARD} [data-a="voz-app"][data-v="gerencia"]')
                self.waits(voz_fora=[])
                self.saw("GerencIA responde por voz")
                self.pg.click(f'{self.CARD} [data-pode=""]')
                self.waits(voz_muda=True)
                self.saw("Por voz, agora vê e muda os módulos")
                self.assertIn("Por voz, nada é apagado.", self.pg.inner_text(self.CARD))
                self.now.update(ligada=True)
                self.refreshes()
                self.assertEqual((self.pg.inner_text(f"{self.CARD} .status"), self.pg.locator(f"{self.CARD} .instructions li").count()), ("Falta escolher na IA da voz", 3))
                self.now.update(pergunta=S.now_iso())
                S.record("mcp", V.CLIENT + " · Ana", "Na lista: café.", "EconomIA", channel="mcp")
                self.refreshes()
                self.assertRegex(self.pg.inner_text(f"{self.CARD} .status"), r"^Ligado · Última pergunta hoje às \d\d:\d\d\.$")
                self.assertEqual(self.pg.locator(f"{self.CARD} .instructions").count(), 0)
                self.pg.click(f'{self.CARD} details[data-v="voz-mudou"] summary')
                self.pg.wait_for_timeout(300)
                self.assertIn("Na lista: café. · EconomIA", self.pg.inner_text(self.CARD))
                self.fits()
                self.until(f"{self.CARD} .mcp-allowed")
                self.photo(f"182-voz-ligada-{wid}")
                self.pg.click(f'{self.CARD} [data-pode="ver"]')
                self.waits(voz_muda=False)
                self.pg.click(sw)
                self.waits(voz_on=False)

    def test_mais_de_dez_mudancas(self):
        """A lista parava nas 10 mais novas e dizia (10), sem contar que havia mais."""
        S.save_config({"voz_on": True, "voz_muda": True, "voz_fora": []})
        self.now.update(ligada=True, caiu=False, pergunta=S.now_iso(), erro="")
        message_log.clear("mcp")
        self.addCleanup(message_log.clear, "mcp")
        for n in range(42):
            S.record("mcp", V.CLIENT + " · Ana", f"Na lista: coisa {n}.", "EconomIA", channel="mcp")
        self.open_()
        self.integrations()
        title = f'{self.CARD} details[data-v="voz-mudou"] summary'
        self.pg.wait_for_selector(title)
        self.assertEqual(self.pg.inner_text(title), "Mudou por voz (30)")
        self.pg.click(title)
        self.pg.click(f'{self.CARD} [data-a="log-mais"]')
        self.pg.wait_for_function("s => document.querySelector(s).innerText === 'Mudou por voz (42)'", arg=title)
        self.assertIn("Na lista: coisa 0.", self.pg.inner_text(self.CARD))
        self.assertEqual(self.pg.locator(f'{self.CARD} [data-a="log-mais"]').count(), 0)

    def test_o_que_falta(self):
        S.save_config({"voz_on": True})
        self.open_(width=320, height=700)
        self.integrations()
        for change, sentence in (({"caiu": True, "ligada": True}, "Sem ligação · Confira se o CorrerIA continua em Configurações › Dispositivos e serviços, no Home Assistant."),
                            ({"erro": "Não consegui avisar o Home Assistant. Tento de novo em 1 minuto."}, "Tento de novo em 1 minuto.")):
            self.now.update(change)
            self.refreshes()
            self.assertIn(sentence, self.pg.inner_text(self.CARD))
            self.pg.wait_for_timeout(300)
            self.fits()
        with mock.patch.dict(S._ha_version, v="2026.11.2"):
            self.refreshes()
        self.assertIn("Precisa do Home Assistant 2026.12 ou mais novo. O seu é o 2026.11.2.", self.pg.inner_text(self.CARD))


if __name__ == "__main__":
    unittest.main()

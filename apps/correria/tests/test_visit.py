"""CorrerIA: o que sai da Tela cheia com a visita, a volta à meia-noite, as ferramentas e a tela. O servidor é o de verdade; o painel da CronologIA é
de mentira. Nomes e valores inventados; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import json
import os
import unittest
from datetime import datetime
import unittest.mock as mock

from board import screen
from integrations import sensors
from tests.test_board import Base, Q, S, request_url
from tests.test_screen_read_only_connections import Screen166
from tests.test_screen_last_backup import HomeUpToDate

CALENDAR = {"cronologia": {"nome": "CronologIA", "total": 12, "linhas": [
    {"texto": "Remédio X", "detalhe": "08:00", "tipo": "remedio", "tom": "atrasado"}, {"texto": "Conta de luz", "detalhe": "R$ 120,00", "tipo": "conta"},
    {"texto": "Arrumar a cama", "tipo": "rotina"}, {"texto": "Aula do Davi", "detalhe": "15:00", "tipo": "compromisso"}]}}
ALL_LISTS = [{"id": "saldo", "pronta": "saldo", "bloco": "esq_meio"}, {"id": "agenda", "pronta": "agenda", "bloco": "dir_meio"}, {"id": "luzes", "pronta": "luzes", "bloco": "dir_baixo"},
          {"id": "q1", "nome": "Cofre", "bloco": "dir_cima", "sensores": [{"id": "sensor.cofre"}], "some_visita": True}]
PANEL_UI = """<!doctype html><body style="margin:0"><button id="v" onclick="parent.postMessage({painel: 'visita'}, location.origin)">Visita</button>
<button id="c" onclick="parent.postMessage({painel: 'conversa'}, location.origin)">Conversa</button>
<script>window.__c = []; window.__b = null;
addEventListener('message', (e) => { if (e.data && e.data.conversa) __c.push(e.data.conversa); if (e.data && e.data.blocos) window.__b = e.data.blocos; });
parent.postMessage({painel: 'pronto', blocos: 9, placar: false, tem: {}}, location.origin);</script></body>"""


class Rules(unittest.TestCase):
    def test_o_que_some_em_cada_quadro(self):
        self.assertLessEqual(Q.VISIT_DISAPPEARS, set(Q.MODEL), "todos existem")
        money = {m[0] for m in Q.BOARD_MODELS if m[3] == "gerencia"} - {"cambio"}
        self.assertLessEqual(money, Q.VISIT_DISAPPEARS, "um quadro novo do GerencIA entra na lista (menos o Câmbio)")
        self.assertEqual([Q.visit_disappears(x) for x in ({"pronta": "saldo"}, {"pronta": "luzes"}, {"nome": "Rede"}, {"pronta": "saldo", "some_visita": False}, {"some_visita": True})],
                         [True, False, False, False, True])
        # só o que a pessoa mudou fica guardado
        q = Q.clear({"listas": [{"pronta": "saldo", "some_visita": True}, {"pronta": "faturas", "some_visita": False}, *ALL_LISTS[1:]]})
        self.assertEqual({l["id"]: l["some_visita"] for l in q["listas"] if "some_visita" in l}, {"faturas": False, "q1": True})
        v = Q.with_visit(q)
        self.assertEqual({l["id"]: l["ligada"] for l in v["listas"] if l["id"] in ("saldo", "faturas", "agenda", "luzes", "q1", "aseguir")},
                         {"saldo": False, "faturas": True, "agenda": True, "luzes": True, "q1": False, "aseguir": True})
        self.assertTrue(all(l["ligada"] for l in q["listas"] if l["id"] in ("saldo", "q1")), "o guardado não muda")
        with self.assertRaisesRegex(ValueError, "Esconder com visita"):
            Q.check({"listas": [{"pronta": "saldo", "some_visita": "sim"}]})

    def test_a_agenda_sem_os_remedios_e_as_contas(self):
        r = Q.now_with_visit(CALENDAR)["cronologia"]
        self.assertEqual(([x["texto"] for x in r["linhas"]], r["total"]), (["Arrumar a cama", "Aula do Davi"], 10))
        self.assertEqual(len(CALENDAR["cronologia"]["linhas"]), 4, "a leitura guardada fica inteira")
        self.assertEqual((Q.now_with_visit(None), Q.now_with_visit({"gerencia": {}})), (None, {"gerencia": {}}))
        self.assertEqual(Q.VISIT_KIND, ("remedio", "conta", "vacina", "documento"))
        self.assertLessEqual(set(Q.VISIT_KIND), set(Q.IC_KIND), "cada um com o ícone dele no cartão")


class FamilyLines(Base):
    """As vacinas atrasadas e os documentos vencidos do CronologIA: só vêm quando o CorrerIA pede, e somem com a visita."""
    ROWS = [{"texto": "Penta", "detalhe": "vacina atrasada · Ana", "tom": "atrasado", "tipo": "vacina"}, {"texto": "Passaporte", "detalhe": "venceu em 05/01/2027 · Beto", "tom": "atrasado", "tipo": "documento"},
            {"texto": "Remédio X", "detalhe": "atrasado 2 h", "tom": "atrasado", "tipo": "remedio"}, {"texto": "Regar as plantas", "detalhe": "rotina", "tipo": "rotina"}]

    def setUp(self):
        super().setUp()
        self.asked, self.field = [], {"familia": {"type": "boolean"}}
        app = {"app": "cronologia", "nome": "CronologIA", "ferramentas": "/f", "chave": "k", "versao": "1.283.0", "recursos": {}}

        def use(a, name, args, *_, **__):
            self.asked.append(args)
            rows = [x for x in self.ROWS if args.get("familia") or x["tipo"] not in Q.FAMILY_KIND]
            return json.dumps({"linhas": rows, "total": len(rows)})
        for target, name, value in ((S.APPS, "item_list", lambda **k: [app]), (S.APPS, "tools", lambda *a, **k: {"ferramentas": [{"nome": "agora", "entrada": {"properties": self.field}}]}), (S.APPS, "use", use),
                                    (S, "DEV", False), (S, "board_states", lambda: ([], {}))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        S.save_config({"cheia": True, "quadros_on": True, "visita_on": True, "quadro": {"ligado": True, "listas": [{"pronta": "agenda", "bloco": "dir_meio"}, {"pronta": "atencao", "bloco": "dir_cima"}]}})
        self.addCleanup(S.save_config, {"visita_on": False})
        self.fresh()

    def fresh(self):
        S._apps_cache.update(t=0.0, v=None, indo=False)
        S._now_cache.update(t=0.0, v=None)

    def seen(self):
        """(o Hoje nos módulos, os quadros dos Gráficos, a Tela cheia): os tipos ou os nomes à vista."""
        now = S.now_data(None, force=True)
        boards = {p["id"]: [x["nome"] for x in p["linhas"]] for p in now["paginas"]}
        full = {p["id"]: [x["nome"] for x in p["linhas"]] for p in screen.board_pages()["paginas"] if p.get("linhas")}
        return [x["texto"] for x in now["apps"][0]["linhas"]], boards, full

    def test_sem_visita_aparecem_nos_dois_lugares(self):
        today, boards, full = self.seen()
        self.assertEqual(today, ["Penta", "Passaporte", "Remédio X", "Regar as plantas"])
        for place in (boards, full):
            self.assertEqual(place["agenda"], today)
            self.assertLessEqual({"Penta", "Passaporte"}, set(place["atencao"]))
        self.assertTrue(all(a == {"familia": True} for a in self.asked))

    def test_com_visita_somem_dos_dois(self):
        self.seen()
        S.save_config({"visita": True})
        today, boards, full = self.seen()
        self.assertEqual(today, ["Remédio X", "Regar as plantas"], "no Hoje nos módulos, o remédio continua: esquecer faz mal")
        self.assertEqual(S.now_data(None)["apps"][0]["total"], 2, "nem a conta diz que há mais")
        self.assertEqual(boards["agenda"], today)
        self.assertNotIn("Penta", boards["atencao"])
        self.assertEqual(full["agenda"], ["Regar as plantas"])
        self.assertNotIn("atencao", full)
        S.save_config({"visita": False})
        self.assertIn("Penta", self.seen()[0], "a visita foi embora")

    def test_o_sensor_do_home_assistant_nunca_leva(self):
        self.seen()
        with mock.patch.object(S, "TOKEN", "t"):
            s = sensors.home_sensors(S.load_config(), {"sensor.correria_hoje_nos_apps"})["sensor.correria_hoje_nos_apps"]
        self.assertEqual(([x["texto"] for x in s["attributes"]["itens"]], s["state"]), (["Remédio X"], 1), "todo mundo da casa vê os sensores")

    def test_um_cronologia_de_antes_nao_ouve_o_pedido(self):
        self.field = {}
        self.assertEqual(self.seen()[0], ["Remédio X", "Regar as plantas"])
        self.assertTrue(all(a == {} for a in self.asked))

    def test_quem_nao_abre_o_cronologia_nao_ve(self):
        with mock.patch.object(S.APPS, "item_list", lambda **k: []):
            S._now_cache.update(t=0.0, v=None)
            self.assertEqual(S.now_data(None, force=True)["apps"], [])


class InServer(Base):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        self.cronologia("1.252.0")
        for name, value in (("apps_board", lambda *a, **k: dict(CALENDAR)), ("board_disabled", lambda *a, **k: False),
                            ("board_states", lambda: ([{"entity_id": "sensor.cofre", "state": "7", "attributes": {}}, {"entity_id": "light.sala", "state": "on", "attributes": {"friendly_name": "Sala"}}], {}))):
            p = mock.patch.object(S, name, value)
            p.start()
            self.addCleanup(p.stop)
        S.save_config({"cheia": True, "quadros_on": True, "quadro": {"ligado": True, "listas": ALL_LISTS}})

    def cronologia(self, version):
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "nome": "CronologIA", "versao": version, "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)

    def boards(self):
        r = json.loads(request_url(self.url + "/api/quadro", hdr=self.HDR)[1])
        return r["visita"], {p["id"]: p for p in r["paginas"]}

    def test_liga_esconde_e_volta_a_meia_noite(self):
        self.assertEqual(S.app_state()["visita"], {"ligada": False, "agora": False, "pode": True})
        with self.assertRaisesRegex(ValueError, "Ligue antes a Visita em casa"):
            S.save_config({"visita": True})
        S.save_config({"visita_on": True})
        v, p = self.boards()
        self.assertEqual((v, "q1" in p, [x["nome"] for x in p["agenda"]["linhas"]][:2]), (False, True, ["Remédio X", "Conta de luz"]))
        S.save_config({"visita": True})
        v, p = self.boards()
        self.assertEqual((v, "q1" in p, "saldo" in p, "luzes" in p, "aseguir" in p), (True, False, False, True, True))
        self.assertEqual([x["nome"] for x in p["agenda"]["linhas"]], ["Arrumar a cama", "Aula do Davi"])
        self.assertTrue(S.app_state()["visita"]["agora"])
        with mock.patch.object(S, "datetime", mock.Mock(wraps=datetime, now=lambda *a: datetime(2099, 1, 1, 0, 1))):
            self.assertFalse(S.visit_now(S.load_config()), "passou da meia-noite")
        S.save_config({"visita": False})
        self.assertFalse(self.boards()[0])
        for bad in ({"visita": "sim"}, {"visita_on": 1}):
            with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
                S.save_config(bad)
        # desligar a opção também acaba com a visita
        S.save_config({"visita": True})
        S.save_config({"visita_on": False})
        self.assertFalse(S.app_state()["visita"]["agora"])
        self.cronologia("1.251.0")
        self.assertFalse(S.app_state()["visita"]["pode"], "o botão é da CronologIA 1.252.0")

    def test_as_ferramentas(self):
        with self.assertRaisesRegex(ValueError, "Ligue antes a Visita em casa"):
            S.change_options({"com_visita": True})
        r = S.change_options({"visita_em_casa": True, "com_visita": True})
        self.assertIn("a Visita em casa ligada; com visita: o dinheiro, os remédios e as contas saíram da Tela cheia até a meia-noite", r)
        o = json.loads(S.options_text())
        self.assertEqual((o["visita_em_casa"], o["com_visita"]), (True, True))
        self.assertIn("sem visita", S.change_options({"com_visita": False}))
        q, txt = Q.do_change(S.load_config()["quadro"], {"lista": "Luzes acesas", "some_com_visita": True}, [])
        self.assertIn("«Luzes acesas» sai com a visita", txt)
        self.assertTrue(next(l for l in q["listas"] if l["id"] == "luzes")["some_visita"])
        self.assertIn("«Luzes acesas» fica com a visita", Q.do_change(q, {"lista": "Luzes acesas", "some_com_visita": False}, [])[1])
        with self.assertRaisesRegex(ValueError, "Falta a lista"):
            Q.do_change(q, {"some_com_visita": True}, [])


class OnScreen(Screen166):
    photo, fits = HomeUpToDate.photo, HomeUpToDate.fits
    cronologia = InServer.cronologia

    def setUp(self):
        super().setUp()
        self.publish_app()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        self.cronologia("1.252.0")
        for name, value in (("apps_board", lambda *a, **k: dict(CALENDAR)), ("board_disabled", lambda *a, **k: False)):
            p = mock.patch.object(S, name, value)
            p.start()
            self.addCleanup(p.stop)
        S.save_config({"cheia": True, "quadros_on": True, "quadro": {"ligado": True, "listas": ALL_LISTS[:3]}})

    def dashboard(self):
        return next(f for f in self.pg.frames if "painel=1" in f.url)

    def test_a_chave_o_botao_e_o_quadro(self):
        self.open_(width=1440, height=900)
        self.pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=PANEL_UI, content_type="text/html"))
        self.pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
        self.reload()
        # desligada de início: o painel não recebe nada da visita
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_selector("body.full-screen #wall-panel", state="attached")
        self.pg.wait_for_function("() => document.querySelector('#wall-panel').contentWindow.__b")
        fr = self.dashboard()
        self.assertNotIn("visita", fr.evaluate("__c.at(-1)"))
        self.pg.evaluate("document.querySelector('#wall-panel').contentDocument.querySelector('#v').click()")
        self.pg.wait_for_timeout(300)
        self.assertFalse(S.load_config()["visita"])
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("body:not(.full-screen)")
        self.go_to("opcoes", "opcoes")
        sw = self.pg.locator("#visit-op .sw")
        self.assertEqual((sw.get_attribute("aria-checked"), sw.get_attribute("aria-label")), ("false", "Visita em casa"))
        sw.click()
        self.pg.wait_for_selector('#visit-op .sw[aria-checked="true"]')
        self.assertTrue(S.load_config()["visita_on"])
        self.until("#tela-cheia")
        self.photo("181-opcoes-1440")
        # a janela do quadro: o Saldo já sai; as Luzes, só se a pessoa quiser
        self.go_to("quadros")
        for pid, before in (("saldo", "true"), ("luzes", "false")):
            self.pg.click(f'[data-a="qd-editar"][data-v="{pid}"]')
            self.pg.wait_for_selector("#qd-visita")
            self.assertEqual(self.pg.get_attribute("#qd-visita .sw", "aria-checked"), before, pid)
            if pid == "luzes":
                self.pg.click("#qd-visita .sw")
                self.pg.wait_for_selector('#qd-visita .sw[aria-checked="true"]')
                self.until("#qd-visita")
                self.photo("181-quadro-1440")
                self.pg.click('#qd-acoes [data-a="qd-salvar"]')
            else:
                self.pg.keyboard.press("Escape")
            self.pg.wait_for_selector("#qd-visita", state="detached")
        self.assertTrue(next(l for l in S.load_config()["quadro"]["listas"] if l["id"] == "luzes")["some_visita"])
        # na Tela cheia: o toque esconde, a Conversa recolhe, e outro toque traz de volta
        self.pg.click('#sidebar [data-a="lado-ir"] >> nth=0')
        self.reload()
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_function("() => { const w = document.querySelector('#wall-panel') && document.querySelector('#wall-panel').contentWindow; return w && w.__b && w.__b.dir_meio; }")
        fr = self.dashboard()
        self.assertFalse(fr.evaluate("__c.at(-1).visita"))
        fr.click("#c")
        self.pg.wait_for_selector("body.full-screen:not(.collapsed)", state="attached")
        self.pg.evaluate("document.querySelector('#wall-panel').contentDocument.querySelector('#v').click()")
        fr.wait_for_function("() => __c.at(-1).visita === true && __b.dir_meio && __b.dir_meio.linhas.length === 2 && !__b.dir_baixo")
        self.pg.wait_for_selector("body.full-screen.collapsed", state="attached")
        self.assertEqual(fr.evaluate("__b.dir_meio.linhas.map(l => l.nome)"), ["Arrumar a cama", "Aula do Davi"])
        self.assertIn("voltam à meia-noite", self.pg.locator("#toast, .toast").first.inner_text())
        # deu meia-noite (ou outra tela tocou): o painel fica sabendo na leitura seguinte
        S.save_config({"visita": False})
        fr.wait_for_function("() => __c.at(-1).visita === false", timeout=25000)

    def until(self, sel):
        """Rola até o elemento que está na tela agora (ela se redesenha quando o estado chega) e espera a animação dela acabar."""
        self.pg.wait_for_function("(s) => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def test_no_celular_cabe(self):
        S.save_config({"visita_on": True})
        for wid in (390, 320):
            with self.subTest(largura=wid):
                self.open_(width=wid, height=800)
                self.go_to("opcoes", "opcoes")
                self.until("#visit-op")
                self.fits()
                self.photo(f"181-opcoes-{wid}")

    def test_com_a_cronologia_de_antes_nao_aparece(self):
        self.cronologia("1.251.0")
        self.open_(width=1280, height=860)
        self.go_to("opcoes", "opcoes")
        self.pg.wait_for_selector("#full-screen-key")
        self.assertEqual(self.pg.locator("#visit-op").count(), 0)


for _n in [n for n in dir(Screen166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(OnScreen, _n, None)
del Screen166
del Base

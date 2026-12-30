"""A Conversa pergunta ao manual do app do assunto (a como_usar de cada um) e a resposta traz a tela, com o Abrir: a do CorrerIA abre aqui mesmo; a
de outro app, pelo /ir/… dele. E todo caminho escrito no manual existe na tela. Casa inventada (Ana, Beto)."""
import json
import os
import unittest
import unittest.mock as mock

from tests.test_board import Base, S, request_url
from tests.base import FakeApp
from tests.test_screen_last_backup import SCREEN_LIST, HomeUpToDate
from ai import tool_scope as E
from ai import ai_correria as ia
from shared import manual as M

INPUT = {"type": "object", "properties": {"pergunta": {"type": "string"}}, "required": ["pergunta"], "additionalProperties": False}
PACKING = "Mais › Configurações › Opções › Família"
SPOKEN = f"O que o manual do CronologIA diz:\n[Remédios da viagem]\nLigue em **{PACKING}**.\nTelas: {PACKING}; Mais › Família\nO que está ligado agora: {{}}"
RESPONSE = f"No CronologIA, ligue os Remédios da viagem em {PACKING}."
OF_HA = {"Aplicativo complementar", "Aplicativos", "Assistentes de voz", "Dispositivos e serviços", "Pessoas", "Sistema", "Áreas, etiquetas e zonas"}  # telas do Home Assistant
OPENS = """async (nomes) => { const mapa = abreCaminho.mapa(), sabe = abreCaminho.sabe(nomes, mapa); if (!sabe) return 'sem tela';
  const el = await abreCaminho.ir(nomes, Object.assign(mapa, { espera: 600 })), d = (t) => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  return !sabe.resto.length || (el && d(el.textContent).includes(d(nomes[nomes.length - 1]))) ? '' : 'não achei'; }"""


def manual_app(teste, app="cronologia", name="CronologIA", spoken=SPOKEN, dashboard="/app/abc123_cronologia"):
    """Um app que responde pela como_usar, com o endereço dele no Home Assistant."""
    ap = FakeApp(name, [{"nome": "como_usar", "titulo": "Como usar o CorrerIA", "descricao": f"Como se faz uma coisa no {name}.", "entrada": INPUT, "grava": False, "apaga": False}])
    teste.addCleanup(ap.close)
    from_before = ap.route_list["/api/integracao/ferramentas"]
    ap.route_list["/api/integracao/ferramentas"] = lambda h, c: (ap.done.append(c), (200, {"texto": spoken}))[1] if h.command == "POST" else from_before(h, c)
    ap.publish(S.SHARE_DIR, app)
    file = os.path.join(S.SHARE_DIR, app, "correria.json")
    with open(file, encoding="utf-8") as f:
        d = json.load(f)
    with open(file, "w", encoding="utf-8") as f:
        json.dump(dict(d, **({"painel": dashboard} if dashboard else {})), f)
    S.APPS._when = 0
    return ap


def mock_ai(teste, calls, response, requests=None):
    """A IA chama as como_usar pedidas e depois responde."""
    occasion = []

    def call_fn(request, *a, **k):
        if requests is not None:
            requests.append(request)
        occasion.append(1)
        return {"chamar": [{"ferramenta": f, "argumentos": {"pergunta": "remédios da viagem"}} for f in calls], "resposta": ""} if len(occasion) % 2 else {"chamar": [], "resposta": response}
    for p in (mock.patch.object(S.AGENT, "call_ai", call_fn), mock.patch.object(S.AGENT, "simulated", False)):
        p.start()
        teste.addCleanup(p.stop)


class TheScreens(unittest.TestCase):
    def test_a_linha_das_telas(self):
        self.assertEqual(ia.read_screens(SPOKEN), [["Mais", "Configurações", "Opções", "Família"], ["Mais", "Família"]])
        self.assertEqual(ia.read_screens("O manual do CronologIA não fala disso."), [])
        self.assertEqual(ia.read_screens("Telas: Mais; Outra › Coisa; Mais › › X"), [], "só um caminho inteiro do Mais")

    def test_a_tela_que_a_resposta_diz(self):
        read_items = {("cronologia", "CronologIA"): ia.read_screens(SPOKEN), ("resolvia", "ResolvIA"): [["Mais", "Configurações", "Opções", "Família"]]}
        fam = {"app": "cronologia", "nome": "CronologIA", "caminho": ["Mais", "Configurações", "Opções", "Família"]}
        self.assertEqual(ia.answer_screens(RESPONSE, read_items), [fam], "o mesmo caminho em dois apps: vale o que a resposta cita")
        self.assertEqual([t["app"] for t in ia.answer_screens(f"Em {PACKING}.", read_items)], ["cronologia", "resolvia"], "sem citar nenhum, os dois")
        self.assertEqual(ia.answer_screens("Não achei isso no manual.", read_items), [])

    def test_a_pergunta_de_como_usar_leva_a_como_usar_de_todos(self):
        apps = [{"app": a, "nome": a, "assunto": "x"} for a in ("cronologia", "resolvia")]
        every_one = [{"id": f"{a['app']}_{n}", "app": a, "nome": n, "titulo": n, "descricao": "d" * 9000, "entrada": {}, "grava": False, "apaga": False} for a in apps for n in ("como_usar", "resumo", "x1", "x2")]
        ids = E.choose(every_one, [{"papel": "eu", "texto": "como faço para ligar o aviso?"}])
        self.assertTrue(ids["filtrou"])
        self.assertLessEqual({"cronologia_como_usar", "resolvia_como_usar"}, ids["ids"])
        self.assertIn("como usar", ids["motivo"])
        self.assertNotIn("como usar", E.choose(every_one, [{"papel": "eu", "texto": "o que vence hoje?"}])["motivo"])


class InServer(Base):
    def question(self, text="Como faço para levar os remédios na viagem?"):
        st, r = request_url(self.url + "/api/conversa", "POST", {"texto": text}, hdr=self.HDR)
        self.assertEqual(st, 200, r)
        return json.loads(r)["mensagens"][-1]

    def test_a_de_outro_app(self):
        ap, requests = manual_app(self), []
        mock_ai(self, ["cronologia_como_usar"], RESPONSE, requests)
        m = self.question()
        self.assertEqual(ap.done[-1]["nome"], "como_usar")
        self.assertIn("<app>_como_usar", requests[0])
        self.assertEqual(m["telas"], [{"app": "cronologia", "nome": "CronologIA", "caminho": ["Mais", "Configurações", "Opções", "Família"],
                                       "href": "/app/abc123_cronologia/ir/Mais/Configura%C3%A7%C3%B5es/Op%C3%A7%C3%B5es/Fam%C3%ADlia"}])

    def test_sem_o_endereco_do_app_nao_ha_abrir(self):
        manual_app(self, dashboard=None)
        mock_ai(self, ["cronologia_como_usar"], RESPONSE)
        self.assertNotIn("telas", self.question())

    def test_a_do_proprio_correria(self):
        manual_app(self)
        t, error = S.TOOL_DEF.use(S.TOOL_DEF.find("correria_como_usar"), {"pergunta": "receber os avisos no celular"}, {}, "CorrerIA")
        self.assertFalse(error)
        self.assertIn("O que o manual do CorrerIA diz", t)
        self.assertIn('O que está ligado agora: {"usar_ia"', t)
        self.assertEqual(S.TOOL_DEF.use(S.TOOL_DEF.find("correria_como_usar"), {"pergunta": " "}, {}, "CorrerIA"), ("pergunta: o que a pessoa quer saber fazer no CorrerIA.", True))
        self.assertEqual(S.screens_to_open([{"app": "correria", "nome": "CorrerIA", "caminho": ["Mais", "Rondas"]}]), [{"app": "correria", "nome": "CorrerIA", "caminho": ["Mais", "Rondas"]}])


# os cartões que só aparecem com o painel do CronologIA, o conector, a Casa e o app dentro do Home Assistant
EVERYTHING = '''() => { const e = CORRERIA_TESTE.S.e; Object.assign(e, { painel: e.painel || '/painel', cheia: true, atalho: '/app/abc123_correria' });
  e.mcp = Object.assign({}, e.mcp, { ligado: true }); e.casa = Object.assign({}, e.casa, { ligado: true, disponivel: true });
  e.visita = { pode: true, ligada: true }; e.painel_cabecalho = true; e.youtube = Object.assign({}, e.youtube, { ligado: true }); e.spotify = { on: true }; e.chrome = { disponivel: true, ligado: false }; e.paginas = { ligado: true, recebe: [] };
  const fora = { on: false, falta: '', erro: '', itens: [] }; e.agendas = { disponivel: true, google_agenda: fora, google_tarefas: fora, outlook: fora };
  e.quadro = Object.assign({}, e.quadro, { disponivel: true, usar: true, listas: [], max_listas: 20 }); CORRERIA_TESTE.render(); }'''


class OnScreen(HomeUpToDate):
    def test_o_abrir_da_resposta(self):
        manual_app(self)
        spoken = "No CorrerIA, ligue em Mais › Configurações › Opções › Avisos."
        M_READ = "Telas: Mais › Configurações › Opções › Avisos"
        for wid, alt, theme_name in SCREEN_LIST:
            with mock.patch.object(S, "how_to_use", lambda p: M_READ):
                mock_ai(self, ["correria_como_usar", "cronologia_como_usar"], f"{spoken} {RESPONSE}")
                self.open_(width=wid, height=alt)
                self.pg.emulate_media(color_scheme=theme_name)
                self.pg.wait_for_function("() => CORRERIA_TESTE.S.ch.msgs !== null")
                self.pg.click("#ch-txt")
                self.pg.fill("#ch-txt", "Como faço para receber os avisos no celular?")
                self.pg.click("#ch-pri")
                self.pg.wait_for_selector(".ch-msg.ai-mark:last-child .ch-screen")
            rows = [x.split("\n") for x in self.pg.locator(".ch-msg.ai-mark >> nth=-1").locator(".ch-screen").all_inner_texts()]
            self.assertEqual(rows, [["Avisos", "CorrerIA › Mais › Configurações › Opções", "Abrir"], ["Família", "CronologIA › Mais › Configurações › Opções", "Abrir"]], wid)
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, wid)
            self.assertEqual(self.pg.evaluate("""() => [...document.querySelectorAll('.ch-msg.ai-mark:last-child .ch-screen')].filter((l) => { const b = l.querySelector('.btn').getBoundingClientRect(), r = l.getBoundingClientRect();
                return b.height < 44 || b.right > r.right || b.left < r.left; }).length"""), 0, wid)
            self.assertEqual(self.pg.locator(".ch-msg.ai-mark:last-child .ch-screen a.btn").get_attribute("href"), "/app/abc123_cronologia/ir/Mais/Configura%C3%A7%C3%B5es/Op%C3%A7%C3%B5es/Fam%C3%ADlia")
            self.photo(f"como-usar-resposta-{wid}")
            self.pg.click(".ch-msg.ai-mark:last-child .ch-screen button.btn")
            self.pg.wait_for_selector('.tab-row [data-v="opcoes"].on')
            self.pg.wait_for_timeout(900)
            self.assertTrue(self.pg.evaluate("""() => { const h = [...document.querySelectorAll('#app .card h2')].find((x) => x.textContent.trim() === 'Avisos'), r = h && h.getBoundingClientRect();
                return !!r && r.top >= 0 && r.bottom <= innerHeight; }"""), f"{wid}: o cartão à vista")
            self.photo(f"como-usar-abriu-{wid}")

    def test_todo_caminho_do_manual_existe(self):
        """Um caminho escrito no manual que não existe na tela é um manual velho, e o Abrir dele não leva a lugar nenhum."""
        manual_app(self)
        S.save_config({"procurar_on": True, "quadros_on": True, "visita_on": True, "youtube_on": True, "spotify_on": True, "mandar_on": True})
        self.open_(width=1280, height=900)
        self.pg.evaluate(EVERYTHING)
        # a tela relê o estado de 4 em 4 segundos: sem isto, uma releitura no meio tirava o que o TUDO ligou («Novo quadro: não achei»)
        everything = self.pg.evaluate("CORRERIA_TESTE.S.e")
        self.pg.route("**/api/estado*", lambda r: r.fulfill(json=everything))
        bad = []
        for names in S.MANUAL.known_items():
            self.pg.evaluate(EVERYTHING)
            r = self.pg.evaluate(OPENS, list(names))
            if r and not (r == "sem tela" and names[2:3] and names[2] in OF_HA):
                bad.append(" › ".join(names) + ": " + r)
        self.assertEqual(bad, [])

    def test_o_endereco_que_o_home_assistant_passa(self):
        manual_app(self)
        self.open_(width=390)
        self.pg.evaluate("() => { const f = document.createElement('iframe'); f.id = 'casa'; document.body.appendChild(f); }")
        self.assertIsNone(self.pg.evaluate("() => abreCaminho.ir(['Mais', 'Não existe'], abreCaminho.mapa())"), "a tela que não existe não faz nada")
        self.pg.evaluate("() => abreCaminho.ir(['Mais', 'Rondas'], abreCaminho.mapa())")
        self.pg.wait_for_function("() => CORRERIA_TESTE.S.tela === 'rondas'")


class TheManual(unittest.TestCase):
    def test_a_ferramenta_e_o_docs(self):
        self.assertTrue(S.MANUAL.excerpts(), "o DOCS.md")
        self.assertIsInstance(S.MANUAL, M.Manual)


if __name__ == "__main__":
    unittest.main()

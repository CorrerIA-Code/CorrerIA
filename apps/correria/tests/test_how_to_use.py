"""A Conversa pergunta ao manual do app do assunto (a como_usar de cada um) e a resposta traz a tela, com o Abrir: a do CorrerIA abre aqui mesmo; a
de outro app, pelo /ir/… dele. E todo caminho escrito no manual existe na tela. Casa inventada (Ana, Beto)."""
import json
import os
import unittest
import unittest.mock as mock

from tests.test_board import Base, S, pedir_url
from tests.base import AppFalso
from tests.test_screen_last_backup import TELAS, CasaEmDia
from ai import tool_scope as E
from ai import ai_correria as ia
from shared import manual as M

ENTRADA = {"type": "object", "properties": {"pergunta": {"type": "string"}}, "required": ["pergunta"], "additionalProperties": False}
MALA = "Mais › Configurações › Opções › Família"
DITO = f"O que o manual do CronologIA diz:\n[Remédios da viagem]\nLigue em **{MALA}**.\nTelas: {MALA}; Mais › Família\nO que está ligado agora: {{}}"
RESPOSTA = f"No CronologIA, ligue os Remédios da viagem em {MALA}."
DO_HA = {"Aplicativo complementar", "Aplicativos", "Assistentes de voz", "Dispositivos e serviços", "Pessoas", "Sistema", "Áreas, etiquetas e zonas"}  # telas do Home Assistant
ABRE = """async (nomes) => { const mapa = abreCaminho.mapa(), sabe = abreCaminho.sabe(nomes, mapa); if (!sabe) return 'sem tela';
  const el = await abreCaminho.ir(nomes, Object.assign(mapa, { espera: 600 })), d = (t) => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  return !sabe.resto.length || (el && d(el.textContent).includes(d(nomes[nomes.length - 1]))) ? '' : 'não achei'; }"""


def app_do_manual(teste, app="cronologia", nome="CronologIA", dito=DITO, painel="/app/abc123_cronologia"):
    """Um app que responde pela como_usar, com o endereço dele no Home Assistant."""
    ap = AppFalso(nome, [{"nome": "como_usar", "titulo": "Como usar o CorrerIA", "descricao": f"Como se faz uma coisa no {nome}.", "entrada": ENTRADA, "grava": False, "apaga": False}])
    teste.addCleanup(ap.fechar)
    de_antes = ap.rotas["/api/integracao/ferramentas"]
    ap.rotas["/api/integracao/ferramentas"] = lambda h, c: (ap.feitos.append(c), (200, {"texto": dito}))[1] if h.command == "POST" else de_antes(h, c)
    ap.publicar(S.SHARE_DIR, app)
    arq = os.path.join(S.SHARE_DIR, app, "correria.json")
    with open(arq, encoding="utf-8") as f:
        d = json.load(f)
    with open(arq, "w", encoding="utf-8") as f:
        json.dump(dict(d, **({"painel": painel} if painel else {})), f)
    S.APPS._quando = 0
    return ap


def ia_de_mentira(teste, chama, resposta, pedidos=None):
    """A IA chama as como_usar pedidas e depois responde."""
    vez = []

    def chamar(pedido, *a, **k):
        if pedidos is not None:
            pedidos.append(pedido)
        vez.append(1)
        return {"chamar": [{"ferramenta": f, "argumentos": {"pergunta": "remédios da viagem"}} for f in chama], "resposta": ""} if len(vez) % 2 else {"chamar": [], "resposta": resposta}
    for p in (mock.patch.object(S.AGENTE, "chamar_ia", chamar), mock.patch.object(S.AGENTE, "simulada", False)):
        p.start()
        teste.addCleanup(p.stop)


class AsTelas(unittest.TestCase):
    def test_a_linha_das_telas(self):
        self.assertEqual(ia.telas_lidas(DITO), [["Mais", "Configurações", "Opções", "Família"], ["Mais", "Família"]])
        self.assertEqual(ia.telas_lidas("O manual do CronologIA não fala disso."), [])
        self.assertEqual(ia.telas_lidas("Telas: Mais; Outra › Coisa; Mais › › X"), [], "só um caminho inteiro do Mais")

    def test_a_tela_que_a_resposta_diz(self):
        lidas = {("cronologia", "CronologIA"): ia.telas_lidas(DITO), ("resolvia", "ResolvIA"): [["Mais", "Configurações", "Opções", "Família"]]}
        fam = {"app": "cronologia", "nome": "CronologIA", "caminho": ["Mais", "Configurações", "Opções", "Família"]}
        self.assertEqual(ia.telas_da_resposta(RESPOSTA, lidas), [fam], "o mesmo caminho em dois apps: vale o que a resposta cita")
        self.assertEqual([t["app"] for t in ia.telas_da_resposta(f"Em {MALA}.", lidas)], ["cronologia", "resolvia"], "sem citar nenhum, os dois")
        self.assertEqual(ia.telas_da_resposta("Não achei isso no manual.", lidas), [])

    def test_a_pergunta_de_como_usar_leva_a_como_usar_de_todos(self):
        apps = [{"app": a, "nome": a, "assunto": "x"} for a in ("cronologia", "resolvia")]
        todas = [{"id": f"{a['app']}_{n}", "app": a, "nome": n, "titulo": n, "descricao": "d" * 9000, "entrada": {}, "grava": False, "apaga": False} for a in apps for n in ("como_usar", "resumo", "x1", "x2")]
        ids = E.escolher(todas, [{"papel": "eu", "texto": "como faço para ligar o aviso?"}])
        self.assertTrue(ids["filtrou"])
        self.assertLessEqual({"cronologia_como_usar", "resolvia_como_usar"}, ids["ids"])
        self.assertIn("como usar", ids["motivo"])
        self.assertNotIn("como usar", E.escolher(todas, [{"papel": "eu", "texto": "o que vence hoje?"}])["motivo"])


class NoServidor(Base):
    def pergunta(self, texto="Como faço para levar os remédios na viagem?"):
        st, r = pedir_url(self.url + "/api/conversa", "POST", {"texto": texto}, cab=self.CAB)
        self.assertEqual(st, 200, r)
        return json.loads(r)["mensagens"][-1]

    def test_a_de_outro_app(self):
        ap, pedidos = app_do_manual(self), []
        ia_de_mentira(self, ["cronologia_como_usar"], RESPOSTA, pedidos)
        m = self.pergunta()
        self.assertEqual(ap.feitos[-1]["nome"], "como_usar")
        self.assertIn("<app>_como_usar", pedidos[0])
        self.assertEqual(m["telas"], [{"app": "cronologia", "nome": "CronologIA", "caminho": ["Mais", "Configurações", "Opções", "Família"],
                                       "href": "/app/abc123_cronologia/ir/Mais/Configura%C3%A7%C3%B5es/Op%C3%A7%C3%B5es/Fam%C3%ADlia"}])

    def test_sem_o_endereco_do_app_nao_ha_abrir(self):
        app_do_manual(self, painel=None)
        ia_de_mentira(self, ["cronologia_como_usar"], RESPOSTA)
        self.assertNotIn("telas", self.pergunta())

    def test_a_do_proprio_correria(self):
        app_do_manual(self)
        t, erro = S.FERR.usar(S.FERR.achar("correria_como_usar"), {"pergunta": "receber os avisos no celular"}, {}, "CorrerIA")
        self.assertFalse(erro)
        self.assertIn("O que o manual do CorrerIA diz", t)
        self.assertIn('O que está ligado agora: {"usar_ia"', t)
        self.assertEqual(S.FERR.usar(S.FERR.achar("correria_como_usar"), {"pergunta": " "}, {}, "CorrerIA"), ("pergunta: o que a pessoa quer saber fazer no CorrerIA.", True))
        self.assertEqual(S.telas_para_abrir([{"app": "correria", "nome": "CorrerIA", "caminho": ["Mais", "Rondas"]}]), [{"app": "correria", "nome": "CorrerIA", "caminho": ["Mais", "Rondas"]}])


# os cartões que só aparecem com o painel do CronologIA, o conector, a Casa e o app dentro do Home Assistant
TUDO = '''() => { const e = CORRERIA_TESTE.S.e; Object.assign(e, { painel: e.painel || '/painel', cheia: true, atalho: '/app/abc123_correria' });
  e.mcp = Object.assign({}, e.mcp, { ligado: true }); e.casa = Object.assign({}, e.casa, { ligado: true, disponivel: true });
  e.visita = { pode: true, ligada: true }; e.painel_cabecalho = true; e.youtube = Object.assign({}, e.youtube, { ligado: true }); e.spotify = { on: true }; e.chrome = { disponivel: true, ligado: false }; e.paginas = { ligado: true, recebe: [] };
  const fora = { on: false, falta: '', erro: '', itens: [] }; e.agendas = { disponivel: true, google_agenda: fora, google_tarefas: fora, outlook: fora };
  e.quadro = Object.assign({}, e.quadro, { disponivel: true, usar: true, listas: [], max_listas: 20 }); CORRERIA_TESTE.render(); }'''


class NaTela(CasaEmDia):
    def test_o_abrir_da_resposta(self):
        app_do_manual(self)
        dito = "No CorrerIA, ligue em Mais › Configurações › Opções › Avisos."
        M_LIDO = "Telas: Mais › Configurações › Opções › Avisos"
        for larg, alt, tema in TELAS:
            with mock.patch.object(S, "como_usar", lambda p: M_LIDO):
                ia_de_mentira(self, ["correria_como_usar", "cronologia_como_usar"], f"{dito} {RESPOSTA}")
                self.abrir(largura=larg, altura=alt)
                self.pg.emulate_media(color_scheme=tema)
                self.pg.wait_for_function("() => CORRERIA_TESTE.S.ch.msgs !== null")
                self.pg.click("#ch-txt")
                self.pg.fill("#ch-txt", "Como faço para receber os avisos no celular?")
                self.pg.click("#ch-pri")
                self.pg.wait_for_selector(".ch-msg.ia:last-child .ch-tela")
            linhas = [x.split("\n") for x in self.pg.locator(".ch-msg.ia >> nth=-1").locator(".ch-tela").all_inner_texts()]
            self.assertEqual(linhas, [["Avisos", "CorrerIA › Mais › Configurações › Opções", "Abrir"], ["Família", "CronologIA › Mais › Configurações › Opções", "Abrir"]], larg)
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, larg)
            self.assertEqual(self.pg.evaluate("""() => [...document.querySelectorAll('.ch-msg.ia:last-child .ch-tela')].filter((l) => { const b = l.querySelector('.btn').getBoundingClientRect(), r = l.getBoundingClientRect();
                return b.height < 44 || b.right > r.right || b.left < r.left; }).length"""), 0, larg)
            self.assertEqual(self.pg.locator(".ch-msg.ia:last-child .ch-tela a.btn").get_attribute("href"), "/app/abc123_cronologia/ir/Mais/Configura%C3%A7%C3%B5es/Op%C3%A7%C3%B5es/Fam%C3%ADlia")
            self.foto(f"como-usar-resposta-{larg}")
            self.pg.click(".ch-msg.ia:last-child .ch-tela button.btn")
            self.pg.wait_for_selector('.abas [data-v="opcoes"].on')
            self.pg.wait_for_timeout(900)
            self.assertTrue(self.pg.evaluate("""() => { const h = [...document.querySelectorAll('#app .card h2')].find((x) => x.textContent.trim() === 'Avisos'), r = h && h.getBoundingClientRect();
                return !!r && r.top >= 0 && r.bottom <= innerHeight; }"""), f"{larg}: o cartão à vista")
            self.foto(f"como-usar-abriu-{larg}")

    def test_todo_caminho_do_manual_existe(self):
        """Um caminho escrito no manual que não existe na tela é um manual velho, e o Abrir dele não leva a lugar nenhum."""
        app_do_manual(self)
        S.salvar_config({"procurar_on": True, "quadros_on": True, "visita_on": True, "youtube_on": True, "spotify_on": True, "mandar_on": True})
        self.abrir(largura=1280, altura=900)
        self.pg.evaluate(TUDO)
        # a tela relê o estado de 4 em 4 segundos: sem isto, uma releitura no meio tirava o que o TUDO ligou («Novo quadro: não achei»)
        tudo = self.pg.evaluate("CORRERIA_TESTE.S.e")
        self.pg.route("**/api/estado*", lambda r: r.fulfill(json=tudo))
        ruins = []
        for nomes in S.MANUAL.conhecidos():
            self.pg.evaluate(TUDO)
            r = self.pg.evaluate(ABRE, list(nomes))
            if r and not (r == "sem tela" and nomes[2:3] and nomes[2] in DO_HA):
                ruins.append(" › ".join(nomes) + ": " + r)
        self.assertEqual(ruins, [])

    def test_o_endereco_que_o_home_assistant_passa(self):
        app_do_manual(self)
        self.abrir(largura=390)
        self.pg.evaluate("() => { const f = document.createElement('iframe'); f.id = 'casa'; document.body.appendChild(f); }")
        self.assertIsNone(self.pg.evaluate("() => abreCaminho.ir(['Mais', 'Não existe'], abreCaminho.mapa())"), "a tela que não existe não faz nada")
        self.pg.evaluate("() => abreCaminho.ir(['Mais', 'Rondas'], abreCaminho.mapa())")
        self.pg.wait_for_function("() => CORRERIA_TESTE.S.tela === 'rondas'")


class OManual(unittest.TestCase):
    def test_a_ferramenta_e_o_docs(self):
        self.assertTrue(S.MANUAL.trechos(), "o DOCS.md")
        self.assertIsInstance(S.MANUAL, M.Manual)


if __name__ == "__main__":
    unittest.main()

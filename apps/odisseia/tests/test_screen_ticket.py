"""OdisseIA: o ingresso de cinema que abre o Agora, no navegador de verdade. O número é o que sai hoje, os episódios e os jogos, o mesmo do
sensor.odisseia_sai_hoje; sem nada hoje, o próximo, com o dia; sem nada com data, os títulos da lista; sem nenhum título, só o convite. Embaixo,
quantos estão na lista e em andamento, as contas do Relatório. No celular, logo embaixo do título; no computador, ao lado do primeiro cartão. A
casa é inventada (Ana e Beto) e o hoje é 24/11/2026, uma terça."""
import datetime
import unittest

from tests import support, test_screen as T, test_screen_more as M
from tests.support import S

REL, ANA = S.report, "person.ana"
TODAY = support.TODAY[:10]


def movie(i, name="Rio Lua", **more):
    return dict({"id": f"t0000f{i:03d}", "tipo": "filme", "nome": name}, **more)


def series(i, name, data="", **more):
    return dict({"id": f"t0000a{i:03d}", "tipo": "serie", "nome": name, "temporadas": [{"n": 1, "episodios": 6}],
                 "ultimo": {"data": "2026-11-01", "temp": 1, "ep": 4, "nome": ""}, "proximo": {"data": data, "temp": 1, "ep": 5, "nome": ""} if data else None}, **more)


def game(i, name, data="", **more):
    return dict({"id": f"t0000b{i:03d}", "tipo": "jogo", "nome": name, "data": data}, **more)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Ticket(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    open_ = M.More.open_

    def setUp(self):
        T.TestScreen.setUp(self)
        support.pin_today(self)
        S.store_key(support.KEY)  # as contas postas: sem o Comece aqui
        S.store_igdb(support.IGDB_ID, support.IGDB_SECRET)

    def home(self, *title_list, **settings):
        d = S.read()
        d["titulos"] = [dict({"quem": [ANA], "situacao": "quero"}, **t) for t in title_list]
        d["ajustes"]["tipos"] = {"filme": True, "serie": True, "jogo": True, "livro": True}
        d["ajustes"].update(settings)
        S.save_titles(d)

    def says(self, pg):
        """O que o ingresso diz: o rótulo, o número, o que vem ao lado dele, o nome e a linha de baixo."""
        return pg.evaluate("""() => { const t = s => { const x = document.querySelector('.ticket ' + s); return x ? x.innerText.replace(/\\s+/g, ' ').trim() : ''; };
            const n = document.querySelector('.ticket .ticket-n'); return [t('.ticket-rot'), [...n.childNodes].find(x => x.nodeType === 3).data, t('.ticket-n small'), t('.ticket-name'), [...document.querySelectorAll('.ticket-l span')].map(x => x.innerText.replace(/\\s+/g, ' ').trim())]; }""")

    def on_sensor(self):
        return S.sensor_states(S.read(), datetime.date.fromisoformat(TODAY))[S.SENSOR_OUT_TODAY]["state"]

    def test_o_que_sai_hoje_a_mesma_conta_do_sensor(self):
        """Os episódios e os jogos de hoje; o jogo já concluído e o filme não contam. Só um: no singular. Desligado o tipo, só
        o que ficou. A linha de baixo tem os números do Relatório."""
        self.home(series(1, "Mar Alto", TODAY, temp=1, ep=4), series(2, "Casa no Morro", TODAY, situacao="visto"), series(3, "Vento Sul", "2026-11-27"), game(1, "Ilha Azul", TODAY),
                  game(2, "Torre Velha", TODAY, situacao="visto"), game(3, "Farol", "2027-03-01", jogando=True), movie(1),
                  {"id": "t0000c001", "tipo": "livro", "nome": "O Farol", "pagina": 10, "paginas": 320})
        pg = self.open_()
        label_text, num, unit, name, row = self.says(pg)
        self.assertEqual((label_text, num, unit, name), ("Saem hoje", "3", "2 episódios e 1 jogo", ""))
        self.assertEqual(int(num), self.on_sensor())
        numbers = {x["k"]: x["valor"] for x in REL.data(S.read(), today=datetime.date.fromisoformat(TODAY))["numeros"]}
        self.assertEqual(row, [f"{numbers['lista']} títulos na lista", f"{numbers['andamento']} em andamento"])
        self.assertEqual(row, ["8 títulos na lista", "3 em andamento"])
        self.assertEqual(pg.get_attribute(".ticket", "role"), "img")
        self.assertEqual(pg.get_attribute(".ticket", "aria-label"), "Saem hoje: 2 episódios e 1 jogo. 8 títulos na lista. 3 em andamento.")
        S.change_settings({"tipos": {"jogo": False}})
        pg = self.open_()
        self.assertEqual(self.says(pg)[:3], ["Saem hoje", "2", "episódios"])
        self.assertEqual(self.on_sensor(), 2)
        S.change_settings({"tipos": {"jogo": True, "serie": False}})
        pg = self.open_()
        self.assertEqual(self.says(pg)[:3], ["Sai hoje", "1", "jogo"])
        self.assertEqual(pg.get_attribute(".ticket", "aria-label"), "Sai hoje: 1 jogo. 5 títulos na lista. 2 em andamento.")

    def test_sem_nada_hoje_o_proximo_com_o_dia(self):
        self.home(series(1, "Mar Alto", "2026-11-27"), game(1, "Ilha Azul", "2027-03-01"), game(2, "Já Saiu", "2026-11-23"))
        pg = self.open_()
        self.assertEqual(self.says(pg), ["Próximo a sair", "27/11", "sexta", "Mar Alto", ["3 títulos na lista"]], "sem nada em andamento, só a primeira conta")
        self.assertEqual(pg.get_attribute(".ticket", "aria-label"), "Próximo a sair: Mar Alto, sexta, 27/11. 3 títulos na lista.")
        self.home(series(1, "Mar Alto", "2026-11-25"), game(1, "Ilha Azul", "2026-11-25"))
        pg = self.open_()
        self.assertEqual(self.says(pg)[:4], ["Próximo a sair", "Amanhã", "", "Ilha Azul e mais 1"])
        self.assertEqual(pg.get_attribute(".ticket", "aria-label"), "Próximo a sair: Ilha Azul e mais 1, amanhã. 2 títulos na lista.")
        self.home(game(1, "Ilha Azul", "2027-03-01"))
        pg = self.open_()
        self.assertEqual(self.says(pg), ["Próximo a sair", "01/03", "de 2027", "Ilha Azul", ["1 título na lista"]])
        self.assertEqual(pg.get_attribute(".ticket", "aria-label"), "Próximo a sair: Ilha Azul, 01/03 de 2027. 1 título na lista.")

    def test_sem_nada_com_data_e_sem_nenhum_titulo(self):
        self.home(movie(1), series(1, "Mar Alto", temp=1, ep=2))
        pg = self.open_()
        self.assertEqual(self.says(pg), ["Na lista", "2", "títulos", "", ["1 em andamento"]], "a conta da lista não aparece duas vezes")
        self.home(movie(1, situacao="visto", visto_em="2026-11-02"))
        pg = self.open_()
        self.assertEqual(self.says(pg), ["Na lista", "1", "título", "", []])
        self.assertEqual(pg.get_attribute(".ticket", "aria-label"), "1 título na lista.")
        self.assertEqual(pg.locator("#nada-agora").count(), 1)
        self.home()
        for width in (390, 1280):
            pg = self.open_(width=width)
            self.assertEqual(pg.locator("#comeco").count(), 1, "o Vamos começar")
            self.assertEqual(pg.locator(".ticket").count(), 0, "sem ingresso vazio")

    PLACE = """() => { const r = s => { const x = document.querySelector(s); return x && x.getBoundingClientRect(); }, ing = r('.ticket');
        const cs = [...document.querySelectorAll('#app .card')].map(c => c.getBoundingClientRect());
        return { cab: Math.round(ing.top - r('.header-screen').bottom), linha: Math.round(ing.top - r('.now-fold-all').bottom), l: Math.round(ing.left), r: Math.round(ing.right), t: Math.round(ing.top), b: Math.round(ing.bottom),
                 app: [Math.round(r('.header-screen').left), Math.round(r('.header-screen').right)], cards: cs.map(c => ({ l: Math.round(c.left), r: Math.round(c.right), t: Math.round(c.top), b: Math.round(c.bottom) })) }; }"""

    def test_no_celular_logo_embaixo_do_titulo(self):
        self.home(series(1, "Mar Alto", TODAY, temp=1, ep=4), *[movie(i, f"Filme {i}") for i in range(4)])
        for width in (320, 390):
            pg = self.open_(width=width)
            m = pg.evaluate(self.PLACE)
            self.assertEqual((m["l"], m["r"]), tuple(m["app"]), "na largura da tela")
            self.assertTrue(0 < m["cab"] <= 18, m)
            self.assertLess(m["linha"], 0, "antes da linha do Fechar tudo")
            self.assertTrue(all(c["t"] > m["b"] for c in m["cards"]), m)
            self.assertGreaterEqual(m["b"] - m["t"], 196, "a altura da etiqueta do InventarIA")
            self.assertEqual(pg.locator("#app .ticket button, #app .ticket a").count(), 0)

    def test_no_computador_ao_lado_do_primeiro_cartao(self):
        """O primeiro do mosaico, na coluna da esquerda, com um cartão ao lado e os outros embaixo dele. O cartão curto termina
        junto com ele; com um cartão só, comprido, ou todos escondidos, o ingresso fica na largura toda: nada solto no vazio."""
        self.home(series(1, "Mar Alto", TODAY, temp=1, ep=4), game(1, "Ilha Azul", TODAY), *[movie(i, f"Filme {i}") for i in range(6)])
        for width in (1000, 1280, 1920):
            pg = self.open_(width=width)
            pg.wait_for_selector(".g-mosaic.mosaic-on")
            m = pg.evaluate(self.PLACE)
            self.assertGreaterEqual(m["linha"], 0, "depois da linha do Fechar tudo")
            self.assertEqual(m["l"], m["app"][0])
            self.assertEqual((m["cards"][0]["t"], m["cards"][0]["l"] - m["r"]), (m["t"], 18), "o cartão começa junto, a 18 px")
            underneath = [c for c in m["cards"] if c["l"] == m["l"]]
            self.assertEqual(min(c["t"] for c in underneath) - m["b"], 18, "e o seguinte embaixo do ingresso")
            self.assertEqual(max(c["b"] for c in underneath), max(c["b"] for c in m["cards"]), "as duas colunas terminam juntas")
        # um cartão só, curto, ao lado: os dois com a mesma altura
        self.home(game(1, "Ilha Azul", jogando=True))
        pg = self.open_(width=1280)
        m = pg.evaluate(self.PLACE)
        self.assertEqual((m["cards"][0]["t"], m["cards"][0]["b"]), (m["t"], m["b"]))
        # um cartão só, comprido: a largura toda para os dois
        self.home(*[game(i, f"Jogo {i}", jogando=True) for i in range(6)])
        pg = self.open_(width=1280)
        m = pg.evaluate(self.PLACE)
        self.assertEqual((m["l"], m["r"]), tuple(m["app"]))
        self.assertEqual((m["cards"][0]["l"], m["cards"][0]["r"], m["cards"][0]["t"] - m["b"]), (m["l"], m["r"], 18))
        # fechado o cartão, o ingresso volta para o lado dele
        pg.click("#app .card > .rot")
        pg.wait_for_function("() => !document.querySelector('.ticket.full-width')")
        m = pg.evaluate(self.PLACE)
        self.assertEqual(m["cards"][0]["t"], m["t"])
        # Os Quero têm a largura toda. Só com eles, o ingresso também; com outros antes, as duas colunas de cima terminam juntas
        self.home(*[movie(i, f"Filme {i}") for i in range(6)])
        pg = self.open_(width=1280)
        m = pg.evaluate(self.PLACE)
        self.assertEqual((m["l"], m["r"], m["cards"][0]["l"], m["cards"][0]["r"], m["cards"][0]["t"] - m["b"]), tuple(m["app"]) * 2 + (18,))
        self.home(game(1, "Ilha Azul", jogando=True), series(1, "Mar Alto", temp=1, ep=2), {"id": "t0000c001", "tipo": "livro", "nome": "Farol Azul", "pagina": 20, "paginas": 200}, *[movie(i, f"Filme {i}") for i in range(6)])
        for width in (1000, 1280, 1920):
            pg = self.open_(width=width)
            pg.wait_for_selector(".g-mosaic.mosaic-on")
            m = pg.evaluate(self.PLACE)
            i_want = next(c for c in m["cards"] if c["r"] - c["l"] == m["app"][1] - m["app"][0])
            upward = [c for c in m["cards"] if c["b"] <= i_want["t"]]
            end_list = {max([c["b"] for c in upward if c["l"] == x] + ([m["b"]] if x == m["l"] else [])) for x in {c["l"] for c in upward} | {m["l"]}}
            self.assertEqual((len(end_list), i_want["t"] - max(end_list)), (1, 18), m)
            if width >= 1280:  # um título em cada: a segunda linha começa junto, sem os 4 px de diferença do ingresso
                self.assertEqual({c["t"] for c in upward if c["t"] > m["t"]}, {m["b"] + 18}, m)
        # todos escondidos
        self.home(movie(1), agora_ocultos=["quero"])
        pg = self.open_without_card(1280)
        m = pg.evaluate(self.PLACE.replace("r('.now-fold-all').bottom", "0"))
        self.assertEqual((m["l"], m["r"]), tuple(m["app"]))
        self.assertIn("Todos os cartões estão escondidos.", pg.inner_text("#app"))

    def open_without_card(self, width):
        pg = self.nav.new_page(viewport={"width": width, "height": 800})
        self.addCleanup(pg.close)
        pg.goto(self.base + "/")
        pg.wait_for_selector("#app .ticket")
        return pg

    def test_nada_cortado(self):
        """O nome comprido quebra em linhas e o texto fica dentro do ingresso, também com a letra mais larga do Linux."""
        long_text = "As Extraordinárias Aventuras da Família Monteiro na Ilha do Fim do Mundo"
        for title_list in ((series(1, long_text, "2026-11-27"), movie(1)), (series(1, "Extraordinariamentecompridissimoesemespaco", "2026-11-25"), movie(1)),
                        (*[series(i, f"Série {i}", TODAY) for i in range(12)], *[game(i, f"Jogo {i}", TODAY) for i in range(3)])):
            self.home(*title_list)
            for width in (320, 390, 1000, 1280, 1920):
                pg = self.open_(width=width)
                pg.add_style_tag(content="* { letter-spacing: 0.3px !important }")
                outside = pg.evaluate("""() => { const c = document.querySelector('.ticket-body').getBoundingClientRect(), o = [];
                    for (const x of document.querySelectorAll('.ticket-body p, .ticket-body small, .ticket-body span')) { const g = document.createRange(); g.selectNodeContents(x); const r = g.getBoundingClientRect();
                      if (r.width && (r.left < c.left || r.right > c.right - 9 || r.top < c.top || r.bottom > c.bottom)) o.push([x.className || x.tagName, x.textContent, Math.round(r.right - c.right)]); } return o; }""")
                self.assertEqual(outside, [], f"{width}: {title_list[0]['nome']}")


if __name__ == "__main__":
    unittest.main()

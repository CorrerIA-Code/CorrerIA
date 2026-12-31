"""A rádio na tela: o cartão em Integrações, a tela Rádio (procurar, favoritar, tocar aqui e numa caixa), o som que o navegador recusa e a Tela cheia. O servidor é
o de verdade; a internet, a casa e as estações são de mentira. CORRERIA_PRINTS=<pasta> guarda as fotos."""
import os
import struct
from unittest import mock

from tests import test_radio as R
from tests.fake_radio import STATIONS, raw
from tests.test_screen_cov_full_screen import FullScreen
from tests.test_screen_last_backup import SCREEN_LIST
from tests.test_screen_services import Services
from tests.test_screen_states import S

SOUND = b"RIFF" + struct.pack("<I", 36 + 240_000) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 8000, 1, 8) + b"data" + struct.pack("<I", 240_000) + b"\x80" * 240_000  # meio minuto de silêncio


class House:
    """A casa da rádio: duas caixas de som e as estações inventadas, sem internet."""
    logger, call, swap = R.WithRadio.logger, R.WithRadio.call, R.WithRadio.swap

    def house(self):
        self.states, self.sent, self.clock, self.logged, self.offline = [R.box(R.KITCHEN, "Caixa da cozinha"), R.box(R.ROOM, "Caixa da sala")], [], [1000.0], [], False
        stations = [R.radio_browser.station(s) for s in STATIONS]
        browser = mock.Mock(agent="CorrerIA/9.9.9")
        browser.search.side_effect = lambda text: self.answer_own([s for s in stations if text.lower() in f"{s['name']} {s['state']} {' '.join(s['tags'])}".lower()])
        browser.by_id.side_effect = lambda station: next((s for s in stations if s["id"] == station), None)
        self.radio = R.radio.Radio(browser, os.path.join(S.DATA_DIR, "radio.json"), lambda: self.states, list, self.call, self.logger, now=lambda: self.clock[0])
        self.swap(S.context, "RADIO", self.radio)
        self.swap(self.radio, "check", self.checked)
        self.addCleanup(S.save_config, {"radio_on": False})
        self.addCleanup(S._remove_datum, self.radio.path)

    def answer_own(self, found):
        if self.offline:
            raise R.radio.RadioError(R.radio_browser.NO_ANSWER)
        return found

    def checked(self, station):
        if station["url"].endswith("/fora"):
            raise R.radio.RadioError(R.radio.OFF_AIR)
        return True

    def open_(self, *a, **kw):
        super().open_(*a, **kw)
        self.addCleanup(self.pg.unroute_all, behavior="ignoreErrors")  # um pedido ainda no caminho quando a página fecha cairia no teste seguinte

    def with_sound(self, pg):
        pg.route("http://som.exemplo.com/**", lambda r: r.fulfill(body=SOUND, content_type="audio/wav"))


class RadioScreen(House, Services):
    def setUp(self):
        super().setUp()
        self.house()

    def open(self, width=390, height=844, theme="dark", on=True, **kw):
        S.save_config({"radio_on": on})
        self.open_(width=width, height=height, before=self.with_sound, **kw)
        self.pg.emulate_media(color_scheme=theme)

    def row(self, card, name):
        return self.pg.locator(f"#radio-{card} li", has=self.pg.locator("b", has_text=name))

    def says(self, selector, *texts):
        self.pg.wait_for_function("([s, ts]) => { const e = document.querySelector(s); return !!e && ts.every(t => e.innerText.includes(t)); }", arg=[selector, list(texts)])

    def test_from_the_switch_to_the_sound(self):
        for width, height, theme in SCREEN_LIST:
            with self.subTest(width=width):
                self.sent.clear()
                self.states[0]["attributes"]["volume_level"] = 0.4
                S._remove_datum(self.radio.path)
                self.open(width, height, theme, on=False)
                self.go_to("opcoes", "apps")
                self.pg.click('#radio [data-a="radio-toggle"]')
                self.notice("Rádio ligada")
                self.assertEqual(self.pg.get_attribute("#radio .tip-text a", "href"), "https://www.radio-browser.info")
                self.pg.locator(".go-back").first.click()
                self.pg.click('.more-list [data-a="tela-radio"]')
                self.says("#radio-favorites", "Nenhuma favorita. Procure uma rádio e toque no coração.")
                self.pg.click('[data-a="radio-search"]')
                self.notice("Escreva o nome, a cidade ou o gênero.")
                self.pg.fill("#radio-query", "farol")
                self.pg.press("#radio-query", "Enter")
                self.says("#radio-search", "Rádio Farol", "Paraná · jazz, noite · 128 kbps", "Lisboa, Portugal")
                self.row("search", "Rádio Farol").locator('[data-a="radio-favorite"]').click()
                self.notice("Nas favoritas da casa")
                self.says("#radio-favorites", "Rádio Farol")
                self.assertEqual(self.row("search", "Rádio Farol").locator('[data-a="radio-favorite"]').get_attribute("aria-pressed"), "true")
                self.row("favorites", "Rádio Farol").locator('[data-a="radio-play"]').click()
                self.says("#radio-place", "Rádio Farol", "Nesta tela · volume 100%")
                self.pg.wait_for_function("() => !document.querySelector('#radio-place').innerText.includes('Abrindo')")
                self.pg.click('#radio-place [aria-label="Diminuir o volume: Nesta tela"]')
                self.says("#radio-place", "volume 90%")
                self.assertTrue(self.pg.is_enabled('#radio-place [aria-label="Aumentar o volume: Nesta tela"]'))
                self.fits()
                self.photo(f"radio-here-{width}")
                self.assertEqual(self.sent, [], "nesta tela, a casa não recebe nada")
                self.pg.evaluate("history.back()")
                self.pg.wait_for_selector(".more-list")
                self.pg.locator('#sidebar [data-a="lado-ir"][data-v=""], .go-back').locator("visible=true").first.click()
                self.pg.click('.notice-top[data-a="tela-radio"]')
                self.says("#radio-place", "Rádio Farol")
                self.pg.click('#radio-place [aria-label="Parar: Nesta tela"]')
                self.pg.wait_for_selector("#radio-place .zips", state="detached")
                self.pg.click(f'[data-a="radio-place"][data-v="{R.KITCHEN}"]')
                self.row("favorites", "Rádio Farol").locator('[data-a="radio-play"]').click()
                self.notice("Tocando em Caixa da cozinha")
                self.says("#radio-place", "Caixa da cozinha · volume 40%")
                self.pg.click('#radio-place [aria-label="Aumentar o volume: Caixa da cozinha"]')
                self.when(lambda: len(self.sent) == 2)
                self.assertEqual(self.sent[1], ("media_player/volume_set", {"entity_id": R.KITCHEN, "volume_level": 0.5}))
                self.photo(f"radio-box-{width}")
                self.row("favorites", "Rádio Farol").locator('[data-a="radio-stop"]').click()
                self.pg.wait_for_selector("#radio-place .zips", state="detached")
                self.row("favorites", "Rádio Farol").locator('[data-a="radio-favorite"]').click()
                self.notice("Saiu das favoritas")
                self.pg.click("#toast button")
                self.says("#radio-favorites", "Rádio Farol")
                self.pg.click('[data-a="radio-place"][data-v=""]')

    def test_three_quick_taps_on_the_volume(self):
        """Três toques seguidos no volume de uma caixa subiam um degrau só."""
        self.ready()
        self.pg.click(f'[data-a="radio-place"][data-v="{R.KITCHEN}"]')
        self.pg.locator('#radio-search [data-a="radio-play"]').first.click()
        louder = '#radio-place [aria-label="Aumentar o volume: Caixa da cozinha"]'
        self.pg.wait_for_selector(louder)
        self.pg.evaluate("s => { for (let n = 0; n < 3; n += 1) document.querySelector(s).click(); }", louder)
        self.says("#radio-place", "Caixa da cozinha · volume 70%")
        self.assertEqual([d["volume_level"] for _, d in self.sent[1:]], [0.5, 0.6, 0.7])

    def test_the_slow_station_does_not_take_the_place(self):
        """Tocada outra estação enquanto a primeira demorava a responder, a primeira tomava o lugar dela quando chegava."""
        self.ready("rádio")
        play = self.pg.locator('#radio-search [data-a="radio-play"]')
        self.pg.wait_for_function("document.querySelectorAll('#radio-search li b').length > 1")
        names = self.pg.locator("#radio-search li b").all_inner_texts()
        self.pg.evaluate("""() => { const real = window.fetch; let first = true;
          window.fetch = (u, o) => { if (!first || !String(u).endsWith('radio/play')) return real(u, o);
            first = false; return new Promise(ok => { window.__go = async () => { ok(await real(u, o)); }; }); }; }""")
        play.nth(0).click()
        self.pg.wait_for_function("!!window.__go")
        play.nth(1).click()
        self.says("#radio-place", names[1])
        self.pg.evaluate("async () => { await window.__go(); await new Promise(r => setTimeout(r, 500)); }")
        self.assertEqual(self.pg.evaluate("document.querySelector('#radio-place').innerText.includes(%r)" % names[0]), False)
        self.says("#radio-place", names[1])

    def ready(self, query="farol", **kw):
        self.open(**kw)
        self.go_to("radio")
        self.pg.fill("#radio-query", query)
        self.pg.click('[data-a="radio-search"]')

    def test_what_can_go_wrong(self):
        self.states[1]["state"] = "unavailable"
        self.ready("rádio")
        self.says("#radio-search", "Rádio Parada")
        self.assertTrue(self.pg.is_disabled(f'[data-a="radio-place"][data-v="{R.ROOM}"]'))
        self.says("#radio-place", "Sem rede agora: Caixa da sala.")
        self.row("search", "Rádio Parada").locator('[data-a="radio-play"]').click()
        self.notice(R.radio.OFF_AIR)
        self.assertEqual(self.pg.locator("#radio-place .zips").count(), 0)
        self.pg.fill("#radio-query", "xyzw")
        self.pg.press("#radio-query", "Enter")
        self.says("#radio-search", "Nenhuma rádio com «xyzw».")
        self.offline = True
        self.pg.click('[data-a="radio-search"]')
        self.says("#radio-search", R.radio_browser.NO_ANSWER)
        self.states[:] = [None]
        self.radio.states = lambda: 1 / 0
        self.pg.evaluate("window.CORRERIA_TESTE.S.radio = null; window.CORRERIA_TESTE.S.tela = ''; window.CORRERIA_TESTE.render()")
        self.go_to("radio")
        self.says("#radio-place", "As caixas não apareceram.", "Nesta tela")

    def test_the_sound_that_stops(self):
        self.ready()
        self.pg.unroute("http://som.exemplo.com/**")
        self.pg.route("http://som.exemplo.com/**", lambda r: r.abort())
        self.row("search", "Farol do Sul FM").locator('[data-a="radio-play"]').click()
        self.says("#radio-place", "Farol do Sul FM", "Essa rádio parou de responder.")
        self.pg.unroute("http://som.exemplo.com/**")
        self.with_sound(self.pg)
        self.pg.click('#radio-place [aria-label="Tocar Farol do Sul FM de novo"]')
        self.says("#radio-place", "Nesta tela · volume")
        self.pg.click('#radio-place [aria-label="Parar: Nesta tela"]')

    def test_a_station_only_for_the_box(self):
        self.swap(self.radio, "check", lambda station: False)
        self.ready()
        self.row("search", "Rádio Farol").locator('[data-a="radio-play"]').click()
        self.says("#radio-place", "O navegador não abre essa rádio nesta página. Ela toca nas caixas de som.")
        self.pg.click('#radio-place [aria-label="Fechar: Nesta tela"]')
        self.assertEqual(self.pg.locator("#radio-place .zips").count(), 0)

    def test_an_http_station_on_an_https_page(self):
        """Pelo endereço https da casa, o navegador recusa o som em http: a tela diz isso, e o CorrerIA não repassa a transmissão."""
        home = "https://casa.exemplo.com/"
        S.save_config({"radio_on": True})

        def before(pg):
            pg.route(home + "**", lambda r: r.fulfill(response=r.fetch(url=self.url + r.request.url[len(home):])))
            pg.route("https://som.exemplo.com/**", lambda r: r.abort())
        self.open_(waits=None, before=before)
        self.pg.goto(home)
        self.pg.wait_for_selector("#ch-txt")
        self.go_to("radio")
        self.pg.fill("#radio-query", "farol")
        self.pg.click('[data-a="radio-search"]')
        self.row("search", "Rádio Farol").locator('[data-a="radio-play"]').click()
        self.says("#radio-place", "O navegador não abre essa rádio nesta página. Ela toca nas caixas de som.")
        self.pg.click(f'[data-a="radio-place"][data-v="{R.KITCHEN}"]')
        self.row("search", "Rádio Farol").locator('[data-a="radio-play"]').click()
        self.notice("Tocando em Caixa da cozinha")

    def test_the_page_opened_before_the_switch(self):
        """A página que abriu com a rádio desligada não deixa tocar nada de fora: ela pede para recarregar."""
        self.open(on=False, bypass_csp=False)
        S.save_config({"radio_on": True})
        self.pg.evaluate("window.CORRERIA_TESTE.carregar()")
        self.go_to("radio")
        self.pg.fill("#radio-query", "farol")
        self.pg.click('[data-a="radio-search"]')
        self.row("search", "Rádio Farol").locator('[data-a="radio-play"]').click()
        self.row("place", "Rádio Farol").locator("text=Recarregue a página para a rádio tocar aqui.").wait_for()


class FullScreen_value(House, FullScreen):
    """Na Tela cheia: o botão, um som de cada vez e o que a IA pede."""

    def setUp(self):
        super().setUp()
        self.house()
        S.save_config({"radio_on": True})

    def enter_own(self):
        self.enter(lambda e: e.update(radio={"on": True, "site": "x"}, youtube={"ligado": True, "chave": ""}), self.with_sound)

    def test_the_button_and_one_sound_at_a_time(self):
        self.enter_own()
        self.says(painel="radio")
        self.pg.wait_for_selector("#radio-place")
        self.pg.fill("#radio-query", "farol")
        self.pg.press("#radio-query", "Enter")
        self.pg.locator("#radio-search li", has_text="Rádio Farol").locator('[data-a="radio-play"]').click()
        self.pg.wait_for_selector("#radio-place .zips")
        self.says(painel="radio")
        self.pg.wait_for_selector("body.collapsed", state="attached")
        self.assertTrue(self.pg.evaluate("navigator.mediaSession.metadata.title === 'Rádio Farol'"), "recolhida, a rádio continua")
        self.says(painel="youtube")
        self.pg.wait_for_function("() => navigator.mediaSession.playbackState === 'none'")
        self.says(painel="radio")
        self.pg.wait_for_selector("#radio-place")
        self.assertEqual(self.pg.locator("#radio-place .zips").count(), 0, "o YouTube calou a rádio")

    def test_the_ai_plays_here(self):
        self.enter_own()
        self.when(self.radio.is_screen_open)
        station = R.radio_browser.station(raw(2, "Farol do Sul FM"))
        self.radio.ask_screen(station=station, browser=True, volume=20)
        self.pg.wait_for_selector("#radio-place .zips", timeout=12000)
        self.pg.wait_for_function("() => document.querySelector('#radio-place').innerText.includes('Farol do Sul FM') && document.querySelector('#radio-place').innerText.includes('volume 20%')")
        self.radio.ask_screen(stop=True)
        self.pg.wait_for_selector("#radio-place .zips", state="detached", timeout=12000)


for _c in (RadioScreen, FullScreen_value):  # só o preparo delas; os testes rodam lá
    for _n in [n for n in dir(_c.__mro__[2]) if n.startswith("test_")]:
        setattr(_c, _n, None)
del Services, FullScreen

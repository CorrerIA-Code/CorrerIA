"""O Spotify na tela: o cartão da Tela cheia (a música, os botões, as listas, Onde tocar, a barra de baixo), o som desta tela com um tocador de
mentira no lugar do Web Playback SDK, e o cartão das Configurações. Músicas, contas e aparelhos inventados (Ana, Beto)."""
import json
import os
import re
import unittest

from tests import test_screen as T
from tests.fake_spotify import CLIENT
from tests.test_screen_cov_full_screen import FullScreen

S = T.S
LINK = "https://open.spotify.com/"
COVER = "https://i.scdn.co/image/"
TRACK = {"uri": "spotify:track:musicaInv00001", "kind": "track", "name": "Café na Janela", "by": [{"name": "Banda do Quintal", "link": LINK + "artist/a1"}, {"name": "Dona Inventada", "link": ""}],
         "cover": COVER + "varanda", "link": LINK + "track/musicaInv00001", "duration": 200000, "context": "spotify:album:albumInv000001"}
EPISODE = {**TRACK, "uri": "spotify:episode:episodioInv001", "kind": "episode", "name": "Conversa de domingo", "by": [{"name": "Podcast do Beto", "link": ""}], "duration": 1800000}
PLAYLIST = {"uri": "spotify:playlist:playlistInv001", "kind": "playlist", "name": "Faxina de sábado", "by": [{"name": "Ana", "link": ""}], "cover": COVER + "faxina", "link": LINK + "playlist/p1", "duration": 0, "context": ""}
NAMELESS = {"uri": "spotify:playlist:playlistInv002", "kind": "playlist", "name": "", "by": [], "cover": "", "link": "", "duration": 0, "context": ""}
TV = {"id": "tv0000000001", "name": "TV da sala", "kind": "tv", "active": True, "volume": 40}
SPEAKER = {"id": "caixa0000001", "name": "Caixa da cozinha", "kind": "speaker", "active": False, "volume": 55}
FREE = {"next": False, "previous": False, "seek": False}
IDLE = {"playing": False, "progress": 0, "track": None, "device": None, "blocked": FREE}
PLAYING = {"playing": True, "progress": 65000, "track": TRACK, "device": TV, "blocked": {**FREE, "previous": True}}
ACCOUNT = {"client": "", "linked": False, "expired": False, "house": False, "house_name": "", "playing_name": "Ana", "loopback": "http://127.0.0.1:8099/spotify", "https": ""}
# o tocador do Spotify, de mentira: guarda o que mandaram (window.__sdk) e deixa o teste dizer o que aconteceu
SDK = """window.__sdk = { calls: [], on: {} };
window.Spotify = { Player: class { constructor(o) { __sdk.options = o; __sdk.player = this; }
  addListener(n, f) { __sdk.on[n] = f; } connect() { __sdk.calls.push(['connect']); __sdk.options.getOAuthToken(t => __sdk.calls.push(['token', t])); return Promise.resolve(true); }
  disconnect() { __sdk.calls.push(['disconnect']); } } };
for (const n of ['activateElement', 'togglePlay', 'pause', 'nextTrack', 'previousTrack', 'seek', 'setVolume']) Spotify.Player.prototype[n] = function (...a) { __sdk.calls.push([n, ...a]); return Promise.resolve(); };
window.onSpotifyWebPlaybackSDKReady();"""
SDK_STATE = {"paused": False, "position": 1000, "duration": 200000, "disallows": {"skipping_prev": True}, "track_window": {"current_track": {
    "uri": TRACK["uri"], "type": "track", "name": "Café na Janela", "artists": [{"name": "Banda do Quintal", "uri": "spotify:artist:a1"}],
    "album": {"images": [{"url": COVER + "g", "width": 640}, {"url": COVER + "m", "width": 300}, {"url": COVER + "p", "width": 64}]}}}}
SQUARE = '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300"><rect width="300" height="300" fill="#2b6777"/><circle cx="150" cy="150" r="90" fill="#f2b84b"/></svg>'
SHOTS = os.environ.get("SPOTIFY_SHOTS")


class Card(FullScreen):
    def open_screen(self, playback=None, sdk=SDK, policy=True, eme=True, secure=True, more=None, state=None):
        """A Tela cheia com o cartão aberto. playback: o que toca (ou um erro: {codigo, erro}); sdk None: o tocador não carrega; policy False: a página
        abriu antes de o Spotify ser ligado."""
        self.playback, self.posts, self.reads = playback or IDLE, [], []
        self.answers = {"account": ACCOUNT, "playlists": {"items": [PLAYLIST, NAMELESS], "more": LINK + "collection/playlists"}, "devices": {"devices": [TV, SPEAKER]},
                        "search": {"groups": [{"kind": "track", "items": [TRACK]}, {"kind": "playlist", "items": [PLAYLIST]}], "more": LINK + "search/cafe"}, "token": {"token": "acesso-curto"}, **(more or {})}
        S.save_config({"spotify_on": policy})
        self.addCleanup(S.save_config, {"spotify_on": False})

        def route(r):
            name = r.request.url.split("/api/spotify/")[1].split("?")[0]
            post = r.request.method == "POST"
            (self.posts if post else self.reads).append([name, r.request.post_data_json] if post else r.request.url.split("/api/spotify/")[1])
            answer = self.playback if name == "playback" else self.answers.get(name, {"ok": True})
            r.fulfill(status=400 if "erro" in answer else 200, json=answer)

        def before(pg):
            pg.route("**/api/spotify/**", route)
            pg.route("https://sdk.scdn.co/**", lambda r: r.fulfill(body=sdk, content_type="text/javascript") if sdk else r.abort())
            pg.route("https://i.scdn.co/**", lambda r: r.fulfill(body=SQUARE, content_type="image/svg+xml"))
            if not eme:
                pg.add_init_script("Object.defineProperty(Navigator.prototype, 'requestMediaKeySystemAccess', { value: undefined });")
            if not secure:
                pg.add_init_script("Object.defineProperty(window, 'isSecureContext', { value: false });")
        self.enter(lambda e: (e.update(spotify={"on": True}, youtube={"ligado": True, "chave": ""}), state(e) if state else None), before)
        self.says(painel="spotify")
        self.pg.wait_for_selector("spotify-card")

    with_policy = False  # os outros testes abrem a página sem a CSP (o tests/test_screen.py diz por quê)

    def open_(self, *a, **kw):
        super().open_(*a, **({"bypass_csp": False} if self.with_policy else {}), **kw)

    def shot(self, name):
        if SHOTS:
            self.pg.wait_for_timeout(300)
            self.pg.screenshot(path=os.path.join(SHOTS, name + ".png"))

    def sdk(self, event, data=None):
        self.pg.evaluate("([n, d]) => __sdk.on[n](d)", [event, data])

    def ready(self):
        self.pg.wait_for_function("() => window.__sdk && __sdk.on.ready")
        self.sdk("ready", {"device_id": "esta-tela-0001"})

    def calls(self):
        return self.pg.evaluate("__sdk.calls.map(c => c[0])")

    def click(self, label):
        self.pg.locator(f'spotify-card [aria-label="{label}"]').locator("visible=true").click()

    def posted(self, *expected):
        self.when(lambda: [p[0] for p in self.posts if p[0] != "token"] == [e[0] for e in expected], 5)
        self.assertEqual([p for p in self.posts if p[0] != "token"], [list(e) for e in expected])
        self.posts.clear()


class Elsewhere(Card):
    """A música sai de outro aparelho: a TV, a caixa ou o celular."""

    def test_the_song_and_the_buttons(self):
        self.open_screen(PLAYING)
        self.ready()
        self.sees(".spotify-now", "Café na Janela", "Banda do Quintal, Dona Inventada", "Tocando em TV da sala", "1:05", "3:20", "Abrir no Spotify")
        self.sees(".spotify-owner", "Conta de Ana")
        self.sees(".spotify-list", "Playlists", "Faxina de sábado", "Ver mais no Spotify")
        self.shot("card")
        links = self.pg.evaluate("[...document.querySelectorAll('spotify-card a')].map(a => a.href)")
        self.assertTrue(all(x.startswith(LINK) for x in links), links)
        self.assertTrue(self.pg.is_disabled('spotify-card [aria-label="Anterior"]'), "o que o Spotify não deixa fica apagado")
        mark = self.pg.evaluate("document.querySelector('.spotify-mark').getBoundingClientRect().width")
        self.assertGreaterEqual(mark, 21, "a marca tem um tamanho mínimo")
        self.assertEqual(self.pg.evaluate("getComputedStyle(document.querySelector('.spotify-cover')).objectFit"), "contain", "a capa nunca é cortada")
        self.click("Próxima")
        self.posted(("next", {}))
        self.click("Pausar")
        self.posted(("pause", {}))
        self.playback = {**PLAYING, "playing": False}
        self.click("Tocar")
        self.posted(("play", {"device": TV["id"]}))
        self.pg.evaluate("(() => { const v = document.querySelector('.spotify-volume input'); v.value = 70; v.dispatchEvent(new Event('input')); v.value = 72; v.dispatchEvent(new Event('input')); })()")
        self.posted(("volume", {"value": 72}))
        self.pg.click("spotify-card .spotify-item >> nth=0")
        self.posted(("play", {"uri": PLAYLIST["uri"], "context": "", "device": TV["id"]}))

    def test_the_time_walks_alone(self):
        self.open_screen({**PLAYING, "progress": 60000})
        self.pg.wait_for_function("() => { const [a] = document.querySelectorAll('.spotify-time span'); return a.textContent >= '1:01'; }")
        self.assertEqual(self.pg.evaluate("document.querySelector('.spotify-time input, .spotify-time [role=slider]')"), None, "o tempo só informa")

    def test_a_paint_keeps_what_the_person_is_doing(self):
        """O cartão se redesenha a cada segundo de música: a busca, o cursor e o volume que a pessoa segura ficam; o aviso repetido é lido outra vez."""
        self.open_screen(PLAYING)
        self.sees(".spotify-list", "Faxina de sábado")
        self.pg.click("#spotify-query")
        self.pg.keyboard.type("café")
        r = self.pg.evaluate("""() => { const card = document.querySelector('spotify-card'), field = document.activeElement, row = card.querySelector('.spotify-items li'), cover = card.querySelector('.spotify-cover');
            field.setSelectionRange(1, 2); card.paint();
            return [field === document.activeElement, field.value, field.selectionStart, field.selectionEnd, row === card.querySelector('.spotify-items li'), cover === card.querySelector('.spotify-cover')]; }""")
        self.assertEqual(r, [True, "café", 1, 2, True, True])
        r = self.pg.evaluate("""now => { const card = document.querySelector('spotify-card'), slider = card.querySelector('.spotify-volume input'); slider.focus(); slider.value = 70; card.receive(now);
            const held = slider.value; slider.blur(); card.receive(now); return [held, slider.value]; }""", PLAYING)
        self.assertEqual(r, ["70", "40"], "o volume de fora só entra quando a pessoa solta")
        r = self.pg.evaluate("""() => { const card = document.querySelector('spotify-card'), text = () => card.querySelector('.spotify-note p'); card.say('Procurando…'); const first = text(); card.paint();
            const same = first === text(); card.say('Procurando…'); return [same, first === text(), text().textContent]; }""")
        self.assertEqual(r, [True, False, "Procurando…"])

    def test_a_podcast_walks_15_seconds(self):
        self.open_screen({**PLAYING, "track": EPISODE, "playing": False, "progress": 60000})
        self.click("Avançar 15 segundos")
        self.posted(("seek", {"value": 75000}))
        self.click("Voltar 15 segundos")
        self.posted(("seek", {"value": 45000}))

    def test_search(self):
        self.open_screen(PLAYING)
        self.pg.press("#spotify-query", "Enter")
        self.pg.fill("#spotify-query", "café")
        self.pg.press("#spotify-query", "Enter")
        self.sees(".spotify-list", "Músicas", "Café na Janela", "Playlists")
        self.shot("search")
        self.assertIn("search?q=caf%C3%A9", self.reads)
        self.pg.click('spotify-card [aria-label="Tocar Café na Janela, de Banda do Quintal, Dona Inventada"]')
        self.posted(("play", {"uri": TRACK["uri"], "context": TRACK["context"], "device": TV["id"]}))
        self.answers["search"] = {"groups": [], "more": LINK + "search/x"}
        self.pg.click("spotify-card .spotify-search .btn")
        self.sees(".spotify-list", "Nada com esse nome no Spotify.")
        self.click("Limpar")
        self.sees(".spotify-list", "Faxina de sábado")
        self.answers["search"] = {"erro": "O Spotify pediu para esperar um pouco.", "codigo": "busy", "wait": 60}
        self.pg.fill("#spotify-query", "x")
        self.pg.click("spotify-card .spotify-search .btn")
        self.sees(".spotify-note", "O Spotify pediu para esperar um pouco.")

    def test_where_to_play(self):
        self.open_screen(PLAYING)
        self.ready()
        self.pg.click(".spotify-where")
        self.sees(".spotify-list", "Onde tocar", "Nesta tela", "TV da sala", "Caixa da cozinha", "Procurar aparelhos")
        self.shot("devices")
        self.assertEqual(self.pg.inner_text("spotify-card .chip.on"), "TV da sala")
        self.playback = {**PLAYING, "device": SPEAKER}
        self.pg.click("spotify-card .chip:has-text('Caixa da cozinha')")
        self.posted(("transfer", {"device": SPEAKER["id"]}))
        self.sees(".spotify-now", "Tocando em Caixa da cozinha")
        self.pg.click(".spotify-where")
        self.pg.click("spotify-card .chip:has-text('Nesta tela')")
        self.posted(("transfer", {"device": "esta-tela-0001"}))
        self.assertIn("activateElement", self.calls(), "o navegador só solta o som num toque")
        self.pg.click(".spotify-where")
        self.pg.click(".spotify-where")
        self.sees(".spotify-list", "Faxina de sábado")

    def test_the_device_that_left(self):
        self.open_screen(PLAYING, more={"play": {"erro": "Esse aparelho saiu do ar.", "codigo": "no_device", "wait": 0}})
        self.answers["devices"] = {"devices": [SPEAKER]}
        self.pg.click("spotify-card .spotify-item >> nth=0")
        self.sees(".spotify-note", "Esse aparelho saiu do ar.")
        self.sees(".spotify-list", "Onde tocar", "Caixa da cozinha")
        self.assertNotIn("TV da sala", self.pg.inner_text("spotify-card .spotify-list"))

    def test_nothing_playing_asks_where(self):
        self.open_screen(more={"playlists": {"items": [PLAYLIST], "more": LINK}})
        self.sees(".spotify-now", "Nada tocando")
        self.shot("idle")
        self.pg.click("spotify-card .spotify-item >> nth=0")
        self.sees(".spotify-note", "Escolha onde tocar.")
        self.pg.click("spotify-card .chip:has-text('TV da sala')")
        self.posted(("play", {"uri": PLAYLIST["uri"], "context": "", "device": TV["id"]}))
        self.click("Tocar")
        self.posted(("play", {"device": TV["id"]}))

    def test_what_needs_the_settings(self):
        self.open_screen({"erro": "O acesso ao Spotify venceu. Entre de novo em Mais › Configurações › Integrações › Spotify.", "codigo": "expired", "wait": 0},
                   more={"account": {"erro": "x"}, "playlists": {"erro": "O acesso ao Spotify venceu. Entre de novo em Mais › Configurações › Integrações › Spotify.", "codigo": "expired"}})
        self.sees(".spotify-note", "Entre de novo em Mais › Configurações")
        self.shot("expired")
        self.assertFalse(self.pg.is_visible(".spotify-now"))
        self.playback = PLAYING
        self.answers.update(account=ACCOUNT, playlists={"items": [], "more": LINK})
        self.pg.click(".spotify-note .btn")
        self.sees(".spotify-now", "Café na Janela")
        self.sees(".spotify-list", "As playlists que você criar no Spotify aparecem aqui.")

    def test_a_free_account(self):
        self.open_screen(PLAYING, more={"next": {"erro": "O Spotify não deixa esta conta tocar por aqui. Resposta do Spotify: «Plano novo required».", "codigo": "free", "wait": 0}})
        self.click("Próxima")
        self.sees(".spotify-note", "«Plano novo required»")
        self.assertFalse(self.pg.is_visible(".spotify-controls"))

    def test_no_internet(self):
        self.open_screen({"erro": "O Spotify não respondeu. Tente de novo.", "codigo": "offline", "wait": 0})
        self.sees(".spotify-note", "O Spotify não respondeu. Tente de novo.")
        self.pg.unroute("**/api/spotify/**")
        self.pg.route("**/api/spotify/**", lambda r: r.abort())
        self.pg.evaluate("document.querySelector('spotify-card').refresh()")
        self.sees(".spotify-note", "Sem conexão")
        self.pg.unroute("**/api/spotify/**")
        self.pg.route("**/api/spotify/**", lambda r: r.fulfill(status=502, body="<html>"))
        self.pg.evaluate("document.querySelector('spotify-card').refresh()")
        self.sees(".spotify-note", "O CorrerIA não respondeu")
        # a volta: o aviso sai sozinho, e as playlists que faltaram vêm
        self.pg.unroute("**/api/spotify/**")
        self.pg.evaluate("document.querySelector('spotify-card').items = null")
        self.pg.route("**/api/spotify/**", lambda r: r.fulfill(json=PLAYING if r.request.url.endswith("playback") else {"items": [PLAYLIST], "more": LINK}))
        self.pg.evaluate("document.querySelector('spotify-card').refresh()")
        self.sees(".spotify-now", "Café na Janela")
        self.sees(".spotify-list", "Faxina de sábado")
        self.assertFalse(self.pg.is_visible(".spotify-note"))

    def test_only_with_the_screen_in_sight(self):
        self.open_screen(PLAYING)
        self.sees(".spotify-now", "Café na Janela")
        self.pg.evaluate("Object.defineProperty(document, 'hidden', { get: () => window.__away, configurable: true }); window.__away = true;")
        self.reads.clear()
        self.pg.evaluate("document.querySelector('spotify-card').refresh()")
        self.assertEqual(self.reads, [])
        self.pg.evaluate("window.__away = false; document.dispatchEvent(new Event('visibilitychange'))")
        self.when(lambda: self.reads == ["playback"], 5)
        self.assertEqual(self.reads, ["playback"])

    def test_names_from_outside_are_only_text(self):
        bad = "<img src=x onerror=window.__bad=1>"
        track = {**TRACK, "name": bad, "by": [{"name": bad, "link": ""}]}
        self.open_screen({**PLAYING, "track": track, "device": {**TV, "name": bad}}, more={"playlists": {"items": [{**PLAYLIST, "name": bad}], "more": LINK}, "devices": {"devices": [{**TV, "name": bad}]}})
        self.sees(".spotify-now", bad)
        self.pg.click(".spotify-where")
        self.sees(".spotify-list .chips-tempo", bad)
        self.assertIsNone(self.pg.evaluate("window.__bad || null"))


class Here(Card):
    """O som sai desta tela."""

    def test_plays_here(self):
        self.open_screen()
        self.ready()
        self.assertEqual(self.pg.evaluate("[__sdk.options.name, __sdk.options.volume, __sdk.calls[1]]"), ["CorrerIA (Tela cheia)", 0.5, ["token", "acesso-curto"]])
        self.pg.click("spotify-card .spotify-item >> nth=0")
        self.posted(("play", {"uri": PLAYLIST["uri"], "context": "", "device": "esta-tela-0001"}))
        self.sdk("player_state_changed", SDK_STATE)
        self.sees(".spotify-now", "Café na Janela", "Banda do Quintal", "Tocando em Nesta tela")
        self.assertTrue(self.pg.get_attribute(".spotify-cover", "src").endswith("/m"), "a capa do tamanho do lugar")
        self.assertEqual(self.pg.get_attribute(".spotify-name a", "href"), LINK + "track/musicaInv00001")
        for label, call in (("Pausar", "togglePlay"), ("Próxima", "nextTrack")):
            self.click(label)
            self.assertEqual(self.calls()[-1], call)
        self.sdk("player_state_changed", {**SDK_STATE, "disallows": {}})
        self.click("Anterior")
        self.assertEqual(self.calls()[-1], "previousTrack")
        self.pg.evaluate("(() => { const v = document.querySelector('.spotify-volume input'); v.value = 30; v.dispatchEvent(new Event('input')); })()")
        self.assertEqual(self.pg.evaluate("[__sdk.calls.at(-1), localStorage.getItem('correria-spotify-volume')]"), [["setVolume", 0.3], "30"])
        episode = {**SDK_STATE["track_window"]["current_track"], "type": "episode"}
        self.sdk("player_state_changed", {**SDK_STATE, "paused": True, "position": 5000, "track_window": {"current_track": episode}})
        self.click("Voltar 15 segundos")
        self.assertEqual(self.pg.evaluate("__sdk.calls.at(-1)"), ["seek", 0])
        self.sdk("player_state_changed", {**SDK_STATE, "track_window": {"current_track": {"type": "ad"}}, "disallows": None})
        self.sees(".spotify-now", "Nada tocando")
        # a música foi para outro aparelho: o servidor diz qual
        self.playback = PLAYING
        self.sdk("player_state_changed", None)
        self.sees(".spotify-now", "Tocando em TV da sala")

    def test_small_troubles(self):
        self.open_screen(PLAYING)
        self.ready()
        for event, text in (("autoplay_failed", "Toque em Tocar para o som sair desta tela."), ("playback_error", "Esta música não tocou aqui.")):
            self.sdk(event)
            self.sees(".spotify-note", text)
        self.pg.click(".spotify-where")
        self.sees(".spotify-list", "Nesta tela")
        self.sdk("not_ready", {"device_id": "x"})
        self.pg.click(".spotify-where")
        self.pg.click(".spotify-where")
        self.assertNotIn("Nesta tela", self.pg.inner_text(".spotify-list"))
        self.ready()
        self.sees(".spotify-list", "Nesta tela")

    def test_the_account_that_spotify_refuses(self):
        self.open_screen()
        self.pg.wait_for_function("() => window.__sdk && __sdk.on.ready")
        self.sdk("account_error", {"message": "Restrito a <b>outro</b> plano"})
        self.sees(".spotify-note", "O Spotify não deixa esta conta tocar por aqui. Resposta do Spotify: «Restrito a <b>outro</b> plano».")
        self.assertIn("disconnect", self.calls())

    def test_when_the_sound_cannot_come_from_here(self):
        """Sem o módulo de proteção (como pode ser no aplicativo Android), o cartão abre sozinho em Onde tocar e diz o motivo."""
        self.open_screen(eme=False)
        self.sees(".spotify-list", "Onde tocar", "Esta tela não consegue tocar músicas do Spotify.", "TV da sala")
        self.shot("no-sound")
        self.assertNotIn("Nesta tela", self.pg.inner_text(".spotify-list .chips-tempo"))
        self.pg.click("spotify-card .chip:has-text('TV da sala')")
        self.pg.click("spotify-card .spotify-item >> nth=0")
        self.posted(("play", {"uri": PLAYLIST["uri"], "context": "", "device": TV["id"]}))

    def test_opened_by_the_address_of_the_network(self):
        """Em http, o navegador não abre música protegida: o cartão manda tocar em outro aparelho, e a lista se atualiza."""
        self.open_screen(secure=False, more={"devices": {"devices": []}})
        self.sees(".spotify-list", "O som só sai desta tela pelo endereço que começa com https.")
        self.assertIsNone(self.pg.query_selector(".spotify-list .chips-tempo"))
        self.answers["devices"] = {"devices": [SPEAKER]}
        self.pg.click(".spotify-list .btn:has-text('Procurar aparelhos')")
        self.sees(".spotify-list", "Caixa da cozinha")
        self.assertIsNone(self.pg.evaluate("window.__sdk || null"), "o tocador nem é carregado")

    def test_no_sound_here_but_music_elsewhere(self):
        self.open_screen(PLAYING, eme=False)
        self.sees(".spotify-now", "Tocando em TV da sala")
        self.sees(".spotify-list", "Faxina de sábado")

    def test_the_webview_refuses(self):
        self.open_screen()
        self.pg.wait_for_function("() => window.__sdk && __sdk.on.ready")
        self.sdk("initialization_error", {"message": "Failed to initialize player"})
        self.sees(".spotify-list", "Esta tela não consegue tocar músicas do Spotify.")
        self.pg.evaluate("document.querySelector('spotify-card').soundFailed('silent')")
        self.sees(".spotify-list", "O Spotify não reconheceu esta tela.")

    def test_with_music_elsewhere_it_stays_put(self):
        self.open_screen(PLAYING, sdk=None)
        self.pg.wait_for_function("() => document.querySelector('spotify-card').noSound")
        self.sees(".spotify-list", "Faxina de sábado")
        self.pg.click(".spotify-where")
        self.sees(".spotify-list", "O tocador do Spotify não carregou nesta tela.")

    def test_a_page_from_before(self):
        """Aberta antes de o Spotify ser ligado, a página não pode carregar o tocador (a CSP vem com ela): o cartão diz para recarregar."""
        self.with_policy = True
        self.open_screen(policy=False)
        self.pg.wait_for_selector(".spotify-note:has-text('Recarregue a página para tocar aqui.') >> text=Recarregar")

    def test_the_policy_lets_the_player_in(self):
        self.with_policy = True
        self.open_screen(PLAYING)
        self.pg.wait_for_selector("spotify-card .spotify-cover")
        self.pg.click(".spotify-where")
        self.when(lambda: self.pg.evaluate("!!(window.__sdk && __sdk.on.ready)"), 5)
        self.sdk("ready", {"device_id": "esta-tela-0001"})
        self.pg.wait_for_selector("spotify-card .chip:has-text('Nesta tela')")
        self.assertGreater(self.pg.evaluate("document.querySelector('.spotify-cover').naturalWidth"), 0, "a capa passa pela CSP")

    def test_token_refused(self):
        self.open_screen(more={"token": {"erro": "O acesso ao Spotify venceu.", "codigo": "expired", "wait": 0}})
        self.sees(".spotify-note", "O acesso ao Spotify venceu.")


class Place(Card):
    """O lugar do cartão: no da Conversa, na barra de baixo, e nunca junto com o YouTube."""

    def body(self, name):
        return self.pg.evaluate("n => document.body.classList.contains(n)", name)

    def told(self):
        return self.dashboard.evaluate("(window.__conversas || []).at(-1)")

    def test_the_bar_keeps_the_music_in_sight(self):
        self.open_screen()
        self.ready()
        self.sdk("player_state_changed", SDK_STATE)
        same = self.pg.evaluate("(window.__card = document.querySelector('spotify-card'), window.CORRERIA_TESTE.render(), window.__card === document.querySelector('spotify-card'))")
        self.assertTrue(same, "o desenho do app não refaz o cartão")
        self.click("Recolher o Spotify")
        self.assertTrue(self.body("spotify-bar"))
        self.pg.wait_for_selector("spotify-card.bar .spotify-cover")
        self.shot("bar")
        for part in (".spotify-mark", ".spotify-cover", ".spotify-name", ".spotify-by"):
            self.assertTrue(self.pg.is_visible(f"spotify-card.bar {part}"), f"{part} fica à vista com a música tocando")
        heights = self.pg.evaluate("[document.querySelector('#painel').getBoundingClientRect().bottom, document.querySelector('spotify-card').getBoundingClientRect().top]")
        self.assertLessEqual(heights[0], heights[1] + 1, "a barra encolhe o painel, não cobre")
        self.assertNotIn("pause", self.calls())
        self.pg.keyboard.press("Control+Space")
        self.pg.wait_for_selector("#ch-txt")
        self.assertTrue(self.body("spotify-bar"), "a Conversa abre com a música na barra")
        self.shot("bar-chat")
        self.click("Abrir o Spotify")
        self.assertTrue(self.body("spotify-on"))
        self.click("Recolher o Spotify")
        self.pg.click(".spotify-where")
        self.sees(".spotify-list", "Onde tocar")
        self.click("Recolher o Spotify")
        self.click("Parar e fechar")
        self.assertEqual(self.pg.query_selector("spotify-card"), None)
        self.assertEqual(self.calls()[-2:], ["pause", "disconnect"], "sem a capa à vista, a música desta tela para")

    def test_a_device_that_leaves_with_the_bar(self):
        self.open_screen(PLAYING, more={"next": {"erro": "Esse aparelho saiu do ar.", "codigo": "no_device", "wait": 0}})
        self.sees(".spotify-now", "Café na Janela")
        self.click("Recolher o Spotify")
        self.click("Próxima")
        self.sees(".spotify-list", "Onde tocar", "Caixa da cozinha")
        self.assertTrue(self.body("spotify-on"), "a lista de aparelhos não cabe na barra")

    def test_without_music_it_just_closes(self):
        self.open_screen()
        self.says(painel="spotify")
        self.pg.wait_for_selector("spotify-card", state="detached")
        self.assertFalse(self.body("spotify-bar"))

    def test_one_sound_at_a_time(self):
        self.open_screen(PLAYING, state=lambda e: e.update(youtube={"ligado": True, "chave": ""}))
        self.answer("**/api/youtube", {"recentes": [], "chave": False, "chrome": {}})
        self.sees(".spotify-now", "Café na Janela")
        self.says(painel="youtube")
        self.pg.wait_for_selector("#yt-q")
        self.assertIsNone(self.pg.query_selector("spotify-card"))
        self.posted(("pause", {}))
        self.says(painel="spotify")
        self.pg.wait_for_selector("spotify-card")
        self.assertFalse(self.body("yt-on"), "abrir o Spotify fecha o vídeo")

    def test_leaving_the_full_screen(self):
        self.open_screen()
        self.ready()
        self.sdk("player_state_changed", SDK_STATE)
        self.says(painel="sair")
        self.pg.wait_for_selector("spotify-card", state="detached")
        self.assertEqual(self.calls()[-2:], ["pause", "disconnect"])

    def test_the_pinned_chat_comes_back(self):
        self.open_screen()
        self.pg.evaluate("localStorage.setItem('correria-conversa-fixa', '1')")
        self.click("Recolher o Spotify")
        self.pg.wait_for_selector("#ch-txt")

    def test_the_button_without_the_panel(self):
        """O CronologIA de antes não desenha o botão: ele fica no alto da Conversa."""
        self.open_screen()
        self.says(painel="spotify")
        self.pg.keyboard.press("Control+Space")
        self.pg.click('[data-a="spotify-toggle"]')
        self.pg.wait_for_selector("spotify-card")
        self.says(painel="pronto", blocos=9, spotify=True)
        self.pg.keyboard.press("Control+Space")
        self.pg.wait_for_selector("#ch-txt")
        self.pg.wait_for_selector('[data-a="spotify-toggle"]', state="detached")


class Settings(Card):
    """Mais › Configurações: a chave em Opções e o cartão em Integrações."""

    def settings(self, account=None, wrapper=""):
        self.account, self.posts, self.page_errors = {**ACCOUNT, **(account or {})}, [], {}

        def route(r):
            name = r.request.url.split("/api/spotify/")[1]
            if r.request.method == "POST":
                self.posts.append([name, r.request.post_data_json])
            error = self.page_errors.get(name)
            r.fulfill(status=400 if error else 200, json={"erro": error} if error else {"url": "https://accounts.spotify.com/authorize?x=1"} if name == "login" else self.account)

        def before(pg):
            self.replace("**/api/estado", lambda e: e.update(painel="/x?painel=1&conversa=1", painel_cabecalho=True, cheia=True, spotify={"on": True}, atalho="/app/a1b2_correria" if wrapper else None), pg)
            pg.route("**/api/spotify/**", route)
            if wrapper:
                pg.add_init_script(f"let own; Object.defineProperty(window, 'abaNova', {{ get: () => own, set: v => {{ own = {{ ...v, endereco: c => {json.dumps(wrapper)} + c }}; }} }});")
        self.open_(before=before)
        self.options("apps")
        self.pg.wait_for_selector("#spotify spotify-settings > *")

    def shot(self, name):
        if SHOTS:
            self.pg.wait_for_timeout(300)
            self.pg.locator("#spotify").screenshot(path=os.path.join(SHOTS, name + ".png"))

    def said(self, *texts, without=()):
        self.sees("#spotify", *texts)
        for text in without:
            self.assertNotIn(text, self.pg.inner_text("#spotify"))

    def test_the_switch(self):
        self.settings()
        self.pg.click('.abas [data-v="opcoes"]')
        now = self.pg.evaluate("window.CORRERIA_TESTE.S.e")
        sent = self.sent_items("**/api/config", lambda c: {**now, "spotify": {"on": c["spotify_on"]}})
        self.pg.click('[data-a="spotify-switch"]')
        self.saw("Spotify desligado")
        self.pg.click('[data-a="spotify-switch"]')
        self.saw("Spotify ligado. Falta entrar com a conta, em Integrações.")
        self.assertEqual(sent, [{"spotify_on": False}, {"spotify_on": True}])
        self.pg.unroute("**/api/config")
        self.fail_now("**/api/config", "Não gravei.")
        self.pg.click('[data-a="spotify-switch"]')
        self.saw("Não gravei.")

    def test_the_key_by_https(self):
        self.settings(wrapper="https://casa.exemplo/a1b2_correria")
        self.said("Create app", "Redirect URIs", "User Management", without=("endereço da rede",))
        self.shot("settings-client")
        self.assertEqual(self.pg.input_value("#spotify-return"), "https://casa.exemplo/app/a1b2_correria/spotify", "sempre o mesmo caminho, de onde quer que se abra")
        self.pg.click('#spotify [data-a="copiar"]')
        self.pg.fill("#spotify-client", CLIENT)
        self.pg.evaluate("window.CORRERIA_TESTE.render()")
        self.assertEqual(self.pg.input_value("#spotify-client"), CLIENT, "o que se escrevia fica quando a tela se redesenha")
        self.page_errors["client"] = "Esse não é o Client ID."
        self.pg.click("#spotify .btn.pri")
        self.saw("Esse não é o Client ID.")
        self.page_errors.clear()
        self.account = {**ACCOUNT, "client": "••••cdef"}
        self.pg.click("#spotify .btn.pri")
        self.said("Falta entrar com o Spotify", "aceite", "As músicas não ficam guardadas nem vão para a IA", without=("Endereço copiado",))
        self.assertEqual(self.posts[-1], ["client", {"client_id": CLIENT}])
        self.shot("settings-login")
        self.pg.route("https://accounts.spotify.com/**", lambda r: r.fulfill(body="<title>Spotify</title>", content_type="text/html"))
        self.pg.click("#spotify .btn.pri")
        self.pg.wait_for_url("https://accounts.spotify.com/**")
        self.assertEqual(self.posts[-1], ["login", {"return": "https://casa.exemplo/app/a1b2_correria/spotify"}])

    def test_opened_by_the_address_of_the_network(self):
        self.settings({"https": "https://casa.exemplo"})
        self.said("Esta tela abriu pelo endereço da rede de casa", "https://casa.exemplo", "Client ID")
        self.assertEqual(self.pg.input_value("#spotify-return"), ACCOUNT["loopback"])
        self.account = {**ACCOUNT, "client": "••••cdef", "https": ""}
        self.pg.fill("#spotify-client", CLIENT)
        self.pg.click("#spotify .btn.pri")
        self.said("Se a casa tem um endereço https", "Endereço copiado", "Concluir")
        self.shot("settings-paste")
        self.pg.context.route("https://accounts.spotify.com/**", lambda r: r.fulfill(body="<title>Spotify</title>", content_type="text/html"))
        with self.pg.expect_popup() as popup:
            self.pg.click("#spotify .btn:has-text('Entrar com o Spotify')")
        popup.value.wait_for_url("https://accounts.spotify.com/**")
        popup.value.close()
        self.page_errors["login"] = "Falta o Client ID."
        with self.pg.expect_popup() as popup:
            self.pg.click("#spotify .btn:has-text('Entrar com o Spotify')")
        self.saw("Falta o Client ID.")
        self.pg.fill("#spotify-address", "http://127.0.0.1:8099/spotify?code=a&state=b")
        self.account = {**ACCOUNT, "client": "••••cdef", "linked": True, "house": True, "house_name": "Ana"}
        self.pg.click("#spotify .btn:has-text('Concluir')")
        self.said("Conectado", "Tocar na Tela cheia da casa", "Quem usa a Tela cheia toca pela sua conta")
        self.assertEqual(self.posts[-1], ["finish", {"address": "http://127.0.0.1:8099/spotify?code=a&state=b"}])
        self.shot("settings-linked")

    def test_the_account_of_each_one(self):
        self.settings({"client": "••••cdef", "linked": True, "house_name": "Beto"})
        self.said("Hoje toca a conta de Beto. Ligue para tocar a sua.")
        self.account = {**self.account, "house": True, "house_name": "Ana"}
        self.pg.click("#spotify-house .sw")
        self.said("Quem usa a Tela cheia toca pela sua conta")
        self.account = {**ACCOUNT, "client": "••••cdef", "house_name": "Beto"}
        self.pg.click("#spotify .btn:has-text('Sair da conta')")
        self.said("Falta entrar com o Spotify", "Na Tela cheia já toca a conta de Beto")
        self.saw("Saiu do Spotify. O acesso foi apagado")
        self.account = ACCOUNT
        self.pg.click("#spotify .btn:has-text('Apagar o Client ID')")
        self.said("Create app")
        self.assertEqual([p[0] for p in self.posts], ["share", "unlink", "forget"])

    def test_who_does_not_administer(self):
        self.settings()
        house = "<!doctype html><home-assistant></home-assistant><iframe id=q src='/' style='width:390px;height:800px;border:0'></iframe><script>document.querySelector('home-assistant').hass = { user: { is_admin: false } };</script>"
        self.pg.route("**/casa", lambda r: r.fulfill(body=house, content_type="text/html"))
        self.pg.goto(self.url.rstrip("/") + "/casa")
        card = self.pg.frame_locator("#q").locator("spotify-settings")
        self.pg.frame_locator("#q").locator("#ch-txt").wait_for()
        inside = next(f for f in self.pg.frames if f.parent_frame)
        inside.evaluate("(() => { const { S, render } = window.CORRERIA_TESTE; S.tela = 'opcoes'; S.aba = 'apps'; render(); })()")
        card.locator("text=Falta o Client ID do Spotify").wait_for()
        self.assertNotIn("Create app", card.inner_text())
        self.account = {**ACCOUNT, "client": "••••cdef", "expired": True, "linked": True}
        inside.evaluate("document.querySelector('spotify-settings').load()")
        card.locator("text=O acesso ao Spotify venceu").wait_for()
        self.assertIn("Entrar com o Spotify", card.inner_text())
        self.assertNotIn("Apagar o Client ID", card.inner_text())

    def test_when_the_card_does_not_load(self):
        self.settings()
        self.page_errors["account"] = "O CorrerIA não respondeu."
        self.reload()
        self.options("apps")
        self.said("O CorrerIA não respondeu.", "Tentar de novo")
        self.page_errors.clear()
        self.pg.click("#spotify .btn")
        self.said("Create app")

    def test_back_from_the_login(self):
        """O Spotify devolve a pessoa ao endereço do app, dentro da página em volta: o código sai da barra e o cartão abre conectado."""
        self.settings({"client": "••••cdef", "linked": True, "house": True, "house_name": "Ana"}, wrapper="https://casa.exemplo/a1b2_correria")
        page = "<!doctype html><title>casa</title><iframe id=q src='/' style='width:100%;height:800px'></iframe><script>addEventListener('message', e => { if (e.data.type === 'home-assistant/subscribe-properties') q.contentWindow.postMessage({ type: 'home-assistant/properties', route: { path: '/spotify' } }, location.origin); });</script>"
        self.pg.route(re.compile(r"/app/a1b2_correria/spotify"), lambda r: r.fulfill(body=page, content_type="text/html"))
        self.pg.goto(self.url.rstrip("/") + "/app/a1b2_correria/spotify?code=abc&state=xyz")
        inside = self.pg.frame_locator("#q")
        inside.locator("#spotify .status", has_text="Conectado").wait_for()
        self.assertEqual(self.posts[-1][0], "finish")
        self.assertIn("code=abc&state=xyz", self.posts[-1][1]["address"])
        self.assertTrue(self.pg.url.endswith("/app/a1b2_correria"), "o código não fica na barra")
        self.page_errors["finish"] = "Este login não vale mais."
        self.pg.goto(self.url.rstrip("/") + "/app/a1b2_correria/spotify?code=abc&state=xyz")
        inside.locator("#toast", has_text="Este login não vale mais.").wait_for()


if __name__ == "__main__":
    unittest.main()

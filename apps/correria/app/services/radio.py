"""A rádio: as favoritas da casa, as caixas de som em que ela toca e o que a tela e a IA pedem. A lista das estações é a do Radio Browser.

O som nunca passa por aqui: quem toca é o navegador ou a caixa. Antes de tocar, o endereço, que vem de fora, é conferido (só http e https, da internet, e com
alguém respondendo), e a conexão se fecha sem ler o som."""
import http.client
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import context
import settings
from data import store, tables
from integrations import house_speakers, radio_browser
from services import config, home_alerts
from shared import internet
from shared.text import fold_keep_spaces

RadioError = radio_browser.RadioError
MAX_FAVORITES = 60
KNOWN = 300  # as estações das últimas buscas, para tocar e guardar sem perguntar de novo
VOLUME, STOP, PAUSE = 4, 4096, 1  # MediaPlayerEntityFeature
ON_AIR = ("playing", "buffering", "on", "paused")
OFF_AIR = "Essa rádio está fora do ar agora. Escolha outra."
NOT_ALLOWED = "Essa rádio não pode ser aberta: o endereço dela não é da internet."
GONE = "Essa rádio não está mais na lista. Procure de novo."
NO_HOUSE = "O Home Assistant não respondeu. Espere um pouco e tente de novo."
OFF = "Ligue a rádio em Configurações › Integrações › Rádio."
NOT_SOUND = ("text/html", "application/xhtml", "application/json")  # uma página no lugar do som; os nomes que as estações dão ao som são muitos para uma lista


def _has_address(url):
    """O nome existe na internet? Um que sumiu é uma rádio fora do ar, não um endereço proibido."""
    try:
        return bool(socket.getaddrinfo(urllib.parse.urlsplit(url).hostname, None))
    except (OSError, UnicodeError):
        return False


class Radio:
    """browser: o radio_browser.RadioBrowser. states e registry: do Home Assistant (um erro neles sobe); call(serviço, dados): manda nele."""

    def __init__(self, browser, path, states, registry, call, log, now=time.time):
        self.browser, self.path, self.states, self.registry, self.call, self.log, self.now = browser, path, states, registry, call, log, now
        self.lock, self.known, self.playing = threading.RLock(), {}, {}
        self.request, self.seen = {"n": 0}, 0  # o que a IA pediu para a Tela cheia, e quando ela perguntou pela última vez

    # ---- as favoritas da casa
    def favorites(self):
        return [s for s in store.read_json(self.path).get("favoritas") or [] if isinstance(s, dict) and radio_browser.UUID_RE.fullmatch(str(s.get("id") or ""))][:MAX_FAVORITES]

    def favorite(self, station_id, on):
        """Põe a estação nas favoritas da casa ou tira."""
        with self.lock:
            saved = [s for s in self.favorites() if s["id"] != station_id]
            if on:
                if len(saved) >= MAX_FAVORITES:
                    raise RadioError(f"As favoritas são até {MAX_FAVORITES}. Tire uma antes.")
                saved.append(self.find(station_id))
            store.write_file(self.path, {"favoritas": sorted(saved, key=lambda s: fold_keep_spaces(s["name"]))})

    # ---- achar
    def remember(self, stations):
        with self.lock:
            self.known.update((s["id"], s) for s in stations)
            while len(self.known) > KNOWN:
                self.known.pop(next(iter(self.known)))
        return stations

    def search(self, text):
        return self.remember(self.browser.search(text))

    def find(self, station_id, fresh=False):
        """A estação por este código. fresh: como está na lista agora, porque o endereço muda; sem a lista, vale o que se sabe."""
        known = next((s for s in self.favorites() if s["id"] == station_id), None) or self.known.get(station_id)
        if known and not fresh:
            return known
        try:
            found = self.browser.by_id(station_id)
        except RadioError:
            if not known:
                raise
            return known
        if not (found or known):
            raise RadioError(GONE)
        return self.remember([found])[0] if found else known

    def by_name(self, name):
        """A estação que a pessoa disse pelo nome: uma favorita com esse nome ou a mais ouvida da busca."""
        name = re.sub(r"^\s*(?:a\s+)?(?:r[aá]dio|esta[cç][aã]o)\s+(?=\S{3})", "", str(name or ""), flags=re.I)  # «a rádio Exemplo» pode estar na lista só como «Exemplo»
        said = fold_keep_spaces(name).strip()
        saved = [s for s in self.favorites() if said and (said in fold_keep_spaces(s["name"]) or fold_keep_spaces(s["name"]) in said)]
        if saved:
            return min(saved, key=lambda s: abs(len(fold_keep_spaces(s["name"])) - len(said)))
        found = self.search(name)
        if not found:
            raise RadioError(f"Não achei nenhuma rádio com «{name[:60]}».")
        return next((s for s in found if said in fold_keep_spaces(s["name"])), found[0])

    def check(self, station):
        """A estação responde agora? Abre o endereço, vê o começo da resposta e fecha. Devolve se um navegador consegue tocar."""
        try:
            with internet.open_(urllib.request.Request(station["url"], headers={"User-Agent": self.browser.agent}), timeout=10) as answer:
                kind = str(answer.headers.get("Content-Type") or "").strip().lower()
        except internet.BlockedAddress:
            raise RadioError(NOT_ALLOWED if _has_address(station["url"]) else OFF_AIR) from None
        except http.client.BadStatusLine as e:  # um servidor antigo responde «ICY 200 OK»: a caixa entende, o navegador não
            if not str(e.line).startswith("ICY 200"):
                raise RadioError(OFF_AIR) from None
            return False
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
            self.log("Rádio: uma estação não respondeu:", type(e).__name__)
            raise RadioError(OFF_AIR) from None
        if kind.startswith(NOT_SOUND):
            raise RadioError(OFF_AIR)
        return True

    # ---- as caixas
    def speakers(self):
        """[{id, name, off, volume, station}]: as caixas que tocam um endereço e a estação que está em cada uma."""
        try:
            states = self.states()
            boxes = [b for b in house_speakers.list_items(states, self.registry(), True) if b["tipo"] == "voz"]
        except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar, de qualquer jeito)
            self.log("Rádio: não vi as caixas:", type(e).__name__)
            raise RadioError(NO_HOUSE) from None
        about = {s["entity_id"]: s for s in states if isinstance(s, dict) and s.get("entity_id")}
        out = []
        for box in boxes:
            state = about.get(box["id"]) or {}
            details = state.get("attributes") or {}
            volume, features = details.get("volume_level"), details.get("supported_features") or 0
            out.append({"id": box["id"], "name": box["nome"], "off": bool(box.get("fora")), "features": features, "station": self._still(box["id"], state),
                        "volume": round(volume * 100) if isinstance(volume, (int, float)) and features & VOLUME else None})
        return out

    def _still(self, box, state):
        """A estação que pusemos nesta caixa, se ela ainda toca: outra pessoa pode ter parado ou posto outra coisa."""
        with self.lock:
            station, since = self.playing.get(box, (None, 0))
            if not station:
                return None
            now_playing = (state.get("attributes") or {}).get("media_content_id")
            other = now_playing and str(now_playing).startswith("http") and str(now_playing) != station["url"]
            if self.now() - since > 20 and (state.get("state") not in ON_AIR or other):  # a caixa leva um tempo para começar
                del self.playing[box]
                return None
            return station

    def _box(self, box):
        found = next((b for b in self.speakers() if b["id"] == box), None)
        if not found:
            raise RadioError("Essa caixa não está mais na casa.")
        return found

    def _send(self, service, data):
        try:
            self.call(f"media_player/{service}", data)
        except Exception as e:  # noqa: BLE001 (a caixa não aceitou ou o Home Assistant não respondeu)
            self.log("Rádio: a caixa não aceitou:", type(e).__name__)
            raise RadioError("A caixa não respondeu. Veja se ela está ligada e tente de novo.") from None

    # ---- tocar, parar e o volume
    def play(self, station_id, box=""):
        """Sem a caixa, quem toca é a tela que pediu: ela recebe o endereço e se o navegador entende a estação."""
        station = self.find(station_id, fresh=True)
        browser = self.check(station)
        if box:
            if self._box(box)["off"]:
                raise RadioError("Essa caixa está desligada ou sem rede.")
            self._send("play_media", {"entity_id": box, "media_content_id": station["url"], "media_content_type": "music"})
            with self.lock:
                self.playing[box] = (station, self.now())
        threading.Thread(target=self.browser.count_play, args=(station["id"],), daemon=True).start()
        return {"station": station, "box": box, "browser": browser}

    def stop(self, box):
        found = self._box(box)
        features = found["features"]
        self._send("media_stop" if features & STOP else "media_pause" if features & PAUSE else "turn_off", {"entity_id": box})
        with self.lock:
            self.playing.pop(box, None)

    def volume(self, box, percent):
        if not isinstance(percent, int) or isinstance(percent, bool) or not 0 <= percent <= 100:
            raise RadioError("O volume vai de 0 a 100.")
        if self._box(box)["volume"] is None:
            raise RadioError("O volume dessa caixa não muda por aqui.")
        self._send("volume_set", {"entity_id": box, "volume_level": percent / 100})

    def ask_screen(self, **what):
        """O pedido da IA para a Tela cheia: tocar uma estação ou parar."""
        with self.lock:
            self.request = {"n": self.request["n"] + 1, **what}

    def asked(self):
        """A Tela cheia pergunta isto de poucos em poucos segundos."""
        self.seen = self.now()
        return self.request

    def is_screen_open(self):
        return self.now() - self.seen < 15

    # ---- a tela
    def screen(self):
        """O que a tela Rádio mostra: as favoritas e as caixas; sem o Home Assistant responder, o porquê no lugar delas."""
        try:
            boxes, problem = self.speakers(), ""
        except RadioError as e:
            boxes, problem = [], str(e)
        return {"favorites": self.favorites(), "boxes": [{k: v for k, v in b.items() if k != "features"} for b in boxes], "problem": problem}


# ---- a casa: as caixas são as do Home Assistant; no computador de quem programa, uma de exemplo que não toca nada
EXAMPLE = [{"entity_id": "media_player.caixa_da_sala", "state": "idle", "attributes": {"friendly_name": "Caixa da sala", "supported_features": 512 | VOLUME | STOP, "volume_level": 0.4}}]


def _states():
    return home_alerts.SPEAKERS.states() if settings.TOKEN else EXAMPLE if settings.DEV else []


def _registry():
    return home_alerts.SPEAKERS.registry() if settings.TOKEN else []


def _call(service, data):
    if settings.TOKEN:
        home_alerts.SPEAKERS.call_fn(service, data)


def for_house(path):
    return Radio(radio_browser.RadioBrowser(lambda: tables.address("radio_browser"), f"CorrerIA/{settings.VERSION}", settings.log), path, _states, _registry, _call, settings.log)


# ---- as rotas /api/radio…, só com a rádio ligada
def _radio():
    if not config.load_config()["radio_on"]:
        raise RadioError(OFF)
    return context.RADIO


def page_csp(csp):
    """A CSP da página, com o som de fora só quando a rádio está ligada: o endereço de cada estação é de quem a mantém."""
    return csp.replace("media-src 'self' blob:", "media-src 'self' blob: https: http:", 1) if config.load_config()["radio_on"] else csp


def answer_get(path, query):
    if path == "/api/radio":
        return _radio().screen()
    if path == "/api/radio/search":
        return {"stations": _radio().search((query.get("q") or [""])[0])}
    if path == "/api/radio/asked":
        return _radio().asked()
    raise LookupError("Não achei.")


def answer_post(path, body):
    """Tocar devolve a estação; o resto, como a tela Rádio ficou."""
    station, box = str(body.get("id") or ""), str(body.get("box") or "")
    if path == "/api/radio/play":
        return _radio().play(station, box)
    if path == "/api/radio/stop":
        _radio().stop(box)
    elif path == "/api/radio/volume":
        _radio().volume(box, body.get("value"))
    elif path == "/api/radio/favorite":
        _radio().favorite(station, body.get("on") is True)
    else:
        raise LookupError("Não achei.")
    return context.RADIO.screen()

"""A qualidade do ar de onde fica a casa, pela Open-Meteo (sem chave; os dados são do CAMS). Para fora vai só a posição, arredondada para perto de 1 km.
https://open-meteo.com/en/docs/air-quality-api"""
import http.client
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from data import tables
from shared import api_versions

API = os.environ.get("CORRERIA_AIR_API", "")  # só para testes, no lugar do da tabela
EVERY = 3600  # os dados saem de hora em hora
RETRY = 600
KEEPS = 3 * 3600  # sem resposta, a última leitura vale até aí
MAX_BYTES = 64 * 1024
NO_PLACE = "Falta dizer onde fica a casa."
SILENT = "A Open-Meteo não respondeu. O CorrerIA tenta de novo em alguns minutos."
LIMIT = "A Open-Meteo atingiu o limite de consultas. O CorrerIA tenta de novo mais tarde."

# O US AQI, que já conta a média das últimas horas de cada poluente: (o código, a palavra, o que evitar). Até quanto vai cada faixa, menos a
# última, a tabela home-limits diz (ar_da_rua)
LEVELS = (
    ("good", "Boa", ""),
    ("moderate", "Moderada", ""),
    ("sensitive", "Ruim para quem é sensível", "Crianças, idosos e quem tem asma ou problema no coração: evitem exercício ao ar livre."),
    ("bad", "Ruim", "Evite exercício ao ar livre e deixe as janelas fechadas."),
    ("very_bad", "Muito ruim", "Fique dentro de casa, com as janelas fechadas."),
    ("terrible", "Péssima", "Não saia sem precisar e deixe as janelas fechadas."),
)
EXAMPLE = 61  # no computador, sem o Home Assistant


class AirError(Exception):
    pass


def describe(index):
    """{indice, nivel, palavra, evitar} de um número do US AQI, como a tela, a Tela cheia e a IA leem."""
    n = max(0, round(index))
    level, word, avoid = LEVELS[sum(n > top for top in tables.limits()["ar_da_rua"])]
    return {"indice": n, "nivel": level, "palavra": word, "evitar": avoid}


def text(air):
    """Numa linha, para a IA e para quem lê texto."""
    return f"{air['palavra']} (índice {air['indice']})." + (f" {air['evitar']}" if air["evitar"] else "")


def fetch(latitude, longitude, opener=urllib.request.urlopen):
    """O índice de agora neste lugar; AirError com a frase para a pessoa."""
    query = urllib.parse.urlencode({"latitude": round(latitude, 2), "longitude": round(longitude, 2), "current": "us_aqi", "timezone": "auto"})
    try:
        with opener(urllib.request.Request(f"{API or tables.address('open_meteo_air')}/{api_versions.version('open_meteo_air')}/air-quality?{query}", headers={"User-Agent": "CorrerIA"}), timeout=10) as r:
            index = json.loads(r.read(MAX_BYTES))["current"]["us_aqi"]
        return describe(float(index))
    except urllib.error.HTTPError as e:
        e.close()
        raise AirError(LIMIT if e.code == 429 else SILENT) from None
    except (http.client.HTTPException, OSError, ValueError, KeyError, TypeError):  # fora do ar, cortada no meio ou de outro formato
        raise AirError(SILENT) from None


class AirQuality:
    """A última leitura, na memória. A tela nunca espera: recebe a de antes, e a nova chega por trás."""

    def __init__(self, get_state, is_on, log, simulated=False):
        self.get_state, self.is_on, self.log, self.simulated = get_state, is_on, log, simulated  # get_state(caminho): a API do Home Assistant
        self.lock = threading.Lock()
        self.air, self.air_at, self.tried_at, self.error = None, 0.0, 0.0, ""
        self.thread = None

    def _place(self):
        try:
            a = (self.get_state("/states/zone.home") or {}).get("attributes") or {}
            return float(a["latitude"]), float(a["longitude"])
        except Exception:  # noqa: BLE001 (sem a casa no mapa, ou o Home Assistant fora do ar)
            raise AirError(NO_PLACE) from None

    def refresh(self):
        """Pergunta agora, sem repetir enquanto não for a hora."""
        with self.lock:
            now = time.time()
            if now - self.tried_at < (RETRY if self.error else EVERY):
                return
            self.tried_at = now
            try:
                self.air = describe(EXAMPLE) if self.simulated else fetch(*self._place())
                self.air_at, self.error = now, ""
            except AirError as e:
                if self.error != str(e):
                    self.log("Qualidade do ar:", e)
                self.error = str(e)

    def now(self, wait=False):
        """A leitura que vale, ou None: desligada ou sem resposta há mais de 3 horas. wait: espera a resposta (a IA)."""
        if not self.is_on():
            return None
        if wait:
            self.refresh()
        elif time.time() - self.tried_at >= (RETRY if self.error else EVERY) and not (self.thread and self.thread.is_alive()):
            self.thread = threading.Thread(target=self.refresh, daemon=True)
            self.thread.start()
        return self.air if self.air and time.time() - self.air_at < KEEPS else None

    def turned_on(self):
        """Ligou agora: pergunta na hora, para o cartão já abrir com o resultado."""
        self.tried_at = 0.0
        return self.now(wait=True)

    def card(self):
        """Para o cartão das Integrações."""
        on = self.is_on()
        return {"on": on, "agora": self.now(), "erro": self.error if on else ""}

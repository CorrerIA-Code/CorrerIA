"""O produto de um código de barras nas quatro bases abertas: Open Food, Beauty, Pet Food e Products Facts. É um pedido só: com product_type=all, o Open Food
Facts responde ou manda para a base que tem o código, e o product_type diz qual foi (docs/api/tutorials/scanning-cosmetics-pet-food-and-other-products.md,
no openfoodfacts-server). Só o código sai. A base publica 15 leituras por minuto para cada casa, e quem passa pode ser bloqueado: cada app diz a parte dele.
As três que não são de comida são experimentais: delas valem o nome, a marca, a quantidade, a categoria e a foto, nunca os ingredientes."""
import http.client
import json
import threading
import time
import urllib.error
import urllib.request

API = "https://world.openfoodfacts.org"
VERSION = "v3.6"  # presa: a v2 está marcada como antiga
BASES = {"food": "Open Food Facts", "beauty": "Open Beauty Facts", "product": "Open Products Facts", "petfood": "Open Pet Food Facts"}
WINDOW = 60
MAX_BYTES = 500_000


class NoAnswer(Exception):
    """Ninguém disse se o código existe: a base não respondeu, ou o minuto acabou. Não é «não está lá»."""


def base_name(product):
    return BASES.get(str(product.get("product_type") or "food"), BASES["food"])


class OpenFacts:
    def __init__(self, app, per_minute, clock=time.monotonic):
        self.app, self.per_minute, self.clock = app, per_minute, clock
        self.lock, self.asked = threading.Lock(), []

    def _forget_old(self):
        now = self.clock()
        self.asked = [t for t in self.asked if now - t < WINDOW]
        return now

    def room(self):
        """Quantas leituras ainda cabem neste minuto."""
        with self.lock:
            self._forget_old()
            return max(0, self.per_minute - len(self.asked))

    def _take(self):
        with self.lock:
            now = self._forget_old()
            if len(self.asked) >= self.per_minute:
                raise NoAnswer("o minuto acabou")
            self.asked.append(now)

    def read(self, code, fields, api=API, opener=None, timeout=8):
        """O produto só com os campos pedidos, ou {} quando nenhuma das quatro tem o código. NoAnswer sem resposta."""
        self._take()
        req = urllib.request.Request(f"{api.rstrip('/')}/api/{VERSION}/product/{code}?product_type=all&fields=product_type,{fields}",
                                     headers={"User-Agent": f"{self.app}/1.0 (+https://github.com/CorrerIA-Code/CorrerIA)", "Accept": "application/json"})
        try:
            with (opener or urllib.request.urlopen)(req, timeout=timeout) as r:
                answer = json.loads(r.read(MAX_BYTES).decode("utf-8", "replace") or "{}")
        except urllib.error.HTTPError as e:
            e.close()
            if e.code == 404:  # o código que não existe
                return {}
            raise NoAnswer(f"erro {e.code}") from None
        except (OSError, ValueError, http.client.HTTPException) as e:
            raise NoAnswer(type(e).__name__) from None
        product = answer.get("product") if isinstance(answer, dict) and str(answer.get("status") or "").startswith("success") else None
        return product if isinstance(product, dict) else {}

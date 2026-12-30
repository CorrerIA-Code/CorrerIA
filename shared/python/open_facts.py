"""O produto de um código de barras nas quatro bases abertas: Open Food, Beauty, Pet Food e Products Facts. É um pedido só: com product_type=all, o Open Food
Facts responde ou manda para a base que tem o código, e o product_type diz qual foi (docs/api/tutorials/scanning-cosmetics-pet-food-and-other-products.md,
no openfoodfacts-server). Só o código sai. O endereço, com a versão da API, e as leituras por minuto de cada casa vêm das tabelas; quem passa do limite pode ser bloqueado: cada
app diz a parte dele.
As três que não são de comida são experimentais: delas valem o nome, a marca, a quantidade, a categoria e a foto, nunca os ingredientes."""
import http.client
import json
import threading
import time
import urllib.error
import urllib.request

ADDRESS, DOMAIN = "open_food_facts", "openfoodfacts.org"  # o nome na service-addresses.json
SI5, SI5_DOMAIN = "si5", "si5.com.br"
LIMITS, SHARES = "service-limits", {"InventarIA": 2 / 3, "EconomIA": 1 / 3}  # os dois na mesma casa somam o limite dela
MOST_PER_MINUTE = 600
BASES = {"food": "Open Food Facts", "beauty": "Open Beauty Facts", "product": "Open Products Facts", "petfood": "Open Pet Food Facts"}
WINDOW = 60
MAX_BYTES = 500_000


class NoAnswer(Exception):
    """Ninguém disse se o código existe: a base não respondeu, ou o minuto acabou. Não é «não está lá»."""


def check_limits(data):
    """O data da service-limits, só com o que interessa aqui; levanta ValueError."""
    mine = data.get("open_facts") if isinstance(data, dict) else None
    if not isinstance(mine, dict) or type(mine.get("por_minuto")) is not int or not 3 <= mine["por_minuto"] <= MOST_PER_MINUTE:
        raise ValueError("o limite das bases de código de barras")


def base_name(product):
    return BASES.get(str(product.get("product_type") or "food"), BASES["food"])


class OpenFacts:
    """address: de onde sai o endereço de agora; limit: as leituras por minuto da casa. Os dois são perguntados na hora: a tabela nova vale sem reiniciar."""

    def __init__(self, app, address, limit, share=None, clock=time.monotonic):
        self.app, self.address, self.limit, self.share, self.clock = app, address, limit, SHARES[app] if share is None else share, clock
        self.lock, self.asked = threading.Lock(), []

    @property
    def per_minute(self):
        return max(1, int(self.limit() * self.share + 1e-9))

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

    def read(self, code, fields, opener=None, timeout=8):
        """O produto só com os campos pedidos, ou {} quando nenhuma das quatro tem o código. NoAnswer sem resposta."""
        self._take()
        req = urllib.request.Request(f"{self.address().rstrip('/')}/product/{code}?product_type=all&fields=product_type,{fields}",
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

"""Os limites grátis do Google e dos outros serviços com chave que não dizem o deles na resposta, o TomTom e a OMDb (shared/tables/google-limits.json): quanto cada um dá,
até onde o módulo vai sozinho e o que a pessoa escolheu no lugar.

Onde o que passa custa dinheiro (Maps, Vision e TomTom), o módulo para antes do fim: outro programa pode usar a mesma chave. No YouTube, no Books e na OMDb não há
cobrança: o serviço só para de responder."""
import datetime
import math
import re
import time

from shared import live_tables
from shared.house_numbers import Number

TABLE, TITLE = "google-limits", "Limites do Google"
CHARGED = {"lojas_perto", "lojas_texto", "lugares", "rotas", "distancias", "fotos", "tomtom_lugares", "tomtom_rotas"}
# quanto do grátis o módulo usa sozinho, onde passar dele custa dinheiro: a casa que não usa a chave em outro programa pode ir até o fim
NUMBERS = {"google_pct": Number(90, 10, 100, "Quanto usar do que o Google e o TomTom dão de graça, antes de parar", ("%", "%"))}
_now = {"percent": lambda: NUMBERS["google_pct"].start}
SERVICES = CHARGED | {"videos", "livros", "omdb"}
MAX_CAP, MAX_OWN = 10_000_000, 1_000_000
TOO_FAR = "O limite vai de 1 a 1.000.000."
FIRST_CHECK, CHECK_EVERY = 60, 3600  # em segundos; quem sabe se já passou um dia é o LiveTables
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
SOURCE = re.compile(r"https://(?:(?:developers|cloud|console\.cloud)\.google\.com|docs\.tomtom\.com|www\.omdbapi\.com)/[\w./-]{1,200}")


def check_table(data):
    """Confere a tabela inteira ({"servicos": {nome: {gratis, periodo, sku, lido, fonte}}}); levanta ValueError no primeiro erro."""
    services = data.get("servicos") if isinstance(data, dict) else None
    if not isinstance(services, dict) or not SERVICES <= set(services):
        raise ValueError("limites do Google: falta um serviço")
    for name in SERVICES:
        row = services[name]
        if not isinstance(row, dict) or type(row.get("gratis")) is not int or not 0 < row["gratis"] <= MAX_CAP or row.get("periodo") not in ("dia", "mes"):
            raise ValueError(f"limites do Google: {name}")
        if not isinstance(row.get("fonte"), str) or not SOURCE.fullmatch(row["fonte"]) or not isinstance(row.get("lido"), str):
            raise ValueError(f"limites do Google: a fonte de {name}")
        if row["lido"]:  # vazio: o Google não publica o número
            if not DAY.fullmatch(row["lido"]):
                raise ValueError(f"limites do Google: a data de {name}")
            datetime.date.fromisoformat(row["lido"])


def own_limit(value):
    """O limite que a pessoa escreveu, ou None (vazio ou fora do formato: vale o da tabela)."""
    return value if type(value) is int and 0 < value <= MAX_OWN else None


def free_cap(data, *services):
    """O que o serviço dá de graça; de mais de um serviço contado junto, o menor."""
    return min(data["servicos"][s]["gratis"] for s in services)


def use_percent(read):
    """Quem lê o google_pct da casa: cada módulo guarda as Configurações dele."""
    _now["percent"] = read


def default_limit(data, *services):
    """Até onde o módulo vai sozinho."""
    percent = _now["percent"]()
    return min(math.floor(data["servicos"][s]["gratis"] * (percent if s in CHARGED else 100) / 100) for s in services)


def limit_of(data, own, *services):
    return own_limit(own) or default_limit(data, *services)


def quota(data, used, own, *services):
    """O que a tela mostra: {usadas, limite, restam, padrao (o limite sem o da pessoa), gratis, proprio?}."""
    limit = limit_of(data, own, *services)
    return {"usadas": used, "limite": limit, "restam": max(0, limit - used), "padrao": default_limit(data, *services), "gratis": free_cap(data, *services),
            **({"proprio": own} if own_limit(own) else {})}


def free_caps(data, *services):
    return [data["servicos"][s]["gratis"] for s in services]


def row_for_screen(table, *services, title=TITLE):
    """A linha do cartão Tabelas: {nome, conferida ("": o serviço não publica), fonte}."""
    rows = [table["data"]["servicos"][s] for s in services]
    return {"nome": title, "conferida": min(row["lido"] for row in rows), "fonte": rows[0]["fonte"]}


class OnlyTable:
    """As tabelas de um módulo com um limite do Google no cartão Tabelas de Configurações › Dados. services: os que ele usa; more: {nome para a pessoa: os serviços} de outra
    empresa, numa linha à parte; others: as que ele busca junto; titles: o nome, para a pessoa, das outras que também aparecem no cartão; uses: quem guarda cada uma para usar."""

    def __init__(self, bundled, saved, log, *services, more=None, others=None, titles=None, uses=None):
        self.services, self.log, self.titles, self.uses = services, log, titles or {}, uses or {}
        self.rows = {TITLE: services, **(more or {})}
        self.tables = live_tables.LiveTables({TABLE: check_table, **(others or {})}, bundled, saved, log, changed=lambda name: self.uses[name](self.tables.data(name)) if name in self.uses else None)
        for name, use in self.uses.items():
            use(self.tables.data(name))

    def quota(self, used, own, *services):
        return quota(self.tables.data(TABLE), used, own, *(services or self.services))

    def for_screen(self):
        return [*self.tables.list(self.titles), *(row_for_screen(self.tables.table(TABLE), *services, title=title) for title, services in self.rows.items())]

    def refresh_now(self):
        """O Atualizar agora: {changed: os nomes do que mudou, failed: quantas não vieram, tables}."""
        before = {title: free_caps(self.tables.data(TABLE), *services) for title, services in self.rows.items()}  # uma leitura nova com o mesmo número não é tabela nova
        done = self.tables.refresh(force=True)
        changed = [self.titles[name] for name in done["changed"] if name in self.titles] + [title for title, services in self.rows.items() if free_caps(self.tables.data(TABLE), *services) != before[title]]
        return {"changed": changed, "failed": len(done["failed"]), "tables": self.for_screen()}

    def loop(self):
        time.sleep(FIRST_CHECK)
        while True:
            try:
                self.tables.refresh()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                self.log(f"as tabelas: {type(e).__name__}: {e}")
            time.sleep(CHECK_EVERY)

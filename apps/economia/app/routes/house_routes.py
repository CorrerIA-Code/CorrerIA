"""O que a tela lê por um endereço só: cada rota e a função que responde, com o que veio no endereço e quem pede."""
from data import config, files as data_files
from integrations import house_expenses
from routes import purchase_routes
from services import dog_food, generics, keeping, person_view, season, swaps, tastes
import settings


def swaps_read(query, who):
    """O Onde dá para economizar."""
    cfg = config.load_config()
    return person_view.without_names(swaps.best_swaps(cfg, tastes.without_disliked(data_files.read_json(settings.OFFERS, {}) or {}, cfg)), person_view.secrets_for(cfg, who))


def care_read(query, who):
    """As tabelas com que a tela diz o que é da época no estado da casa, quanto dura o que estraga e quanto come um cachorro."""
    return {"epoca": season.season_for_screen(generics.home_state_code(config.load_config())), "validade": {k: keeping.KEEPING[k] for k in ("tipos", "outro", "nunca")}, "racao": dict(dog_food.DOGS)}


def expense_read(_query, _who):
    """A opção A compra vira gasto: as categorias do GerencIA e a de cada tipo de loja."""
    return house_expenses.expense_option()


READS = {"/api/gasto": expense_read, "/api/cuidados": care_read, "/api/compras": purchase_routes.purchases_read, "/api/trocas": swaps_read}

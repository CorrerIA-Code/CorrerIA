"""O que a tela lê por um endereço só: cada rota e a função que responde, com o que veio no endereço e quem pede."""
from data import config, files as data_files
from routes import purchase_routes
from services import person_view, swaps, tastes
import settings


def swaps_read(query, who):
    """O Onde dá para economizar."""
    cfg = config.load_config()
    return person_view.without_names(swaps.best_swaps(cfg, tastes.without_disliked(data_files.read_json(settings.OFFERS, {}) or {}, cfg)), person_view.secrets_for(cfg, who))


READS = {"/api/compras": purchase_routes.purchases_read, "/api/trocas": swaps_read}

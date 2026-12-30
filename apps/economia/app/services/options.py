"""O que está ligado nas opções, e a cor do app."""

from services import charts_economia as charts
from data import config, journal
from shared.card_order import chart_cards, order_to_store
import state

AI_DISABLED = "A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações › Usar IA."
DEFAULT_OPTIONS = {"itens_sem_preco": True, "encartes_auto": True, "lojas_diretas": True, "folhetos": True, "backup_auto": True}


def is_ai_enabled(cfg=None):
    return (cfg if cfg is not None else config.load_config()).get("usar_ia") is not False


def option(name, cfg=None):
    v = ((cfg if cfg is not None else config.load_config()).get("opcoes") or {}).get(name)
    return DEFAULT_OPTIONS.get(name, True) if v is None else v is True


def enabled_sensors(cfg=None):
    return (cfg if cfg is not None else config.load_config()).get("sensores") is True


APP_COLORS = ("vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite")
STALE_COLORS = {"amarelo": "ouro", "roxo": "lilas", "magenta": "rosa", "cinza": "grafite"}


def write_color(color, day_color):
    """A cor do app, da casa toda: só cor e cor_dia, sem mexer no resto da configuração. Devolve a revisão nova."""
    color = STALE_COLORS.get(color, color)
    with state.cfg_lock:
        cfg = config.load_config()
        if color in APP_COLORS:
            cfg["cor"] = color
        elif color is None:
            cfg.pop("cor", None)
        if isinstance(day_color, bool):
            cfg["cor_dia"] = day_color
        return config.write_config(cfg)["rev"]


def write_card_order(datum):
    """A Ordem dos cartões dos Gráficos e a do Relatório: só o graficos_ordem, o graficos_ocultos, o relatorio_ordem e o relatorio_ocultos
    (listas de até 50; senão, ValueError), limpos pelo graficos.py: só os cartões que existem, e a ordem de fábrica fica vazia. Vão
    também para o diário, para a página que gravar com a revisão anterior não perder."""
    new_item = {}
    for screen, all_items in charts.CARDS.items():
        for k, clean in ((f"{screen}_ordem", order_to_store), (f"{screen}_ocultos", chart_cards)):
            if k not in datum:
                continue
            if not isinstance(datum[k], list) or len(datum[k]) > 50:
                raise ValueError(k)
            new_item[k] = clean(datum[k], all_items)
    if not new_item:
        raise ValueError("nada")
    with state.cfg_lock:
        cfg = config.load_config()
        cfg.update(new_item)
        rev = config.write_config(cfg)["rev"]
        journal._in_journal([{"tipo": "cfg", "chave": k, "valor": v} for k, v in new_item.items()], rev)
    return rev, new_item

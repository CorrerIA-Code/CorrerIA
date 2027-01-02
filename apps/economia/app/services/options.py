"""O que está ligado nas opções, e a cor do app."""

from services import charts_economia as charts
from data import config
from helpers import money
from shared.card_order import chart_cards, order_to_store
import state

AI_DISABLED = "A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações › Usar IA."
DEFAULT_OPTIONS = {"itens_sem_preco": True, "encartes_auto": True, "lojas_diretas": True, "folhetos": True, "backup_auto": True}


def is_ai_enabled(cfg=None):
    return (cfg if cfg is not None else config.load_config()).get("usar_ia") is not False


ALWAYS = {"lojas_diretas"}  # é de onde vem o preço mais certo: a chave saiu, e a loja que a casa não quer fica inativa
# quanto a IA lê em cada busca, numa pergunta só: os folhetos, os encartes do site, o que ficou sem preço e os números deles (o READING da tela)
_READS = {"folhetos": True, "encartes_auto": True, "itens_sem_preco": True}
READING = {"nada": {"folhetos": False, "encartes_auto": False, "itens_sem_preco": False},
           "pouco": {**_READS, "itens_sem_preco": False, "folheto_paginas": 12, "folhetos_busca": 3, "encartes_busca": 2},
           "normal": {**_READS, "folheto_paginas": 12, "folhetos_busca": 3, "encartes_busca": 2},
           "tudo": {**_READS, "folheto_paginas": 0, "folhetos_busca": 0, "encartes_busca": 0}}


def reading_level(cfg=None):
    """O nível das escolhas guardadas; «seu» quando elas não são de nenhum: o que a casa pôs antes, número por número, continua valendo."""
    cfg = cfg if cfg is not None else config.load_config()
    now = {**{k: option(k, cfg) for k in _READS}, **{k: read_limit(k, cfg) for k in READ_LIMITS}}
    return next((name for name, want in READING.items() if all(now[k] == v for k, v in want.items())), "seu")


def option(name, cfg=None):
    if name in ALWAYS:
        return True
    v = ((cfg if cfg is not None else config.load_config()).get("opcoes") or {}).get(name)
    return DEFAULT_OPTIONS.get(name, True) if v is None else v is True


# quantos por vez, de início; 0 é sem limite. Cada um gasta a IA da casa, e por isso é ela quem escolhe
READ_LIMITS = {"folheto_paginas": 12, "folhetos_busca": 3, "encartes_busca": 2}


def read_limit_ok(v):
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= money.COUNT_LIMIT


def read_limit(name, cfg=None):
    """O número que a casa pôs numa opção, ou o de início."""
    v = ((cfg if cfg is not None else config.load_config()).get("opcoes") or {}).get(name)
    return v if read_limit_ok(v) else READ_LIMITS[name]


def at_most(name, cfg=None):
    """O mesmo número como limite: infinito com Sem limite."""
    return read_limit(name, cfg) or float("inf")


DROP_PCT, DROP_SPAN = 5, (1, 90)  # quanto abaixo da média um item precisa estar para avisar, de início e entre que valores


def drop_pct(cfg):
    v = (cfg.get("opcoes") or {}).get("baixou_pct")
    return v if type(v) is int and DROP_SPAN[0] <= v <= DROP_SPAN[1] else DROP_PCT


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
    return rev, new_item

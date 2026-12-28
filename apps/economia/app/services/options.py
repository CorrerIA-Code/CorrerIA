"""O que está ligado nas opções, e a cor do app."""

from services import graficos
from data import config, journal
import state

IA_DESLIGADA = "A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações › Usar IA."
OPCOES_PADRAO = {"itens_sem_preco": True, "encartes_auto": True, "lojas_diretas": True, "folhetos": True, "backup_auto": True}


def ia_ligada(cfg=None):
    return (cfg if cfg is not None else config.ler_config()).get("usar_ia") is not False


def opcao(nome, cfg=None):
    v = ((cfg if cfg is not None else config.ler_config()).get("opcoes") or {}).get(nome)
    return OPCOES_PADRAO.get(nome, True) if v is None else v is True


def sensores_ligados(cfg=None):
    return (cfg if cfg is not None else config.ler_config()).get("sensores") is True


CORES_APP = ("vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite")
CORES_VELHAS = {"amarelo": "ouro", "roxo": "lilas", "magenta": "rosa", "cinza": "grafite"}


def gravar_cor(cor, cor_dia):
    """A cor do app, da casa toda: só cor e cor_dia no config.json, sem mexer no resto. Devolve a revisão nova."""
    cor = CORES_VELHAS.get(cor, cor)
    with state._cfg_trava:
        cfg = config.ler_config()
        if cor in CORES_APP:
            cfg["cor"] = cor
        elif cor is None:
            cfg.pop("cor", None)
        if isinstance(cor_dia, bool):
            cfg["cor_dia"] = cor_dia
        return config.gravar_config(cfg)["rev"]


def gravar_ordem_cartoes(dado):
    """Mais › Gráficos › Ordem dos cartões e, 1.151.0, a do Relatório. Só o graficos_ordem, o graficos_ocultos, o relatorio_ordem e o
    relatorio_ocultos no config.json (listas de até 50; senão, ValueError), limpos pelo graficos.py: só os cartões que existem, e a ordem de
    sempre fica vazia. Vão também para o diário, para a página que gravar com a revisão de antes não perder. Devolve."""
    novo = {}
    for tela, todos in graficos.CARTOES.items():
        for k, limpa in ((f"{tela}_ordem", graficos.ordem_para_guardar), (f"{tela}_ocultos", graficos.cartoes_graficos)):
            if k not in dado:
                continue
            if not isinstance(dado[k], list) or len(dado[k]) > 50:
                raise ValueError(k)
            novo[k] = limpa(dado[k], todos)
    if not novo:
        raise ValueError("nada")
    with state._cfg_trava:
        cfg = config.ler_config()
        cfg.update(novo)
        rev = config.gravar_config(cfg)["rev"]
        journal._no_diario([{"tipo": "cfg", "chave": k, "valor": v} for k, v in novo.items()], rev)
    return rev, novo

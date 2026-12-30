"""O que cada app da casa manda para o quadro, com a memória de cada pergunta."""

import json
import threading
import time
from datetime import datetime
from datetime import timedelta
from integrations import apps
from services import indicators
from ai import app_tools
import context
from services import config
from services import public_door
import settings
from board import catalog
from board import now
from board import screen


# O que a ferramenta agora de cada app diz, para os quadros prontos dos apps ({app: {linhas, total}}), guardado 60 s; velho, vale o de antes enquanto
# um fio busca de novo (o painel não espera os apps). O now_data (os Gráficos) também guarda aqui.
APPS_BOARD_SEC = 60
_apps_cache = {"t": 0.0, "v": None, "indo": False}
APPS_BOARD_SAMPLE = {
    "resolvia": {"linhas": [{"texto": "Trocar o filtro da água", "detalhe": "atrasada há 2 dias", "tom": "atrasado"}, {"texto": "Regar as plantas", "detalhe": "hoje"}], "total": 2},
    "gerencia": {"linhas": [{"texto": "Conta de luz", "detalhe": "R$ 182,40 · vence amanhã"}], "total": 1},
}


def _store_apps(item_list, muted_list):
    # Também o outros (sem ele, o «E mais» do Consumíveis e garantias contaria as notas e as novidades), o por_fazer, o nome e os que não
    # responderam (correria:mudos), para o Atenção agora não dizer que está tudo em dia sem eles
    _apps_cache.update(t=time.time(), v={**{a["app"]: {k: a[k] for k in ("nome", "linhas", "total", "outros", "por_fazer") if k in a} for a in item_list},
                                         **({"correria:mudos": muted_list} if muted_list else {})})


def _fetch_apps():
    muted_list = {}
    try:
        with apps.of_home():
            _store_apps(now.now_apps(None, muted_list=muted_list)[0], muted_list)
    except Exception as e:  # noqa: BLE001
        settings.log(f"Quadro: o agora dos módulos não veio ({e})")
    finally:
        _apps_cache["indo"] = False


def _only_openable(v):
    """Do que ficou guardado ({app: …, correria:mudos: {app: nome}}), só os apps que quem pede abre."""
    no = apps.outside()
    if not no or not v:
        return v
    v = {k: x for k, x in v.items() if k not in no}
    muted_list = {a: n for a, n in (v.pop("correria:mudos", None) or {}).items() if a not in no}
    return {**v, **({"correria:mudos": muted_list} if muted_list else {})}


def apps_board():
    return _only_openable(_apps_board())


def _apps_board():
    if not settings.TOKEN and settings.DEV:
        return APPS_BOARD_SAMPLE
    v = _apps_cache["v"]
    if v is not None and time.time() - _apps_cache["t"] < APPS_BOARD_SEC:
        return v
    if v is None:
        _fetch_apps()
        return _apps_cache["v"] or {}
    if not _apps_cache["indo"]:
        _apps_cache["indo"] = True
        threading.Thread(target=_fetch_apps, daemon=True).start()
    return v


# O texto das ferramentas que o Combustível (economia_combustivel) e o Saldo e mês (gerencia_resumo e gerencia_previsao_mes) leem, guardado
# EXTRAS_BOARD_SEC; velho, vale o de antes enquanto um fio busca de novo. Só quando o quadro está ligado; o app sem a ferramenta ou fora do ar fica
# sem a página.
EXTRAS_BOARD_SEC = 600
_extras_cache = {}
EXTRAS_BOARD_SAMPLE = {
    "cronologia:rotinas_esquecidas": json.dumps({"janela_dias": 120, "mais_puladas": [{"nome": "Regar as plantas", "quem": "Ana", "frequencia": "a cada 3 dias",
                                                                                       "puladas": 18, "vezes": 20, "taxa": "90%"}],
                                                 "esquecidas": [{"nome": "Limpar o filtro do ar", "frequencia": "a cada 30 dias", "atraso": "4 vezes sem fazer"}]},
                                                ensure_ascii=False),
    # os quatro novos; as datas a partir de hoje
    "gerencia:comparar_meses": ("Gastos de dezembro de 2026 (até o dia 14): R$ 1.450,00; de novembro de 2026 (até o dia 14): R$ 1.200,00, +21%.\n"
                                "Subiram (2):\n- Mercado: R$ 900,00 (antes R$ 700,00; +R$ 200,00, +29%)\n"
                                "- Farmácia: R$ 150,00 (antes R$ 90,00; +R$ 60,00, +67%)\nCaíram (1):\n- Lazer: R$ 100,00 (antes R$ 200,00; −R$ 100,00)"),
    "economia:historico_precos": ("3 itens da lista com histórico de preços; 1 abaixo da média hoje:\n"
                                  "- Arroz 5 kg: R$ 22,90 (Mercado Sol), 12% abaixo da média de 9 dias (R$ 26,00); o menor foi R$ 21,50.\n"
                                  "- Café em pó: R$ 18,00, na média de 4 dias (R$ 18,00); o menor foi R$ 17,50.\n"
                                  "- Leite integral: R$ 5,40, 8% acima da média de 6 dias (R$ 5,00); o menor foi R$ 4,80."),
    "economia:reposicao": ("Reposição (3 itens; 1 na hora de repor).\n"
                           f"- Café em pó: a cada 2 semanas; na hora de repor, desde {(datetime.now() - timedelta(days=2)):%d/%m/%Y}\n"
                           f"- Papel toalha: a cada 1 mês; volta em {(datetime.now() + timedelta(days=3)):%d/%m/%Y}\n"
                           f"- Detergente (consumível do InventarIA): a cada 30 dias; volta em {(datetime.now() + timedelta(days=20)):%d/%m/%Y}"),
    "economia:roteiro": ("Lojas acompanhadas: Mercado Sol (1,2 km); Mercado Coral (3,4 km); Mercado Lua (5 km).\n"
                         "Total da lista em cada loja física (de 12 itens; com a quantidade; o clube só onde é sócia):\n"
                         "- Mercado Sol: 12 itens, R$ 230,50\n- Mercado Coral: 12 itens, R$ 255,60\n- Mercado Lua: 9 itens, R$ 180,00 (3 sem preço nela)"),
    "cronologia:feriados": "\n".join(f"{(datetime.now() + timedelta(days=k)):%Y-%m-%d} (x): {n}" for k, n in
                                      ((4, "Feriado Exemplo"), (11, "Dia Exemplo"), (40, "Festa Exemplo"), (75, "Data Exemplo"))),
    "odisseia:novidades": ("Novidades dos jogos: conferir toda semana, às 09:00; sem aviso no celular.\n"
                           "- Jogo Exemplo (t1; conferido em 10/12/2026): 2 novidade(s), 1 nova(s) desde a última olhada.\n"
                           "  · [nova] Temporada, 12/12/2026: Temporada 5 começa. A nova temporada traz mapas. (fonte: https://example.com/a)\n"
                           "  · Atualização, 01/12/2026: Ajustes de equilíbrio (fonte: https://example.com/b)"),
    "economia:combustivel": "Preços dos postos em Cidade Exemplo pela pesquisa semanal da ANP (nem todo posto entra toda semana):\n"
                            "Gasolina: média R$ 6,190 em 12 postos (coleta de 20/11). Os mais baratos:\n- R$ 5,990: Posto Exemplo (Rua A)\n"
                            "Etanol: média R$ 4,190 em 9 postos (coleta de 20/11). Os mais baratos:\n- R$ 3,990: Posto Exemplo (Rua A)\n"
                            "Na média, o etanol custa 68% da gasolina. No carro desta casa, compensa até 70%: abasteça com etanol.",
    "memoria:cardapio": json.dumps({"blocos": [{"bloco": "Receitas", "dias": [
        {"dia": (datetime.now() + timedelta(days=k)).strftime("%Y-%m-%d"), "nome": ("Hoje", "Amanhã")[k] if k < 2 else catalog.DAYS[(datetime.now() + timedelta(days=k)).weekday()], "escolha": x}
        for k, x in enumerate(("Lasanha", "Frango com legumes", "Pizza", "", "Sopa de abóbora", "Panqueca", "Feijoada"))]}]}, ensure_ascii=False),
    "odisseia:precos": "Menor preço (IsThereAnyDeal, no Brasil):\n- Jogo Exemplo: R$ 19,90 na Loja Sol (−75%) — EM PROMOÇÃO\n"
                       f"Grátis na Epic agora: Corrida Exemplo (até {(datetime.now() + timedelta(days=3)):%d/%m})",
    "cronologia:jogos_do_time": (f"Próximos jogos do Time Azul:\n- {catalog.DAYS[(datetime.now() + timedelta(days=2)).weekday()].lower()}, {(datetime.now() + timedelta(days=2)):%d/%m/%Y}, às 16:00: "
                                 f"Time Azul x Time Verde (Brasileirão)\nÚltimos placares:\n- domingo, {(datetime.now() - timedelta(days=5)):%d/%m/%Y}, às 18:30: Time Laranja 1 x 2 Time Azul (Brasileirão)"),
    "gerencia:resumo": "Caixa: saldo de hoje R$ 3.240,50. Neste mês: entrou R$ 8.000,00, saiu R$ 4.759,50, a receber R$ 0,00, "
                       "a pagar R$ 1.200,00. Atrasado: R$ 0,00.",
    "gerencia:previsao_mes": "Previsão de gastos de novembro de 2026: R$ 6.300,00.",
    # Os quadros novos, na prévia (inventados)
    "gerencia:beneficios": "Benefícios (nome | de onde | o que é | situação):\nCrédito de streaming | Cartão Exemplo | - | sobra R$ 30,00 de R$ 50,00, até 10/12/2026\n"
                           "Sala VIP | Cartão Exemplo | - | sobram 2 de 4, até 31/12/2026",
    "gerencia:fora_do_padrao": "Fora do padrão nos gastos de novembro de 2026 (até o dia 30): 2.\nMais caro que o costume (1):\n"
                               "- Mercado: R$ 980,00 (a média de 3 meses é R$ 700,00; +R$ 280,00, +40%)\nParece repetido (1):\n- Padaria: 2 vezes de R$ 18,50 em 28/11/2026",
    "economia:cupons": "Cupons válidos:\n- Loja Exemplo: R$ 20 de desconto (código BEMVINDO20) (Acima de R$ 200) até 15/12/2026",
    "resolvia:comece_por_aqui": "Comece por aqui (escolhidas pela IA hoje às 08:10):\n- Trocar o filtro da água (Casa; id todo.casa:1): está atrasada\n"
                                "- Regar as plantas (Jardim; id todo.jardim:2): vence hoje",
    "cronologia:agenda_semana": json.dumps({"eventos": [{"titulo": "Dentista", "data": (datetime.now().date() + timedelta(days=2)).isoformat(), "inicio": "09:30"},
                                                        {"titulo": "Aniversário da Ana", "data": (datetime.now().date() + timedelta(days=4)).isoformat(), "dia_todo": True}]}),
    "odisseia:buscar_jogos": "2 títulos:\n- j1 | Jogo Exemplo (2025) · jogo · quero jogar\n- j2 | Outro Jogo (2024) · jogo · quero jogar",
    "odisseia:buscar_livros": "1 título:\n- l1 | Livro Exemplo (2023) · livro · quero ler · Autora Exemplo",
    # Próximo voo (AirLabs, na prévia; dados inventados)
    "cronologia:voos": json.dumps({
        "tem_chave": True,
        "voos": [
            {"id": "v1", "codigo": "LA3021", "data": (datetime.now() + timedelta(hours=3, minutes=20)).strftime("%Y-%m-%d"), "nota": "Ida",
             "status": {"situacao": "scheduled", "situacao_txt": "Programado", "companhia": "LA", "origem": "JOI", "destino": "GRU",
                        "partida_prev": (datetime.now() + timedelta(hours=3, minutes=20)).strftime("%Y-%m-%d %H:%M"),
                        "chegada_prev": (datetime.now() + timedelta(hours=4, minutes=35)).strftime("%Y-%m-%d %H:%M"),
                        "terminal_partida": "1", "portao_partida": "A4", "atraso_min": 0}},
            {"id": "v2", "codigo": "LA3022", "data": (datetime.now().date() + timedelta(days=6)).isoformat(), "nota": "Volta", "status": None},
        ],
    }, ensure_ascii=False),
    # Amados e odiados (InventarIA, na prévia; dados inventados)
    "inventario:pilhas": json.dumps({"aparelhos": [{"nome": "Sensor da porta", "pilha": "CR2032", "bateria": "12%", "fraca": True,
                                                   "sensores": ["sensor.sensor_porta_bateria"]}]}, ensure_ascii=False),
    "inventario:amados_e_odiados": json.dumps({
        "amados": [{"nome": "Café Torrado Exemplo", "por_que": "sabor forte"}],
        "odiados": [{"nome": "Detergente Exemplo", "por_que": "resseca as mãos"}],
        "marcas_e_produtos_amados": [{"tipo": "marca", "nome": "Marca Boa"}],
        "marcas_e_produtos_odiados": [{"tipo": "marca", "nome": "Marca Ruim"}],
    }, ensure_ascii=False),
}


def _fetch_extra(c, a, name, args):
    is_valid = EXTRAS_BOARD_SEC
    try:
        # Inteira (maximo=None): os 500 da agenda passam das 60 mil letras, e o JSON cortado no meio não se lê
        c["v"] = str(context.APPS.use(a, name, args, None, "CorrerIA", timeout=15, maximum=None) or "")
    except Exception as e:  # noqa: BLE001 (o app fora do ar, ou sem a ferramenta)
        settings.log(f"Quadro: {a['nome']} não respondeu ao {name} ({e})")
        c["v"] = c["v"] if c["v"] is not None else ""
        is_valid = MUTED_BOARD_SEC  # curto, para o quadro voltar logo que o app volte
    finally:
        c["t"], c["indo"] = time.time() - EXTRAS_BOARD_SEC + is_valid, False


# Rondas para fazer: as atrasadas que o check_rounds guarda (de hora em hora e quando uma ronda acaba; sem a IA); com as Rondas desligadas, nada
ROUNDS_BOARD_SAMPLE = [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Cozinha", "dias": 34, "prazo": 30},
                         {"ronda": "semana", "nome": "Ronda da semana", "onde": "", "dias": None, "prazo": 7}]


def rounds_board():
    if not settings.TOKEN and settings.DEV and not settings.STATE.get("rondas_atrasadas"):
        return ROUNDS_BOARD_SAMPLE
    return list(settings.STATE.get("rondas_atrasadas") or []) if config.enabled_rounds() else None


# Chama a ferramenta `cotas` de cada app conectado que a publica, guardado EXTRAS_BOARD_SEC
_quotas_cache = {"t": 0.0, "v": None, "indo": False}
QUOTAS_BOARD_SAMPLE = [
    {"app": "EconomIA", "apis": [
        {"nome": "SerpApi", "periodo": "mes", "usadas": 48, "limite": 250, "restam": 202, "real": True},
        {"nome": "Brave Search", "periodo": "mes", "usadas": 180, "limite": 2000, "restam": 1820, "real": True},
    ]},
    {"app": "CronologIA", "apis": [{"nome": "AirLabs", "periodo": "mes", "usadas": 35, "limite": 1000, "restam": 965, "real": False}]},
    {"app": "OdisseIA", "apis": [{"nome": "Google Books", "periodo": "dia", "usadas": 12, "limite": 1000, "restam": 988, "real": False}]},
]


def _fetch_quotas(force=False):
    try:
        with apps.of_home():
            d = json.loads(app_tools.quotas_text(force=force))
        _quotas_cache["v"] = d.get("apps") if isinstance(d, dict) and isinstance(d.get("apps"), list) else []
    except Exception as e:  # noqa: BLE001
        settings.log(f"Quadro: as cotas não vieram ({e})")
        _quotas_cache["v"] = _quotas_cache["v"] if _quotas_cache["v"] is not None else []
    finally:
        _quotas_cache.update(t=time.time(), indo=False)


QUOTAS_EMPTY_SEC = 60  # Sem nenhuma cota (os apps ainda subindo junto com o CorrerIA), lê de novo em 1 minuto, não em 10


def quotas_board(force=False):
    no = {n for k, n, _ in apps.FAMILY if k in apps.outside()}
    return [g for g in _quotas_board(force) if not (isinstance(g, dict) and g.get("app") in no)] if no else _quotas_board(force)


def _quotas_board(force=False):
    if not settings.TOKEN and settings.DEV:
        return QUOTAS_BOARD_SAMPLE
    c = _quotas_cache
    if (force or c["v"] is None) and not c["indo"]:
        c["indo"] = True
        _fetch_quotas(force=force)
    elif time.time() - c["t"] >= (EXTRAS_BOARD_SEC if c["v"] else QUOTAS_EMPTY_SEC) and not c["indo"]:
        c["indo"] = True
        threading.Thread(target=_fetch_quotas, daemon=True).start()
    return c["v"] or []


INVENTARIA_ACCOUNT = (1, 215, 0)  # a versão do InventarIA a partir da qual o agora manda as notas por lançar e as novidades para ler


def nothing_to_do(item_list):
    """Por que o InventarIA daqui não manda nenhum dos dois números do quadro InventarIA: por fazer; "" quando
    manda. As notas são dos itens da casa e dos consumíveis; as novidades, da IA dele (o recursos do correria.json). Sem o app
    na lista, quem chama já diz que ele está desligado."""
    a = next((x for x in item_list if x["app"] == "inventario"), None)
    if not a:
        return ""
    if public_door.version_tuple(a.get("versao")) < INVENTARIA_ACCOUNT:
        return "Atualize o InventarIA."
    return "" if any(apps.feature_enabled(item_list, f"inventario.{r}") for r in ("areas", "consumiveis", "novidades")) else "Desligado no InventarIA."


def _has_tool(a, name):
    """O app publica essa ferramenta agora (a versão dele a tem, e a opção dela está ligada lá)."""
    try:
        return any(f["nome"] == name for f in context.APPS.tools(a)["ferramentas"])
    except Exception:  # noqa: BLE001  o app fora do ar
        return False


def extras_board(kinds):
    """{"<app>:<ferramenta>": texto} das ferramentas dos quadros prontos de tipos (quadro.EXTRAS), dos apps ligados aqui."""
    if not settings.TOKEN and settings.DEV:
        return EXTRAS_BOARD_SAMPLE
    item_list = context.APPS.item_list()
    by_app, out = {a["app"]: a for a in item_list}, {}
    for t in kinds:
        if screen.board_disabled(t, item_list):  # Nada pergunta ao app sobre o que está desligado lá
            continue
        for e in catalog.EXTRAS.get(t, ()):
            # O quarto item é o nome do guardado (a mesma ferramenta com outros argumentos, como a agenda de amanhã)
            app, name, args = e[:3]
            a, key = by_app.get(app), e[3] if len(e) > 3 else f"{app}:{name}"
            if not a or t == "baterias" and not _has_tool(a, name):  # As Baterias fracas valem sem o InventarIA
                continue
            c = _extras_cache.setdefault(key, {"t": 0.0, "v": None, "indo": False})
            if c["v"] is None and not c["indo"]:  # a primeira vez espera (como o apps_board)
                c["indo"] = True
                _fetch_extra(c, a, name, args)
            elif time.time() - c["t"] >= EXTRAS_BOARD_SEC and not c["indo"]:
                c["indo"] = True
                threading.Thread(target=_fetch_extra, args=(c, a, name, args), daemon=True).start()
            if c["v"]:
                out[key] = c["v"]
    return out


# O quadro Saúde da casa (o painel não espera os apps): a nota guardada por 10 minutos; velha, um fio busca de novo
_board_home = {"t": 0.0, "v": None, "indo": False}
HEALTH_BOARD_SAMPLE = {"nota": 67, "linhas": [{"titulo": "Contas atrasadas", "nome": "GerencIA", "valor": "2"},
                                               {"titulo": "Rotinas atrasadas", "nome": "CronologIA", "valor": "3"}]}
# E a casa inventada dos outros quadros dos números (o Diário e blocos parados, as Pendências, o Orçamento…)
HOME_BOARD_SAMPLE = {"apps": [
    {"app": "gerencia", "nome": "GerencIA", "itens": [{"id": "renda_comprometida_pct", "titulo": "Renda comprometida", "valor": 74, "unidade": "%", "sinal": "ruim", "detalhe": ""}],
     "mensal": [{"mes": m, "mercado": v, "farmacia": f} for m, v, f in (("2026-08", 900, 150), ("2026-09", 950, 140), ("2026-10", 1000, 160),
                                                                        ("2026-11", 1300, 150))],
     "saldo_previsto": [{"dia": "2026-12-20", "saldo": -320.0}]},
    {"app": "resolvia", "nome": "ResolvIA", "itens": [{"id": "atrasados", "titulo": "Atrasadas", "valor": 5, "unidade": "", "sinal": "ruim", "detalhe": ""},
                                                     {"id": "vencem_hoje", "titulo": "Vencem hoje", "valor": 2, "unidade": "", "sinal": "neutro", "detalhe": ""},
                                                     {"id": "paradas_30d", "titulo": "Paradas há mais de 30 dias", "valor": 3, "unidade": "", "sinal": "ruim", "detalhe": ""}],
     "mensal": [{"mes": "2026-10", "atrasados": 2}, {"mes": "2026-11", "atrasados": 5}]},
    {"app": "memoria", "nome": "MemorIA", "itens": [{"id": "dias_sem_escrever", "titulo": "Dias sem escrever", "valor": 16, "unidade": "", "sinal": "ruim", "detalhe": ""},
                                                   {"id": "blocos_parados_60d", "titulo": "Blocos parados", "valor": 2, "unidade": "", "sinal": "neutro", "detalhe": ""}],
     "mensal": []},
    {"app": "inventario", "nome": "InventarIA", "itens": [{"id": "acabam_14_dias", "titulo": "Acabam em 14 dias", "valor": 3, "unidade": "", "sinal": "ruim",
                                                         "detalhe": "Café, Detergente e Sabão"}], "mensal": []}]}
MUTED_BOARD_SEC = 60  # A leitura com um app sem responder vale 1 minuto (com 10, continuava sem ele depois de ele voltar)


def home_board(wait=False):
    t, no = _home_board(wait), apps.outside()
    return {**t, **{k: [a for a in t[k] if a["app"] not in no] for k in ("apps", "faltam")}} if t and no else t


def _home_board(wait=False):
    """Os números de todos os apps (IND.todos) para os quadros da casa, guardados 10 minutos; velhos, um fio busca de
    novo e o quadro fica com o de antes (o painel não espera os apps)."""
    c = _board_home
    if time.time() - c["t"] < (MUTED_BOARD_SEC if indicators.muted_list(c["v"]) else indicators.CACHE) or (c["indo"] and not wait):
        return c["v"]

    def fetch():
        try:
            with apps.of_home():
                c["v"] = context.IND.all_items()
            c["t"] = time.time()
        except Exception as e:  # noqa: BLE001 (o quadro fica com o de antes)
            settings.log(f"Quadros da casa: {e}")
        finally:
            c["indo"] = False
    c["indo"], v = True, c["v"]
    if wait:
        fetch()
        return c["v"]
    threading.Thread(target=fetch, daemon=True).start()
    return v

"""O formato dos dados da casa: o vazio, a limpeza de cada campo e o que vem de fora."""
import math
import re
from datetime import date

from services import who_owes
from services import calc
from services import piggy_bank
from services import yearly_bills
from integrations import emails
from services import financing
from services import hourly_salary
from services import rate_opportunities
from services import refund
from services import emergency_fund
from services import notice_sensors
from services import due_notices
from services.number_options import NUMBERS
import settings
from shared import house_numbers
from shared import phone_notice
from shared.card_order import chart_cards, charts_order

# ---------------------------------------------------------------- dados

def empty():
    return {
        "schema": 1,
        "rev": 0,
        "exemplo": False,
        "bancos": [],
        "investimentos": [],
        "indices": dict(settings.DEFAULT_INDICES),
        "ajustes": dict(settings.DEFAULT_SETTINGS),
        "historico": [],
        "lancamentos": [],
        "recorrencias": [],
        "categorias": calc.default_categories(),
        "beneficios": [],  # Mais › Benefícios: salas VIP, créditos… ligados a um fixo ou a uma conta (calc.ciclo_beneficio)
        "metas": [],  # Mais › Benefícios › Oportunidades: o que falta para ganhar mais (calc.progresso_meta)
        "cofrinhos": [],  # O dinheiro que a casa guarda para cada criança (piggy_bank.py)
        "financiamentos": [],  # A casa, o carro ou o empréstimo que se paga em parcelas (financing.py)
        "horas": [],  # As horas lançadas do Salário por hora (hourly_salary.py)
    }


def days_or(v, default_value):
    """O Outro das buscas sozinhas (o preço do kWh, os benefícios e os planos das dicas) aceita de 1 a 3650 dias."""
    try:
        return calc.other_number("dias", v)
    except ValueError:
        return default_value


def normalize(d):
    base = empty()
    if not isinstance(d, dict):
        return base
    for k in ("schema", "rev", "exemplo"):
        if k in d:
            base[k] = d[k]
    for k in settings.ALL_LISTS:
        if isinstance(d.get(k), list):
            base[k] = [x for x in d[k] if isinstance(x, dict)]
    if isinstance(d.get("indices"), dict):
        base["indices"].update(d["indices"])
    if isinstance(d.get("ajustes"), dict):
        base["ajustes"].update(d["ajustes"])
        # os sensores ficam desligados até alguém ligar
        if "sensores_v" not in d["ajustes"]:
            base["ajustes"]["sensores"] = False
    calc.recurring_salary(base["categorias"])
    for c in base["categorias"]:  # O Limite por mês, só nas de gasto
        lim = calc.cat_limit(c)
        if lim:
            c["limite"] = lim
        else:
            c.pop("limite", None)
        if lim and calc.limit_warns(c) != calc.LIMIT_WARNS:
            c["limite_avisa"] = calc.limit_warns(c)
        else:
            c.pop("limite_avisa", None)
    # só um "desligado" de verdade desliga a Cor do dia e o Criar backup sozinho
    base["ajustes"]["cor_dia"] = base["ajustes"].get("cor_dia") is not False
    base["ajustes"]["backup_auto"] = base["ajustes"].get("backup_auto") is not False
    color = str(base["ajustes"].get("cor") or "").upper()
    base["ajustes"]["cor"] = calc.OLD_COLORS.get(color, base["ajustes"].get("cor"))
    # Dicas de economia: conferir sozinho (no horário) e avisar no celular de quem foi escolhido
    aj = base["ajustes"]
    aj["dicas_auto"] = aj.get("dicas_auto") is not False
    aj["dicas_aviso"] = aj.get("dicas_aviso") is True
    aj["dicas_hora"] = aj.get("dicas_hora") if settings.TIME_RE.match(str(aj.get("dicas_hora") or "")) else settings.DEFAULT_SETTINGS["dicas_hora"]
    n = days_or(aj.get("dicas_freq"), 0)  # A semana, a quinzena, o mês ou, no Outro, os dias
    aj["dicas_freq"] = next((k for k, v in settings.TIPS_FREQ.items() if aj.get("dicas_freq") == k or n == v), n or settings.DEFAULT_SETTINGS["dicas_freq"])
    to = aj.get("dicas_para") if isinstance(aj.get("dicas_para"), list) else []
    aj["dicas_para"] = list(dict.fromkeys(p for p in to if isinstance(p, str) and phone_notice.PERSON_RE.match(p)))
    # Faturas por e-mail: de quem (endereço ou o fim dele, como bancoazul.com.br) e quem recebe o aviso no celular
    aj["email"] = aj.get("email") is True
    aj["correria"] = aj.get("correria") is True
    aj["compras"] = aj.get("compras") is True
    aj["openfinance"] = aj.get("openfinance") is True
    outside = aj.get("compras_fora") if isinstance(aj.get("compras_fora"), list) else []
    aj["compras_fora"] = list(dict.fromkeys(x for x in outside if isinstance(x, str) and re.fullmatch(r"sensor\.[a-z0-9_]{1,200}", x)))
    sensors = (d.get("ajustes") if isinstance(d.get("ajustes"), dict) else {}).get("compras_sensores")
    aj["compras_sensores"] = notice_sensors.clean_choices(sensors) if isinstance(sensors, dict) else None if aj["compras"] else {}
    aj["email_aviso"] = aj.get("email_aviso") is True
    src = aj.get("email_de") if isinstance(aj.get("email_de"), list) else []
    aj["email_de"] = list(dict.fromkeys(x for x in (emails.clean_sender(r) for r in src if isinstance(r, str)) if x))
    # as regras por remetente: Sempre é um fixo (lido todo mês, o valor vai para o fixo) ou Nunca considerar
    rule_list = []
    for r in aj.get("email_remetentes") if isinstance(aj.get("email_remetentes"), list) else []:
        if not isinstance(r, dict) or r.get("acao") not in ("fixo", "nunca"):
            continue
        from_r = emails.clean_sender(r.get("de"))
        if not from_r or (r["acao"] == "fixo" and not (isinstance(r.get("fixo"), str) and r["fixo"].strip())):
            continue
        rule_list = [x for x in rule_list if x["de"] != from_r] + [dict({"de": from_r, "acao": r["acao"]}, **({"fixo": r["fixo"].strip()[:40]} if r["acao"] == "fixo" else {}))]
    aj["email_remetentes"] = rule_list
    to = aj.get("email_para") if isinstance(aj.get("email_para"), list) else []
    aj["email_para"] = list(dict.fromkeys(p for p in to if isinstance(p, str) and phone_notice.PERSON_RE.match(p)))
    # Oportunidades de investimento: os alvos e o aviso no celular (como o das dicas); as páginas de ofertas são as dos
    # bancos cadastrados (a Página de ofertas do banco: http/https). As que eram postas à mão vão para o banco delas.
    for k, (lo, hi) in settings.OP_RANGE.items():
        v = aj.get(k)
        aj[k] = round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else None
    for b in base["bancos"]:
        if isinstance(b, dict) and "ofertas" in b:
            b["ofertas"] = rate_opportunities.clean_url(b["ofertas"])
            if not b["ofertas"]:
                del b["ofertas"]
    rate_opportunities.migrate_pages(base, aj.pop("op_paginas", None))
    aj["op_aviso"] = aj.get("op_aviso") is True
    aj["op_hora"] = aj.get("op_hora") if settings.TIME_RE.match(str(aj.get("op_hora") or "")) else settings.DEFAULT_SETTINGS["op_hora"]
    days = aj.get("op_dias")
    aj["op_dias"] = int(days) if isinstance(days, (int, float)) and not isinstance(days, bool) and 1 <= days <= 30 else 1  # avisar a cada quantos dias
    yes = aj.get("op_simular")  # quanto simular nas oportunidades (R$ 10 mil rendem…)
    aj["op_simular"] = round(float(yes), 2) if isinstance(yes, (int, float)) and not isinstance(yes, bool) and 100 <= yes <= 1e8 else 10000
    to = aj.get("op_para") if isinstance(aj.get("op_para"), list) else []
    aj["op_para"] = list(dict.fromkeys(p for p in to if isinstance(p, str) and phone_notice.PERSON_RE.match(p)))
    to = aj.get("hora_aviso_para") if isinstance(aj.get("hora_aviso_para"), list) else []  # O aviso das horas do dia
    aj["hora_aviso_para"] = list(dict.fromkeys(p for p in to if isinstance(p, str) and phone_notice.PERSON_RE.match(p)))
    # O preço do kWh sozinho e o aviso dele
    aj["en_cada"] = days_or(aj.get("en_cada"), 0)  # de quantos em quantos dias (0: nunca)
    aj["en_aviso"] = aj.get("en_aviso") is True
    to = aj.get("en_para") if isinstance(aj.get("en_para"), list) else []
    aj["en_para"] = list(dict.fromkeys(p for p in to if isinstance(p, str) and phone_notice.PERSON_RE.match(p)))
    # O Procurar sozinho dos benefícios (Configurações › Opções › Benefícios)
    aj["ben_auto"] = aj.get("ben_auto") is True
    aj["ben_dias"] = days_or(aj.get("ben_dias"), 30)
    aj["ben_hora"] = aj.get("ben_hora") if settings.TIME_RE.match(str(aj.get("ben_hora") or "")) else settings.DEFAULT_SETTINGS["ben_hora"]
    to = aj.get("ben_para") if isinstance(aj.get("ben_para"), list) else []
    aj["ben_para"] = list(dict.fromkeys(p for p in to if isinstance(p, str) and phone_notice.PERSON_RE.match(p)))
    # O mês fecha e o Salário por hora
    aj["mes_fecha"] = aj.get("mes_fecha") if aj.get("mes_fecha") in calc.CLOSE_MODES else "ultimo"
    md = aj.get("mes_dia")
    aj["mes_dia"] = int(md) if isinstance(md, (int, float)) and not isinstance(md, bool) and 1 <= md <= 28 and md == int(md) else calc.DEFAULT_CLOSING_DAY
    aj["mes_fixo"] = aj["mes_fixo"][:40] if isinstance(aj.get("mes_fixo"), str) else ""
    # Gráficos › Ordem dos cartões (só os cartões que existem; a ordem vazia é a de sempre)
    aj["graficos_ordem"] = chart_cards(aj.get("graficos_ordem"), calc.CARD_GRAPHS)
    if charts_order(aj["graficos_ordem"], calc.CARD_GRAPHS) == list(calc.CARD_GRAPHS):
        aj["graficos_ordem"] = []
    aj["graficos_ocultos"] = chart_cards(aj.get("graficos_ocultos"), calc.CARD_GRAPHS)
    # Agora › Ordem dos cartões, do mesmo jeito
    aj["agora_ordem"] = chart_cards(aj.get("agora_ordem"), calc.NOW_CARDS)
    if charts_order(aj["agora_ordem"], calc.NOW_CARDS) == list(calc.NOW_CARDS):
        aj["agora_ordem"] = []
    aj["agora_ocultos"] = chart_cards(aj.get("agora_ocultos"), calc.NOW_CARDS)
    # Relatório › Ordem dos cartões (com cada aba na ordem de sempre, vazia)
    aj["relatorio_ordem"] = chart_cards(aj.get("relatorio_ordem"), calc.REL_ALL)
    if all(charts_order(aj["relatorio_ordem"], ids) == list(ids) for ids in calc.REL_CARDS.values()):
        aj["relatorio_ordem"] = []
    aj["relatorio_ocultos"] = chart_cards(aj.get("relatorio_ocultos"), calc.REL_ALL)
    seen_items = aj.get("avisos_vistos") if isinstance(aj.get("avisos_vistos"), list) else []  # O número do Agora
    aj["avisos_vistos"] = list(dict.fromkeys(x for x in seen_items if isinstance(x, str) and 0 < len(x) <= 160))[-settings.SEEN_NOTICES_MAX:]
    hourly_salary.clean_settings(aj)
    yearly_bills.clean_settings(aj)
    emergency_fund.clean_settings(aj)
    who_owes.clean_settings(aj)
    aj["financia"] = aj.get("financia") is True
    refund.clean_settings(aj)
    house_numbers.clean(NUMBERS, aj)
    due_notices.clean_settings(aj)
    requests = [x for x in d["pedidos"] if isinstance(x, str) and 0 < len(x) <= 40][-settings.REQUESTS_MAX:] if isinstance(d.get("pedidos"), list) else []
    if requests:
        base["pedidos"] = requests
    base["horas"] = hourly_salary.clear_hour_entries(base["horas"])
    base["cofrinhos"] = piggy_bank.clear(base["cofrinhos"])
    base["financiamentos"] = financing.clear(base["financiamentos"])
    refund.clear(base)
    for l in base["lancamentos"]:  # O número da compra separada por categoria
        if "compra" in l and not (isinstance(l["compra"], str) and calc.PURCHASE_RE.fullmatch(l["compra"])):
            del l["compra"]
    calc.realign_holidays(base, date.today().isoformat()[:7])  # O fixo que caía num feriado vai para o dia útil
    try:
        base["rev"] = int(base["rev"])
    except (TypeError, ValueError):
        base["rev"] = 0
    return base


def new_home():
    """Os dados de uma casa nova: os de vazio, com o que vai além do básico desligado (DISABLED_IN_NEW)."""
    d = empty()
    d["ajustes"].update(settings.DISABLED_IN_NEW)
    return d


def outside_number(v, field="valor"):
    """Um número que veio no pedido (número ou texto); outra coisa, NaN ou infinito: ValueError (400), nunca um 500."""
    try:
        x = float(v) if isinstance(v, (int, float, str)) and not isinstance(v, bool) else None
    except (ValueError, OverflowError):
        x = None
    if x is None or not math.isfinite(x):
        raise ValueError(f"{field.capitalize()} inválido.")
    return x

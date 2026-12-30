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
import settings
from shared import phone_notice

# ---------------------------------------------------------------- dados

def vazio():
    return {
        "schema": 1,
        "rev": 0,
        "exemplo": False,
        "bancos": [],
        "investimentos": [],
        "indices": dict(settings.INDICES_PADRAO),
        "ajustes": dict(settings.AJUSTES_PADRAO),
        "historico": [],
        "lancamentos": [],
        "recorrencias": [],
        "categorias": calc.categorias_padrao(),
        "beneficios": [],  # Mais › Benefícios: salas VIP, créditos… ligados a um fixo ou a uma conta (calc.ciclo_beneficio)
        "metas": [],  # Mais › Benefícios › Oportunidades: o que falta para ganhar mais (calc.progresso_meta)
        "cofrinhos": [],  # O dinheiro que a casa guarda para cada criança (piggy_bank.py)
        "financiamentos": [],  # A casa, o carro ou o empréstimo que se paga em parcelas (financing.py)
        "horas": [],  # As horas lançadas do Salário por hora (hourly_salary.py)
    }


def dias_ou(v, padrao):
    """O Outro das buscas sozinhas (o preço do kWh, os benefícios e os planos das dicas) aceita de 1 a 365 dias."""
    try:
        return calc.numero_outro("dias", v)
    except ValueError:
        return padrao


def normalizar(d):
    base = vazio()
    if not isinstance(d, dict):
        return base
    for k in ("schema", "rev", "exemplo"):
        if k in d:
            base[k] = d[k]
    for k in settings.LISTAS:
        if isinstance(d.get(k), list):
            base[k] = [x for x in d[k] if isinstance(x, dict)]
    if isinstance(d.get("indices"), dict):
        base["indices"].update(d["indices"])
    if isinstance(d.get("ajustes"), dict):
        base["ajustes"].update(d["ajustes"])
        # os sensores ficam desligados até alguém ligar
        if "sensores_v" not in d["ajustes"]:
            base["ajustes"]["sensores"] = False
    calc.salario_fixo(base["categorias"])
    for c in base["categorias"]:  # O Limite por mês, só nas de gasto
        lim = calc.limite_cat(c)
        if lim:
            c["limite"] = lim
        else:
            c.pop("limite", None)
    # só um "desligado" de verdade desliga a Cor do dia e o Criar backup sozinho
    base["ajustes"]["cor_dia"] = base["ajustes"].get("cor_dia") is not False
    base["ajustes"]["backup_auto"] = base["ajustes"].get("backup_auto") is not False
    cor = str(base["ajustes"].get("cor") or "").upper()
    base["ajustes"]["cor"] = calc.CORES_ANTIGAS.get(cor, base["ajustes"].get("cor"))
    # Dicas de economia: conferir sozinho (no horário) e avisar no celular de quem foi escolhido
    aj = base["ajustes"]
    aj["dicas_auto"] = aj.get("dicas_auto") is not False
    aj["dicas_aviso"] = aj.get("dicas_aviso") is True
    aj["dicas_hora"] = aj.get("dicas_hora") if settings.HORA_RE.match(str(aj.get("dicas_hora") or "")) else settings.AJUSTES_PADRAO["dicas_hora"]
    n = dias_ou(aj.get("dicas_freq"), 0)  # A semana, a quinzena, o mês ou, no Outro, os dias
    aj["dicas_freq"] = next((k for k, v in settings.DICAS_FREQ.items() if aj.get("dicas_freq") == k or n == v), n or settings.AJUSTES_PADRAO["dicas_freq"])
    para = aj.get("dicas_para") if isinstance(aj.get("dicas_para"), list) else []
    aj["dicas_para"] = list(dict.fromkeys(p for p in para if isinstance(p, str) and phone_notice.PESSOA_RE.match(p)))[:20]
    # Faturas por e-mail: de quem (endereço ou o fim dele, como bancoazul.com.br) e quem recebe o aviso no celular
    aj["email"] = aj.get("email") is True
    aj["correria"] = aj.get("correria") is True
    aj["compras"] = aj.get("compras") is True
    aj["openfinance"] = aj.get("openfinance") is True
    fora = aj.get("compras_fora") if isinstance(aj.get("compras_fora"), list) else []
    aj["compras_fora"] = list(dict.fromkeys(x for x in fora if isinstance(x, str) and re.fullmatch(r"sensor\.[a-z0-9_]{1,200}", x)))[:40]
    sensors = (d.get("ajustes") if isinstance(d.get("ajustes"), dict) else {}).get("compras_sensores")
    aj["compras_sensores"] = notice_sensors.clean_choices(sensors) if isinstance(sensors, dict) else None if aj["compras"] else {}
    aj["email_aviso"] = aj.get("email_aviso") is True
    de = aj.get("email_de") if isinstance(aj.get("email_de"), list) else []
    aj["email_de"] = list(dict.fromkeys(x for x in (emails.limpar_remetente(r) for r in de if isinstance(r, str)) if x))[:20]
    # as regras por remetente: Sempre é um fixo (lido todo mês, o valor vai para o fixo) ou Nunca considerar
    regras = []
    for r in aj.get("email_remetentes") if isinstance(aj.get("email_remetentes"), list) else []:
        if not isinstance(r, dict) or r.get("acao") not in ("fixo", "nunca"):
            continue
        de_r = emails.limpar_remetente(r.get("de"))
        if not de_r or (r["acao"] == "fixo" and not (isinstance(r.get("fixo"), str) and r["fixo"].strip())):
            continue
        regras = [x for x in regras if x["de"] != de_r] + [dict({"de": de_r, "acao": r["acao"]}, **({"fixo": r["fixo"].strip()[:40]} if r["acao"] == "fixo" else {}))]
    aj["email_remetentes"] = regras[-50:]
    para = aj.get("email_para") if isinstance(aj.get("email_para"), list) else []
    aj["email_para"] = list(dict.fromkeys(p for p in para if isinstance(p, str) and phone_notice.PESSOA_RE.match(p)))[:20]
    # Oportunidades de investimento: os alvos e o aviso no celular (como o das dicas); as páginas de ofertas são as dos
    # bancos cadastrados (a Página de ofertas do banco: http/https). As que eram postas à mão vão para o banco delas.
    for k, (lo, hi) in settings.OP_FAIXA.items():
        v = aj.get(k)
        aj[k] = round(float(v), 2) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else None
    for b in base["bancos"]:
        if isinstance(b, dict) and "ofertas" in b:
            b["ofertas"] = rate_opportunities.limpar_url(b["ofertas"])
            if not b["ofertas"]:
                del b["ofertas"]
    rate_opportunities.migrar_paginas(base, aj.pop("op_paginas", None))
    aj["op_aviso"] = aj.get("op_aviso") is True
    aj["op_hora"] = aj.get("op_hora") if settings.HORA_RE.match(str(aj.get("op_hora") or "")) else settings.AJUSTES_PADRAO["op_hora"]
    dias = aj.get("op_dias")
    aj["op_dias"] = int(dias) if isinstance(dias, (int, float)) and not isinstance(dias, bool) and 1 <= dias <= 30 else 1  # avisar a cada quantos dias
    sim = aj.get("op_simular")  # quanto simular nas oportunidades (R$ 10 mil rendem…)
    aj["op_simular"] = round(float(sim), 2) if isinstance(sim, (int, float)) and not isinstance(sim, bool) and 100 <= sim <= 1e8 else 10000
    para = aj.get("op_para") if isinstance(aj.get("op_para"), list) else []
    aj["op_para"] = list(dict.fromkeys(p for p in para if isinstance(p, str) and phone_notice.PESSOA_RE.match(p)))[:20]
    para = aj.get("hora_aviso_para") if isinstance(aj.get("hora_aviso_para"), list) else []  # O aviso das horas do dia
    aj["hora_aviso_para"] = list(dict.fromkeys(p for p in para if isinstance(p, str) and phone_notice.PESSOA_RE.match(p)))[:20]
    # O preço do kWh sozinho e o aviso dele
    aj["en_cada"] = dias_ou(aj.get("en_cada"), 0)  # de quantos em quantos dias (0: nunca)
    aj["en_aviso"] = aj.get("en_aviso") is True
    para = aj.get("en_para") if isinstance(aj.get("en_para"), list) else []
    aj["en_para"] = list(dict.fromkeys(p for p in para if isinstance(p, str) and phone_notice.PESSOA_RE.match(p)))[:20]
    # O Procurar sozinho dos benefícios (Configurações › Opções › Benefícios)
    aj["ben_auto"] = aj.get("ben_auto") is True
    aj["ben_dias"] = dias_ou(aj.get("ben_dias"), 30)
    aj["ben_hora"] = aj.get("ben_hora") if settings.HORA_RE.match(str(aj.get("ben_hora") or "")) else settings.AJUSTES_PADRAO["ben_hora"]
    para = aj.get("ben_para") if isinstance(aj.get("ben_para"), list) else []
    aj["ben_para"] = list(dict.fromkeys(p for p in para if isinstance(p, str) and phone_notice.PESSOA_RE.match(p)))[:20]
    # O mês fecha e o Salário por hora
    aj["mes_fecha"] = aj.get("mes_fecha") if aj.get("mes_fecha") in calc.FECHA_MODOS else "ultimo"
    md = aj.get("mes_dia")
    aj["mes_dia"] = int(md) if isinstance(md, (int, float)) and not isinstance(md, bool) and 1 <= md <= 28 and md == int(md) else calc.FECHA_DIA_PADRAO
    aj["mes_fixo"] = aj["mes_fixo"][:40] if isinstance(aj.get("mes_fixo"), str) else ""
    # Gráficos › Ordem dos cartões (só os cartões que existem; a ordem vazia é a de sempre)
    aj["graficos_ordem"] = calc.cartoes_graficos(aj.get("graficos_ordem"))
    if calc.ordem_graficos(aj["graficos_ordem"]) == list(calc.GRAF_CARTOES):
        aj["graficos_ordem"] = []
    aj["graficos_ocultos"] = calc.cartoes_graficos(aj.get("graficos_ocultos"))
    # Agora › Ordem dos cartões, do mesmo jeito
    aj["agora_ordem"] = calc.cartoes_graficos(aj.get("agora_ordem"), calc.AGORA_CARTOES)
    if calc.ordem_graficos(aj["agora_ordem"], calc.AGORA_CARTOES) == list(calc.AGORA_CARTOES):
        aj["agora_ordem"] = []
    aj["agora_ocultos"] = calc.cartoes_graficos(aj.get("agora_ocultos"), calc.AGORA_CARTOES)
    # Relatório › Ordem dos cartões (com cada aba na ordem de sempre, vazia)
    aj["relatorio_ordem"] = calc.cartoes_graficos(aj.get("relatorio_ordem"), calc.REL_TODOS)
    if all(calc.ordem_graficos(aj["relatorio_ordem"], ids) == list(ids) for ids in calc.REL_CARTOES.values()):
        aj["relatorio_ordem"] = []
    aj["relatorio_ocultos"] = calc.cartoes_graficos(aj.get("relatorio_ocultos"), calc.REL_TODOS)
    vistos = aj.get("avisos_vistos") if isinstance(aj.get("avisos_vistos"), list) else []  # O número do Agora
    aj["avisos_vistos"] = list(dict.fromkeys(x for x in vistos if isinstance(x, str) and 0 < len(x) <= 160))[-settings.AVISOS_VISTOS_MAX:]
    hourly_salary.limpar_ajustes(aj)
    yearly_bills.limpar_ajustes(aj)
    emergency_fund.limpar_ajustes(aj)
    who_owes.limpar_ajustes(aj)
    aj["financia"] = aj.get("financia") is True
    refund.limpar_ajustes(aj)
    due_notices.limpar_ajustes(aj)
    pedidos = [x for x in d["pedidos"] if isinstance(x, str) and 0 < len(x) <= 40][-settings.PEDIDOS_MAX:] if isinstance(d.get("pedidos"), list) else []
    if pedidos:
        base["pedidos"] = pedidos
    base["horas"] = hourly_salary.limpar_lances(base["horas"])
    base["cofrinhos"] = piggy_bank.limpar(base["cofrinhos"])
    base["financiamentos"] = financing.limpar(base["financiamentos"])
    refund.limpar(base)
    for l in base["lancamentos"]:  # O número da compra separada por categoria
        if "compra" in l and not (isinstance(l["compra"], str) and calc.COMPRA_RE.fullmatch(l["compra"])):
            del l["compra"]
    calc.realinhar_feriados(base, date.today().isoformat()[:7])  # O fixo que caía num feriado vai para o dia útil
    try:
        base["rev"] = int(base["rev"])
    except (TypeError, ValueError):
        base["rev"] = 0
    return base


def casa_nova():
    """Os dados de uma casa nova: os de vazio, com o que vai além do básico desligado (DESLIGADOS_NA_NOVA)."""
    d = vazio()
    d["ajustes"].update(settings.DESLIGADOS_NA_NOVA)
    return d


def numero_de_fora(v, campo="valor"):
    """Um número que veio no pedido (número ou texto); outra coisa, NaN ou infinito: ValueError (400), nunca um 500."""
    try:
        x = float(v) if isinstance(v, (int, float, str)) and not isinstance(v, bool) else None
    except (ValueError, OverflowError):
        x = None
    if x is None or not math.isfinite(x):
        raise ValueError(f"{campo.capitalize()} inválido.")
    return x

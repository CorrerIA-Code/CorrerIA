"""As ferramentas do GerencIA para o CorrerIA: ler as finanças e gravar, com as mesmas regras da tela. O CorrerIA lista (GET
/api/integracao/ferramentas) e chama uma (POST {nome, argumentos, pessoa, cliente}); quem lê e grava os dados é o servidor. Cada uma:
{nome, titulo, descricao, entrada (JSON Schema), grava, apaga}. chamar devolve (texto, mudou)."""
from datetime import date

from data import tables
from ai import chat
from services import yearly_bills
from services import hourly_salary
from services import who_owes
from services import piggy_bank
from services import income_tax
from integrations import shared_data
from services import refund
from services import emergency_fund
from assistant import definitions_gerencia as definitions
from assistant import values_gerencia as values
from assistant import entries
from assistant import analysis
from assistant import energy
from assistant import investments
from assistant import registers
from assistant import fixed
from assistant import hours
from assistant import benefits
from assistant import email_bills
from services.number_options import NUMBERS
from shared import house_numbers


# ---------------------------------------------------------------- a lista


# ---------------------------------------------------------------- ajudantes


# ---------------------------------------------------------------- leitura


# ---------------------------------------------------------------- gravação


# ---------------------------------------------------------------- fixos, benefícios, categorias e bancos


# ---------------------------------------------------------------- chamar


def check_arguments(name, arguments):
    """O que a ferramenta não tem é um erro, que a IA lê e tenta de novo: jogado fora calado, ela diria que gravou."""
    fields = (definitions.BY_NAME_MAP.get(name) or {}).get("entrada", {}).get("properties")
    if fields is None or not isinstance(arguments, dict):
        return
    leftover = sorted(set(arguments) - set(fields))
    if leftover:
        raise definitions.ToolError(f"Argumento desconhecido: {', '.join(leftover)}. Valem: {', '.join(fields) or 'nenhum'}.")


def call_fn(name, arguments, d, today=None, assets=None, extras="", currencies=None, light_power=""):
    """Roda a ferramenta nos dados d (as de gravar mudam d). Devolve (texto para a IA, mudou). bens: os da casa, do InventarIA (o
    assets_state), para o patrimônio ser o mesmo da tela."""
    today = today or date.today()
    f = definitions.BY_NAME_MAP.get(str(name or ""))
    if not f:
        raise LookupError(f"Ferramenta desconhecida: {name}.")
    a = arguments if isinstance(arguments, dict) else {}
    for k in ("lancamentos", "recorrencias", "investimentos", "bancos", "categorias"):
        d.setdefault(k, [])
    if name == "lancar" and a.get("moeda") not in (None, "", "BRL"):
        a = energy._in_brl(a, currencies)
    if name == "resumo":
        return chat.summary(d, today, assets, extras), False
    if name == "lancamentos":
        return entries._entries(d, a, today), False
    if name == "contas_a_pagar":
        return analysis._bills_to_pay(d, a, today), False
    if name == "comparar_meses":
        return analysis._compare_months(d, a, today), False
    if name == "previsao_mes":
        return analysis._forecast_month(d, today), False
    if name == "fora_do_padrao":
        return analysis._off_pattern(d, today), False
    if name == "projecao":
        return analysis._projection(d, a, today), False
    if name == "investimentos":
        return investments._investments(d, today, assets), False
    if name == "cadastros":
        return registers._registrations(d), False
    if name == "bancos_do_brasil":
        return registers._brazil_banks(d, a, today), False
    if name == "beneficios":
        return benefits.benefits_text(d, today), False
    if name == "metas":
        return registers._goals(d, today), False
    if name == "gastos_mes":
        return registers._expenses_month(d, a, today), False
    if name == "horas":
        return hours._hours(d, a, today), False
    if name == "imposto_de_renda":
        return values._json(income_tax.text(d, today, int(a["ano"]) if a.get("ano") else None, tables.address("health_expenses"))), False
    if name == "acerto":
        return values._json(who_owes.text(d, today)), False
    if name == "cofrinhos":
        cs = [piggy_bank.find(d, a["pessoa"])] if values._text(a.get("pessoa")) else d.get("cofrinhos") or []
        if cs == [None]:
            raise definitions.ToolError(f"{values._text(a['pessoa'], 60)} não tem cofrinho.")
        return values._json({"cofrinhos": [{**x, "entrou_e_saiu": [{k: m[k] for k in ("data", "nome", "valor")} for m in sorted(c["mov"], key=lambda m: m["data"], reverse=True)[:30]]}
                                    for c, x in zip(cs, piggy_bank.summary({"cofrinhos": cs}))], **({} if cs else {"aviso": "Nenhum cofrinho."})}), False
    if name == "contas_do_ano":
        return values._json(yearly_bills.text(d, today)), False
    if name == "reserva":
        return values._json(emergency_fund.text(d, today)), False
    if name == "avista_ou_parcelado":
        return values._json(analysis._cash_price(d, a, today)), False
    if name == "financiamentos":
        return investments._financing(d, a, today), False
    if name == "reembolsos":
        return values._json(refund.text(d, today, a.get("fechados") is True)), False
    if name.endswith("_email") or name in ("agora", "indicadores", "cotas", "como_usar", "oportunidades", "dicas", "assinaturas","cambio", "conta_de_luz", "ler_arquivo", "identificar_beneficios", "procurar_beneficios", "conferir_agora", "fazer_backup", "dispensar_dica"):  # ficam com o server.py (as faturas do e-mail, as páginas lidas)
        raise LookupError(f"{name}: só pelo servidor.")
    if name == "regra_remetente" and a.get("acao") is None and not a.get("de"):
        return email_bills._sender_rule(d, a, today), False  # só lista as regras
    if name == "sensores_do_aviso_do_banco" and not a.get("sensor"):
        return email_bills._bank_notice_sensors(d, a, today), False  # só lista
    if name == "avisos_do_que_vence" and not analysis._change_notices(a):
        return analysis._due_notices(d, a), False  # só diz como está
    if name == "numero_das_opcoes" and a.get("valor") is None:
        return values._json(house_numbers.describe(NUMBERS, d.get("ajustes"))), False
    if name == "editar_lancamento" and light_power:
        entries._electricity_lock(d, a, light_power, today)
    if name == "editar_lancamento":
        entries._hours_lock(d, a, today)
    does = {"lancar": entries._post, "editar_lancamento": entries._edit, "alterar_lancamentos": entries._update_batch, "apagar_lancamento": entries._delete, "marcar_pago": entries._mark_paid,
           "atualizar_investimento": investments._refresh_inv, "novo_investimento": investments._new_inv, "novo_fixo": fixed._new_recurring,
           "ajustar_saldo": investments._adjust_balance, "editar_fixo": fixed._edit_recurring, "encerrar_fixo": fixed._end_recurring, "reabrir_fixo": fixed._reopen_recurring, "usar_beneficio": benefits._use_benefit,
           "novo_beneficio": benefits._new_benefit, "editar_beneficio": benefits._edit_benefit,
           "depreciacao": lambda d, a, today: investments._depreciation(d, a, today, assets), "regra_remetente": email_bills._sender_rule, "sensores_do_aviso_do_banco": email_bills._bank_notice_sensors,
           "transferir_investimento": investments._transfer_inv, "apagar_investimento": investments._delete_inv, "nova_meta": registers._new_goal, "editar_meta": registers._edit_goal,
           "novo_programa_milhas": benefits._new_miles_program,
           "atualizar_milhas": benefits._refresh_miles, "nova_categoria": registers._new_category, "novo_banco": registers._new_bank,
           "editar_categoria": registers._edit_category, "editar_banco": registers._edit_bank,
           "lancar_horas": hours._post_hours, "apagar_horas": hours._delete_hours, "nao_trabalhei": hours._did_not_work, "salario_por_hora": hours._salary_per_hour, "mes_fecha": analysis._month_close,
           "beneficios_sozinho": benefits._auto_asset, "avisos_do_que_vence": analysis._due_notices, "numero_das_opcoes": registers._number_option,
           "guardar_contas_do_ano": analysis._store_year, "meta_da_reserva": investments._reserve_goal, "acertar": entries._fix_up, "mudar_cofrinho": investments._change_piggy_bank, "mudar_financiamento": investments._change_fin,
           "mudar_reembolso": entries._change_refund}[name]
    text = does(d, a, today)
    hourly_salary.apply(d, today, shared_data.uid)  # O salário pelas horas, como a tela (um fixo mudado, um mês recebido)
    return text, True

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


# ---------------------------------------------------------------- a lista


# ---------------------------------------------------------------- ajudantes


# ---------------------------------------------------------------- leitura


# ---------------------------------------------------------------- gravação


# ---------------------------------------------------------------- fixos, benefícios, categorias e bancos


# ---------------------------------------------------------------- chamar


def conferir_argumentos(nome, argumentos):
    """O que a ferramenta não tem é um erro, que a IA lê e tenta de novo: jogado fora calado, ela diria que gravou."""
    campos = (definitions.POR_NOME.get(nome) or {}).get("entrada", {}).get("properties")
    if campos is None or not isinstance(argumentos, dict):
        return
    sobra = sorted(set(argumentos) - set(campos))
    if sobra:
        raise definitions.ErroFerramenta(f"Argumento desconhecido: {', '.join(sobra)}. Valem: {', '.join(campos) or 'nenhum'}.")


def chamar(nome, argumentos, d, hoje=None, bens=None, extras="", moedas=None, luz=""):
    """Roda a ferramenta nos dados d (as de gravar mudam d). Devolve (texto para a IA, mudou). bens: os da casa, do InventarIA (o
    bens_estado), para o patrimônio ser o mesmo da tela."""
    hoje = hoje or date.today()
    f = definitions.POR_NOME.get(str(nome or ""))
    if not f:
        raise LookupError(f"Ferramenta desconhecida: {nome}.")
    a = argumentos if isinstance(argumentos, dict) else {}
    for k in ("lancamentos", "recorrencias", "investimentos", "bancos", "categorias"):
        d.setdefault(k, [])
    if nome == "lancar" and a.get("moeda") not in (None, "", "BRL"):
        a = energy._em_reais(a, moedas)
    if nome == "resumo":
        return chat.resumo(d, hoje, bens, extras), False
    if nome == "lancamentos":
        return entries._lancamentos(d, a, hoje), False
    if nome == "contas_a_pagar":
        return analysis._contas_a_pagar(d, a, hoje), False
    if nome == "comparar_meses":
        return analysis._comparar_meses(d, a, hoje), False
    if nome == "previsao_mes":
        return analysis._previsao_mes(d, hoje), False
    if nome == "fora_do_padrao":
        return analysis._fora_do_padrao(d, hoje), False
    if nome == "projecao":
        return analysis._projecao(d, a, hoje), False
    if nome == "investimentos":
        return investments._investimentos(d, hoje, bens), False
    if nome == "cadastros":
        return registers._cadastros(d), False
    if nome == "bancos_do_brasil":
        return registers._bancos_do_brasil(d, a, hoje), False
    if nome == "beneficios":
        return benefits.texto_beneficios(d, hoje), False
    if nome == "metas":
        return registers._metas(d, hoje), False
    if nome == "gastos_mes":
        return registers._gastos_mes(d, a, hoje), False
    if nome == "horas":
        return hours._horas(d, a, hoje), False
    if nome == "imposto_de_renda":
        return values._json(income_tax.texto(d, hoje, int(a["ano"]) if a.get("ano") else None, tables.address("health_expenses"))), False
    if nome == "acerto":
        return values._json(who_owes.texto(d, hoje)), False
    if nome == "cofrinhos":
        cs = [piggy_bank.achar(d, a["pessoa"])] if values._texto(a.get("pessoa")) else d.get("cofrinhos") or []
        if cs == [None]:
            raise definitions.ErroFerramenta(f"{values._texto(a['pessoa'], 60)} não tem cofrinho.")
        return values._json({"cofrinhos": [{**x, "entrou_e_saiu": [{k: m[k] for k in ("data", "nome", "valor")} for m in sorted(c["mov"], key=lambda m: m["data"], reverse=True)[:30]]}
                                    for c, x in zip(cs, piggy_bank.resumo({"cofrinhos": cs}))], **({} if cs else {"aviso": "Nenhum cofrinho."})}), False
    if nome == "contas_do_ano":
        return values._json(yearly_bills.texto(d, hoje)), False
    if nome == "reserva":
        return values._json(emergency_fund.texto(d, hoje)), False
    if nome == "avista_ou_parcelado":
        return values._json(analysis._avista(d, a, hoje)), False
    if nome == "financiamentos":
        return investments._financiamentos(d, a, hoje), False
    if nome == "reembolsos":
        return values._json(refund.texto(d, hoje, a.get("fechados") is True)), False
    if nome.endswith("_email") or nome in ("agora", "indicadores", "cotas", "como_usar", "oportunidades", "dicas", "assinaturas","cambio", "conta_de_luz", "ler_arquivo", "identificar_beneficios", "procurar_beneficios", "conferir_agora", "fazer_backup", "dispensar_dica"):  # ficam com o server.py (as faturas do e-mail, as páginas lidas)
        raise LookupError(f"{nome}: só pelo servidor.")
    if nome == "regra_remetente" and a.get("acao") is None and not a.get("de"):
        return email_bills._regra_remetente(d, a, hoje), False  # só lista as regras
    if nome == "sensores_do_aviso_do_banco" and not a.get("sensor"):
        return email_bills._bank_notice_sensors(d, a, hoje), False  # só lista
    if nome == "avisos_do_que_vence" and not analysis._muda_avisos(a):
        return analysis._avisos_vence(d, a), False  # só diz como está
    if nome == "editar_lancamento" and luz:
        entries._trava_luz(d, a, luz, hoje)
    if nome == "editar_lancamento":
        entries._trava_horas(d, a, hoje)
    faz = {"lancar": entries._lancar, "editar_lancamento": entries._editar, "alterar_lancamentos": entries._alterar_lote, "apagar_lancamento": entries._apagar, "marcar_pago": entries._marcar_pago,
           "atualizar_investimento": investments._atualizar_inv, "novo_investimento": investments._novo_inv, "novo_fixo": fixed._novo_fixo,
           "ajustar_saldo": investments._ajustar_saldo, "editar_fixo": fixed._editar_fixo, "encerrar_fixo": fixed._encerrar_fixo, "reabrir_fixo": fixed._reabrir_fixo, "usar_beneficio": benefits._usar_beneficio,
           "novo_beneficio": benefits._novo_beneficio, "editar_beneficio": benefits._editar_beneficio,
           "depreciacao": lambda d, a, hoje: investments._depreciacao(d, a, hoje, bens), "regra_remetente": email_bills._regra_remetente, "sensores_do_aviso_do_banco": email_bills._bank_notice_sensors,
           "transferir_investimento": investments._transferir_inv, "apagar_investimento": investments._apagar_inv, "nova_meta": registers._nova_meta, "editar_meta": registers._editar_meta,
           "novo_programa_milhas": benefits._novo_programa_milhas,
           "atualizar_milhas": benefits._atualizar_milhas, "nova_categoria": registers._nova_categoria, "novo_banco": registers._novo_banco,
           "editar_categoria": registers._editar_categoria, "editar_banco": registers._editar_banco,
           "lancar_horas": hours._lancar_horas, "apagar_horas": hours._apagar_horas, "nao_trabalhei": hours._nao_trabalhei, "salario_por_hora": hours._salario_por_hora, "mes_fecha": analysis._mes_fecha,
           "beneficios_sozinho": benefits._ben_sozinho, "avisos_do_que_vence": analysis._avisos_vence,
           "guardar_contas_do_ano": analysis._guardar_ano, "meta_da_reserva": investments._meta_reserva, "acertar": entries._acertar, "mudar_cofrinho": investments._mudar_cofrinho, "mudar_financiamento": investments._mudar_fin,
           "mudar_reembolso": entries._mudar_reemb}[nome]
    texto = faz(d, a, hoje)
    hourly_salary.aplicar(d, hoje, shared_data.uid)  # O salário pelas horas, como a tela (um fixo mudado, um mês recebido)
    return texto, True

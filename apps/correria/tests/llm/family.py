"""A família de mentira das perguntas de teste da IA (tests/llm/questions.json): os 7 apps com os nomes de verdade das ferramentas (lidos dos apps na
1.126.0; as descrições são de enchimento, do tamanho das de verdade), a casa, um apps.Apps de mentira e resultados com dados inventados (Ana,
Beto, Carla, Davi; Banco Sol, Banco Coral; Mercado Solaris, Mercado Lume). Serve ao teste do filtro (tests/test_ai_questions.py) e ao run_app.py (a
IA de verdade)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(os.path.dirname(HERE)), "app")
if APP not in sys.path:
    sys.path.insert(0, APP)

from integrations import apps as A  # noqa: E402
from ai import tools_correria as F  # noqa: E402
from ai import ai_correria as ia  # noqa: E402
from services import rounds  # noqa: E402

QUESTIONS = os.path.join(HERE, "questions.json")
IMAGE_LIST = ["image/jpeg", "image/png", "image/webp", "application/pdf"]

# app -> (as que leem, as que gravam); os nomes como cada app publica (sem o <app>_ da frente)
NAMES = {
    "gerencia": ("resumo agora lancamentos comparar_meses fora_do_padrao previsao_mes indicadores conta_de_luz cambio projecao "
                 "contas_a_pagar investimentos cadastros bancos_do_brasil faturas_do_email beneficios metas gastos_mes assinaturas "
                 "oportunidades dicas ler_arquivo identificar_beneficios horas conferir_agora procurar_beneficios beneficios_sozinho "
                 "depreciacao salario_por_hora mes_fecha cotas",
                 "fazer_backup lancar editar_lancamento alterar_lancamentos apagar_lancamento marcar_pago atualizar_investimento "
                 "transferir_investimento apagar_investimento novo_investimento ajustar_saldo lancar_fatura_do_email "
                 "ignorar_fatura_do_email editar_fixo encerrar_fixo usar_beneficio novo_beneficio editar_beneficio nova_meta editar_meta "
                 "novo_programa_milhas atualizar_milhas nova_categoria editar_categoria editar_banco regra_remetente dispensar_dica "
                 "lancar_horas apagar_horas nao_trabalhei avisos_do_que_vence novo_banco novo_fixo"),
    "economia": ("lista indicadores agora preco escolher_marca avaliar_produto historico_precos cep combustivel carrinho ofertas "
                 "promocoes roteiro cupons reposicao ler_arquivo lojas buscar_agora opcoes clube cotas preco_bom reclame_aqui",
                 "por_na_lista por_acabando tirar_da_lista comprei repor repor_dias reposto mudar_item nova_lista guardar_cupom mudar_loja "
                 "mudar_opcoes esconder_oferta nunca_mostrar desconto_loja escolher_loja apagar_cupom tirar_da_reposicao editar_lista "
                 "fazer_backup"),
    "inventario": ("resumo agora indicadores buscar_itens novidades ver_item anexos ler_arquivo avaliar pareceres recursos fipe "
                   "tarefas_do_item vendas amados_e_odiados opcoes buscar_recursos avaliar_varios preco_mercado cotas apagados",
                   "cadastrar_itens editar_item mover_itens alterar_itens conferir_novidades criar_tarefa_do_item concluir_tarefa_do_item "
                   "apagar_item novo_comodo comprei substituir_consumivel substituir_por_foto arquivar_consumivel gosto_consumivel "
                   "odiar_marca editar_comodo categoria cadastrar_por_foto anexar_foto apagar_pesquisa por_a_venda marcar_vendido "
                   "desfazer_venda receber_venda apagar_vendido duplicar_item tirar_fotos ordenar_comodos mudar_opcoes apps_novidades "
                   "apps_computador juntar_itens trazer_de_volta fazer_backup"),
    "cronologia": ("resumo agenda cadastros placar ler_arquivo ferias calendarios opcoes recompensas avisos pessoas anexos indicadores "
                   "feriados agora rotinas_esquecidas apagados voos cotas informacoes_medicas",
                   "criar_compromisso editar_compromisso apagar_compromisso marcar_feito pular mudar_dia dar_pontos definir_premio "
                   "premio_entregue alterar_rotinas mudar_extrato demeritos mudar_calendario mudar_opcoes levar_para_resolvia "
                   "trazer_tarefas trazer_de_volta copias_antigas gerenciar_voo remedio_em_casa fazer_backup"),
    "resolvia": ("resumo tarefas repeticoes pontos ler_arquivo comece_por_aqui relatorio opcoes anexos agora indicadores por_pessoa",
                 "criar_tarefa editar_tarefa concluir_tarefa apagar_tarefa anexar_foto nova_lista editar_lista alterar_tarefas "
                 "apagar_tarefas mudar_opcoes tirar_fotos apagar_repeticoes fazer_backup"),
    "memoria": ("resumo buscar ler_bloco ler_folha ler_arquivo opcoes agora lembretes_hoje indicadores",
                "nova_folha acrescentar editar_folha adicionar_link apagar_folha novo_bloco editar_bloco nova_categoria apagar_bloco "
                "editar_categoria marcar_no_agora alterar_blocos mudar_opcoes fazer_backup mandar_ao_notebook"),
    "odisseia": ("resumo agora buscar ver lista_pronta sugerir lendo buscar_livro proximo_episodio opcoes graficos indicadores novidades biblioteca precos cotas",
                 "adicionar adicionar_colecao marcar marcar_varios categoria apagar_varios apagar mudar_opcoes atualizar_titulo "
                 "desfazer_apagar fazer_backup"),
}
ATTACHMENT = {"ler_arquivo", "cadastrar_por_foto", "anexar_foto", "substituir_por_foto"}
OPTIONAL_ATTACHMENT = {("resolvia", "criar_tarefa")}
FILLER = ("Descrição de teste do tamanho das de verdade: o que a ferramenta lê ou muda, os campos que aceita, o que devolve e "
              "quando usar, com os exemplos que o app costuma dar para a IA escolher certo entre as parecidas. ") * 3


def test_catalog():
    """{app: {nome, assunto, instrucoes, ferramentas}} com os nomes de verdade e as descrições de enchimento."""
    out = {}
    for k, name, subject in A.FAMILY:
        le, writes = NAMES[k]
        fs = []
        for n, g in [(n, False) for n in le.split()] + [(n, True) for n in writes.split()]:
            f = {"nome": n, "titulo": n.replace("_", " ").capitalize(), "descricao": f"{n.replace('_', ' ').capitalize()}. {FILLER}",
                 "entrada": {"type": "object", "properties": {"texto": {"type": "string", "description": "Um campo de teste."}},
                             "additionalProperties": False},
                 "grava": g, "apaga": g and n.startswith("apagar")}
            if n in ATTACHMENT:
                f["anexo"] = IMAGE_LIST
            if (k, n) in OPTIONAL_ATTACHMENT:
                f.update(anexo=IMAGE_LIST, anexo_opcional=True)
            fs.append(f)
        out[k] = {"nome": name, "assunto": subject, "instrucoes": f"{name}: dicas de teste.", "ferramentas": fs}
    return out


RESULTS = {
    "gerencia_resumo": "Caixa: R$ 3.210,40 (Banco Sol R$ 2.100,40; Banco Coral R$ 1.110,00). Investido: R$ 12.000,00. Vencem em 7 dias: 2 contas, R$ 287,30.",
    "gerencia_previsao_mes": "Previsão do mês: gasto de R$ 6.900,00 contra a média de R$ 6.400,00 (8% acima).",
    "gerencia_contas_a_pagar": "3 contas: Luz R$ 187,40 (dia 15), Internet R$ 99,90 (dia 20), Cartão Banco Sol R$ 1.230,00 (dia 22).",
    "gerencia_comparar_meses": "Mercado: R$ 812,40 este mês contra R$ 690,10 no mesmo ponto do mês anterior (+18%).",
    "gerencia_gastos_mes": "Gastos do mês: Mercado R$ 812,40; Farmácia R$ 120,00; Luz R$ 187,40.",
    "inventario_buscar_itens": "1 item: Furadeira (Garagem), código I-0042.",
    "economia_promocoes": "2 itens da lista em oferta: Arroz 5 kg no Mercado Solaris R$ 22,90 (antes R$ 27,50); Café 500 g no Mercado Lume R$ 14,99.",
    "economia_preco": "Arroz 5 kg: Mercado Solaris R$ 22,90 (busca de hoje), Mercado Lume R$ 25,40.",
    "economia_historico_precos": "Arroz 5 kg: hoje R$ 22,90; média de 30 dias R$ 26,10; menor R$ 22,90.",
    "cronologia_agenda": "Ana: dentista em 18/12 às 14:30. Beto: reunião da escola em 19/12 às 19:00.",
    "resolvia_tarefas": "Tarefas: Ana: Comprar presente da Carla (prazo 20/12). Beto: Trocar a lâmpada da sala. Carla: Ligar para o Davi.",
    "correria_indicadores_da_casa": json.dumps({"apps": [{"app": "gerencia", "itens": [{"id": "renda_comprometida_pct", "titulo": "Renda comprometida",
                                                                                           "valor": 74, "unidade": "%", "sinal": "ruim"}]},
                                                         {"app": "resolvia", "itens": [{"id": "atrasadas", "titulo": "Atrasadas", "valor": 5, "sinal": "ruim"}]}]},
                                               ensure_ascii=False),
}


def result(fid, args):
    return RESULTS.get(fid) or f"{fid}: nada para mostrar agora (dados de teste)."


class FakeApps:
    """O apps.Apps com o catálogo à mão: os desligados ficam fora da lista e os fora do ar não respondem."""

    def __init__(self, catalog, disabled=(), is_offline=(), response=result):
        self.cat, self._off, self.outside, self.response, self.calls = catalog, set(disabled), set(is_offline), response, []

    def item_list(self, force=False):
        return [{"app": k, "nome": c["nome"], "assunto": c["assunto"], "rota": "", "ferramentas": "/api/integracao/ferramentas",
                 "url": "http://teste", "ip_url": "", "chave": "x", "versao": "", "recursos": {}, "anexos": [], "anexos_max": 1}
                for k, c in self.cat.items() if k not in self._off]

    def disabled(self):
        return [{"app": k, "nome": n, "assunto": s} for k, n, s in A.FAMILY if k in self._off]

    def tools(self, app, cache=60):
        if app["app"] in self.outside:
            raise A.AppError(f"Não consegui falar com o {app['nome']} (teste).")
        c = self.cat[app["app"]]
        return {"instrucoes": c["instrucoes"], "ferramentas": c["ferramentas"]}

    def use(self, app, name, arguments, person, client, timeout=60, attachment=None, attachments=None):
        fid = f"{app['app']}_{name}"
        self.calls.append((fid, arguments))
        return self.response(fid, arguments)

    def ask(self, app, text, history_log, person, **k):
        return f"{app['nome']}: resposta de teste."


class FakeHome:
    def use(self, name, args, person):
        return f"casa_{name}: feito (teste)."


def tools(catalog=None, disabled=(), is_offline=(), own=(), response=result):
    """Um ferramentas.Ferramentas com a família de mentira, a casa e as ferramentas daqui (proprias: [(definição, função)])."""
    apps = FakeApps(catalog or test_catalog(), disabled, is_offline, response)
    home = FakeHome()
    tool_def = F.Tools(apps, lambda *a: None, home=lambda: home, own=list(own))
    return tool_def


def all_from_agent(tool_def, channel="correria"):
    """As ferramentas que o ia.Agente junta às dos apps (a pesquisa só fora do WhatsApp, e a de lembrar)."""
    return tool_def.every_one() + ([] if channel == "whatsapp" else [ia.RESEARCH]) + [ia.REMEMBER]


NOTE_NO = "(Não fiz a mudança que você propôs. Refaça pelo que eu disse; se precisar, leia o arquivo de novo.)"


def build(q, tool_def):
    """A pergunta como o server.py manda ao ia.Agente: (o histórico, o anexo, o foco). Uma etapa de ronda vira o pedido da etapa."""
    hist = [dict(m) for m in q.get("antes") or []]
    focus = set()
    text = q["pergunta"]
    if q.get("ronda"):
        r = q["ronda"]
        e = rounds.stage_of(r["ronda"], r["etapa"])
        text = rounds.request(r["ronda"], r["etapa"], r.get("onde") or "", tool_def.every_one(), 1, 4)
        focus = {e["app"]}
    if q.get("pendente"):
        text = f"{text}\n{NOTE_NO}"
    hist.append({"papel": "eu", "texto": text})
    attachment = [{"tipo": q["foto"], "nome": "foto.jpg", "b64": "data:image/jpeg;base64,/9j/"}] if q.get("foto") else None
    return hist, attachment, focus


def questions():
    with open(QUESTIONS, encoding="utf-8") as f:
        return json.load(f)["perguntas"]

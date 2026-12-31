"""As ferramentas do GerencIA para o CorrerIA e a Conversa: os nomes, os argumentos e o que cada uma diz à IA."""

from shared import paging
from services import calc
from ai import chat
from services import financing
from services import investment_tax
from services import cash_or_installments
from services import refund
from services import emergency_fund
from services import due_notices
from services.number_options import NUMBERS


MAX_PERIOD = 3660  # dias de uma busca de lançamentos: dez anos
MAX_LIST = 1000
INV_KINDS = {  # tipo: (nome, indexador, taxa, liquidez) — os padrões do app (TIPOS na tela), menos os bens
    "cdb": ("CDB", "cdi_pct", 100, "vencimento"), "lci": ("LCI/LCA", "cdi_pct", 90, "vencimento"),
    "tesouro": ("Tesouro", "selic_mais", 0, "diaria"), "poupanca": ("Poupança", "poupanca", 0, "diaria"),
    "caixinha": ("Caixinha", "cdi_pct", 100, "diaria"), "fundo": ("Fundo", "cdi_pct", 100, "diaria"),
    "acoes": ("Ações", "estimado", 10, "diaria"), "fii": ("Fundo imobiliário", "estimado", 10, "diaria"), "ouro": ("Ouro", "estimado", 10, "diaria"),
    "dinheiro": ("Dinheiro", "parado", 0, "diaria"), "previdencia": ("Previdência", "cdi_pct", 95, "vencimento"),
    "outro": ("Outro", "pre", 12, "vencimento"),
}
INDEXERS = {"cdi_pct": "% do CDI", "cdi_mais": "CDI + taxa ao ano", "pre": "prefixado (taxa ao ano)", "ipca_mais": "IPCA + taxa ao ano",
               "selic_mais": "Selic + taxa ao ano", "poupanca": "poupança", "estimado": "estimado (taxa ao ano)", "parado": "sem rendimento"}
BANK_COLORS = ["#62B5FF", "#B99BFF", "#4ED3A6", "#FFA23E", "#FF77A9", "#F2C14E", "#FF8A65", "#3CCBDA", "#FF5A4F", "#8F9BFF", "#8BD45F", "#B5B9C2"]  # A paleta da família
INSTRUCTIONS = ("GerencIA: as finanças da casa (caixa, contas a pagar, cartões e faturas, investimentos e patrimônio). Valores em "
              "reais e datas no formato AAAA-MM-DD. Comece por gerencia_resumo; os ids que ele mostra servem nas outras "
              "ferramentas. Uma conta que já está em contas a pagar (fixo ou fatura) se paga com gerencia_marcar_pago, não se "
              "lança de novo. O que espera a conferência (as faturas do e-mail, as fotos e os PDFs do WhatsApp, as compras do cartão e o "
              "extrato dos bancos) está em gerencia_faturas_do_email. Antes de gravar, diga à pessoa o que vai ser feito.")


class ToolError(ValueError):
    pass


def _obj(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


_DATA = {"type": "string", "description": "AAAA-MM-DD"}
# O Aplicado em e o Imposto de renda da ficha do investimento
_TAX = {"aplicado_em": {"type": "string", "description": "AAAA-MM-DD: o dia da aplicação ou da emissão. Em LCI e LCA, ele decide o imposto."},
        "aliquota": {"type": "number", "minimum": 0, "maximum": investment_tax.MAX_RATE, "description": "Só se a pessoa disser outra: a alíquota do imposto de renda, em %. Sem ela, vale a da tabela."}}
# O O que é e o Site do formulário, também pela IA. De qual cartão da conta o benefício vem (a sala VIP do crédito), como o Quais cartões da
# tela
_BEN_CARDS = {"type": "array", "items": {"type": "string", "enum": ["debito", "credito"]},
                "description": "Só com a origem num banco: de quais cartões da conta vem (debito, credito); vazio, nenhum."}
_ASSET_WARRANTY = {"type": "integer", "minimum": 1, "maximum": 600,
                 "description": "Só numa garantia estendida de um cartão: até quantos meses ela soma à do fabricante (padrão 12). O InventarIA usa."}
_ASSET_DESC = {"type": "string", "description": "O que é, para que serve e como usar, em uma ou duas frases (até 200 letras), como "
                                              "«Saldo da carteira do Google Play para comprar apps, jogos e assinaturas na loja»."}
_SITE_BEN = {"type": "string", "description": "O site oficial (https://…), se souber; vazio tira."}
_ID = {"type": "string", "description": "O id do lançamento (de gerencia_lancamentos, gerencia_resumo ou gerencia_contas_a_pagar)."}
# O Abate no imposto, no lançamento e no fixo
_REFUND_ACTIONS = ("marcar", "pedi", "caiu", "nao_volta", "reabrir", "tirar")
_DIVIDE = {"dividir_com": {"type": "string", "description": "Só numa despesa, com o Dividir gastos ligado: o nome de quem divide; vazio tira a divisão."},
           "parte_de_quem_divide": {"type": "string", "description": "Com o dividir_com: metade (padrão), tudo ou o valor em reais."},
           "quem_pagou": {"type": "string", "description": "Com o dividir_com: só se não foi a pessoa da conta."}}
_WRITE_OFF = {"abate_no_imposto": {"type": "boolean", "description": "Só numa despesa de Saúde ou de Educação: entra no relatório do Imposto de renda. O CPF ou CNPJ de quem recebeu, só na tela."},
          "gasto_de": {"type": "string", "description": "Com o abate_no_imposto: de quem é o gasto (quem se tratou ou estudou)."}}
_FREE = {"teste_gratis": {"type": "boolean", "description": "Só num gasto: a pessoa está no teste grátis, e a data é o dia em que ele acaba e a primeira cobrança. "
                                                             "O GerencIA avisa 3 dias antes e na véspera. false: a pessoa vai ficar com a assinatura."},
           "link_para_cancelar": {"type": "string", "description": "Com o teste_gratis: o endereço da página para cancelar."}}
_FDS = {"type": "string", "enum": ["mantem", "seguinte", "anterior"],
        "description": "Se o dia cai num sábado, domingo ou feriado nacional: mantem (o dia mesmo, o padrão), seguinte (o dia útil "
                       "seguinte) ou anterior (o dia útil anterior)."}
_CAT_LIMIT = {"type": "number", "minimum": 0, "description": "O Limite por mês da categoria de gasto, em reais: o Agora avisa quando os gastos chegam perto dele."}
_CAT_WARNS = {"type": "integer", "minimum": 1, "maximum": 100, "description": "Com quantos % do Limite por mês o Agora avisa (90 de início)."}
# Em que gasto a categoria conta nos indicadores do CorrerIA (o orçamento × realizado com o EconomIA)
_INDICATOR = {"type": "string", "enum": ["automatico", "mercado", "farmacia", "combustivel", "nenhum"],
              "description": "Em que gasto a categoria conta nos indicadores do CorrerIA: automatico (pelo nome da categoria e, senão, "
                             "pela descrição do gasto), mercado, farmacia, combustivel ou nenhum."}
_RECURRING = {"type": "string", "description": "O id do fixo (r-...; em gerencia_cadastros) ou o de um mês dele (v:r-...:AAAA-MM)."}
TOOLS = [
    {"nome": "resumo", "titulo": "Resumo das finanças", "grava": False,
     "descricao": "Visão geral de hoje: contas no banco e cartões, saldo do caixa e o movimento do mês, contas a pagar (atrasadas "
                  "e dos próximos 45 dias), lançamentos dos últimos 45 dias, fixos, investimentos, patrimônio e as categorias. "
                  "Comece por aqui: os ids servem nas outras ferramentas.",
     "entrada": _obj({})},
    {"nome": "agora", "titulo": "O que vale agora", "grava": False,
     "descricao": "Em poucas linhas, o que precisa de atenção agora: as contas atrasadas, as que vencem hoje e nos próximos 3 dias, "
                  "os dias sem horas (com o Salário por hora ligado), "
                  "os avisos da Agora (faturas para conferir, investimento que vence, valores sem atualizar) e os sinais vermelhos "
                  "dos Gráficos (renda comprometida, mês no vermelho, cartão perto do limite). Para os ids e os "
                  "detalhes, use gerencia_resumo ou gerencia_contas_a_pagar.",
     "entrada": _obj({})},
    {"nome": "lancamentos", "titulo": "Buscar lançamentos", "grava": False,
     "descricao": "Gastos e recebimentos de um período (pela data da compra ou do recebimento), com os totais e os gastos por "
                  "categoria. Os fixos que ainda não foram lançados entram também (o id começa com v:). Sem período, o mês atual.",
     "entrada": _obj({"de": _DATA, "ate": _DATA,
                      "busca": {"type": "string", "description": "Parte da descrição ou da observação."},
                      "categoria": {"type": "string", "description": "Id ou nome da categoria."},
                      "tipo": {"type": "string", "enum": ["despesa", "receita"]},
                      "conta": {"type": "string", "description": "Id ou nome do banco/conta."},
                      "limite": {"type": "integer", "minimum": 1, "maximum": MAX_LIST, "description": "Padrão: 200."}, **paging.FIELD})},
    {"nome": "comparar_meses", "titulo": "Comparar meses", "grava": False,
     "descricao": "Os gastos por categoria de um mês contra outro (sem mês, o atual contra o anterior), com o que mais subiu "
                  "primeiro. No mês atual, os dois vão só até o dia de hoje, para a comparação ser justa.",
     "entrada": _obj({"mes": {"type": "string", "description": "AAAA-MM. Padrão: o mês atual."},
                      "com": {"type": "string", "description": "AAAA-MM. Padrão: o mês anterior ao primeiro."}})},
    {"nome": "fora_do_padrao", "titulo": "Gastos fora do padrão", "grava": False,
     "descricao": "O que foge do costume nos gastos deste mês, sem IA: o que veio mais caro que a média dos 3 meses anteriores, o "
                  "lançamento que parece repetido (mesma descrição, valor e dia) e a compra grande que não é de costume. A primeira "
                  "linha diz quantos.",
     "entrada": _obj({})},
    {"nome": "previsao_mes", "titulo": "Previsão do mês", "grava": False,
     "descricao": "Como o mês deve fechar, sem IA: se vai sobrar ou faltar dinheiro no fim do mês (o que entra menos o que sai, com o "
                  "dia a dia que ainda deve vir), e quanto a casa deve gastar: o que já saiu, o que já está marcado até o fim do mês "
                  "(fixos, parcelas e contas lançadas) e o dia a dia, pela média dos últimos meses; com a média deles para comparar.",
     "entrada": _obj({})},
    # o estudo dos gráficos dos apps: o CorrerIA monta os gráficos da casa e analisa a pedido
    {"nome": "indicadores", "titulo": "Indicadores e gráficos", "grava": False,
     "descricao": "A fonte para os pedidos de análise, «como estamos», «o que piorou» e «o que melhorou» nas finanças, sem IA, em "
                  "JSON: os números que importam agora, cada um com o sinal (ruim, bom ou neutro): a renda comprometida com fixos, "
                  "parcelas e assinaturas (%), como o mês deve fechar (R$), quanto sobrou da renda no mês passado (%), o uso do "
                  "limite do cartão mais usado (%) e quantas categorias de gasto subiram; os gastos de mercado, farmácia e "
                  "combustível mês a mês (12 meses, e de quais categorias vêm); o saldo em caixa previsto dos próximos 14 dias. "
                  "Com graficos: true, também os números de cada gráfico da tela Gráficos, para escrever a análise.",
     "entrada": _obj({"graficos": {"type": "boolean", "description": "true: junta os números de cada gráfico (para uma análise)."},
                      "ano": {"type": "integer", "description": "Só o resumo daquele ano, como 2026."},
                      "dinheiro": {"type": "boolean", "description": "Com o ano: true traz também os valores em reais."}})},
    {"nome": "cotas", "titulo": "Limites das integrações", "grava": False,
     "descricao": "Quanto da cota gratuita das APIs configuradas no GerencIA já foi usado (brapi.dev).",
     "entrada": _obj({})},
    {"nome": "conta_de_luz", "titulo": "Conta de luz pelo consumo", "grava": False,
     "descricao": "Quanto a conta de luz deste mês já deu até hoje e a projeção do mês inteiro, pelo medidor de energia do Home "
                  "Assistant ligado a um fixo (Mais › Configurações › Integrações › Conta de luz); a bandeira do mês; e, com a comparação "
                  "ligada lá, se a luz por horário (a tarifa branca) compensa. Só lê.",
     "entrada": _obj({})},
    {"nome": "cambio", "titulo": "Câmbio do Banco Central", "grava": False,
     "descricao": "A cotação de hoje do dólar, do euro e da libra (a PTAX de venda do Banco Central). Com valor e moeda, "
                  "converte para reais; com moeda BRL e para (USD, EUR ou GBP), de reais para a moeda. É a taxa de referência: "
                  "no cartão ou na conta global sai um pouco diferente (a cotação do banco e o IOF, que a resposta diz).",
     "entrada": _obj({"valor": {"type": "number", "exclusiveMinimum": 0},
                      "moeda": {"type": "string", "enum": ["USD", "EUR", "GBP", "BRL"], "description": "A moeda do valor."},
                      "para": {"type": "string", "enum": ["USD", "EUR", "GBP"], "description": "Só com moeda BRL: para qual converter."}})},
    {"nome": "projecao", "titulo": "Projeção dos investimentos", "grava": False,
     "descricao": "Quanto os seus investimentos viram daqui a tantos meses, com a taxa de hoje de cada um, antes do IR (a projeção "
                  "da tela); com aporte_mensal, soma o que você põe todo mês, rendendo pela taxa média. Sem os bens e sem o dinheiro "
                  "de outras pessoas.",
     "entrada": _obj({"meses": {"type": "integer", "minimum": 1, "maximum": 480, "description": "Padrão: 12."},
                      "aporte_mensal": {"type": "number", "minimum": 0, "description": "Quanto entra por mês (opcional)."}})},
    {"nome": "contas_a_pagar", "titulo": "Contas a pagar", "grava": False,
     "descricao": "Contas, fixos e faturas de cartão a pagar (e as já pagas) num período, com todas as atrasadas, por mais velhas que sejam. "
                  "Sem período, de hoje a 45 dias. O id serve em gerencia_marcar_pago.",
     "entrada": _obj({"de": _DATA, "ate": _DATA})},
    {"nome": "investimentos", "titulo": "Investimentos", "grava": False,
     "descricao": "Cada investimento (e bem) com o valor de hoje, o rendimento, o vencimento, a liquidez, o imposto de renda e de quem é; os "
                  "totais do patrimônio; e a regra do imposto de cada tipo.",
     "entrada": _obj({})},
    {"nome": "procurar_fundo", "titulo": "Procurar um fundo de investimento", "grava": False,
     "descricao": "Acha um fundo de investimento pelo nome ou pelo CNPJ, na lista da CVM: o CNPJ e, se tiver, a subclasse, para cadastrar com "
                  "gerencia_novo_investimento. Só a lista vem da internet: o que a pessoa tem não sai.",
     "entrada": _obj({"nome": {"type": "string", "description": "Palavras do nome ou o CNPJ, com 3 letras ou números no mínimo."}}, ["nome"])},
    {"nome": "cadastros", "titulo": "Cadastros", "grava": False,
     "descricao": "Contas de banco (com o cartão de crédito: dia de fechamento e de vencimento), categorias, bancos (com o código "
                  "oficial), fixos (o fim_de_semana: no sábado, domingo ou feriado nacional, o dia útil seguinte ou o anterior), as "
                  "pessoas dos investimentos de terceiros, os tipos de investimento e os rendimentos aceitos.",
     "entrada": _obj({})},
    {"nome": "bancos_do_brasil", "titulo": "Bancos do Brasil (lista oficial)", "grava": False,
     "descricao": "Procura na lista oficial dos bancos (a da BrasilAPI) pelo nome, pelo código (260, 001) ou pelo ISPB (8 dígitos): "
                  "o código, o nome, o nome oficial, o ISPB e se já está cadastrado aqui. Serve para saber de qual banco é um código "
                  "visto num extrato, boleto ou PIX.",
     "entrada": _obj({"busca": {"type": "string", "description": "O nome, o código ou o ISPB."}}, ["busca"])},
    {"nome": "faturas_do_email", "titulo": "Faturas do e-mail para conferir", "grava": False,
     "descricao": "As faturas, contas e recibos que chegaram por e-mail (ou por foto e PDF pelo WhatsApp), foram lidos pela IA do "
                  "GerencIA e esperam a conferência (o aviso Fatura do e-mail para conferir), mais as compras do cartão pelo aviso do banco e o "
                  "extrato dos bancos pelo Open Finance: de quem, o assunto, quando chegou e cada "
                  "linha lida (o número, a descrição, o valor, a data, a categoria, a conta, se vai para um fixo e se parece já lançada). "
                  "Diz também quantos avisos do banco o GerencIA não entendeu; o texto deles só a pessoa vê, no Agora. "
                  "Use para \"tem e-mail para revisar?\", \"chegou alguma fatura?\".",
     "entrada": _obj({})},
    # Mais › Benefícios e as Oportunidades, só leitura
    {"nome": "beneficios", "titulo": "Benefícios e milhas", "grava": False,
     "descricao": "Mais › Benefícios: cada benefício (sala VIP, crédito, cupom, vantagem) com o que sobra no período e até quando; "
                  "as milhas de cada pessoa (o saldo de hoje, o nível, o que vence e as trocas que já dão); e as oportunidades dos "
                  "benefícios (o que falta para o próximo nível ou para ganhar mais). "
                  "Use para \"quantas salas VIP eu tenho?\", \"minhas milhas vencem?\".",
     "entrada": _obj({})},
    # O andamento de cada oportunidade dos benefícios, em números
    {"nome": "metas", "titulo": "Metas dos benefícios", "grava": False,
     "descricao": "Mais › Benefícios › Oportunidades: o que falta para ganhar mais (investindo na conta, gastando pela conta, mudando "
                  "de plano, o próximo nível das milhas), cada uma com quanto tem, quanto pede, quanto falta, a porcentagem e se já dá. "
                  "Use para \"quanto falta para a sala VIP?\", \"já dá a anuidade grátis?\".",
     "entrada": _obj({})},
    # Os gastos do mês por categoria e as assinaturas, em números
    {"nome": "gastos_mes", "titulo": "Gastos do mês por categoria", "grava": False,
     "descricao": "Os gastos de um mês por categoria, como o gráfico Por categoria do Caixa: pela data da compra (a compra no cartão "
                  "conta uma vez, não de novo na fatura), com os fixos que ainda não foram lançados e sem os ajustes de saldo; da "
                  "maior para a menor, até 12, e o total do mês. Sem mês, o atual. Use para \"quanto gastei este mês?\", \"onde "
                  "mais gastei em outubro?\".",
     "entrada": _obj({"mes": {"type": "string", "description": "AAAA-MM. Padrão: o mês atual."}})},
    {"nome": "assinaturas", "titulo": "Assinaturas", "grava": False,
     "descricao": "As assinaturas da casa que estão nos fixos de despesa e valem agora (as da categoria Assinaturas e as que o GerencIA "
                  "reconhece pelo nome, como nas dicas de economia e nas promoções): quanto cada uma custa por mês (a anual dividida "
                  "por 12), o dia da cobrança e o plano, quando o GerencIA sabe, da mais cara para a mais barata, e o total por mês. "
                  "Use para \"quanto gasto com assinaturas?\".",
     "entrada": _obj({})},
    {"nome": "imposto_de_renda", "titulo": "Gastos que abatem no imposto", "grava": False,
     "descricao": "Os gastos de saúde e de educação já pagos que a casa marcou como Abate no imposto, de um ano, por pessoa: quanto abate, "
                  "quanto falta para o limite da educação e de quem falta o CPF ou CNPJ. Sem ano, o da próxima declaração. Diga sempre "
                  "de que ano é a regra e a página da Receita. Para marcar um gasto, gerencia_editar_lancamento com abate_no_imposto.",
     "entrada": _obj({"ano": {"type": "integer", "minimum": 2000, "maximum": 2100, "description": "O ano dos gastos (não o da declaração)."}})},
    {"nome": "contas_do_ano", "titulo": "Quanto guardar para as contas do ano", "grava": False,
     "descricao": "As contas que não vencem todo mês (IPVA, IPTU, seguro, matrícula): quanto guardar por mês, quanto já está guardado, "
                  "as próximas com a data e quanto falta de cada uma. Use para \"quanto preciso guardar para o IPVA?\".",
     "entrada": _obj({})},
    {"nome": "reserva", "titulo": "Quantos meses a reserva cobre", "grava": False,
     "descricao": "Quantos meses a casa vive só com o que dá para sacar na hora, se a renda parar: a reserva, o gasto de um mês e quanto falta para a meta. "
                  "Use para \"a minha reserva dá para quanto tempo?\".",
     "entrada": _obj({})},
    {"nome": "financiamentos", "titulo": "Financiamentos, e se vale antecipar", "grava": False,
     "descricao": "Quanto falta do financiamento da casa, do carro ou do empréstimo, quantas parcelas, a próxima, quando acaba e quanto ainda é de juros. "
                  "Com antecipar, diz quantas parcelas corta (ou para quanto a parcela cai), quanto economiza e quanto o mesmo dinheiro renderia investido. "
                  "Não grava nada. O número oficial é o do banco: seguros, taxas e correção ficam fora.",
     "entrada": _obj({"financiamento": {"type": "string", "description": "O nome ou o id; vazio: todos."},
                      "antecipar": {"type": "number", "exclusiveMinimum": 0, "description": "Quanto a pessoa pensa em antecipar, em reais."},
                      "corta": {"type": "string", "enum": ["parcelas", "valor"], "description": "parcelas (padrão): acaba antes. valor: a parcela fica menor."}})},
    {"nome": "avista_ou_parcelado", "titulo": "À vista ou parcelado", "grava": False,
     "descricao": "Diz se uma compra sai melhor à vista ou parcelada, com o que o dinheiro da casa renderia até pagar as parcelas, e se à vista o mês "
                  "fecha no vermelho. Não lança nada. Use para \"1.850 à vista ou 10 de 200?\".",
     "entrada": _obj({"preco_a_vista": {"type": "number"}, "parcelas": {"type": "integer", "minimum": cash_or_installments.TIMES[0], "maximum": cash_or_installments.TIMES[1]},
                      "valor_da_parcela": {"type": "number"}, "total_parcelado": {"type": "number", "description": "Quando a pessoa disser o total, no lugar do valor da parcela."}},
                     ["preco_a_vista", "parcelas"])},
    {"nome": "acerto", "titulo": "Quem deve a quem", "grava": False,
     "descricao": "O Acerto dos gastos divididos da casa: quem deve, a quem, quanto e de quais gastos. Use para \"quanto o Beto me deve?\". "
                  "Para dividir um gasto, dividir_com em gerencia_lancar ou gerencia_editar_lancamento.",
     "entrada": _obj({})},
    {"nome": "cofrinhos", "titulo": "Cofrinhos das crianças", "grava": False,
     "descricao": "Quanto cada criança tem guardado, o que ela quer comprar, quanto falta e o que entrou e saiu. O dinheiro não é da casa: não entra no Caixa nem no patrimônio.",
     "entrada": _obj({"pessoa": {"type": "string", "description": "De quem; vazio: todos."}})},
    {"nome": "reembolsos", "titulo": "Reembolsos que faltam cair", "grava": False,
     "descricao": "Os gastos que a pessoa vai pedir de volta ao plano de saúde, à empresa ou a alguém: o que falta pedir, o que já foi pedido e há quantos "
                  "dias, se passou do prazo, quanto falta cair e as entradas que podem ser cada reembolso. Use para \"o plano já devolveu a consulta?\".",
     "entrada": _obj({"fechados": {"type": "boolean", "description": "true: também os que já voltaram e os que não vão voltar."}})},
    {"nome": "oportunidades", "titulo": "Oportunidades de investimento e assinaturas em promoção", "grava": False,
     "descricao": "Mais › Oportunidades: os títulos do Tesouro Direto e as ofertas das páginas dos bancos cadastrados, com o equivalente "
                  "em CDB, se passam do que a casa quer e como ficam perto dos investimentos dela (as que passam primeiro); e as "
                  "assinaturas de vídeo, música e jogos em promoção nos aparelhos da casa. Use para \"tem algum investimento bom?\", "
                  "\"alguma assinatura em promoção?\".",
     "entrada": _obj({"so_as_que_passam": {"type": "boolean", "description": "Só as que passam do que a casa quer (sem as outras do Tesouro)."}})},
    # As Dicas da tela
    {"nome": "dicas", "titulo": "Dicas de economia", "grava": False,
     "descricao": "As dicas de economia das assinaturas da casa (as que o GerencIA achou nos fixos e nas faturas): quanto sobra por ano "
                  "pagando o plano anual, com o preço conferido na página oficial, e as assinaturas que ele acompanha. Só lê o que "
                  "já foi conferido. Use para \"onde dá para economizar?\".",
     "entrada": _obj({})},
    # A foto ou o PDF da conversa, lido pela IA daqui (o CorrerIA manda o arquivo em anexo, fora dos argumentos)
    {"nome": "ler_arquivo", "titulo": "Ler a foto ou o PDF", "grava": False, "anexo": ["image/jpeg", "image/png", "application/pdf"],
     "descricao": "Lê as fotos, os prints ou os PDFs que a pessoa mandou (todos da mensagem) e devolve o que achou, sem gravar nada. o_que lancamentos (padrão): "
                  "os gastos, os recebimentos e os investimentos de uma nota, um comprovante ou uma fatura. o_que beneficios: um saldo, "
                  "um crédito, um vale, um cupom ou os benefícios de um cartão ou plano. Depois, proponha a mudança com gerencia_lancar, "
                  "gerencia_novo_beneficio ou a que couber.",
     "entrada": _obj({"o_que": {"type": "string", "enum": ["lancamentos", "beneficios"]}})},
    # O Identificar benefícios dos cartões de Mais › Benefícios (o mesmo do Editar banco)
    {"nome": "identificar_beneficios", "titulo": "Identificar os benefícios de um cartão", "grava": False,
     "descricao": "A IA daqui pesquisa o que um cartão ou uma conta dá (salas VIP, seguros, milhas), pelo banco e pelo nível que "
                  "estão no GerencIA, sem gravar nada. conta: o nome do banco, ou «Banco · Pessoa». Depois, proponha "
                  "gerencia_novo_beneficio para cada um, com a origem.",
     "entrada": _obj({"conta": {"type": "string"}}, ["conta"])},
    # O Salário por hora (as que gravam ficam com as outras dele, mais abaixo)
    {"nome": "horas", "titulo": "Horas trabalhadas", "grava": False,
     "descricao": "O Salário por hora: as horas lançadas no mês (com o id de cada linha), a média por dia útil, a previsão do mês "
                  "e quanto vai no salário, que entra no mês seguinte; e os dias sem horas e os marcados com Não trabalhei. Sem mês, o de agora.",
     "entrada": _obj({"mes": {"type": "string", "description": "AAAA-MM. Padrão: o mês de agora."}})},
    # O que o manual (o DOCS.md) diz, sem IA
    {"nome": "como_usar", "titulo": "Como usar o GerencIA", "grava": False,
     "descricao": chat.MANUAL.description(),
     "entrada": _obj({"pergunta": {"type": "string", "description": "O que a pessoa quer fazer, nas palavras dela."}}, ["pergunta"])},
    {"nome": "conferir_agora", "titulo": "Conferir agora", "grava": True,
     "descricao": "Manda o GerencIA conferir de novo, agora, em segundo plano (os botões Conferir e Atualizar da tela): o_que dicas (os preços "
                  "das assinaturas), oportunidades (as taxas e as ofertas de investimento), promocoes (as assinaturas em promoção), cotacoes "
                  "(os papéis da bolsa) ou faturas (procurar faturas no e-mail). O resultado aparece depois, na ferramenta de leitura de cada um.",
     "entrada": _obj({"o_que": {"type": "string", "enum": ["dicas", "oportunidades", "promocoes", "cotacoes", "fundos", "faturas"]}}, ["o_que"])},
    # O Procurar de todos de Mais › Benefícios (Benefícios de Cartões e Benefícios Gerais)
    {"nome": "procurar_beneficios", "titulo": "Procurar os benefícios de todos", "grava": True,
     "descricao": "Manda a IA daqui procurar, em segundo plano, os benefícios de vários de uma vez, como o Identificar de cada um: "
                  "grupo cartoes (as contas com cartão de crédito) ou gerais (os fixos e as contas sem cartão). quais: os nomes "
                  "(«Banco · Pessoa» ou o nome do fixo); sem quais, os que ainda não têm benefício. Nada é cadastrado: o que a IA "
                  "achar fica em Mais › Benefícios para a pessoa conferir.",
     "entrada": _obj({"grupo": {"type": "string", "enum": ["cartoes", "gerais"]}, "quais": {"type": "array", "items": {"type": "string"}}}, ["grupo"])},
    # O Procurar sozinho dos benefícios (Configurações › Opções › Benefícios)
    {"nome": "beneficios_sozinho", "titulo": "Procurar benefícios sozinho", "grava": True,
     "descricao": "Liga, desliga ou ajusta o Procurar sozinho dos benefícios: no horário, a cada 7, 15 ou 30 dias, a IA procura o "
                  "que cada cartão, conta e fixo dá; o que for novo fica em Mais › Benefícios para conferir e vai para o celular "
                  "de quem recebe (as pessoas são escolhidas na tela). Sem nada, diz como está.",
     "entrada": _obj({"ligado": {"type": "boolean"}, "a_cada": {"type": "integer", "minimum": 1, "maximum": 3650, "description": "De quantos em quantos dias."},
                      "horario": {"type": "string", "description": "HH:MM, de meia em meia hora (10:00, 10:30)."}})},
    {"nome": "fazer_backup", "titulo": "Fazer backup", "grava": True,
     "descricao": "Salva um backup dos dados do GerencIA na pasta share do Home Assistant (o Backup de Mais › Configurações › Dados). "
                  "Com sozinho, só liga ou desliga o Criar backup sozinho, um por semana. "
                  "Restaurar, importar e começar do zero, só pela tela.",
     "entrada": _obj({"sozinho": {"type": "boolean", "description": "Liga (true) ou desliga (false) o Criar backup sozinho, sem fazer um agora."}})},
    {"nome": "lancar", "titulo": "Lançar gasto ou recebimento", "grava": True,
     "descricao": "Lança um gasto (despesa) ou um recebimento (receita). Compra parcelada: valor de cada parcela, parcelas e "
                  "parcela_atual (as próximas entram nos meses seguintes). Sem pago, fica pago se a data já passou (no cartão de "
                  "crédito, segue a fatura). Para pagar uma conta que já existe, use gerencia_marcar_pago. Um aporte (a categoria "
                  "c-investimentos) já pago soma no investimento, e a resposta diz em qual: não some de novo.",
     "entrada": _obj({"tipo": {"type": "string", "enum": ["despesa", "receita"]},
                      "descricao": {"type": "string", "description": "Curta, como a pessoa escreveria."},
                      "valor": {"type": "number", "exclusiveMinimum": 0, "description": "Em reais; em parcelas, o valor de cada uma."},
                      "valor_total": {"type": "number", "exclusiveMinimum": 0,
                                      "description": "Só em parcelas, o total da compra: o GerencIA divide, e a diferença dos centavos fica na última."},
                      "moeda": {"type": "string", "enum": ["USD", "EUR", "GBP"],
                                "description": "Só quando o valor está em dólar, euro ou libra: vira reais pela cotação de hoje do Banco Central."},
                      "data": {"type": "string", "description": "AAAA-MM-DD; sem data, hoje. Em parcelas, a data da parcela atual."},
                      "categoria": {"type": "string", "description": "Id ou nome da categoria (do mesmo tipo)."},
                      "conta": {"type": "string", "description": "Id ou nome do banco/conta."},
                      "cartao": {"type": "boolean", "description": "No cartão de crédito da conta. Numa receita, é o estorno de uma "
                                                                   "compra: desconta da fatura, não entra na conta."},
                      "parcelas": {"type": "integer", "minimum": 2, "maximum": 600},
                      "parcela_atual": {"type": "integer", "minimum": 1, "maximum": 600},
                      "pago": {"type": "boolean"},
                      "investimento": {"type": "string", "description": "Só num aporte: o id do investimento em que ele entrou. Com mais de um "
                                                                        "investimento, pergunte qual."},
                      **_WRITE_OFF, **_DIVIDE, "obs": {"type": "string"}}, ["tipo", "descricao", "valor"])},
    {"nome": "editar_lancamento", "titulo": "Editar lançamento", "grava": True,
     "descricao": "Muda um lançamento (só o que vier). Num fixo, muda só o daquele mês. O valor deste mês da conta de luz, "
                  "com a Conta de luz ligada, vem do consumo: só muda junto com o pago.",
     "entrada": _obj({"id": _ID, "descricao": {"type": "string"}, "valor": {"type": "number", "exclusiveMinimum": 0}, "data": _DATA,
                      "categoria": {"type": "string"}, "conta": {"type": "string", "description": "Id ou nome; vazio tira a conta."},
                      "cartao": {"type": "boolean"}, "pago": {"type": "boolean"},
                      **_WRITE_OFF, **_DIVIDE, "obs": {"type": "string"}}, ["id"])},
    # O Alterar do Caixa › Selecionar
    {"nome": "alterar_lancamentos", "titulo": "Alterar vários lançamentos", "grava": True,
     "descricao": "Muda de uma vez a categoria e/ou a situação (pago ou a pagar; numa receita, recebido ou a receber) de vários "
                  "lançamentos, como o Alterar do Caixa › Lançamentos › Selecionar: todos do mesmo tipo (só despesas ou só receitas); "
                  "num fixo, só o daquele mês. Uma compra no cartão não muda a situação (quem paga é a fatura).",
     "entrada": _obj({"ids": {"type": "array", "minItems": 1, "maxItems": 200, "items": _ID}, "categoria": {"type": "string"},
                      "pago": {"type": "boolean"}}, ["ids"])},
    {"nome": "apagar_lancamento", "titulo": "Apagar lançamento", "grava": True, "apaga": True,
     "descricao": "Apaga um lançamento. Num fixo, apaga só o daquele mês (o fixo continua nos outros). Numa compra parcelada, "
                  "só aquela parcela. Numa compra separada por categoria (a nota do InventarIA), só aquela parte; com compra_inteira, todas.",
     "entrada": _obj({"id": _ID, "compra_inteira": {"type": "boolean", "description": "Só na compra separada: apaga todas as partes e parcelas."}}, ["id"])},
    {"nome": "marcar_pago", "titulo": "Marcar como pago", "grava": True,
     "descricao": "Marca uma conta, um fixo ou uma fatura de cartão como paga (ou um recebimento como recebido); com pago "
                  "false, desfaz. valor: o que foi pago, se diferente. Numa fatura, que se paga inteira, total_no_banco: se o total do "
                  "banco não é o do GerencIA, a diferença entra na fatura. Um aporte pago já soma no investimento, e o desfeito tira o "
                  "que somou (a resposta diz em qual): não some de novo com gerencia_atualizar_investimento.",
     "entrada": _obj({"id": {"type": "string", "description": "O id de gerencia_contas_a_pagar (fatura: f:...; fixo: v:...) ou de um lançamento."},
                      "pago": {"type": "boolean", "description": "Padrão: true."},
                      "valor": {"type": "number", "exclusiveMinimum": 0},
                      "total_no_banco": {"type": "number", "exclusiveMinimum": 0, "description": "Só numa fatura: o total dela no banco."},
                      "investimento": {"type": "string", "description": "Só num aporte: o id do investimento em que ele entrou. Sem ele, o de "
                                                                        "sempre desse fixo ou o único da pessoa."}}, ["id"])},
    {"nome": "atualizar_investimento", "titulo": "Atualizar investimento", "grava": True,
     "descricao": "Muda o valor de um investimento: o saldo de agora, ou um aporte (soma ao valor de hoje), ou um resgate "
                  "(tira), ou, num papel da bolsa ou num fundo com CNPJ, a quantidade de agora. Um só. Muda também o tipo, a data da aplicação e a alíquota do imposto, "
                  "junto com o valor ou sozinhos.",
     "entrada": _obj({"id": {"type": "string", "description": "O id do investimento."},
                      "saldo": {"type": "number", "minimum": 0}, "aporte": {"type": "number", "exclusiveMinimum": 0},
                      "resgate": {"type": "number", "exclusiveMinimum": 0},
                      "quantidade": {"type": "number", "exclusiveMinimum": 0, "description": "Num papel da bolsa (com código) ou num fundo (com cnpj): quantas ações ou cotas a "
                                                                                           "pessoa tem agora. O valor é a quantidade vezes a cotação."},
                      "tipo": {"type": "string", "enum": [k for k in INV_KINDS if k != "dinheiro"]}, **_TAX,
                      "aliquota_da_tabela": {"type": "boolean", "description": "true: volta a valer a alíquota da tabela."}}, ["id"])},
    # O Transferir e o Apagar da ficha
    {"nome": "transferir_investimento", "titulo": "Transferir entre investimentos", "grava": True, "apaga": True,
     "descricao": "Passa um valor de um investimento para outro (o Transferir da ficha): tira do de origem e soma no de destino, "
                  "pelo valor de hoje. Com tudo true, passa tudo; e apagar_origem true tira o de origem da lista (só passando tudo).",
     "entrada": _obj({"de": {"type": "string", "description": "O id do investimento de origem."},
                      "para": {"type": "string", "description": "O id do investimento de destino."},
                      "valor": {"type": "number", "exclusiveMinimum": 0}, "tudo": {"type": "boolean"},
                      "apagar_origem": {"type": "boolean"}}, ["de", "para"])},
    {"nome": "apagar_investimento", "titulo": "Apagar investimento", "grava": True, "apaga": True,
     "descricao": "Apaga um investimento (sai da lista e dos gráficos; uma cópia fica em Versões anteriores). Para um resgate, use "
                  "gerencia_atualizar_investimento.",
     "entrada": _obj({"id": {"type": "string", "description": "O id do investimento."}}, ["id"])},
    {"nome": "novo_investimento", "titulo": "Novo investimento", "grava": True,
     "descricao": "Cadastra um investimento. Sem rendimento, o padrão do tipo (CDB: 100% do CDI). de_quem vazio: da própria "
                  "pessoa; com um nome, de outra pessoa (fica fora do patrimônio dela).",
     "entrada": _obj({"nome": {"type": "string"}, "valor": {"type": "number", "minimum": 0, "description": "O valor de hoje."},
                      "tipo": {"type": "string", "enum": list(INV_KINDS)}, "banco": {"type": "string", "description": "O nome do banco ou corretora."},
                      "indexador": {"type": "string", "enum": list(INDEXERS)},
                      "taxa": {"type": "number", "description": "Pelo indexador: 110 (% do CDI), 6.5 (IPCA + 6,5% a.a.), 13 (prefixado)."},
                      "vencimento": _DATA, "liquidez": {"type": "string", "enum": ["diaria", "vencimento"]},
                      "de_quem": {"type": "string"}, **_TAX,
                      "codigo": {"type": "string", "description": "Numa ação, fundo imobiliário, ETF ou BDR: o código na bolsa (PETR4, MXRF11). Com a "
                                                                  "quantidade, o valor se atualiza sozinho pela cotação (com a chave da brapi posta no GerencIA)."},
                      "cnpj": {"type": "string", "description": "Num fundo de investimento: o CNPJ que veio de gerencia_procurar_fundo. Com a quantidade de "
                                                                "cotas, o valor segue a cota da CVM (com a Cota dos fundos ligada no GerencIA)."},
                      "subclasse": {"type": "string", "description": "O código da subclasse do fundo, quando gerencia_procurar_fundo trouxer um."},
                      "quantidade": {"type": "number", "exclusiveMinimum": 0, "description": "Quantas ações ou cotas, junto com o codigo ou o cnpj."}}, ["nome", "tipo"])},
    {"nome": "ajustar_saldo", "titulo": "Ajustar o saldo do caixa", "grava": True,
     "descricao": "Acerta o saldo do caixa com o que a pessoa diz que tem de verdade (o saldo de hoje está em gerencia_resumo). "
                  "A diferença entra como um lançamento \"Ajuste de saldo\", fora das entradas, das saídas e das categorias, como o "
                  "Ajustar saldo da tela. Use só quando a pessoa disser o saldo certo: nunca para lançar um gasto.",
     "entrada": _obj({"saldo": {"type": "number", "description": "O saldo certo de agora, em reais (pode ser negativo)."}}, ["saldo"])},
    {"nome": "lancar_fatura_do_email", "titulo": "Lançar fatura do e-mail", "grava": True,
     "descricao": "Lança o que a IA leu de uma fatura do e-mail (de gerencia_faturas_do_email), como o Conferir lançamentos da tela: "
                  "sem linhas, as que a tela já marca (fora as que parecem já lançadas e o pagamento da própria fatura). A linha que "
                  "vai para um fixo entra no fixo do mês. As linhas que ficarem continuam para conferir.",
     "entrada": _obj({"id": {"type": "string", "description": "O id da fatura em gerencia_faturas_do_email."},
                      "linhas": {"type": "array", "items": {"type": "integer", "minimum": 1}, "description": "Os números das linhas a lançar."},
                      "conta": {"type": "string", "description": "Id ou nome da conta, para todas as linhas (sem ela, a que a tela escolhe)."},
                      "pago": {"type": "boolean", "description": "Tudo pago (true) ou tudo pendente (false); sem ele, pela data e pelo que a IA leu."}},
                     ["id"])},
    {"nome": "ignorar_fatura_do_email", "titulo": "Ignorar fatura do e-mail", "grava": True,
     "descricao": "Tira uma fatura do e-mail da conferência sem lançar nada (o Ignorar da tela).",
     "entrada": _obj({"id": {"type": "string", "description": "O id da fatura em gerencia_faturas_do_email."}}, ["id"])},
    {"nome": "editar_fixo", "titulo": "Mudar um fixo", "grava": True,
     "descricao": "Muda um fixo de agora em diante (o valor, a descrição, o dia, o fim de semana, a categoria, a conta): os meses que ainda não foram "
                  "lançados seguem o novo; os já lançados ficam como foram. O abate_no_imposto vale para todos os meses do fixo. Para mudar só um mês, use gerencia_editar_lancamento.",
     "entrada": _obj({"id": _RECURRING, "descricao": {"type": "string"}, "valor": {"type": "number", "exclusiveMinimum": 0},
                      "dia": {"type": "integer", "minimum": 1, "maximum": 31}, "fim_de_semana": _FDS,
                      "categoria": {"type": "string"},
                      "conta": {"type": "string", "description": "Id ou nome; vazio tira a conta."}, "cartao": {"type": "boolean"}, **_WRITE_OFF, **_DIVIDE, **_FREE}, ["id"])},
    {"nome": "encerrar_fixo", "titulo": "Encerrar ou apagar um fixo", "grava": True, "apaga": True,
     "descricao": "Para um fixo a partir de um mês: o que foi lançado antes continua, e os meses dali em diante que não foram pagos "
                  "saem. Com apagar_tudo, apaga o fixo e tudo o que ele já lançou (como o Apagar fixo da tela). É também o «cancelei» de um teste grátis. "
                  "A resposta diz como desfazer.",
     "entrada": _obj({"id": _RECURRING, "a_partir": {"type": "string", "description": "AAAA-MM; sem ele, o mês de hoje."},
                      "apagar_tudo": {"type": "boolean"}}, ["id"])},
    {"nome": "reabrir_fixo", "titulo": "Voltar um fixo encerrado", "grava": True,
     "descricao": "Um fixo encerrado volta a valer todo mês, com o valor de antes: desfaz o gerencia_encerrar_fixo. Só o encerrado; o apagado com "
                  "apagar_tudo não volta.",
     "entrada": _obj({"id": _RECURRING}, ["id"])},
    {"nome": "usar_beneficio", "titulo": "Usar um benefício ou resgatar milhas", "grava": True,
     "descricao": "Anota o uso de um benefício de Mais › Benefícios (sala VIP, crédito, cupom...: os de gerencia_resumo): numa "
                  "contagem desconta 1 (ou a quantidade), num saldo desconta o valor; num programa de milhas, as milhas resgatadas.",
     "entrada": _obj({"beneficio": {"type": "string", "description": "O id ou o nome do benefício (ou do programa de milhas)."},
                      "quantidade": {"type": "number", "exclusiveMinimum": 0, "description": "Contagem: padrão 1. Saldo: o valor usado. Milhas: as resgatadas."},
                      "data": _DATA}, ["beneficio"])},
    {"nome": "novo_beneficio", "titulo": "Novo benefício", "grava": True,
     "descricao": "Cadastra um benefício em Mais › Benefícios, para usar depois: um saldo ou crédito (um vale, um cupom, o crédito de "
                  "uma loja: tipo saldo, com o valor em total), uma quantidade de usos (acessos à sala VIP, diárias: tipo contagem, com "
                  "quantos em total) ou uma vantagem sem conta (seguro, frete grátis: tipo vantagem). É o que a pessoa pede com "
                  "«adiciona esse saldo», «guarda esse crédito», «tenho um vale de…». Não é um lançamento do caixa. Escreva sempre "
                  "em descricao o que é e como usar, pelo que a pessoa mandou (o print, a mensagem) e pelo que você sabe; num print "
                  "com mais de um benefício (um saldo e uma vantagem, por exemplo), um cadastro para cada.",
     "entrada": _obj({"nome": {"type": "string", "description": "O nome do benefício, como «Crédito na Google Store»."},
                      "tipo": {"type": "string", "enum": ["saldo", "contagem", "vantagem"]},
                      "total": {"type": "number", "exclusiveMinimum": 0, "description": "Saldo: o valor. Contagem: quantos. Vantagem: não tem."},
                      "moeda": {"type": "string", "enum": ["BRL", "USD"], "description": "Só num saldo; padrão BRL."},
                      "renova": {"type": "string", "enum": ["mes", "ano", "dias", "meses", "nunca"], "description": "De quanto em quanto tempo volta ao total; padrão nunca. dias e meses: de tantos em tantos, com o cada."},
                      "cada": {"type": "integer", "minimum": 1, "maximum": 3650, "description": "Com renova dias ou meses: de quantos em quantos (até 3650 dias ou 600 meses; 24 meses = a cada 2 anos)."},
                      "validade": {"type": "string", "description": "AAAA-MM-DD: até quando vale (se tiver)."},
                      "origem": {"type": "string", "description": "De onde vem, se vier de um banco ou de um fixo cadastrado: o nome dele. Num banco com a conta de mais de uma pessoa, «Banco · Pessoa»."},
                      "cartoes": _BEN_CARDS, "garantia_meses": _ASSET_WARRANTY,
                      "observacao": {"type": "string"}, "descricao": _ASSET_DESC, "site": _SITE_BEN}, ["nome", "tipo", "descricao"])},
    {"nome": "editar_beneficio", "titulo": "Mudar ou apagar um benefício", "grava": True, "apaga": True,
     "descricao": "Muda um benefício de Mais › Benefícios (o nome, o total, a moeda, quando renova, a validade, a observação, o que é "
                  "e o site, os cartões da conta) ou apaga (apagar true). Para anotar um uso, é o gerencia_usar_beneficio.",
     "entrada": _obj({"beneficio": {"type": "string", "description": "O id ou o nome do benefício."}, "nome": {"type": "string"},
                      "total": {"type": "number", "exclusiveMinimum": 0}, "moeda": {"type": "string", "enum": ["BRL", "USD"]},
                      "renova": {"type": "string", "enum": ["mes", "ano", "dias", "meses", "nunca"]}, "cada": {"type": "integer", "minimum": 1, "maximum": 3650, "description": "Com renova dias ou meses: de quantos em quantos (até 3650 dias ou 600 meses; 24 meses = a cada 2 anos)."},
                      "validade": {"type": "string", "description": "AAAA-MM-DD; vazio tira."}, "observacao": {"type": "string"},
                      "cartoes": _BEN_CARDS, "garantia_meses": _ASSET_WARRANTY, "descricao": _ASSET_DESC, "site": _SITE_BEN, "apagar": {"type": "boolean"}}, ["beneficio"])},
    {"nome": "nova_meta", "titulo": "Nova oportunidade de benefício", "grava": True,
     "descricao": "Cadastra uma oportunidade em Mais › Benefícios: o que a pessoa ganha se chegar a um valor. tipo investido (ter "
                  "tanto investido numa conta), gasto (gastar tanto pela conta por mês, por ano ou em tantos meses: todo gasto da conta, ou só no débito, "
                  "no crédito ou nos dois: cartoes) ou plano (uma assinatura em que o plano acima custa tanto). O GerencIA mostra quanto falta.",
     "entrada": _obj({"tipo": {"type": "string", "enum": ["investido", "gasto", "plano"]},
                      "origem": {"type": "string", "description": "O nome do banco (investido e gasto) ou do fixo (plano). Num banco com a conta de mais de uma pessoa, «Banco · Pessoa»."},
                      "valor": {"type": "number", "exclusiveMinimum": 0}, "ganha": {"type": "string", "description": "O que ganha, como «Sala VIP ilimitada»."},
                      "periodo": {"type": "string", "enum": ["mes", "ano", "meses"], "description": "No gasto e no plano; padrão mes. meses: com o cada."},
                      "cada": {"type": "integer", "minimum": 2, "maximum": 600, "description": "Com periodo meses: de quantos meses é o valor (R$ 5.000 a cada 3 meses: 3)."},
                      "plano": {"type": "string", "description": "No tipo plano: o nome do plano acima."},
                      "cartoes": {"type": "array", "items": {"type": "string", "enum": ["debito", "credito"]},
                                  "description": "Os cartões da conta: no gasto, os que contam; no investido, a qual cartão vale. Vazio "
                                                 "ou sem mandar: nenhum (no gasto, todo gasto da conta)."}},
                     ["tipo", "origem", "valor", "ganha"])},
    {"nome": "editar_meta", "titulo": "Mudar ou apagar uma oportunidade", "grava": True, "apaga": True,
     "descricao": "Muda o valor, o que ganha ou o período de uma oportunidade de Mais › Benefícios, ou apaga (apagar true). As de agora "
                  "estão em gerencia_beneficios.",
     "entrada": _obj({"meta": {"type": "string", "description": "O id, ou o que ganha."}, "valor": {"type": "number", "exclusiveMinimum": 0},
                      "ganha": {"type": "string"}, "periodo": {"type": "string", "enum": ["mes", "ano", "meses"]}, "cada": {"type": "integer", "minimum": 2, "maximum": 600, "description": "Com periodo meses: de quantos meses é o valor (R$ 5.000 a cada 3 meses: 3)."},
                      "cartoes": {"type": "array", "items": {"type": "string", "enum": ["debito", "credito"]},
                                  "description": "No gasto e no investido; vazio: nenhum (no gasto, todo gasto da conta)."},
                      "apagar": {"type": "boolean"}}, ["meta"])},
    {"nome": "novo_programa_milhas", "titulo": "Novo programa de milhas", "grava": True,
     "descricao": "Cadastra um programa de milhas ou pontos de uma pessoa em Mais › Benefícios, com o saldo de hoje. Depois, o saldo muda "
                  "pelo gerencia_atualizar_milhas e os resgates pelo gerencia_usar_beneficio.",
     "entrada": _obj({"nome": {"type": "string", "description": "O programa, como «Milhas Azul»."}, "pessoa": {"type": "string"},
                      "saldo": {"type": "integer", "minimum": 0}, "nivel": {"type": "string", "description": "O nível de agora, se tiver."},
                      "vencem": {"type": "array", "description": "As milhas que vencem.",
                                 "items": _obj({"quantidade": {"type": "integer", "minimum": 1}, "data": {"type": "string", "description": "AAAA-MM-DD"}}, ["quantidade", "data"])},
                      "observacao": {"type": "string"}}, ["nome", "saldo"])},
    {"nome": "atualizar_milhas", "titulo": "Atualizar o saldo de milhas", "grava": True,
     "descricao": "Põe o saldo de hoje de um programa de milhas (o que a pessoa vê no app do programa).",
     "entrada": _obj({"beneficio": {"type": "string", "description": "O id ou o nome do programa de milhas."},
                      "saldo": {"type": "integer", "minimum": 0}}, ["beneficio", "saldo"])},
    {"nome": "nova_categoria", "titulo": "Nova categoria", "grava": True,
     "descricao": "Cria uma categoria de gasto (despesa) ou de recebimento (receita), com uma cor da paleta.",
     "entrada": _obj({"nome": {"type": "string"}, "tipo": {"type": "string", "enum": ["despesa", "receita"]}, "limite": _CAT_LIMIT, "avisar_com": _CAT_WARNS}, ["nome", "tipo"])},
    {"nome": "editar_categoria", "titulo": "Mudar ou apagar categoria", "grava": True, "apaga": True,
     "descricao": "Muda o nome, a cor, o Limite por mês ou o «No CorrerIA» (indicador) de uma categoria, ou apaga (os lançamentos dela ficam sem categoria). As categorias de "
                  "agora estão em gerencia_cadastros.",
     "entrada": _obj({"categoria": {"type": "string", "description": "O id ou o nome."}, "tipo": {"type": "string", "enum": ["despesa", "receita"], "description": "Só se há duas com o mesmo nome."},
                      "nome": {"type": "string", "description": "O nome novo."}, "cor": {"type": "string", "enum": [c[0] for c in calc.APP_COLORS]},
                      "limite": dict(_CAT_LIMIT, description=_CAT_LIMIT["description"] + " 0 tira o limite."), "avisar_com": _CAT_WARNS,
                      "indicador": _INDICATOR, "apagar": {"type": "boolean"}}, ["categoria"])},
    {"nome": "editar_banco", "titulo": "Mudar banco ou conta", "grava": True,
     "descricao": "Muda o nome, a cor ou a observação de um banco e, numa conta dele, de quem é, os dias da fatura do cartão, o "
                  "limite, os cartões adicionais (a lista inteira de agora; vazia tira todos) e o cartão global de débito ou de "
                  "crédito (a moeda, ou nenhum; e para quem é o adicional dele). Apagar um banco ou uma conta, só pela tela (Mais › Bancos).",
     "entrada": _obj({"banco": {"type": "string", "description": "O id ou o nome do banco."}, "nome": {"type": "string", "description": "O nome novo do banco."},
                      "codigo": {"type": "string", "description": "O código oficial do banco (260, 001; vazio tira)."},
                      "cor": {"type": "string", "enum": [c[0] for c in calc.APP_COLORS]}, "obs": {"type": "string"},
                      "conta": {"type": "string", "description": "O id da conta ou de quem é (só para mudar a conta; com uma conta só, não precisa)."},
                      "pessoa": {"type": "string", "description": "De quem a conta passa a ser."},
                      "cartao_de_credito": {"type": "boolean"}, "fecha_dia": {"type": "integer", "minimum": 1, "maximum": 31},
                      "vence_dia": {"type": "integer", "minimum": 1, "maximum": 31}, "limite": {"type": "number", "exclusiveMinimum": 0},
                      "adicionais": {"type": "array", "maxItems": 8, "description": "Os cartões adicionais do cartão de crédito.",
                                     "items": _obj({"pessoa": {"type": "string"}, "limite": {"type": "number", "exclusiveMinimum": 0},
                                                    "mesmo_limite": {"type": "boolean", "description": "Divide o limite do cartão principal."}}, ["pessoa"])},
                      "debito_global": {"type": "string", "enum": ["USD", "EUR", "GBP", "nenhum"]},
                      "credito_global": {"type": "string", "enum": ["USD", "EUR", "GBP", "nenhum"]},
                      "debito_global_adicional_para": {"type": "string", "description": "Para quem é o adicional do débito global; vazio tira."},
                      "credito_global_adicional_para": {"type": "string", "description": "Para quem é o adicional do crédito global; vazio tira."}}, ["banco"])},
    {"nome": "depreciacao", "titulo": "Taxa de um tipo de bem", "grava": True,
     "descricao": "Muda quanto um tipo de bem perde por ano (Configurações › Opções › Valor dos bens por ano): a taxa em % ao ano, de -50 a 100; negativa valoriza, "
                  "como um imóvel. Vale para os bens da casa (do InventarIA) e os cadastrados aqui.",
     "entrada": _obj({"categoria": {"type": "string", "description": "O tipo de bem, como Veículos, Eletrônicos ou Imóveis."},
                      "taxa": {"type": "number", "minimum": -50, "maximum": 100}}, ["categoria", "taxa"])},
    {"nome": "regra_remetente", "titulo": "Regra de um remetente de e-mail", "grava": True, "apaga": True,
     "descricao": "As regras das Faturas por e-mail: os e-mails de um remetente (o endereço, ou a parte depois do @) vão sempre para um "
                  "fixo (acao fixo, com o nome do fixo), nunca entram (acao nunca) ou a regra sai (acao tirar). Sem acao, só lista as regras.",
     "entrada": _obj({"de": {"type": "string", "description": "O endereço ou o domínio, como loja.com.br."},
                      "acao": {"type": "string", "enum": ["fixo", "nunca", "tirar"]}, "fixo": {"type": "string", "description": "O id ou o nome do fixo."}})},
    {"nome": "sensores_do_aviso_do_banco", "titulo": "Sensores do aviso do banco", "grava": True,
     "descricao": "Quais sensores da casa trazem o aviso do banco para as Compras do cartão. Sem sensor, só lista os escolhidos e os que podem servir. usar false tira.",
     "entrada": _obj({"sensor": {"type": "string", "description": "O id (sensor.…) ou o nome."}, "usar": {"type": "boolean"},
                      "de_quem": {"type": "string", "description": "O nome da pessoa, quando o celular não diz de quem é."}})},
    {"nome": "dispensar_dica", "titulo": "Dispensar uma dica de economia", "grava": True,
     "descricao": "Dispensa uma dica de economia (ela não aparece mais), pelo nome da assinatura como está em gerencia_dicas; ou, com "
                  "voltar_todas true, traz de volta as dispensadas.",
     "entrada": _obj({"assinatura": {"type": "string"}, "voltar_todas": {"type": "boolean"}})},
    # O Salário por hora e o O mês fecha de Mais › Configurações › Opções
    {"nome": "lancar_horas", "titulo": "Lançar horas trabalhadas", "grava": True,
     "descricao": "Lança as horas de um dia no Salário por hora (só com ele ligado). O salário do mês seguinte muda sozinho.",
     "entrada": _obj({"horas": {"type": "string", "description": "Como a pessoa disse: 8, 7,5, 7:30 ou 7h30."},
                      "data": {"type": "string", "description": "AAAA-MM-DD, hoje ou ontem; até hoje. Padrão: hoje."},
                      "obs": {"type": "string", "description": "Projeto, cliente… (até 200 letras)."}}, ["horas"])},
    {"nome": "apagar_horas", "titulo": "Apagar horas lançadas", "grava": True, "apaga": True,
     "descricao": "Apaga uma linha de horas do Salário por hora, pelo id (de gerencia_horas) ou pela data, quando o dia tem uma só.",
     "entrada": _obj({"id": {"type": "string"}, "data": {"type": "string", "description": "AAAA-MM-DD."}})},
    # O Não trabalhei da janela Dias sem horas (e o Desfazer dele, no Ver horas)
    {"nome": "nao_trabalhei", "titulo": "Marcar dias em que não trabalhou", "grava": True,
     "descricao": "O Não trabalhei do Salário por hora: tira os dias dos dias sem horas (folga, férias). Não muda a previsão nem o "
                  "salário. Com desfazer, os dias voltam a contar.",
     "entrada": _obj({"datas": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 62,
                                "description": "AAAA-MM-DD, hoje ou ontem; até hoje."},
                      "desfazer": {"type": "boolean"}}, ["datas"])},
    {"nome": "salario_por_hora", "titulo": "Ligar ou ajustar o Salário por hora", "grava": True,
     "descricao": "Liga ou desliga o Salário por hora e muda o fixo de recebimento que vem das horas, o valor da hora e a "
                  "estimativa de horas do mês (o que vale antes de lançar).",
     "entrada": _obj({"ligado": {"type": "boolean"}, "fixo": {"type": "string", "description": "Id ou nome do fixo de recebimento."},
                      "valor_hora": {"type": "number", "minimum": 0}, "estimativa_mes": {"type": "number", "minimum": 0, "maximum": 744}})},
    {"nome": "mes_fecha", "titulo": "Quando o mês do caixa fecha", "grava": True,
     "descricao": "O dia em que o mês do caixa fecha (o O mês fecha das Opções): no último dia (o de sempre), num dia fixo ou no dia "
                  "em que o salário entra. Fechando no dia 10, «novembro» vai de 11/11 a 10/12.",
     "entrada": _obj({"modo": {"type": "string", "enum": ["ultimo", "dia", "salario"]},
                      "dia": {"type": "integer", "minimum": 1, "maximum": 28, "description": "Com o modo dia."},
                      "recebimento": {"type": "string", "description": "Com o modo salario: o id ou o nome do fixo de recebimento."}}, ["modo"])},
    # O Avisar no celular do Fluxo de caixa e o dos Investimentos (Configurações › Opções)
    {"nome": "avisos_do_que_vence", "titulo": "Avisos do que vence", "grava": True,
     "descricao": "Liga, desliga ou ajusta o Avisar no celular do que vence: as contas (no horário, tantos dias antes, com as atrasadas no "
                  "fim) ou os investimentos (tantos dias antes e no dia). Quem recebe é escolhido na tela. Só com o assunto, ou sem nada, diz como está.",
     "entrada": _obj({"assunto": {"type": "string", "enum": ["contas", "investimentos"]}, "ligado": {"type": "boolean"},
                      "horario": {"type": "string", "description": "HH:MM (09:00)."},
                      "dias_antes": {"type": "integer", "minimum": 0, "maximum": due_notices.DAYS_UNTIL, "description": "Quantos dias antes de vencer (0, só nas contas: no dia)."}})},
    {"nome": "numero_das_opcoes", "titulo": "Números das opções", "grava": True,
     "descricao": "Um número das Opções: por quanto tempo guardar, quantos guardar, quanto antes avisar. Sem nada, lista todos, com o valor de agora e o que "
                  "cada um aceita. Com qual e valor, muda (0 é o Sem limite, onde ele vale).",
     "entrada": _obj({"qual": {"type": "string", "enum": list(NUMBERS)}, "valor": {"type": "integer", "minimum": 0}})},
    {"nome": "guardar_contas_do_ano", "titulo": "Ajustar as contas do ano", "grava": True,
     "descricao": "Diz em qual investimento fica o dinheiro guardado para as contas do ano e quais entradas de uma vez por ano, como o 13º, "
                  "ajudam a pagar. Os ids estão em gerencia_contas_do_ano e gerencia_investimentos.",
     "entrada": _obj({"investimento": {"type": "string", "description": "Id do investimento, ou nenhum."},
                      "entradas": {"type": "array", "items": {"type": "string"},
                                   "description": "A lista completa dos fixos de recebimento que contam (id ou nome); vazia, nenhum."}})},
    {"nome": "meta_da_reserva", "titulo": "Mudar a meta da reserva", "grava": True,
     "descricao": "Diz quantos meses de gasto a casa quer ter guardados na reserva.",
     "entrada": _obj({"meses": {"type": "integer", "minimum": 1, "maximum": emergency_fund.GOAL_UNTIL}}, ["meses"])},
    {"nome": "acertar", "titulo": "Marcar como acertado", "grava": True,
     "descricao": "Marca como acertado tudo o que está aberto entre duas pessoas no Acerto: use quando o dinheiro já foi passado. Veja antes em gerencia_acerto.",
     "entrada": _obj({"quem_deve": {"type": "string"}, "quem_recebe": {"type": "string"}}, ["quem_deve", "quem_recebe"])},
    {"nome": "mudar_cofrinho", "titulo": "Mudar um cofrinho", "grava": True,
     "descricao": "Põe dinheiro no cofrinho de uma criança (acao pôr), tira o que ela gastou (gastar) ou guarda o que ela quer comprar e quanto custa (quer). O pôr abre o cofrinho de quem não tem.",
     "entrada": _obj({"pessoa": {"type": "string"}, "acao": {"type": "string", "enum": ["pôr", "gastar", "quer"]},
                      "valor": {"type": "number", "description": "Em reais. No quer, quanto custa; 0 tira o que ela queria."},
                      "nome": {"type": "string", "description": "Com o que gastou, de onde veio ou o que quer comprar."},
                      "data": {"type": "string", "description": "AAAA-MM-DD; vazio: hoje."}}, ["pessoa", "acao", "valor"])},
    {"nome": "mudar_financiamento", "titulo": "Mudar um financiamento", "grava": True, "apaga": True,
     "descricao": "Mais › Financiamentos. acao novo cadastra (nome, valor, juros, parcelas e primeira_parcela, como no contrato); editar muda esses dados; antecipei anota "
                  "um valor que a pessoa já pagou antes ao banco; banco acerta pelo que o banco mostra (valor é quanto falta, parcelas são as que faltam); tirar_antecipacao tira uma "
                  "(antecipacao: o id que gerencia_financiamentos mostra); apagar tira o financiamento. Não paga nada nem mexe no Caixa.",
     "entrada": _obj({"acao": {"type": "string", "enum": ["novo", "editar", "antecipei", "banco", "tirar_antecipacao", "apagar"]},
                      "financiamento": {"type": "string", "description": "O nome ou o id (menos no novo)."}, "nome": {"type": "string"},
                      "tipo": {"type": "string", "enum": list(financing.KINDS)},
                      "valor": {"type": "number", "exclusiveMinimum": 0, "description": "O valor financiado; no antecipei, o valor pago; no banco, quanto falta."},
                      "juros": {"type": "number", "minimum": 0, "maximum": financing.INTEREST_MAX, "description": "A taxa efetiva do contrato, em %."},
                      "juros_em": {"type": "string", "enum": ["mes", "ano"], "description": "A taxa é por mês ou por ano (padrão)."},
                      "parcelas": {"type": "integer", "minimum": 1, "maximum": financing.TIMES_MAX},
                      "primeira_parcela": {"type": "string", "description": "AAAA-MM-DD."},
                      "diminuem": {"type": "boolean", "description": "true: as parcelas vão diminuindo (SAC, comum na casa). false: todas iguais (Price, comum no carro)."},
                      "corta": {"type": "string", "enum": ["parcelas", "valor"], "description": "No antecipei: cortou parcelas (padrão) ou baixou o valor da parcela."},
                      "data": {"type": "string", "description": "No antecipei e no banco, AAAA-MM-DD; vazio: hoje."}, "antecipacao": {"type": "string"}}, ["acao"])},
    {"nome": "mudar_reembolso", "titulo": "Mudar um reembolso", "grava": True,
     "descricao": "O reembolso de um gasto. acao marcar diz que a pessoa vai pedir o gasto de volta (a_quem, nome, espera e prazo_dias); pedi anota o dia do pedido; "
                  "caiu fecha com a entrada do dinheiro (entrada: o id que gerencia_reembolsos mostra) ou, sem ela, lança a entrada (valor, data e conta); "
                  "nao_volta fecha sem dinheiro; reabrir volta atrás; tirar deixa de pedir. O valor quase nunca é igual ao do gasto: antes do caiu, "
                  "confirme com a pessoa qual entrada é.",
     "entrada": _obj({"acao": {"type": "string", "enum": list(_REFUND_ACTIONS)},
                      "id": {"type": "string", "description": "O id do gasto (gerencia_reembolsos ou gerencia_lancamentos)."},
                      "a_quem": {"type": "string", "enum": list(refund.TO_WHOM), "description": "No marcar: quem devolve."},
                      "nome": {"type": "string", "description": "No marcar, com pessoa ou outro: o nome de quem devolve."},
                      "espera": {"type": "number", "exclusiveMinimum": 0, "description": "No marcar: quanto deve voltar; sem ele, tudo."},
                      "prazo_dias": {"type": "integer", "minimum": 0, "maximum": refund.DUE_DATE_MAX,
                                     "description": "No marcar: em quantos dias depois do pedido o GerencIA avisa (0: não avisa). Sem ele, no plano de saúde vale o prazo da ANS: mande só se o contrato da pessoa diz outro. Nos outros, 30."},
                      "data": {"type": "string", "description": "No pedi, o dia do pedido; no caiu sem entrada, o dia em que entrou. AAAA-MM-DD; vazio: hoje."},
                      "entrada": {"type": "string", "description": "No caiu: o id do recebimento."},
                      "valor": {"type": "number", "exclusiveMinimum": 0, "description": "No caiu: quanto voltou; com a entrada, só se foi uma parte dela."},
                      "conta": {"type": "string", "description": "No caiu sem entrada: em que conta entrou."}}, ["acao", "id"])},
    {"nome": "novo_banco", "titulo": "Cadastrar banco ou conta", "grava": True,
     "descricao": "Cadastra um banco com a conta de uma pessoa, ou acrescenta a conta de outra pessoa num banco que já existe; com o "
                  "cartão de crédito (o dia em que a fatura fecha e o dia em que vence), se houver.",
     "entrada": _obj({"banco": {"type": "string", "description": "O nome do banco."}, "pessoa": {"type": "string", "description": "De quem é a conta."},
                      "codigo": {"type": "string", "description": "O código oficial do banco (260, 001; veja gerencia_bancos_do_brasil). "
                                                                  "Sem ele, vem da lista pelo nome, quando acha."},
                      "cartao_de_credito": {"type": "boolean"}, "fecha_dia": {"type": "integer", "minimum": 1, "maximum": 31},
                      "vence_dia": {"type": "integer", "minimum": 1, "maximum": 31}, "limite": {"type": "number", "exclusiveMinimum": 0},
                      "cartao_de_debito": {"type": "boolean", "description": "Padrão: true."}}, ["banco"])},
    {"nome": "novo_fixo", "titulo": "Novo fixo", "grava": True,
     "descricao": "Cadastra um gasto ou recebimento que se repete: todo mês, todo ano ou de tantos em tantos meses, como aluguel, "
                  "salário, IPVA ou o condomínio de 3 em 3 meses. Aparece nas contas a pagar quando chega a vez. Uma assinatura em teste grátis "
                  "também é um fixo, com o teste_gratis.",
     "entrada": _obj({"tipo": {"type": "string", "enum": ["despesa", "receita"]}, "descricao": {"type": "string"},
                      "valor": {"type": "number", "exclusiveMinimum": 0},
                      "data": {"type": "string", "description": "A primeira vez (AAAA-MM-DD): o dia vale para as próximas."},
                      "repete": {"type": "string", "enum": ["mensal", "anual", "meses"], "description": "Padrão: mensal. meses: de tantos em tantos meses, com o cada."},
                      "cada": {"type": "integer", "minimum": 2, "maximum": 600, "description": "Com repete meses: de quantos em quantos meses (24 = a cada 2 anos)."},
                      "fim_de_semana": _FDS,
                      "categoria": {"type": "string"}, "conta": {"type": "string"}, "cartao": {"type": "boolean"}, **_WRITE_OFF, **_DIVIDE, **_FREE},
                     ["tipo", "descricao", "valor", "data"])},
]
BY_NAME_MAP = {f["nome"]: f for f in TOOLS}
# A lista segue as chaves, como o toolList do ResolvIA. A ferramenta de um recurso desligado (o recursos do correria.json, server.recursos) sai da
# lista; o pedido dela continua recusado no servidor. Sem os recursos, todas. Com mais de um recurso, basta um ligado.
TO_CHECK = ("ia", "openfinance", "compras")  # o extrato e as compras do cartão chegam sem a IA
OF_FEATURE = {"horas": "horas", "lancar_horas": "horas", "apagar_horas": "horas", "nao_trabalhei": "horas", "dicas": "dicas", "dispensar_dica": "dicas",
              "oportunidades": "oportunidades", "regra_remetente": "email", "sensores_do_aviso_do_banco": "compras", "faturas_do_email": TO_CHECK,
              "lancar_fatura_do_email": TO_CHECK, "ignorar_fatura_do_email": TO_CHECK, "ler_arquivo": "ia",
              "identificar_beneficios": "ia", "procurar_beneficios": "ia", "financiamentos": "financiamentos", "mudar_financiamento": "financiamentos",
              "reembolsos": "reembolsos", "mudar_reembolso": "reembolsos", "procurar_fundo": "fundos",
              "acerto": "dividir", "acertar": "dividir"}
# o que o conferir_agora confere e o que cada um precisa ligado
CHECK = {"dicas": ("os preços das assinaturas", ("ia", "dicas")),
            "oportunidades": ("as taxas e as ofertas de investimento", ("ia", "oportunidades")),
            "promocoes": ("as assinaturas em promoção", ("promocoes",)), "cotacoes": ("os papéis da bolsa", ()),
            "fundos": ("a cota dos fundos de investimento, pela CVM", ("fundos",)),
            "bancos": ("o extrato dos bancos, pelo Open Finance", ("openfinance",)),
            "faturas": ("procurar faturas no e-mail", ("email",))}
_INSTR_STATEMENTS = ("O que espera a conferência (as faturas do e-mail, as fotos e os PDFs do WhatsApp, as compras do cartão e o "
                  "extrato dos bancos) está em gerencia_faturas_do_email. ")


def _check_desc(ops):
    items = [f"{o} ({CHECK[o][0]})" for o in ops]
    return ("Manda o GerencIA conferir de novo, agora, em segundo plano (os botões Conferir e Atualizar da tela): o_que "
            + (", ".join(items[:-1]) + " ou " if len(items) > 1 else "") + items[-1]
            + ". O resultado aparece depois, na ferramenta de leitura de cada um.")


def is_off(name, rec):
    """Tudo de que a ferramenta depende está desligado."""
    needs = OF_FEATURE.get(name, ())
    needs = (needs,) if isinstance(needs, str) else needs
    return bool(needs) and all((rec or {}).get(x) is False for x in needs)


def item_list(rec=None):
    rec = rec or {}
    exit_ = []
    for f in TOOLS:
        if is_off(f["nome"], rec):
            continue
        f = dict(f, apaga=bool(f.get("apaga")))
        if f["nome"] == "conferir_agora":
            ops = [o for o, (_t, needs) in CHECK.items() if all(rec.get(p) is not False for p in needs)]
            f["descricao"] = _check_desc(ops)
            f["entrada"] = _obj({"o_que": {"type": "string", "enum": ops}}, ["o_que"])
        exit_.append(f)
    return exit_


def instructions(rec=None):
    """As instruções para o CorrerIA: sem nada de onde chegue algo para conferir, a conferência fica fora delas."""
    return INSTRUCTIONS.replace(_INSTR_STATEMENTS, "") if is_off("faturas_do_email", rec) else INSTRUCTIONS

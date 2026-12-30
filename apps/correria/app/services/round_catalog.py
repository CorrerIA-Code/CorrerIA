"""As etapas e as rondas prontas: a ordem, a pergunta, o que a IA lê em cada uma e a frase de quando não há nada. Só definições: quem as usa é o
rounds.py.

Uma etapa nova entra no MORE, com a ferramenta que o módulo tem (precisa e tambem) e a opção dele (so_com), a linha do grupo no EMPTY e, se for de uma
ronda pronta, o lugar dela no fim do arquivo. A ronda que a pessoa mudou não ganha etapa sozinha."""
import copy


def stage(eid, group, title, app, app_name, needs, question, request=None, **more):
    return dict({"id": eid, "grupo": group, "titulo": title, "app": app, "nome_app": app_name, "precisa": needs, "pergunta": question, "pedido": request}, **more)


# se_tem: a pergunta só faz sentido quando há alguma coisa ali. A etapa que lê diz quantos achou (TOTAL: N); com 0, as se_tem seguintes do
# mesmo grupo saem da ronda, e a própria etapa que leu, se for se_tem, só conta. A primeira etapa de cada grupo tem o pedido (a IA lê o
# app); as outras só perguntam, sem chamar a IA.
DEFAULT = {
    "casa": {
        "nome": "Ronda da casa", "onde": "comodo",
        "resumo": "Deixar cada cômodo em dia: as tarefas, as rotinas, os itens, os consumíveis e o que comprar para ele.",
        "etapas": [
            stage("feita", "Tarefas", "Concluir", "resolvia", "ResolvIA", "resolvia_tarefas", "Alguma dessas tarefas já foi feita?",
                  "Use resolvia_tarefas para ver as tarefas pendentes{do_comodo} e conte o que há para fazer{em}, com o prazo das que têm.",
                  pedido_sem_filtro=" (a ferramenta não filtra por cômodo: veja as pendentes e fique com as que falam de «{onde}» no nome ou nas notas)", se_tem=True),
            stage("arrumar", "Tarefas", "Nova", "resolvia", "ResolvIA", "resolvia_tarefas", "Tem algo novo para arrumar?"),
            stage("rotina_nova", "Rotinas", "Nova", "cronologia", "CronologIA", "cronologia_cadastros", "Falta alguma rotina?",
                  # O CronologIA diz os cômodos de cada rotina (comodos) e filtra por cômodo
                  "Use cronologia_cadastros{do_comodo} e conte as rotinas da casa e as manutenções de «{onde}» (as que têm «{onde}» em comodos), "
                  "com a repetição e a próxima vez de cada uma (se nenhuma for de lá, diga que não há).",
                  pedido_sem_filtro=" (a ferramenta não filtra por cômodo: fique com as que têm «{onde}» em comodos ou no nome)"),
            stage("rotina_muda", "Rotinas", "Mudar", "cronologia", "CronologIA", "cronologia_cadastros", "Alguma rotina precisa mudar?", se_tem=True),
            stage("rotina_sai", "Rotinas", "Tirar", "cronologia", "CronologIA", "cronologia_cadastros", "Alguma rotina pode sair?", se_tem=True),
            stage("item_novo", "Itens", "Novo", "inventario", "InventarIA", "inventario_buscar_itens", "Chegou algum item novo?",
                  "Use inventario_buscar_itens com o cômodo «{onde}» e a ordem recentes: diga quantos itens há e os últimos cadastrados."),
            stage("item_saiu", "Itens", "Descartado", "inventario", "InventarIA", "inventario_buscar_itens", "Algum item foi descartado?", se_tem=True),
            stage("item_mudou", "Itens", "Transferido", "inventario", "InventarIA", "inventario_buscar_itens", "Algum item foi transferido de cômodo?", se_tem=True),
            stage("cons_acabando", "Consumíveis", "Acabando", "inventario", "InventarIA", "inventario_buscar_itens", "Algum desses consumíveis precisa repor?",
                  # Pelo acaba_em_dias do InventarIA (o app faz a conta do Dura até, não a IA)
                  "Os consumíveis não têm cômodo. Use inventario_buscar_itens com acaba_em_dias 30 e conte os consumíveis que acabam até lá "
                  "(o nome e o dia; os que já acabaram também; o TOTAL é só o dos que estão acabando).", so_com="consumiveis", se_tem=True,
                  # Com Consumíveis por cômodo ligado no InventarIA, só os usados neste cômodo
                  pedido_com={"consumiveis_por_comodo": "Use inventario_buscar_itens com acaba_em_dias 30 e usado_em «{onde}»: conte os consumíveis usados em «{onde}» "
                                                        "que acabam até lá (o nome e o dia; os que já acabaram também; se nenhum for de lá, diga que não há; o TOTAL é só o dos que estão acabando)."}),
            stage("cons_novo", "Consumíveis", "Novo", "inventario", "InventarIA", "inventario_buscar_itens", "Quer adicionar algum consumível?", so_com="consumiveis"),
            stage("mercado", "Compras", "Mercado", "economia", "EconomIA", "economia_lista", "Precisa de algo do mercado?",
                  "Use economia_lista (e economia_reposicao, se existir) e conte o que já está na lista de compras e o que está na hora de repor."),
            stage("farmacia", "Compras", "Farmácia", "economia", "EconomIA", "economia_lista", "Precisa de algo da farmácia?"),
            stage("pet", "Compras", "Pet shop", "economia", "EconomIA", "economia_lista", "Precisa de algo do pet shop?"),
        ],
    },
    # As rondas sem cômodo (onde: None): começam direto
    "compras": {
        "nome": "Ronda de compras", "onde": None,
        "resumo": "Sair para comprar com a lista certa, sem esquecer o que está acabando e aproveitando as ofertas.",
        "etapas": [
            stage("lista", "Lista", "O que falta", "economia", "EconomIA", "economia_lista", "Falta algo na lista de compras?",
                  "Use economia_lista e conte o que está na lista de compras (o nome de cada item)."),
            # O que já não precisa sai da lista (a mesma leitura de cima; vazia, a pergunta nem aparece)
            stage("limpar", "Lista", "Pode sair", "economia", "EconomIA", "economia_tirar_da_lista", "Algum item pode sair da lista?", se_tem=True),
            stage("repor", "Reposição", "Na hora de repor", "economia", "EconomIA", "economia_reposicao", "Quer pôr na lista o que está na hora de repor?",
                  "Use economia_reposicao e conte o que está na hora de repor ou perto disso.", se_tem=True),
            stage("acabando", "Consumíveis", "Acabando", "inventario", "InventarIA", "inventario_buscar_itens", "Quer pôr na lista algum consumível que está acabando?",
                  "Use inventario_buscar_itens com acaba_em_dias 15 e conte os consumíveis que acabam até lá (o nome e o dia; os que já acabaram também; se nenhum, diga que não há).",
                  so_com="consumiveis", se_tem=True),
            # Os amados do InventarIA, para repor o que a casa gosta, e os odiados, que nunca entram na lista
            stage("amados", "Consumíveis", "Amados", "inventario", "InventarIA", "inventario_amados_e_odiados", "Quer pôr algum na lista de compras?",
                  "Use inventario_amados_e_odiados e conte os consumíveis amados (o nome e o porquê), sem os arquivados; diga também as marcas e os produtos odiados, que não entram na lista (se nenhum amado, diga que não há).",
                  so_com="consumiveis", se_tem=True),
            stage("ofertas", "Ofertas", "Ofertas", "economia", "EconomIA", "economia_ofertas", "Quer aproveitar alguma dessas ofertas?",
                  "Use economia_ofertas e conte as 5 de maior desconto (o produto, a loja e o preço).", se_tem=True),
            stage("roteiro", "Onde comprar", "Roteiro", "economia", "EconomIA", "economia_roteiro", "Vai comprar nessa loja?",
                  "Use economia_roteiro e diga em qual loja a lista sai mais em conta (quantos itens têm preço lá e o total), com a segunda opção (o TOTAL é o de lojas com preço).", se_tem=True),
        ],
    },
    "chegada": {
        "nome": "Ronda da chegada das compras", "onde": None,
        "resumo": "Anotar o que chegou das compras: o que foi comprado, quanto dura e quando repor.",
        "etapas": [
            stage("comprei", "Lista", "O que comprou", "economia", "EconomIA", "economia_comprei", "O que da lista você comprou?",
                  "Use economia_lista e conte o que estava na lista de compras (o nome de cada item).",
                  se_tem=True, depois="Para cada item comprado use economia_comprei; se ele está na reposição ou é um consumível, pergunte por quanto tempo vai durar e mande dura_dias."),
            stage("fora", "Lista", "Fora da lista", "economia", "EconomIA", "economia_comprei", "Comprou algo que não estava na lista?"),
            stage("consumivel", "Guardar", "Consumível novo", "inventario", "InventarIA", "inventario_cadastrar_itens", "Algum consumível novo para cadastrar?", so_com="consumiveis"),
            stage("item", "Guardar", "Item novo", "inventario", "InventarIA", "inventario_cadastrar_itens", "Comprou algum item novo para a casa?"),
            stage("gasto", "Gasto", "Lançar", "gerencia", "GerencIA", "gerencia_lancar", "Quer lançar o gasto dessa compra?"),
        ],
    },
    "mes": {
        "nome": "Ronda do mês", "onde": None,
        "resumo": "Fechar o mês: conferir as finanças, a agenda, as tarefas e a casa antes de começar o próximo.",
        "etapas": [
            stage("gastos", "Finanças", "Gastos do mês", "gerencia", "GerencIA", "gerencia_resumo", "Falta lançar algum gasto do mês?",
                  "Use gerencia_resumo e conte o mês: quanto entrou, quanto saiu e quanto sobrou."),
            stage("contas", "Finanças", "Contas a pagar", "gerencia", "GerencIA", "gerencia_contas_a_pagar", "Alguma dessas contas já foi paga?",
                  "Use gerencia_contas_a_pagar e conte as contas atrasadas e as que vencem nos próximos 10 dias (o nome, o valor e o dia).", se_tem=True),
            stage("agenda", "Agenda", "Próximo mês", "cronologia", "CronologIA", "cronologia_agenda", "Falta marcar algum compromisso?",
                  "Use cronologia_agenda de hoje a 30 dias e conte os compromissos (sem as rotinas e os remédios de todo dia), com o dia de cada um."),
            stage("rotinas", "Agenda", "Rotinas", "cronologia", "CronologIA", "cronologia_cadastros", "Alguma rotina da casa precisa mudar?",
                  "Use cronologia_cadastros e conte as rotinas da casa e as manutenções, com a repetição de cada uma.", se_tem=True),
            stage("tarefas", "Tarefas", "Atrasadas", "resolvia", "ResolvIA", "resolvia_tarefas", "Alguma tarefa atrasada pode sair da lista?",
                  "Use resolvia_tarefas e conte as tarefas atrasadas (o nome e desde quando).", se_tem=True, so_com="resolvia.prazos"),
            stage("itens", "Casa", "Itens", "inventario", "InventarIA", "inventario_resumo", "Algum item saiu da casa neste mês?",
                  "Use inventario_resumo e conte o total da casa e os últimos itens cadastrados."),
            stage("repor", "Casa", "Reposição", "economia", "EconomIA", "economia_reposicao", "Algum prazo da reposição precisa mudar?",
                  "Use economia_reposicao e conte o que está na reposição, com de quanto em quanto tempo.", se_tem=True),
        ],
    },
}
for _rid, _r in DEFAULT.items():
    for _x in _r["etapas"]:
        _x["orig"], _x["da"] = _x["id"], _rid   # de que etapa pronta é: vale também numa ronda criada ou mudada pela pessoa

# As etapas que não são só de uma ronda, para escolher no Adicionar etapa. Cada uma usa uma ferramenta que o app tem de verdade.
MORE = {"mais": {"nome": "Mais etapas", "onde": None, "resumo": "", "etapas": [
    stage("invest", "Investimentos", "Conferir", "gerencia", "GerencIA", "gerencia_investimentos", "Algum investimento mudou de valor?",
          "Use gerencia_investimentos e conte os investimentos (o nome e o valor de hoje de cada um) e o total do patrimônio.", se_tem=True),
    stage("invest_vence", "Investimentos", "Vencendo", "gerencia", "GerencIA", "gerencia_investimentos", "Algum desses investimentos vai ser resgatado?",
          "Use gerencia_investimentos e conte os que vencem nos próximos 60 dias (o nome, o valor de hoje e o dia; o TOTAL é só o desses).", se_tem=True),
    stage("invest_novo", "Investimentos", "Novo", "gerencia", "GerencIA", "gerencia_novo_investimento", "Fez algum investimento novo?"),
    stage("fixos", "Finanças", "Fixos", "gerencia", "GerencIA", "gerencia_cadastros", "Algum fixo mudou de valor?",
          "Use gerencia_cadastros e conte os fixos (o nome e o valor de cada um).", se_tem=True),
    stage("lancados", "Finanças", "Lançamentos do mês", "gerencia", "GerencIA", "gerencia_lancamentos", "Algum desses lançamentos está errado?",
          "Use gerencia_lancamentos (sem período: o mês atual) e conte os 6 maiores gastos (o que foi, o valor e o dia).", se_tem=True),
    stage("bens", "Bens", "Conferir", "inventario", "InventarIA", "inventario_buscar_itens", "Algum bem mudou de valor?",
          "Use inventario_buscar_itens com o cômodo «Bens» e conte os bens (o nome e o valor de cada um).", so_com="bens", se_tem=True),
    stage("bem_novo", "Bens", "Novo", "inventario", "InventarIA", "inventario_cadastrar_itens", "Tem algum bem novo para cadastrar?", so_com="bens"),
    stage("valiosos", "Itens", "Mais valiosos", "inventario", "InventarIA", "inventario_buscar_itens", "Algum desses valores precisa mudar?",
          "Use inventario_buscar_itens com a ordem valor{do_comodo} e conte os 6 itens de maior valor (o nome e o valor).", se_tem=True),
    stage("repete", "Tarefas", "Que se repetem", "resolvia", "ResolvIA", "resolvia_repeticoes", "Alguma repetição precisa mudar?",
          "Use resolvia_repeticoes e conte as tarefas que se repetem (o nome e de quanto em quanto tempo).", se_tem=True),
    stage("hoje", "Tarefas", "Para hoje", "resolvia", "ResolvIA", "resolvia_tarefas", "Alguma dessas tarefas já foi feita?",
          "Use resolvia_tarefas e conte as atrasadas e as que vencem hoje (o nome e o prazo; o TOTAL é só o dessas).", se_tem=True, so_com="resolvia.prazos"),
    stage("agenda_hoje", "Agenda", "Hoje", "cronologia", "CronologIA", "cronologia_agenda", "Falta marcar algo como feito?",
          "Use cronologia_agenda só de hoje e conte o que ainda falta fazer hoje (o nome e o horário).", se_tem=True),
    stage("agenda_semana", "Agenda", "Esta semana", "cronologia", "CronologIA", "cronologia_agenda", "Algum compromisso da semana precisa mudar?",
          "Use cronologia_agenda de hoje a 7 dias e conte os compromissos (sem as rotinas e os remédios de todo dia), com o dia de cada um.", se_tem=True),
    stage("remedios", "Remédios", "Conferir", "cronologia", "CronologIA", "cronologia_cadastros", "Algum remédio mudou?",
          "Use cronologia_cadastros e conte só os remédios (o nome, a dose e a repetição de cada um).", se_tem=True),
    stage("placar", "Placar", "Pontos", "cronologia", "CronologIA", "cronologia_placar", "Quer dar pontos a alguém?",
          "Use cronologia_placar e conte o placar do período (cada pessoa e os pontos).", so_com="cronologia.recompensas"),
    stage("cupons", "Ofertas", "Cupons", "economia", "EconomIA", "economia_cupons", "Quer usar algum desses cupons?",
          "Use economia_cupons e conte até 5 cupons válidos (a loja, o código e a validade).", se_tem=True),
    stage("blocos", "Anotações", "Blocos", "memoria", "MemorIA", "memoria_resumo", "Quer anotar algo em algum bloco?",
          "Use memoria_resumo e conte os blocos de anotações (o nome de cada um)."),
    stage("novidades", "Novidades", "Equipamentos", "inventario", "InventarIA", "inventario_novidades", "Alguma dessas novidades pede uma tarefa?",
          "Use inventario_novidades{do_comodo} e conte as novidades (o item, o que é e a data; as novas primeiro).", so_com="novidades", se_tem=True),
    stage("sem_valor", "Itens", "Sem valor", "inventario", "InventarIA", "inventario_buscar_itens", "Quer informar o valor de algum desses itens?",
          "Use inventario_buscar_itens com valor_max 0{do_comodo} e conte os itens sem valor (o nome e o cômodo; até 8).", se_tem=True),
    stage("manut", "Manutenção", "Conferir", "cronologia", "CronologIA", "cronologia_cadastros", "Alguma dessas manutenções já foi feita?",
          "Use cronologia_cadastros{do_comodo} e conte só as manutenções (o nome e a próxima vez de cada uma).",
          pedido_sem_filtro=" (conte só as que citam «{onde}»)", se_tem=True),
    stage("manut_nova", "Manutenção", "Nova", "cronologia", "CronologIA", "cronologia_criar_compromisso", "Falta cadastrar alguma manutenção?"),
    stage("remedio_hoje", "Remédios", "De hoje", "cronologia", "CronologIA", "cronologia_resumo", "Algum desses remédios já foi tomado?",
          "Use cronologia_resumo e conte os remédios de hoje que ainda não foram tomados (o nome, de quem é e o horário; o TOTAL é só o desses).", se_tem=True),
    stage("sem_prazo", "Tarefas", "Sem prazo", "resolvia", "ResolvIA", "resolvia_tarefas", "Alguma dessas tarefas precisa de prazo?",
          "Use resolvia_tarefas{do_comodo} e conte as pendentes que não têm prazo (o nome e a lista; até 8; o TOTAL é só o dessas).", se_tem=True, so_com="resolvia.prazos"),
    stage("semana", "Tarefas", "Próximos 7 dias", "resolvia", "ResolvIA", "resolvia_resumo", "Alguma dessas tarefas precisa mudar de prazo?",
          "Use resolvia_resumo e conte as tarefas que vencem nos próximos 7 dias (o nome e o dia; o TOTAL é só o dessas).", se_tem=True, so_com="resolvia.prazos"),
    stage("atrasadas", "Finanças", "Contas atrasadas", "gerencia", "GerencIA", "gerencia_contas_a_pagar", "Alguma dessas contas atrasadas já foi paga?",
          "Use gerencia_contas_a_pagar e conte só as atrasadas (o nome, o valor e o vencimento; o TOTAL é só o dessas).", se_tem=True),
    stage("recebidos", "Finanças", "Recebimentos", "gerencia", "GerencIA", "gerencia_lancamentos", "Falta lançar algum recebimento do mês?",
          "Use gerencia_lancamentos (sem período: o mês atual) e conte só os recebimentos (o que foi, o valor e o dia)."),
    stage("fixo_novo", "Finanças", "Fixo novo", "gerencia", "GerencIA", "gerencia_novo_fixo", "Tem algum gasto fixo novo?"),
    stage("lista_limpar", "Compras", "Limpar a lista", "economia", "EconomIA", "economia_lista", "Algum item pode sair da lista?",
          "Use economia_lista e conte os itens da lista de compras (o nome de cada um; até 10).", se_tem=True),
    stage("folhas", "Anotações", "Últimas folhas", "memoria", "MemorIA", "memoria_buscar", "Alguma dessas anotações precisa ser atualizada?",
          "Use memoria_buscar sem nada e conte as 5 folhas editadas por último (o bloco e o título de cada uma).", se_tem=True),
    stage("saldo", "Finanças", "Saldo do caixa", "gerencia", "GerencIA", "gerencia_ajustar_saldo", "O saldo do caixa está certo?",
          "Use gerencia_resumo e conte só o saldo do caixa de hoje e quanto entrou e saiu no mês."),
    stage("sem_foto", "Itens", "Sem foto", "inventario", "InventarIA", "inventario_buscar_itens", "Quer mandar a foto de algum desses itens?",
          "Use inventario_buscar_itens com sem_foto true{do_comodo} e conte os itens sem foto (o nome e o cômodo; até 8).", se_tem=True),
    stage("parados", "Anotações", "Blocos parados", "memoria", "MemorIA", "memoria_resumo", "Algum desses blocos pode ser arquivado?",
          "Use memoria_resumo com parados_ha_dias 60 e conte os blocos parados (o nome e há quantos dias).", se_tem=True),
    stage("continuar", "Séries", "Continuar vendo", "odisseia", "OdisseIA", "odisseia_proximo_episodio", "Viu algum episódio novo?",
          "Use odisseia_resumo e conte só as séries em andamento (o nome, o episódio em que parou e quantos faltam; até 8).", se_tem=True),
    stage("quero_ver", "Filmes e séries", "Quero ver", "odisseia", "OdisseIA", "odisseia_marcar", "Já viu algum desses?",
          "Use odisseia_buscar com situacao quero e conte os filmes e as séries que a casa quer ver (o nome e o ano; até 8; sem os jogos).", se_tem=True, so_com="odisseia.filmes odisseia.series"),
    stage("em_alta", "Sugestões", "Em alta", "odisseia", "OdisseIA", "odisseia_lista_pronta", "Quer pôr algum desses na lista?",
          "Use odisseia_lista_pronta com lista alta e conte os títulos que ainda não estão na lista da casa (o nome e o tipo; até 8)."),
    stage("quero_jogar", "Jogos", "Quero jogar", "odisseia", "OdisseIA", "odisseia_marcar", "Já jogou algum desses?",
          "Use odisseia_buscar com tipo jogo e situacao quero e conte os jogos que a casa quer jogar (o nome e o ano; até 8).", se_tem=True, so_com="odisseia.jogos"),
    stage("reposto", "Reposição", "Já repôs", "economia", "EconomIA", "economia_reposto", "Repôs algum desses?",
          "Use economia_reposicao e conte o que está na hora de repor (o nome e quando venceu; até 8).", se_tem=True),
    stage("precos", "Lista", "Preços", "economia", "EconomIA", "economia_preco", "Quer saber o preço de algum desses?",
          "Use economia_lista e conte os itens da lista de compras (o nome de cada um; até 10).", se_tem=True),
    stage("pular", "Agenda", "Pular hoje", "cronologia", "CronologIA", "cronologia_pular", "Alguma coisa de hoje não vai acontecer?",
          "Use cronologia_agenda só de hoje e conte o que ainda falta fazer hoje (o nome e o horário).", se_tem=True),
    # tambem: outra ferramenta que precisa existir (a etapa lê um app e muda outro)
    stage("comece", "Tarefas", "Comece por aqui", "resolvia", "ResolvIA", "resolvia_comece_por_aqui", "Quer começar por alguma destas?",
          "Use resolvia_comece_por_aqui e conte as tarefas escolhidas para começar agora (o nome e o porquê de cada uma; até 5).", se_tem=True),
    stage("amanha", "Agenda", "Amanhã", "cronologia", "CronologIA", "cronologia_agenda", "Algum compromisso de amanhã precisa mudar?",
          "Use cronologia_agenda só de amanhã e conte os compromissos (sem as rotinas e os remédios de todo dia), com o horário de cada um.", se_tem=True),
    stage("faturas_email", "E-mail e banco", "Para conferir", "gerencia", "GerencIA", "gerencia_faturas_do_email", "Quer lançar algum desses?",
          "Use gerencia_faturas_do_email e conte o que espera a conferência: as faturas do e-mail, as compras do cartão e o extrato (de quem é, o total e quando chegou).", se_tem=True),
    stage("beneficios", "Benefícios", "Usados", "gerencia", "GerencIA", "gerencia_beneficios", "Usou algum desses benefícios?",
          "Use gerencia_beneficios e conte os benefícios (sem as milhas) com o que sobra no período de cada um e quando renova (até 8).", se_tem=True,
          so_com="gerencia.beneficios"),
    stage("milhas", "Milhas", "Saldo", "gerencia", "GerencIA", "gerencia_beneficios", "O saldo das milhas está certo?",
          "Use gerencia_beneficios e conte só as milhas: o programa, de quem é, o saldo de hoje e o que vence nos próximos 90 dias.", se_tem=True,
          so_com="gerencia.beneficios"),
    stage("oportunidades", "Investimentos", "Oportunidades", "gerencia", "GerencIA", "gerencia_oportunidades", "Quer aproveitar alguma dessas oportunidades?",
          "Use gerencia_oportunidades e conte as oportunidades de investimento (o que é, a taxa e por que vale; até 5; sem as assinaturas).", se_tem=True,
          so_com="gerencia.oportunidades"),
    stage("assinaturas", "Assinaturas", "Em promoção", "gerencia", "GerencIA", "gerencia_oportunidades", "Quer mudar de plano em alguma dessas assinaturas?",
          "Use gerencia_oportunidades e conte só as assinaturas em promoção (o serviço, o preço e até quando).", se_tem=True,
          so_com="gerencia.promocoes"),
    stage("contas_viagem", "Contas", "Contas do período", "gerencia", "GerencIA", "gerencia_marcar_pago", "Quer pagar alguma dessas contas antes de viajar?",
          "Use gerencia_contas_a_pagar dos próximos 30 dias e conte as contas (o nome, o valor e o dia).", se_tem=True),
    stage("avaliar", "Consumíveis", "Avaliação", "inventario", "InventarIA", "inventario_avaliar", "Quer a avaliação de algum desses consumíveis?",
          "Use inventario_buscar_itens com o cômodo «Consumíveis» e conte os consumíveis (o nome de cada um; até 10).", so_com="consumiveis", se_tem=True),
    stage("estreias", "Sugestões", "Estreias", "odisseia", "OdisseIA", "odisseia_lista_pronta", "Quer pôr alguma dessas estreias na lista?",
          "Use odisseia_lista_pronta com lista estreias e conte os títulos que ainda não estão na lista da casa (o nome e o tipo; até 8)."),
    stage("lancamentos", "Lançamentos", "Vão sair", "cronologia", "CronologIA", "cronologia_criar_compromisso", "Quer um lembrete na agenda de algum desses lançamentos?",
          "Use odisseia_resumo e conte os episódios e os jogos que vão sair (o nome, o episódio e o dia).", se_tem=True, tambem=("odisseia_resumo",),
          abre="/calendario?aba=calendario"),
    stage("ferias", "Agenda", "Férias", "cronologia", "CronologIA", "cronologia_ferias", "Quer ligar o modo férias para a viagem?",
          "Use cronologia_agenda de hoje a 30 dias e conte os compromissos (sem as rotinas e os remédios de todo dia), com o dia de cada um."),
    stage("remedios_levar", "Remédios", "Para a viagem", "economia", "EconomIA", "economia_por_na_lista", "Precisa comprar algum desses remédios antes de viajar?",
          "Use cronologia_cadastros e conte só os remédios (o nome e a dose de cada um). Se houver a ferramenta cronologia_remedios_da_viagem, use-a no "
          "lugar, sem nenhum campo (ela conta pelos Dias fora): diga de cada remédio quantos levar e quantos faltam em casa, os que faltam primeiro; o "
          "TOTAL é o dos que faltam mais o dos que não dizem quantos há em casa. Se ela disser que não há Dias fora, vale a primeira conta.", se_tem=True, tambem=("cronologia_cadastros",)),
    stage("lista_viagem", "Viagem", "Compras", "economia", "EconomIA", "economia_por_na_lista", "Precisa comprar algo para a viagem?"),
    stage("ligado", "Ligados", "Ligado ou aberto", "casa", "Home Assistant", "casa_estado", "Quer mexer em algum desses?",
          "Use casa_estado com ligados true{do_comodo} e conte o que está ligado ou aberto (o nome e o estado; até 8).", se_tem=True),
    # As visões prontas do casa_estado (tipo) e mais etapas de cada app, com as ferramentas que eles têm
    stage("energia", "Energia", "O que gasta agora", "casa", "Home Assistant", "casa_estado", "Quer desligar algum desses?",
          "Use casa_estado com tipo energia{do_comodo} e conte o que mais gasta agora (o nome, os watts e o cômodo; até 8).", se_tem=True),
    stage("luzes", "Luzes", "Acesas e cores", "casa", "Home Assistant", "casa_estado", "Quer mudar alguma luz?",
          "Use casa_estado com tipo luzes{do_comodo} e conte as luzes acesas (o nome, o brilho, a cor e o cômodo; até 8).", se_tem=True),
    stage("temperatura", "Clima", "Temperatura dos cômodos", "casa", "Home Assistant", "casa_estado", "Quer mudar a temperatura do ar?",
          "Use casa_estado com tipo temperatura{do_comodo} e conte a temperatura e a umidade de cada cômodo (e o ar ligado, com o alvo).", se_tem=True),
    stage("seguranca", "Segurança", "Portas e fechaduras", "casa", "Home Assistant", "casa_estado", "Quer trancar alguma porta?",
          "Use casa_estado com tipo seguranca{do_comodo} e conte as fechaduras, as portas e janelas abertas e o alarme (o nome e o estado).", se_tem=True),
    stage("baterias", "Baterias", "Fracas", "casa", "Home Assistant", "casa_estado", "Quer anotar alguma dessas para trocar?",
          "Use casa_estado com tipo baterias{do_comodo} e conte as baterias fracas (o nome, a carga e o cômodo; até 10). Se houver a "
          "ferramenta inventario_pilhas, use-a e diga também a pilha de cada uma (como CR2032).", se_tem=True),
    stage("sem_resposta", "Aparelhos", "Sem resposta", "casa", "Home Assistant", "casa_estado", "Algum desses precisa de atenção?",
          "Use casa_estado com tipo sem_resposta{do_comodo} e conte o que o Home Assistant não alcança (o nome e o cômodo; até 10).", se_tem=True),
    stage("aspirador", "Limpeza", "Aspirador", "casa", "Home Assistant", "casa_comando", "Quer ligar o aspirador?",
          "Use casa_estado com busca aspirador e conte cada aspirador (o nome e o estado; se não houver nenhum, diga).", se_tem=True, tambem=("casa_estado",)),
    stage("cenas", "Cenas", "Ligar uma cena", "casa", "Home Assistant", "casa_comando", "Quer ligar alguma cena?",
          "Use casa_estado com busca cena e conte as cenas da casa (o nome de cada uma; até 10).", se_tem=True, tambem=("casa_estado",)),
    stage("listas", "Listas", "Conferir", "resolvia", "ResolvIA", "resolvia_editar_lista", "Alguma lista precisa mudar?",
          "Use resolvia_resumo e conte as listas (o nome e quantas tarefas pendentes cada uma tem).", se_tem=True, tambem=("resolvia_resumo",)),
    stage("concluidas", "Tarefas", "Feitas", "resolvia", "ResolvIA", "resolvia_concluir_tarefa", "Alguma dessas precisa ser feita de novo?",
          "Use resolvia_tarefas com situacao concluidas e limite 10 e conte as tarefas concluídas (o nome e a lista).", se_tem=True),
    stage("externos", "Serviços externos", "Combinar", "resolvia", "ResolvIA", "resolvia_tarefas", "Já combinou algum desses serviços?",
          "Use resolvia_tarefas e conte só as tarefas com serviço externo (o nome, quem faz e o prazo; sem prazo, diga).", se_tem=True, so_com="resolvia.externos"),
    stage("pontos", "Pontos", "Quanto vale", "resolvia", "ResolvIA", "resolvia_pontos", "Alguma tarefa precisa valer outros pontos?",
          "Use resolvia_pontos e conte quanto vale cada tarefa (o nome e os pontos; até 10).", se_tem=True),
    stage("repete_nova", "Repetição", "Repetir sozinha", "resolvia", "ResolvIA", "resolvia_repeticoes", "Alguma tarefa devia se repetir sozinha?",
          "Use resolvia_repeticoes e conte as tarefas que já voltam sozinhas (o nome e de quanto em quanto tempo)."),
    stage("compras_rv", "Compras", "Lista do ResolvIA", "resolvia", "ResolvIA", "resolvia_concluir_tarefa", "Comprou algum desses?",
          "Use resolvia_resumo para achar a lista de compras (a que tem compra ou mercado no nome), depois resolvia_tarefas nela, e conte os itens pendentes (até 10).",
          se_tem=True, tambem=("resolvia_resumo",)),
    stage("horarios", "Horários", "Quando abrem", "memoria", "MemorIA", "memoria_editar_bloco", "Algum horário precisa mudar?",
          "Use memoria_resumo e conte os blocos que abrem sozinhos, com o período ou o horário de cada um (e de quem é).", se_tem=True, tambem=("memoria_resumo",)),
    stage("sem_horario", "Horários", "Sem horário", "memoria", "MemorIA", "memoria_editar_bloco", "Algum desses blocos devia abrir sozinho?",
          "Use memoria_resumo e conte os blocos que não abrem sozinhos (o nome e a categoria).", se_tem=True, tambem=("memoria_resumo",)),
    stage("bloco_agora", "Agora", "Bloco de agora", "memoria", "MemorIA", "memoria_acrescentar", "Quer anotar algo no bloco de agora?",
          "Use memoria_resumo e conte o bloco do momento (o nome e a folha aberta, com o começo do que ela tem).", tambem=("memoria_resumo",)),
    stage("categorias_mem", "Categorias", "Conferir", "memoria", "MemorIA", "memoria_editar_categoria", "Alguma categoria precisa mudar?",
          "Use memoria_resumo e conte as categorias, com quantos blocos tem cada uma.", se_tem=True, tambem=("memoria_resumo",)),
    stage("sem_categoria", "Sem categoria", "Blocos", "memoria", "MemorIA", "memoria_editar_bloco", "Quer pôr algum desses blocos numa categoria?",
          "Use memoria_resumo e conte os blocos sem categoria (o nome de cada um).", se_tem=True, tambem=("memoria_resumo",), so_com="memoria.categorias"),
    stage("arquivados", "Arquivados", "Voltar", "memoria", "MemorIA", "memoria_editar_bloco", "Algum bloco arquivado deve voltar?",
          "Use memoria_resumo com arquivados true e conte só os blocos arquivados (o nome de cada um).", se_tem=True, tambem=("memoria_resumo",)),
    stage("nova_anotacao", "Anotações", "Nova", "memoria", "MemorIA", "memoria_nova_folha", "Tem algo novo para anotar?"),
    stage("avaliados", "Sugestões", "Mais bem avaliados", "odisseia", "OdisseIA", "odisseia_adicionar", "Quer pôr algum desses na lista?",
          "Use odisseia_lista_pronta com lista avaliados e conte os títulos que ainda não estão na lista da casa (o nome e o tipo; até 8).", tambem=("odisseia_lista_pronta",)),
    stage("populares", "Sugestões", "Mais populares", "odisseia", "OdisseIA", "odisseia_adicionar", "Quer pôr algum dos populares na lista?",
          "Use odisseia_lista_pronta com lista populares e conte os títulos que ainda não estão na lista da casa (o nome e o tipo; até 8).", tambem=("odisseia_lista_pronta",)),
    stage("colecoes", "Coleções", "Para completar", "odisseia", "OdisseIA", "odisseia_adicionar_colecao", "Quer pôr alguma dessas coleções na lista?",
          "Use odisseia_lista_pronta com lista colecoes e conte as coleções que a casa ainda não completou (o nome e quantos faltam; até 6).", tambem=("odisseia_lista_pronta",)),
    stage("jogos_alta", "Jogos", "Em alta", "odisseia", "OdisseIA", "odisseia_adicionar", "Quer pôr algum desses jogos na lista?",
          "Use odisseia_lista_pronta com lista alta e tipo jogo e conte os jogos que ainda não estão na lista da casa (o nome; até 8).", tambem=("odisseia_lista_pronta",), so_com="odisseia.jogos"),
    stage("sem_categoria_od", "Sem categoria", "Títulos", "odisseia", "OdisseIA", "odisseia_marcar_varios", "Quer pôr algum desses numa categoria?",
          "Use odisseia_buscar e conte os títulos sem categoria (o nome e o tipo; até 10).", se_tem=True, tambem=("odisseia_buscar",)),
    stage("quem_viu", "Concluídos", "Quem viu", "odisseia", "OdisseIA", "odisseia_marcar_varios", "Falta marcar quem viu algum desses?",
          "Use odisseia_buscar com situacao visto e conte os últimos títulos concluídos (o nome e quem viu; até 8).", se_tem=True, tambem=("odisseia_buscar",), so_com="odisseia.historico"),
    stage("novo_titulo", "Filmes e séries", "Começou a ver", "odisseia", "OdisseIA", "odisseia_adicionar", "Começou a ver algo novo?", so_com="odisseia.filmes odisseia.series"),
    stage("aniversarios", "Aniversários", "Próximos", "cronologia", "CronologIA", "cronologia_agenda", "Precisa comprar algum presente?",
          "Use cronologia_agenda de hoje a 30 dias com busca aniversário e conte os aniversários (de quem e o dia).", se_tem=True),
    # As duas do prêmio ficam em grupos diferentes: com o prêmio já definido (TOTAL 0), a do Entregue fica.
    stage("consumiveis_semana", "Consumíveis", "Acabam esta semana", "inventario", "InventarIA", "inventario_buscar_itens", "Quer pôr algum na lista de compras?",
          "Use inventario_buscar_itens com acaba_em_dias 7 e conte os consumíveis que acabam até lá (o nome e o dia em que acaba; os que já acabaram também).",
          so_com="consumiveis", se_tem=True, tambem=("economia_por_na_lista",)),
    stage("assinaturas_uso", "Streaming", "Assinaturas em uso", "gerencia", "GerencIA", "gerencia_encerrar_fixo", "Alguma assinatura pode ser cancelada?",
          "Use gerencia_cadastros e veja os fixos das assinaturas de vídeo (o nome e o valor); depois use odisseia_buscar com situacao quero e por_servico true. "
          "Conte cada assinatura paga com quantos títulos a casa quer ver nela (as sem nenhum primeiro; o TOTAL é o das assinaturas pagas).",
          se_tem=True, tambem=("gerencia_cadastros", "odisseia_buscar")),
    stage("recursos", "Recursos", "Recursos novos", "inventario", "InventarIA", "inventario_buscar_recursos", "Quer que eu busque os recursos dos que ainda não têm?",
          "Use inventario_recursos e conte, de cada eletrônico com os recursos guardados, até dois recursos (o equipamento e o recurso; até 6 linhas); "
          "diga também quantos eletrônicos ainda não têm. O TOTAL é o dos que ainda não têm.", se_tem=True, tambem=("inventario_recursos",)),
    stage("equip_sem_manut", "Equipamentos", "Sem manutenção", "cronologia", "CronologIA", "cronologia_criar_compromisso", "Algum desses precisa de manutenção?",
          "Use cronologia_cadastros{do_comodo} e veja as manutenções (os equipamentos de cada uma); depois use inventario_buscar_itens{do_comodo} e conte os "
          "eletrônicos, os eletrodomésticos e as utilidades que não aparecem em nenhuma manutenção (o nome e o cômodo; até 8; o TOTAL é o desses).",
          pedido_sem_filtro=" do cômodo «{onde}» (o campo comodo)", se_tem=True, tambem=("cronologia_cadastros", "inventario_buscar_itens")),
    stage("premio", "Prêmio", "Do período", "cronologia", "CronologIA", "cronologia_definir_premio", "Qual vai ser o prêmio do placar?",
          "Use cronologia_placar e diga o prêmio deste período (quem vencer ganha o quê) e o do próximo, se já tiver. O TOTAL é 1 se este período ainda não tem prêmio e 0 se já tem.",
          se_tem=True, tambem=("cronologia_placar",), so_com="cronologia.recompensas"),
    stage("premio_entregue", "Entrega", "Prêmio entregue", "cronologia", "CronologIA", "cronologia_premio_entregue", "O prêmio já foi entregue?",
          "Use cronologia_placar e conte os períodos anteriores com vencedor e prêmio ainda não entregue (quem venceu, o prêmio e o período). O TOTAL é o desses.",
          se_tem=True, tambem=("cronologia_placar",), so_com="cronologia.recompensas"),
    # Cada uma no seu grupo, para o TOTAL 0 de outra não a tirar
    stage("repor_sozinho", "Repor sozinho", "Fora da reposição", "economia", "EconomIA", "economia_repor", "Quer que o EconomIA lembre de repor algum desses?",
          "Use economia_reposicao e veja o que já está na reposição; depois use inventario_buscar_itens com o cômodo «Consumíveis» e conte os consumíveis "
          "com duração que ainda não estão na reposição (o nome e a duração; até 8; o TOTAL é o desses).",
          so_com="consumiveis", se_tem=True, tambem=("economia_reposicao", "inventario_buscar_itens")),
    stage("sai_hoje", "Estreias de hoje", "Sai hoje", "odisseia", "OdisseIA", "odisseia_resumo", "Quer ver algum desses hoje?",
          "Use odisseia_resumo e conte só os episódios, os filmes e os jogos que saem hoje (o nome e o episódio; o TOTAL é só o dos de hoje).", se_tem=True),
    stage("energia_ontem", "Consumo", "Energia de ontem", "casa", "Home Assistant", "casa_historico", "Quer ver a que horas algum desses ficou ligado?",
          "Use casa_historico com tipo energia e dia ontem e conte o consumo de ontem de cada medidor, com o do dia anterior (até 8; do maior para o menor).", se_tem=True),
    stage("dicas", "Dicas", "Dicas de economia", "gerencia", "GerencIA", "gerencia_dicas", "Quer seguir alguma dessas dicas?",
          "Use gerencia_dicas e conte as dicas de economia (a assinatura e quanto sobra por ano; até 6; o TOTAL é só o das dicas).", se_tem=True),
    stage("novidades_conferir", "Conferência", "Conferir novidades", "inventario", "InventarIA", "inventario_conferir_novidades", "Quer que eu confira as novidades agora?",
          "Use inventario_novidades com limite 1 e diga de quando é a última conferência (conferido_em) e quantas novidades há. O TOTAL é 1 se a última "
          "conferência tem mais de 30 dias ou nunca foi feita e 0 se é mais nova.", so_com="novidades", se_tem=True, tambem=("inventario_novidades",)),
    # Com as ferramentas novas da casa (casa_tempo, casa_manutencao), a correria_lembrancas e as dos apps (GerencIA, EconomIA, ResolvIA,
    # InventarIA e OdisseIA); cada uma no seu grupo
    stage("tempo_hoje", "Tempo", "Tempo de hoje", "casa", "Home Assistant", "casa_tempo", "Quer mudar algum compromisso por causa do tempo?",
          "Use casa_tempo com dias 2 e conte o tempo de agora, a qualidade do ar (se vier) e a previsão de hoje e de amanhã. Use também cronologia_resumo: se "
          "ele trouxer avisos_de_perigo, conte-os antes de tudo (o aviso e até quando); sem eles, não fale disso. O TOTAL é 1 se há aviso de perigo, se a "
          "previsão de hoje tem chuva forte, tempestade, granizo ou mais de 60% de chance de chuva ou se a qualidade do ar não é Boa nem Moderada; 0 se não.", se_tem=True, tambem=("cronologia_editar_compromisso",)),
    stage("casa_em_dia", "Casa em dia", "Casa em dia", "casa", "Home Assistant", "casa_manutencao", "Quer criar uma tarefa para cuidar de algum desses?",
          "Use casa_manutencao e conte, nesta ordem: a correção urgente (se a resposta manda atualizar o Home Assistant hoje), as atualizações pendentes "
          "(com a versão), as automações desligadas e o último backup. O TOTAL é o das atualizações mais o das automações desligadas, mais 1 se há a "
          "correção urgente e mais 1 se o backup tem mais de uma semana.", se_tem=True, tambem=("resolvia_criar_tarefa",)),
    # O GerencIA faz a conta, sem a IA dele
    stage("fora_do_padrao", "Fora do padrão", "Gastos fora do padrão", "gerencia", "GerencIA", "gerencia_fora_do_padrao", "Quer corrigir algum desses lançamentos?",
          "Use gerencia_fora_do_padrao e conte o que foge do costume nos gastos do mês: o que veio mais caro, o que parece repetido e a compra grande "
          "(até 8; o TOTAL é o número da primeira linha, e 0 se ela diz que não há nada).", se_tem=True),
    stage("subiu", "Gastos", "O que mais subiu", "gerencia", "GerencIA", "gerencia_comparar_meses", "Quer rever algum desses gastos?",
          "Use gerencia_comparar_meses e conte o total dos dois meses e as categorias que subiram (até 6; o TOTAL é só o das que subiram).", se_tem=True),
    stage("projecao", "Projeção", "Projeção dos investimentos", "gerencia", "GerencIA", "gerencia_projecao", "Quer simular com um aporte por mês?",
          "Use gerencia_projecao com meses 12 e conte quanto há hoje e quanto os investimentos viram em um ano (o TOTAL é o dos investimentos).", se_tem=True),
    stage("promocao", "Preços bons", "Promoção de verdade", "economia", "EconomIA", "economia_historico_precos", "Quer aproveitar algum desses preços?",
          "Use economia_historico_precos sem produto e conte só os itens da lista que estão abaixo da média hoje (o preço, a loja e a média; até 8; "
          "o TOTAL é só o dos que estão abaixo da média).", se_tem=True),
    stage("precos_hoje", "Busca", "Preços de hoje", "economia", "EconomIA", "economia_buscar_agora", "Quer que eu busque os preços agora?",
          "Use economia_lista e diga quantos itens há na lista e quantos estão sem preço (o TOTAL é o dos itens da lista).", se_tem=True, tambem=("economia_lista",)),
    stage("memoria_ia", "Memória", "Memória da IA", "correria", "CorrerIA", "correria_esquecer", "Alguma dessas frases não vale mais?",
          "Use correria_lembrancas e conte as frases guardadas, com o número de cada uma (até 20).", se_tem=True, tambem=("correria_lembrancas",)),
    stage("paradas", "Paradas", "Tarefas paradas", "resolvia", "ResolvIA", "resolvia_editar_tarefa", "Quer dar um prazo a alguma dessas?",
          "Use resolvia_tarefas com na_lista_ha_dias 30 e quando sem_prazo e conte as tarefas sem prazo que estão na lista há mais de um mês "
          "(a tarefa e há quantos dias; até 8).", se_tem=True, tambem=("resolvia_tarefas",), so_com="resolvia.prazos"),
    stage("pendencias", "Pendências", "Pendências por lista", "resolvia", "ResolvIA", "resolvia_relatorio", "Quer ver as tarefas de alguma dessas listas?",
          "Use resolvia_relatorio e conte as pendentes e as atrasadas de cada lista (o TOTAL é o das pendentes).", se_tem=True),
    stage("garantias", "Garantias", "Garantias vencendo", "inventario", "InventarIA", "inventario_buscar_itens", "Quer acionar alguma dessas garantias?",
          "Use inventario_buscar_itens com garantia_em_dias 60 e conte os itens com a garantia que acaba nos próximos dois meses (o item e até quando; até 8). "
          # Com os Anexos do InventarIA, a nota fiscal ou a garantia de cada um (a ferramenta lê um item de cada vez)
          "Se houver a ferramenta inventario_anexos, use-a com o id de cada um (no máximo 6) e diga se a nota fiscal ou a garantia está anexada.",
          so_com="garantia", se_tem=True),
    stage("ver_hoje", "Sugestões de hoje", "O que ver hoje", "odisseia", "OdisseIA", "odisseia_sugerir", "Quer começar algum desses?",
          "Use odisseia_sugerir com quantos 5 e conte as sugestões, cada uma com o porquê.", se_tem=True),
    # Cada uma no seu grupo; o benefício novo fica no dos Benefícios: sem pedido, só pergunta
    stage("a_venda", "Vendas", "À venda", "inventario", "InventarIA", "inventario_marcar_vendido", "Algum desses já foi vendido?",
          "Use inventario_vendas e conte os itens à venda (o nome e o preço pedido; até 8; o TOTAL é só o dos que estão à venda).",
          se_tem=True, tambem=("inventario_vendas",)),
    stage("vendidos_lancar", "Recebimentos", "Vendidos sem lançar", "inventario", "InventarIA", "inventario_receber_venda",
          "Quer lançar no GerencIA o recebido de algum desses?",
          "Use inventario_vendas e conte os vendidos com recebimento_no_gerencia false (o nome, o valor da venda e o dia; até 8; o TOTAL é só o "
          "desses). Se gerencia_recebe é false, o TOTAL é 0.", se_tem=True, tambem=("inventario_vendas",)),
    stage("fipe", "Veículos", "Tabela FIPE", "inventario", "InventarIA", "inventario_editar_item", "Quer usar o valor da FIPE em algum desses veículos?",
          "Use inventario_buscar_itens com o cômodo «Bens» e, para cada veículo (até 4), use inventario_fipe com o id dele e conte o valor da "
          "FIPE, o valor gravado e a diferença (os sem o código FIPE ficam de fora; o TOTAL é o dos que têm).",
          so_com="bens", se_tem=True, tambem=("inventario_fipe", "inventario_buscar_itens")),
    stage("cotacoes", "Bolsa", "Cotações", "gerencia", "GerencIA", "gerencia_conferir_agora", "Quer atualizar as cotações agora?",
          "Use gerencia_investimentos e conte só os papéis da bolsa (o código, a quantidade, o valor e o dia da cotação; o TOTAL é o dos papéis).",
          se_tem=True, tambem=("gerencia_investimentos",)),
    stage("previsao", "Previsão", "Previsão do mês", "gerencia", "GerencIA", "gerencia_previsao_mes", "Quer rever algum gasto para o mês fechar melhor?",
          "Use gerencia_previsao_mes e conte o que já saiu, o que está marcado até o fim do mês, o dia a dia que ainda deve vir e o previsto, "
          "com a média dos últimos meses. O TOTAL é 1 se o previsto passa da média e 0 se não.", se_tem=True),
    stage("beneficio_novo", "Benefícios", "Novo", "gerencia", "GerencIA", "gerencia_novo_beneficio", "Tem algum benefício novo para guardar?"),
    stage("conta_luz", "Conta de luz", "Conta de luz", "gerencia", "GerencIA", "gerencia_conta_de_luz", "Quer ver o que mais gasta agora?",
          "Use gerencia_conta_de_luz e conte quanto a conta de luz já deu neste mês e a projeção do mês inteiro. O TOTAL é 1 com a conta de "
          "luz ligada e 0 se ela não está ligada no GerencIA.", se_tem=True, tambem=("casa_estado",)),
    stage("cambio_viagem", "Câmbio", "Câmbio de hoje", "gerencia", "GerencIA", "gerencia_cambio", "Quer converter algum valor para a viagem?",
          "Use gerencia_cambio e conte a cotação de hoje do dólar, do euro e da libra."),
    stage("combustivel", "Combustível", "Preço do combustível", "economia", "EconomIA", "economia_combustivel", "Quer um lembrete para abastecer no mais barato?",
          "Use economia_combustivel e conte o preço médio da gasolina e do etanol na cidade, o posto mais barato de cada e com qual dos dois "
          "abastecer, se ela disser (o TOTAL é o dos combustíveis com preço).", se_tem=True, tambem=("resolvia_criar_tarefa",)),
    stage("quero_ler", "Livros", "Quero ler", "odisseia", "OdisseIA", "odisseia_marcar", "Já leu algum desses?",
          "Use odisseia_buscar com tipo livro e situacao quero e conte os livros que a casa quer ler (o nome e o autor; até 8).",
          se_tem=True, so_com="odisseia.livros"),
    stage("rotinas_atrasadas", "Rotinas atrasadas", "Para hoje", "cronologia", "CronologIA", "cronologia_mudar_dia", "Alguma dessas fica para hoje?",
          "Use cronologia_resumo e conte as rotinas de hoje que estão atrasadas ou são de ontem e não foram feitas (o nome e há quantos dias; "
          "até 8; o TOTAL é só o dessas).", se_tem=True, tambem=("cronologia_resumo",)),
    # Com as leituras novas (GerencIA, ResolvIA, MemorIA), cada uma no seu grupo
    stage("metas", "Metas", "Vantagens dos benefícios", "gerencia", "GerencIA", "gerencia_metas", "Já dá para pegar alguma dessas vantagens?",
          "Use gerencia_metas e conte as vantagens dos benefícios: as que já dão primeiro, depois as mais perto (o que ganha e quanto falta; até 6; "
          "sem as que não têm como saber). O TOTAL é só o das que já dão.", se_tem=True),
    stage("gastos_mes", "Por categoria", "Gastos por categoria", "gerencia", "GerencIA", "gerencia_gastos_mes", "Alguma categoria passou do que você queria este mês?",
          "Use gerencia_gastos_mes e conte o total do mês e o gasto de cada categoria. Primeiro as que têm limite e já passaram dele ou chegaram a 90% (o "
          "nome, o valor e o limite); depois as outras, da maior para a menor (até 8 no total; o TOTAL é o das categorias).", se_tem=True),
    stage("por_pessoa", "Quem faz", "Quem faz o quê", "resolvia", "ResolvIA", "resolvia_por_pessoa", "Alguém está com tarefa demais?",
          "Use resolvia_por_pessoa e conte quantas tarefas abertas cada pessoa tem, com as atrasadas, e as da casa, sem dono. O TOTAL é o das "
          "pessoas com alguma tarefa; se houver a ferramenta resolvia_dividir_tarefas, some 1 quando há tarefas sem dono.", se_tem=True, so_com="resolvia.responsaveis"),
    stage("dia_fixo", "Dia fixo", "Voltar num dia certo", "resolvia", "ResolvIA", "resolvia_editar_tarefa", "Alguma tarefa deveria voltar sempre no mesmo dia?",
          "Use resolvia_repeticoes e conte as tarefas que voltam a cada tantos dias depois de concluídas (o nome e de quanto em quanto tempo; até 8; "
          "sem as que já voltam num dia da semana ou do mês). O TOTAL é só o dessas. Para mudar, resolvia_editar_tarefa com repetir_semana ou "
          "repetir_dia_mes.", se_tem=True, tambem=("resolvia_repeticoes",)),
    stage("lembretes_hoje", "Lembretes", "Lembretes de hoje", "memoria", "MemorIA", "memoria_editar_bloco", "Algum bloco de hoje precisa mudar de horário?",
          "Use memoria_lembretes_hoje e conte os blocos que abrem hoje, com a hora de cada um (os que já passaram por último).", se_tem=True,
          tambem=("memoria_lembretes_hoje",)),
    # O Salário por hora do GerencIA nas rondas, só com ele ligado e pronto lá (so_com horas: o Horas trabalhadas no Adicionar, app_options)
    stage("horas_hoje", "Horas", "Horas de hoje", "gerencia", "GerencIA", "gerencia_lancar_horas", "Quantas horas você trabalhou hoje?",
          "Use gerencia_horas e conte as horas lançadas neste mês, a previsão do mês e quanto vai no salário; diga se hoje já tem horas "
          "lançadas. O TOTAL é 1 se hoje ainda não tem horas lançadas e 0 se já tem.", so_com="horas", se_tem=True, tambem=("gerencia_horas",),
          depois="Para lançar, use gerencia_lancar_horas com as horas como eu disser (8, 7,5 ou 7:30), de hoje."),
    stage("horas_mes", "Horas do mês", "Horas do mês", "gerencia", "GerencIA", "gerencia_lancar_horas", "Falta lançar as horas de algum dia?",
          "Use gerencia_horas e conte as horas lançadas neste mês, a média por dia útil, a previsão do mês e quanto vai no salário, que entra "
          "no mês seguinte (os últimos dias lançados, até 6). O TOTAL é o número de dias com horas lançadas no mês.", so_com="horas",
          tambem=("gerencia_horas",), depois="Para lançar, use gerencia_lancar_horas uma vez para cada dia, com a data (AAAA-MM-DD) e as horas."),
    # O Procurar dos benefícios e o O mês fecha do GerencIA, o Simular o carrinho do EconomIA e o Apagar várias do ResolvIA
    stage("beneficios_cartoes", "Benefícios", "Benefícios dos cartões", "gerencia", "GerencIA", "gerencia_procurar_beneficios",
          "Quer que eu procure os benefícios dos seus cartões?",
          depois="Para procurar, use gerencia_procurar_beneficios com grupo cartoes (sem quais, só os cartões que ainda não têm benefício). A "
                 "procura roda em segundo plano: o que a IA achar fica em Mais › Benefícios do GerencIA, para conferir."),
    stage("mes_fecha", "O mês fecha", "O mês fecha", "gerencia", "GerencIA", "gerencia_mes_fecha", "O mês do caixa fecha no dia certo?",
          "Use gerencia_previsao_mes e diga de que dia a que dia vai o mês do caixa agora (sem o «de … a …» na resposta, o mês vai do dia 1 "
          "ao último dia).", tambem=("gerencia_previsao_mes",),
          depois="Para mudar, use gerencia_mes_fecha com o modo: ultimo (o último dia do mês), dia (com o dia, de 1 a 28) ou salario (com o "
                 "fixo do salário)."),
    stage("carrinho", "Onde comprar", "Simular carrinho", "economia", "EconomIA", "economia_carrinho", "Quer simular o carrinho no site da loja?",
          se_tem=True, depois="Para simular, use economia_carrinho com a loja (a do roteiro, se eu disser sim) e conte o total, o que está fora "
                              "do estoque, o frete e as promoções do carrinho."),
    stage("apagar_tarefas", "Para apagar", "Tarefas para apagar", "resolvia", "ResolvIA", "resolvia_apagar_tarefas", "Quer apagar alguma dessas de uma vez?",
          "Use resolvia_tarefas com na_lista_ha_dias 90 e conte as tarefas que estão na lista há mais de três meses (a tarefa, a lista e há "
          "quantos dias; até 8). O TOTAL é só o dessas.", se_tem=True, tambem=("resolvia_tarefas",),
          depois="Para apagar várias, use resolvia_apagar_tarefas uma vez só, com os ids de todas."),
    # Cada uma só pergunta o que dá para fazer (mudar, tirar, pagar, pôr na lista) e fica no seu grupo; os números vêm da ferramenta
    # indicadores, a dos Gráficos da casa
    stage("puladas", "Mais puladas", "Mais puladas", "cronologia", "CronologIA", "cronologia_editar_compromisso", "Alguma dessas precisa mudar de horário?",
          "Use cronologia_rotinas_esquecidas e conte as mais puladas (o nome, quem faz e quantas vezes foi pulada de quantas, com a taxa; até 6). "
          "O TOTAL é só o das mais puladas.", se_tem=True, tambem=("cronologia_rotinas_esquecidas",),
          depois="Para mudar o horário ou a repetição, use cronologia_editar_compromisso; para tirar, cronologia_apagar_compromisso."),
    stage("esquecidas", "Esquecidas", "Esquecidas", "cronologia", "CronologIA", "cronologia_mudar_dia", "Alguma dessas fica para hoje?",
          "Use cronologia_rotinas_esquecidas e conte as esquecidas (o nome, há quanto tempo e quantas foram feitas de quantas; até 6). "
          "O TOTAL é só o das esquecidas.", se_tem=True, tambem=("cronologia_rotinas_esquecidas",),
          depois="Para trazer para hoje, use cronologia_mudar_dia; para mudar a repetição, cronologia_editar_compromisso; para tirar, cronologia_apagar_compromisso."),
    stage("remedio_atraso", "Remédios atrasados", "Tomados com atraso", "cronologia", "CronologIA", "cronologia_editar_compromisso", "Quer mudar o horário de algum desses remédios?",
          "Use cronologia_indicadores e conte as doses de remédio esquecidas e as tomadas com atraso nos últimos 30 dias (os números que começam "
          "com doses_); depois, com cronologia_cadastros, diga o horário de cada remédio (até 6). O TOTAL é a soma das esquecidas e das atrasadas.",
          se_tem=True, tambem=("cronologia_indicadores", "cronologia_cadastros"), so_com="cronologia.remedios"),
    stage("boleto", "Boletos", "Conta com boleto", "cronologia", "CronologIA", "cronologia_marcar_feito", "Alguma dessas contas já foi paga?",
          # A agenda não diz os anexos e o cronologia_anexos lê um item de cada vez (sem o item, a lista dos que têm anexos)
          "Use cronologia_agenda de hoje a 14 dias e veja as contas que vencem até lá. Depois use cronologia_anexos sem o item, que lista os "
          "itens com anexos (o nome, o tipo, o id e quantos). Para cada conta que está nas duas, no máximo 6, use cronologia_anexos com o item "
          "(o id) e veja se um anexo é o boleto. Conte as contas com boleto (o nome, o dia, o valor e o nome do anexo). O TOTAL é só o dessas.",
          se_tem=True, tambem=("cronologia_agenda", "cronologia_anexos"), so_com="cronologia.contas"),
    stage("atrasadas_sobem", "Atrasadas crescendo", "Atrasadas crescendo", "resolvia", "ResolvIA", "resolvia_editar_tarefa", "Alguma dessas precisa de outro prazo?",
          "Use resolvia_indicadores: se há mais tarefas atrasadas agora do que há 7 dias, use resolvia_tarefas e conte as atrasadas (a tarefa e "
          "desde quando; até 8); se não cresceram, diga só quantas são. O TOTAL é o de atrasadas quando cresceram e 0 quando não.",
          se_tem=True, tambem=("resolvia_indicadores", "resolvia_tarefas"), so_com="resolvia.prazos"),
    stage("velhas", "Pendências velhas", "Há mais de 30 dias", "resolvia", "ResolvIA", "resolvia_editar_tarefa", "Alguma dessas pode sair da lista?",
          "Use resolvia_tarefas com na_lista_ha_dias 30 e conte as pendentes que estão na lista há mais de um mês, com prazo ou sem (a tarefa, de "
          "quem é e há quantos dias; até 8). O TOTAL é só o dessas.", se_tem=True, tambem=("resolvia_tarefas",),
          depois="Para passar para outra pessoa ou dar um prazo, use resolvia_editar_tarefa; para tirar, resolvia_apagar_tarefa."),
    stage("diario", "Diário", "Diário parado", "memoria", "MemorIA", "memoria_acrescentar", "Quer anotar algo agora?",
          "Use memoria_indicadores e diga há quantos dias ninguém escreve (dias_sem_escrever) e qual foi o último bloco escrito, se ela disser. "
          "O TOTAL é esse número de dias se for 14 ou mais e 0 se for menos.", se_tem=True, tambem=("memoria_indicadores",)),
    stage("abre_sem_escrita", "Abre sozinho", "Abre e ninguém escreve", "memoria", "MemorIA", "memoria_editar_bloco", "Algum desses horários pode sair?",
          "Use memoria_indicadores (abrem_sem_escrita) e memoria_resumo: conte os blocos que abrem sozinhos e em que ninguém escreveu nas últimas "
          "7 vezes (o bloco e quando abre; até 6). O TOTAL é o abrem_sem_escrita.", se_tem=True, tambem=("memoria_indicadores", "memoria_resumo")),
    stage("checklists", "Checklists", "Abertos há muito tempo", "memoria", "MemorIA", "memoria_editar_folha", "Algum desses itens já foi feito?",
          "Use memoria_indicadores (checklists_abertos_30d) e memoria_buscar: conte as folhas com itens de checklist abertos há 30 dias ou mais "
          "(a folha, o bloco e quantos itens; até 6). O TOTAL é o checklists_abertos_30d.", se_tem=True, tambem=("memoria_indicadores", "memoria_buscar")),
    stage("renda", "Renda comprometida", "Acima do limite", "gerencia", "GerencIA", "gerencia_encerrar_fixo", "Algum desses fixos pode sair?",
          "Use gerencia_indicadores: se a renda comprometida (renda_comprometida_pct) está com o sinal ruim, use gerencia_cadastros e conte os "
          "maiores fixos, parcelas e assinaturas (o nome e o valor; até 6); se não, diga só a porcentagem. O TOTAL é 1 se o sinal é ruim e 0 se não.",
          se_tem=True, tambem=("gerencia_indicadores", "gerencia_cadastros")),
    stage("cartao", "Cartão", "Perto do limite", "gerencia", "GerencIA", "gerencia_lancamentos", "Algum desses lançamentos está errado?",
          "Use gerencia_indicadores: se o uso do cartão (cartao_uso_pct) está com o sinal ruim, use gerencia_lancamentos e conte as maiores "
          "compras no cartão neste mês (o nome, o valor e o dia; até 6); se não, diga só quanto do limite foi usado. O TOTAL é 1 se o sinal é ruim e 0 se não.",
          se_tem=True, tambem=("gerencia_indicadores",)),
    stage("caixa", "Saldo previsto", "Negativo em 14 dias", "gerencia", "GerencIA", "gerencia_contas_a_pagar", "Alguma dessas contas pode mudar de dia?",
          "Use gerencia_indicadores (saldo_previsto): se o caixa fica negativo em algum dos próximos 14 dias, diga o primeiro dia e o valor e, com "
          "gerencia_contas_a_pagar, as contas que vencem até lá (o nome, o valor e o dia; até 6). O TOTAL é 1 se fica negativo e 0 se não.",
          se_tem=True, tambem=("gerencia_indicadores",)),
    stage("sem_marca", "Marcas", "Sem marca escolhida", "economia", "EconomIA", "economia_escolher_marca", "Quer que eu veja a marca mais em conta de algum desses?",
          "Use economia_lista e conte os itens da lista sem marca no nome (como «leite» ou «sabão em pó»; até 6). O TOTAL é só o desses.",
          se_tem=True, tambem=("economia_lista",),
          depois="Para escolher, use economia_escolher_marca com o produto e diga a mais em conta; para trocar o nome na lista, economia_mudar_item."),
    stage("repor_14", "Reposição 14 dias", "Acaba em 14 dias", "economia", "EconomIA", "economia_por_na_lista", "Quer pôr algum na lista de compras?",
          "Use economia_reposicao e conte o que está na hora de repor ou acaba nos próximos 14 dias e ainda não está na lista (o nome e o dia; até 8). "
          "O TOTAL é só o desses.", se_tem=True, tambem=("economia_reposicao",)),
    stage("novidades_jogos", "Novidades dos jogos", "Novidades dos jogos", "odisseia", "OdisseIA", "odisseia_marcar", "Quer voltar a jogar algum desses?",
          "Use odisseia_novidades e conte as novidades novas desde a última olhada (o jogo, o que é e a data; até 6). O TOTAL é só o das novas.",
          se_tem=True, tambem=("odisseia_novidades",), so_com="odisseia.jogos"),
    stage("parados_od", "Parados", "Parado há muito tempo", "odisseia", "OdisseIA", "odisseia_marcar", "Algum desses você largou de vez?",
          # O odisseia_buscar não tem a situação em andamento (só quero e visto); o parados do odisseia_indicadores são as séries e os livros em
          # andamento sem andar há mais de um mês (o detalhe diz os mais parados) e o odisseia_resumo, as séries em andamento
          "Use odisseia_indicadores e veja o parados (as séries e os livros em andamento sem andar há mais de um mês; o detalhe diz os mais "
          "parados e há quanto tempo). Depois use odisseia_resumo e conte as séries e os livros em andamento que estão parados (o nome, onde "
          "parou e há quanto tempo; até 6). O TOTAL é o parados.", se_tem=True, tambem=("odisseia_indicadores", "odisseia_resumo")),
    stage("quero_velho", "Quero antigo", "Na lista há muito tempo", "odisseia", "OdisseIA", "odisseia_apagar", "Algum desses pode sair da lista?",
          "Use odisseia_indicadores (quero_velhos) e odisseia_buscar com a situação quero: conte os que estão na lista há muito tempo (o nome, o "
          "tipo e desde quando; até 6). O TOTAL é o quero_velhos.", se_tem=True, tambem=("odisseia_indicadores", "odisseia_buscar")),
    # a casa toda, pelos números de todos os apps (a mesma leitura dos Gráficos da casa): a IA cuida pelas ferramentas de cada app
    stage("saude_casa", "Saúde da casa", "O que pede atenção", "correria", "CorrerIA", "correria_indicadores_da_casa", "Quer cuidar de algum desses agora?",
          "Use correria_indicadores_da_casa e conte os números com o sinal ruim (o módulo, o número e o valor; até 6). O TOTAL é o de números ruins.", se_tem=True),
    stage("piorou_casa", "O que piorou", "O que piorou no mês", "correria", "CorrerIA", "correria_indicadores_da_casa", "Quer fazer algo sobre algum desses?",
          "Use correria_indicadores_da_casa e compare os dois últimos meses fechados do mensal de cada módulo: conte o que piorou (o módulo, o número, "
          "antes e agora; até 6). O TOTAL é só o que piorou.", se_tem=True),
    # Voos das férias, preço de mercado, cotas das integrações (CorrerIA + 5 apps) e amados/odiados (InventarIA)
    stage("voos", "Voos", "Voos da viagem", "cronologia", "CronologIA", "cronologia_voos", "Falta cadastrar algum voo da viagem?",
          "Use cronologia_voos e conte os próximos voos acompanhados (o código, a rota, a data, a hora, o portão e se há atraso ou cancelamento; até 6). "
          "O TOTAL é o dos próximos voos (ou 1 se há férias marcadas e nenhum voo cadastrado).", abre="/mais/avisos"),
    stage("preco_mercado", "Preço de mercado", "Conferir preço de mercado", "inventario", "InventarIA", "inventario_preco_mercado",
          "Quer pesquisar o preço de mercado de algum desses itens?",
          "Use inventario_vendas e conte os itens à venda (o nome e o preço pedido; até 6). Se não houver nenhum à venda, use "
          "inventario_buscar_itens com a ordem valor e conte os 6 itens mais valiosos. O TOTAL é o dos itens contados.",
          se_tem=True, tambem=("inventario_vendas", "inventario_buscar_itens"),
          depois="Para consultar o preço de mercado usado, use inventario_preco_mercado com o id do item; se eu pedir para atualizar o valor, use inventario_editar_item."),
    stage("cotas", "Limites", "Limites das integrações", "correria", "CorrerIA", "correria_cotas", "Algum limite das integrações está acabando?",
          "Use correria_cotas e conte só as APIs gratuitas cujo uso já chegou a 80% ou mais do limite (o módulo, o nome da API, quanto foi usado e o limite; até 8). "
          "O TOTAL é só o das APIs com 80% ou mais (0 se todas estiverem folgadas).", se_tem=True),
    stage("gostos", "Gostos", "Amados e odiados", "inventario", "InventarIA", "inventario_gosto_consumivel",
          "Quer marcar algum produto nos seus gostos?",
          "Use inventario_amados_e_odiados e conte quantos itens amados e quantos odiados já existem (cite até 3 amados e até 3 odiados, sem arquivados).",
          so_com="consumiveis", tambem=("inventario_amados_e_odiados",),
          depois="Para marcar um consumível do inventário como item amado ou odiado, use inventario_gosto_consumivel; para marcar um item ou marca de fora do inventário, use inventario_odiar_marca."),
    # As funções opcionais de cada módulo: a etapa some com a opção desligada lá, porque a ferramenta sai da lista
    stage("reembolsos", "Reembolsos", "Faltam cair", "gerencia", "GerencIA", "gerencia_mudar_reembolso", "Algum desses reembolsos já caiu?",
          "Use gerencia_reembolsos e conte os que faltam cair (o gasto, quem devolve, quanto espera e o dia do pedido ou que falta pedir; os que passaram do prazo "
          "primeiro; até 8) e quanto falta no total. O TOTAL é o dos que faltam cair.", se_tem=True, tambem=("gerencia_reembolsos",),
          so_com="gerencia.reembolsos",
          depois="Para marcar que caiu, use gerencia_mudar_reembolso com a acao caiu e a entrada que gerencia_reembolsos diz que pode ser ele; com mais de "
                 "uma, pergunte qual. Se eu só disser que pedi, a acao é pedi."),
    stage("cardapio", "Cardápio", "Dias sem comida", "memoria", "MemorIA", "memoria_mudar_cardapio", "Quer escolher a comida de algum desses dias?",
          "Use memoria_cardapio e conte, dos próximos 7 dias, os que não têm nada escolhido e o que já está escolhido nos outros. Se vier "
          "usar_antes_de_vencer, diga as receitas que usam o que está para vencer. O TOTAL é só o dos dias sem nada escolhido.", se_tem=True,
          tambem=("memoria_cardapio",), so_com="memoria.cardapio"),
    stage("cardapio_compras", "Cardápio", "Ingredientes", "memoria", "MemorIA", "memoria_por_na_lista", "Quer pôr os ingredientes da semana na lista de compras?",
          "Use memoria_cardapio e conte as receitas escolhidas para os próximos 7 dias (o dia e o nome; só as que têm folha, onde ficam os "
          "ingredientes). O TOTAL é o dessas receitas.", se_tem=True, tambem=("memoria_cardapio",), so_com="memoria.cardapio",
          depois="Para pôr, use memoria_por_na_lista com semana true; se houver mais de um bloco com cardápio, mande o bloco."),
    stage("encomendas", "Encomendas", "A caminho", "correria", "CorrerIA", "correria_mudar_encomenda", "Alguma dessas encomendas já chegou?",
          "Use correria_encomendas e conte as que estão a caminho (o que é, a loja e quando chega; as atrasadas e as de hoje primeiro; até 8), sem as "
          "que já chegaram. O TOTAL é só o das que estão a caminho.", se_tem=True, tambem=("correria_encomendas",),
          depois="Para marcar, use correria_mudar_encomenda com a acao chegou. Se eu disser em que cômodo fica, use depois a acao guardar, que põe no InventarIA."),
    stage("vacinas", "Vacinas", "Faltam marcar", "cronologia", "CronologIA", "cronologia_marcar_vacina", "Alguma dessas vacinas já foi tomada?",
          "Use cronologia_vacinas e conte as que faltam marcar e as dos próximos 30 dias (a vacina, de quem e a idade ou o dia; até 8). O TOTAL é o das "
          "duas. Quem decide a dose é o posto de saúde.", se_tem=True, tambem=("cronologia_vacinas",), abre="/mais/avisos"),
    stage("carros", "Carros", "Quilômetros", "cronologia", "CronologIA", "cronologia_anotar_quilometros", "Quer anotar os quilômetros de algum carro?",
          "Use cronologia_carros e conte os carros, menos os que têm le_sozinho: os quilômetros da última leitura, o dia dela e o que falta para a "
          "próxima manutenção (como a troca de óleo). O TOTAL é o desses carros.", se_tem=True, tambem=("cronologia_carros",), abre="/mais/avisos"),
    stage("documentos", "Documentos", "Vencendo", "cronologia", "CronologIA", "cronologia_guardar_documento", "Algum desses documentos já foi renovado?",
          "Use cronologia_documentos e conte os vencidos e os que vencem nos próximos 60 dias (o documento, de quem e o dia; até 8), primeiro os que "
          "não valem até o fim de uma viagem (na_viagem). O TOTAL é só o desses.", se_tem=True, tambem=("cronologia_documentos",), abre="/mais/avisos",
          depois="Para mudar, use cronologia_guardar_documento com a pessoa, o documento e a validade nova. Não peça o número do documento."),
    stage("lendo", "Lendo", "Continuar lendo", "odisseia", "OdisseIA", "odisseia_marcar", "Leu mais algumas páginas?",
          "Use odisseia_lendo e conte os livros em andamento (o nome, quem lê, a página em que parou e de quantas; até 8).", se_tem=True,
          tambem=("odisseia_lendo",), so_com="odisseia.livros", depois="Para anotar, use odisseia_marcar com a pagina em que eu parei, e não quantas eu li."),
    stage("continuacoes", "Continuações", "Partes novas", "odisseia", "OdisseIA", "odisseia_adicionar", "Quer pôr alguma dessas continuações na lista?",
          "Use odisseia_continuacoes e conte as partes novas do que a casa já viu (o nome, de que saga é e quando sai; até 8).", se_tem=True,
          tambem=("odisseia_continuacoes",)),
    # No grupo da Quem faz o quê, que já leu as tarefas de cada um
    stage("dividir", "Quem faz", "Dividir", "resolvia", "ResolvIA", "resolvia_dividir_tarefas", "Quer dividir as tarefas entre vocês?", se_tem=True, so_com="resolvia.responsaveis",
          depois="Para dividir, chame primeiro resolvia_dividir_tarefas sem valer, com os ids das tarefas (resolvia_tarefas), e mostre a proposta. Só com o "
                 "meu sim, chame de novo com valer true."),
    # O acerto e as contas do ano só aparecem para quem divide e para quem já guarda: quem diz é o GerencIA
    stage("acerto", "Acerto", "Gastos divididos", "gerencia", "GerencIA", "gerencia_acertar", "Vocês já acertaram esses gastos?",
          "Use gerencia_acerto e conte quem deve a quem, quanto e de quantos gastos (uma linha para cada par de pessoas). O TOTAL é o dos acertos.",
          se_tem=True, tambem=("gerencia_acerto",), so_com="gerencia.dividir",
          depois="Para marcar, use gerencia_acertar com quem_deve e quem_recebe, uma vez para cada par, só dos que eu disser que já foram pagos."),
    stage("contas_ano", "Contas do ano", "Guardar o do mês", "gerencia", "GerencIA", "gerencia_contas_do_ano", "Já guardou o deste mês para as contas do ano?",
          "Use gerencia_contas_do_ano e conte quanto guardar por mês, quanto já está guardado e onde, e as próximas contas (como o IPVA, o IPTU e o seguro: o "
          "nome, o dia, o valor e quanto falta), sem as entradas. O TOTAL é 1 se onde_guarda diz um investimento e há quanto guardar por mês; 0 se não.",
          se_tem=True, tambem=("gerencia_atualizar_investimento",), so_com="gerencia.contas_do_ano",
          depois="Se eu disser quanto guardei: com um aporte deste mês a pagar para esse investimento (gerencia_contas_a_pagar), use gerencia_marcar_pago; sem "
                 "ele, gerencia_atualizar_investimento com o id de onde_guarda e o aporte. Nunca os dois."),
    stage("encomendas_viagem", "Encomendas na viagem", "Com a casa vazia", "correria", "CorrerIA", "correria_encomendas", "Quer combinar com alguém para receber alguma dessas?",
          "Se houver a ferramenta cronologia_resumo, veja nela os dias da viagem (ferias: de e ate); sem eles, valem os que eu disse nesta conversa. Use "
          "correria_encomendas e conte as que podem chegar com a casa vazia: as que chegam nesses dias (chega_em; com um prazo, até o ou_ate), as atrasadas e as "
          "sem dia certo (o que é, a loja e quando chega). Sem os dias da viagem, conte todas as que estão a caminho e diga que a viagem não está marcada no "
          "CronologIA. O TOTAL é só o dessas.", se_tem=True,
          depois="Se eu disser com quem combinar, crie a tarefa com resolvia_criar_tarefa, se houver a ferramenta. Se alguma já chegou, use "
                 "correria_mudar_encomenda com a acao chegou."),
    stage("novidades_assuntos", "Assuntos acompanhados", "O que saiu de novo", "correria", "CorrerIA", "correria_cuidar_do_assunto", "Gostou de alguma dessas novidades?",
          "Use correria_assuntos_acompanhados e conte as novidades de cada assunto (a novidade, o assunto, o porquê e o link), menos as que já têm o gosto anotado. O "
          "TOTAL é só o dessas.", se_tem=True, tambem=("correria_assuntos_acompanhados",),
          depois="Para anotar, use correria_cuidar_do_assunto com o id da novidade e fazer gostei ou nao_interessa, uma vez para cada uma que eu disser."),
    # Só no Adicionar etapa: quem quer põe na sua ronda
    stage("medidas", "Medidas", "Anotar", "cronologia", "CronologIA", "cronologia_anotar_medida", "Quer anotar alguma medida?",
          "Use cronologia_medidas e conte a última de cada tipo, de cada pessoa e pet (de quem, o que é, o número e o dia). Só os números e os dias: não diga se "
          "estão bons nem ruins. O TOTAL é o dessas medidas.", tambem=("cronologia_medidas",), abre="/mais/avisos",
          depois="Para anotar, use cronologia_anotar_medida, uma vez para cada medida; «12 por 8» é 120 e 80. Se eu não disser de quem é, pergunte só isso."),
    stage("emprestados", "Emprestados", "Com quem está", "inventario", "InventarIA", "inventario_editar_item", "Algum desses já foi devolvido?",
          "Use inventario_buscar_itens com emprestados true{do_comodo} e conte os itens emprestados (o item, com quem está e desde quando; o que está fora há mais "
          "tempo primeiro). O TOTAL é o dos emprestados.", se_tem=True, tambem=("inventario_buscar_itens",), so_com="inventario.areas|inventario.bens",
          pedido_sem_filtro=" e o cômodo «{onde}»", depois="Para marcar que voltou, use inventario_editar_item com o id e o emprestado_para vazio."),
    stage("antecipar", "Financiamentos", "Antecipar parcelas", "gerencia", "GerencIA", "gerencia_financiamentos", "Quer simular uma antecipação?",
          "Use gerencia_financiamentos e conte quanto falta de cada um que ainda não acabou (o nome, quanto falta para quitar hoje, quantas parcelas faltam e quando "
          "acaba). O TOTAL é o desses.", se_tem=True, so_com="gerencia.financiamentos",
          depois="Para simular, use gerencia_financiamentos com o financiamento e quanto eu penso em antecipar, e diga quantas parcelas corta, quanto economiza e se "
                 "vale mais do que investir. Nada é gravado, e o número oficial é o do banco."),
    # Um cômodo por vez, com a lista inteira: a pessoa olha em volta e diz o que não está
    stage("no_lugar", "No lugar", "Itens do cômodo", "inventario", "InventarIA", "inventario_conferir_comodo", "Os itens daqui estão todos no lugar?",
          "Use inventario_buscar_itens com o cômodo «{onde}» e limite 200 e conte todos os itens dele, menos os emprestados (só o nome). O TOTAL é o desses itens.",
          pedido_sem_onde="Um cômodo só: use inventario_resumo e escolha o que está há mais tempo sem conferir (o que não tem conferido_em vem antes), diga qual é, "
                          "e, com inventario_buscar_itens com esse cômodo e limite 200, conte todos os itens dele, menos os emprestados (só o nome). O TOTAL é o "
                          "desses itens.",
          se_tem=True, todos=True, tambem=("inventario_buscar_itens", "inventario_resumo"),
          depois="Se estiver tudo no lugar, use inventario_conferir_comodo com o cômodo, terminar true e o_resto aqui (num cômodo que já tem conferido_em, também "
                 "de_novo true). Se faltar algum, mande os ids dele em nao_achei, na mesma chamada. O que estiver em outro cômodo muda com inventario_mover_itens."),
]}}
for _x in MORE["mais"]["etapas"]:
    _x["orig"], _x["da"] = _x["id"], "mais"

# As rondas prontas montadas com as etapas do MORE (cada etapa leva o de "mais.<id>": no Adicionar etapa ela aparece uma vez só, pelo MORE)
def _extra_round(name, summary, ids):
    by_id = {e["id"]: e for e in MORE["mais"]["etapas"]}
    return {"nome": name, "onde": None, "resumo": summary, "de_mais": True, "etapas": [dict(copy.deepcopy(by_id[i]), de=f"mais.{i}") for i in ids]}


for _rid, _r in (("patrimonio", _extra_round("Ronda do patrimônio", "Saber quanto a casa tem e deixar os investimentos e os bens com o valor certo.",
                                               ["invest", "invest_vence", "invest_novo", "cotacoes", "oportunidades", "milhas", "bens", "bem_novo", "fipe", "valiosos", "sem_valor",
                                                "sem_foto", "a_venda", "preco_mercado", "vendidos_lancar", "novidades", "novidades_conferir", "garantias", "recursos"])),
                 ("semana", _extra_round("Ronda da semana", "Planejar a semana: o que vence, o que está parado e o que precisa de atenção.",
                                           ["hoje", "comece", "semana", "pendencias", "externos", "por_pessoa", "dividir", "agenda_semana", "aniversarios", "manut", "equip_sem_manut", "remedios",
                                            "consumiveis_semana", "cardapio", "atrasadas", "horas_mes", "placar", "premio", "premio_entregue", "combustivel"])),
                 # A do OdisseIA, sem cômodo
                 ("lazer", _extra_round("Ronda do lazer", "Escolher o que ver, jogar e ler, e manter as séries em dia.",
                                          ["continuar", "lendo", "quem_viu", "lancamentos", "quero_ver", "quero_jogar", "quero_ler", "ver_hoje", "em_alta", "estreias", "colecoes", "continuacoes", "novidades_assuntos",
                                           "assinaturas_uso"])),
                 # As do dia a dia e as de cada módulo
                 ("dia", _extra_round("Ronda do dia", "Começar o dia sabendo o tempo, a agenda, os remédios e por onde começar.",
                                        ["tempo_hoje", "temperatura", "agenda_hoje", "lembretes_hoje", "remedio_hoje", "rotinas_atrasadas", "hoje", "comece", "pular", "sai_hoje", "sem_resposta"])),
                 ("noite", _extra_round("Ronda da noite", "Fechar a casa antes de dormir e deixar o dia de amanhã pronto.",
                                          ["ligado", "luzes", "seguranca", "remedio_hoje", "horas_hoje", "agenda_hoje", "sai_hoje", "ver_hoje", "amanha"])),
                 ("financas", _extra_round("Ronda das finanças", "Deixar as contas em dia: as faturas, os lançamentos, o saldo e os benefícios.",
                                             ["faturas_email", "atrasadas", "lancados", "recebidos", "reembolsos", "horas_mes", "vendidos_lancar", "saldo", "beneficios",
                                              "beneficio_novo", "metas", "gastos_mes", "fora_do_padrao", "subiu", "previsao", "conta_luz", "projecao", "milhas", "assinaturas", "assinaturas_uso", "dicas"])),
                 ("anotacoes", _extra_round("Ronda das anotações", "Arrumar as anotações: o que está parado, sem horário ou sem categoria.",
                                              ["blocos", "folhas", "horarios", "lembretes_hoje", "sem_horario", "sem_categoria", "parados", "arquivados"])),
                 # A casa no Home Assistant, sem cômodo
                 ("aparelhos", _extra_round("Ronda dos aparelhos", "Ver no Home Assistant o que gasta, o que ficou aberto e o que precisa de cuidado.",
                                              ["ligado", "energia", "energia_ontem", "luzes", "temperatura", "seguranca", "baterias", "sem_resposta", "casa_em_dia", "aspirador", "equip_sem_manut", "recursos"])),
                 ("viagem", _extra_round("Ronda da viagem", "Viajar tranquilo: as contas pagas, os remédios na mala e a casa fechada.",
                                           ["ferias", "documentos", "voos", "contas_viagem", "cambio_viagem", "remedios_levar", "lista_viagem", "encomendas_viagem", "combustivel", "ligado", "luzes", "seguranca", "baterias"])),
                 # A Revisão do mês, dos números de todos os apps (o que os Gráficos da casa mostram), cada etapa com o que dá para fazer
                 ("revisao", _extra_round("Revisão do mês", "No começo do mês: a saúde da casa, o que piorou, o orçamento e o que acaba em 14 dias.",
                                            ["saude_casa", "piorou_casa", "caixa", "renda", "cartao", "subiu", "gastos_mes", "atrasadas_sobem", "velhas", "puladas",
                                             "esquecidas", "remedio_atraso", "diario", "checklists", "repor_14", "consumiveis_semana", "garantias", "quero_velho", "cotas"]))):
    DEFAULT[_rid] = _r


# E etapas do MORE dentro das rondas que não são feitas só delas, ou no meio de outras: (ronda, depois de qual etapa (None: no começo), [as do MORE])
for _rid, _after, _ids in (("casa", "rotina_sai", ["manut"]), ("casa", "manut", ["equip_sem_manut"]), ("casa", "item_mudou", ["sem_foto"]), ("casa", "pet", ["ligado"]),
                            ("compras", "acabando", ["repor_sozinho"]), ("compras", "ofertas", ["promocao", "cupons", "precos_hoje"]),
                            ("chegada", "fora", ["reposto"]),
                            ("mes", "contas", ["recebidos", "fixos", "saldo", "faturas_email"]), ("mes", "tarefas", ["repete"]),
                            ("mes", "repor", ["parados", "memoria_ia"]), ("mes", "itens", ["garantias"]), ("mes", "saldo", ["subiu"]), ("mes", "subiu", ["previsao"]),
                            # A casa no Home Assistant, que está sempre lá, também no mês (o dia, a noite e a viagem ganharam as delas acima)
                            ("mes", "memoria_ia", ["casa_em_dia", "baterias"]),
                            # Quem faz o quê e o dia fixo, depois das repetições
                            ("mes", "repete", ["por_pessoa", "dia_fixo"]),
                            # O carrinho depois do roteiro, e as tarefas para apagar depois do dia fixo
                            ("compras", "roteiro", ["carrinho"]), ("mes", "dia_fixo", ["apagar_tarefas"]),
                            # As etapas novas também nas rondas em que cabem
                            ("semana", "semana", ["velhas", "atrasadas_sobem"]), ("semana", "manut", ["puladas", "esquecidas"]),
                            ("semana", "remedios", ["remedio_atraso"]), ("financas", "atrasadas", ["boleto"]),
                            ("financas", "previsao", ["caixa", "renda", "cartao"]), ("anotacoes", "parados", ["diario", "abre_sem_escrita", "checklists"]),
                            ("compras", "limpar", ["sem_marca"]), ("lazer", "quero_ler", ["novidades_jogos", "parados_od", "quero_velho"]),
                            # As das funções opcionais
                            ("chegada", None, ["encomendas"]), ("compras", "repor", ["cardapio_compras"]), ("mes", "rotinas", ["vacinas", "carros", "documentos"]),
                            ("mes", "faturas_email", ["acerto", "contas_ano"]),
                            # Amados e odiados na chegada das compras
                            ("chegada", "consumivel", ["gostos"])):
    _by_id = {e["id"]: e for e in MORE["mais"]["etapas"]}
    _stages = DEFAULT[_rid]["etapas"]
    _k = next(i for i, e in enumerate(_stages) if e["id"] == _after) + 1 if _after else 0
    _stages[_k:_k] = [dict(copy.deepcopy(_by_id[i]), de=f"mais.{i}") for i in _ids]

# Quando a leitura não deixa texto nenhum, quem escreve a linha de cima é o app, pelo que sabe: o TOTAL que a IA deu (0: nada encontrado; N: quantos)
# ou, sem ele, que a leitura não deu. O nome do que se procura vem do grupo.
EMPTY = {"Reembolsos": ("Nenhum reembolso falta cair.", "reembolso", "reembolsos"), "Cardápio": ("Nada para escolher no cardápio.", "item no cardápio", "itens no cardápio"),
         "Encomendas": ("Nenhuma encomenda a caminho.", "encomenda a caminho", "encomendas a caminho"), "Vacinas": ("Nenhuma vacina para marcar.", "vacina", "vacinas"),
         "Carros": ("Nenhum carro para anotar.", "carro", "carros"), "Documentos": ("Nenhum documento vence nos próximos 60 dias.", "documento", "documentos"),
         "Lendo": ("Nenhum livro em andamento.", "livro em andamento", "livros em andamento"), "Continuações": ("Nenhuma continuação do que a casa já viu.", "parte nova", "partes novas"),
         "Tarefas": ("Nenhuma tarefa encontrada.", "tarefa", "tarefas"), "Rotinas": ("Nenhuma rotina encontrada.", "rotina", "rotinas"),
         "Itens": ("Nenhum item encontrado.", "item", "itens"), "Consumíveis": ("Nenhum consumível encontrado.", "consumível", "consumíveis"),
         "Compras": ("A lista está vazia.", "item na lista", "itens na lista"), "Lista": ("A lista está vazia.", "item na lista", "itens na lista"),
         "Agenda": ("Nenhum compromisso encontrado.", "compromisso", "compromissos"), "Finanças": ("Nada encontrado nas finanças.", "item", "itens"),
         "Ofertas": ("Nenhuma oferta nem cupom agora.", "oferta ou cupom", "ofertas ou cupons"), "Casa": ("Nenhum item encontrado.", "item", "itens"),
         "Onde comprar": ("Nenhuma loja com o preço da lista.", "loja com preço", "lojas com preço"), "Agora": ("Nenhum bloco para agora.", "bloco", "blocos"),
         "Anotações": ("Nada encontrado nas anotações.", "anotação", "anotações"), "Placar": ("Ninguém no placar.", "pessoa no placar", "pessoas no placar"),
         "Investimentos": ("Nenhum investimento encontrado.", "investimento", "investimentos"), "Bens": ("Nenhum bem encontrado.", "bem", "bens"),
         "Manutenção": ("Nenhuma manutenção encontrada.", "manutenção", "manutenções"), "Remédios": ("Nenhum remédio encontrado.", "remédio", "remédios"),
         "Novidades": ("Nenhuma novidade encontrada.", "novidade", "novidades"), "Séries": ("Nenhuma série em andamento.", "série", "séries"),
         "Filmes e séries": ("Nada em Quero ver.", "título", "títulos"), "Jogos": ("Nenhum jogo em Quero jogar.", "jogo", "jogos"),
         "Sugestões": ("Nada em alta agora.", "título", "títulos"), "Reposição": ("Nada na hora de repor.", "item", "itens"),
         "Benefícios": ("Nenhum benefício encontrado.", "benefício", "benefícios"), "Milhas": ("Nenhum programa de milhas.", "programa", "programas"),
         "Assinaturas": ("Nenhuma assinatura em promoção.", "assinatura", "assinaturas"), "Lançamentos": ("Nada vai sair nos próximos dias.", "lançamento", "lançamentos"),
         "Ligados": ("Nada ligado ou aberto.", "coisa ligada ou aberta", "coisas ligadas ou abertas"),
         "E-mail e banco": ("Nada para conferir.", "coisa para conferir", "coisas para conferir"), "Contas": ("Nenhuma conta a pagar.", "conta", "contas"),
         "Energia": ("Nada gastando agora.", "aparelho gastando", "aparelhos gastando"), "Luzes": ("Nenhuma luz acesa.", "luz acesa", "luzes acesas"),
         "Clima": ("Nenhum sensor de temperatura.", "cômodo", "cômodos"), "Segurança": ("Tudo fechado e trancado.", "porta ou fechadura", "portas e fechaduras"),
         "Baterias": ("Nenhuma bateria fraca.", "bateria fraca", "baterias fracas"), "Aparelhos": ("Tudo responde.", "aparelho sem resposta", "aparelhos sem resposta"),
         "Limpeza": ("Nenhum aspirador na casa.", "aspirador", "aspiradores"), "Cenas": ("Nenhuma cena na casa.", "cena", "cenas"),
         "Listas": ("Nenhuma lista encontrada.", "lista", "listas"), "Serviços externos": ("Nenhum serviço externo.", "serviço externo", "serviços externos"),
         "Pontos": ("Nenhuma tarefa com pontos.", "tarefa com pontos", "tarefas com pontos"),
         "Repetição": ("Nenhuma tarefa se repete.", "tarefa que se repete", "tarefas que se repetem"), "Horários": ("Nenhum bloco encontrado.", "bloco", "blocos"),
         "Categorias": ("Nenhuma categoria.", "categoria", "categorias"), "Sem categoria": ("Tudo tem categoria.", "sem categoria", "sem categoria"),
         "Arquivados": ("Nenhum bloco arquivado.", "bloco arquivado", "blocos arquivados"), "Coleções": ("Nenhuma coleção para completar.", "coleção", "coleções"),
         "Concluídos": ("Nada concluído ainda.", "título", "títulos"), "Aniversários": ("Nenhum aniversário nos próximos 30 dias.", "aniversário", "aniversários"),
         "Streaming": ("Nenhuma assinatura de vídeo paga.", "assinatura paga", "assinaturas pagas"),
         "Recursos": ("Todos os eletrônicos já têm os recursos.", "eletrônico sem os recursos", "eletrônicos sem os recursos"),
         "Equipamentos": ("Todos os equipamentos têm manutenção.", "equipamento sem manutenção", "equipamentos sem manutenção"),
         "Prêmio": ("O prêmio do período já está definido.", "período sem prêmio", "períodos sem prêmio"),
         "Entrega": ("Nenhum prêmio esperando a entrega.", "prêmio para entregar", "prêmios para entregar"),
         "Repor sozinho": ("Todos os consumíveis com duração já estão na reposição.", "consumível fora da reposição", "consumíveis fora da reposição"),
         "Estreias de hoje": ("Nada sai hoje.", "lançamento hoje", "lançamentos hoje"),
         "Consumo": ("Nenhum medidor de energia com histórico de ontem.", "medidor de energia", "medidores de energia"),
         "Dicas": ("Nenhuma dica de economia agora.", "dica de economia", "dicas de economia"),
         "Fora do padrão": ("Nenhum gasto fora do padrão neste mês.", "gasto fora do padrão", "gastos fora do padrão"),
         "Conferência": ("As novidades foram conferidas há pouco.", "conferência atrasada", "conferências atrasadas"),
         "O mês fecha": ("Não consegui ver quando o mês do caixa fecha.", "mês do caixa", "meses do caixa"),
         "Para apagar": ("Nenhuma tarefa parada há mais de três meses.", "tarefa parada há mais de três meses", "tarefas paradas há mais de três meses"),
         "Tempo": ("O tempo de hoje não atrapalha.", "aviso do tempo", "avisos do tempo"),
         "Casa em dia": ("O Home Assistant está em dia.", "coisa para cuidar", "coisas para cuidar"),
         "Gastos": ("Nenhuma categoria subiu.", "categoria subiu", "categorias subiram"),
         "Projeção": ("Nenhum investimento para projetar.", "investimento", "investimentos"),
         "Preços bons": ("Nenhum item da lista abaixo da média hoje.", "item abaixo da média", "itens abaixo da média"),
         "Busca": ("A lista está vazia.", "item na lista", "itens na lista"),
         "Memória": ("A Memória da IA está vazia.", "frase na Memória da IA", "frases na Memória da IA"),
         "Paradas": ("Nenhuma tarefa parada há mais de um mês.", "tarefa parada", "tarefas paradas"),
         "Pendências": ("Nenhuma tarefa pendente.", "tarefa pendente", "tarefas pendentes"),
         "Garantias": ("Nenhuma garantia acaba nos próximos dois meses.", "garantia vencendo", "garantias vencendo"),
         "Sugestões de hoje": ("Nada na lista para sugerir.", "sugestão", "sugestões"), "Vendas": ("Nada à venda.", "item à venda", "itens à venda"),
         "Recebimentos": ("Nenhuma venda esperando o lançamento.", "venda sem lançar", "vendas sem lançar"),
         "Veículos": ("Nenhum veículo com o código FIPE.", "veículo com o código FIPE", "veículos com o código FIPE"),
         "Bolsa": ("Nenhum papel da bolsa.", "papel da bolsa", "papéis da bolsa"),
         "Previsão": ("O mês vai fechar dentro da média.", "gasto acima da média", "gastos acima da média"),
         "Conta de luz": ("A conta de luz não está ligada ao consumo no GerencIA.", "conta de luz", "contas de luz"),
         "Câmbio": ("Não consegui a cotação de hoje.", "moeda", "moedas"),
         "Combustível": ("Sem preço de combustível para a cidade.", "combustível com preço", "combustíveis com preço"),
         "Livros": ("Nenhum livro em Quero ler.", "livro", "livros"), "Rotinas atrasadas": ("Nenhuma rotina atrasada.", "rotina atrasada", "rotinas atrasadas"),
         "Metas": ("Nenhuma vantagem para pegar agora.", "vantagem para pegar", "vantagens para pegar"),
         "Por categoria": ("Nenhum gasto neste mês.", "categoria com gasto", "categorias com gasto"),
         "Quem faz": ("Ninguém tem tarefa aberta.", "pessoa com tarefa", "pessoas com tarefa"),
         "Dia fixo": ("Nenhuma tarefa volta a cada tantos dias.", "tarefa que volta a cada tantos dias", "tarefas que voltam a cada tantos dias"),
         "Lembretes": ("Nenhum bloco abre hoje.", "bloco hoje", "blocos hoje"), "Horas": ("As horas de hoje já estão lançadas.", "dia sem horas", "dias sem horas"),
         "Horas do mês": ("Nenhuma hora lançada neste mês.", "dia com horas", "dias com horas"),
         "Mais puladas": ("Nenhuma rotina pulada demais.", "rotina pulada demais", "rotinas puladas demais"),
         "Esquecidas": ("Nenhuma rotina esquecida.", "rotina esquecida", "rotinas esquecidas"),
         "Remédios atrasados": ("Nenhuma dose esquecida nem atrasada.", "dose esquecida ou atrasada", "doses esquecidas ou atrasadas"),
         "Boletos": ("Nenhuma conta com boleto vence nos próximos 14 dias.", "conta com boleto", "contas com boleto"),
         "Atrasadas crescendo": ("As atrasadas não cresceram.", "tarefa atrasada", "tarefas atrasadas"),
         "Pendências velhas": ("Nenhuma pendência com mais de 30 dias.", "pendência velha", "pendências velhas"),
         "Diário": ("O diário está em dia.", "dia sem escrever", "dias sem escrever"),
         "Abre sozinho": ("Todo bloco que abre sozinho tem escrita.", "bloco sem escrita", "blocos sem escrita"),
         "Checklists": ("Nenhum checklist aberto há muito tempo.", "checklist aberto", "checklists abertos"),
         "Renda comprometida": ("A renda comprometida está no limite.", "aviso", "avisos"), "Cartão": ("O cartão está longe do limite.", "aviso", "avisos"),
         "Saldo previsto": ("O caixa não fica negativo nos próximos 14 dias.", "aviso", "avisos"),
         "Marcas": ("Todo item da lista tem marca.", "item sem marca", "itens sem marca"),
         "Reposição 14 dias": ("Nada para repor nos próximos 14 dias.", "item para repor", "itens para repor"),
         "Novidades dos jogos": ("Nenhuma novidade nova dos jogos.", "novidade nova", "novidades novas"),
         "Parados": ("Nada parado há muito tempo.", "título parado", "títulos parados"),
         "Quero antigo": ("Nada na lista há muito tempo.", "título antigo", "títulos antigos"),
         "Saúde da casa": ("Nada pede atenção agora.", "número pede atenção", "números pedem atenção"),
         "O que piorou": ("Nada piorou no último mês.", "número piorou", "números pioraram"), "Voos": ("Nenhum voo acompanhado.", "voo", "voos"),
         "Preço de mercado": ("Nenhum item para pesquisar preço de mercado.", "item", "itens"),
         "Limites": ("Todos os limites estão folgados.", "integração perto do limite", "integrações perto do limite"),
         "Gostos": ("Nenhum item amado ou odiado ainda.", "item", "itens"),
         "Acerto": ("Ninguém deve nada a ninguém.", "acerto em aberto", "acertos em aberto"),
         "Contas do ano": ("Nada para guardar neste mês.", "valor para guardar", "valores para guardar"),
         "Encomendas na viagem": ("Nenhuma encomenda chega com a casa vazia.", "encomenda", "encomendas"),
         "Assuntos acompanhados": ("Nada de novo nos assuntos.", "novidade", "novidades"),
         "Medidas": ("Nenhuma medida nos últimos 90 dias.", "medida", "medidas"),
         "Emprestados": ("Nada emprestado.", "item emprestado", "itens emprestados"),
         "Financiamentos": ("Nenhum financiamento em aberto.", "financiamento", "financiamentos"),
         "No lugar": ("Nenhum item para conferir.", "item", "itens")}

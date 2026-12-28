"""O que o quadro da Tela cheia pode mostrar: os modelos de cartão, os ícones, os tamanhos e os estilos."""

import re


SEGUNDOS = (15, 30, 60, 120, 300)  # as escolhas da tela; E o Outro, de MIN_SEG a MAX_SEG segundos
MIN_SEG, MAX_SEG = 5, 3600


def seg_ok(v):
    return isinstance(v, int) and not isinstance(v, bool) and MIN_SEG <= v <= MAX_SEG


def tempo_txt(v):
    """15 s, 2 min, 1 min 30 s."""
    return f"{v} s" if v < 60 else f"{v // 60} min" + (f" {v % 60} s" if v % 60 else "")


MAX_LISTAS = 105  # +encomendas; +cotas e voo (80 prontos, mais as 9 listas prontas); Eram 100
MAX_SENSORES = 8
MAX_PRONTA = 40  # Os sensores escolhidos para uma lista pronta (a casa toda pode ter muitas tomadas)
MAX_NOME = 40
ID_RE = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")
FORA = ("person", "device_tracker", "zone", "update", "automation", "script", "scene", "tts", "stt", "conversation", "ai_task", "notify", "persistent_notification")
# O que era fixo no painel da CronologIA também é uma lista pronta (FIXOS: ela desenha; aqui só se escolhe o bloco), e cada um começa onde estava
PRONTAS = (("tempo", "Tempo"), ("energia", "Energia agora"), ("comodos", "Energia por cômodo"), ("placar", "Placar"),
           ("aseguir", "A seguir"), ("depois", "Depois"), ("tarefasdia", "Tarefas do dia"), ("folha", "Folha do MemorIA"),
           ("agora", "Acontecendo agora"))
# O Acontecendo agora, que a CronologIA desenhava em cima do A seguir, é uma pronta à parte (a CronologIA 1.148.0 desenha; sem ela num bloco, o A
# seguir continua com os dois). Chega desligada (DESLIGADAS), também numa casa nova
FIXOS = ("aseguir", "depois", "tarefasdia", "folha", "placar", "agora")  # a CronologIA desenha (só na Tela cheia; o Placar também nos Gráficos)
SEM_SENSORES = ("placar", "tempo", "aseguir", "depois", "tarefasdia", "folha", "agora")  # as prontas que não têm sensores para escolher
DESLIGADAS = ("agora",)  # as prontas que começam desligadas em toda casa (o Tempo, só numa que já tinha o quadro)
# As que somam os medidores da casa, expostos ao Assist ou não: a IA fica sabendo que o valor está na tela
SO_NA_TELA = ("energia_hoje", "agua_hoje", "gas_hoje", "energia_mes", "solar")
# Três colunas da Tela cheia, cada uma com o bloco de cima, o do meio e o de baixo; cada bloco troca de lista no seu tempo
BLOCOS = ("esq_cima", "esq_meio", "esq_baixo", "meio_cima", "meio_meio", "meio_baixo", "dir_cima", "dir_meio", "dir_baixo")
NOME_BLOCO = {"esq_cima": "Superior esquerdo", "esq_meio": "Meio esquerdo", "esq_baixo": "Inferior esquerdo",
              "meio_cima": "No alto, no meio", "meio_meio": "Centro", "meio_baixo": "Embaixo, no meio",
              "dir_cima": "Superior direito", "dir_meio": "Meio direito", "dir_baixo": "Inferior direito"}
BLOCO_ANTIGO = {"esquerda": "esq_baixo", "meio": "meio_baixo", "direita": "dir_baixo"}  # os dois blocos de antes da 1.76.0
BLOCO_PRONTA = {"placar": "meio_baixo", "aseguir": "esq_cima", "depois": "esq_meio", "tarefasdia": "meio_cima", "folha": "dir_cima",
                "agora": "meio_meio"}  # onde cada pronta começa (o Acontecendo agora num bloco vazio de início: não divide a vez com outra)
DIAS = ("Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo")
DIAS_TEMPO = 3  # a previsão em texto: hoje e os próximos dois dias
DIAS_PREVISAO = 5  # A previsão desenhada (o Agora e a Tela cheia): hoje e os próximos quatro
DIAS_CURTOS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
CHOVE = ("rainy", "pouring", "lightning-rainy", "snowy-rainy")
# Os quadros prontos que se adicionam (no Novo quadro, uma vez cada) e se apagam como os da pessoa. Os da casa vêm do Home Assistant (os estados e as
# áreas); os dos apps, da ferramenta agora de cada um (a mesma do Hoje nos apps dos Gráficos). (tipo, nome, o que mostra, app)
MODELOS = (
    ("clima", "Clima da casa", "A temperatura e a umidade de cada cômodo.", ""),
    ("luzes", "Luzes acesas", "As luzes acesas agora e onde estão.", ""),
    ("aberturas", "Portas e janelas", "O que está aberto ou destrancado agora.", ""),
    ("baterias", "Baterias fracas", "As baterias com 20% ou menos.", ""),
    ("tarefas", "Tarefas", "As atrasadas e as que vencem hoje.", "resolvia"),
    ("agenda", "Agenda de hoje", "Remédios, rotinas, contas e compromissos que faltam hoje.", "cronologia"),
    ("anotacoes", "Anotações", "O bloco de agora e os próximos.", "memoria"),
    ("contas", "Contas", "As atrasadas e as que vencem nos próximos dias.", "gerencia"),
    ("estoque", "Consumíveis e garantias", "O que acaba nesta semana e as garantias que vencem.", "inventario"),
    ("compras", "Compras", "O que está na hora de repor e a lista de compras.", "economia"),
    ("estreias", "Filmes, séries e jogos", "O que sai hoje e os próximos episódios.", "odisseia"),
    # Mais cinco da casa e cinco dos apps
    ("tocando", "Tocando agora", "O que cada TV ou caixa de som está tocando.", ""),
    ("ar", "Ar-condicionado", "Os ligados, com o modo e a temperatura escolhida.", ""),
    ("seguranca", "Fechaduras e alarme", "O alarme e cada fechadura, as destrancadas antes.", ""),
    ("sem_resposta", "Sem resposta", "Os aparelhos que o Home Assistant não alcança.", ""),
    ("casa_em_dia", "Casa em dia", "As atualizações pendentes, as automações desligadas e o último backup.", ""),
    ("remedios", "Remédios de hoje", "Os remédios atrasados, os da hora e os de mais tarde.", "cronologia"),
    ("atrasadas", "Tarefas atrasadas", "Só as tarefas que já passaram do prazo.", "resolvia"),
    ("episodios", "Episódios", "As séries com episódio novo para ver.", "odisseia"),
    ("combustivel", "Combustível", "O preço médio e o menor de cada combustível na sua cidade.", "economia"),
    ("saldo", "Saldo e mês", "O saldo de hoje, o que entrou e saiu no mês e a previsão de gastos.", "gerencia"),
    # Mais seis da casa e sete dos apps
    ("presenca", "Quem está em casa", "Cada pessoa da casa e onde está.", ""),
    ("movimento", "Movimento agora", "Os sensores de movimento e de presença ligados, por cômodo.", ""),
    ("ligados", "Ligados agora", "As tomadas, os interruptores e os ventiladores ligados.", ""),
    ("energia_hoje", "Energia de hoje", "O consumo do dia de cada medidor, e o do dia anterior.", ""),
    ("aspirador", "Aspirador", "O que o robô está fazendo e a bateria.", ""),
    ("despertadores", "Despertadores", "O próximo alarme do celular de cada pessoa.", ""),
    ("aniversarios", "Aniversários", "Os aniversários dos próximos 7 dias, da agenda.", "cronologia"),
    ("manutencoes", "Manutenções", "As manutenções vencidas e as de hoje.", "cronologia"),
    ("faturas", "Faturas do cartão", "As faturas que vencem nos próximos 45 dias.", "gerencia"),
    ("investimentos", "Investimentos", "O patrimônio e o valor de hoje de cada investimento.", "gerencia"),
    ("lista_compras", "Lista de compras", "O que está na lista e onde está mais barato.", "economia"),
    ("continuar", "Continuar assistindo", "As séries em andamento, onde parou e quantos faltam.", "odisseia"),
    ("garantias", "Garantias", "As garantias que vencem.", "inventario"),
    # O gerencia_metas do GerencIA 1.117.0
    ("metas", "Metas", "O que falta para ganhar mais nos benefícios.", "gerencia"),
    # Mais nove da casa e dez dos apps
    ("alertas", "Alertas da casa", "Fumaça, gás, monóxido e vazamento de água.", ""),
    ("ar_casa", "Ar da casa", "O CO₂ e a poeira fina de cada cômodo: bom, médio ou ruim.", ""),
    ("agua_hoje", "Água de hoje", "O consumo do dia de cada medidor de água, e o do dia anterior.", ""),
    ("energia_mes", "Energia do mês", "O consumo do mês até agora, em kWh e em reais.", ""),
    ("internet", "Internet", "A velocidade de download e de upload e o ping.", ""),
    ("celulares", "Celulares da casa", "A bateria do celular de cada pessoa.", ""),
    ("plantas", "Plantas", "As que pedem água, pela umidade da terra.", ""),
    ("campainha", "Campainha", "Quando tocou pela última vez.", ""),
    ("sol", "Sol de hoje", "A hora em que o sol nasce e se põe.", ""),
    ("cambio", "Câmbio", "O dólar, o euro e a libra de hoje.", "gerencia"),
    ("milhas", "Milhas", "O saldo de cada programa e o que vence.", "gerencia"),
    ("a_venda", "À venda", "Os itens anunciados e o preço pedido.", "inventario"),
    ("quero_ver", "Quero ver", "Os filmes e as séries da lista da casa.", "odisseia"),
    ("amanha", "Compromissos de amanhã", "A agenda do dia seguinte.", "cronologia"),
    ("gastos_mes", "Gastos do mês", "As categorias que mais gastaram no mês.", "gerencia"),
    ("assinaturas", "Assinaturas", "Quanto a casa paga por mês em cada serviço.", "gerencia"),
    ("promocoes", "Promoções", "Os itens da lista em oferta agora.", "economia"),
    ("por_pessoa", "Quem faz o quê", "Quantas tarefas cada pessoa tem.", "resolvia"),
    ("lembretes", "Lembretes de hoje", "Os blocos que abrem hoje e a que horas.", "memoria"),
    ("rondas", "Rondas para fazer", "As rondas atrasadas e há quantos dias.", ""),
    ("gas_hoje", "Gás de hoje", "O consumo de gás do dia, e o do dia anterior.", ""),
    ("solar", "Energia solar", "O que os painéis geraram hoje e o que foi para a rede.", ""),
    ("beneficios", "Benefícios", "O que sobra de cada benefício e até quando.", "gerencia"),
    ("fora_padrao", "Gastos fora do padrão", "O que veio mais caro, repetido ou grande no mês.", "gerencia"),
    ("cupons", "Cupons", "Os cupons válidos, com o código e a validade.", "economia"),
    ("comece", "Por onde começar", "As tarefas que o Comece por aqui escolheu.", "resolvia"),
    ("semana", "Próximos 7 dias", "Os compromissos dos próximos dias.", "cronologia"),
    ("quero_jogar", "Quero jogar", "Os jogos da lista da casa.", "odisseia"),
    ("quero_ler", "Quero ler", "Os livros da lista da casa.", "odisseia"),
    # O Salário por hora e as contas da hora
    ("horas", "Horas do mês", "As horas lançadas, a média por dia útil e a previsão do salário.", "gerencia"),
    ("contas_hoje", "Contas de hoje e amanhã", "As contas atrasadas e as que vencem hoje ou amanhã.", "gerencia"),
    # O gráfico da casa que cabe num quadro (o indicadores de cada app)
    ("saude", "Saúde da casa", "A nota da casa (0 a 100) e os números que pedem atenção em todos os apps.", ""),
    # Mais cinco dos números de cada app (os Gráficos da casa) e os das Rotinas esquecidas da CronologIA 1.191.0 e das Novidades dos jogos do
    # OdisseIA 0.52.0
    ("piorou", "O que piorou no mês", "Os números que pioraram do penúltimo para o último mês, em todos os apps.", ""),
    ("acaba", "O que acaba em 14 dias", "Os consumíveis, a reposição, as garantias e o caixa que acabam ou vencem logo.", ""),
    ("orcamento", "Orçamento × realizado", "O gasto do mês em mercado, farmácia e combustível contra a média dos meses.", "gerencia"),
    ("pendencias", "Pendências atrasadas", "As atrasadas, as que vencem hoje e as paradas há mais de 30 dias.", "resolvia"),
    ("paradas_mem", "Diário e blocos parados", "Os dias sem escrever, os blocos parados e os checklists abertos.", "memoria"),
    ("puladas", "Mais puladas e esquecidas", "As rotinas da casa que estão ficando para trás.", "cronologia"),
    ("novidades_jogos", "Novidades dos jogos", "O que saiu dos jogos acompanhados; as novas primeiro.", "odisseia"),
    # O que subiu, o preço de hoje contra a média, as compras da semana com a economia e os feriados com as pontes; cada um com o bom em verde e o
    # ruim em vermelho
    ("subiram", "Gastos que subiram", "As categorias que gastaram mais neste mês do que no anterior, até hoje.", "gerencia"),
    ("precos", "Preço subiu ou caiu", "Os itens da lista com o preço de hoje abaixo ou acima da média.", "economia"),
    ("compras_semana", "Compras da semana", "O que repor nesta semana e a loja onde a lista sai mais barata.", "economia"),
    ("feriados", "Feriados e pontes", "Os próximos feriados e os que dão fim de semana longo ou ponte.", "cronologia"),
    # Cotas de todos os apps + cartão de embarque do próximo voo
    ("cotas", "Cotas das integrações", "Quanto do limite gratuito das integrações de cada app já foi usado.", ""),
    ("voo", "Próximo voo", "Quanto tempo falta para o voo, destino, horário e portão.", "cronologia"),
    # Painel único de atrasados + lista rápida de itens amados e odiados 1.196.0: as cópias de um álbum do Google Fotos (fotos.py); só na Tela cheia
    ("fotos", "Fotos", "As fotos de um álbum do Google Fotos, em ordem aleatória, na Tela cheia.", ""),
    ("atencao", "Atenção agora", "Só o que está atrasado agora: remédios, rotinas, contas e tarefas.", ""),
    ("amados", "Amados e odiados", "Os itens amados e odiados do InventarIA, para acertar nas compras.", "inventario"),
    # Os dois números que o agora do InventarIA manda desde a 1.215.0 dele
    ("por_fazer", "InventarIA: por fazer", "As notas por lançar e as novidades para ler.", "inventario"),
    # Dos e-mails das lojas
    ("encomendas", "Encomendas", "O que chega hoje e o que está a caminho.", ""),
)
MODELO = {m[0]: m for m in MODELOS}
# O recurso do app de que cada quadro pronto depende (o recursos do correria.json): desligado no app, o quadro fica indisponível no Novo quadro, sai
# dos Gráficos e da Tela cheia e não pergunta nada ao app; sem dizer, vale
SO_COM = {"combustivel": "economia.postos",
          "quero_jogar": "odisseia.jogos", "quero_ler": "odisseia.livros", "episodios": "odisseia.series", "continuar": "odisseia.series",
          "remedios": "cronologia.remedios", "manutencoes": "cronologia.manutencao", "placar": "cronologia.recompensas",
          "beneficios": "gerencia.beneficios", "milhas": "gerencia.beneficios", "metas": "gerencia.beneficios", "horas": "gerencia.horas",
          "por_pessoa": "resolvia.responsaveis", "pendencias": "resolvia.prazos", "novidades_jogos": "odisseia.jogos",
          "feriados": "cronologia.feriados",
          "amados": "inventario.consumiveis"}
# O que sai da Tela cheia com a visita, o dinheiro, a saúde e as contas; em cada quadro a pessoa muda (some_visita). O que a CronologIA desenha (o A
# seguir, as Tarefas do dia…) fica, sem os remédios nem as contas
SOME_VISITA = frozenset(("contas", "saldo", "faturas", "investimentos", "metas", "milhas", "gastos_mes", "assinaturas", "beneficios", "fora_padrao",
                         "horas", "contas_hoje", "saude", "piorou", "acaba", "orcamento", "subiram", "remedios", "atencao"))
TIPO_VISITA = ("remedio", "conta")  # as linhas da Agenda de hoje que somem
# Os quadros prontos que são uma parte do agora do app (o filtro de cada linha e o que diz sem nenhuma)
FILTRO = {
    "remedios": (lambda l: l.get("tipo") == "remedio", "Nenhum remédio agora"),
    "atrasadas": (lambda l: l.get("tom") == "atrasado", "Nenhuma atrasada"),
    "episodios": (lambda l: l.get("tipo") == "serie", "Nenhum episódio novo"),
    "manutencoes": (lambda l: l.get("tipo") == "manutencao", "Nenhuma manutenção para agora"),
    "garantias": (lambda l: l.get("tipo") == "garantia", "Nenhuma garantia vencendo"),
    # O agora do InventarIA traz também as notas por lançar e as novidades para ler: aqui, só o que o nome diz. O True: o total do app conta (menos
    # os outros), porque ele manda só as primeiras linhas
    "estoque": (lambda l: l.get("tipo") in ("consumivel", "garantia"), "Tudo em dia", True),
}
# Os quadros prontos que leem outra ferramenta do app (não o agora): (app, ferramenta, argumentos); o texto de cada uma chega em
# apps["<app>:<ferramenta>"] (o server.py busca, guardado 10 minutos)
EXTRAS = {
    "combustivel": (("economia", "combustivel", {}),),
    "saldo": (("gerencia", "resumo", {}), ("gerencia", "previsao_mes", {})),
    "aniversarios": (("cronologia", "agenda", {"busca": "aniversario", "limite": 20}),),
    "faturas": (("gerencia", "contas_a_pagar", {}),),
    "investimentos": (("gerencia", "investimentos", {}),),
    "lista_compras": (("economia", "lista", {}),),
    "continuar": (("odisseia", "resumo", {}),),
    "metas": (("gerencia", "metas", {}),),
    # O quarto item, quando há, é o nome do guardado (a mesma ferramenta com outros argumentos)
    "cambio": (("gerencia", "cambio", {}),),
    "milhas": (("gerencia", "beneficios", {}),),
    "a_venda": (("inventario", "vendas", {}),),
    "quero_ver": (("odisseia", "buscar", {"situacao": "quero", "limite": 20}),),
    "amanha": (("cronologia", "agenda", {"de": "amanha", "ate": "depois de amanha", "limite": 500}, "cronologia:agenda_amanha"),),
    "gastos_mes": (("gerencia", "gastos_mes", {}),),
    "assinaturas": (("gerencia", "assinaturas", {}),),
    "promocoes": (("economia", "promocoes", {}),),
    "por_pessoa": (("resolvia", "por_pessoa", {}),),
    "lembretes": (("memoria", "lembretes_hoje", {}),),
    # 1.81.0 (o Benefícios usa a mesma leitura das Milhas, gerencia:beneficios)
    "beneficios": (("gerencia", "beneficios", {}),),
    "fora_padrao": (("gerencia", "fora_do_padrao", {}),),
    "cupons": (("economia", "cupons", {}),),
    "comece": (("resolvia", "comece_por_aqui", {}),),
    "semana": (("cronologia", "agenda", {"limite": 500}, "cronologia:agenda_semana"),),  # O máximo dele (com 100, os remédios e as rotinas tomavam o lugar)
    "quero_jogar": (("odisseia", "buscar", {"situacao": "quero", "tipo": "jogo", "limite": 20}, "odisseia:buscar_jogos"),),
    "quero_ler": (("odisseia", "buscar", {"situacao": "quero", "tipo": "livro", "limite": 20}, "odisseia:buscar_livros"),),
    # 1.117.0 (as Contas de hoje e amanhã usam a mesma leitura das Faturas do cartão, gerencia:contas_a_pagar)
    "horas": (("gerencia", "horas", {}),),
    "contas_hoje": (("gerencia", "contas_a_pagar", {}),),
    "puladas": (("cronologia", "rotinas_esquecidas", {}),),
    "novidades_jogos": (("odisseia", "novidades", {}),),
    "subiram": (("gerencia", "comparar_meses", {}),),
    "precos": (("economia", "historico_precos", {}),),
    "compras_semana": (("economia", "reposicao", {}), ("economia", "roteiro", {})),
    "feriados": (("cronologia", "feriados", {"quantos": 6}),),
    "voo": (("cronologia", "voos", {}),),
    "amados": (("inventario", "amados_e_odiados", {}),),
    # O quadro é da casa; o InventarIA só diz a pilha de cada um
    "baterias": (("inventario", "pilhas", {}),),
}
BATERIA_FRACA = 20
# os sensores de temperatura que não são do cômodo (o do processador de um roteador, o de uma bateria)
NAO_E_CLIMA = re.compile(r"cpu|processador|processor|chip|soc\b|bateria|battery|nvme|disco|disk|core|placa|board|gpu", re.I)


def sem_sensores(p):
    """Uma lista pronta sem sensores para escolher: o Tempo, o Placar e os quadros prontos (MODELOS)."""
    return p in SEM_SENSORES or p in MODELO


# Cada lista diz como mostrar (estilo) e em quantas colunas; só fica guardado o que é diferente do de início da lista
ESTILOS = ("linhas", "cartoes", "proprio")
ESTILO_PADRAO = {}  # Os prontos começam no desenho próprio (VIS); o Ar-condicionado, em cartões
# O desenho próprio de cada quadro pronto (estilo proprio, o de início deles): numeros (cada valor grande num quadrinho), barras (quanto cada um,
# numa barra), estado (o que está ligado, aberto ou em casa, com o ponto), agenda (a hora à esquerda e a linha do dia), lista (o que fazer, com a
# faixa da cor do prazo), capas (os filmes, as séries, os jogos e os livros) e cartoes (o Ar-condicionado). Quem desenha é a tela daqui e a
# CronologIA; uma lista da pessoa (os sensores) não tem desenho próprio.
VIS = {
    "clima": "numeros", "internet": "numeros", "cambio": "numeros", "combustivel": "numeros", "saldo": "numeros", "solar": "numeros",
    "sol": "numeros", "ar_casa": "numeros", "horas": "numeros",
    "energia_hoje": "barras", "agua_hoje": "barras", "gas_hoje": "barras", "energia_mes": "barras", "gastos_mes": "barras",
    "assinaturas": "barras", "investimentos": "barras", "por_pessoa": "barras", "metas": "barras", "celulares": "barras",
    "baterias": "barras", "plantas": "barras", "comodos": "barras",
    "luzes": "estado", "aberturas": "estado", "seguranca": "estado", "ligados": "estado", "movimento": "estado", "presenca": "estado",
    "alertas": "estado", "sem_resposta": "estado", "casa_em_dia": "estado", "tocando": "estado", "campainha": "estado",
    "aspirador": "estado",
    "agenda": "agenda", "amanha": "agenda", "semana": "agenda", "remedios": "agenda", "lembretes": "agenda", "anotacoes": "agenda",
    "aniversarios": "agenda", "despertadores": "agenda",
    "tarefas": "lista", "atrasadas": "lista", "comece": "lista", "manutencoes": "lista", "contas": "lista", "faturas": "lista",
    "estoque": "lista", "garantias": "lista", "compras": "lista", "lista_compras": "lista", "promocoes": "lista", "cupons": "lista",
    "a_venda": "lista", "fora_padrao": "lista", "beneficios": "lista", "milhas": "lista", "rondas": "lista",
    "contas_hoje": "lista", "saude": "lista",
    "piorou": "lista", "acaba": "lista", "pendencias": "lista", "paradas_mem": "lista", "puladas": "lista", "novidades_jogos": "lista",
    "subiram": "barras", "precos": "estado", "compras_semana": "lista", "feriados": "estado",  # No estado, o verde e o vermelho
    "orcamento": "barras",
    "estreias": "capas", "episodios": "capas", "continuar": "capas", "quero_ver": "capas", "quero_jogar": "capas", "quero_ler": "capas",
    "ar": "cartoes",
    "cotas": "barras",
    "voo": "voo",
    "atencao": "lista",
    "amados": "estado",
    "por_fazer": "numeros",
    "encomendas": "lista",
}
COLUNAS = (1, 2, 3)
# Os que só têm o que mostrar com os aparelhos do Home Assistant (no site sem ele, nem aparecem)
DOS_APARELHOS = frozenset(("energia", "comodos", "clima", "luzes", "aberturas", "baterias", "tocando", "ar", "seguranca", "sem_resposta", "casa_em_dia", "movimento", "ligados",
                           "energia_hoje", "aspirador", "alertas", "ar_casa", "agua_hoje", "energia_mes", "internet", "plantas", "campainha", "sol", "gas_hoje", "solar"))
SEM_ESTILO = ("placar", "tempo", "energia", "aseguir", "depois", "tarefasdia", "folha", "agora", "fotos")  # desenhadas do jeito delas (o placar, a previsão, a rosca, a CronologIA)
# O tamanho do Placar; só o compacto fica guardado
TAMANHOS = ("conforto", "compacto")
# O ícone de cada quadro nos cartões (quem desenha escolhe o desenho); uma linha pode trazer o dela (cartao.ic)
IC_PAGINA = {"piorou": "aviso", "acaba": "consumivel", "orcamento": "saldo", "pendencias": "tarefa", "paradas_mem": "bloco",
             "puladas": "rotina", "novidades_jogos": "jogo",
             "subiram": "aviso", "precos": "compras", "compras_semana": "compras", "feriados": "evento",
             "clima": "temperatura", "luzes": "luz", "aberturas": "porta", "baterias": "bateria", "tarefas": "tarefa", "agenda": "evento",
             "anotacoes": "bloco", "contas": "conta", "estoque": "consumivel", "compras": "compras", "estreias": "serie", "tocando": "tocando",
             "ar": "ligado", "seguranca": "trava", "sem_resposta": "sem_sinal", "casa_em_dia": "atualizar", "remedios": "remedio",
             "atrasadas": "tarefa", "episodios": "serie", "combustivel": "combustivel", "saldo": "dinheiro", "comodos": "energia",
             "presenca": "sensor", "movimento": "sensor", "ligados": "energia", "energia_hoje": "energia", "aspirador": "atualizar",
             "despertadores": "evento", "aniversarios": "evento", "manutencoes": "manutencao", "faturas": "conta", "investimentos": "dinheiro",
             "lista_compras": "compras", "continuar": "serie", "garantias": "garantia", "metas": "dinheiro",
             "alertas": "sensor", "ar_casa": "vento", "agua_hoje": "umidade", "energia_mes": "energia", "internet": "sensor",
             "celulares": "bateria", "plantas": "umidade", "campainha": "porta", "sol": "calor", "cambio": "dinheiro", "milhas": "dinheiro",
             "a_venda": "dinheiro", "quero_ver": "serie", "amanha": "evento", "gastos_mes": "dinheiro", "assinaturas": "conta",
             "promocoes": "compras", "por_pessoa": "tarefa", "lembretes": "bloco",
             "rondas": "tarefa", "gas_hoje": "combustivel", "solar": "calor", "beneficios": "beneficio", "fora_padrao": "aviso",
             "cupons": "beneficio", "comece": "tarefa", "semana": "evento", "quero_jogar": "jogo", "quero_ler": "livro",
             "horas": "horas", "contas_hoje": "conta",
             "saude": "aviso",
             "cotas": "sensor", "voo": "voo",
             "atencao": "aviso", "amados": "consumivel",
             "por_fazer": "tarefa", "encomendas": "consumivel"}
# os tipos das linhas do agora dos apps que viram o ícone do cartão (os mesmos do Hoje nos apps)
IC_TIPO = ("remedio", "rotina", "conta", "manutencao", "evento", "tarefa", "lista", "compras", "repor", "consumivel", "garantia", "fatura",
           "aviso", "beneficio", "oportunidade", "saldo", "bloco", "serie", "filme", "jogo", "livro",
           "horas", "nota", "novidade", "recall")  # As horas do GerencIA e o que é novo no InventarIA


def estilo_de(l):
    """(estilo, colunas) de uma lista: o guardado ou o de início (o Ar-condicionado em cartões; em cartões, 2 colunas)."""
    p = l.get("pronta") or ""
    e = l.get("estilo") if l.get("estilo") in ESTILOS and (l.get("estilo") != "proprio" or p in VIS) else ESTILO_PADRAO.get(p, "proprio" if p in VIS else "linhas")
    if e == "proprio" and VIS[p] != "cartoes":  # O desenho próprio decide as colunas (menos o dos cartões)
        return e, 1
    c = l.get("colunas") if l.get("colunas") in COLUNAS and not isinstance(l.get("colunas"), bool) else (2 if e in ("cartoes", "proprio") else 1)
    return e, c


def _pronta(p, n, ligada=True):
    return {"id": p, "nome": n, "pronta": p, "bloco": BLOCO_PRONTA.get(p, "esq_baixo"), "ligada": ligada and p not in DESLIGADAS, "sensores": []}


PADRAO = {"ligado": True, "trocas": {b: 60 for b in BLOCOS}, "listas": [_pronta(p, n) for p, n in PRONTAS]}


def some_visita(l):
    """O quadro sai da Tela cheia com a visita: o que a pessoa escolheu ou o de início dele."""
    v = l.get("some_visita")
    return v if isinstance(v, bool) else l.get("pronta") in SOME_VISITA


def com_visita(q):
    """O quadro sem o que a visita não vê."""
    return dict(q, listas=[dict(l, ligada=False) if some_visita(l) else l for l in q["listas"]])


def agora_com_visita(apps):
    """O agora dos apps sem os remédios e as contas da CronologIA (a Agenda de hoje)."""
    v = (apps or {}).get("cronologia")
    if not isinstance(v, dict):
        return apps
    linhas = v.get("linhas") or []
    fica = [l for l in linhas if not (isinstance(l, dict) and l.get("tipo") in TIPO_VISITA)]
    return {**apps, "cronologia": {**v, "linhas": fica, "total": max(len(fica), (v.get("total") or 0) - (len(linhas) - len(fica)))}}


def bloco_de(v, pronta=""):
    """O bloco guardado (também os nomes de antes da 1.76.0: esquerda, meio) ou o de início da lista."""
    b = BLOCO_ANTIGO.get(v, v)
    return b if b in BLOCOS else BLOCO_PRONTA.get(pronta, "esq_baixo")


def _nome(v, falta):
    n = " ".join(str(v or "").split())[:MAX_NOME]
    if not n:
        raise ValueError(falta)
    return n

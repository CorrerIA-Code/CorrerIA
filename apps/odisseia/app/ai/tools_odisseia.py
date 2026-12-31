"""As ferramentas do CorrerIA: ler e mudar os títulos com as mesmas regras da tela (title_rules.py). O contrato é o de todos os apps da família:
GET /api/integracao/ferramentas dá a lista, e POST {nome, argumentos, pessoa, cliente} chama uma; um argumento que não vale volta como
erro (400) com a frase do que vale, para a IA tentar de novo."""
import json
from datetime import date, datetime, timedelta

from integrations import gamerpower
from integrations import igdb as G
from shared import manual
from services.number_options import NUMBERS
from shared import house_numbers
from services import age_rating
from services import title_rules as R
from services import pace as RT
from services import leaving_soon as SD
from services import sagas as SG
from integrations import streaming_services as ST
from integrations import tmdb as T
from shared.text import fold_symbols

INSTRUCTIONS = ("OdisseIA: os filmes, as séries, os jogos e os livros da casa: o que cada pessoa quer ver ou já viu (as duas situações, "
              "quero e visto; num jogo, quero é Quero jogar e visto é Jogado; num livro, Quero ler e Lido), o episódio em que parou numa série (em "
              "andamento: em Quero ver, com algum episódio visto), a categoria (as da casa, uma lista para cada tipo), "
              "onde assistir no Brasil (dados da JustWatch) e as plataformas de um jogo. Os ids dos títulos "
              "começam com t. Para marcar o episódio seguinte ao último visto, use proximo_episodio; para um episódio "
              "certo, marcar com temporada e episodio. Para pôr um título novo, adicionar procura pelo nome (filmes e "
              "séries no TMDB, jogos no IGDB, livros no Google Books, também pelo autor, ou pelo ISBN na BrasilAPI; diga o tipo; os livros "
              "não têm listas prontas nem coleções; para só procurar um livro, buscar_livro); uma série inteira já vista é adicionar com situacao visto "
              "(marca até o último episódio que saiu). Uma coleção inteira de uma vez (uma saga de filmes ou uma série "
              "de jogos): adicionar_colecao. Num livro, Lendo é Quero ler com a página em que parou: marcar com pagina "
              "(0 volta para Quero ler); o que a casa está lendo, lendo. Num jogo, Jogando é Quero jogar marcado como jogando: "
              "marcar com jogando true (false volta para Quero jogar).")
STATUS = list(R.STATUSES)
# Com Opções › Guardar o que foi concluído desligado, o que vale também (no GET das ferramentas e na Conversa)
NO_HISTORY = (" O Guardar o que foi concluído está desligado na casa: o OdisseIA serve só para o que está acontecendo agora, e o "
                 "título só está na lista (sem situação: nada de Visto, Jogado ou Lido). Terminou um título: apagar tira da lista "
                 "(o desfazer_apagar traz de volta). O que foi concluído antes não aparece nas ferramentas.")
# Sem guardar o que foi concluído, os textos não falam das situações e as ferramentas não têm a situacao (o livro continua com a página: Lendo)
NO_HISTORY_SWAP = [
    ("o que cada pessoa quer ver ou já viu (as duas situações, quero e visto; num jogo, quero é Quero jogar e visto é Jogado; num "
     "livro, Quero ler e Lido)", "o que a casa quer ver, jogar e ler (o que está na lista agora)"),
    ("; uma série inteira já vista é adicionar com situacao visto (marca até o último episódio que saiu)", ""),
]
NO_STATUS = ("buscar", "adicionar", "adicionar_colecao", "marcar", "marcar_varios")
NO_HISTORY_DESC = {
    "resumo": ("Quantos títulos há em cada situação", "Quantos títulos de cada tipo há na lista"),
    "adicionar_colecao": (" Com situacao visto, só os que já saíram, e os que já estavam na lista viram Visto (num jogo, Jogado).", ""),
    "marcar": ("Muda a situação (quero ou visto), a categoria,", "Muda a categoria,"),
    "marcar_varios": ("a categoria, quem vê e a situação de vários títulos", "a categoria e quem vê de vários títulos"),
    "proximo_episodio": ("Marca como visto o episódio seguinte ao último visto de uma série.",
                         "Marca o episódio seguinte ao último assistido de uma série (no último de uma série que acabou, ela sai da lista)."),
    "graficos": ("em Quero ver, concluídos e em andamento; quantos entraram e quantos foram concluídos por mês,", "em Quero ver e em andamento;"),
    "indicadores": (", quantos entraram na lista e quantos foram concluídos (e a fila do mês)", ""),
}


def instructions(d):
    if R.store_completed(d):
        return INSTRUCTIONS
    txt = INSTRUCTIONS
    for a, b in NO_HISTORY_SWAP:
        txt = txt.replace(a, b)
    return txt + NO_HISTORY
KINDS = list(R.KINDS)
MANUAL = manual.Manual("OdisseIA")


def _f(name, title, description, props=None, required=(), writes=False, deletes=False):
    return {"nome": name, "titulo": title, "descricao": description, "grava": writes, "apaga": deletes,
            "entrada": {"type": "object", "properties": props or {}, "required": list(required), "additionalProperties": False}}


_TIT = {"type": "string", "description": "O id do título (t…) ou o nome."}
_WHO = {"type": "array", "items": {"type": "string"}, "description": "Os nomes das pessoas da casa (troca a lista); «todos» põe a casa toda."}
_WHOSE = {"type": "string", "description": "Numa série com o Cada um no seu: o nome de quem viu o episódio («todos» vale para a casa toda). Sem ele, quem pede."}
_CAT = {"type": "string", "description": "O nome de uma categoria da casa (as do tipo do título); vazio tira."}
_DATA = {"type": "string", "description": "O dia em que viu, jogou ou leu (AAAA-MM-DD, até hoje). Sem a data, ao concluir, vale hoje."}
_STATUS = {"type": "string", "enum": STATUS, "description": "quero (Quero ver; num jogo, Quero jogar; num livro, Quero ler) ou visto (num jogo, Jogado; num livro, Lido)."}
_AGE = {"type": "string", "pattern": f"^(?:{age_rating.AGE.pattern})$", "description": "Só os filmes e as séries com a idade indicada no Brasil até essa, em anos, como 12 (L: só os livres). Quem não tem a idade fica de fora."}
TOOLS = [
    _f("resumo", "Resumo", "Quantos títulos há em cada situação, as séries em andamento (com o episódio e quantos faltam), "
       "os episódios que vão sair nos próximos 14 dias, os filmes e os jogos da lista que saem nos próximos 30 dias e as categorias da casa."),
    _f("agora", "O que vale agora", "Em poucas linhas, o que vale agora: os episódios, os filmes e os jogos que saem hoje, as séries com episódio "
       "para ver, os jogos com novidade para ler e os episódios dos próximos 7 dias. Para os detalhes e os ids, use odisseia_resumo ou odisseia_buscar."),
    _f("buscar", "Buscar na lista", "Os títulos da lista da casa, com filtros. Sem filtro, os mais recentes. Com onde, só os que estão "
       "num serviço (Netflix, HBO Max, Prime Video…) por assinatura ou de graça, pelo que a JustWatch sabe; com por_servico, em vez da "
       "lista, quantos títulos de cada assinatura (dos filtrados): para saber que serviço a casa usa e qual sobra.",
       {"texto": {"type": "string", "description": "Parte do nome."}, "tipo": {"type": "string", "enum": KINDS},
        "situacao": _STATUS, "pessoa": {"type": "string", "description": "O nome de quem vê ou viu."},
        "categoria": {"type": "string", "description": "O nome de uma categoria da casa."},
        "onde": {"type": "string", "description": "O nome de um serviço (parte do nome vale: netflix, prime)."},
        "da_para_ver_agora": {"type": "boolean", "description": "true: só os filmes e as séries que estão num dos streamings que a casa assina (os marcados nas Opções)."},
        "por_servico": {"type": "boolean", "description": "true: quantos títulos de cada assinatura, no lugar da lista."},
        "idade_ate": _AGE,
        "limite": {"type": "integer", "minimum": 1, "maximum": 50}}),
    _f("ver", "Ver um título", "Tudo de um título: a sinopse, os gêneros, a idade indicada, as temporadas, o episódio, a categoria, as notas, "
       "onde assistir no Brasil, o trailer no YouTube, as notas do público e da crítica (IMDb, Rotten Tomatoes e Metacritic, com a OMDb ligada), em quantos dias "
       "acaba no ritmo da casa e, num jogo, as plataformas.", {"titulo": _TIT}, ["titulo"]),
    _f("lista_pronta", "Lista pronta", "Uma lista pronta (filmes e séries do TMDB, jogos do IGDB): em alta, mais populares "
       "(num jogo, os mais jogados), mais bem avaliados, coleções ou estreias (os filmes nos cinemas do Brasil, as séries "
       "no ar, os jogos lançados nos últimos 90 dias), com o que já está na lista da casa. Para sugerir o que ver ou jogar.",
       {"lista": {"type": "string", "enum": list(T.ALL_LISTS)}, "tipo": {"type": "string", "enum": KINDS}}, ["lista"]),
    _f("adicionar", "Adicionar", "Procura o filme, a série (no TMDB), o jogo (no IGDB) ou o livro (no Google Books; com tipo livro, o nome pode ser o "
       "título, o autor ou o ISBN, o número do código de barras, que vai na BrasilAPI) e põe na lista da casa (o que combina com o tipo e o ano). "
       "Se já está na lista, diz.",
       {"nome": {"type": "string"}, "tipo": {"type": "string", "enum": KINDS},
        "ano": {"type": "integer", "minimum": 1880, "maximum": 2100}, "situacao": _STATUS, "quem": _WHO, "categoria": _CAT},
       ["nome"], writes=True),
    _f("adicionar_colecao", "Adicionar uma coleção", "Procura uma coleção pelo nome (uma saga de filmes no TMDB ou uma série "
       "de jogos no IGDB) e põe tudo dela na lista. Com situacao visto, só os que já saíram, e os que já estavam na lista "
       "viram Visto (num jogo, Jogado).",
       {"nome": {"type": "string"}, "tipo": {"type": "string", "enum": ["filme", "jogo"], "description": "filme (de início) ou jogo."},
        "situacao": _STATUS, "categoria": {"type": "string", "description": "O nome de uma categoria da casa (as do tipo): vale para todos; vazio tira."}}, ["nome"], writes=True),
    # O que ver ou jogar hoje
    _f("sugerir", "O que ver hoje", "Sugere o que ver ou jogar da lista da casa, sem pesquisar nada: primeiro as séries em andamento "
       "com episódio para ver, depois o que está em Quero ver numa assinatura ou de graça e combina com os gêneros que a casa "
       "mais viu. Com os streamings da casa marcados nas Opções, os filmes e as séries são só os que estão neles. Dá para filtrar pelo tipo, por "
       "quem, por um serviço, pelo tempo que há e pela idade indicada (com criança na sala).",
       {"tipo": {"type": "string", "enum": KINDS}, "quem": _WHO,
        "servico": {"type": "string", "description": "Só o que está nesse serviço (o nome ou parte dele)."},
        "minutos": {"type": "integer", "minimum": 10, "maximum": 600, "description": "Só o que cabe nesse tempo: o filme inteiro ou um episódio da série."},
        "idade_ate": _AGE,
        "quantos": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Padrão: 5."}}),
    _f("marcar", "Marcar", "Muda a situação (quero ou visto), a categoria, o episódio (temporada e episodio, numa série), "
       "a página (num livro: põe em Lendo), o jogando (num jogo: põe em Jogando), onde a casa joga ou assiste (plataforma), quem "
       "vê e as notas de um título.",
       {"titulo": _TIT, "situacao": _STATUS, "data": _DATA, "categoria": _CAT,
        "temporada": {"type": "integer", "minimum": 0}, "episodio": {"type": "integer", "minimum": 0}, "de_quem": _WHOSE,
        "cada_um": {"type": "boolean", "description": "Numa série com duas pessoas ou mais em quem: true liga o Cada um no seu (cada pessoa marca onde parou); false desliga."},
        "pagina": {"type": "integer", "minimum": 0, "description": "Num livro, a página em que parou (Lendo); 0 volta para Quero ler."},
        "jogando": {"type": "boolean", "description": "Num jogo, true põe em Jogando; false volta para Quero jogar."},
        "acompanhando": {"type": "boolean", "description": "Num jogo, true põe em Acompanhando (zerado, aguardando atualizações/expansões); false tira."},
        "plataforma": {"type": "string", "description": "Num jogo, a plataforma onde a casa joga; num filme ou série, o serviço onde assiste (uma das do título; vazio tira)."},
        "terminar_ate": {"type": "string", "description": "Num livro ou numa série, o dia em que a casa quer terminar (AAAA-MM-DD): o OdisseIA diz quanto por dia; vazio tira."},
        "quem": _WHO,
        "notas": {"type": "string"}}, ["titulo"], writes=True),
    _f("marcar_varios", "Marcar vários", "Muda de uma vez a categoria, quem vê e a situação de vários títulos (os ids ou os "
       "nomes). A categoria vale para os títulos do tipo dela.",
       {"titulos": {"type": "array", "items": {"type": "string"}, "description": "Os ids (t…) ou os nomes."}, "situacao": _STATUS, "data": _DATA,
        "categoria": _CAT, "quem": _WHO}, ["titulos"], writes=True),
    _f("lendo", "O que estou lendo", "Os livros que a casa está lendo (Lendo: em Quero ler, com a página), com a página em que "
       "parou, de quantas, quem lê e em quantos dias acaba no ritmo da casa."),
    _f("buscar_livro", "Buscar um livro", "Procura um livro pelo nome ou pelo autor (no Google Books, os em português primeiro) "
       "ou pelo ISBN (o número do código de barras, na BrasilAPI), sem pôr na lista: o autor, as páginas, a editora e se já "
       "está na lista. Para pôr, adicionar com tipo livro.",
       {"nome": {"type": "string", "description": "O título, o autor ou o ISBN."}}, ["nome"]),
    _f("proximo_episodio", "Próximo episódio", "Marca como visto o episódio seguinte ao último visto de uma série.",
       {"titulo": _TIT, "de_quem": _WHOSE}, ["titulo"], writes=True),
    # As categorias, como em Mais › Categorias
    _f("categoria", "Criar, renomear ou apagar categoria", "As categorias da casa (as de agora estão no resumo): de cada tipo "
       "(diga o tipo) ou, com as Categorias únicas ligadas na casa, uma lista só para todos (sem o tipo): "
       "nova (com o nome e, se quiser, a cor), renomear ou mudar (o nome e o novo_nome e/ou a cor) ou apagar (os títulos dela ficam "
       "sem categoria). Sem a cor, a nova vem com a menos usada.",
       {"acao": {"type": "string", "enum": ["nova", "renomear", "mudar", "apagar"]}, "tipo": {"type": "string", "enum": KINDS},
        "nome": {"type": "string"}, "novo_nome": {"type": "string"}, "cor": {"type": "string", "enum": R.COLORS}}, ["acao", "nome"], writes=True),
    # O Apagar do Selecionar
    _f("apagar_varios", "Apagar vários", "Tira de uma vez vários títulos da lista da casa (os ids ou os nomes). Se um deles não "
       "é achado, nenhum sai.",
       {"titulos": {"type": "array", "items": {"type": "string"}, "description": "Os ids (t…) ou os nomes."}}, ["titulos"],
       writes=True, deletes=True),
    _f("apagar", "Apagar", "Tira um título da lista da casa.", {"titulo": _TIT}, ["titulo"], writes=True, deletes=True),
    _f("opcoes", "Opções do OdisseIA", "As opções de agora do OdisseIA: o que a casa controla (filmes, séries, jogos e livros), as "
       "Categorias únicas, o Marcar quem vê, os sensores, o Guardar o que foi concluído, as Novidades dos jogos e se o TMDB e o "
       "IGDB estão ligados, as lojas das bibliotecas de jogos (ligada e conectada), o Menor preço e o Grátis na Epic; "
       "avisar_o_que_sai é o aviso no celular no dia em que sai algo da lista; streamings_da_casa são os serviços que a casa assina (os do "
       "GerencIA vêm em streamings_do_gerencia) e avisar_quando_entra é o aviso de um título do Quero ver que entra num deles; avisar_antes_de_sair é o do que vai sair deles, uma vez por semana; "
       "continuacao_das_sagas mostra no Agora a parte nova dos filmes e jogos que a casa já viu (sagas_sem_acompanhar: as que a casa dispensou); backup_sozinho é um backup por semana na pasta share, sem "
       "ninguém tocar; novidades_a_cada e menor_preco_a_cada são os dias entre uma conferência sozinha e outra (0: só quando pedir). Mude com "
       "odisseia_mudar_opcoes."),
    _f("mudar_opcoes", "Mudar opções", "Muda opções (só o que for mandado): o que controlar (filmes, series, jogos, livros; pelo "
       "menos um ligado), categorias_unicas (uma lista de categorias para todos os tipos), marcar_quem_ve, sensores e "
       "guardar_concluidos (desligado, concluir tira o título da lista e o que foi concluído antes fica guardado, escondido, até "
       "ligar de novo), novidades_dos_jogos (a IA procura na internet as novidades dos jogos acompanhados; precisa do Usar IA e "
       "dos jogos), menor_preco (o menor preço dos jogos que a casa quer, com o aviso de promoção), novidades_a_cada e "
       "menor_preco_a_cada (de quantos em quantos dias o OdisseIA confere sozinho, de 1 a 365; 0: só quando pedir), gratis_na_epic (os jogos "
       "grátis da Epic), jogos_gratis (os jogos completos de graça nas lojas marcadas, pela GamerPower) e lojas_dos_gratis (a lista inteira delas), avisar_o_que_sai (um aviso no celular no dia em que sai um episódio, um filme ou um jogo da lista; Quem recebe se "
       "escolhe na tela), marcar_streamings e desmarcar_streamings (os serviços que a casa assina: o sugerir usa só o que está neles), "
       "avisar_quando_entra (um aviso no celular quando um título do Quero ver entra num deles; Quem recebe se escolhe na tela), avisar_antes_de_sair (uma vez por semana, o que vai sair deles; precisa da chave do Movie of the Night, que se cola na tela), "
       "continuacao_das_sagas (a parte nova dos filmes e jogos que a casa já viu; as de agora em odisseia_continuacoes), parar_saga e voltar_saga (o nome de uma saga "
       "que a casa não quer mais acompanhar, ou que volta), backup_sozinho (um backup por semana na pasta share, sem ninguém tocar), a cor do módulo e a cor_do_dia (uma cor "
       "por dia, a mesma em todos os módulos). As lojas (Steam e as outras) só "
       "se conectam pela tela.",
       {**{k: {"type": "boolean"} for k in ("filmes", "series", "jogos", "livros", "categorias_unicas", "marcar_quem_ve", "sensores", "guardar_concluidos",
                                            "novidades_dos_jogos", "menor_preco", "gratis_na_epic", "jogos_gratis", "avisar_o_que_sai", "avisar_quando_entra", "avisar_antes_de_sair", "continuacao_das_sagas", "backup_sozinho", "cor_do_dia")}, **house_numbers.tool_fields(NUMBERS),
         "lojas_dos_gratis": {"type": "array", "items": {"type": "string"}, "description": f"{', '.join(gamerpower.STORES)} ou outra loja que a tela mostra, com o nome de lá."},
         **{k: {"type": "string", "description": "O nome da coleção, como em odisseia_continuacoes."} for k in ("parar_saga", "voltar_saga")},
         **{k: {"type": "array", "items": {"type": "string"}, "description": "Os nomes: Netflix, Prime Video, Max…"} for k in ("marcar_streamings", "desmarcar_streamings")},
         **{k: {"type": "integer", "minimum": 0, "maximum": R.EVERY_LIMIT} for k in ("novidades_a_cada", "menor_preco_a_cada")},
        "cor": {"type": "string", "enum": list(R.COLORS), "description": "A cor do módulo (Aparência), da paleta; desliga a Cor do dia."}}, writes=True),
    # O que a tela Gráficos mostra
    _f("graficos", "Gráficos", "Os números e os gráficos da tela Gráficos e do Relatório, em texto: quantos na lista, "
       "em Quero ver, concluídos e em andamento; quantos entraram e quantos foram concluídos por mês, o que está parado e há quanto tempo a lista espera (cada um "
       "com a frase do bom ou do ruim); os jogos sem plataforma; por tipo; de cada tipo, os gêneros, onde a casa assiste ou joga "
       "(o serviço ou a plataforma escolhida, nunca todas onde saiu) e quem vê mais; as categorias e as páginas lidas por mês (os "
       "livros em Lendo). Num período e num tipo. Para uma análise, use indicadores.",
       {"periodo": {"type": "string", "enum": ["mes", "mes-passado", "90d", "ano", "12m", "tudo", "outro"],
                    "description": "mes: este mês; 90d: os últimos 3 meses; 12m: o último ano; outro: as datas de de e ate. Sem ele, tudo."},
        "de": {"type": "string", "description": "No outro: o primeiro dia (AAAA-MM-DD)."},
        "ate": {"type": "string", "description": "No outro: o último dia (AAAA-MM-DD); sem ele, até hoje."},
        "tipo": {"type": "string", "enum": KINDS}}),
    # O CorrerIA monta os gráficos da casa com os dos apps e, a pedido, a Conversa analisa
    _f("indicadores", "Indicadores e gráficos", "A fonte para os pedidos de análise, «como estamos», «o que piorou» e «o que "
       "melhorou» no que a casa vê, joga e lê, sem IA, em JSON: os números que importam agora, cada um com o sinal (ruim, bom ou "
       "neutro): a fila (o que espera em Quero), o que está em andamento, o que está parado há mais de um mês, o que espera há "
       "mais de 6 meses, os episódios assistidos no mês e os jogos sem plataforma; e, mês a mês (12 meses), os episódios e as "
       "páginas, quantos entraram na lista e quantos foram concluídos (e a fila do mês), mais quem da casa tem o quê. Com "
       "graficos: true, também os números de cada gráfico da tela Gráficos, para escrever a análise.",
       {"graficos": {"type": "boolean", "description": "true: junta os números de cada gráfico (para uma análise)."},
        "ano": {"type": "integer", "description": "Só o resumo daquele ano, como 2026."}}),
    _f("cotas", "Limites das integrações", "Quanto da cota gratuita das APIs configuradas no OdisseIA já foi usado (Google Books e OMDb)."),
    # Só lê (e, pedindo, busca um jogo)
    _f("novidades", "Novidades dos jogos", "As novidades dos jogos acompanhados que a IA achou na internet (atualizações, "
       "temporadas, expansões, eventos, fim dos servidores, anúncios), com a data, a fonte e as novas desde a última olhada, e as "
       "opções delas (de quanto em quanto tempo confere, o horário, quem recebe o aviso no celular e se só as grandes). Com jogo, "
       "só as dele; com buscar: true, procura agora as desse jogo na internet (o que foi conferido nos últimos 3 dias vale). Não "
       "muda a lista.",
       {"jogo": {"type": "string", "description": "O id do jogo (t…) ou o nome."},
        "buscar": {"type": "boolean", "description": "Procurar agora na internet as novidades do jogo (só com jogo)."}}),
    # Só leem o que já foi lido (nada sai daqui para as lojas)
    _f("biblioteca", "Biblioteca de jogos", "Os jogos que a casa tem nas lojas conectadas (Steam e as outras), um por jogo: as "
       "lojas, as horas jogadas, o dia em que jogou por último, as conquistas e se já está na lista da casa (Quero jogar, "
       "Jogando, Jogado). A Biblioteca não é a lista: para pôr um jogo nela, adicionar; para Jogando, marcar com jogando. Com "
       "busca, os que têm o texto no nome; com loja, os de uma loja.",
       {"busca": {"type": "string", "description": "Um pedaço do nome do jogo."},
        "loja": {"type": "string", "enum": list(R.STORES), "description": "Só os jogos desta loja."}}),
    _f("precos", "Menor preço e grátis", "O menor preço de agora e o menor de todos dos jogos em Quero jogar e na lista de "
       "desejos da Steam (pelo IsThereAnyDeal, no Brasil, ou pela CheapShark, em dólar), os em promoção primeiro (com desconto "
       "e até 10% acima do menor de todos), e os jogos grátis agora na Epic e nas lojas marcadas em Jogos grátis, com a data de fim e o link. Com jogo, só os com o nome.",
       {"jogo": {"type": "string", "description": "Um pedaço do nome do jogo."}}),
    _f("continuacoes", "Continuações", "A parte nova das sagas de filmes e das séries de jogos que a casa já viu e que não está na lista: o que vai sair, com a data, "
       "e o que saiu há até um ano. Para pôr na lista, odisseia_adicionar. Para não acompanhar mais uma saga, odisseia_mudar_opcoes com parar_saga."),
    _f("atualizar_titulo", "Atualizar os dados de um título", "Busca de novo no TMDB, no IGDB ou na Open Library os dados de um "
       "título (o próximo episódio, onde assistir, as plataformas, a capa), como o Atualizar da ficha.", {"titulo": _TIT}, ["titulo"], writes=True),
    _f("desfazer_apagar", "Desfazer o apagar", "Traz de volta, como estavam (com o episódio, quem viu e a categoria), os títulos "
       "apagados agora há pouco pela conversa (até 30 minutos depois).", writes=True),
    _f("fazer_backup", "Fazer backup", "Salva um backup do OdisseIA (os títulos, as categorias e as capas) na pasta share do Home "
       "Assistant (o Backup de Mais › Configurações › Dados). Restaurar, importar e começar do zero, só pela tela.", writes=True),
    # O que o manual (o DOCS.md) diz, sem IA
    _f("como_usar", "Como usar o OdisseIA", MANUAL.description(), {"pergunta": {"type": "string", "description": "O que a pessoa quer fazer, nas palavras dela."}}, ["pergunta"]),
]
SERVER_ONLY = ("opcoes", "mudar_opcoes", "atualizar_titulo", "desfazer_apagar", "fazer_backup", "graficos", "buscar_livro", "novidades", "indicadores",
                  "biblioteca", "precos", "continuacoes", "cotas", "como_usar")  # Rodam no server.py
BY_NAME_MAP = {f["nome"]: f for f in TOOLS}


class ToolError(ValueError):
    pass


# As ferramentas que só valem com um dos tipos ligados
ONLY_WITH_KIND = {"lendo": ("livro",), "buscar_livro": ("livro",), "proximo_episodio": ("serie",),
               "lista_pronta": ("filme", "serie", "jogo"), "adicionar_colecao": ("filme", "jogo")}


# Os campos que só valem com o Marcar quem vê
WHO_FIELDS = ("quem", "pessoa", "de_quem", "cada_um")
WHO_OFF = "O Marcar quem vê está desligado no OdisseIA (Mais › Configurações › Opções)."


def marks_who(d):
    """Sem d, vale ligado, como nas listas sem as opções."""
    return d is None or (d.get("ajustes") or {}).get("quem") is not False


def is_enabled(name, d):
    """A ferramenta vale com o que está ligado (Opções › O que controlar)."""
    if name == "novidades":  # Com a chave delas, o Usar IA e os jogos
        return R.is_news_enabled(d)
    if name == "biblioteca":  # Com uma loja ligada
        return bool(R.enabled_stores(d))
    if name == "precos":  # Com o Menor preço ou o Grátis na Epic ligado
        return R.prices_enabled(d) or R.free_enabled(d) or gamerpower.is_on(d["ajustes"])
    if name == "continuacoes":
        return d["ajustes"]["sagas"] and R.store_completed(d) and any(t in R.enabled_kinds(d) for t in ("filme", "jogo"))
    so = ONLY_WITH_KIND.get(name)
    return not so or any(t in R.enabled_kinds(d) for t in so)


def disabled(name):
    if name == "novidades":
        return ("As Novidades dos jogos estão desligadas no OdisseIA (Opções › Novidades dos jogos; precisam do Usar IA e dos "
                "jogos ligados; ligue com odisseia_mudar_opcoes).")
    if name == "biblioteca":
        return "Nenhuma loja ligada no OdisseIA (Configurações › Integrações: Steam e as outras; conecta-se pela tela)."
    if name == "precos":
        return "O Menor preço, o Grátis na Epic e os Jogos grátis estão desligados no OdisseIA (ligue com odisseia_mudar_opcoes)."
    if name == "continuacoes":
        return "As Continuações estão desligadas no OdisseIA (Opções › O que sai; ligue com odisseia_mudar_opcoes, continuacao_das_sagas)."
    kinds = " ou ".join(R.PLURALS[t] for t in ONLY_WITH_KIND[name])
    return f"Os {kinds} estão desligados no OdisseIA (Opções › O que controlar; ligue com odisseia_mudar_opcoes)."


def item_list(d=None):
    """A lista segue o que está ligado, como o toolList(on) do
    ResolvIA: sem o tipo, a ferramenta só dele sai e o tipo sai dos enums; sem o Guardar o que foi concluído, o buscar não
    filtra por visto (nada concluído fica). A recusa na hora continua (o ligada e o R.conferir_tipo). Sem d, todas."""
    if d is None:
        return [dict(f) for f in TOOLS]
    lig, stashes = R.enabled_kinds(d), R.store_completed(d)
    out = []
    for f in TOOLS:
        if not is_enabled(f["nome"], d):
            continue
        props = {}
        for k, p in f["entrada"]["properties"].items():
            if k == "tipo" and "enum" in p:
                p = dict(p, enum=[t for t in p["enum"] if t in lig])
            elif k in ("situacao", "data") and f["nome"] in NO_STATUS and not stashes:
                continue  # Sem guardar o que foi concluído, sem a situacao (só sobraria o quero)
            elif k in WHO_FIELDS and not marks_who(d):
                continue
            props[k] = p
        g = dict(f, entrada=dict(f["entrada"], properties=props))
        if not stashes and f["nome"] in NO_HISTORY_DESC:
            g["descricao"] = f["descricao"].replace(*NO_HISTORY_DESC[f["nome"]])
        out.append(g)
    return out


def check(name, args):
    """Os argumentos valem pelo esquema da ferramenta (os que não existem, os obrigatórios e os tipos)."""
    f = BY_NAME_MAP[name]
    args = args if isinstance(args, dict) else {}
    props = f["entrada"]["properties"]
    leftover = [k for k in args if k not in props]
    if leftover:
        raise ToolError(f"Argumento desconhecido: {', '.join(leftover)}. Valem: {', '.join(props) or 'nenhum'}.")
    missing = [k for k in f["entrada"]["required"] if args.get(k) in (None, "")]
    if missing:
        raise ToolError("Falta: " + ", ".join(missing) + ".")
    for k, v in args.items():
        p = props[k]
        if p["type"] == "integer" and (not isinstance(v, int) or isinstance(v, bool)):
            raise ToolError(f"{k} é um número inteiro.")
        if p["type"] == "string" and not isinstance(v, str):
            raise ToolError(f"{k} é um texto.")
        if p["type"] == "array" and (not isinstance(v, list) or any(not isinstance(x, str) for x in v)):
            raise ToolError(f"{k} é uma lista de nomes.")
        if "enum" in p and v not in p["enum"]:
            raise ToolError(f"{k} vale: {', '.join(p['enum'])}.")
        if k == "idade_ate" and not age_rating.is_age(v):
            raise ToolError("idade_ate: L (só os livres) ou a idade em anos, como 12.")
        if p["type"] == "integer" and ("minimum" in p and v < p["minimum"] or "maximum" in p and v > p["maximum"]):
            raise ToolError(f"{k} vai de {p['minimum']} a {p['maximum']}." if "maximum" in p else f"{k} é {p['minimum']} ou mais.")
    return args


def ids_of(names, people_list):
    """Os ids das pessoas pelos nomes (o primeiro nome basta quando só uma tem, sem acento nem maiúsculas); «todos» é a casa toda."""
    if any(fold_symbols(n) in ("todos", "todas", "a casa toda") for n in names):
        return [p["id"] for p in people_list]
    out = []
    for n in names:
        target = fold_symbols(n)
        did_find = [p for p in people_list if target in (fold_symbols(p["nome"]), p["id"])][:1] or [p for p in people_list if target == fold_symbols(p["nome"]).split(" ")[0]]
        if len(did_find) > 1:
            raise ToolError(f"Mais de uma pessoa com o nome «{n}»: {', '.join(p['nome'] for p in did_find)}. Diga o nome inteiro.")
        if not did_find:
            raise ToolError(f"«{n}» não é uma pessoa da casa. Valem: {', '.join(x['nome'] for x in people_list) or 'nenhuma'}.")
        out.append(did_find[0]["id"])
    return out


def names_of(ids, people_list):
    m = {p["id"]: p["nome"] for p in people_list}
    return [m.get(i, i.split(".", 1)[-1].replace("_", " ").title()) for i in ids]


def _whose_is(t, a, d, people_list, person):
    """De quem é o episódio, com o «Cada um no seu»: o dito em de_quem ou quem pede; sem saber, pergunta. Sem ele, None."""
    each = [] if a.get("cada_um") is False else R.each_one(t, d) or (t["quem"] if a.get("cada_um") and len(t["quem"]) > 1 else [])
    spoken_list = ids_of([a["de_quem"]], people_list) if a.get("de_quem") else []
    if len(spoken_list) > 1:
        return None  # todos: o episódio da casa
    spoken = spoken_list[0] if spoken_list else person if person in each else None
    if spoken and spoken not in each:
        raise ToolError(f"{names_of([spoken], people_list)[0]} não está em Quem de «{t['nome']}», ou o Cada um no seu está desligado.")
    if each and not spoken:
        raise ToolError("Diga de quem é o episódio (de_quem): " + " ou ".join(names_of(each, people_list)) + ".")
    return spoken


def _stopped(t, person, name=""):
    v = R.sight(t, person)
    missing = R.still_missing(v)
    return (name + " " if name else "") + (f"parou em {R.ep_txt(v['temp'], v['ep'])}" if v["temp"] else "não começou") + (f" (faltam {missing})" if name and missing else f" · faltam {missing}" if missing else "")


def row(t, people_list, d=None):
    without = d is not None and not R.store_completed(d)  # Sem guardar o que foi concluído, só está na lista
    status = "lendo" if R.is_reading(t) else "jogando" if R.playing(t) else "acompanhando" if R.followed(t) else "" if without else R.status_name(t['tipo'], t['situacao']).lower()
    s = f"{t['id']} | {t['nome']}" + (f" ({t['ano']})" if t["ano"] else "") + f" · {R.KINDS[t['tipo']].lower()}" + (f" · {status}" if status else "")
    if t["situacao"] == "visto" and t.get("visto_em") and not without:  # A data em que viu
        s += " em " + R.br_date(t["visto_em"])
    if t["tipo"] == "livro" and t.get("autores"):
        s += " · " + t["autores"][0]
    if R.is_reading(t):
        s += " · " + R.page_txt(t)
    if t["tipo"] == "serie" and t["temp"]:
        each = R.each_one(t, d)
        s += " · " + (", ".join(_stopped(t, p, n) for p, n in zip(each, names_of(each, people_list))) if each else _stopped(t, None))
    cat = R.category_name(d, t) if d else ""
    if cat:
        s += f" · {cat}"
    if t["quem"] and marks_who(d):
        s += " · " + ", ".join(names_of(t["quem"], people_list))
    return s


def _where(t):
    o = t.get("onde") or {}
    parts = [f"{n}: {', '.join(o[k])}" for k, n in (("assinatura", "assinatura"), ("gratis", "grátis"), ("alugar", "alugar"), ("comprar", "comprar")) if o.get(k)]
    return ("Onde assistir no Brasil (JustWatch): " + "; ".join(parts) + ".") if parts else "Onde assistir: nada no Brasil, pelo que a JustWatch sabe."


def streaming_of(d, name):
    """O streaming de um nome dito («prime», «hbo max»), entre os que dá para marcar nas Opções."""
    all_items = ST.all_items(d["ajustes"], d["titulos"])
    target = ST.words(R.platform_name(name))
    did_find = [n for n in all_items if ST.words(n) == target] or ST.from_subscriptions([name], all_items)
    if len(did_find) != 1:
        raise ToolError(f"Não conheço o streaming «{name}». Os que dá para marcar: " + ", ".join(all_items) + ".")
    return did_find[0]


def home_of(d):
    return ST.of_home(d.get("ajustes") or {})


def suggestions_text(d, a, people_list, now, they_leave=None):
    """O que ver ou jogar hoje, da lista: as séries em andamento com episódio para ver, depois o Quero ver, o que está
    numa assinatura ou de graça na frente e, entre eles, o que combina com os gêneros que a casa mais viu."""
    how_many = max(1, min(10, int(a.get("quantos") or 5)))
    today = now[:10]
    ts = [t for t in d["titulos"] if t["situacao"] == "quero" and (not a.get("tipo") or t["tipo"] == a["tipo"])]
    ts = [t for t in ts if t["tipo"] == "serie" or R.leaves_on(t, today) <= today]  # o jogo e o filme que ainda não saíram
    if a.get("minutos"):  # Só filme e série têm quanto dura
        ts = [t for t in ts if t["tipo"] in ("filme", "serie") and R.fits(t, int(a["minutos"]))]
    if a.get("idade_ate"):
        ts = [t for t in ts if R.fits_age(t, a["idade_ate"])]
    if a.get("quem"):
        who = set(ids_of(a["quem"], people_list))
        ts = [t for t in ts if not t["quem"] or who & set(t["quem"])]
    serv = fold_symbols(a.get("servico") or "")

    def where(t):
        o = t.get("onde") or {}
        return [n for n in list(o.get("assinatura") or []) + list(o.get("gratis") or []) if not serv or serv in fold_symbols(n)]
    home = [] if serv else home_of(d)
    if serv:
        ts = [t for t in ts if where(t)]
    elif home:  # Como o Sortear da tela; o jogo e o livro não têm streaming e continuam
        ts = [t for t in ts if t["tipo"] in ("jogo", "livro") or R.us_at_home(t, home)]
    taste = {}
    for t in d["titulos"]:
        if t["situacao"] == "visto":
            for g in t.get("generos") or []:
                taste[g] = taste.get(g, 0) + 1

    so = next(iter(who)) if a.get("quem") and len(who) == 1 and (d.get("ajustes") or {}).get("quem") else None  # O Cada um no seu, para uma pessoa só

    def already_seeing(t):
        v = R.sight(t, so) if t["tipo"] == "serie" else t
        return R.in_progress(v) and bool(R.still_missing(v))

    logo = {t["id"]: s for t, s in SD.of_week(ts, they_leave or {}, today)}  # O que sai do streaming nesta semana vem antes

    def note(t):
        seeing = already_seeing(t) or R.is_reading(t)
        return (0 if seeing else 1, logo[t["id"]]["dia"] if t["id"] in logo else "9", 0 if (where(t) or t["tipo"] in ("jogo", "livro")) else 1, -sum(taste.get(g, 0) for g in t.get("generos") or []), fold_symbols(t["nome"]))
    ts.sort(key=note)
    if not ts:
        return "Nada na lista para sugerir com esses filtros" + (f", só nos streamings da casa ({', '.join(home)})." if home else ".")
    rows = [f"{min(how_many, len(ts))} de {len(ts)} {'título' if len(ts) == 1 else 'títulos'} para hoje:"]
    for t in ts[:how_many]:
        why = []
        if already_seeing(t):
            why.append(f"em andamento, parou em {R.ep_txt(*R.where_stopped(t, so))}")
        if R.is_reading(t):
            why.append("lendo, " + R.page_txt(t))
        if t["id"] in logo:
            why.append(SD.sentence(logo[t["id"]], today))
        if where(t):
            why.append("em " + ", ".join(dict.fromkeys(where(t))))
        elif t["tipo"] in ("filme", "serie"):
            why.append("em nenhuma assinatura")
        common = [g for g in t.get("generos") or [] if taste.get(g)]
        if common:
            why.append("a casa já viu bastante " + ", ".join(common[:2]).lower())
        rows.append(f"- {t['id']} | {t['nome']}" + (f" ({t['ano']})" if t["ano"] else "") + f" · {R.KINDS[t['tipo']].lower()}" + (" · " + R.age_txt(t["idade"]).lower() if t.get("idade") else "") + (": " + "; ".join(why) if why else ""))
    return "\n".join(rows)


def services_text(ts, a, home=()):
    """Quantos títulos de cada assinatura (por_servico do buscar), o que mais tem primeiro, e os que não estão em nenhuma. Casa: os que a casa
    assina, também o que não tem nada da lista."""
    account, samples = {}, {}
    outside = 0
    for t in ts:
        names = list(dict.fromkeys((t.get("onde") or {}).get("assinatura") or []))
        if not names:
            outside += 1
        for n in names:
            account[n] = account.get(n, 0) + 1
            samples.setdefault(n, []).append(t["nome"])
    if not ts:
        return "Nenhum título com esses filtros."
    filter_sel = R.status_name(a["tipo"], a["situacao"]).lower() if a.get("tipo") and a.get("situacao") else ""
    out = [f"{len(ts)} títulos" + (f" ({filter_sel})" if filter_sel else "") + ", por assinatura (pelo que a JustWatch sabe):"]
    for n in home:
        account.setdefault(n, 0)
    for n, k in sorted(account.items(), key=lambda x: (-x[1], fold_symbols(x[0]))):
        out.append(f"- {n}{' (a casa assina)' if n in home else ''}: " + (f"{k} " + ("título" if k == 1 else "títulos") + " (" + ", ".join(samples[n][:4]) + (", …" if k > 4 else "") + ")" if k else "nada da lista"))
    if outside:
        out.append(f"- Em nenhuma assinatura: {outside}")
    return "\n".join(out)


def _some(rows, most=12):
    """As primeiras linhas de uma lista e quantas ficaram de fora."""
    return rows if len(rows) <= most else [*rows[:most], f"- e mais {len(rows) - most}"]


def summary(d, people_list, today=None):
    today = today or date.today()
    ts = d["titulos"]
    if not ts:
        return "A lista da casa está vazia."
    if R.store_completed(d):
        cont = "; ".join(f"{R.PLURALS[tp]}: " + ", ".join(f"{sum(1 for t in ts if t['tipo'] == tp and t['situacao'] == k)} {R.status_name(tp, k).lower()}" for k in R.STATUSES)
                         for tp in R.KINDS if any(t["tipo"] == tp for t in ts))
    else:  # Sem guardar o que foi concluído, só o que está na lista (sem o nome da situação)
        cont = "; ".join(f"{R.PLURALS[tp]}: {sum(1 for t in ts if t['tipo'] == tp)}" for tp in R.KINDS if any(t["tipo"] == tp for t in ts))
    out = [f"{len(ts)} títulos ({cont})."]
    seeing = [t for t in ts if R.in_progress(t)]
    if seeing:
        out.append("Séries em andamento:")
        out += _some(["- " + row(t, people_list, d) for t in seeing])
    is_reading = [t for t in ts if R.is_reading(t)]
    if is_reading:
        out.append("Livros que a casa está lendo:")
        out += _some(["- " + row(t, people_list, d) for t in is_reading])
    until = (today + timedelta(days=14)).isoformat()
    nxt = [R.episode_of(t, today.isoformat()) | {"serie": t["nome"]} for _, t in R.they_leave(d, today.isoformat(), until, ("serie",))]
    if nxt:
        out.append("Episódios que saem nos próximos 14 dias:")
        out += _some([f"- {R.br_date(p['data'])}: {p['serie']} {R.ep_txt(p['temp'], p['ep'])}" for p in nxt])
    # Os jogos em Quero jogar que saem nos próximos 30 dias (a etapa Vão sair das rondas do CorrerIA)
    until_j = (today + timedelta(days=30)).isoformat()
    movies, games = ([t for _, t in R.they_leave(d, today.isoformat(), until_j, (k,))] for k in ("filme", "jogo"))
    if movies:
        out.append("Filmes que estreiam nos próximos 30 dias:")
        out += _some([f"- {R.br_date(t['data'])}: {t['nome']}" for t in movies])
    if games:
        out.append("Jogos que saem nos próximos 30 dias:")
        out += _some([f"- {R.br_date(t['data'])}: {t['nome']}" + (f" ({', '.join(t['plataformas'][:3])})" if t.get("plataformas") else "") for t in games])
    cats = [f"{R.PLURALS[k]}: {', '.join(c['nome'] for c in d['categorias'][k])}" for k in R.KINDS if d.get("categorias", {}).get(k)]
    if d.get("ajustes", {}).get("cat_unicas") is True and cats:  # uma lista só, de todos os tipos
        cats = ["de todos os tipos: " + cats[0].split(": ", 1)[1]]
    if cats:
        out.append("Categorias da casa: " + "; ".join(cats) + ".")
    return "\n".join(out)


NOW_MAX = 40  # as linhas do agora: cada quadro do CorrerIA mostra só um tipo, e poucas esconderiam as dele
NOW_DAYS = 7


def now_text(d, today, new_list=None, they_leave=None, sagas=None):
    """O que vale agora, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?: hoje}], total}. Primeiro o que sai hoje, depois as
    séries com episódio para ver, as novidades dos jogos que ninguém leu (novas: {id: quantas}) e, por último, os episódios dos próximos
    dias."""
    h, until = today.isoformat(), (today + timedelta(days=NOW_DAYS)).isoformat()
    items = []
    for t in d["titulos"]:
        p = R.episode_of(t, h) if t["tipo"] == "serie" else None
        if p and p.get("data") == h:
            items.append((0, h, {"texto": t["nome"], "detalhe": f"sai hoje: {R.ep_txt(p['temp'], p['ep'])}", "tom": "hoje", "tipo": "serie"}))
        elif p and h < str(p.get("data")) <= until:
            items.append((3, p["data"], {"texto": t["nome"], "detalhe": f"sai {R.br_date(p['data'])[:5]}: {R.ep_txt(p['temp'], p['ep'])}", "tipo": "serie"}))
        if t["tipo"] != "serie" and R.leaves_on(t, h) == h:  # O filme que estreia hoje também
            items.append((0, h, {"texto": t["nome"], "detalhe": "sai hoje", "tom": "hoje", "tipo": t["tipo"]}))
        s = (they_leave or {}).get(t["id"])
        if s and s["dia"] <= until:  # Sai do streaming nesta semana
            items.append((2, s["dia"], {"texto": t["nome"], "detalhe": SD.sentence(s, h), "tipo": t["tipo"]}))
        n = R.still_missing(t) if R.in_progress(t) else None
        if n:
            items.append((1, t.get("visto_em") or "", {"texto": t["nome"], "detalhe": f"{n} {'episódio' if n == 1 else 'episódios'} para ver", "tipo": "serie"}))
        if R.is_reading(t):  # O Continuar lendo
            items.append((1, "", {"texto": t["nome"], "detalhe": "lendo: " + R.page_txt(t), "tipo": "livro"}))
        read = (new_list or {}).get(t["id"])
        if read:
            items.append((2, "", {"texto": t["nome"], "detalhe": f"{read} {'novidade' if read == 1 else 'novidades'} para ler", "tipo": "jogo"}))
    for x in sagas or []:  # A continuação que sai hoje ou saiu nesta semana
        if (today - timedelta(days=NOW_DAYS)).isoformat() <= x["data"] <= h:
            items.append((2, x["data"], {"texto": x["nome"], "detalhe": f"{SG.row(x, h)}: continuação de {x['saga']}", "tipo": x["tipo"]}))
    items.sort(key=lambda x: (x[0], x[1]))
    return json.dumps({"linhas": [x[2] for x in items[:NOW_MAX]], "total": len(items)}, ensure_ascii=False)


def call_fn(name, args, d, people_list, person=None, det=None, now=None, new_list=None, pace=None, they_leave=None, sagas=None):
    """(texto, mudou). det: os detalhes do TMDB já procurados (só no adicionar); novas: as novidades por ler de cada jogo (só no agora);
    ritmo: quanto cada título anda por dia (só no ver e no lendo); saem: {id: {"dia", "onde"}} do que vai sair dos streamings da casa (só
    no ver, no sugerir e no agora); sagas: as continuações (só no agora)."""
    if name not in BY_NAME_MAP:
        raise KeyError(name)
    a = check(name, args)
    if not marks_who(d) and any(k in a for k in WHO_FIELDS if k != "de_quem"):  # o de_quem já é recusado com o Cada um no seu
        raise ToolError(WHO_OFF)
    now = now or datetime.now().isoformat(timespec="seconds")
    try:
        if name == "resumo":
            return summary(d, people_list, date.fromisoformat(now[:10])), False
        if name == "agora":
            return now_text(d, date.fromisoformat(now[:10]), new_list, they_leave, sagas), False
        if name == "sugerir":
            return suggestions_text(d, a, people_list, now, they_leave), False
        if name == "buscar":
            ts = d["titulos"]
            if a.get("texto"):
                target = fold_symbols(a["texto"])
                ts = [t for t in ts if target in fold_symbols(t["nome"]) or target in fold_symbols(t["original"])]
            if a.get("tipo"):
                ts = [t for t in ts if t["tipo"] == a["tipo"]]
            if a.get("situacao"):
                ts = [t for t in ts if t["situacao"] == a["situacao"]]
            if a.get("pessoa"):
                pid = ids_of([a["pessoa"]], people_list)[0]
                ts = [t for t in ts if pid in t["quem"]]
            if a.get("categoria"):
                target = fold_symbols(a["categoria"])
                ts = [t for t in ts if fold_symbols(R.category_name(d, t)) == target]
            if a.get("onde"):  # Por assinatura ou de graça, num serviço
                target = fold_symbols(a["onde"])
                ts = [t for t in ts if any(target in fold_symbols(n) for k in ("assinatura", "gratis") for n in (t.get("onde") or {}).get(k) or [])]
            if a.get("da_para_ver_agora") is True:
                if not home_of(d):
                    raise ToolError("Nenhum streaming da casa marcado: marque em Configurações › Opções ou com odisseia_mudar_opcoes (marcar_streamings).")
                ts = [t for t in ts if R.us_at_home(t, home_of(d))]
            if a.get("idade_ate"):
                ts = [t for t in ts if R.fits_age(t, a["idade_ate"])]
            if a.get("por_servico") is True:
                return services_text(ts, a, home_of(d)), False
            ts = sorted(ts, key=lambda t: t["atualizado"], reverse=True)
            lim = a.get("limite") or 20
            if not ts:
                return "Nenhum título com esses filtros.", False
            with_where = bool(a.get("onde") or a.get("da_para_ver_agora"))
            return "\n".join([f"{len(ts)} títulos" + (f" (os {lim} mais recentes)" if len(ts) > lim else "") + ":"]
                              + ["- " + row(t, people_list, d) + (" · " + R.age_txt(t["idade"]).lower() if a.get("idade_ate") else "") + (" · " + _where(t) if with_where else "") for t in ts[:lim]]), False
        t = R.find(d, a.get("titulo")) if "titulo" in a else None
        if name == "ver":
            out = [row(t, people_list, d)]
            if t["generos"]:
                out.append("Gêneros: " + ", ".join(t["generos"]) + ".")
            if t["tipo"] == "filme" and t.get("duracao"):
                out.append(f"Duração: {t['duracao']} min.")
            if t["tipo"] in ("filme", "serie") and t.get("idade") is not None:
                out.append("Idade indicada no Brasil: " + (R.age_txt(t["idade"]).lower() or "sem") + ".")
            if t["tipo"] == "livro":
                if t.get("autores"):
                    out.append(("Autores: " if len(t["autores"]) > 1 else "Autor: ") + ", ".join(t["autores"]) + ".")
                if t.get("paginas"):
                    out.append(f"Páginas: {t['paginas']}.")
                if R.is_reading(t):
                    out.append("Lendo: " + R.page_txt(t) + ".")
                if t.get("editora"):
                    out.append(f"Editora: {t['editora']}.")
                if t.get("isbn"):
                    out.append(f"ISBN: {t['isbn']}.")
            if t["tipo"] == "jogo":
                if t.get("plataformas"):
                    out.append("Plataformas: " + ", ".join(t["plataformas"]) + ".")
                if t.get("tempo"):
                    out.append("Tempo para terminar: " + ", ".join(f"cerca de {R.hours_txt(t['tempo'][k])} {n}" for k, n in
                                                                   (("h", "só com a história"), ("n", "com extras"), ("c", "com tudo")) if t["tempo"].get(k)) + ".")
            if t["tipo"] in ("filme", "jogo") and t.get("data"):  # A estreia do filme também
                out.append(("Sai em " if t["data"] > now[:10] else "Saiu em ") + R.br_date(t["data"]) + ".")
            out += [x[0].upper() + x[1:] + "." for x in RT.sentences(t, pace, now[:10])]
            if (they_leave or {}).get(t["id"]):
                out.append(SD.sentence(they_leave[t["id"]], now[:10]) + ".")
            if t.get("trailer"):
                out.append("Trailer: https://www.youtube.com/watch?v=" + t["trailer"])
            if t.get("plataforma"):  # Onde a casa joga ou assiste
                out.append(("Onde a casa joga: " if t["tipo"] == "jogo" else "Onde a casa assiste: ") + t["plataforma"] + ".")
            if t["tipo"] in ("filme", "jogo") and t.get("colecao"):
                out.append(f"Coleção: {t['colecao']['nome']}.")
            if t["tipo"] == "serie":
                if t["temporadas"]:
                    out.append("Temporadas: " + ", ".join(f"T{s['n']} ({s['episodios']} ep.)" for s in t["temporadas"]) + (" · terminou" if t["fim"] else "") + ".")
                if t.get("ultimo"):
                    out.append(f"Último que saiu: {R.ep_txt(t['ultimo']['temp'], t['ultimo']['ep'])}" + (f" em {R.br_date(t['ultimo']['data'])}" if t["ultimo"]["data"] else "") + ".")
                if t.get("proximo"):
                    out.append(f"Próximo: {R.ep_txt(t['proximo']['temp'], t['proximo']['ep'])} em {R.br_date(t['proximo']['data'])}.")
            if t["tipo"] in ("filme", "serie"):
                out.append(_where(t))
                if home_of(d):
                    nos = R.us_at_home(t, home_of(d))
                    out.append("Nos streamings da casa: " + (", ".join(nos) if nos else "em nenhum") + ".")
            if t["sinopse"]:
                out.append("Sinopse: " + t["sinopse"])
            if t["notas"]:
                out.append("Notas da casa: " + t["notas"])
            return "\n".join(out), False
        if name == "adicionar":
            if not det:
                where = "IGDB" if a.get("tipo") == "jogo" else "Google Books nem na BrasilAPI" if a.get("tipo") == "livro" else "TMDB" if a.get("tipo") or "jogo" not in R.enabled_kinds(d) else "TMDB nem no IGDB"
                link = " Mande o link da página do jogo no IGDB (igdb.com/games/…)." if where.endswith("IGDB") else ""
                raise ToolError(f"Não achei «{a['nome']}» no {where}.{link}")
            who = ids_of(a["quem"], people_list) if "quem" in a else ([person] if marks_who(d) and person in {p["id"] for p in people_list} else [])
            cat = R.find_category(d, det["tipo"], a["categoria"]) if a.get("categoria") else ""
            if a.get("situacao") == "visto" and not R.store_completed(d) and not R.already_in_list(d, det):
                raise ToolError("O Guardar o que foi concluído está desligado: o que já foi visto não entra na lista.")
            new_item, did_create = R.create(d, det, a.get("situacao") or "quero", who, now)
            if not did_create:
                return f"Já está na lista: {row(new_item, people_list, d)}", False
            if cat:
                new_item["categoria"] = cat
            return f"Adicionado: {row(new_item, people_list, d)}", True
        if name == "marcar":
            fields = {k: a[k] for k in ("situacao", "notas", "pagina", "plataforma", "jogando", "acompanhando") if k in a}
            if "terminar_ate" in a:
                fields["terminar"] = a["terminar_ate"]
            if "data" in a:
                fields["visto_em"] = a["data"]
            if "categoria" in a:
                fields["categoria"] = R.find_category(d, t["tipo"], a["categoria"])
            if "temporada" in a or "episodio" in a:
                # outra temporada sem o episódio não herda o episódio da anterior (T3 E7 de quem viu T2 E7)
                src = _whose_is(t, a, d, people_list, person)
                was = R.where_stopped(t, src)
                if t["tipo"] == "serie" and "episodio" not in a and a["temporada"] and a["temporada"] != was[0]:
                    raise ToolError(f"Diga também o episódio da temporada {a['temporada']} (o último visto).")
                fields.update(temp=a.get("temporada", was[0]), ep=a.get("episodio", was[1]), pessoa=src)
            if "cada_um" in a:
                fields["cada"] = a["cada_um"]
            if "quem" in a:
                fields["quem"] = ids_of(a["quem"], people_list)
            if not fields:
                raise ToolError("Diga o que mudar: situacao, data, categoria, temporada e episodio, pagina, jogando, quem ou notas.")
            R.do_change(t, fields, {p["id"] for p in people_list}, now)
            return f"Feito: {row(t, people_list, d)}", True
        if name == "marcar_varios":
            ts = list({id(t): t for t in (R.find(d, x) for x in a["titulos"])}.values())
            if not ts:
                raise ToolError("Diga quais títulos.")
            base = {c: a[k] for k, c in (("situacao", "situacao"), ("data", "visto_em")) if k in a}
            if "quem" in a:
                base["quem"] = ids_of(a["quem"], people_list)
            if not base and "categoria" not in a:
                raise ToolError("Diga o que mudar: situacao, data, categoria ou quem.")
            items = []
            for t in ts:
                c = dict(base)
                if "categoria" in a:
                    c["categoria"] = R.find_category(d, t["tipo"], a["categoria"])
                items.append({"id": t["id"], "campos": c})
            R.batch(d, items, {p["id"] for p in people_list}, now)
            return "\n".join([f"Feito em {len(ts)} {'título' if len(ts) == 1 else 'títulos'}:"] + ["- " + row(t, people_list, d) for t in ts]), True
        if name == "lendo":
            return reading_text(d, people_list, pace, now[:10]), False
        if name == "proximo_episodio":
            src = _whose_is(t, a, d, people_list, person)
            R.next_ep(t, now, src)
            end = " A série acabou: ficou como Visto." if R.store_completed(d) else " A série acabou e sai da lista."
            by = f" por {names_of([src], people_list)[0]}" if src else ""
            return f"Feito: {t['nome']} {R.ep_txt(*R.where_stopped(t, src))} visto{by}." + (end if t["situacao"] == "visto" else ""), True
        if name == "categoria":
            unique_ones = d["ajustes"].get("cat_unicas") is True
            kind, action = a.get("tipo") or (R.enabled_kinds(d)[0] if unique_ones else None), a["acao"]
            if not kind:
                raise ToolError("Falta: tipo (filme, serie, jogo ou livro).")
            if kind not in R.enabled_kinds(d):
                raise ToolError(f"Os {R.PLURALS[kind]} estão desligados (Mais › Configurações › Opções › O que controlar).")
            if action == "nova":
                c = R.change_categories(d, {"acao": "nova", "tipo": kind, "nome": a["nome"], **({"cor": a["cor"]} if a.get("cor") else {})})
                return (f"Categoria criada: {c['nome']}." if unique_ones else f"Categoria criada nos {R.PLURALS[kind]}: {c['nome']}."), True
            cid = R.find_category(d, kind, a["nome"])
            stale = R.category_name(d, {"tipo": kind, "categoria": cid})
            if action in ("renomear", "mudar"):  # Também a cor (a janela da categoria tem o nome e a cor)
                if not str(a.get("novo_nome") or "").strip() and not a.get("cor"):
                    raise ToolError("Falta: novo_nome ou cor.")
                c = R.change_categories(d, {"acao": "editar", "id": cid, **({"nome": a["novo_nome"]} if str(a.get("novo_nome") or "").strip() else {}),
                                           **({"cor": a["cor"]} if a.get("cor") else {})})
                return (f"Categoria renomeada: {stale} → {c['nome']}." if c["nome"] != stale else f"Categoria {c['nome']}:") + (f" cor {c['cor']}." if a.get("cor") else ""), True
            n = sum(1 for t in d["titulos"] if t.get("categoria") == cid)
            R.change_categories(d, {"acao": "apagar", "id": cid})
            return f"Categoria apagada: {stale}." + (f" {n} {'título ficou' if n == 1 else 'títulos ficaram'} sem categoria." if n else ""), True
        if name == "apagar_varios":
            ts = list({id(t): t for t in (R.find(d, x) for x in a["titulos"])}.values())
            if not ts:
                raise ToolError("Diga quais títulos.")
            outside = {t["id"] for t in ts}
            d["titulos"] = [x for x in d["titulos"] if x["id"] not in outside]
            return "\n".join([f"{'Apagado' if len(ts) == 1 else 'Apagados'} {len(ts)} {'título' if len(ts) == 1 else 'títulos'}:"] + ["- " + t["nome"] for t in ts]), True
        if name == "apagar":  # a última: o nome já foi conferido
            d["titulos"] = [x for x in d["titulos"] if x["id"] != t["id"]]
            return f"Apagado: {t['nome']}.", True
    except R.RuleError as e:
        raise ToolError(str(e)) from None
    return None


def reading_text(d, people_list, pace=None, today=""):
    """Os livros em Lendo, o que andou por último primeiro."""
    ts = sorted((t for t in d["titulos"] if R.is_reading(t)), key=lambda t: t.get("atualizado") or "", reverse=True)
    if not ts:
        n = sum(1 for t in d["titulos"] if t["tipo"] == "livro" and t["situacao"] == "quero")
        return "Nenhum livro em leitura agora" + (f" ({n} em Quero ler; marque a página com marcar e pagina)." if n else ".")
    out = [f"{len(ts)} {'livro' if len(ts) == 1 else 'livros'} em leitura:"]
    for t in ts:
        pct = f" ({round(100 * t['pagina'] / t['paginas'])}%)" if t.get("paginas") else ""
        out.append(f"- {t['id']} | {t['nome']}" + (" · " + t["autores"][0] if t.get("autores") else "") + " · " + R.page_txt(t) + pct
                   + (" · " + ", ".join(names_of(t["quem"], people_list)) if t["quem"] and marks_who(d) else "") + "".join(" · " + x for x in RT.sentences(t, pace, today)))
    return "\n".join(out)


def books_text(rs):
    """O que a busca de livros achou (o buscar_livro), com o que já está na lista."""
    if not rs:
        return "Nenhum livro com esse nome ou ISBN."
    out = [f"{len(rs)} {'livro' if len(rs) == 1 else 'livros'}:"]
    for r in rs[:10]:
        parts = [r["nome"] + (f" ({r['ano']})" if r.get("ano") else "")]
        parts += [", ".join(r["autores"][:2])] if r.get("autores") else []
        parts += [f"{r['paginas']} páginas"] if r.get("paginas") else []
        parts += [r["editora"]] if r.get("editora") else []
        parts += [f"ISBN {r['isbn']}"] if r.get("isbn") else []
        parts += [f"já na lista ({r['ja']}, {R.status_name('livro', r['situacao']).lower()})"] if r.get("ja") else []
        out.append("- " + " · ".join(parts))
    return "\n".join([*out, "Para pôr na lista: adicionar com tipo livro e o nome ou o ISBN."])


def best(results, name, kind=None, year=None):
    """O resultado da busca do TMDB que combina com o pedido: o tipo e o ano mandam; depois o nome igual; senão o primeiro."""
    rs = [r for r in results if not kind or r["tipo"] == kind]
    if year:
        rs = [r for r in rs if r.get("ano") in (year, year - 1, year + 1)] or rs
    target = fold_symbols(name)
    equal = [r for r in rs if target in (fold_symbols(r["nome"]), fold_symbols(r["original"]))]
    return (equal or rs or [None])[0]


def collection_text(res, situation):
    """O que adicionar uma coleção fez, numa frase."""
    game = res.get("tipo") == "jogo"
    status, seen = R.status_name(res.get("tipo") or "filme", situation), R.status_name(res.get("tipo") or "filme", "visto")
    parts = []
    if res["novos"]:
        one, several = ("jogo posto", "jogos postos") if game else ("filme posto", "filmes postos")
        parts.append(f"{res['novos']} {one if res['novos'] == 1 else several} na lista como {status}")
    if res["marcados"]:
        parts.append(f"{res['marcados']} {'marcado' if res['marcados'] == 1 else 'marcados'} como {seen}")
    if res["ja"]:
        parts.append(f"{res['ja']} já {'estava' if res['ja'] == 1 else 'estavam'} na lista")
    if res["fora"]:
        parts.append(f"{res['fora']} ainda não {'saiu' if res['fora'] == 1 else 'saíram'}")
    cat = f" Categoria de todos: {res['categoria'] or 'nenhuma'}." if "categoria" in res else ""
    return f"{res['nome']}: " + (", ".join(parts) if parts else "nada a mudar") + "." + cat


COLLECTIONS = {"colecao": "coleção de filmes", "colecao_jogos": "coleção de jogos"}


def list_text(name, rs, kind=""):
    """Uma lista pronta em linhas, dizendo o que a casa já tem."""
    title = (G.ALL_LISTS if kind == "jogo" else T.ALL_LISTS)[name]
    if not rs:
        return f"{title}: nada agora."
    sources = sorted({"IGDB" if r["tipo"] in ("jogo", "colecao_jogos") else "TMDB" for r in rs}, reverse=True)
    out = [f"{title} ({' e '.join(sources)}):"]
    for r in rs:
        s = f"- {r['nome']}" + (f" ({r['ano']})" if r["ano"] else "") + f" · {COLLECTIONS.get(r['tipo']) or R.KINDS[r['tipo']].lower()}"
        if r.get("situacao"):
            s += f" · na lista: {R.status_name(r['tipo'], r['situacao']).lower()}"
        out.append(s)
    return "\n".join(out)

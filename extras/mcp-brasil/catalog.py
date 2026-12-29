"""O que o MCP Brasil oferece: as ferramentas do mcp-brasil que a casa usa, uma por uma, e por que as outras ficam de fora.

Cada ferramenta daqui foi lida no código dele e chamada de verdade: só lê dado público, por um endereço que está no outbound.py. Uma versão nova do
mcp-brasil com uma ferramenta que não está em nenhuma das duas listas reprova o teste: alguém tem de ler antes de ela chegar à casa."""

# {parte: {ferramenta: (o nome que a pessoa vê, o que a IA precisa saber antes de usar)}}
OFFERED = {
    "encontracep": {
        "consultar_cep_detalhado": ("CEP, com escolas e postos perto", ""),
    },
    "brasilapi": {
        "consultar_cep": ("CEP, só o endereço", "Use quando a consulta de CEP com o entorno não responder."),
        "consultar_cnpj": ("Empresa pelo CNPJ", ""),
        "consultar_ddd": ("Cidades de um DDD", ""),
        "consultar_banco": ("Banco pelo número", ""),
        "consultar_cotacao": ("Cotação de uma moeda no dia", "Moedas: USD, EUR, GBP, JPY, CHF, CAD, AUD, DKK, NOK e SEK. A data é AAAA-MM-DD."),
        "consultar_feriados": ("Feriados nacionais do ano", "Não traz os feriados do estado nem os da cidade."),
        "consultar_taxa": ("Selic, CDI e IPCA de hoje", ""),
        "consultar_isbn": ("Livro pelo ISBN", ""),
    },
    "saude": {
        "buscar_municipio_geocodigo": ("Código de uma cidade", ""),
        "listar_tipos_estabelecimento": ("Tipos de serviço de saúde", ""),
        "buscar_por_tipo": ("Hospitais, UPAs, postos e farmácias da cidade", "Para urgência, use 73 (UPA e pronto atendimento) e 05 (hospital geral). Posto de saúde é 02 e farmácia é 43. "
                            "Não diz a distância. O telefone sai na consulta pelo CNES."),
        "buscar_estabelecimento_por_cnes": ("Telefone e endereço de um serviço de saúde", ""),
        "buscar_alertas_dengue": ("Alerta de dengue, zika e chikungunya", ""),
    },
    "ibge": {
        "consultar_nome": ("Quantas pessoas têm um nome", ""),
        "ranking_nomes": ("Nomes mais comuns", ""),
        "consultar_agregado": ("População, PIB e área de um lugar", "Traz só o valor mais novo, e a resposta não diz o ano. Avise que o ano não veio."),
    },
    "bacen": {
        "indicadores_atuais": ("Selic, inflação e economia agora", "O dólar daqui é a média do mês. Para o do dia, use a cotação de uma moeda."),
        "buscar_serie": ("Procurar um índice do Banco Central", ""),
        "ultimos_valores": ("Últimos valores de um índice", ""),
        "consultar_serie": ("Um índice entre duas datas", ""),
        "calcular_variacao": ("Quanto um índice subiu ou caiu", "Mande as duas datas, DD/MM/AAAA, e não o número de períodos."),
        "comparar_series": ("Comparar índices", ""),
        "expectativas_focus": ("Previsão do mercado (Focus)", ""),
    },
    "bcb_olinda": {
        "ptax_dolar_periodo": ("Dólar dia a dia", "As datas são MM-DD-AAAA, com o mês primeiro."),
        "focus_selic": ("Previsão da Selic nas próximas reuniões", ""),
    },
    "tabua_mares": {
        "listar_portos": ("Portos de um estado", ""),
        "consultar_tabua_mare": ("Tábua de marés de um porto", "Só tem o ano que aparece na resposta: confira se é o ano pedido."),
        "porto_mais_proximo_geral": ("Porto mais perto de um lugar", ""),
        "tabua_mare_por_geolocalizacao": ("Tábua de marés perto de um lugar", "Só tem o ano que aparece na resposta: confira se é o ano pedido."),
    },
    "diario_oficial": {
        "dou_buscar": ("Diário Oficial da União", ""),
        "dou_buscar_avancado": ("Diário Oficial da União, por data e órgão", ""),
    },
    "noticias": {
        "ultimas_noticias": ("Últimas notícias", "Fontes: agencia_brasil_geral, agencia_brasil_politica, agencia_brasil_economia, agencia_brasil_justica, camara_ultimas e senado_ultimas."),
        "buscar_noticias": ("Notícias sobre um assunto", "Fontes: agencia_brasil_geral, agencia_brasil_politica, agencia_brasil_economia, agencia_brasil_justica, camara_ultimas e senado_ultimas."),
        "resumo_politica": ("Resumo da política", ""),
    },
    "inpe": {
        "buscar_focos_queimadas": ("Focos de queimada", "Peça um dia, ou até 7 dias seguidos: um período maior não cabe."),
    },
}

# de quem é cada dado: a resposta diz, como pedem o mcp-brasil (NOTICE e SOURCES.md) e os próprios serviços
SOURCES = {
    "encontracep": "Encontra CEP, https://encontracep.com.br/desenvolvedores/",
    "brasilapi": "BrasilAPI, https://brasilapi.com.br",
    "saude": "Ministério da Saúde (CNES), https://cnes.datasus.gov.br, e InfoDengue (Fiocruz e FGV), https://info.dengue.mat.br",
    "ibge": "IBGE, https://servicodados.ibge.gov.br",
    "bacen": "Banco Central, https://www.bcb.gov.br",
    "bcb_olinda": "Banco Central, https://www.bcb.gov.br",
    "tabua_mares": "Tábua de Marés, https://tabuamare.api.br, com as tábuas da Marinha",
    "diario_oficial": "Imprensa Nacional, https://www.in.gov.br",
    "noticias": "Agência Brasil, Câmara dos Deputados e Senado Federal",
    "inpe": "INPE, Programa Queimadas, https://terrabrasilis.dpi.inpe.br",
}

# as partes que não entram, com o que elas responderam em 29/12/2026
PARTS_LEFT_OUT = {
    "anvisa": "o site da Anvisa bloqueia o pedido (403) em todas as buscas de remédio",
    "farmacia_popular": "«farmácia credenciada» traz dentista, laboratório e ambulância; a lista de remédios é fixa no código e está velha",
    "rename": "só conhece 41 remédios, fixos no código: diria que os outros não existem no SUS",
    "imunizacao": "os três serviços não respondem, e o calendário de vacinas é fixo no código, com doses que já mudaram",
    "aneel": "só dá o nome dos arquivos da Aneel, nunca o valor de uma tarifa",
}

# as ferramentas que não entram, das partes que entram
TOOLS_LEFT_OUT = {
    "brasilapi": {
        "listar_bancos": "a lista inteira ocupa a conversa; o banco sai pelo número",
        "listar_moedas": "vem sem o nome das moedas",
        "listar_tabelas_fipe": "dá erro (500)",
        "listar_marcas_fipe": "só serve à busca de veículos",
        "buscar_veiculos_fipe": "mostra o código do modelo na coluna do valor: a IA diria um preço errado",
        "buscar_ncm": "código de nota fiscal, sem uso em casa",
        "consultar_pix_participantes": "lista de instituições, sem uso em casa",
        "consultar_registro_br": "endereço de site, sem uso em casa",
    },
    "saude": {
        "buscar_estabelecimentos": "sem o tipo, traz os primeiros da lista, em qualquer ordem",
        "buscar_profissionais": "o Ministério da Saúde tirou esse serviço do ar",
        "consultar_leitos": "não filtra por cidade",
        "buscar_urgencias": "traz laboratório e clínica de imagem no lugar da urgência",
        "buscar_por_coordenadas": "diz «próximos», mas não ordena pela distância",
        "resumo_rede_municipal": "soma a primeira página como se fosse a cidade toda",
        "comparar_municipios": "a mesma soma errada do resumo",
        "buscar_situacao_gripe": "o serviço da Fiocruz não responde (20 s de espera)",
        "listar_bases_datasus": "lista de bases, sem uso em casa",
        "listar_doencas_notificaveis": "lista fixa no código, sem uso em casa",
    },
    "ibge": {
        "listar_estados": "a IA já sabe", "listar_regioes": "a IA já sabe", "buscar_municipios": "a lista inteira do estado; o código sai pelo nome da cidade",
        "listar_pesquisas": "milhares de linhas para quem faz pesquisa", "obter_malha": "contorno de mapa, sem uso em casa", "buscar_cnae": "atividade de empresa, sem uso em casa",
    },
    "bacen": {
        "metadados_serie": "repete o que a busca já diz", "series_populares": "repete a busca, com a lista inteira",
    },
    "bcb_olinda": {
        "ptax_dolar": "a cotação de uma moeda já responde", "ptax_moeda": "a cotação de uma moeda já responde", "listar_moedas_ptax": "a lista vai na descrição da cotação",
        "focus_anual": "devolve as previsões de 2018 como as mais recentes", "focus_mensal": "a previsão do mercado já responde", "listar_indicadores_focus": "repete a descrição",
    },
    "tabua_mares": {
        "listar_estados_costeiros": "a IA já sabe", "buscar_portos": "a tábua já diz o porto", "porto_mais_proximo": "o que procura no Brasil todo já responde",
    },
    "diario_oficial": {
        **dict.fromkeys(("buscar_cidades", "buscar_diarios", "buscar_diarios_regiao", "listar_territorios", "listar_diarios_recentes", "buscar_diario_unificado"),
                        "o serviço dos diários das cidades (Querido Diário) passou de 30 s na maioria das vezes, e o de São Paulo parou em março de 2025"),
        "dou_edicao_do_dia": "só o link das edições", "dou_buscar_por_orgao": "a busca avançada já responde",
    },
    "noticias": {
        "listar_fontes": "lista uma fonte que saiu do ar; as que respondem vão na descrição",
    },
    "inpe": {
        "consultar_desmatamento": "cem pedaços de mapa sem a cidade nem a soma", "alertas_deter": "cem linhas soltas, sem a soma", "dados_satelite": "lista de satélites, sem uso em casa",
    },
}


def _short_city_code(arguments):
    """O Ministério da Saúde usa o código da cidade sem o último número: com os 7, ele diz que a cidade não tem hospital nenhum."""
    code = "".join(c for c in str(arguments.get("codigo_municipio") or "") if c.isdigit())
    return {**arguments, "codigo_municipio": code[:6]} if len(code) == 7 else arguments


def _latest_only(arguments):
    """Com vários anos, a tabela do IBGE sai com linhas iguais e sem dizer de que ano é cada uma."""
    return {**arguments, "periodos": "-1"}


# o conserto do pedido antes de ele ir: {parte_ferramenta: função dos argumentos}
FIXES = {"saude_buscar_por_tipo": _short_city_code, "ibge_consultar_agregado": _latest_only}

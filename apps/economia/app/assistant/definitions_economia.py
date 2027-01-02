"""A lista das ferramentas que o CorrerIA vê."""

from helpers import money
from matching import aisles
from services.number_options import NUMBERS
from shared import house_numbers
from services import ethanol
from stores import region
from assistant import schema
from services import food_rules

CORRERIA_TOOLS = [
    {"nome": "lista", "titulo": "Lista de compras", "grava": False, "apaga": False,
     "descricao": "Os itens da lista de compras com o preço mais barato de cada um (a loja e as outras, o tamanho de sempre e o "
                  "preço por quilo, litro ou unidade), quantas vezes foi comprado, de quanto em quanto tempo e se deve estar "
                  "acabando. Com mais de uma unidade, o preço de cada loja é o de cada uma, já com a parte dela do frete, e o total das unidades vem "
                  "escrito. «Parecido» é outro produto: diga isso. Comece por aqui. Com por_corredor, na ordem de quem anda pela loja.",
     "entrada": schema._obj({"por_corredor": {"type": "boolean", "description": "Os itens por corredor do mercado."}, "loja": {"type": "string", "description": "Com por_corredor: a ordem dos corredores desta loja."}})},
    {"nome": "indicadores", "titulo": "Indicadores e gráficos", "grava": False, "apaga": False,
     "descricao": "A fonte para «análise», «como estamos», «o que piorou» e «estou gastando mais?» nas compras: os números do EconomIA "
                  "com o sinal (bom, ruim ou neutro) e a frase de cada um (gasto no mês, pago acima do menor preço, economia de verdade, a inflação da casa, "
                  "itens que acabam antes do previsto na Reposição, hora de repor e, com os Postos ligados, a gasolina), e os 12 meses. "
                  "Com graficos: true, também os números de cada gráfico da tela, para analisar.",
     "entrada": schema._obj({"graficos": {"type": "boolean", "description": "true para receber também os números de cada gráfico (para uma análise)."},
                      "ano": {"type": "integer", "description": "Só o resumo daquele ano, como 2026."},
                      "dinheiro": {"type": "boolean", "description": "Com o ano: true traz também os valores em reais."}})},
    {"nome": "cotas", "titulo": "Limites das integrações", "grava": False, "apaga": False,
     "descricao": "Quanto da cota gratuita das APIs configuradas no EconomIA já foi usado (SerpApi, Brave Search e Google).",
     "entrada": schema._obj({})},
    {"nome": "agora", "titulo": "O que vale agora", "grava": False, "apaga": False,
     "descricao": "Em poucas linhas, o que precisa de atenção agora: o que a Reposição tem para repor (vencido ou que vence em até "
                  "7 dias) e os consumíveis do InventarIA que acabaram ou acabam em até 7 dias (os que não estão na lista), e os itens da lista de compras, com o mais barato "
                  "de cada um. precisam_de_atencao é o número vermelho do Agora: quantos deles faltam pôr na lista. Para pôr de uma vez o que está acabando, use economia_por_acabando; para os detalhes, economia_lista e "
                  "economia_reposicao.",
     "entrada": schema._obj({})},
    {"nome": "preco", "titulo": "Onde está mais barato", "grava": False, "apaga": False,
     "descricao": "O preço de um produto em cada loja (da lista, pela última busca: o dia, o tamanho e o preço por quilo, litro ou "
                  "unidade), da mais barata à mais cara para a quantidade que está na lista, com o preço de cada uma e o total, e as ofertas que são esse produto; as de outro tamanho vêm à parte, para comparar pelo preço por medida. "
                  "Com mais de um item parecido na lista (dois leites), traz cada um: diga os dois ou pergunte qual. Com três baixas de preço "
                  "ou mais no histórico, diz de quanto em quanto tempo o item costuma baixar e se dá para esperar; o passado não garante. Diz também em que loja o item costuma sair mais barato. O preço com «a casa pagou» é o que a própria casa disse, com o dia.",
     "entrada": schema._obj({"produto": schema.PRODUCT}, ["produto"])},
    {"nome": "qual_compensa", "titulo": "Qual sai mais em conta?", "grava": False, "apaga": False,
     "descricao": "Compara dois ou três produtos da prateleira pelo preço e pelo tamanho que a pessoa disse, e diz qual sai mais barato por quilo, litro, metro ou unidade, e quanto. Faz a conta do «leve 3, pague 2» e da "
                  "segunda unidade com desconto. Não busca preço nenhum. Para «o de 800 g a 17,90 ou o de 1,2 kg a 24,90?».",
     "entrada": schema._obj({"opcoes": {"type": "array", "minItems": 2, "maxItems": 3, "description": "Os produtos, na ordem em que a pessoa disse.", "items": schema._obj({
         "preco": {"type": "number", "exclusiveMinimum": 0, "description": "O preço de um, em reais."},
         "tamanho": {"type": "string", "description": "O tamanho de um, com a medida: «800 g», «1,2 kg», «6 x 350 ml», «12 un»."},
         "leve": {"type": "integer", "description": "No «leve 3, pague 2», o 3."},
         "pague": {"type": "number", "description": "No «leve 3, pague 2», o 2."},
         "segunda_com": {"type": "number", "description": "O desconto da segunda unidade, em %: pela metade é 50."}}, ("preco", "tamanho"))}}, ["opcoes"])},
    {"nome": "trocas", "titulo": "Onde dá para economizar", "grava": False, "apaga": False,
     "descricao": "As trocas por um similar (a mesma seção da loja, a mesma medida) que deixam a lista mais barata, com quanto cada uma economiza. Ficam de fora o que a casa ama, os remédios, o que já tem uma escolha e a "
                  "troca que a casa recusou. Para «como deixo esta lista mais barata?».",
     "entrada": schema._obj({})},
    {"nome": "trocar", "titulo": "Trocar por um similar", "grava": True, "apaga": False,
     "descricao": "Faz uma troca do economia_trocas, depois que a pessoa aceitou: o similar vira a escolha do item. Com recusar, ela não volta a ser oferecida. Uma por vez.",
     "entrada": schema._obj({"produto": schema.DO_ITEM, "recusar": {"type": "boolean", "description": "true: a pessoa não quer esta troca."}}, ["produto"])},
    {"nome": "na_epoca", "titulo": "Fruta e verdura da época", "grava": False, "apaga": False,
     "descricao": "As frutas, os legumes e as verduras que estão na época no estado da casa, neste mês ou em outro. Para «que fruta está boa agora?» e para montar a lista da feira.",
     "entrada": schema._obj({"mes": {"type": "integer", "minimum": 1, "maximum": 12, "description": "O mês, de 1 a 12. Vazio: o de agora."}})},
    {"nome": "preciso_hoje", "titulo": "Preciso hoje", "grava": False, "apaga": False,
     "descricao": "Onde comprar um produto agora, quando a pessoa tem pressa («preciso de dipirona agora», «onde compro leite a esta hora?»): as lojas da rua que têm o "
                  "preço dele ou vendem esse tipo de coisa, da mais perto para a mais longe, com o horário, o telefone e o endereço. Não é a mais barata: para isso, economia_preco.",
     "entrada": schema._obj({"produto": schema.PRODUCT, "categoria": {"type": "string", "enum": ["farmacias", "mercados", "petshops"], "description": "O tipo de loja, quando o nome não diz."}}, ["produto"])},
    {"nome": "escolher_marca", "titulo": "Escolher a marca", "grava": False, "apaga": False,
     "descricao": "As marcas de um produto sem marca (\"leite\", \"sabão em pó\") nas lojas com busca no site, como o Escolher a marca "
                  "da tela: cada produto com o menor preço, a loja e o preço por litro, quilo ou unidade; primeiro o que a casa ama "
                  "(InventarIA), por último o que ela odeia. Se não couberem todos, o fim diz quantos faltam e como ver. "
                  "Para \"qual leite eu compro?\". Sem uma busca das últimas horas, "
                  "começa a busca e diz para perguntar de novo em 1 minuto. Para o item que já está na lista, economia_mudar_item "
                  "com novo_nome; para um que não está, economia_por_na_lista. O preço vem na próxima busca.",
     "entrada": schema._obj({"produto": {"type": "string", "description": "O produto sem marca, como \"leite\" ou \"sabão em pó\"."},
                            "a_partir_de": {"type": "integer", "minimum": 1, "description": "Para ver o resto de uma resposta que não coube: o número da linha que ela disse."}},
                           ["produto"])},
    # O Avaliar da tela
    {"nome": "avaliar_produto", "titulo": "Avaliar um produto", "grava": False, "apaga": False,
     "descricao": "As avaliações de verdade de um produto (o nome com a marca e o tamanho), pela IA do EconomIA com a busca na web, "
                  "como o Avaliar da tela: a nota e quantas avaliações em cada fonte (lojas, Mercado Livre, Amazon, Reclame Aqui da "
                  "marca), a média, 3 prós, 3 contras, os problemas que se repetem e o veredito; cada afirmação com o link. Com "
                  "comparar_com (o item de agora da lista), diz se o produto é melhor, igual ou pior. Guardada 30 dias; de_novo "
                  "pergunta outra vez. Pode levar até 1 minuto. Para \"esse é bom?\", \"vale a pena trocar?\".",
     "entrada": schema._obj({"produto": {"type": "string", "description": "O produto com a marca e o tamanho, como \"Leite Vaca Feliz 1 L\"."},
                      "comparar_com": {"type": "string", "description": "O item de agora da lista, para comparar."},
                      "de_novo": {"type": "boolean"}}, ["produto"])},
    {"nome": "historico_precos", "titulo": "Histórico de preços", "grava": False, "apaga": False,
     "descricao": "O preço de um item da lista ao longo dos dias (o menor de cada dia, guardado a cada busca): o de agora contra a "
                  "média, o menor e o maior, para saber se a promoção é de verdade, de quanto em quanto tempo ele costuma baixar e em que loja costuma sair mais barato. Sem produto, os itens da lista com o preço de "
                  "hoje contra a média deles, o que mais caiu primeiro, e a loja que mais vezes teve o menor preço da lista.",
     "entrada": schema._obj({"produto": {"type": "string", "description": "O item da lista (o nome ou parte dele). Vazio: todos os da lista."}})},
    # o endereço da casa nunca sai por uma ferramenta; sem cep, a ferramenta pede o CEP
    {"nome": "preco_bom", "titulo": "Esse preço está bom?", "grava": False, "apaga": False,
     "descricao": "Se um preço está bom, normal ou caro: primeiro pelo que o EconomIA já viu desse produto (a mediana dos últimos "
                  "6 meses), depois pela faixa de preço no Brasil, pela busca do Google (guardada 7 dias). Responde o veredito, uma "
                  "linha com o porquê, de quanto em quanto tempo o item da lista costuma baixar e os links das fontes. Vão só o produto, o "
                  "tamanho e o preço. Para \"esse preço está bom?\", "
                  "\"tá caro?\".",
     "entrada": schema._obj({"produto": {"type": "string", "description": "O produto com a marca e o tamanho, como \"Café Vale 500 g\"."},
                      "preco": {"type": "number", "description": "O preço em reais."},
                      "tamanho": {"type": "string", "description": "O tamanho, se não estiver no nome, como \"500 g\"."}}, ["produto", "preco"])},
    {"nome": "cep", "titulo": "Endereço pelo CEP", "grava": False, "apaga": False,
     "descricao": "A rua, o bairro, a cidade e o estado de um CEP mandado, pela BrasilAPI. Serve para conferir um CEP ou o endereço "
                  "de uma loja. O CEP e o endereço da casa não saem do EconomIA: sem cep, pergunte qual é.",
     "entrada": schema._obj({"cep": {"type": "string", "description": "Os 8 números, como 01000-000."}}, ["cep"])},
    {"nome": "combustivel", "titulo": "Preço dos combustíveis", "grava": False, "apaga": False,
     "descricao": "O preço da gasolina, do etanol, do diesel e do GNV nos postos perto de casa (ou da cidade) e o do gás de cozinha, o botijão de 13 kg, nas revendas da cidade, pela pesquisa "
                  "semanal da ANP: a média, os mais baratos, se o etanol compensa no carro da casa e se vale a pena ir até um posto mais longe. Com produto, só ele (com mais postos).",
     "entrada": schema._obj({"produto": {"type": "string", "description": "gasolina, gasolina aditivada, etanol, diesel, diesel s10, gnv ou gás de cozinha (o «gás» sozinho é o de cozinha). Vazio: todos."}})},
    {"nome": "abastecimentos", "titulo": "Abastecimentos do carro", "grava": False, "apaga": False,
     "descricao": "Os abastecimentos que a casa anotou e o que eles dizem de cada carro: quantos km faz por litro, quanto custa o quilômetro e até quantos % da gasolina o etanol compensa.",
     "entrada": schema._obj({})},
    {"nome": "abasteci", "titulo": "Anotar um abastecimento", "grava": True, "apaga": False,
     "descricao": "Anota um abastecimento do carro: o combustível, os litros, o total pago e os quilômetros do painel. Com dois tanques de cada combustível, o EconomIA sabe quanto o carro faz. "
                  "O preço pago passa a valer para o posto. Com id, corrige um já anotado, só nos campos dados. O gasto não vai para o GerencIA nem os quilômetros para o CronologIA: "
                  "se a pessoa usa esses módulos, ofereça anotar lá também.",
     "entrada": schema._obj({"combustivel": {"type": "string", "description": "gasolina, gasolina aditivada, etanol, diesel, diesel s10 ou gnv."},
                      "litros": {"type": "number", "exclusiveMinimum": 0, "description": "Quantos litros entraram (m³, no gnv)."},
                      "valor": {"type": "number", "exclusiveMinimum": 0, "description": "O total pago, em reais."},
                      "km": {"type": "number", "exclusiveMinimum": 0, "description": "Os quilômetros do painel. Sem eles, o consumo não sai."},
                      "encheu": {"type": "boolean", "description": "Se encheu o tanque (de início, sim). A conta do consumo só vale de tanque cheio a tanque cheio."},
                      "posto": {"type": "string", "description": "O nome do posto, como no economia_combustivel."},
                      "carro": {"type": "string", "description": "Qual carro, quando a casa tem mais de um (carros, no economia_opcoes)."},
                      "dia": {"type": "string", "description": "O dia, AAAA-MM-DD. Vazio: hoje."},
                      "id": {"type": "string", "description": "Só para corrigir: o id do economia_abastecimentos."}})},
    {"nome": "apagar_abastecimento", "titulo": "Apagar um abastecimento", "grava": True, "apaga": True,
     "descricao": "Apaga um abastecimento anotado por engano.",
     "entrada": schema._obj({"id": {"type": "string", "description": "O id, do economia_abastecimentos."}}, ["id"])},
    {"nome": "carrinho", "titulo": "Simular o carrinho no site", "grava": False, "apaga": False,
     "descricao": "Põe itens da lista no carrinho do site de uma loja que o economia_lojas mostra com preço direto, pelo CEP da casa, "
                  "sem comprar: o preço de agora, o que está fora do estoque, o frete de entregar e de retirar, o frete grátis e as "
                  "promoções do carrinho. Usa o produto que a última busca achou; sem produtos, a lista toda.",
     "entrada": schema._obj({"loja": {"type": "string", "description": "O nome da loja, como em economia_lojas."},
                      "produtos": {"type": "array", "items": {"type": "string"}, "description": "Os itens, com os nomes da lista. Vazio: a lista toda."}}, ("loja",))},
    {"nome": "ofertas", "titulo": "Ofertas", "grava": False, "apaga": False,
     "descricao": "As ofertas válidas hoje das lojas acompanhadas, as de maior desconto primeiro (ou na ordem pedida), cada uma com o "
                  "tamanho e o preço por quilo, litro ou unidade. Dá para filtrar pelo tipo de loja, pela loja, pelo que está na lista "
                  "de compras e pelo produto (busca: o produto mesmo, "
                  "não outro com a palavra no nome; com o tamanho, como \"arroz 5 kg\", as de outro tamanho vêm à parte).",
     "entrada": schema._obj({"categoria": {"type": "string", "enum": list(schema.CORRERIA_CATS), "description": "O tipo de loja."},
                      "loja": {"type": "string", "description": "Parte do nome da loja, como \"Carrefour\"."},
                      "busca": {"type": "string", "description": "Palavras do produto, como \"café\"."},
                      "ordem": {"type": "string", "enum": list(schema.OFFERS_ORDER),
                                "description": "desconto: o maior primeiro (padrão); preco: o menor primeiro; para_voce: as da lista e as do gosto da casa primeiro."},
                      "so_da_lista": {"type": "boolean", "description": "true: só as que são um item da lista de compras."},
                      "limite": {"type": "integer", "minimum": 1, "maximum": schema.MAX_CORRERIA_OFFERS, "description": "Quantas (até 50; padrão 15)."}})},
    # Os itens da lista em oferta, em JSON, para o quadro Promoções
    {"nome": "promocoes", "titulo": "Itens da lista em oferta", "grava": False, "apaga": False,
     "descricao": "Os itens da lista de compras que estão em oferta agora numa loja acompanhada (as mesmas do aviso de oferta da "
                  "lista: todas as palavras do item no nome da oferta, sem as escondidas), com a loja, o preço, o de antes e até "
                  "quando, quando a loja diz; o maior desconto primeiro, até 12. Serve para \"tem oferta de algo da lista?\".",
     "entrada": schema._obj({})},
    {"nome": "roteiro", "titulo": "Roteiro de compras", "grava": False, "apaga": False,
     "descricao": "As lojas acompanhadas (com a distância) e o total do que falta comprar da lista em cada loja física (o que já foi "
                  "comprado hoje não conta): quantos itens têm preço nela e quanto dá, da que tem mais itens e o menor total. Com a chave do TomTom, ou a do Google Places com a Routes API, também os km "
                  "e o tempo de carro até cada loja e a melhor ordem para passar nas de menor total (ida e volta). Serve para "
                  "\"onde compro tudo de uma vez?\" e \"em que ordem eu passo?\".",
     "entrada": schema._obj({
         "ja_passo_em": {"type": "array", "items": {"type": "string"}, "description": "Uma ou duas lojas em que a pessoa já vai passar: entram primeiro, e a resposta diz se outra parada compensa. Para \"vou ao Mercado Sol, o que compro lá?\"."},
         "como_vai": {"type": "string", "description": "a pé, de bicicleta, de ônibus ou de carro. Sem carro, só as lojas perto, com o peso da compra."},
         "tenho": {"type": "number", "description": "Quanto a pessoa tem hoje, em reais: a resposta diz o que cabe e o que fica para depois. Nada é gravado."},
         "listas": {"type": "array", "items": {"type": "string"}, "description": "As listas prontas desta ida, uma ou mais. Vazio: tudo o que falta."},
         "so_vale": {"type": "string", "description": "O nome de um vale da casa (alimentação, refeição): só as lojas onde ele passa. Sem dizer, vale o escolhido na tela; «não» deixa todas."}})},
    {"nome": "cupons", "titulo": "Cupons", "grava": False, "apaga": False,
     "descricao": "Os cupons válidos das lojas acompanhadas e os guardados pela pessoa, com o código e a validade.",
     "entrada": schema._obj({})},
    {"nome": "por_na_lista", "titulo": "Pôr na lista", "grava": True, "apaga": False,
     "descricao": "Põe um produto na lista de compras (se já saiu antes, volta com as compras de antes). O preço vem na "
                  "próxima busca do EconomIA. Com as listas prontas ligadas, se não disser qual lista, entra na lista padrão: não pergunte qual. "
                  "Com um parecido na lista (Leite e Leite integral 1 L), nada entra: pergunte se é o mesmo e chame de novo com e_o_mesmo ou sao_dois. Servem também para o item que "
                  "a economia_lista diz que pode ser o mesmo que outro.",
     "entrada": schema._obj({"produto": schema.PRODUCT,
                      "quanto": {"type": "string", "description": "Quanto comprar, com a medida: «1,5 kg», «600 g», «2 dúzias». Em unidades inteiras, a quantidade."},
                      "recado": {"type": "string", "maxLength": 200, "description": "Um recado para quem vai comprar: «o da tampa azul», «bem maduro»."},
                      "a_partir": {"type": "string", "description": "Só entra na lista neste dia (AAAA-MM-DD) ou, todo ano, neste mês («dezembro»); vazio, entra já."},
                      "sem_pressa": {"type": "boolean", "description": "true: a casa quer comprar um dia, sem pressa; fica fora do total e do Roteiro."},
                      "quem_pediu": {"type": "string", "description": "O nome de quem pediu para pôr, se a pessoa disse."},
                      "oferta_da_loja": {"type": "string", "description": "Quando o produto é uma oferta de economia_ofertas: a loja dela. O item leva o preço e a loja."},
                      "e_o_mesmo": {"type": "string", "description": "O nome do item que já está na lista, quando a pessoa disse que é o mesmo: fica só ele."},
                      "sao_dois": {"type": "boolean", "description": "true quando a pessoa disse que são dois itens diferentes: entra como outro item."},
                      "lista": {"type": "string", "description": "O nome da lista pronta, como \"Compra semanal\" (opcional: sem dizer, vai para a lista padrão)."}},
                     ["produto"])},
    # O Pôr todos na lista dos cartões Para repor e Acabando no InventarIA do Agora
    {"nome": "por_acabando", "titulo": "Pôr na lista o que está acabando", "grava": True, "apaga": False,
     "descricao": "Põe na lista de compras, de uma vez, o que acabou ou acaba em até 7 dias (na véspera da compra, até a compra seguinte): o da Reposição, os consumíveis do "
                  "InventarIA e o que o ritmo das compras diz. A contagem da Reposição só recomeça na compra. O que já está na lista fica como está. Com as listas "
                  "prontas ligadas, se não disser qual lista, entra na lista padrão: não pergunte qual.",
     "entrada": schema._obj({"de": {"type": "string", "enum": ["tudo", "reposicao", "inventario"],
                             "description": "tudo (sem dizer), só a Reposição (reposicao) ou só os consumíveis do InventarIA (inventario)."},
                      "lista": {"type": "string", "description": "O nome da lista pronta (opcional: sem dizer, vai para a lista padrão)."}})},
    {"nome": "tirar_da_lista", "titulo": "Tirar da lista", "grava": True, "apaga": False,
     "descricao": "Tira um item da lista. Ele fica no histórico, com as compras, e volta com economia_por_na_lista.",
     "entrada": schema._obj({"produto": schema.DO_ITEM}, ["produto"])},
    {"nome": "no_mercado", "titulo": "Quem está no mercado", "grava": True, "apaga": False,
     "descricao": "Quem da casa está comprando agora, em que loja e o que já foi para o carrinho. Com loja, alguém chegou lá (\"cheguei no mercado\"): a casa é avisada, se a opção estiver ligada, "
                  "e acompanha pela tela. Com terminou, essa pessoa saiu. Não anota a compra: isso é economia_comprei.",
     "entrada": schema._obj({"loja": {"type": "string", "description": "Onde a pessoa chegou."}, "quem": {"type": "string", "description": "O nome de quem está lá."}, "terminou": {"type": "boolean"}})},
    {"nome": "compras", "titulo": "Compras já feitas", "grava": False, "apaga": False,
     "descricao": "As compras que a casa já fez. Com produto, as daquele item: o dia, quantos vieram, a loja e quanto custou cada um, quando foi dito. Sem produto, as "
                  "de cada dia e loja, com o total e os itens, a mais nova primeiro. Para \"quanto paguei da última vez?\", \"o que compramos em dezembro?\".",
     "entrada": schema._obj({"produto": {"type": "string", "description": "O item. Vazio: as compras da casa, por dia e loja."},
                             "desde": {"type": "string", "description": "Só as deste dia em diante, AAAA-MM-DD."}})},
    {"nome": "corrigir_compra", "titulo": "Corrigir uma compra", "grava": True, "apaga": False,
     "descricao": "Muda uma compra já anotada: o dia, a loja, o preço de cada um ou quantos vieram. O gasto do mês e a Reposição são refeitos. Sem data, a última compra do item.",
     "entrada": schema._obj({"produto": {"type": "string"}, "data": {"type": "string", "description": "O dia em que a compra está anotada, AAAA-MM-DD."},
                             "loja": {"type": "string", "description": "A loja em que está anotada, quando há duas no mesmo dia."},
                             "nova_data": {"type": "string", "description": "O dia certo, AAAA-MM-DD."}, "nova_loja": {"type": "string"},
                             "preco_cada": {"type": "number", "description": "O preço certo de cada um, em reais."},
                             "quantidade": {"type": "number", "description": "Quantos vieram."}}, ["produto"])},
    {"nome": "apagar_compra", "titulo": "Apagar uma compra", "grava": True, "apaga": True,
     "descricao": "Apaga uma compra anotada que não houve: sai do gasto, e a conta de quando o item acaba é refeita. Sem data, a última compra do item. Para a de hoje marcada por "
                  "engano, serve também o comprei com desfazer.",
     "entrada": schema._obj({"produto": {"type": "string"}, "data": {"type": "string", "description": "O dia da compra, AAAA-MM-DD."}, "loja": {"type": "string"}}, ["produto"])},
    {"nome": "repetir_compra", "titulo": "Repetir uma compra", "grava": True, "apaga": False,
     "descricao": "Põe na lista tudo o que veio na compra de um dia. O que já está na lista fica como está. Os dias estão em economia_compras.",
     "entrada": schema._obj({"data": {"type": "string", "description": "O dia da compra, AAAA-MM-DD."}, "loja": {"type": "string", "description": "Só a desta loja."},
                             "lista": {"type": "string", "description": "A lista pronta em que os itens entram."}}, ["data"])},
    {"nome": "comprei", "titulo": "Anotar compra", "grava": True, "apaga": False,
     "descricao": "Anota que um item da lista foi comprado (hoje, ou na data dada). As compras dizem de quanto em quanto "
                  "tempo o item acaba, e a de hoje marca o item como comprado nas listas prontas dele. O preço, o que a pessoa disse: "
                  "preco_pago é o total do item, e preco_cada, o de uma unidade. O histórico de preços guarda o de uma, e o gasto, o "
                  "total. Vários itens da mesma compra: o primeiro em produto e os outros em outros, com a loja e o total_pago.",
     "entrada": schema._obj({"produto": schema.DO_ITEM, "data": {"type": "string", "description": "AAAA-MM-DD; sem data, hoje."},
                      "dura_dias": {"type": "integer", "description": "Por quantos dias a pessoa vai ter o item antes de repor (1 a 3650), se ela disse: "
                                                                      "vira o A cada da Reposição e a duração do consumível no InventarIA."},
                      "preco_pago": {"type": "number", "exclusiveMinimum": 0,
                                     "description": "Quanto o item custou no total, com todas as unidades: o valor da linha da nota "
                                                    "(3 leites a R$ 5,00: 15). Se a pessoa disse o preço de um só, use preco_cada."},
                      "preco_cada": {"type": "number", "exclusiveMinimum": 0,
                                     "description": "O preço de uma unidade, quando foi esse que a pessoa disse (3 leites a R$ 5,00: 5); "
                                                    "no que é vendido por peso, o do quilo."},
                      "quantidade": {"type": "number", "exclusiveMinimum": 0, "maximum": 999,
                                     "description": "Para a conta do preço: quantas unidades vieram ou, no que é vendido por peso, quantos "
                                                    "quilos (0.532), se a pessoa disse ou está na nota. Sem ela, vale a quantidade do item na lista."},
                      "loja": {"type": "string", "description": "Onde foi comprado, se a pessoa disse ou está na nota."},
                      "outros": {"type": "array", "items": {"type": "string"}, "description": "Os outros itens da mesma compra, como estão na lista."},
                      "fora_da_lista": {"type": "boolean", "description": "true quando a pessoa levou algo que não estava na lista: a compra e o preço ficam guardados sem o item entrar nela."},
                      "desfazer": {"type": "boolean", "description": "true tira a compra de hoje de um item marcado por engano: ele volta a faltar, e a "
                                                                     "Reposição e o InventarIA voltam a contar de antes. O gasto anotado fica."},
                      "total_pago": {"type": "number", "exclusiveMinimum": 0, "description": "Quanto custou a compra toda, com outros."}}, ["produto"])},
    {"nome": "reposicao", "titulo": "Reposição", "grava": False, "apaga": False,
     "descricao": "O que a casa compra de tempos em tempos: cada item com o seu intervalo (a cada N dias, semanas ou meses) e "
                  "quando volta; primeiro os que estão na hora de repor. No fim, o que está acabando no InventarIA.",
     "entrada": schema._obj({})},
    {"nome": "repor", "titulo": "Pôr na reposição", "grava": True, "apaga": False,
     "descricao": "Põe um item na Reposição com o intervalo dado, ou muda o intervalo de um que já está lá (o tempo dele "
                  "continua contando de onde estava). Na hora, o item aparece no EconomIA para comprar.",
     "entrada": schema._obj({"item": schema.PRODUCT,
                      "a_cada": {"type": "integer", "minimum": 1, "maximum": 365, "description": "De quanto em quanto tempo."},
                      "unidade": {"type": "string", "enum": ["dias", "semanas", "meses"], "description": "A unidade do intervalo (padrão: dias)."},
                      "ultima_vez": {"type": "string", "description": "Quando foi comprado ou trocado pela última vez, AAAA-MM-DD (padrão: hoje). A próxima conta daí."},
                      "no_ritmo_da_casa": {"type": "boolean", "description": "true (o padrão num item novo): depois de três compras, o intervalo vira o tempo que ele dura de "
                                           "verdade. false para o que tem prazo certo, como filtro e remédio."},
                      "entra_sozinho": {"type": "boolean", "description": "true: no dia, o item entra na lista de compras sozinho."}},
                     ["item", "a_cada"])},
    # O − e o + da linha da Reposição
    {"nome": "repor_dias", "titulo": "Mais ou menos dias na reposição", "grava": True, "apaga": False,
     "descricao": "Aumenta ou diminui em dias o intervalo de um item da Reposição. O intervalo passa "
                  "a contar em dias (um de 1 mês vira os dias até a próxima vez, com os dados a mais ou a menos), nunca abaixo de 1 dia "
                  "nem acima de 365; o tempo continua contando de onde estava.",
     "entrada": schema._obj({"item": {"type": "string", "description": "O item, com o nome como está na Reposição (de economia_reposicao)."},
                      "dias": {"type": "integer", "minimum": -365, "maximum": 365, "description": "Quantos dias a mais (positivo) ou a menos (negativo)."}},
                     ["item", "dias"])},
    {"nome": "viagem", "titulo": "A casa viajou", "grava": True, "apaga": False,
     "descricao": "A casa vai ficar vazia: de de até ate, a Reposição e o ritmo das compras param de contar, e o Para repor espera a volta. voltamos true: voltaram antes, ou não vão mais. "
                  "Os Dias fora do CronologIA já fazem isso sozinhos.",
     "entrada": schema._obj({"de": {"type": "string", "description": "O dia da saída, AAAA-MM-DD (padrão: hoje)."}, "ate": {"type": "string", "description": "O dia da volta, AAAA-MM-DD."},
                             "voltamos": {"type": "boolean"}})},
    {"nome": "reposto", "titulo": "Reposto", "grava": True, "apaga": False,
     "descricao": "O Já tenho: há em casa um item da Reposição. Com por_mais_dias, ele dura mais esses dias e só volta a ser lembrado no dia "
                  "(uma semana, 7; um mês, 30); sem isso, está cheio, e a contagem recomeça de hoje. Para pôr na lista de compras, use economia_por_na_lista.",
     "entrada": schema._obj({"item": {"type": "string", "description": "O item, com o nome como está na Reposição (de economia_reposicao)."},
                             "por_mais_dias": {"type": "integer", "description": "Quantos dias dura, de 1 a 365 (opcional)."}}, ["item"])},
    # O Ler com IA da lista (foto de uma lista escrita, de um bilhete, de um print), pelo CorrerIA. `anexo` diz ao CorrerIA que esta ferramenta
    # recebe o arquivo (ele manda em `anexo`, fora dos argumentos). Nada entra na lista: a IA de lá propõe.
    {"nome": "ler_arquivo", "titulo": "Ler foto da lista", "grava": False, "apaga": False, "anexo": ["image/jpeg", "image/png", "image/webp"],
     "descricao": "Lê com a IA do EconomIA as fotos ou as imagens que a pessoa acabou de mandar na conversa, todas juntas (uma lista de compras "
                  "escrita à mão, um bilhete, um print de mensagem, a prateleira ou a despensa) e devolve os itens de compra que há nela, "
                  "dizendo os que já estão na lista. Não põe nada na lista: depois, use economia_por_na_lista com os que a pessoa "
                  "quiser. Com nota true, lê uma nota ou cupom de compra (a loja, o dia, o total e o preço de cada item). Só serve logo "
                  "depois de a pessoa mandar a foto.",
     "entrada": schema._obj({"dica": {"type": "string", "description": "O que a pessoa disse sobre a foto, se disse (ajuda a IA a ler)."},
                      "nota": {"type": "boolean", "description": "true quando a foto é uma nota ou cupom de compra: devolve a loja, o dia, o total "
                                                                 "e o preço de cada item, dizendo os que estão na lista."}})},
    {"nome": "mudar_item", "titulo": "Mudar item da lista", "grava": True, "apaga": False,
     "descricao": "Muda a quantidade de um item da lista (1 a 99), onde comprar (o setor: mercado, farmácia, pet shop ou feira, que fica sem preço; "
                  "automatico volta ao que o EconomIA escolhe), o nome dele, quanto com a medida, o recado, de quanto em quanto tempo ele volta, quando entra na lista, o sem pressa e o acabou e, com as listas prontas, passa o item para outra lista (sai das outras), "
                  "como na lista da tela (o Selecionar muda vários: chame uma vez para cada item).",
     "entrada": schema._obj({"produto": schema.DO_ITEM, "quantidade": {"type": "integer", "minimum": 1, "maximum": 99},
                      "quanto": {"type": "string", "description": "Quanto comprar, com a medida: «1,5 kg», «600 g», «2 dúzias». Em unidades inteiras, a quantidade."},
                      "recado": {"type": "string", "maxLength": 200, "description": "Um recado para quem vai comprar: «o da tampa azul», «bem maduro»."},
                      "a_partir": {"type": "string", "description": "Só entra na lista neste dia (AAAA-MM-DD) ou, todo ano, neste mês («dezembro»); vazio, entra já."},
                      "estragou": {"type": "boolean", "description": "true: da última vez estragou antes de acabar; na próxima, a sugestão é de um pacote menor. false tira a marca."},
                      "congela": {"type": "boolean", "description": "true: vai para o congelador, e o prazo do que estraga não vale."},
                      "sem_pressa": {"type": "boolean", "description": "true: a casa quer comprar um dia, sem pressa; fica fora do total e do Roteiro."},
                      "acabou": {"type": "boolean", "description": "true: o item que estava em casa acabou (ou o que esperava é para já), e volta para comprar."},
                      "nao_e": {"type": "string", "description": "O nome da loja onde a busca trouxe o produto errado para o item: ele sai da conta para sempre, e vale o próximo (o Não é este da tela)."},
                      "volta_a_contar": {"type": "string", "description": "O produto tirado pelo nao_e (ou a loja dele) que volta para a conta."},
                      "na_prateleira": dict(schema._obj({"loja": {"type": "string"}, "preco": {"type": "number", "minimum": 0, "description": "Quanto custa cada um na prateleira; 0 tira."}}, ["loja", "preco"]),
                                            description="O preço que a pessoa viu na loja, quando é outro. Vale 30 dias."),
                      "nao_tinha": {"type": "string", "description": "A loja em que o item faltou hoje: ele passa para a próxima."},
                      "faixa": schema._obj({"loja": {"type": "string"}, "unidades": {"type": "integer", "minimum": 2, "maximum": 99, "description": "A partir de quantas."},
                                            "preco": {"type": "number", "minimum": 0, "description": "Quanto sai cada uma; 0 tira."}}, ["loja", "unidades", "preco"]),
                      "setor": {"type": "string", "enum": ["mercado", "farmacia", "petshop", "feira", "automatico"]},
                      "lista": {"type": "string", "description": "O nome da lista pronta para onde o item vai (só com as listas ligadas)."},
                      "novo_nome": {"type": "string", "description": "Corrige o nome do item, com a marca ou o tamanho; as compras continuam com ele."},
                      "volta_a_cada": {"type": "integer", "minimum": 0, "maximum": 365, "description": "De quanto em quanto tempo o item volta (a Reposição dele); 0 tira."},
                      "unidade": {"type": "string", "enum": ["dias", "semanas", "meses"], "description": "A unidade do volta_a_cada (padrão: dias)."}}, ["produto"])},
    {"nome": "nova_lista", "titulo": "Nova lista pronta", "grava": True, "apaga": False,
     "descricao": "Cria uma lista pronta (como Compra semanal ou Churrasco), com as listas prontas ligadas. Para pôr um item nela, "
                  "use economia_por_na_lista com lista.",
     "entrada": schema._obj({"nome": {"type": "string"},
                      "padrao": {"type": "boolean", "description": "true para definir esta nova lista como a lista padrão."}}, ["nome"])},
    {"nome": "guardar_cupom", "titulo": "Guardar cupom", "grava": True, "apaga": False,
     "descricao": "Guarda um cupom ou um desconto que a pessoa recebeu (de uma das lojas acompanhadas), com o código e a validade, como o Novo cupom da tela. O que dá para calcular entra na conta do mais barato e do Roteiro.",
     "entrada": schema._obj({"loja": {"type": "string", "description": "O nome da loja (uma das acompanhadas)."}, "categoria": schema.STORE_CAT,
                      "beneficio": {"type": "string", "description": "O desconto, como 20% em protetor solar."},
                      "codigo": {"type": "string"}, "condicao": {"type": "string"},
                      "valido_ate": {"type": "string", "description": "AAAA-MM-DD."}, "produto": {"type": "string", "description": "Para qual produto vale; sem ele, a compra toda."},
                      "uma_vez": {"type": "boolean", "description": "false: vale mais de uma vez (padrão: uma vez só)."}}, ["loja", "beneficio"])},
    # As lojas de Mais › Lojas e o Buscar da tela
    {"nome": "lojas", "titulo": "Lojas", "grava": False, "apaga": False,
     "descricao": "As lojas da última busca, por tipo: as que a casa acompanha (com a distância, se está aberta agora, o telefone e desde quando não respondem, se for o "
                  "caso: os preços delas são os de antes) e as inativas.",
     "entrada": schema._obj({"categoria": {"type": "string", "enum": list(schema.CORRERIA_CATS), "description": "O tipo de loja."}})},
    {"nome": "mudar_loja", "titulo": "Acompanhar ou deixar uma loja", "grava": True, "apaga": False,
     "descricao": "Deixa de acompanhar uma loja (as ofertas e os preços dela saem) ou volta a acompanhar uma inativa, como em "
                  "Mais › Lojas; ou diz o que a casa não compra nela (nao_compro), a ordem dos corredores dela (corredores), o telefone e o horário dela, ou os vales que passam ali. O nome é o de economia_lojas.",
     "entrada": schema._obj({"loja": {"type": "string", "description": "O nome da loja ou parte dele."}, "categoria": schema.STORE_CAT, "acompanhar": {"type": "boolean"},
                      "nao_compro": {"type": "array", "maxItems": 20, "items": {"type": "string"}, "description": "O que a casa não compra nesta loja: carne, hortifrúti, padaria, remédio ou um produto. Toma o lugar da lista de antes; vazia, tudo vale ali."},
                      "corredores": {"type": "array", "maxItems": 20, "items": {"type": "string", "enum": list(aisles.AISLE_NAMES.values())},
                                     "description": "A ordem dos corredores nesta loja, do primeiro ao último; os que faltarem vão para o fim. Vazia, a ordem de sempre."},
                      "aceita_vale": {"type": "array", "maxItems": 10, "items": {"type": "string"}, "description": "Os vales da casa que passam nesta loja, pelo nome. Toma o lugar da lista de antes; vazia, nenhum passa. Quem sabe é a pessoa: não suponha."},
                      "telefone": {"type": "string", "description": "O telefone da loja, com o DDD; vazio, volta o do mapa."}, "whatsapp": {"type": "string", "description": "O WhatsApp dela, se for outro número."},
                      "horario_semana": {"type": "string", "description": "De segunda a sexta: «8h às 20h», «8h às 12h e 13h30 às 18h», «fechada» ou «24 horas»; vazio, volta o do mapa."},
                      "horario_sabado": {"type": "string"}, "horario_domingo": {"type": "string"}, "horario_feriado": {"type": "string"}}, ["loja"])},
    {"nome": "buscar_agora", "titulo": "Buscar preços agora", "grava": True, "apaga": False,
     "descricao": "Começa a busca de ofertas e de preços da lista, como o Buscar da tela; leva alguns minutos e roda sozinha. Com "
                  "itens (até 8, da lista), busca só esses. O resultado vem depois em economia_lista e economia_preco.",
     "entrada": schema._obj({"itens": {"type": "array", "items": {"type": "string"}, "maxItems": 8, "description": "Só estes itens da lista (opcional)."},
                      "tipos": {"type": "array", "items": {"type": "string", "enum": ["farmacias", "mercados", "petshops", "online"]}, "description": "Só estes tipos de loja, quando alguns não responderam na última busca."}})},
    # O que o manual (o DOCS.md) diz, sem IA
    {"nome": "como_usar", "titulo": "Como usar o EconomIA", "grava": False, "apaga": False, "descricao": schema.MANUAL.description(),
     "entrada": schema._obj({"pergunta": {"type": "string", "description": "O que a pessoa quer fazer, nas palavras dela."}}, ["pergunta"])},
    {"nome": "opcoes", "titulo": "Opções do EconomIA", "grava": False, "apaga": False,
     "descricao": "As opções de agora do EconomIA: se a casa tem CEP (o número não sai do EconomIA), o raio, os tipos de loja (mercados, farmácias, pet shops, online), a casa "
                  "(adultos, crianças, bebês, pets), as palavras que nunca aparecem, os clubes, as listas prontas, a Reposição pelos "
                  "outros módulos, o backup sozinho e os sensores. Mude com economia_mudar_opcoes.",
     "entrada": schema._obj({})},
    {"nome": "mudar_opcoes", "titulo": "Mudar opções", "grava": True, "apaga": False,
     "descricao": "Muda opções (só o que for mandado): cep, raio_km (1 a 100), tipos (as categorias de loja), a casa (adultos, criancas, "
                  "bebes, cachorros, gatos), listas_prontas, itens_sem_preco, encartes, lojas_diretas, folhetos (todos os encartes: os dos sites de folhetos e os que as lojas postam no "
                  "Instagram; desligada, para os dois, e não há como parar só o Instagram: diga isso antes), remedios_do_cronologia e "
                  "consumiveis_do_inventario (a Reposição, e as compras que esses módulos pedem), reposicao_entra_sozinha (o que vence na Reposição entra na lista sozinho), hora_de_sair_do_cronologia (o trânsito até os compromissos, com a chave do TomTom ou do Google Places), receitas_do_memoria (os ingredientes de uma folha "
                  "do MemorIA vão para a lista), limite_do_mercado (o Roteiro diz se a compra cabe no Limite por mês do GerencIA), compra_vira_gasto (o que se respondeu no Quanto pagou? entra no GerencIA como gasto, na categoria da loja, e segue as correções), ja_tem_em_casa (a lista diz o que a casa já tem, pelo InventarIA), alergias_da_familia (a lista avisa o que alguém não pode comer, pelo CronologIA), remedio_mais_barato (a lista diz os genéricos do remédio e o preço máximo por lei, pela tabela da Anvisa), icms_do_remedio (o ICMS do remédio no estado da casa, em %, no lugar do da tabela; vazio, o da tabela), foto_do_que_compram (a lista e o Comprar agora mostram a foto e o preço da última compra), backup_sozinho (um backup por semana na pasta "
                  "share) e sensores; combustiveis: os que aparecem na tela "
                  "Combustíveis e no economia_combustivel; postos: liga ou desliga os Postos de combustível (os postos ficam a até raio_km de casa); "
                  "etanol_compensa_ate_pct: até quantos % do preço da gasolina o etanol compensa no carro da casa (os km por litro no etanol divididos pelos da gasolina; com os abastecimentos anotados, vale o que eles dizem); "
                  "carros: o nome de cada carro da casa, para o abastecimento dizer qual (vazio: um só); "
                  "buscar_preco_a_cada_dias (o preço dos postos), encontrar_lojas_a_cada_dias e beneficios_a_cada_dias: de quantos em quantos "
                  "dias o EconomIA faz sozinho, de 1 a 365, ou 0 (nunca); avisar_lojas_novas e avisar_beneficios_novos, o aviso no celular de "
                  "quem foi escolhido na tela; mercados_que_entregam: liga ou desliga os mercados da região que entregam no CEP, e "
                  "distancia_entrega_km, até onde procurar por eles (mais que raio_km); avisar_item_que_baixou, o aviso no celular "
                  "(para quem foi escolhido na tela), depois da busca, dos itens da lista abaixo da média de preço. Mudar o CEP ou os "
                  "tipos pede uma busca nova (economia_buscar_agora). paginas_por_folheto, folhetos_por_busca (de quantas lojas a IA lê um folheto novo) e "
                  "encartes_por_busca: 0 é sem limite; mais páginas gastam mais pedidos à IA.",
     "entrada": schema._obj({"cep": {"type": "string"}, "raio_km": {"type": "number", "minimum": 1, "maximum": money.RADIUS_MAX},
                      "tipos": {"type": "array", "items": {"type": "string", "enum": ["mercados", "farmacias", "petshops", "online"]}},
                      **{k: {"type": "integer", "minimum": 0, "maximum": 20} for k in ("adultos", "criancas", "bebes", "cachorros", "gatos")},
                      "leitura_da_ia": {"type": "string", "enum": ["nada", "pouco", "normal", "tudo"], "description": "Quanto a IA lê em cada busca: folhetos, encartes e o que ficou sem preço."},
                      **{k: {"type": "boolean"} for k in ("listas_prontas", "manter_lojas_em_dia", "itens_sem_preco", "encartes", "lojas_diretas", "folhetos", "remedios_do_cronologia",
                                                          "consumiveis_do_inventario", "reposicao_entra_sozinha", "receitas_do_memoria", "limite_do_mercado", "compra_vira_gasto", "ja_tem_em_casa", "alergias_da_familia", "remedio_mais_barato", "foto_do_que_compram", "hora_de_sair_do_cronologia", "backup_sozinho", "sensores")},
                      **{k: {"type": "integer", "minimum": 0, "maximum": money.COUNT_LIMIT} for k in ("paginas_por_folheto", "folhetos_por_busca", "encartes_por_busca")}, **house_numbers.tool_fields(NUMBERS),
                      "combustiveis": {"type": "array", "items": {"type": "string"}}, "carros": {"type": "array", "items": {"type": "string"}},
                      "postos": {"type": "boolean"}, "buscar_preco_a_cada_dias": {"type": "integer", "minimum": 0, "maximum": money.EVERY_LIMIT},
                      "etanol_compensa_ate_pct": {"type": "integer", "minimum": ethanol.ETHANOL_RANGE[0], "maximum": ethanol.ETHANOL_RANGE[1]},
                      "buscar_precos_a_cada_dias": {"type": "integer", "minimum": 0, "maximum": money.EVERY_LIMIT},
                      "encontrar_lojas_a_cada_dias": {"type": "integer", "minimum": 0, "maximum": money.EVERY_LIMIT},
                      "beneficios_a_cada_dias": {"type": "integer", "minimum": 0, "maximum": money.EVERY_LIMIT},
                      "avisar_lojas_novas": {"type": "boolean"}, "avisar_beneficios_novos": {"type": "boolean"},
                      "mercados_que_entregam": {"type": "boolean"}, "distancia_entrega_km": {"type": "number", "minimum": 1, "maximum": region.DELIVERY_MAX},
                      "dias_de_mercado": {"type": "array", "items": {"type": "string"}, "description": "Os dias da semana em que a casa vai ao mercado, como sábado."},
                      "dias_de_feira": {"type": "array", "items": {"type": "string"}, "description": "Os dias da feira: nela, o que se compra na feira sobe para o alto da lista."},
                      "quanto_dura": {"type": "object", "description": "Quantos dias dura em casa o que estraga, por tipo (os tipos e os dias de agora estão em economia_opcoes): {\"Iogurte\": 10}; 0 volta ao de início. A embalagem maior só é sugerida se acabar antes."},
                      "racao_dos_cachorros": {"type": "array", "items": {"type": "string"}, "description": "De cada cachorro, o porte (mini, pequeno, medio, grande ou gigante) ou os gramas de ração seca por dia, como \"300\". Serve para dizer quanto dura o saco."},
                      "quem_so_pede": {"type": "array", "items": {"type": "string"}, "description": "Os nomes de quem só pede: o que põem na lista espera o sim de outra pessoa."},
                      "avisar_quem_esta_no_mercado": {"type": "boolean"}, "avisar_item_que_baixou": {"type": "boolean"}, "avisar_quando_baixar_pct": {"type": "integer", "minimum": 1, "maximum": 90, "description": "Quanto abaixo da média o item precisa estar."}, "icms_do_remedio": {"type": "string", "description": "Como «20,5». Vazio: o da tabela."}})},
    {"nome": "esconder_oferta", "titulo": "Esconder uma oferta", "grava": True, "apaga": False,
     "descricao": "Esconde uma oferta (o Esconder da tela: vai para Escondidas) pelo produto e, se houver mais de uma, a loja; com "
                  "mostrar true, ela volta.",
     "entrada": schema._obj({"produto": {"type": "string"}, "loja": {"type": "string"}, "mostrar": {"type": "boolean"}}, ["produto"])},
    {"nome": "nunca_mostrar", "titulo": "Nunca mostrar uma palavra", "grava": True, "apaga": False,
     "descricao": "Nenhuma oferta com esta palavra aparece mais (o Nunca mostrar da tela, como «cerveja» ou «refrigerante»); com "
                  "tirar true, volta a aparecer. Sem palavra, lista as de agora.",
     "entrada": schema._obj({"palavra": {"type": "string"}, "tirar": {"type": "boolean"}})},
    {"nome": "nao_pode_comer", "titulo": "O que cada um não pode comer", "grava": True, "apaga": False,
     "descricao": "O que cada pessoa da casa não pode comer e o que ela evita. Sem pessoa, diz o que está marcado. Com ela, guarda: a lista de compras e as ofertas passam a "
                  "avisar. As alergias que vêm do CronologIA se mudam lá. Não é conselho de saúde.",
     "entrada": schema._obj({"pessoa": {"type": "string", "description": "O nome, ou «A casa toda»: o que ninguém come some das ofertas."},
                      "nao_pode": {"type": "array", "items": {"type": "string", "enum": list(food_rules.known_ids())}, "description": "O que não pode; fica no lugar do que estava marcado. mar: frutos do mar; "
                                   "vegetariano: carne e peixe."},
                      "evita": {"type": "array", "items": {"type": "string", "enum": list(food_rules.known_ids())}, "description": "O que só evita. Açúcar, sal e gordura, pela tabela da embalagem, nos itens com código."},
                      "outras": {"type": "array", "items": {"type": "string"}, "description": "Outras coisas que não pode, em palavras, como kiwi."},
                      "apagar": {"type": "boolean", "description": "true: tira a pessoa daqui."}})},
    {"nome": "clube", "titulo": "Preço de clube", "grava": True, "apaga": False,
     "descricao": "Diz se a casa é do clube de uma loja (o preço de clube conta no mais barato): ligado true ou false.",
     "entrada": schema._obj({"loja": {"type": "string"}, "categoria": schema.STORE_CAT, "ligado": {"type": "boolean"}}, ["loja", "ligado"])},
    {"nome": "desconto_loja", "titulo": "Desconto fixo de uma loja", "grava": True, "apaga": False,
     "descricao": "O desconto fixo de uma loja (Mais › Lojas › Desconto): o cartão da loja ou um cashback que vale sempre, em % "
                  "(de 0,5 a 50), e como se ganha (como). Com produto, o desconto é só de um item da lista (o do laboratório, o de quem assina), em % ou em reais (valor), numa loja "
                  "ou, sem loja, em todas. O preço com o desconto conta no mais barato e no roteiro. tirar true tira.",
     "entrada": schema._obj({"loja": {"type": "string"}, "categoria": schema.STORE_CAT, "produto": {"type": "string", "description": "O item da lista, quando o desconto é só dele."},
                      "pct": {"type": "number", "minimum": 0.5, "maximum": 95}, "valor": {"type": "number", "minimum": 0.01, "description": "Com produto: os reais a menos em cada unidade."},
                      "como": {"type": "string", "description": "Como se ganha: «Cartão da loja», «Cashback do app»."},
                      "tirar": {"type": "boolean"}})},
    {"nome": "escolher_loja", "titulo": "Escolher a loja de um item", "grava": True, "apaga": False,
     "descricao": "Fixa a loja onde comprar um item da lista (o Escolher da tela: vale essa loja, e não o mais barato); com "
                  "automatico true, volta ao mais barato.",
     "entrada": schema._obj({"produto": schema.PRODUCT, "loja": {"type": "string"}, "categoria": schema.STORE_CAT, "automatico": {"type": "boolean"}}, ["produto"])},
    {"nome": "apagar_cupom", "titulo": "Apagar um cupom guardado", "grava": True, "apaga": True,
     "descricao": "Apaga um cupom que a casa guardou (pelo benefício ou pelo código e, se houver mais de um, a loja) ou, com usado true, diz que ele já foi usado: sai da conta dos preços.",
     "entrada": schema._obj({"cupom": {"type": "string", "description": "O benefício ou o código."}, "loja": {"type": "string"}, "usado": {"type": "boolean"}}, ["cupom"])},
    {"nome": "tirar_da_reposicao", "titulo": "Tirar da Reposição", "grava": True, "apaga": True,
     "descricao": "Tira um item da Reposição (Mais › Reposição): não volta mais para a lista sozinho.",
     "entrada": schema._obj({"item": {"type": "string"}}, ["item"])},
    {"nome": "editar_lista", "titulo": "Mudar ou apagar uma lista pronta", "grava": True, "apaga": True,
     "descricao": "Numa lista pronta: muda o nome (novo_nome), recomeça (recomecar true: tudo desmarcado para a próxima compra) ou "
                  "apaga (apagar true: os itens ficam, só saem dela).",
     "entrada": schema._obj({"lista": {"type": "string"}, "novo_nome": {"type": "string"}, "recomecar": {"type": "boolean"}, "apagar": {"type": "boolean"}}, ["lista"])},
    {"nome": "fazer_backup", "titulo": "Fazer backup", "grava": True, "apaga": False,
     "descricao": "Salva um backup do EconomIA (a configuração e o resultado da busca) na pasta share do Home Assistant (o Backup de "
                  "Mais › Configurações › Dados). Restaurar, importar e começar do zero, só pela tela.",
     "entrada": schema._obj({})},
    # A nota da loja da internet, como o toque na loja no Comparar preço
    {"nome": "reclame_aqui", "titulo": "Nota da loja no Reclame Aqui", "grava": False, "apaga": False,
     "descricao": "A nota de uma loja da internet no Reclame Aqui: a reputação, com o nome que o Reclame Aqui dá, a nota "
                  "de 0 a 10, quanto a loja resolve, quantas reclamações tem e o link da página. Mande o nome da loja como o "
                  "economia_preco ou o economia_ofertas mostra; o site ajuda a não confundir com outra de nome parecido. Guardada 30 "
                  "dias. Para \"essa loja é confiável?\", \"dá para comprar lá?\".",
     "entrada": schema._obj({"loja": {"type": "string", "description": "O nome da loja, como \"Magalu\"."},
                      "site": {"type": "string", "description": "O endereço do site da loja, quando a pessoa diz."}}, ["loja"])},
    # Desde quando o site existe, como na janela da loja
    {"nome": "site_da_loja", "titulo": "Desde quando o site da loja existe", "grava": False, "apaga": False,
     "descricao": "O dia em que o site de uma loja da internet foi criado e se ele é novo (menos de 6 meses pede cuidado: loja falsa costuma "
                  "ter site novo). Mande o nome da loja como o economia_preco ou o economia_ofertas mostra, ou o site. Só para sites .br, "
                  ".com e .net. Para \"essa loja é confiável?\", \"esse site é golpe?\".",
     "entrada": schema._obj({"loja": {"type": "string", "description": "O nome da loja, como \"Magalu\"."},
                      "site": {"type": "string", "description": "O endereço do site, quando a pessoa diz."}})},
]

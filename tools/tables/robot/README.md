# <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/search-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;O robô das tabelas

As tabelas que mudam por fora ficam em `tables/`, neste repositório, e cada casa baixa uma cópia por dia. O robô lê os preços das
IAs todo dia e as outras páginas toda quarta. À mão, em **Actions › CorrerIA - Tables › Run workflow**, lê tudo.

**Toda tabela tem quem a confira, e todo problema vira uma issue**, com o dono como responsável:

| O que aconteceu | O que o robô faz |
|---|---|
| não entendeu a página, ou a tabela nova não passou na conferência | uma issue na hora; continua valendo a de antes |
| a página vigiada mudou | uma issue na hora, com o que mudou e o passo a passo: onde olhar, o que trocar, como testar e quando fechar |
| saiu uma versão nova da API de um serviço (`robot/api_versions.py`) | uma issue por versão, com o passo a passo: o que ler, como testar, onde trocar e quando fechar; nada é trocado sozinho |
| a página não respondeu | anota em `tables/pending.json` e tenta todo dia; com 7 dias, a rodada fica vermelha e abre uma issue por site, que se fecha sozinha quando ele volta |
| a tabela não tem página que um robô leia (`BY_HAND`, no `robot/update.py`) | uma issue quando o `updated` passa de 1 ano (o preço do WhatsApp, a cada trimestre) |
| um site passou a recusar robôs no `robots.txt` | para de ler na hora, vale a tabela de antes, e a issue sai como a de quem não respondeu. As APIs feitas para programas (`FOR_PROGRAMS`, no `robot/fetch.py`) ficam de fora |
| apareceu um streaming, uma loja, uma rede de rua ou um modelo de IA que não está nas tabelas (`robot/newcomers.py`) | uma issue por assunto, com a linha pronta; o que já foi contado fica em `tables/seen.json` e não volta |
| o próprio robô quebrou | uma issue com o link da rodada, que se fecha sozinha na primeira que der certo |

Um site fora do ar gasta no máximo uns 2 minutos e meio: depois disso, cada página dele tem uma tentativa curta, e as dos outros sites seguem. Uma tabela nova sem
nenhum desses caminhos não passa no teste do repositório CorrerIA, e o robô também abre uma issue.

| Tabela | O que o robô faz |
|---|---|
| `ai-prices.json` | lê as páginas de preço da Anthropic, do Google e da OpenAI, confere e faz o commit sozinho, todo dia |
| `ai-models.json` | lê as páginas de descontinuação do Google, da Anthropic e da OpenAI, confere e faz o commit sozinho, todo dia: quando cada modelo sai do ar e o que usar no lugar |
| `airports.json` | na quarta, a cidade de cada aeroporto com voo comercial, da lista aberta do OurAirports |
| `google-limits.json` | na quarta, o que o Google Maps, o Vision, o YouTube, o TomTom e a OMDb dão de graça: lê, confere e faz o commit sozinho |
| `scam-signs.json` | na quarta, os sites oficiais das marcas e os encurtadores de link do «É golpe?»: o que duas fontes confirmam entra sozinho; o resto vira issue |
| `amazon-app.json` | na quarta, o código e as versões do aplicativo da Alexa, dos projetos abertos aioamazondevices e ha-kindle-reading: a versão nova entra sozinha |
| `store-codes.json` | na quarta, os códigos dos programas das lojas de jogos, dos projetos abertos (legendary, heroic-gogdl, nile, Lutris, psn-api, psnawp e outros): entra o que dois projetos dizem igual |
| `browser.json` | na quarta, a versão estável do Chrome, da lista oficial do Google |
| `phone-codes.json` | na quarta, o código de telefone de cada país e os DDDs do Brasil, da lista aberta do libphonenumber, do Google |
| `windows-zones.json` | na quarta, o nome que o Windows e o Outlook dão a cada fuso, da lista aberta do CLDR |
| `weather-codes.json` | na quarta, o que quer dizer cada código de tempo do WeatherAPI.com, da lista dele |
| `starting-rates.json` | na quarta, o CDI, a Selic, o IPCA e a TR de partida, do Banco Central |
| `holidays.json` | na quarta, compara os feriados deste ano e dos dois que vêm com os da BrasilAPI, lidos no projeto aberto dela (o `robots.txt` proíbe a API), e abre uma issue quando uma data não bate |
| `receipt-portals.json` | na quarta, onde cada estado mostra a nota do consumidor pela chave, da lista do ENCAT: o endereço que mudou entra sozinho, se é do governo do próprio estado; vigia também a lista do QR Code, que diz antes quem vai mudar |
| `openrouter-limits.json` | na quarta, os limites grátis do OpenRouter, da página dele, e se o modelo automático continua na lista |
| `google-photos.json` | na quarta, compara os dois códigos com que o CorrerIA lê um álbum do Google Fotos com os do projeto aberto de onde vieram, e confere se ele ainda lê do mesmo jeito. O que mudou vira uma issue: o Google não documenta nada disso |
| `banks.json` | na quarta, vê se cada banco continua nos dados abertos do Banco Central: o que sumiu vira issue |
| `flyer-sites.json` | na quarta, abre em cada site de folhetos a página de uma loja de exemplo e a de um folheto dela, se o `robots.txt` deixa. Abre uma issue quando o site proíbe, some, muda de forma ou passa as imagens para outro endereço |
| `receipt-portals.json`, `banks.json`, `stores.json`, `subscriptions.json` | na quarta, abre cada endereço: os que morreram viram uma issue só, com a lista. Nenhum é trocado sozinho |
| `mail-servers.json` | na quarta, compara cada provedor de e-mail com a lista aberta do Thunderbird e pergunta ao servidor dele, sem entrar em conta nenhuma, se ainda aceita senha. O que mudou vira uma issue por provedor |
| `api-versions.json` | na quarta, vê se cada serviço de fora tem uma versão nova da API, se a página dele marca o fim da nossa ou se ela já indica outra API. Lê o catálogo e as descrições do Google e, dos outros, a documentação ou a descrição pública (o `PAGES`, no `api_versions.py`). Abre uma issue por versão; nada é trocado sozinho |
| `payment-codes.json` | na quarta, acha no Portal da NF-e a tabela mais nova dos meios de pagamento e a das bandeiras de cartão, e abre uma issue quando um código entra, sai ou muda de nome |
| `disaster-names.json` | na quarta, lê a lista de alertas da Defesa Civil inteira e abre uma issue com o desastre que a tabela não reconhece |
| `weather-regions.json` | na quarta, lê os avisos de tempestade do INMET e abre uma issue com a região que a tabela não conhece |
| `appliance-states.json` | na quarta, lê os textos das integrações de lavadoras, secadoras, lava-louças e fornos no Home Assistant, na versão que ainda vai sair, e abre uma issue por integração com um estado que a tabela não conhece. As integrações lidas estão em `fontes` |
| `product-codes.json` | na quarta, confere na lista oficial do NCM, do Portal Único Siscomex, se cada código fiscal continua lá com o mesmo nome. Abre uma issue com o que saiu, o que mudou de nome e as posições novas. A lista da BrasilAPI não serve: com o Siscomex fora do ar, ela responde uma de 2022 sem avisar |
| `popular-pharmacy.json` | acha o PDF mais novo do Ministério da Saúde, lê, confere e faz o commit sozinho |
| `vaccines.json`, `investment-tax.json`, `income-tax.json`, `medicine-icms.json`, `domestic-worker.json`, `allergens.json`, `consumer-law.json`, `health-plan.json`, `card-iof.json`, `savings-rule.json`, `age-ratings.json`, `speech-privacy.json`, `known-networks.json`, `push-services.json`, `giveaway-stores.json` | só vigia: quando a página oficial muda, abre uma issue com o que mudou e onde olhar, uma por mudança |
| `produce-season.json`, `food-storage.json`, `dog-food.json`, `bank-notices.json`, `parcel-phrases.json`, `home-limits.json`, `service-addresses.json`, `peak-hours.json`, `suggested-names.json`, `streamings.json`, `video-sites.json`, `ai-errors.json`, `calendar-services.json` | nada: nenhuma página traz isso de um jeito que o robô leia (a ANEEL só mostra as horas num painel; o robô avisa se ele muda de endereço). Com mais de 1 ano sem conferência, abre uma issue. Corrige-se à mão; as frases dos bancos, com um exemplo novo em `exemplos` |
| `starting-models.json` | nada: a nota de cada modelo não tem uma fonte que o robô possa ler. No começo de cada trimestre, abre uma issue para uma pessoa conferir. O CorrerIA já escolhe sozinho o mais novo da mesma linha |
| `service-limits.json` | vigia as páginas do Gemini Notebook, do Telegram, do Open Food Facts, do Brave (as buscas por segundo), do Home Assistant (o tamanho dos atributos de um sensor), do Tavily (os sites de uma pesquisa; os créditos ele diz na própria resposta, e a página diz se ela muda de forma) e da OpenAI (os sites de uma pesquisa). A da Meta e a do Mercado Livre não deixam um robô ler, e a Amazon e a Microsoft não publicam o da Alexa e o do Xbox: no começo de cada trimestre, abre uma issue para uma pessoa conferir |
| `service-errors.json` | vigia os códigos da Microsoft e do Google. A página da Meta não deixa um robô ler, e as da Shopee e do AliExpress só abrem com a conta de afiliado: no começo de cada trimestre, abre uma issue para uma pessoa conferir |
| `whatsapp-price.json` | nada: a Meta não deixa um robô ler as páginas dela. O preço só muda no primeiro dia de um trimestre, e é aí que abre uma issue para uma pessoa conferir |

**As taxas do Tesouro Direto** não são tabela: o GerencIA baixa o arquivo dos dados abertos do Tesouro Transparente, no endereço que a ficha do conjunto diz. Na quarta, o robô confere que o arquivo
está lá, com as colunas que o módulo lê e com menos de 10 dias. O site do Tesouro Direto pede verificação de robô: o endereço dele, em `service-addresses.json`, só uma pessoa confere.

**As falhas graves do Home Assistant** saem de duas listas oficiais, que o CorrerIA lê na casa, com os endereços da `service-addresses.json`. Na quarta, o robô confere os campos
das duas e abre uma issue quando aparece um nome que ele não conhece ou uma correção sem a versão escrita: as duas coisas fariam o aviso ficar mudo.

**De onde sai cada versão de API** (`robot/api_versions.py`): a página da empresa, quando ela deixa um robô ler. O IBGE confere se quem abre a documentação é um robô, e por isso o robô pergunta à própria API
aberta se a versão seguinte já responde. A Steam proíbe no `robots.txt`, e a Sony, a Ubisoft e a Amazon não documentam o caminho: a versão sai dos projetos abertos que usam o mesmo. A da Meta e a dos alarmes da Alexa, só uma
pessoa vê, a cada trimestre (`BY_HAND`). A do Gemini é a de teste (`v1beta`): a `v1` não tem o que os módulos usam, e não conta como nova. Três versões vão dentro do endereço, na `service-addresses.json`: o dólar do Banco
Central e as duas da Tabela FIPE. Um serviço novo entra na `api-versions.json`, no `SHAPES` do `shared/python/api_versions.py` e no `PAGES`; o teste cobra os três. Cada serviço é tentado à parte: no dia seguinte, só volta o que
não respondeu.

**As versões do MCP** não têm tabela: uma versão nova pede código novo. Na quarta, o robô compara as que o CorrerIA fala, no repositório dele, com a da especificação e a da extensão
das telas, e abre uma issue por versão nova, com o endereço do que mudou. Rascunho e candidata a lançamento não contam.

**A cota dos fundos** também não é tabela: o GerencIA acha os arquivos na lista das pastas da CVM e as colunas no cabeçalho. Na quarta, o robô confere as duas pastas e os nomes das colunas, com
10 segundos entre um pedido e outro, como o `robots.txt` dela pede. A `/api/` dela não aceita robô: não use.

**Os preços da luz** também não são tabela: o GerencIA acha o arquivo na ficha de cada conjunto da ANEEL e as colunas pelo sentido do nome. Na quarta, o `robot/energy_rates.py` confere as
colunas, os quatro preços de uma distribuidora e a bandeira do mês, e abre uma issue por distribuidora que a `peak-hours.json` não conhece. A `/api/` da ANEEL não aceita robô: ele lê a página
do conjunto e um pedaço do arquivo, com 10 segundos entre um pedido e outro.

**Os sinais de que um site barrou** (`robot-walls.json`): só a Cloudflare escreve os dela numa página, que o robô vigia. Os dos outros uma pessoa confere uma vez por ano. Uma palavra nova
entra só se nenhuma página comum a tem.

**A planilha de preços da Anvisa**, que o EconomIA baixa sozinho, não é tabela: na quarta, o robô acha o link dela na página e confere se as colunas que o módulo lê pelo nome continuam lá.

**Os links que uma pessoa abre**, nas telas e no manual, estão no `page-links.json`, ao lado do robô. Ninguém escreve nele: o `tools/tables/deliver.py`, no repositório CorrerIA, tira a lista do código e dos textos a cada entrega. Uma vez por mês, na quarta, o robô abre cada um, com a calma do `links.py`, junto com as páginas da `service-addresses.json` que a tela só abre. Uma issue só, com os que caíram ou mandam para outro site e em que arquivo cada um está. Os que não deixam um robô entrar (o Google Cloud, a Meta, a OpenRouter) vão noutra issue, a cada 6 meses, para uma pessoa abrir.

**Os programas do Programar** (Claude Code, Antigravity e Codex) também não têm tabela. Na quarta, o `robot/coding_programs.py` confere nas fontes oficiais de cada um, na versão de agora, se as
opções e os campos que o ajudante usa continuam lá, e se o Claude Code ganhou uma ferramenta: o ajudante recusa a que não conhece, até alguém dizer o que fazer com ela.

**As fontes abertas que um módulo lê direto** também não são tabela: os avisos do INMET, o IBGE, os combustíveis da ANP, a Tabela FIPE (as duas fontes), o CEP, os livros, os bancos, os índices e o câmbio do Banco Central, os jogos grátis, a foto da
NASA, a previsão, a qualidade do ar e o registro dos sites. O endereço de cada uma está na `service-addresses.json`. Na quarta, o `robot/open_sources.py` faz o mesmo pedido do módulo, com um exemplo, e confere que a resposta ainda traz o que ele procura. A que muda de
forma ou some abre uma issue, com quem lê e o começo da resposta. Módulo novo que lê uma fonte sem tabela: ponha uma linha na lista `OPEN`. **Os serviços do MCP Brasil**
estão na mesma lista: o endereço novo de um deles entra no `extras/mcp-brasil/outbound.py`, e só uma imagem nova leva a mudança às casas.

**O mapa das lojas** do EconomIA (`overpass` e `overpass_spare`, na `service-addresses.json`) são dois servidores de voluntários do OpenStreetMap. Na quarta, o robô faz um pedido pequeno a
cada um e vigia três páginas: a lista dos servidores na wiki do OpenStreetMap e as condições dos dois. Um servidor novo na lista ou uma condição diferente abre uma issue. Só serve quem aceita um
aplicativo, sem chave: o `overpass-api.de` pede para um aplicativo não usar. O módulo só aceita os domínios do `MAP_DOMAINS`, no `official_tables.py`.

**As bases do código de barras**: o endereço do Open Food Facts, com a versão da API, e o da SI5 Global estão na `service-addresses.json`; as leituras por minuto, na `service-limits.json`. Na
quarta, o robô lê um produto de exemplo no Open Food Facts, confere a descrição da API da SI5, que é aberta, e vigia a página das versões e do limite. Uma versão nova abre uma issue: antes de
trocar o endereço na tabela, confira se os campos que os módulos leem continuam na resposta.

**O PacoteVício**, do rastreio de encomendas, tem só o endereço na tabela, com a versão da API. As consultas do mês, as transportadoras e quem pede o CPF, o CorrerIA lê da resposta. Na quarta, o
robô confere que o endereço existe (a recusa sem chave prova) e vigia quatro páginas da documentação: o catálogo, a versão com a regra do crédito, os códigos de erro e os planos.

**Os nomes do Home Assistant** que os módulos usam (as ações, os pedidos, os endereços e as partes da tela em volta do módulo) são conferidos na versão que ainda vai sair, o ramo `dev`: um que some ali some nas casas em um ou dois
meses. A lista é a `HOME_ASSISTANT`, no `robot/open_sources.py`. **A versão da API do Claude, as ferramentas de busca dele, o plano grátis da brapi e as novidades da Pluggy** ficam na vigia
(`robot/watch.py`), sem tabela: a issue diz qual programa precisa aprender a novidade.

**Os aplicativos do Android** não têm tabela: o número é de cada versão deles. Na quarta, o robô compara o `targetSdk` do repositório CorrerIA com o Android mais novo e com o
mínimo do Google Play, e abre uma issue com o que conferir, uma por Android.

**O álbum do Google Fotos** do quadro Fotos não tem um caminho oficial, e o Google não deixa um robô abrir um álbum. Na quarta, o robô lê o projeto aberto de onde veio o jeito de ler
(o album_slideshow) e abre uma issue quando ele passa a fazer de outro jeito: é lá que o conserto aparece primeiro.

**Uma lista nova da Farmácia Popular só entra** se a tabela do PDF foi entendida inteira, com pelo menos 25 remédios, e se não some nem entra mais de um terço dos
códigos ou dos remédios. Senão, fica a de antes, e uma issue diz o motivo.

**Os preços das IAs** valem por página: a que não foi entendida inteira não troca nada daquela empresa e abre uma issue. O mesmo quando um preço muda mais de 20 vezes
de um dia para o outro. O modelo que sumiu da página fica com o último preço, e o preço com dia marcado entra com o `desde` dele. O resumo de cada rodada lista as
diferenças para o models.dev, só para conferir. A empresa sem leitura há mais de 7 dias usa o models.dev nas casas.

**Os limites do Google** valem por página, com as mesmas travas dos preços. O Google não publica o do Books: a linha dele fica sem data, e uma pessoa a corrige. O
`sku` de cada linha diz em que preço do Google as chamadas dos módulos caem: se um módulo pedir outros campos, confira.

**O fim dos modelos de IA** vale por página, como os preços. Quando o próprio Google diz dois dias, vale o mais cedo, e uma issue conta os dois. Os modelos que os módulos usam
por conta própria (`usos`: a fala em texto e o sentido) têm uma issue 180 dias antes de sair. No dia, o módulo troca sozinho pelo primeiro substituto que serve.

**Um site oficial só entra sozinho** quando o Wikidata ou o Banco Central dizem que ele é da empresa **e** o registro.br diz que o dono dele é o CNPJ dela. Com uma fonte
só, ou num final sem dono público (`.com`), abre uma issue. Também abre quando um site da tabela muda de dono ou sai do ar no registro. Nada sai sozinho. Um encurtador
entra quando está na lista do MISP e na do PeterDaveHello. O Wikidata é lido pela API, num pedido por semana, como a política de robôs dele permite.

**Os códigos dos aplicativos** (`robot/app_codes.py`) são lidos do arquivo de cada projeto aberto, e só entra o que tem o formato certo. Uma versão entra com um projeto só e
nunca volta para trás; um código entra quando dois projetos dizem o mesmo. O código e o segredo da Epic e da GOG mudam juntos ou não mudam. O resto vira issue, também quando
o código some do arquivo onde ficava. A exceção é a consulta de compras da PlayStation, que só o psn-api tem: entra sozinha, porque uma errada só deixa de trazer os jogos.
Na tabela, só códigos: nunca um endereço nem nada de uma pessoa.

**Os endereços** (`robot/links.py`) são abertos uma vez por semana, com o nome do robô no pedido, 4 segundos entre dois ao mesmo site e só o que o robots.txt deixa. Morto é o que responde
404 ou 410, o domínio que não existe e a página que manda para outro site, conferido duas vezes. O site que recusa robô (403, 429, robots.txt), que não responde ou que tem um
problema no certificado conta como «não deu para saber»: aparece no registro da rodada e nunca vira issue. A lista dos mortos fica em `tables/links.json`; quando ela muda, abre
uma issue nova e fecha a de antes. Mais de um terço morto de uma vez é problema do robô, e conta como sem resposta.

**O ICMS fica só na vigia.** Nenhuma fonte oficial junta a alíquota dos remédios de cada estado. As tabelas públicas trazem a alíquota geral, que
em alguns estados não é a dos remédios (no Distrito Federal, 20% nelas e 17% na nossa), e em dezembro de 2026 discordavam entre si sobre Alagoas (19% e 21,5%; a
nossa diz 20,5%). O robô vigia as colunas da planilha da Anvisa e a tabela geral do Brasil Indicadores; quem decide é a lei do estado.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/calendar-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O que uma pessoa revê uma vez por ano

O que não cabe numa tabela está em `REVIEWS`, no `update.py`. No dia marcado, o robô abre uma issue com o que fazer.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/wrench.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Corrigir uma tabela à mão

Mude o `data` e ponha o dia de hoje em `updated`: as casas só trocam por uma de dia mais novo. O módulo confere a tabela inteira e recusa a que tem erro.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/folder.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Os arquivos

- `robot/update.py` lê a internet e escreve em `tables/`; `robot/issues.py` abre as issues. `python3 robot/update.py --tables tables` só lê e diz o que faria.
- `tables/watch.json` guarda a impressão digital de cada página, e `tables/watch/`, o texto dela, para a issue dizer o que mudou. A primeira rodada só guarda.
- Em janeiro, quando a Receita publica a página do ano, o endereço dela troca em `PAGES`, no `robot/watch.py`, e o ano novo entra no `income-tax.json`.
- A fonte dos programas e os testes deles ficam no repositório CorrerIA, em `tools/tables/robot/` e `shared/tests/test_tables_robot.py`: mude lá e copie para cá o
  `tables.yml` (em `.github/workflows/`) e o resto (em `robot/`).

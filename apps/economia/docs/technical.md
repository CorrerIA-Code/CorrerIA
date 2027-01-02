# <img src="icons/wrench.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;EconomIA: detalhes técnicos

Painel de cupons, ofertas e lista de compras de farmácias, mercados e pet shops perto de casa, aberto pelo menu lateral do Home Assistant (ingress).

Todos os dados ficam na pasta `/data` do app. O `config`, o `ofertas`, o `comparacoes`, o `precos_dia`, o `pagos`, o `gastos`, o
`combustivel_mes`, o `baixou` e o `uso_ia` são documentos do banco `economia.db` (veja **O banco**); os outros são arquivos:

| Onde | Quem grava | Conteúdo |
| --- | --- | --- |
| `config.json` | o painel | CEP, distância, categorias, lojas, lista, perfil, rotina, ofertas escondidas |
| documento `ofertas` | a busca de ofertas | lojas, cupons, ofertas e preços da lista |
| documento `pagos` | o Quanto pagou? da tela e a ferramenta `comprei` do CorrerIA | o preço pago de cada compra: `{produto: [[AAAA-MM-DD, preço, loja]]}`, todas (`note_paid`, `paid_for`); fora do `config.json`, que a página regrava; vai no backup; o `historico_precos` diz «Você pagou» |
| documento `baixou` | o aviso Item da lista baixou de preço | o que já foi avisado: `{produto: {preco, visto, voltou?}}`; vai no backup, para a mesma coisa não avisar duas vezes |
| documento `precos_dia` | a busca de ofertas | o menor preço de cada item da lista em cada dia: `{produto: {nome, dias: {AAAA-MM-DD: [preço, loja]}}}`, todos os dias de cada item (`note_prices`, chamado pelo `write_json` do documento `ofertas`); vai no backup; a ferramenta `historico_precos` do CorrerIA lê; 1.60.0: vai para a página no `precos_dia` do `api/estado` (`screen_prices`: só os itens da lista com dois dias ou mais), que desenha o `historyBlock` no cartão do item |
| `/data/mudas.json` | a busca de ofertas | as lojas que não responderam nas últimas buscas: `{nome: {desde, vezes, em}}` (`note_silent`); fora do backup, sai no Começar do zero |
| `/data/vezes.json` | a busca de ofertas | a vez das lojas e dos itens (`stores/turns.py`): `{produtos, busca ou paginas: {endereço da loja: {item: quando foi procurado nela}}}`; fora do backup, sai no Começar do zero |
| `/data/avisos_pendentes.json` | o aviso das lojas e dos benefícios novos | o que nenhum celular recebeu: `{lojas ou ben: {linha: o dia em que apareceu}}`, tentado de novo por 3 dias (`services/notices.py`); fora do backup, sai no Começar do zero |
| `/data/reclame_aqui.json` | o Comparar preço | a nota de cada loja no Reclame Aqui por 30 dias: `{site ou nome: {hora, em, empresa}}` (`reclame_aqui`); fora do backup, sai no Começar do zero |
| `/data/sites_desde.json` | a busca, o Comparar preço e a janela da loja | desde quando existe o site de cada loja: `{domínio: {desde (ou null), em}}` (`site_since`); fora do backup, sai no Começar do zero |
| `acesso.json` | Quem abre este módulo | `{todos, quem, admins}`: a escolha e os últimos administradores vistos. Fora do backup e do Exportar |
| `fotos-item/<id>.jpg` | Foto do que vocês compram | a foto que a pessoa pôs num item (900 px, até 400 KB); a de um item da lista ou do histórico vai no backup; as outras saem em dois dias |
| `/data/tabelas/` | Dados › Tabelas | a última cópia baixada de cada tabela do governo (`<nome>.json`); fora do backup e do Exportar |
| `cmed.db`, `/data/cmed.json` | O mesmo remédio, mais barato | a base feita da planilha da CMED (SQLite: `meta`, `ap`, `eans`) e a última conferência (`{conferido, versao}`); a pasta `cmed-obra`, com a planilha, some no fim de cada leitura; fora do backup, saem no Começar do zero |
| `/data/inventario-lido.json`, `/data/inventario-fila.json` | o InventarIA | a última resposta dele (`{dia, lido}`) e a compra ou o Desfazer que espera ele voltar (`[{acao, corpo, antes}]`), por até 7 dias; fora do backup, saem no Começar do zero e ao desligar **Consumíveis do InventarIA** |
| `/data/inventario-feitos.json` | os avisos da página ao InventarIA | `{k: a resposta}` dos últimos 200 já atendidos: o que a página manda outra vez, por não ter ouvido a resposta, não vai de novo; sai com os dois de cima |
| `/data/chaves_recusadas.json` | o Testar das Integrações e a busca | a chave que o serviço recusou: `{serviço: {de, msg}}`, com a marca da chave (16 letras do sha256), nunca a chave; outra chave guardada já não conta (`key_refusal`); fora do backup |

Sem documento `ofertas`, o painel mostra as lojas e os preços de um exemplo embutido, com o aviso no alto. A lista é sempre a da
casa: a do exemplo só aparece fora do Home Assistant.

A fonte da página é a pasta `web/`, em Lit (o `docs/technical/screens-lit.md`, na raiz), que o `tools/build.py` junta numa página só em `page/` (a mesma da demonstração, com o Google Fonts); `python3 tools/build_page.py`
gera a do `app/www/` com as fontes embutidas e o `shared/web/select-sheet.js` dentro dela (no
lugar do `<script src="select-sheet.js">`). O `select-sheet.js` é o mesmo arquivo em todos os apps da família (ResolvIA,
CronologIA, MemorIA, GerencIA e InventarIA): as caixas de seleção abrem uma janela no visual do app em vez da janela
do celular (a escolha entra na própria `<select>`, com os eventos `input` e `change`), com a cor de `--accent` e o
fundo e o texto de `--surface` e `--ink`. Fechada, `select.field` tem `appearance: none` e a
seta do app (um `background-image`), com a altura e os cantos dos outros campos. Sugestões de texto, no lugar do
`<datalist>` (que no Android abre a lista do celular): o campo com `data-sug="<nome>"` mostra embaixo dele (`.sug-box`)
até 6 de `SUG_SOURCES[nome]()` que combinam com o que foi digitado (`norm`, sem acento); tocar preenche (no `click`, com o
`pointerdown` barrado para o campo não perder o foco) e dispara `input` e `change`. Hoje: `#flyer-store` (as lojas do tipo
da aba, `SUG_SOURCES.encLojas`). O padrão da família é feito depois de montar a tela, no `begin()`: `titleIcons` põe o ícone (`T_IC`, pelas palavras de `T_PAL`) antes do título de cada opção e campo, `buttonIcons` (`B_PAL`) nos botões com texto (o Lit troca só o texto do botão, e o ícone acompanha: o `placeIcon`), `appliesFolds` deixa toda seção de Mais fechar e abrir pelo cabeçalho (a chave é o id do cabeçalho, guardada em `economia.fechadas` no localStorage; `togglesFold`) e `markTabs` põe a seta e o esmaecido nas abas que não cabem. Os testes estão em `tests/` (veja `tests/README.md`) e as
instruções para quem continua o projeto, em `AGENTS.md`.

Tipografia: Barlow (texto) e Barlow Condensed (títulos e números), embutidas em `app/www/fonts` como WOFF (subconjunto latino, licença SIL OFL em `fonts/OFL.txt`), para funcionar sem internet.

## <img src="icons/search.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Busca de ofertas

O botão **Buscar** chama `ai_task.generate_data` pela API do Home Assistant (`homeassistant_api: true`), uma vez por categoria ativa. A resposta é validada antes de gravar: ofertas e cupons sem URL de fonte são descartados, preços precisam ser números e a oferta precisa ser menor que o preço normal. Se uma categoria falhar, fica o resultado anterior dela.

## <img src="icons/route.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Rotas (relativas ao ingress)

| Método | Rota | O que faz |
| --- | --- | --- |
| GET | `/` | Página do painel. |
| GET | `/api/rev` | `{rev, sync, correria, dados, sem_banco}` (`services/what_changed.py`), de 45 em 45 segundos com a tela à vista (o `pullState`): sem ler o banco quando ele não mudou (`config.glance`). A página só pede o `/api/estado` com a `rev` maior que a dela; o resto da resposta muda sem mexer na revisão. |
| GET | `/api/estado` | `{config, ofertas, usuario}`. 1.157.0: `farmacia_popular`: `{lista: "outubro de 2026", farmacias: o link da busca oficial, itens: {nome normalizado: {nome, para, codigo}}, ofertas: {produto: {...}}}`. `usuario` vem do cabeçalho `X-Remote-User-Display-Name` do ingress. |
| GET, POST | `/api/acesso` | 1.167.0: quem abre este app, só para quem administra: `{todos, administra, logins: [{id, nome, admin, pode}]}`. Mudar: `{todos}` ou `{quem: [ids]}` (veja 1.167.0). |
| POST | `/api/genericos` | 1.165.0: `{itens: [{produto, ean, setor}], de_novo}` → os genéricos e o preço máximo por lei dos remédios (veja 1.165.0). |
| PUT | `/api/config` | Grava `config.json`. 1.157.0: devolve também o `de_graca`, os `itens` da Farmácia Popular já com o que entrou. Com a `rev` velha, 409 com o `config` de agora, e a página junta as duas mudanças; com o arquivo que não abriu, 503. |
| GET | `/api/reposicao/fontes` | Reposição: de cada app (`cronologia`, `inventario`), `{tem, ligado, itens: [{nome, detalhe}], aviso}`. Os itens só com a chave do app ligada (`config.repor`). |
| POST | `/api/reposicao/comprado` | `{nome, dias?, em?, k?}`: o Comprei hoje avisa o InventarIA (o consumível com esse nome volta a contar de hoje; com `dias`, 1 a 3650, a duração muda). `{ok, dura_ate?, aviso?}`; só com `repor.inventario` ligado. 1.153.9: `em`, o dia da compra, e `k`, o nome do aviso, um para cada (`sendInv`, a fila da página). |
| POST | `/api/reposicao/desfeito` | `{nome, dura_ate, em?, k?}`: o Desfazer do Comprei hoje. O consumível do InventarIA volta ao Dura até de antes. `{ok, dura_ate?, aviso?}`. |
| POST | `/api/integracao/compras` com `acao: nota_ver, nota_comprei ou nota_desfazer` | 1.158.0, só para o InventarIA: a nota fiscal lida lá contra a lista (`_invoice_home`), a compra com o preço, a loja e o dia da nota (`_invoice_purchase`) e o Desfazer (os 30 últimos, na memória) |
| GET, POST | `/api/integracao/compras` | Para o InventarIA e, 1.151.0, o CronologIA (fora do ingress, com a chave de `share/economia/integracao.json`; quem pede vem no `X-App`, sem ele é o InventarIA, e cada um só vale com a chave dele ligada: `repor.inventario`, `repor.cronologia`): `?nome=` → `{na_lista, vezes, ultima, compras, reposicao}`; `POST {nome, acao: lista, tirar_lista, repor ou tirar_repor, dias?}` faz e devolve o mesmo com `texto`; 401 `{erro}` com a opção a ligar. |
| POST | `/api/ofertas/da-lista` | `{itens: [nomes]}` → `{da_lista: {id da oferta: [itens]}}`: quais ofertas vivas são um item da lista. |
| POST | `/api/tabelas` | Dados › Tabelas › Atualizar agora: `{changed: os nomes, failed: quantas, tables: [{nome, conferida, fonte}]}`. |
| GET | `/api/novidades` | `{versoes: [{versao, itens}]}`: o que o `CHANGELOG.md` diz da versão que está rodando e das cinco de antes. |
| PUT | `/api/ofertas` | Grava o documento `ofertas` (precisa ter `categorias`). |
| POST | `/api/chat` | Conversa: `{mensagens: [{de: "eu" ou "ia", texto}], tela}` → `{resposta, acoes}`. Ver "Conversa com a IA". |
| POST | `/api/buscar` | Começa a busca agora, uma categoria por vez, pela ação `ai_task.generate_data` do HA. No fim, faz uma pergunta só sobre os itens que ficaram sem preço. Com outra rodando, entra na fila: `{ok, fila}`. |
| POST | `/api/buscar-itens` | `{itens: ["Pó lava louça"]}` (até 8 itens da lista): busca só esses itens e junta ao documento `ofertas` atual. Nunca recusa: `{ok, itens: {nome: {estado: fila ou buscando, msg}}}`. |
| GET | `/api/busca` | Andamento: `{rodando, tipo, etapa, atual, total, erro, avisos, terminou_em, fila, tudo, comparando, itens}`. |
| GET | `/api/exportar/lista.xlsx` | Lista em Excel: loja mais barata, preços, economia e datas de compra. |
| GET | `/api/exportar/lista.json` | A mesma lista em JSON. |
| GET | `/api/todos` | Listas de tarefas (`todo.*`) do Home Assistant. |
| POST | `/api/sincronizar-lista` | Sincroniza agora com a lista escolhida em `config.sync`. |
| POST | `/api/ler-lista` | `{imagens: ["data:image/jpeg;base64,..."], texto}` (quantas imagens couberem em 64 MB; a IA lê 6 por vez). Devolve `{id}`. |
| GET | `/api/ler-lista?id=...` | `{status: "lendo|pronto|erro", itens: [{produto, quantidade, ja_na_lista}], erro}`. |
| GET | `/api/ias` | `{tarefas: [{id, nome, anexos}], agentes: [{id, nome}]}`: entidades `ai_task.*` e `conversation.*`. |
| POST | `/api/testar-ia` | `{uso: "busca"|"fotos"}` → `{ok, msg}`. A busca faz uma pergunta curta que exige busca na web. |
| GET | `/api/voz/status` | `{pronta, motor, idioma, nome, usando, escolha, escolha_sumiu, opcoes: [{id, nome, preferido}]}` ou `{pronta: false, motivo}`. `opcoes`: os assistentes de voz com fala para texto (`pipeline:{id}`) e as entidades `stt.*` que nenhum assistente usa. A escolha fica em `config.ia.voz`; em branco (ou se sumiu), vale o assistente preferido. |
| POST | `/api/voz` | Corpo: áudio PCM cru, 16 kHz, 16 bits, mono (até 2 min). Manda para `POST /api/stt/<motor>` do HA com o cabeçalho `X-Speech-Content` e devolve `{texto}`. O painel lê o texto em `/api/ler-lista` com `origem: "fala"`. |
| GET | `/api/versoes` | `{versoes: [{nome, quando, motivo, itens, cep}]}`: as cópias mais recentes do `config.json`, em `/data/versoes`, quantas a casa escolheu (3 de início). |
| POST | `/api/versoes/guardar` | `{motivo: "importar"|"limpar"}`: guarda uma cópia agora. |
| POST | `/api/versoes/restaurar` | `{nome}`: guarda uma cópia do atual e volta para essa versão. Devolve `{config}`. |
| POST | `/api/dados/entendi` | 1.144.0: o aviso «Os dados não abriram» sai (o `/data/voltou.json`). O `/api/estado` traz `dados`: `{voltou: quando}`, `{nao_abriu: true}` ou `{}`. |
| POST | `/api/ler-encarte` | `{imagens: ["data:image/jpeg;base64,..."], loja, categoria}`. A IA de fotos lê o encarte ou o print com o mesmo pedido do encarte do site; o resultado é juntado ao documento `ofertas` (loja com `fontes: ["Encarte"]`). Devolve `{id}`; o andamento sai em `GET /api/ler-lista?id=` com `{status, ofertas, precos, loja, itens}`. |
| GET | `/api/lojas-diretas` | `{lojas: [{id, nome, atende, loja, fixa}]}`: as lojas com busca direta e se atendem o CEP; as lidas pelas páginas de produto vêm com `paginas: true`. |
| GET | `/api/integracoes` | `{shopee: {app_id, tem_senha}, aliexpress: {app_key, tem_senha}, …}`. A senha nunca sai do add-on. |
| PUT | `/api/integracoes` | `{shopee: {app_id, secret}}` ou `{aliexpress: {app_key, secret}}` grava em `segredos.json` (modo 600); `secret` vazio mantém a senha guardada (do mesmo App ID/App Key); `null` apaga. |
| POST | `/api/integracoes/testar` | `{servico: "shopee" \| "aliexpress" \| …}` → `{ok, msg}`: uma consulta de teste na API. |
| POST | `/api/lojas-mapa/atualizar` | `{raio_km, categorias}`: lê o mapa agora (`force`) e junta as lojas ao documento `ofertas` (`blend_result` com `mapa`), sem buscar preços. Devolve `{ok, msg, lojas: {categoria: n}}`. |
| GET | `/api/lojas-mapa/teste` | `{rodando, atual, total, loja, terminou_em, resumo}`: andamento do teste de preço. |
| GET | `/api/lojas-mapa` | `{fontes, em, lojas: {categoria: [{nome, endereco, distancia_km, fonte}]}}`: as lojas do raio pelo mapa. |
| GET | `/api/folhetos` | `{lojas: [{nome, categoria, status: {fonte, folhetos, lidos, guardados, ofertas, ate, erro, sem_resposta?, sem_folheto?, em}}]}`. |
| GET | `/api/exportar/ofertas.json` | O documento `ofertas` da última busca. |
| GET | `/api/uso-ia` | `{hoje, semana, mes: {chamadas, erros, cota, tokens, imagens, segundos, tipos, ias}, dias: [{dia, chamadas, erros, cota}], ultimas: [...]}`. Também vai em `/api/estado` como `uso_ia`. |
| GET | `/api/saude` | Verificação simples. |
| POST | `/api/site-da-loja` | 1.156.0: `{loja, link}` → `{ok, site, desde: AAAA-MM-DD ou null, novo}`; `{ok: false, msg}` quando o registro do endereço não respondeu. |
| POST | `/api/reclame-aqui` | 1.153.0: `{loja, link}` → `{ok, empresa: {nome, link, site, reputacao, selo, nota, resolve, reclamacoes} ou null, em}`, com o código da reputação no `selo`, que dá a cor; `{ok: false, msg}` sem a chave do SerpApi ou com o erro dele. |

### Busca direta nas lojas

As lojas com preço direto usam a plataforma VTEX, e nenhuma vem escrita no módulo: o `testa_site` acha, entre as do mapa e as cadastradas (`site_candidates`), as que têm a busca e deixam usar, e guarda em `/data/lojas_site.json`. A que dava preço numa versão com redes de fábrica entra por `house_stores.keep_used`, com `da_casa`. Para cada item da lista, o add-on pergunta `GET {site}/api/checkout/pub/regions?country=BRA&postalCode={CEP}` (a loja que atende o CEP, guardada por 6 horas) e `GET {site}/api/io/_v/api/intelligent-search/product_search/?query={item}&regionId={região}`. Entram os produtos com estoque cujo nome ou categoria têm as palavras do item; o tamanho sai do nome ("250ml", "1L Caixa com 12"). O resultado vira a categoria `mercados`, com `fonte` no link do produto, e é juntado depois da IA, então vale mais. Não usa login nem IA. Para testar fora do HA, `OFERTAS_VTEX_TESTE` aponta para um servidor falso.

### Ordem da busca: primeiro o que não gasta IA

`search_scripts` roda antes da IA: busca direta (VTEX), páginas de produto, Shopee e folhetos. As lojas com preço da lista vindo do site vão no pedido da IA ("já vieram direto do site delas: …") para ela não repetir. Os resultados dos scripts são juntados depois da IA e valem mais. `search_items` só chama a IA para os itens com menos de 2 preços. Com `usar_ia: false`, `/api/buscar` roda só os scripts e junta ao documento `ofertas` atual (`blend_result`).

### Lojas testadas sozinhas (`/data/lojas_site.json`)

Candidatas: as lojas de `lojas.adicionar` com site, as lojas das categorias físicas do documento `ofertas` com `site` e os mercados regionais de Online (o site sai dos links dos preços). Cada origem é testada uma vez por semana (`testa_site`): lê o `robots.txt` (regras de `User-agent: *`, com `*` e `$`, a regra mais longa vale) e só chama `/api/checkout/pub/regions` se `/api/checkout/pub/regions` e `/api/io/_v/api/intelligent-search/product_search/` forem permitidos. Resposta em lista = VTEX → entra em `VTEX_FOUND` e na busca direta, na categoria da loja. Se o `robots.txt` não vem, o motivo fica em `erro` e o texto da exceção em `detalhe`: 401/403/429 = "recusou o acesso de programas"; `RemoteDisconnected`, conexão resetada ou abortada, `EOF occurred` e `IncompleteRead` = "fechou a conexão sem responder" (proteção contra robôs; o add-on não tenta contornar). Esses dois casos marcam `bloqueio: true`; timeout, SSL e DNS têm texto próprio; o resto mostra o detalhe.

Sites das lojas do mapa: `osm_stores` guarda `website`/`contact:website`/`brand:website`; `google_lojas` pede `places.websiteUri`. Sem site, `network_site` reconhece redes conhecidas pelo nome sem palavras genéricas nem a cidade (`store_list.CHAINS`, da tabela das lojas), igual ou, para as que têm `com_filial`, seguido do nome da filial; o `testa_site` confirma. O `tipo` da rede (`store_list.chain_kind`) põe na categoria certa o preço que a IA traz sem dizer de que tipo é a loja (`focused.price_category`). `POST /api/lojas-mapa/atualizar` também testa os sites em segundo plano, pelo `probe_stores` (o teste de preço, logo abaixo).

### Teste de preço das lojas (`/data/fontes_preco.json`)

Depois do `POST /api/lojas-mapa/atualizar`, `probe_stores` roda em segundo plano: `refreshes_direct(max_novas=30)` e, para cada loja acompanhada das categorias físicas, `testa_preco_loja` tenta um termo de exemplo (`TEST_TERM`): VTEX liberada → `direct_region` + `search_vtex`; páginas liberadas → `download_catalog` + `search_catalog` + `product_price`; senão folheto guardado ou `find_flyers` (até 8 lojas novas). Resultado `{como: site|paginas|folheto|folheto_novo|ia|nenhum, exemplo, site, passos: ["✓ …", "✗ …"], em}` por categoria e nome; `mark_sources` põe em cada loja (`preco_fonte`) ao gravar o documento `ofertas`.

### Páginas de produto (`catalogos/`)

Para origens com `paginas: true` que não são VTEX liberada: `download_catalog` lê os `Sitemap:` do robots.txt (ou `/sitemap.xml`), segue o índice priorizando os sitemaps de produto (aceita .gz) e guarda as URLs de produto (VTEX: terminam em `/p`) por 1 dia, respeitando o robots.txt. O sitemap que não respondeu (queda, 5xx, 403) não apaga nada: ficam as URLs de antes dele (`partes` diz quantas são de cada um), e as dos que responderam são trocadas, e, se nenhum respondeu, a lista não conta como nova. Para cada item, as até 2 URLs (`ITEM_PAGES`) cujo texto tem as palavras do item são abertas, uma a cada 0,3 s, e o preço sai do JSON-LD `Product` → `offers` (`price`/`lowPrice`, sem `OutOfStock`) ou da meta `product:price:amount`, guardado por 1 dia. Loja fora do raio (não está em `lojas_perto` nem em `lojas.adicionar`) entra em `online` com `frete: null, carrinho: true`.

### Lojas do raio pelo mapa (`/data/lojas_mapa.json`)

`home()` lê `GET /api/states/zone.home` (latitude e longitude). `osm_stores` pergunta ao Overpass pelo `integrations/overpass.py`, com `amenity=pharmacy`, `shop=chemist`, `shop~supermarket|convenience|wholesale|greengrocer|butcher` e `shop=pet` em `around:{raio},{lat},{lon}` (a casa arredondada para uns 100 metros e o raio 100 metros maior; a distância de verdade corta aqui). São dois servidores (`overpass` e `overpass_spare` da `service-addresses.json`; nos testes, `OFERTAS_OVERPASS`, separados por vírgula): o segundo entra quando o primeiro não responde, recusa, para no meio ou não acha nada, e o que falhou fica por último por 10 minutos (`REST`). Com os dois mudos (`SilentMap`), valem as lojas do último `/data/lojas_mapa.json`, e quem avisa é o `answered` (botão) ou o `silent_notice` (busca); com o Google no ar, ficam também as que só o OpenStreetMap tem; com `segredos.google.key`, `google_lojas` chama `places:searchNearby` (Places API New, `rankPreference: DISTANCE`, 20 por tipo) e `google_scan` chama `places:searchText` (`OFERTAS_GOOGLE_TEXTO`) com as palavras de `GOOGLE_SEARCH` ("farmácia", "drogaria", "supermercado", "mercado", "atacadista", "pet shop" e "agropecuária"), `locationRestriction` no quadrado do raio, `rankPreference: DISTANCE`, até 3 páginas (`nextPageToken`) enquanto vierem lojas dentro do raio; só entram lugares com os tipos de `GOOGLE_KINDS`. Lojas sem site depois disso (as só do OpenStreetMap, fora das redes de `store_list.CHAINS`) ganham o site por `google_site` (Text Search pelo nome, `locationBias` de 500 m, mesmo nome e até 400 m); a resposta fica em `/data/lojas_mapa.json` › `sites` por 30 dias. Nomes todos em maiúsculas passam por `pretty_name` (também os já registrados, em `apply_map`). `site_store`/`social_store` separam site de verdade de rede social, WhatsApp, Linktree e apps de entrega (`SOCIAL_NETWORKS`): esses ficam em `social` e não são testados como site. `of_category` tira de farmácias e mercados as lojas de outra categoria: pelo `primaryType` do Google (`OTHER_CATEGORY`: `pet_store`, `veterinary_care`; em mercados também `pharmacy`/`drugstore`) e pelo nome (`EXCLUDED_NAME`: pet, vet, veterinária, animal, agropecuária); vale no OpenStreetMap, no Nearby e na busca por texto, e `apply_map` remove as lojas só do mapa (`fontes == ["Mapa"]`) que não passam. Distância em linha reta (haversine). Lojas da mesma rede (`store_key`: sem "farmácia", "drogaria", "supermercado"…) ficam uma só, a filial mais perto; guardado por 7 dias por casa, raio, categorias e fonte. O pedido de cada categoria leva a lista (`map_txt`), e `apply_map` põe endereço e distância do mapa nas lojas de todas as fontes e acrescenta as do mapa que faltaram (`fontes: ["Mapa"]`).

### Folhetos (`/data/folhetos.json`)

Candidatas (`flyer_stores`): as lojas físicas acompanhadas (fora de `lojas.ignorar`, no raio ou em `lojas.manter`), do documento `ofertas` anterior e, depois da IA, as recém-achadas, mais `lojas.adicionar` sem site, menos as que têm preço pelo site. Até 8 lojas novas procuradas por busca e até `opcoes.folhetos_busca` (3 de início) com folheto novo lido pela IA. O nome vira começos de endereço sem palavras genéricas nem a cidade (`store_bases`: "Riomar Vale Atacadista" → `riomar`, `riomar-vale`). `find_flyers` tenta `https://www.kimbino.com.br/{base}/` (e `-atacadista`, `-supermercados`, `supermercados-{base}`…) e `https://seusfolhetos.com.br/{base}-ofertas`; o endereço achado fica guardado por 14 dias (loja inexistente: 7 dias; a queda do site, o erro dele e o 429, que o `answers.is_silence` reconhece, não são guardados). Na página da loja, os links de folheto (Kimbino: `/{loja}/…-{id}/`; Seus Folhetos: `/{loja}-ofertas/folheto-{id}-0`) e o período ("29/10/2026 - 01/11/2026") entre um link e o próximo; antes do link, só o texto que ainda não foi lido como do folheto anterior (sem data própria, a validade vem da página do folheto). Só entram os válidos hoje. Páginas do folheto: Kimbino, as imagens `kimbicdn.com/…/data/{pasta}/{página}.jpg` da pasta que mais aparece (prefere `/0x0/`); Seus Folhetos, as `/public/gimg/…/{id}-{w}-{h}.jpg` do tamanho comprido mais comum. Mais de 2 folhetos: a IA vê só as capas (até 8 por chamada) com a cidade do CEP (ViaCEP) e responde `sim|nao|nao_sei` (guardado em `_vale`, com a `cidade`: em outra, pergunta de novo; a sem ela, de uma versão antiga, é da cidade do `_cep`). Até 2 folhetos por loja, até `opcoes.folheto_paginas` páginas (12 de início), 8 por chamada, com o pedido de `flyer_instructions`. A resposta fica em `itens[id].r` até `ate`, com os itens da lista guardados pelo nome. `prices_by_offer` casa itens da lista com as ofertas do folheto sem IA. As páginas que não baixaram ficam em `perdidas` no folheto guardado e vão primeiro na busca seguinte; o folheto que venceu (ou que, sem data, foi lido há mais de 8 dias) fica em `_vencidos` até 60 dias depois de sumir do site, com a primeira página em `_capas_vencidas`: no mesmo endereço, é outro quando a data ou a capa muda. Com ele num site, `find_flyers` segue para o próximo.

### Achou, não há ou não respondeu (`search/answers.py`)

Uma busca vazia é uma de duas coisas. Quem não respondeu vai para `SILENT_STORES` (as lojas) ou, pelo `note_unanswered(quem, o que falta)`, para `SILENT_SOURCES` (o site de folhetos, o Instagram, a Shopee, o Google Shopping, a IA). No fim, `_silent_notice` monta os avisos, e os nomes ficam em `relatorio.sem_resposta`, que a Minha lista mostra no item sem preço. Por loja: `relatorio.folhetos[].sem_resposta` e `encarte_sem_resposta`, em Mais › Lojas. O Comparar preço e o Escolher a marca guardam o `sem_resposta` deles. O `DidNotReply` é o erro de quem não respondeu; o `SearchError`, o resto.

### Shopee Afiliados

`POST https://open-api.affiliate.shopee.com.br/graphql`, corpo `{"query": "{productOfferV2(keyword: \"…\", sortType: 1, page: 1, limit: 20) {nodes {…}}}"}`, cabeçalho `Authorization: SHA256 Credential={AppId}, Timestamp={ts}, Signature={sha256_hex(AppId + ts + corpo + Secret)}`. Entram produtos com nota ≥ 4,5 cujo nome tem as palavras do item; preço `priceMin`, link `productLink` (não o de afiliado). Erros 10020/10030/10035 param as consultas seguintes. `OFERTAS_SHOPEE_API` troca o endereço nos testes.

### AliExpress Afiliados

A chamada do SDK oficial (IOP): `POST https://api-sg.aliexpress.com/sync?app_key=…&method=aliexpress.affiliate.product.query&format=json&v=2.0&sign_method=md5&timestamp={ms}&sign=…`, com a consulta no corpo (`keywords`, `page_no`, `page_size`, `target_currency=BRL`, `target_language=PT`, `ship_to_country` da casa). `sign` = MD5 em maiúsculas de `Secret + nome1valor1nome2valor2… (todos os parâmetros, do endereço e do corpo, em ordem) + Secret` (`aliexpress_sign`). Erro do portão: `{"error_response": {code, msg, sub_msg}}` (App Key, assinatura, limite, sem acesso); da consulta: `aliexpress_affiliate_product_query_response.resp_result.resp_code` (405 = nada achado; outro que não 200 = recusou). Produtos em `result.products.product[]`: preço `target_sale_price` só em `BRL` (`aliexpress_price`), avaliação `evaluate_rate` ≥ 90%, o nome com as palavras do item (`combines`), link `product_detail_url` (não o de afiliado). `search_aliexpress` roda depois da Shopee, com `online` nas categorias e `aliexpress` em `online.marketplaces` (`aliexpress_enabled`); com as chaves, `online_mkts` tira o AliExpress da IA. `relatorio.aliexpress` conta os preços achados; na página, `viaApi(nome)` põe o **Preço direto da loja** (Shopee, AliExpress e, pelo SerpApi, Amazon e Mercado Livre; desde a 1.153.0, pela chave ligada: o `pela_api` do `/api/estado`). Salvar as chaves põe `aliexpress` em `online.marketplaces`. `OFERTAS_ALIEXPRESS_API` troca o endereço nos testes.

### SerpApi: Amazon Brasil, Google Shopping Brasil e Mercado Livre

Chave e opções (`amazon`, `shopping`, `ml`) ficam em `segredos.json` sob `serpapi`. As respostas valem 12 h e ficam uma por arquivo em `/data/serpapi/` (`serpapi_answers.py`: `KEPT_FOR`, até `MOST` = 300; o que passou sai a cada gravação); `/data/serpapi_cache.json` tem só a `_conta`, a cota do mês, e o de uma versão antiga, com tudo junto, é dividido na primeira consulta (`split`). `testar_serpapi` chama `GET /account` (`SERPAPI_ACCOUNT`, 0 buscas gastas) e guarda `usadas`, `restam`, `mes` e `renova`. `search_serpapi_shopping` (`engine=google_shopping`, `google_domain=google.com.br`, `gl=br`, `hl=pt`) busca preços para os marketplaces ativos e para lojas físicas acompanhadas que ainda não vieram do site (`_physical_shopping`), rodando antes das APIs diretas para que estas prevaleçam. `search_serpapi_store("amazon", cfg)` (`engine=amazon`, `amazon_domain=amazon.com.br`, `language=pt_BR`, `delivery_zip` pelo CEP) roda quando `serpapi_amazon_enabled(cfg)` está ativa, usa frete `0` para itens Prime com assinatura `prime`, extrai link direto `/dp/<ASIN>/` e tira a Amazon da IA (`online_mkts`). `OFERTAS_SERPAPI` e `OFERTAS_SERPAPI_CONTA` trocam os endereços nos testes.

O **Mercado Livre** (`search_serpapi_store("mercadolivre", cfg)`, `engine=mercado_libre`, só produto novo, pelo filtro que a própria resposta diz: o `shared/python/mercado_livre_condition.py`, com os códigos no `mercado_livre_condicao.json`): roda com `serpapi_ml_enabled(cfg)` (a chave, a opção `ml` e o `mercadolivre` em `online.marketplaces`) e tira o Mercado Livre da IA. Sem a opção guardada, `serpapi_ml_option` liga só com a Amazon e o Google Shopping ligados. A propaganda (`/mclics/`, `click1.`) fica de fora, e o link sai sem o rastro do «#» (`_link_ml`). A Amazon, o Mercado Livre, o Google Shopping, a Shopee e o AliExpress passam pelo mesmo laço, o `search_items` do `search/store_apis.py`. O `_serpapi_shipping` lê o grátis com condição («em pedidos acima de R$ 79») como `carrinho`. Quando o limite acaba no meio, `_api_stopped` anota os itens que faltavam como sem resposta, e o `_what_stays` guarda o preço de antes deles, também o do Google Shopping. O **Testar agora** das duas lojas pergunta ao SerpApi (`SERPAPI_STORES`), 1 busca do plano, guardada por 12 horas.

### Preços online e de quando são

Preço online: `{preco, frete, prazo_dias, obs}`; `frete: null` com `carrinho: true` quando a loja só mostra no carrinho (a IA responde `"frete": "carrinho"`). Lojas de `online` que não são marketplace ganham `regional: true`. Cada item da lista tem `vistos: {rede: {em, via}}` com `via` = `site`, `api`, `encarte` ou `web`.

### Uso da IA

As ações `ai_task.generate_data` e `conversation.process` não devolvem tokens nem custo. O add-on conta cada chamada em documento `uso_ia` (por dia): tipo (`busca`, `itens`, `encarte`, `fotos`, `cupons`, `teste`), entidade, resultado (`ok`, `cota`, `formato`, `erro`), segundos, imagens e tokens estimados (caracteres do pedido e da resposta ÷ 4).
Com `config.sensores` ligado (vem desligado; na tela, **Criar sensores**, com a lista `#sensors-list` num `.sub-box` embaixo), a cada chamada e na virada do dia publica `sensor.economia_ia_hoje` pela API de estados do HA: o estado é o número de chamadas de hoje (`state_class: total_increasing`) e os atributos trazem `erros`, `cota_excedida`, `tokens_texto_estimados`, `imagens`, `por_tipo`, `ultimos_7_dias`, `este_mes` e `ultima_chamada`. O sensor some se o HA reiniciar e volta no minuto seguinte. Desligado, o add-on apaga o sensor (`DELETE /api/states/...`) ao iniciar e quando a opção muda.

Os sensores da lista: `list_states(cfg, of)` monta `sensor.economia_melhor_loja` e `binary_sensor.economia_oferta`. A melhor loja usa o `by_store` da conta da compra, com a lista toda e sem as online: entre as lojas do Roteiro, vence a que tem preço de mais itens e, empatado, o menor total; `economia` soma `(média das lojas − preço lá) × qtd` nos itens dela. A oferta usa `_live_offers` (sem as escondidas e as de `nunca`) e a regra do `economia_preco`: todas as palavras do item (com mais de 2 letras e sem os números) no nome da oferta. `publishes_list_sensors` (no relógio (`services/clock.py`), a cada minuto, e depois do `publishes_usage_sensor`) só manda quando o corpo muda (`_sensor_list["sig"]`) ou a cada 15 minutos; quais ofertas são itens da lista é contado de novo só quando os itens, as ofertas à vista ou o dia mudam (`_list_offers`); `remove_usage_of_sensor` apaga todos. O `list_states` monta também o `sensor.economia_hora_de_repor` (`restock_time_state(cfg, hoje)`: os `restock_items` com `restock_next <= hoje` fora da lista, a conta do `hora_de_repor` do `charts_data`; `itens` com `desde` e `proximos_7_dias` com `quando`, inteiros até onde o Home Assistant guarda: o `sensor_lists.fit`) e, com o `gas_stations_on`, o `sensor.economia_gasolina` (`gas_state(hoje)`: o `graficos.combustivel` do `COMB_MONTH`, R$/L sem `device_class`, `etanol`, `abasteca_com` pelo número do carro da casa (`ethanol.py`) e `variacao_mes` só com o mês de antes seguido). O `_publishes_list_sensors` guarda em `_sensor_list["pub"]` o que mandou e apaga o que saiu do `list_states` (a gasolina sem os Postos; forçado, também o que ficou de antes); o PUT do `/api/config` manda de novo, forçado, quando o `postos` muda com os sensores ligados. O relógio (`services/clock.py`) chama o `sensors_iteration(agora)`: a cada `CHECK_SENSORS` (300 s), um GET do primeiro de `sent_sensors()` (em ordem alfabética, com o `sensor.economia_ia_hoje` quando `_sensor_day["uso"]`); o 404 zera o `sig` e chama o `publishes_usage_sensor` (o da IA e os da lista, na hora); outro erro espera a volta seguinte. O cartão **Sensores** da página não tem o `only-ai`: os da lista não dependem da IA; o `#sensors-gas` some com o `noStations`.
Com `config.usar_ia` em `false`, nenhuma chamada de IA sai: `/api/buscar`, `/api/ler-lista` e `/api/voz` respondem 400.

### O preço que é só desta casa

O `price_here` do `cheapest.py` e o `ownPrice` do `price-math.js` fazem a mesma conta, em cima do preço da loja (com o clube e o desconto fixo dela). O `tests/test_own_price.py` compara os dois em casas sorteadas. Cada peça tem o seu par:

- **A faixa da quantidade**: `price_tiers.py` e `price-tiers.js`. Do site, `faixas: [{n, preco}]` dentro do preço da loja, que o `list_items` do `merge.py` tira da oferta de atacado (`read_units`); da casa, `faixas: [{rede, n, preco, em}]` no item, por 30 dias.
- **O desconto do item e o cupom**: `own_discount.py` e `own-discount.js`. No item, `desconto: {pct ou valor, rede?, como?}`. O `read_coupon` lê o que está escrito no cupom (pct ou valor, mínimo, produtos); None, só é lembrado. Não se somam: vale o que dá menos. O com valor mínimo, e o em reais sem produto, são da compra toda (`of_order`): saem do total da parada, não do item. `usado` (o dia) tira o cupom da conta; `uma_vez: false`, vale sempre.
- **Não é este**: `not_this.py` e `not-this.js`. No item, `recusados: [{rede, nome, link, em}]`. A busca direta também os pula (`kept_ones`).
- **Aqui eu não compro**: `store_parts.py` e `store-parts.js`, com `lojas.nao_compro: {rede: [a parte ou o que a pessoa escreveu]}`. O preço fica à parte (`a_parte: "nao_compro"` e `parte`).

O histórico, a baixa e o preço máximo do remédio perguntam com `usual=True`: lá vale o preço da loja, sem nada disto.

### A conta da compra

Quanto custa um item, em qual loja, e quanto dá a lista são respondidos num lugar só, igual nos dois lados: `services/shopping_account.py` e `web/helpers/shopping-account.js` (o `tests/test_same_account.py` compara as duas em casas sorteadas).

- **De um item**, `take(book, item)` e `takeOf(it)`: a escolha da pessoa (a loja, o tamanho ou o similar, com o desconto da loja) ou o mais barato do `cheapest.py` para a quantidade pedida. Com um tamanho ou um similar escolhido, a quantidade é 1. Quem usa: a lista resumida, o Agrupar por loja, o Roteiro, o Quanto pagou?, a Conversa, as ferramentas e o sensor.
- **O pacote que compensa** (a `dica` do `bestSize`) nunca entra na conta: é a pergunta do `web/components/pack-offer.js`, e o **Levar** grava a escolha.
- **Da lista**, `itinerary(book)` e `plansOf` com `recommended`: as combinações de até 4 lojas entre as 16 que mais aparecem com bom preço e, sempre, a mais barata de cada item. Acima de 8 mil combinações, a melhor de uma parada a menos ganha mais uma loja.
- **Por loja**, `by_store(book)`: o total da lista em cada loja física; o item com a loja escolhida só conta nela. A melhor loja é sempre uma do Roteiro.
- Na tela, `oneDraw(fn)` faz a conta de cada item uma vez por desenho, e o `computeRoute` fica guardado até a lista, os preços ou as escolhas mudarem.

### Benefícios do clube

`POST /api/clube/beneficios {nome, clube}` (409 com a IA desligada): `club_benefits` chama `call_ai_task("EconomIA: clube <nome>", club_instructions(...), uso="busca")` (tipo `clube` no Uso da IA), confere com `clean_club` (o nome do clube, custo, como entrar, os benefícios com título, a fonte só se `url_ok`; sem clube, `{clube: null, beneficios: []}`) e guarda em `/data/clubes.json` por `store_key(nome)`. `/api/estado` manda `clubes`; na página, `benefitsHtml(c, l)` (ao lado do `clubHtml`, nas lojas com clube ou já procuradas) e `searchBenefits(rid, lote)`; o aberto fica em `CLUB_OPEN`. **Benefícios de todas** (`#benefit-all`, `allBenefits`): `benefitStores()` junta as lojas acompanhadas das abas com clube e os marketplaces de `online.marketplaces`, uma por `storeKey`, menos as procuradas há menos de `BEN_DAYS` (60, o `CLUB_DAYS` do servidor), e chama `searchBenefits(rid, true)` uma de cada vez (sem o aviso nem abrir os benefícios de cada uma; um erro para o lote); `BEN_BATCH.parar` é o **Parar**, e o andamento vai em `#benefit-all-msg`.

### Mercados da região que entregam

`config.online.entrega_km` (na tela, 10, 15, 20, 30, 50 ou o Outro; `delivery_km(cfg)` aceita qualquer número maior que `raio_km`, até 200, e sem escolha usa 15 ou o primeiro pronto maior) e `online.entrega_sim` (nomes confirmados à mão). `region_groceries(cfg)` lê os mercados do mapa (`osm_stores` com `tipos`: primeiro os que têm marca ou site no mapa, depois todos os supermercados e atacados; com chave, `google_markets`, duas Text Search com `locationBias` na distância de entrega, porque o Nearby traz só os 20 mais perto) entre `raio_km` e `entrega_km`, um por rede, sem as redes com loja no raio (`store_category`), e confere a entrega com `testa_entrega(site, cep)`, até 15 sites por busca (`SITES_A_TURN`), os mais perto primeiro (os outros ficam com `espera: true` até a próxima): `testa_site` (robots.txt e a VTEX) e a consulta `/api/checkout/pub/regions` (com vendedor: entrega; vazia: não entrega; sem consulta, bloqueado ou sem site: `atende: None`, com os passos). Guarda em `/data/mercados_regiao.json` por 7 dias (a chave muda com a casa, o raio, a distância e o CEP). Lido no começo da busca, no **Encontrar lojas** e em `POST /api/regiao/atualizar` (a página chama ao ligar o interruptor ou mudar a distância). `apply_region` (no `blend_result`) põe cada um em Online (`regional`, `distancia_km`, `lat`/`lon`, `entrega`, e `entrega.confirmada`); `site_candidates` manda para a busca direta os que o site diz que entregam; `delivery_txt` diz à IA a distância e os que entregam (pelo site ou confirmados). Os que não entregam e não foram confirmados ficam fora das acompanhadas (`nao_entrega` no `followed_networks`; `isTracking` na página), e o raio deles é o de entrega (`radiusOf(id)` na página). Na página: `renderDeliveryKm`, `refreshesRegion`, `deliveryHtml` e `simDelivery`; só a loja do raio da casa esconde o mesmo mercado em Online.

### Ofertas: lojas que aparecem e o Destaque

`isTracking(id)` na página: além de `lojas.ignorar`/`manter` e do raio, na aba Online o marketplace fora de `online.marketplaces` (`mktOf(nome)`) e os mercados da região com `online.mercados_entrega` desligado não contam. Ligar uma dessas lojas em Mais › Lojas (`setFollows`) liga também o marketplace na busca ou os mercados da região; desligar tira o marketplace da busca. 1.153.0: o `marketBrand(id, on)` faz isso na linha da loja, na caixa `data-mkt` e nas Integrações (`markInStores`), e, ao marcar, tira as linhas `onli-…` da loja de `lojas.ignorar` (ficava escondida). Os botões de loja (`renderFilters`) mostram só as lojas com oferta para mostrar (`withOffer`; as escondidas não contam), e somem com menos de 2. As escondidas (`hidden(o)`: perfil, `perfil.nunca` e `ocultas`) ficam fora de `#deals`, no fim, em `#deals-inactive` (`<details class="inactive">` **Escondidas (N)**, recolhido; aberto só até sair do app, em `HIDDEN_OPEN`), com as mesmas ações (`offerAction`); os cupons vencidos (`valido_ate` antes de hoje), em `#tickets-inactive` (**Vencidos (N)**, `OVERDUE_OPEN`). É a regra dos apps da família: inativos no fim, recolhidos, com o nome e a contagem, como as **Inativas (N)** de Mais › Lojas. O **Destaque para você** é um botão: volta o filtro para Todas e rola até a linha (`li[data-oferta]`), que pisca (`.found`).

### CorrerIA (o WhatsApp e qualquer IA com MCP)

O contrato é o mesmo dos outros apps (AGENTS.md do CorrerIA). Com `correria: true` na configuração (**Mais › Configurações ›
Integrações › CorrerIA**, desligado por padrão e sem depender da IA), `publish_to_correria` grava `share/economia/correria.json`
(`OFERTAS_SHARE`, modo 600, de uma vez): `app: "economia"`, `nome`, `assunto`, `versao` (a do `config.yaml`, `VERSION`), `url`
(`http://<nome do contêiner>:8099`; `OFERTAS_URL_INTERNA` troca), `ip_url`, `chave` (própria, em `/data/correria.key`) e
`ferramentas: "/api/integracao/ferramentas"`. Sem `rota`: a conversa fica com a IA do CorrerIA. Grava no `main()` e quando
o PUT `/api/config` liga ou desliga; desligado, o arquivo some. A rota (`Painel._tools`) não passa pelo ingress: vale
a chave (`Authorization: Bearer`, `hmac.compare_digest`) com a opção ligada; senão 401. `GET` → `{instrucoes, ferramentas}`
(`CORRERIA_TOOLS`); `POST {nome, argumentos, pessoa, cliente}` → `{texto}`, 400 `{erro}` (`ToolError`: o que
vale) ou 404. Ferramentas: `lista`, `preco`, `ofertas` (`categoria`, `loja`, `busca`, `limite` até 50; 1.151.0: `ordem`, `so_da_lista`), `cupons` (leitura,
com `followed_networks` e sem as escondidas) e `por_na_lista`, `tirar_da_lista`, `comprei` (`data` até hoje; 1.152.0: `outros` e `total_pago`), que gravam
como a tela (`goesOnList`, `goesToHistory` → `goes_to_history`): o item é achado pelo nome igual ou pelo único que
é aquele nome (`_index_in_list`). Cada gravação guarda a versão anterior, sobe a `rev` com `mudou_por: "CorrerIA"` (a
página avisa "pelo CorrerIA"; a próxima gravação tira): a página
que gravar com a revisão velha recebe 409 com o config de agora e junta ela mesma (`mergeThree`). O último uso fica em `CORRERIA_USAGE` e vai no `/api/estado`
(`correria: {ligada, ultimo}`). `followed_networks` também tira, em Online, o marketplace fora de `online.marketplaces`
(`mkt_id`) e os mercados da região com `mercados_entrega` desligado (a mesma regra da página).

**Memória da IA**: `home_memories()` põe as frases que a casa pediu para a IA lembrar logo depois da guarda `AI_MATERIAL_ONLY` em toda chamada do `call_ai_task` (veja **A IA de cada uso**).

**1.62.0, `ler_arquivo` com `nota: true`**: a foto de uma nota ou cupom de compra (`read_correria_invoice`, `invoice_instructions`, a chamada «EconomIA: ler nota»; na 1.134.1, `task_ai("nota")`): a loja, a data, o total e o preço de cada item, com os que estão na lista (`same_item.closest`); nada fica guardado e a foto sai da pasta de mídia; sem CPF, nome, endereço ou cartão. 1.153.0: a linha diz quantos vieram («Leite integral (3): R$ 15,00», ou os quilos), para o `comprei` achar o preço de um, e o número que a IA manda como texto («43,00») vale.

**1.50.0, `ler_arquivo`**: ferramenta de leitura com `anexo: [image/jpeg, image/png, image/webp]` (o CorrerIA 1.24.0 manda a foto da conversa em `anexo`, fora dos argumentos; `use_tool(..., anexo=)`, `read_correria_file`): roda o `read_list` da página numa leitura só dela (`state.READINGS["correria-…"]`, apagada no fim), com os mesmos limites (até 6 MB), e devolve os itens em texto, marcando os que já estão na lista; nada é gravado. O pedido da rota aceita 12 MB.

**O que só a tela fazia** (a auditoria da tela contra as ferramentas): `opcoes` (leitura: `_tool_options`) e `mudar_opcoes` (`_tool_change_options`: `cep`, `raio_km`, `tipos`, a casa em `perfil`, `opcoes.listas`, `itens_sem_preco`, `encartes_auto`, `lojas_diretas`, `repor`, `sensores`; 1.151.0: `backup_sozinho`; depois de gravar, o `publishes_usage_sensor`, como o PUT `/api/config`; o `integracao.json` é do `write_config`, pelo `check_integration`), `esconder_oferta` (`ocultas`, pelo `idOf` da página), `nunca_mostrar` (`perfil.nunca_produtos`), `clube` (`clubes`), `escolher_loja` (`item.escolha = {rede, q: null, obs: ""}`, o Escolher da tela; `automatico` tira), `apagar_cupom` (`cupons_meus`), `tirar_da_reposicao`, `editar_lista` (`novo_nome`, `recomecar`: `comprados` vazio, `apagar`: tira dos itens e do roteiro) e `fazer_backup` (o `create_backup`, fora do `TOOL_IMPL`). `_rede` da loja): o `apply_daily` roda a mesma ferramenta na configuração da página que gravou com a revisão velha (um erro ali é ignorado). Teste: `test_1_64_o_que_so_a_tela_fazia` no `tests/test_correria.py`.

### Conversa com a IA

1.89.0:
fotos e PDFs juntos, quantos quiser (saiu o «Envie um PDF por vez» do `putFiles` e do
`chat_files`); o `chooseChatFile` com o `multiple` nas Fotos e no Arquivo (fora do app do Android, `haAndroid`); o
`CHAT.fonte` guarda de onde veio o último, e o `[data-chat-mais]` do `renderFiles` (**Adicionar mais**) abre o mesmo; a câmera
da Conversa (`openCam('chat')`) fica aberta: o `CAM.n`, a dica com quantas e o `#barcode-cam-ready`, e fecha sozinha na sexta;
com arquivo e a caixa vazia, o `renderSending` mostra o `#chatMic` (`.chat-speak-2`, «Falar: junto com os arquivos») ao lado do
`#chatEnv`, e o que se fala vai para a caixa, como sempre; com arquivo, o `#chatQ` (o ✨) some.

O `paste` do documento, com a
Conversa aberta (`CHAT.aberto`), sem esperar a IA nem gravar, manda as fotos e os PDFs da área de transferência ao `putFiles`
(o mesmo do clipe; sem fonte antes, o `CHAT.fonte` vira `arquivo`, para o Adicionar mais); sem arquivo,
o texto colado segue para a caixa. Teste: o colar no `tests/e2e/ec_chat.py`.

Ouvindo (`CHAT.voz === 'on'`), o `renderChatMic` esconde o clipe e mostra o `#chatMicX` (Cancelar), que chama o
`toVoiceChat` (o gravador é cancelado e nada vai para a caixa). No Uso da IA, `aiNotes` devolve todos os
provedores das IAs em uso (pelo id e pelo nome) e o `#usage-prov` ganha uma linha de cada: o Gemini no Google AI
Studio (Dashboard › Usage; os créditos, em Billing), o Claude no Claude Console (`/usage` e `/settings/billing`).

`conversar` no `server.py`. A página manda as últimas mensagens, quantas couberem no pedido (a mensagem da IA leva junto
"(Sugeri: …, feito)" com as ações e o que a pessoa fez) e a tela aberta. `chat_context` monta o que a IA vê: data e dia
da semana, tela, casa (`describe_home`), clubes e, com o texto das próprias ferramentas do CorrerIA, a lista, o Roteiro e a Reposição; o
histórico mais comprado fora da lista (15), as ofertas de maior desconto das lojas acompanhadas (`followed_networks`;
15, ou 40 na tela Ofertas; sem as escondidas) e os cupons válidos (confirmados e os do usuário). A IA é sempre uma tarefa
de IA (`conversation_ai`: a de fotos, a de busca ou a opção do add-on, só `ai_task.*`; sem nenhuma, a preferida do HA),
nunca `conversation.*`. Com o `ai/chat_tools.py`, a IA pode responder `{"consultar": [{ferramenta, entrada}]}`: as ferramentas de leitura respondem, e a pergunta vai de novo com isso (até 2 vezes); e sugerir `mudancas` com as de gravar, que o toque faz em `POST /api/chat {fazer}`. A resposta pedida é `{"resposta", "acoes"}`; texto solto também vale como resposta. As ações
(`por_na_lista`, `tirar_da_lista`, `comprei`, `buscar`, `abrir`) passam por `valid_actions`: item da lista pelo nome
normalizado (ou o único que contém o nome), produto novo só se não estiver na lista, tela que existe, sem repetidas.
Todas as que a pessoa pediu entram (`MAX_CHAT_ACTIONS` é só proteção, e o que passa dela é dito na resposta); a página mostra as 6
primeiras (`ACTIONS_SHOWN`), o resto no **Ver mais**, e o **Fazer todas** (`doAllChat`) faz as que faltam com um Salvar só.
Uso contado como `conversa`. **Vale a pena?** (cada oferta, 1.6.0) manda `web: true`: o uso vira `avaliar`, e `conversation_ai(web=True)` prefere a IA de busca (a de fotos depois), sempre só `ai_task.*`; as instruções pedem o veredito (Vale a pena, Depende ou Não vale) com a nota, as avaliações, as reclamações e o preço de costume pela busca na web. A página guarda a conversa no `localStorage` do aparelho (`ofertas-bairro:chat`, 40 mensagens). As perguntas prontas (`renderSug`) são botões em linhas (`.chat-sug-l`, um embaixo do outro, com o ✨ `SVG_GLOW` na frente), como nos outros apps.

### Leitura de fotos

As imagens são gravadas por um instante em `/media/economia` (o add-on mapeia a pasta `media`) e vão para `ai_task.generate_data` como `attachments` (`media-source://media_source/local/economia/...`). O arquivo é apagado depois da resposta.

### Sincronização com a lista do Home Assistant

A cada minuto (e quando o painel volta a ficar visível), o add-on lê a lista escolhida com `todo.get_items`:
item novo pendente entra na Minha lista (`origem: "ha"`); item que passa a concluído registra a compra do dia.
Como no Comprei hoje da tela, ele também recomeça a Reposição do item (`_bought_there`) e avisa o InventarIA
(`inventaria_comprado`, fora da `cfg_lock`; os consumíveis só são lidos quando há uma compra nova). O `de_la` do arquivo da
sincronização guarda o que a compra mudou (`{dia, rep, desde, con, dura_ate}`; a 1.152.0 guardava só o dia), e o item reaberto no
mesmo dia desfaz (`_reopened_there`): a compra sai, a Reposição volta à data de onde contava (a que a pessoa mudou no meio fica) e o
InventarIA recebe `POST /api/integracao/consumiveis/desfazer {nome, dura_ate}`, o Dura até de antes. O InventarIA que não tem essa
rota responde 404, e lá o consumível segue contando de hoje.
No outro sentido, usa `todo.add_item` para itens novos do painel e para os que devem acabar em até um dia.
`config.json` tem `rev`, que sobe a cada gravação; se o painel salvar com uma revisão antiga, o servidor junta as mudanças que vieram do HA antes de gravar.

O servidor só aceita conexões do ingress (`172.30.32.2`). Para testar fora do HA:
`OFERTAS_ALLOW_ALL=1 OFERTAS_DATA=/tmp/ofertas python3 app/server.py`

- 1.58.0 e 1.59.0: `historico_precos` (o documento `precos_dia`), `lojas`, `mudar_loja` (`{rede, ativa, manter}`; 1.153.0: com `mkt`, a loja online sai de `online.marketplaces` e volta, também a que a última busca não trouxe) e `buscar_agora` (o `buscar` ou o `search_items` numa thread, com a mesma trava do `POST /api/buscar`).

## <img src="icons/settings-2.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;config.json

```json
{
  "cep": "01000-000",
  "raio_km": 2,
  "categorias": ["farmacias", "mercados", "petshops"],
  "lojas": {"ignorar": ["drogalua"], "manter": ["vale"], "adicionar": [{"categoria": "mercados", "nome": "Mercado Serra", "site": "https://www.mercadoserra.exemplo/ofertas"}]},
  "lista": [{"produto": "Café torrado e moído · 500 g", "compras": ["2026-09-20", "2026-09-30"]}],
  "perfil": {"adultos": 2, "criancas": 0, "bebes": 0, "pets": {"cachorro": 1, "gato": 0, "outros": 0}, "restricoes": [], "interesses": ["cafe"], "nunca": ["alcool"]},
  "cotidiano": {"mercado": ["sab"], "farmacia": ["qua"], "avisar": "vespera", "estoque": "pouco|normal|bastante"},
  "roteiro": {"paradas": 2, "escopo": "tudo|acabando"},
  "ia": {"busca": "conversation.google_generative_ai", "fotos": "ai_task.google_ai_task"},
  "usar_ia": true,
  "sensores": false,
  "opcoes": {"itens_sem_preco": true, "encartes_auto": true, "lojas_diretas": true},
  "reposicao": [{"id": "r1ab2", "nome": "Filtro de água", "cada": 6, "unidade": "dia|semana|mes", "desde": "2026-11-04", "origem": "cronologia|inventario"}],
  "repor": {"cronologia": false, "inventario": false},
  "clubes": ["merc-serra"],
  "cupons_meus": [{"id": "meu-1", "rede": "farm-azul", "beneficio": "20% em vitamina C", "codigo": null, "valido_ate": "2026-10-24"}],
  "ocultas": ["sol-cerveja-12"]
}
```

O que liga sozinho, e o que a casa escolhe fica:

- `opcoes.casa` e `opcoes.generico` (`SHOWS`, no `restock.py`): o primeiro, com o InventarIA ligado; o segundo, com um remédio com a dose na lista. Quem desliga grava `sem_casa` ou `sem_generico`.
- `correria`: sem escolha gravada, liga quando existe o `share/correria/central.json` (`uses_correria`, no `config.py`). O `false` de antes continua desligado.
- `opcoes.lojas_em_dia` (`up_to_date`, no `routine.py`): ligado de início, a cada 30 dias. O `lojas_cada` e o `ben_cada` só mudam os dias.
- `busca_cada` (`search/on_its_own.py`): os preços sozinhos, de 3 em 3 dias de início, entre 3h e 6h da casa, uma tentativa por dia. A busca é a mesma, com `_sozinha`: para antes da IA, não lê folheto novo e não pergunta ao SerpApi.
- `lojas.corredores` (`matching/aisles.py` e `web/helpers/aisles.js`, com a tabela `matching/aisles.json`): `{loja: [corredores]}`; a chave vazia vale para as lojas sem ordem própria.
- `repor.fora` (`services/days_away.py` e `web/helpers/away.js`): `[{de, ate, origem?}]`, os dias em que ninguém estava em casa. Não contam em nada: o que vence depois anda os dias da viagem, e o ritmo das compras os desconta. O `away.follow_cronologia`, no relógio, lê o `fora: {de, ate}` do `integracao.json` do CronologIA (`null`: não há; sem o campo, nada muda).
- `no-mercado.json` (`services/at_market.py` e `web/screens/at-market.js`): cada compra aberta é uma ida, com a chave do aparelho (`loja|lista`). A tela manda as marcas dela a cada 5 segundos por `POST /api/no-mercado` e recebe a ida inteira: para cada item, vale a marca mais nova. Sai sozinha 12 horas depois da última vez em que alguém esteve nela. O `/api/rev` leva as idas abertas a quem está em casa.
- **Quanto a IA lê** não é um campo: é o conjunto de `folhetos`, `encartes_auto`, `itens_sem_preco` e dos três limites (`READING`, no `options.py`, igual ao `READ_LEVELS` da página). Números que não são de nenhum nível ficam como estão, e a tela diz «Do jeito que vocês escolheram antes». A busca direta nas lojas está sempre ligada.

## <img src="icons/store.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A casa e as lojas dela

- **A marca da casa** (`stores/home_mark.py`): o que uma busca trouxe (`OF_ONE_HOME`: as ofertas, o mapa, os sites testados, as marcas, o Comparar, os folhetos…) é gravado
  com `casa: {cep, lugar}`. O `read_json` só devolve o guardado com a marca da casa de agora, sem a marca; com outra, o valor padrão, como num arquivo que não existe. O
  `write_json` põe a marca; o que foi lido numa casa e gravado depois da mudança continua da antiga (`Kept`). O guardado de antes da marca vale como sendo da casa de agora: o
  `mark_what_is_kept` marca ao ligar e antes de o CEP mudar. Arquivo novo que depende de onde a casa fica entra na `OF_ONE_HOME`. Ficam fora o que a pessoa escreveu e o histórico
  de preços; os combustíveis e as rotas têm a marca deles.
- **A loja conhecida** (`stores/known_stores.py`): todo id de loja sai do `KnownStores.find(nome)`. O nome igual vem primeiro; depois, a mesma loja escrita de outro jeito
  (`same_written`), antes a que a casa configurou; só sem nenhuma nasce um id novo.
- **A casa ainda quer esta loja, e ela está perto?** só se pergunta ao `Followed` (`stores/house_stores.py`), que faz a conta do `followed_networks`. A desligada continua a ser
  do bairro (`stores_around`): senão, voltaria como mercado que entrega.

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;ofertas.json

```json
{
  "versao": 2,
  "gerado_em": "2026-10-19T07:52:00-03:00",
  "proxima_atualizacao": "2026-10-26T07:52:00-03:00",
  "lista": [{"produto": "Desinfetante lavanda", "precos": {"sol": 21.9, "estrela": 17.49},
             "base": {"quantidade": 1, "unidade": "L"},
             "tamanhos": [{"rede": "estrela", "embalagem": "Galão 5 L", "quantidade": 5, "preco": 79.9}]}],
  "categorias": [{
    "id": "mercados", "nome": "Mercados", "singular": "Mercado",
    "redes":   [{"id": "sol", "nome": "Mercado Sol", "curto": "Mercado Sol", "nota": "texto opcional"}],
    "lojas":   [{"rede": "sol", "distancia_km": 0.8, "horario": "Aberto até 22h", "fontes": ["Site", "Encarte"]}],
    "cupons":  [{"rede": "sol", "codigo": "X", "valor": 10, "beneficio": "R$ 10 de desconto", "condicao": "Acima de R$ 100", "valido_ate": "2026-10-31", "status": "confirmado|testar|login"}],
    "ofertas": [{"id": "sol-arroz-5kg", "rede": "sol", "produto": "Arroz branco tipo 1 · 5 kg", "preco_normal": 27.9, "preco_oferta": 21.9,
                 "tipo": "promo|clube|atacado", "unidade": "kg", "condicao": "A partir de 12 unidades", "receita": "tarja|mip", "tags": ["alimentos"]}],
    "contas":  [{"rede": "serra", "libera": "Ofertas ativadas no Clube Serra", "status": "pendente|conectada"}]
  }]
}
```

- `lista[].links`: `{rede: URL}` da página do produto de cada preço; `tamanhos[].fonte` é o link de cada embalagem. Sem link, o painel abre a busca do produto na loja (Mercado Livre, Amazon, Shopee, Magalu) ou no Google.
- `relatorio`: `{categorias: {id: {ok, ofertas, lojas, precos} | {ok: false, erro}}, sem_preco: ["item"], falhas: []}`, da última busca. O registro do add-on mostra, por categoria, quantas lojas, ofertas e preços vieram e quantos foram descartados, e por quê.
- A IA recebe os itens da lista numerados e responde `"item": 1`; o add-on também aceita o nome exato ou parecido. Preço sem link é aceito (`fonte: null`); oferta sem preço "de" vira `tipo: "preco"` (ou `"encarte"`). Preço de loja pode ter `obs` com o produto achado: `{"preco": 32.9, "obs": "Finish 1 kg"}`. A busca direta põe também o `nome` inteiro, quando o `obs` (marca + tamanho) não o traz: é por ele que o odiado é reconhecido.
- `ofertas[].id` precisa ser estável entre semanas: é o que o botão "Não mostrar" guarda.
- `redes[].id` é único entre todas as categorias.
- `lista[].produto` usa o mesmo texto da lista do `config.json`.
- `lista[].base` é o tamanho a que `precos` se refere, em `L`, `kg`, `un` (com `rotulo`, como `"rolo"`) ou `m`. `tamanhos` traz as outras embalagens, com a quantidade total na mesma unidade e o preço do pacote inteiro (online, com `frete` e `prazo_dias`). Ofertas podem ter `tamanho: {quantidade, unidade}` para mostrar o preço por litro ou quilo.
- Se duas categorias usarem bases diferentes para o mesmo item, os preços da segunda viram `tamanhos`.
- Encarte do site: para cada loja em `lojas.adicionar` com `site` (e até `opcoes.encartes_busca`, 2 de início, lojas achadas pela busca com `site` e sem preço), o add-on baixa a página, pega as imagens grandes e PDFs (no Wix pede a versão de 1600 px; no `srcset`, separa só na vírgula com espaço ou depois de "1x"/"480w", porque o endereço do Wix tem vírgulas) e manda para a IA de fotos. Ofertas de encarte têm `encarte: true`, `valido_ate` e podem vir sem `preco_normal` (`tipo: "encarte"`). Lojas ganham `site`, `encarte_auto` ou `site_sem_encarte`.
- Os endereços que vêm das lojas e das páginas (o site, o encarte, o sitemap, as páginas de produto e o VTEX da loja: `download`, `answer_page`, `http_json`) abrem pelo `shared/python/internet.py` (a revisão completa de 9/12): o `checked_ips` resolve o nome e exige `is_global` em todos os endereços, a conexão vai nos IPs conferidos, um de cada vez até um responder (`_connection_on_ips` e `_enable`, desde a 1.144.0; antes, só o primeiro; o nome fica no Host e no certificado), cada redirecionamento passa de novo pela conta (`_Redirects`, só http e https) e o `_SoWeb` recusa file, ftp e data. `OFERTAS_REDE_LOCAL=1` (só nos testes, as lojas falsas em 127.0.0.1) pula a conta. As APIs fixas (ANP, Mercado Livre, Open Food Facts, Google, Brave, Shopee, AliExpress) e os outros apps da família ficam como estão.
- Loja com preço de clube: `precos[rede] = {"preco": 18.49, "clube": 16.99}`. O painel e a exportação usam `clube` só para as redes em `config.clubes`.
- `config.ia.busca` pode ser uma tarefa de IA (`ai_task.*`, chamada com `ai_task.generate_data`) ou um assistente de conversa (`conversation.*`, chamado com `conversation.process`); a leitura de fotos sempre usa tarefa de IA (`config.ia.fotos`).
- Categoria `online`: ofertas têm também `frete`, `prazo_dias`, `vendedor`, `oficial`, `importado` e `unidades`; na `lista`, o preço de um marketplace é um objeto `{"preco", "frete", "prazo_dias", "obs"}`. O painel compara `preco + frete` com o preço das lojas. A conta da compra é uma só, no `price-math.js`, para a Minha lista, o Agora, o Roteiro, o Deixar para depois e o Mandar a lista: o `pricesOf(produto, n)` já vem do mais barato para n unidades (`costOf` e `byCost`; o parecido no fim), e o `orderLines` cobra um frete por loja online, o maior dos itens dela. O `rightOnes` tira o parecido quando há o produto certo. No servidor, a conta mora só no `services/cheapest.py`: o `Prices(cfg, of).ranked(produto, n)` dá as lojas na ordem da tela (o `total` das n unidades, com um frete só; no empate, antes a do bairro; o `parecido` depois dos certos; o `a_parte` no fim), já com o setor do item e o tamanho de sempre, como o `itemOf`; `right_ones` é o `rightOnes`. Usam ele o `list_data` (a lista da IA, a Conversa, o Agora, a planilha, o Relatório), o `totals_by_store`, o `economia_preco`, o `price_drop`, o `note_prices` e o `_medicine_prices`. O `tests/test_same_bill.py` roda a função da tela, no Node, e a do servidor em casas sorteadas: a mesma loja e o mesmo centavo. No texto do `economia_lista`, o primeiro preço é o de **uma** unidade, porque um CorrerIA de antes lê a linha sem saber de quantas é; o total vem numa parte à parte.
- `config.online`: `{"marketplaces": ["mercadolivre", "amazon"], "assinaturas": ["prime", "melimais"]}`. Sem o `marketplaces` (quem não escolheu), valem o Mercado Livre e a Amazon; 1.153.0: a lista vazia é nenhuma (`marked_mkts`). Só com o Online ligado, nada marcado e os mercados que entregam desligados (`no_place_to_fetch`), a busca para com o `NO_ONLINE_STORE`; na página, o `validityError` tira esse erro quando a pessoa marca uma.

### Etiquetas (`tags`) usadas pelo perfil

| Etiqueta | Efeito |
| --- | --- |
| `bebe` | Escondida se o perfil não tem crianças nem bebês. |
| `pet`, `gato`, `cachorro` | Escondida sem pets (`perfil.pets` com zero em tudo), ou se o animal não é o da casa. |
| `lactose`, `gluten`, `carnes`, `acucar` | Escondida pelas restrições (`vegetariano` usa `carnes`). |
| `alcool`, `medicamento`, `maquiagem`, `geriatrico` | Podem ir para "Nunca mostrar". |
| `skincare`, `cafe`, `bucal`, `suplementos`, `limpeza`, `carnes` | Interesses: sobem na lista. |

## <img src="icons/newspaper.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Página de ofertas do site (sem IA)

Para lojas sem busca direta e sem sitemap, `testa_preco_loja` lê a página do site (a de `lojas.adicionar` com o mesmo nome vale mais que a do mapa; sem caminho, a inicial) com `site_offers`: `read_offers_page` respeita o `robots.txt` (`robots.is_allowed` com o caminho), guarda o resultado em `/data/paginas_ofertas.json` por 12 horas e devolve até 3 links do mesmo site com "oferta" ou "promo" no caminho; o primeiro também é lido se a página trouxe menos de 60 produtos. `page_offers` tenta, nesta ordem: `Product` do schema.org (também dentro de `ItemList`/`@graph`, sem os fora de estoque, pelo `produtos_publicados`); dados em `<script>` (`JSON_NAME` + `PRICE_JSON` vizinhos, na ordem em que aparecem; `sellingPrice`/`bestPrice` inteiros em centavos); e o texto (`page_blocks` junta "R$" + "159" + ",90" e marca `<del>/<s>` como riscado; `offers_text` fecha um cartão a cada nome de produto novo, descarta parcelas e frete, e o riscado ou "De R$" vira `preco_normal`). Achou: `como: "ofertas_site"`, com `url` e `nome`. Na busca, `search_offer_pages` (até 8 lojas, logo depois das páginas de produto) passa as ofertas por `prices_by_offer` e devolve a categoria com `_via: "site"` e até 20 ofertas.

A página que abriu sem preço nenhum (`page_browser.lacks_price`) vai ao Leitor de página do CorrerIA (`integrations/page_browser.py`), aqui, no `product_price` e no `read_flyer`: até 10 por hora (`PACE`). O `read` devolve o HTML pronto e o que guardar junto da resposta vazia: nada a mais; `navegador`, com o leitor desligado (`is_stale` a descarta quando ele liga); ou `None`, para não guardar (o limite do dia, ocupado). O HTML pronto passa pelas mesmas leituras e pela mesma validade.

## <img src="icons/scale.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Escolha, economia e preço antigo

- **Escolha:** `lista[i].escolha = {rede, q, obs}`, com `q` nulo para o tamanho de sempre. `chooseButton` vai nos chips das lojas e nas linhas de `bestSize`; `isChoice` compara loja, quantidade (`sameQ`) e nome. `choiceOf(it, p)` acha a opção na busca atual (`pricesOf` ou `sizeOptions`). `choiceBox` mostra "Sua escolha", a mais barata e o Desfazer. `routeItems` troca o `p` do item pela escolha.
- **Economia do item:** `p[1].v - p[0].v`, ou `best.v - dc.porBase` com o tamanho que compensa. `oportunidades` soma a mesma diferença.
- **Preço antigo:** a busca pelo site (`_via: "site"`) devolve na categoria `_buscados` (itens) e `_redes_buscadas`. `blend_result` tira do resultado anterior o preço, o link, o visto e os tamanhos dessas lojas para esses itens antes de juntar o novo, menos os da loja que não respondeu pelo item. `merge_focused` apaga os dois campos antes de gravar.
- **Abas da Lojas:** `ui.lojasAba` (no navegador). Com `STORE_TERM`, todas as categorias aparecem.

## <img src="icons/history.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Histórico da lista

`config.historico` (sem limite): `{produto, compras, saiu}`. `goesToHistory` recebe o que sai da lista (Tirar da lista, Limpar lista) e junta as compras se o item já estava lá; ninguém sai sozinho. `goesOnList(nome)` é usado pelo Adicionar, pelos itens das fotos e pelo toque no histórico: tira do histórico e devolve as compras. O Desfazer do Limpar tira do histórico o que voltou. `renderHist` ordena pelos mais comprados (depois a última compra e a saída), esconde o que já está na lista e filtra pelo que está escrito em `#new-item`; o número no botão é o total.

## <img src="icons/tags.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Categoria da loja nos preços sem IA

`nearby_stores_cat(cfg)` dá `{nome normalizado: categoria}` de todas as lojas físicas do raio (sem o limite de 20 de `lojas_perto`, que é só para o texto da IA) e das cadastradas pelo morador. `store_category(nome, perto)` usa esse mapa (também por `same_store`) e devolve "online" para quem não está nele. `search_catalogs`, `search_sites` (marketplace é sempre online) e `direct_search` (menos as `da_casa`) usam isso no lugar da categoria guardada em `/data/lojas_site.json`. Na troca do preço antigo, `blend_result` também tira o id da mesma loja nas outras categorias (`merc-`, `farm-`, `pets-`, `onli-` + o mesmo slug).

## <img src="icons/map-pin.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Loja sem localização

Na página, `noLocation(l)` (sem `distancia_km` e sem `mapUrl`) tira a loja da aba física em `renderStores` (`group(c, 'local')`). Na aba Online (e na procura pelo nome), as lojas físicas sem localização aparecem em `group(c, 'semLocal')`, "<Categoria> sem localização", junto com as cadastradas que ainda não têm dados. No servidor, `nearby_stores_cat` só conta loja com distância dentro do raio (a cadastrada sem localização não entra), então `store_category` a manda para online. `locate_unlocated(cfg)`, chamado no Encontrar lojas, pergunta ao Google Text Search por "nome cidade" (viés de 20 km na Casa, até 10 consultas), fica com a mais perto de nome parecido (`same_store`) e grava `distancia_km`, `lat`, `lon`, `endereco` e `place_id` na loja; o resultado fica em `/data/locais.json` por 30 dias.

## <img src="icons/map.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Atacarejos no mapa

`GOOGLE_SEARCH["mercados"]` inclui "atacadista". Em `google_scan`, lugar sem tipo de mercado (`GOOGLE_KINDS`) ainda entra se o nome bater com `CASH_AND_CARRY` (atacad…, atacarejo, Assaí, Makro, Komprão), não bater com `WHOLESALE_EXCLUDED` (pisos, embalagens, construção, roupas, bebidas…) e tiver um tipo de `WHOLESALE_KINDS` (wholesaler, warehouse_store, food_store, discount_store). Loja de site com preço que não está entre as lojas perto (`lojas_perto`) continua indo para Online como mercado que entrega.

## <img src="icons/scale.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Peso e volume na VTEX

Em `search_vtex`, item com `measurementUnit` de peso ou volume (kg, g, L, ml) e `unitMultiplier` diferente de 1: `Price` e `ListPrice` são por unidade de medida; o preço da embalagem é `Price × unitMultiplier` e o tamanho é o `unitMultiplier` nessa unidade. Com multiplicador 1 e sem tamanho no nome, o tamanho é 1 kg (ou 1 L).
O carrinho (`simulate_cart`) faz a mesma conta com o que a simulação devolve.

## <img src="icons/shopping-bag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;As compras já feitas

`services/past_purchases.py`: `of_item` (as de um item, com o preço e a loja do `pagos`), `trips` (por dia e loja, do `gastos` e das `compras` de cada item) e `fix_purchase` (corrige ou apaga: o gasto, o preço pago, o dia e a Reposição). O `restore_purchase` desfaz, e o que havia antes fica só na memória. Rota: `/api/compras` (`routes/purchase_routes.py`). Ferramentas: `compras`, `corrigir_compra`, `apagar_compra` e `repetir_compra`. O Foi outro dia é o `purchaseToday(its, lista, dia)` da página, e faz o mesmo que o `comprei` com `data`.

## <img src="icons/shopping-bag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A ida de hoje no Roteiro

A Preparação (`web/screens/route-prep.js`) guarda no aparelho, em `ui.ida`, o que vale só para hoje: `passo` (as lojas do Já vou passar em), `tenho`, `fora` (o que ficou para depois) e `comum` (a embalagem comum). Na configuração ficam `roteiro.listas` (uma ou mais) e `roteiro.como` (`{pessoa: pe|bici|onibus}`). A conta é a mesma dos dois lados: `services/shopping_account.py` (`itinerary` com `via`, `way`, `lists`, `out` e `common`), `services/travel.py` e `services/fits_money.py`; o `tests/test_route_trip.py` compara. A compra sem preço dito fica em `ui.porPagar`. A janela de outro módulo num quadro é o `web/components/other-app.js`. Pôr na agenda manda `nome`, `local`, `caminho` (os minutos de carro), `de=economia` e `abrir=comprar`; o CronologIA lê hoje só o `nome`.

## <img src="icons/link.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Casamento do item com o produto

`matching/another_product.py` guarda as duas regras por família: o que faz de um produto outro com as mesmas palavras (`is_another`: o fresco que virou frito, seco ou em pó; «de banho» contra «de louça»; com contra sem) e os outros nomes do mesmo produto (`as_item`: «Pasta de dente», «Bolacha», «Pap. Hig.»; `other_terms`: o que procurar quando o nome do item não acha nada). Os cenários de `tests/simulation` cobrem as duas.

`PACK_NAME` ("com 12", "c/ 6", "cx com 4") não conta "com 10%", "por cento", "off", "reais" nem "de desconto" como pacote.

Padrão de nome do varejo: tipo + marca + variante + tamanho. `home_list(item, textos)` casa o item com os produtos de uma busca de uma vez; `combines(item, produto)` é o mesmo para um produto só, sem tradução.

- **Tipo:** a primeira palavra do item (`search_words`, sem tamanho e sem palavras vazias) tem de ser o tipo do produto (`head_matches`): estar entre as 3 primeiras palavras do nome, sem números, sem outra palavra de tipo antes (`is_kind`: abre o nome em pelo menos 5 produtos e em metade das vezes que aparece, pelas contas de `stats_vocab`). Se o tipo do item não for palavra de tipo (item que começa pela marca, "Churu atum"), basta estar nas 4 primeiras. `word_matches`: igual ou prefixo de 4+ letras.
- **Outras palavras:** todas (até 3) ou 75% (mais de 3). Cada uma vale se estiver no texto, se for do vocabulário inicial (`EQUIVALENTS` → `FRAGRANCES`) ou, só quando nenhum produto do mesmo tipo na busca usa a palavra (`translates`) e ela não é marca, se o texto tiver uma das `linked(palavra)`.
- **`linked(w)`:** palavras que, nos nomes de produto vistos (`/data/vocabulario.json`: até 80.000 nomes sem tamanho, mais as marcas da VTEX), aparecem junto de w (ou da raiz, "perfumad") pelo menos 3 vezes, com lift ≥ 4, df ≤ 5% e sem ser marca, tipo (primeira palavra em mais de 30% das vezes) ou palavra de menos de 4 letras. As associações ficam em memória e são refeitas quando o vocabulário muda (`write_vocab`, no fim de cada busca e teste).
- **Mais regras do tipo:** em `head_matches`, mesmo quando o tipo do item não é palavra de tipo, produto cuja primeira palavra é um tipo que o item não cita (e o item não começa por marca) fica de fora. Com 4 palavras ou mais, `pi[1]` (a palavra logo depois do tipo) não pode faltar. A associação só conta com palavras do produto que não estão no item.
- **Parecido:** com 3 palavras ou mais, se nenhum produto casa inteiro, `home_list` devolve "parecido" (valor verdadeiro) para o produto a que só falta uma palavra que está em `translates` (nenhum produto do mesmo tipo usa) e não está em `RESTRICTIONS`. Havendo algum casamento inteiro, os parecidos viram `False`. `combines` (um produto só, sem tradução) nunca dá parecido, então o parecido não guarda EAN.
- **De onde vem o vocabulário:** `learn_names` é chamado com os produtos da busca VTEX (nome e marca), os resultados da busca do site e até 40.000 endereços de cada catálogo (sitemap).
- **Busca de novo:** `core_term` (tipo + marcas do item, com o acento que a pessoa escreveu) refaz a busca quando o item inteiro não casa nada, em `search_vtex` (40 resultados) e `site_search`. `search_catalog` filtra antes os endereços com o tipo.
- **EAN:** `search_vtex` devolve `ean`. O candidato que casa firme (`combines`, sem tradução) guarda o EAN em `/data/casados.json` (`store_matched`, até 20 por item). Em qualquer loja VTEX, produto com um desses EANs entra como candidato mesmo com outro nome.

## <img src="icons/store.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Seção da loja

`search_vtex` devolve `secao` (o caminho mais fundo de `categories`, normalizado: "acougue/aves") e `secao_nome` (o último nível, como a loja escreve). `same_section(a, b)`: igual, ou uma dentro da outra.

- **`filter_section(item, loja, cand, eans)`**, na busca direta, depois do casamento:
  1. Entre os casados firmes (`combines`), se algum está numa seção afim do item (`related_section`: o começo de uma palavra do item, `w[:max(4, len-2)]`, abre uma palavra da seção, para "bovina" × "Bovinos"), saem os firmes de seções que não são afins nem aprendidas (menos o EAN conhecido).
  2. As seções dos firmes que ficaram, mais as aprendidas daquela loja (`/data/casados.json` › `secoes[loja]`, até 4), filtram os outros candidatos (parecido, associação). Candidato sem seção passa.
- **`store_matched(item, eans, loja, secoes)`** guarda o EAN e a seção só dos firmes que sobraram.

## <img src="icons/blocks.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Similares

O item com `similares: true` (na lista da config) ganha, na busca direta, `vtex_similar`:

1. A seção mais comum entre os candidatos que casaram, com pelo menos 2 níveis, e a unidade mais comum.
2. A busca por facetas da VTEX (`product_search/category-1/<slug>/category-2/<slug>`, slug como o da loja: minúsculas, sem acento, hífens). Se nenhum produto vier daquela seção, busca pelo nome dela (`secao_nome`).
3. Ficam os produtos da seção (ou de dentro dela), na mesma unidade, que não são candidatos: os 6 mais baratos por unidade (1.28.0: antes, só os 3 que saíam ao menos 2% mais baratos que o melhor candidato; agora a página marca esses).

`build_item(…, similares={rede: [produtos]})` põe `similares` na entrada: rede, nome, preço, quantidade, unidade, fonte. O campo passa por `normalize` (rede vira id), `merge_item` (soma), `blend_result` (guarda os de antes e tira os da loja que acabou de ser consultada) e `item_offers` (um por loja e nome, o mais recente; os 6 mais baratos por unidade).

Página: o **Buscar similares** do pé do cartão (`data-sim`, ao lado do Buscar de novo; só com `lojas_diretas` ou com os similares já ligados, quando vira **Esconder similares**) liga `estado.lista[i].similares`, grava (`salvar` devolve a promessa) e chama `searchItem`; com similares guardados há até 7 dias, mostra esses e não busca. `similarBlock` mostra tudo num `<details>` recolhido como o Comparar tamanhos (**Similares (n)**, aberto depois do toque): primeiro os da medida do item, do mais barato por unidade; os que saem ao menos 2% mais baratos que o melhor preço ganham `li.conta` e a contagem ("2 saem mais em conta que o item.").

**Pelo histórico**: `goesToHistory` (e `goes_to_history` no servidor) guarda `similares: true` na entrada do histórico, e `goesOnList` (e o `economia_por_na_lista`) devolve o item com ela; `saved_similar` manda também os do histórico, para o item que volta já mostrar os guardados.

**Pôr na lista e Trocar por este**: embaixo de cada similar (`.yes-actions`, com o ✓ na mesma linha). `data-simpor` chama `goesOnList(nome)` (respeita `canPut`); `data-simtroca` troca `produto` do item pelo nome do similar, tira `escolha`, `similares` e `ean`, leva o nome de antes ao histórico (`goesToHistory`, com as compras) e troca o `norm` nos `comprados` das listas. Os dois recusam um nome que já está na lista. O nome do similar quebra em mais de uma linha (`overflow-wrap:anywhere`), e `.i-detail`, `.i-size` e `.size-list` têm `min-width:0`: o nome numa linha só empurrava o cartão para fora.

**Guardados**: `save_similar_items` (a cada `blend_result` e busca completa) põe os similares de cada item em `/data/similares.json` (`{norm(produto): {produto, em, itens}}`; os mesmos de antes ficam com a data de quando foram achados) e `/api/estado` manda `similares` (`saved_similar`: `{nome do item na lista: {em, itens}}`). Sem similares na última busca, `similarTo` usa os guardados e o grupo diz "Da busca de dd/mm". A escolha de um similar é `{rede, q, obs: nome, sim: true}`; `isChoice` ignora essas escolhas, e `choiceOf` resolve o similar por loja e nome (`isYes`).

## <img src="icons/git-fork.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;"ou" no item

`alternatives(item)` divide em " ou ". `home_list` casa com cada lado e junta (True > parecido > False); `combines` herda. A busca direta e a busca do site buscam cada lado (`uniques` tira os repetidos pelo link). `search_catalog` aceita o tipo de qualquer lado. "ou" entrou em `EMPTY_SEARCHES`.

## <img src="icons/pencil.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Correção de digitação

`fix_word(w)`, no jeito do SymSpell:

- **Quando corrige:** com 150 nomes ou mais no vocabulário, palavra de 4 letras ou mais, só letras, que nenhum nome visto usa (`df`) e que não é marca.
- **Índice:** cada palavra com `df ≥ 2` e cada versão dela sem uma letra (`_erasers1`), refeito quando o vocabulário muda (`corr_de` é o `stats`).
- **Escolha:** os candidatos são os que dividem alguma versão sem uma letra com a palavra digitada. Vale a de menor distância Damerau-Levenshtein (`_distance`, até 1 com até 5 letras, até 2 acima), desempatando pela mais usada.

`fix_text(t)` corrige cada palavra (menos `EMPTY_SEARCHES` e unidades) e escreve com o acento das lojas (`vocab()["formas"]`, aprendido em `learn_names` e guardado em `/data/vocabulario.json`) e com a maiúscula de quem escreveu.

Onde é usado:

- `GET /api/corrigir?texto=`: o "Quis dizer…?" da página ao adicionar.
- `relatorio.sugestoes`: os itens sem preço, em `blend_result` e na busca completa.
- `direct_search` e `search_sites`: tentam o nome corrigido quando o escrito não casa nada.

## <img src="icons/list-checks.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Quantidade e listas prontas

- **Quantidade**: `lista[].qtd` (2 a 99; sem o campo, 1). `qtyOf(it)` na página; `timesOf(it, es)` dá 1 quando a escolha é uma embalagem ou um similar. Multiplica o preço do cartão, a economia, o cupom (`oportunidades`), o roteiro (`routeItems` põe `n` em cada item; `ratesPlan`, `economiaPlan`) e a duração no melhor tamanho (`lasts(Q) = Q / (q0 × N) × ritmo`). No servidor, `item_qty`; vai como `quantidade` no `list_data` (Exportar, Conversa, CorrerIA) e volta no Importar (coluna Quantidade).
- **Listas prontas** (`opcoes.listas`, desligado de começo; sem ela, a `nova_lista` e a `editar_lista` saem das ferramentas e recusam): `listas: [{id, nome, icone?, comprados}]`, `lista[].listas: [id]` e `roteiro.listas: [id]` (1.23.0: uma só, no `.seg` `#route-lists`; 1.25.1: sem Todas, `routeList()`: a guardada, senão a lista aberta, senão a primeira), no config.json. A lista aberta é do aparelho (`ui.listaAtual`). `inCurrentList(it)` filtra a Minha lista e o cupom (`oportunidades`, e `computeRoute(true)` para o roteiro do cupom); o Roteiro usa `roteiro.listas`. `goesOnList` põe o item novo na lista aberta. Apagar uma lista tira o id dos itens e do roteiro.
- **Nenhuma**: com as listas ligadas não há "Todas". `ui.listaAtual = ''` é Nenhuma, os itens sem `listas`; `inList(it, id)` vale para os dois (`''` ou `NONE_OF_THEM` = sem lista). No roteiro, `roteiro.listas` aceita `NONE_OF_THEM` (`'_nenhuma'`, que nunca é o id de uma lista: os ids têm o sufixo `-xxxx`); vazio = todas (as listas e Nenhuma), e o toque nunca deixa vazio. O Limpar lista, em Nenhuma, tira só os itens dela.
- **Sempre numa lista**: `hasNone()` (algum item sem `listas`); `currentList()` é a guardada, ou Nenhuma ('') enquanto `hasNone()`, ou a primeira lista; a barra e o `routeIds()` só mostram Nenhuma com item; `canPut()` (listas desligadas, ou uma lista no `addList()`; 1.108.0: sem lista nenhuma, o `openAdd` não abre o Novo item e o aviso diz o `byBlocked()`: Crie uma lista / Abra uma lista); `goesOnList` devolve `null` sem lista aberta e a Conversa e o Adicionar à lista da IA avisam. O Mover não tem mais Nenhuma como destino; o tirar desta lista, sem outra lista, manda o item para o histórico. Os itens não têm mais os botões das listas (`linhaListas` saiu). No servidor, o `economia_por_na_lista` do CorrerIA pede `lista` (o nome; com uma lista só, ela) e, sem lista nenhuma, diz para criar uma no app; o item que já existe entra na lista pedida; o `economia_lista` diz em qual lista está cada item.
- **Lista fixa**: `listas[].comprados` são os `norm(produto)` marcados nesta rodada. O Comprei hoje, com uma lista aberta, grava a data em `compras` e marca o item; `bought(it, id)` e `toBuy(it)` (a lista aberta sem os comprados) alimentam o cupom (`oportunidades`; 1.153.0: sem economia para somar, o `couponWithoutValue` diz o motivo) e o `routeItems`. `renderBought` mostra **Comprados (n)** (`#wish-bought`, `<details class="inactive">`, aberto em `BOUGHT_OPEN` só até sair) com Desmarcar (`data-descomprar`); **Começar de novo** (`data-lrecomecar`) zera os `comprados`. Numa lista não há Limpar lista.
- **Ícone**: `listas[].icone`, um dos 12 de `LIST_ICONS` (o resto é descartado ao ler); `listLabel(id)` põe o ícone na frente do nome nos botões (a barra, o item, o Roteiro e o Mover para); as mensagens ficam só com o nome. No formulário (Criar ou Editar, `LIST_ED.icone`), um toque escolhe e um segundo tira.
- **Mover itens**: `LIST_ED = {mover: de, alvo, sel}`; os destinos são as outras listas (`moveTargets`). Mover tira o id `de` do item e põe o `alvo`.

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Preço online sem Online

`price_category` devolve `None` para um preço online (categoria `online`, `frete` ou marketplace) quando a categoria Online não está na busca; antes ia para a primeira categoria física. (A Compra rápida, de 1.16.0 a 1.25, saiu na 1.26.0: as listas prontas fazem esse papel.)

## <img src="icons/search.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sugestões ao digitar

`name_suggestions(q, limite=8)` (rota `GET /api/sugestoes?q=`) tira do vocabulário os nomes genéricos que começam pelo texto:

- **Índice:** os nomes pela primeira palavra (`_by_first`), refeito quando o vocabulário muda (`prim_de` é o `stats`).
- **Completa e estende:** a última palavra digitada pode estar pela metade ("sab" → sabonete, sabao); o nome ganha uma palavra, passando pelas de ligação (`LINKS_SUG`: "sabao em" → "sabao em po").
- **Corta:** na marca (`vocab()["marcas"]`; desde a 1.12.0 também as de 2 e 3 palavras, "tio zeca"), na embalagem (`PACKAGING_SUG`) e em palavra de uma letra; completar a palavra digitada com uma marca, não.
- **Ordem:** pelo número de nomes vistos, no mínimo 2 (um nome visto uma vez pode ser estranho); o empate, em ordem alfabética.
- **Escrita:** com o acento das lojas (`formas`, ou `SHORT_SUGGESTIONS` para as palavras de menos de 4 letras: pó, chá, pão) e a primeira letra maiúscula.

Na página, `SUG_SOURCES.itens` junta o histórico (`historyOrder`, sem o que já está na lista; com o Histórico aberto, só as das lojas) e as do servidor, guardadas por texto (`SUG_NAMES`, até 60): enquanto a resposta não vem, valem as do começo do texto. O pedido espera 180 ms sem digitar e só sai do que a pessoa digitou (`isTrusted`). A lista entra depois da linha do campo (`.row-form`) e rola até aparecer inteira acima da barra de baixo.

## <img src="icons/scan-barcode.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Código de barras

- **Leitura na página:** `readPhotoCode` usa o `BarcodeDetector` do navegador quando existe, com os formatos do `gs1.js`: o EAN, o UPC-A, o GS1-128, o QR Code e o DataMatrix. `gs1.best` tira o EAN de tudo o que o leitor achou na imagem, e o QR Code de propaganda fica de fora; o campo dos números aceita também o texto ou o endereço do código (`gs1.read`). Sem ele, `decodeEAN`:
  - **Linhas:** a foto em 1100, 640 e 2200 px no lado maior, com 16 linhas deitadas e 16 em pé (média de 3 pixels), nos dois sentidos.
  - **Barras:** limiar local (meio entre o mínimo e o máximo numa janela de 1/14 da linha), depois as larguras das corridas.
  - **Leitura:** em `eanRuns`, guarda de 3 com zona clara antes, 6 dígitos L/G (a paridade dá o 1º dígito), guarda central de 5, 6 dígitos R, guarda final. O EAN-8 tem 4 dígitos de cada lado.
  - **Aceite:** o dígito é o padrão de menor distância nas larguras normalizadas para 7 módulos (até 1,6). O código vale com dígito verificador certo e com 2 linhas concordando, ou se for a única leitura.
- **Produto:** `GET /api/produto-por-codigo?ean=` (`product_by_ean`) valida o dígito, transforma UPC-A em EAN-13 e recusa código de circulação restrita (13 dígitos começando com 2). Procura primeiro em `search_vtex(loja, ean)` nas lojas diretas (fixas primeiro), aceitando só o produto com `ean` igual. Depois tenta as quatro bases abertas pelo `shared/python/open_facts.py`, igual no InventarIA: um pedido só, com `product_type=all`. O endereço, com a versão da API, é o `open_food_facts` da `service-addresses.json` (`OFERTAS_OFF` nos testes). As leituras por minuto de cada casa são o `open_facts.por_minuto` da `service-limits.json`: um terço daqui e dois do InventarIA (`SHARES`). «Não está lá» (`{}`) e «ninguém respondeu» (`NoAnswer`) são diferentes: só o primeiro fica guardado. As três que não são de comida nunca contam no aviso de alergia (o `comida` do `alergia.ficha`). `na_lista` diz se o código já é de um item (`ean` na config ou `/data/casados.json`).
- **Item:** o item da lista ganha `ean`, também no histórico. `list_eans` guarda esse código em `/data/casados.json` no começo da busca direta. Se a busca pelo nome não traz um produto com esse código, `search_vtex(loja, ean, 5)` traz.

## <img src="icons/tags.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Previsor de categorias do Mercado Livre

`GET /sites/MLB/domain_discovery/search?limit=3&q=` com `Authorization: Bearer`. O token vem do OAuth do app da pessoa:

- **Autorização:** `ML_AUTH` (`auth.mercadolivre.com.br/authorization?response_type=code&client_id&redirect_uri`).
- **Código:** a pessoa cola o endereço de volta. `ml_connect` tira o `code=` e troca em `POST /oauth/token` (`authorization_code`).
- **Renovação:** `ml_token` renova com `refresh_token`, que o Mercado Livre troca a cada uso. Com `invalid_grant` ou `invalid_client`, apaga o acesso e pede para autorizar de novo.
- **Cache:** `ml_predict(titulo)` guarda `[{d, c, n}]` (domínio, categoria, nome) em `/data/categorias_ml.json` por 90 dias, até 8.000 nomes. Grava junto com o vocabulário (`write_ml` em `write_vocab`).
- **Limites:** no máximo `ML_PER_HOUR` (400) consultas novas por hora. Com 429, pausa de 10 minutos.

`check_ml(item, nomes)`: o alvo são o domínio e a categoria das 3 previsões de cada lado do item. Cada produto vale True se a 1ª previsão dele está no alvo, False se não está, None sem resposta. `filter_ml` (no começo de `build_item`, então vale para todas as fontes sem IA) só tira os False quando há pelo menos um True, e nunca tira o EAN conhecido do item.

Rotas:

- `GET /api/integracoes` › `ml`: `app_id`, `tem_senha`, `url_retorno`, `conectado`, `autorizar`, `erro`.
- `PUT {"ml": {app_id, secret, url_retorno}}` (`null` apaga). Mudar a URL ou a chave pede nova autorização.
- `POST /api/integracoes/ml/conectar {"codigo"}`.
- `POST /api/integracoes/testar {"servico": "ml"}`: classifica uma carne moída e um hambúrguer.

## <img src="icons/award.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Clube em cada loja

A seção "Clubes e cupons do app" virou só "Cupons do app"; o clube fica na linha de cada loja física (`clubHtml`). `clubOf` decide o rótulo: o nome do clube conferido (`CLUBS`, da tabela `suggested-names`, pelas palavras do nome da rede), `null` para clube só de pontos ou cartão (na tabela, sem `nome`; sem botão, a não ser que já esteja marcado), "Tem clube" quando a busca com IA marcou a loja (`contas` da categoria ou "Clube" nas fontes) e "Adicionar clube" nas outras. O toque liga e desliga a rede em `config.clubes` (o mesmo campo de antes). `instructions_for` diz à IA de quais lojas daquela categoria o morador é sócio, para ela trazer o `preco_clube`.

## <img src="icons/store.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Rede sem loja

`apply_map` tira lojas que só vieram do mapa e são de outra categoria (pet shop nas farmácias) e lojas duplicadas, mas a rede fica em `redes`, às vezes com ofertas. Na página, `isTracking` de uma rede sem loja numa categoria física segue a loja de mesmo nome da categoria (`TWIN_ONE`, por `storeKey`), ou fica de fora; assim a rede não aparece nos filtros nem nas ofertas da tela Ofertas. `list_data` faz o mesmo no servidor. O botão **Encontrar lojas** também está em Mais › Lojas (`locateStores`, com a mensagem em `#stores-find-msg`).

## <img src="icons/clipboard-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Teste das lojas online

`POST /api/lojas-mapa/testar-loja` aceita `categoria: "online"`. `rede` é o id da rede da última busca ou `mkt:{id}` para um marketplace escolhido que ainda não tem loja (`MARKETPLACES`, do `stores/store_list.py`, que vem da tabela `stores.json`). `probe_store` acha o marketplace pelo nome (`mkt_id`, também "Magazine Luiza" → `magalu`) e chama `testa_marketplace`: Shopee pela Open API de afiliados (`shopee_products("café 500 g")`, `como: "api"`), depois `testa_site` no domínio de `MKT_SITES` e `site_search` com "café". Busca que funcionou vai para `/data/lojas_site.json` com `marketplace: true` e entra em `search_sites`; `search_catalogs` pula marketplace (`marketplace` ou `is_marketplace`), porque o sitemap deles tem milhões de páginas. O resultado fica em `fontes_preco.json["online"]` pelo nome e também em `mkt:{id}`; `mark_sources` copia os `mkt:` para `fontes_mkt` da categoria Online, que a página usa nas linhas de marketplace sem loja. Rede regional (mercado que entrega) usa `testa_preco_loja` com a categoria Online.

Na página, as linhas de marketplace têm a mesma forma das redes (caixa `data-mkt`, "Entrega no seu CEP", Site, App, `sourceHtml`/`onlineSource` + `testButton`); desmarcar mexe em `online.marketplaces` e a linha vai para Inativas. O campo **Procurar loja na lista** (`STORE_TERM`, pelo `norm` do nome, não fica guardado) filtra redes, marketplaces e lojas adicionadas, abre as Inativas e esconde as categorias sem resultado. O filtro **Só sem fonte de preço** (`ui.soSemFonte`, guardado no navegador) usa `noSource`: teste `nenhum`, ou `ia` com a IA desligada, ou "Sem preços" (`noPrices`); online sem teste conta como sem fonte quando a IA está desligada (menos a Shopee com a API). As lojas adicionadas à mão, ainda sem teste, somem com o filtro ligado.

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Meta tags de produto (Magazord)

`page_price` e `page_offers` leem primeiro o que a página publica para os buscadores, pelo `shared/python/published_price.py`, o mesmo das Páginas vigiadas do CorrerIA: o JSON-LD, o schema.org nas marcas (`itemprop`) e as meta tags `product:price:amount`, `product:sale_price:amount`, `og:price:amount` e `og:price`, a menor. Com mais de um produto, `of_page` fica com o que o título diz; sem isso, nenhum. O produto relacionado, o riscado (`ListPrice`, `<del>`) e a parcela não entram. O que se adivinha pelo texto e pelos dados da página só entra com menos de 3 publicados, e nunca com o nome de um deles (`mesmo_produto`).

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Catálogos Ofertas

O `leitor` `catalogosofertas` da tabela `flyer-sites` (`flyers/flyer_sites.py`: a conferência, os endereços e o padrão das imagens). Página da loja: `/lojas/{slug}/ofertas-catalogos`; os folhetos são os links `/vista/ofertas/{nome}-{id}` cujo nome contém o slug da loja (os "encartes parecidos" de outras redes ficam de fora), com a validade "30 out. até 10 nov." (`month_date_range`). Na página do encarte, a validade também vem da descrição ("30-10-2026 … 10-11-2026", `DATE_RANGE_DASH`) e as páginas são as imagens `/assets/uploads/flyers/{id}/{tamanho}/{nome}-{página}-{n}-{hash}.webp` (o `imagens` da tabela), que a página só traz em `260x270WebP`. `large_pages` troca a pasta de tamanho pelos candidatos do `tamanhos` da tabela, baixa a primeira página de cada um e mede a largura pelo cabeçalho (`image_size`: WebP VP8/VP8L/VP8X, PNG, JPEG); vale o maior com pelo menos 700 px. O resultado fica em `/data/catalogos_tamanho.json` por 30 dias (sem nenhum: tenta de novo em 7 dias, e o folheto fica com `pequeno: true`, sem ir para a IA). `aggreg_allows` lê o `robots.txt` do site e do servidor de imagens uma vez por dia (regras de `User-agent: *`) e não abre o que for proibido.

`find_flyers` pede as páginas com `answer_page` (cabeçalho `Accept` de navegador e um `CookieJar` em memória, para os cookies que o site manda nos redirecionamentos) e tenta os slugs do mais comprido para o mais curto (`droga-raia` antes de `droga`). Página com menos de 3 KB que só redireciona (`redirects_to`: meta refresh ou `location` em JS, no mesmo site) é seguida uma vez; redirecionamento para um caminho sem o nome da loja (a página inicial, por exemplo) conta como "não tem a loja". `asks_robot` reconhece verificação de robô pelos cabeçalhos (`x-amzn-waf-action`, `cf-mitigated: challenge`), por marcas fortes em qualquer página (título "Just a moment", `cf_chl_opt`, DataDome, PerimeterX) e por marcas fracas só em páginas com menos de 20 KB (`challenge-platform`, `awswaf`, Imperva, captcha, cookie posto em JS), porque páginas normais atrás do Cloudflare também carregam o script de `challenge-platform`. O motivo no diagnóstico vem só da página com o nome inteiro; página com menos de 2 KB vira "veio vazia (código, bytes, servidor)" e o começo dela vai para o log. Na página do encarte, a mesma página em JPEG e WebP fica com a WebP.

## <img src="icons/newspaper.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Portafolhetos e sinais de conteúdo

`portafolhetos` usa `leitor: "kimbino"`: mesma estrutura de páginas (`/{loja}/` e `/{loja}/{nome}-{data}-{id}/`) e imagens no thumbor do `leafletscdn.com` (os domínios vêm do `imagens` da tabela). Ordem: Kimbino, Seus Folhetos, Portafolhetos, Catálogos Ofertas. `aggreg_allows` vale para todos: página da loja, página do folheto e primeira imagem (servidor de imagens). Uma linha `Content-Signal: … ai-input=no` no robots.txt bloqueia o site inteiro (o folheto iria para a IA); `ai-train=no` não muda nada.

## <img src="icons/instagram.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Instagram (Business Discovery)

`segredos.instagram = {token, ig_id, usuario}`. `testar_instagram` acha a conta profissional pela chave (`GET me/accounts?fields=instagram_business_account{id,username}`), guarda `ig_id` e testa `GET {ig_id}?fields=business_discovery.username(instagram){username,media_count}`; a validade vem de `debug_token` (`expires_at` 0 = não vence). Base `GRAPH` (`OFERTAS_GRAPH`, padrão `https://graph.facebook.com/{v}`, com a versão da tabela `api-versions`). Erros: 190 chave vencida; 4/17/32/613 limite; 110 ou subcódigo 2207013 conta não comercial; 10/200 permissões.

Lojas com Instagram (`instagram_stores`): `lojas.adicionar` com site do Instagram ou `@usuario` (a página converte para URL) e lojas das categorias com `social` do Instagram (`insta_handle`), dentro da distância ou mantidas. `insta_posts` pede `business_discovery.username(x){media.limit(12){id,caption,media_type,media_url,permalink,timestamp,children{media_type,media_url}}}` e guarda 12 horas em `instagram.json › contas`. `flyer_posts`: imagem ou carrossel dos últimos `INSTA_DAYS` (8) com legenda de oferta (`OFFER_CAPTION`), com todas as imagens. `search_instagram` (no fim de `search_scripts`, pula lojas que já têm preço pelo site) usa o que já foi lido e, com IA e `ler`, lê até `MAX_NEW_INSTA` (3) posts novos por busca com `flyer_instructions` + a legenda; guarda em `instagram.json › lidos[id]` com `ate` (validade do encarte, ou 7 dias depois do post), `r` nulo quando não tinha ofertas ou já venceu. O resultado passa por `flyer_result` e a loja ganha `fontes: ["Instagram"]`, `instagram` (link do post) e `instagram_ate`.

Preço do encarte: o `vistos[loja]` e o outro tamanho levam o `ate`, e o `search/flyer_prices.py` tira o que passou em toda leitura (`without_disliked`, `Prices`, `_prices_of`; na página, o `withoutExpired`); o guardado sem o dia usa o `folheto_ate` ou o `instagram_ate` da loja.

Encarte vencido: `read_flyer` recusa quando a validade lida já passou; `read_offers_page` descarta as ofertas quando o texto da página diz "válidas … dd/mm/aa" e todas as datas já passaram. `mark_sources` troca `folheto_novo`/`instagram_novo` por `folheto`/`instagram` quando a busca já leu.

## <img src="icons/clipboard-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Testar agora (uma loja)

`POST /api/lojas-mapa/testar-loja {"categoria", "rede"}` começa `probe_store` numa thread (409 se já houver teste rodando) e a página acompanha por `GET /api/lojas-mapa/teste` (o mesmo `PROBE` do Encontrar lojas, com `total: 1`). `testa_preco_loja(..., force=True)` testa o site de novo (menos as lojas fixas), lê a página de ofertas e o Instagram sem o cache de 12 horas e apaga a memória de "não tem" dos sites de encartes para essa loja; a lista de produtos do site (sitemap) continua com o cache de um dia. O resultado vai para `/data/fontes_preco.json` e para o documento `ofertas` (`mark_sources`).

## <img src="icons/users.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Lojas repetidas

`store_key` ignora o que vem depois de " - ", " – " ou " | " (filial, bairro ou cidade), a não ser que antes do traço só haja palavras genéricas. `same_place`: até 150 m e `difflib.SequenceMatcher` ≥ 0,8 entre as chaves (erro de digitação). Vale na junção do mapa (OpenStreetMap + Google) e no `apply_map`, que também renomeia a rede para o nome do Google quando o casamento foi por lugar e tira as lojas só do mapa repetidas (fica a de mais fontes). Na página, o Online esconde o mercado regional cuja chave existe numa categoria física.

## <img src="icons/search.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Busca do site

`site_search(origem, info, termo)`: tenta os modelos de `SITE_SEARCHES` (`/pesquisa?terms={}`, `/busca?q={}`, `/search?q={}`…), só os permitidos por `robots.is_allowed`, e lê o resultado com `page_offers`, ficando com os produtos que `combines` com o termo. O modelo que funcionou fica em `lojas_site.json › {origem}.busca`; sem nenhum, `sem_busca` (tenta de novo em 7 dias, ou no Testar agora). No teste de preço vem antes da lista de produtos (sitemap), que é pesada: `como: "busca_site"`. Na busca, `search_sites` (até `MAX_SEARCH_SITES` lojas e `SITE_SEARCH_ITEMS` itens, 0,4 s entre pedidos) monta os preços com `build_item`; loja fora do raio vai para Online com frete no carrinho.

Agropecuárias: `OSM_KINDS.petshops` inclui `shop=agrarian`; `GOOGLE_SEARCH.petshops` inclui "agropecuária" e aceita o lugar sem o tipo `pet_store` quando o nome tem "agro" ou "ração" (`AGRO`).

## <img src="icons/store.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Site das lojas pela IA

`sites_by_ai(cfg, lojas)`: as lojas acompanhadas sem site por nenhum caminho (`without_site`: informado em `lojas.adicionar`, `site` do mapa ou `network_site`) vão numa pergunta só para a IA de busca (`site_instructions`, até 15), que devolve `{"lojas": [{"n", "site"}]}`. Só entra site de verdade (`site_store`: sem rede social, WhatsApp, iFood…). Fica em `/data/sites_ia.json` por 30 dias, por nome normalizado, também o `null`. O `probe_stores` (Encontrar lojas) e o `probe_store` (Testar agora) passam o site como `_site_ia` para `testa_preco_loja`, que guarda `site_url` no resultado; `mark_sources` põe esse site na loja.

`page_price` sem schema.org nem `product:price:amount`: pega o título (og:title, h1 ou title) e o produto de `embedded_offers_json` + `offers_text` com `SequenceMatcher` ≥ 0,6 contra ele; página com "esgotado", "indisponível" ou "avise-me" não conta. No teste de preço, sem o item de exemplo nas páginas do sitemap, testa 3 outros produtos.

## <img src="icons/search.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Brave Search

`segredos.brave.key`. `brave_search` chama `GET {OFERTAS_BRAVE}?q=&country={o da casa}&search_lang=pt-br&count=10` com `X-Subscription-Token` (401/403/422 = chave recusada; o 422 que reclama do `country` pergunta de novo com `ALL`, 402 = acabou o crédito, 429 = limite). O limite do mês vem dos cabeçalhos (`brave_month_quota`); o plano de hoje não tem, e a tela só conta as buscas feitas. `site_via_brave(nome, cidade)` busca "nome cidade" e fica com o primeiro resultado que não está em `store_list.GUIDES` (redes sociais, guias, CNPJ, marketplaces, apps de entrega, sites de encartes, gov.br…), passa em `site_store` e tem no endereço ou no título uma palavra do nome (`store_key`, 4 letras ou mais, sem palavras genéricas nem a cidade; nome só genérico não busca). `sites_by_ai` usa o Brave primeiro (até 15 lojas, 1,1 s entre buscas, `via: "brave"`) e a IA para as que ficaram sem site e ainda não passaram por ela (`via: "ia"`). `force` (Testar agora) ignora os 30 dias.

## <img src="icons/type.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Textos que dependem de uma opção ou integração

A tela só diz que algo vai acontecer quando a opção ou a integração que faz isso está ligada:

- **Ordem da busca** (fim de Mais › Lojas): além de `only-ai`/`only-no-ai` (Usar IA), as etapas têm `only-direct` (site da loja,
  busca do site, páginas de produto, página de ofertas: `opcoes.lojas_diretas`), `only-leaflets` (folheto da semana,
  Instagram e folhetos já lidos: `opcoes.folhetos`, que `search_flyers` e `search_instagram` conferem) e `only-items`
  (`opcoes.itens_sem_preco`). `renderStages` põe `no-direct`, `no-leaflets` e `no-items` no `<html>`.
- **Similares e código de barras**: só a busca direta traz similares (`vtex_similar`) e usa o código do item
  (`list_eans`). Com `lojas_diretas` desligada, o cartão não tem o Buscar similares, `similarBlock` diz que ela está desligada e o
  item posto pelo código não promete ser achado nas lojas.
- **Integrações**: `loadsShopee` guarda a resposta de `/api/integracoes` em `INTEG`, e `renderIntegSt` (também ao mudar
  Usar IA) escreve o estado do Instagram e da Shopee. Instagram: "os encartes … entram na busca" só com IA e
  `opcoes.folhetos`. Shopee ligada: "os preços vêm direto da Shopee" só com a aba Online (`search_shopee` só roda com
  `online` nas categorias); desligada: "entra pela busca com IA" só com IA, a aba Online e `shopee` em
  `online.marketplaces` (`online_mkts`).
- **Lista do Home Assistant**: `#syncDesc` só com `sync.ativo` (sem lista, `sync_list` não faz nada). Mais de 3 itens sumidos de lá de uma vez, e mais da metade, só saem daqui
  depois de `MANY_GONE_WAIT` segundos sem voltar (`_gone_for_sure`).
- **Compras online** (`#onlineSec`): só com `online` em `estado.categorias`.
- **Loja adicionada à mão**: com `usar_ia: false`, nem o encarte do site (`read_flyer`) nem o nome (no pedido da IA)
  entram na busca; a linha diz só "Adicionada por você" e o Adicionar, "adicionada".
- **Como foi testado**: `ai_step(cfg, barrado, de)` é o último passo quando só sobra a IA. `barrado` = o site barra programas (`bloqueio` ou `robots.txt` que proíbe): com IA, "✓ O preço desta loja vem da busca na web da IA, que pesquisa em seu nome"; sem barrar, "Preço só pela busca na web com IA."; sem IA, «Não há de onde tirar o preço». No bloqueio, o passo do site não promete "Tento de novo amanhã" (o teste repete no dia seguinte do mesmo jeito). Na página, o selo é **Preço pela busca da IA**, e sem IA, **Sem fonte de preço**.
- `who_reads(cfg, o_que)` fecha o passo do folheto ou do post novo: sem IA, "precisa da IA"; com IA e
  Folhetos desligados, "Folhetos desligados em Mais › Configurações › Opções"; só com os dois, "a IA lê na próxima busca".
- **Avisar no celular**: fora da tela enquanto o aviso no celular não existe; `cotidiano.avisar` continua na config.

## <img src="icons/rotate-cw.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Reposição

O que se compra de tempos em tempos. Tudo na página (a configuração inteira vai para `PUT /api/config`, como a lista):

- **Dados** (`normalizes`): `reposicao: [{id, nome, cada (1 a 365), unidade: dia|semana|mes, desde: AAAA-MM-DD, origem?: cronologia|inventario}]`
  e `repor: {cronologia, inventario}` (as chaves de Opções, `true` só quando ligadas).
- **A conta**: `restockUpcoming(r)` soma o `cada` ao `desde` (meses pelo calendário: o mesmo dia ou o último do mês); `restockInNow(r)` vale do vencido até 7 dias antes, nunca antes de um dia da contagem
  (o menor entre 7 e os dias do intervalo menos um), pelo dia do aparelho (`todayISO`); o `restock_in_now` do servidor faz a mesma conta
  para o `agora` e o `por_acabando`. O `sensor.economia_hora_de_repor` continua só com o vencido (os 7 dias vão em
  `proximos_7_dias`). `restockWhen` escreve "amanhã", "em N dias" (até 60) ou "em DD/MM".
- **Minha lista**: o cartão `#repAgora` (Para repor; até a 1.133.0, Hora de repor), antes dos Itens da lista, com o
  `restockInNowList()`, o mais atrasado primeiro, e o quando em cada linha (`restockNowTxt`: «Venceu em DD/MM», «Hora de repor»,
  «Repor amanhã», «Repor em DD/MM»; a foto do InventarIA pelo `restockPhotoOf`). **Pôr na lista** (`data-rep-por`, `putOrRemove`) põe na lista aberta (`putInSel`: `goesOnList`, ou o id da lista
  aberta somado ao `listas` do item, ou o item tirado dos `comprados` dela; com as listas ligadas e nenhuma aberta, avisa como
  o Adicionar) e grava `desde` = hoje; com o item já na lista aberta (`inSelList`, 1.133.0), o botão é **Tirar da lista**
  (`aria-pressed`, `removeFromSel`: só desta lista se ele está em outras; senão, para o histórico), sem mexer no `desde`. Os dois
  avisam com o **Desfazer** (`SELL_UNDO` com a lista, o histórico, as listas e a reposição). **Pôr todos na lista**
  (`#restock-now-all`, `putAll`, com 2 ou mais faltando). **Já tenho** (`data-rep-tenho`) não mexe na lista e grava `desde`
  = hoje. A página repinta ao voltar a ficar à vista e de 10 em 10 minutos (o dia vira com ela aberta).
- **Acabando no InventarIA**: com `repor.inventario`, os consumíveis de
  `restockSources().inventario.itens` com `dura_ate` até hoje + 7 dias (`invRunningOut`; sem os que estão no Hora de repor, pelo
  `norm` do nome), o mais perto primeiro, com «Acabou em DD/MM», «Acaba hoje», «Acaba amanhã» ou «Acaba em DD/MM»
  (`invRunsOutTxt`). Cada linha tem o mesmo `selectPutButton` (`data-inv-por`, `putOrRemove`; 1.134.0: de contorno, `ghost big`, nos
  dois estados), e o `#inventory-now-all` põe os que faltam (os dois Pôr todos na largura do cartão também no computador).
  A foto (`.restock-photo`, o `id` em `foto`, e a que falha sai pelo `RESTOCK_PHOTO_FAILED`) e, com o `painel` do
  `api/reposicao/fontes` (o `painel_inventaria` do servidor: `/app/<slug>` pelo nome do contêiner no `url` do integracao.json
  do InventarIA) e o `id` do consumível, a parte da linha fora do botão é um `a.restock-ln` para `<painel>/i/<id>` (`target=_top`);
  o clique comum abre pelo `goInHA` (o `pushState` e o `location-changed` na página do Home Assistant, como o CorrerIA nas
  Rondas), e o Ctrl + clique ou o botão do meio, numa aba nova. O InventarIA 1.186.0 abre a ficha em `/i/<id>` (o `haOpen`).
  Sem o painel (fora do Home Assistant, no exemplo), a linha é um `div.restock-ln`, sem o toque.
  A compra de um consumível (`restockBought`, `repAvisaInventaria`) troca o `dura_ate` do `RESTOCK_F` pelo que o InventarIA responde.
- **Mais › Reposição** (`#mp-reposicao`, `renderRestock`): o campo (`data-sug="repor"`: a lista, o histórico e os itens dos
  outros apps), **Escolher de outro módulo** (`#restock-source`, uma caixa do `select-sheet.js` com um grupo por app; some sem nada para
  escolher), o **A cada** e a lista `#restock-items` (tocar edita, `RESTOCK_EDIT`, sem mexer no `desde`; o X apaga). O nome mudado à mão
  perde a `origem`.
- **Os outros apps** (`restock_sources` no servidor, `GET /api/reposicao/fontes`): `SHARE_HOME` é a pasta de cima do
  `OFERTAS_SHARE` (`/share`). **CronologIA**: `remedios` do `share/cronologia/integracao.json` (`[{nome, dose, vezes}]`, 1.106.0;
  sem a chave, "Atualize o CronologIA"). **InventarIA**: `GET <url ou ip_url>/api/integracao/consumiveis` com
  `Authorization: Bearer <chave>` do `share/inventario/integracao.json` (1.81.0; 404: "Atualize o InventarIA"; `ligado: false`:
  "Ligue Usar consumíveis no InventarIA"), sem proxy e com 6 s de espera. Com a chave de Opções desligada, nada é lido nem
  chamado. Na configuração, só o nome escolhido e a `origem`.
- **Com o InventarIA fechado**: `consumiveis_inventaria` devolve a última resposta (`INV_READ`, com o `aviso`), e o
  `_inventaria_compra` guarda a compra ou o Desfazer na `INV_QUEUE`, com o dia (`em`); o relógio (`services/clock.py`) pergunta a cada
  minuto enquanto há fila, e ela vai antes de uma leitura nova. A página lê as fontes de novo ao voltar para o app
  (`repCameBack`, no máximo uma vez por minuto) e a cada 10 minutos.
- **A compra anotada no InventarIA**: `restock_since` (na página, `restockSince`) conta do `dura_ate` menos a duração, se é
  depois do `desde` do item e não passa de hoje. O consumível de um nome é o `consumable_of` (`consOf`): o igual, o `tambem`
  (o nome de antes e os dos juntados, do InventarIA 1.226.1) e, por fim, o que é ele pela regra do `same_item`.
- **Opções › Reposição** (`renderRestockOptions`): as duas chaves, cada uma com a linha do estado (quantos itens, o que falta no
  outro app ou "não está nesta casa"). No exemplo (fora do add-on), uma casa inventada (`RESTOCK_EX`).
- **CorrerIA**: as ferramentas `reposicao` (ler), `repor` (pôr ou mudar o intervalo: `item`, `a_cada`, `unidade` dias|semanas|meses) e `reposto` (a contagem recomeça hoje), com a mesma conta da página (`restock_next`). 1.108.0: `repor_dias` (`item`, `dias` de -365 a 365, sem o zero), o − e o + da linha: o intervalo de agora em dias (até a próxima vez) mais os dados, de 1 a 365, em `unidade: dia`, o `desde` igual. O **Começar do zero** apaga a `reposicao` e deixa o `repor` (`STAYS_ON_RESET`).
- **Conversa**: o `chat_context` leva a Reposição (o texto da `economia_reposicao`), e as instruções levam a `AI_FAMILY` (os outros apps da casa: a IA só vê os dados daqui e diz em qual app está o resto; a mesma frase em todos os apps).
- Testes: `tests/test_restocking.py`, `tests/test_correria.py` (as ferramentas) e `tests/e2e/ec_restocking.py`.

## <img src="icons/menu.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Mais: o menu

Como no GerencIA e no InventarIA, Mais é um menu (`#more-menu`, `.menu-list` com um `.menu-row` por linha: o ícone no
`.h-ic`, o título e a linha em `.mb`, a seta `.chev`), e cada linha (`data-mais`) abre a sua tela: **Casa** (`#mp-casa`),
**Lojas** (`#mp-lojas`), **Configurações** (as abas `#more-tabs`: `#mp-integracoes`, `#mp-casa` desde a 1.98.0, `#mp-dados`, `#mp-aparencia` e
`#mp-opcoes`) e, por último, **Sobre** (`#about-btn`, `#mp-sobre`). Desde a 1.46.0, **Reposição** (`#mp-reposicao`) depois de Lojas, e depois dela Combustíveis, Gráficos e Relatório. Nada de função do app misturada com as configurações.

- **Estado**: `ui.maisTela` (`MORE_IDS`: `lojas`, `reposicao`, `combustivel`, `graficos`, `relatorio`, `config`, `sobre`; `''` é o menu; até a 1.97, `casa`, que agora abre Configurações › Casa) e `ui.maisAba` (`CONFIG_TABS`;
  `integracoes` de começo), guardados em `ofertas-bairro:ui`. Recarregar volta na mesma tela e aba.
- **`goTo(v, tela)`**: só com `v === 'mais'` e uma tela de `MORE_IDS` abre a tela; sem ela, Mais abre no menu, e
  qualquer outro caminho (abas de baixo, barra lateral, arrastar, ‹ Mais) sai da tela; o `data-lado="reposicao"` da barra
  lateral é o `openMore('reposicao')`, marcado com o
  `aria-current` quando aberta (e o Mais, não), e no computador (1000 px ou mais) a linha da Reposição some do Mais. As três telas que estão na barra lateral (`MORE_SIDE`:
  Reposição, Gráficos e Relatório) não têm o ‹ Mais no computador. Põe no `<html>` `in-menu` (sem a
  linha da busca e o aviso de exemplo), `on-screen` (mostra o `#more-back`, ‹ Mais; no computador, o título desce uma
  linha) e `in-about` (também sem a linha e o aviso; sem o rodapé `#more-footer`, porque a versão está em Este app).
  `configTab(k)` troca a aba (setas do teclado também) e carrega o Uso da IA, a Shopee e as lojas diretas como antes.
  `openMore(tela, aba, alvo)` é o atalho de outras telas: Preencher o perfil e Buscar sem CEP (Casa), Ver lojas (Lojas),
  Importar lista (Configurações › Dados, no quadro Importar) e o "Ajuste no perfil" das ofertas.
- **Histórico**: `markScreen` dá a cada tela uma entrada (`{tela}`, como no GerencIA; de uma tela para outra,
  `replaceState`). O Voltar do celular (`popstate`) volta para o menu ou, se um atalho abriu a tela (`SCREEN_OF`: a aba de
  baixo de onde veio), para essa aba. Saindo de outro jeito, a entrada é desfeita com `history.back()`. Arrastar para a
  direita numa tela volta para o menu; para a esquerda, não faz nada.
- **Da 1.2**: Mais era em abas (`maisAba` com `casa` e `lojas`). Sem `ui.menuMais`, quem estava em Mais abre na tela
  nova do mesmo lugar (Casa, Lojas ou Configurações na aba de antes) e `maisAba` vira `integracoes` se não for uma aba de
  Configurações. O endereço antigo `#lojas` abre Mais › Lojas.
- O ícone de Mais (barra de baixo e lateral) são os três pontinhos, como nos outros apps; a linha de Configurações usa
  o ícone dos controles deslizantes, como no GerencIA e no InventarIA.

## <img src="icons/layers.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Dados, Aparência e Integrações na ordem da família

- **Dados**: Exportar › Backup na pasta share › Importar › Versões anteriores › Onde ficam os dados › Começar do zero.
  `create_backup` grava `SHARE/economia-AAAAMMDD-HHMMSS.zip` com `BACKUP_FILE` (`config.json` e os documentos `ofertas`,
  `comparacoes`, `precos_dia`, `pagos`, `gastos`, `combustivel_mes` e `baixou`; sem `segredos.json` nem `correria.key`) e as fotos dos itens, e fica com os mais recentes, quantos a casa escolheu (10 de início)
  (`GET /api/backups`, `POST /api/backup`); `restore_backup` guarda uma versão antes (`POST /api/backup/restaurar`).
  O **Criar backup sozinho** (`opcoes.backup_auto`; só o desligado fica guardado): o `backup_loop` olha um minuto depois
  de abrir (`OFERTAS_BACKUP_SEG`, para os testes) e de hora em hora, e o `auto_backup` cria o mesmo arquivo quando o
  `missing_backup` não acha nenhum dos últimos dias, quantos a casa escolheu (7 de início); nada com a casa vazia (`empty_home`) nem com os dados que não abriram.
  Com menos espaço livre na pasta share que o escolhido (2 GB de início; `without_space`; `OFERTAS_BACKUP_LIVRE`, para os testes), ele espera, e o cartão diz
  (`screen_backups` leva o `sem_espaco: true`).
  `zerar` (`POST /api/zerar`) guarda a versão `zerar` e deixa só `STAYS_ON_RESET` (IA, sensores, CorrerIA, opções, a
  sincronização e a cor), apagando também o documento `ofertas` e o documento `comparacoes`; a página volta às ofertas do exemplo, com a lista vazia. O
  Importar aceita a planilha do Exportar: `read_sheet_file` (`POST /api/importar/planilha {"xlsx": base64}`) lê a coluna
  Produto e as Datas de compra (texto em linha ou compartilhado) e devolve `{lista}`, que segue pelo mesmo `importa`.
- **Aparência**: o tema (`ui.tema`, no aparelho) começa em `auto`. A cor do app é da casa: `config.json` `cor` e
  `cor_dia` (null até a casa ter uma; `homeColor()` adota a do aparelho na primeira vez; a cor vai por `POST /api/cor`, `write_color`, que grava só esses dois campos, sem mexer no resto), e
  o aparelho guarda uma cópia em `ofertas-bairro:ui` só para o script do `<head>`. `APP_COLORS` (`shared/web/parts/palette.js`) é a paleta da família (12, na
  ordem do CronologIA); `paletteColor` troca os nomes de antes (`STALE_COLORS`: amarelo › ouro, roxo › lilás, magenta ›
  rosa, cinza › grafite); `data-color` vai sempre no `<html>` (o Verde também).
- **Integrações**: CorrerIA › IA (com o Para falar) › Uso da IA › Mais fontes de preço e a Lista do Home Assistant ›
  Sensores.
- **Conversa**: no celular, `opensChat` põe uma entrada `{chat: true}` no histórico; o Voltar do celular (`popstate`)
  fecha só a Conversa; fechada de outro jeito, `closeChatPanel(depois)` desfaz a entrada e roda `depois` (o Abrir de uma
  tela) quando o histórico voltou.

## <img src="icons/ban.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Nunca mostrar uma palavra

`perfil.nunca_produtos` (como a pessoa escreveu): uma oferta com uma delas no começo de uma palavra do
nome (sem acento, maiúscula ou minúscula) fica escondida, em qualquer loja e tamanho. Na página, `neverTerm(o)` (em
`hidden`, motivo `tipo: 'termo'`, com **Mostrar de novo**), `wordOf(produto)` (a sugestão: a primeira palavra com
três letras ou mais e sem números), o menu do Não mostrar (**Nunca “palavra”** abre `.term-form` com o campo `#term-in`)
e Mais › Casa › Nunca mostrar (`#household-never-prod`, um toque tira; `#f-never-prod` acrescenta). No servidor, `never_product(cfg,
product)`, a mesma regra, tira as ofertas da Conversa e das ferramentas do CorrerIA (`_live_offers`).

## <img src="icons/scale.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Comparar só o mesmo produto

`other_product(oferta, nome)`: em `compare_prices`, o preço cujo `obs` (o nome do produto na loja) é outro produto fica de
fora. É outro quando o "N em 1" não bate (a oferta tem e o produto não, ou é outro número; `product_words` junta o
"4 em 1" numa palavra) ou quando o nome tem 2 palavras ou mais que a oferta não tem e falta nele alguma palavra da
oferta (o "Creme de Barbear Nivea Men Sensitive" para o "Creme Nivea Men 4 em 1"). Palavras a mais sozinhas ("de Oliva",
"Rosto Barba Mãos") não bastam.

## <img src="icons/scan-barcode.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Câmera do código de barras

**Tirar foto** (`#barcode-by-photo`) abre `#barcode-cam-ui`, a câmera em tela cheia (`getUserMedia`, a de trás), com uma entrada no
histórico (`{cam: true}`, para o Voltar do celular); o X e o Esc fecham (`closeCam`). Com o `BarcodeDetector` do navegador,
lê o vídeo a cada 300 ms e, achando um EAN válido, fecha e procura; o botão do meio tira a foto e vai pelo leitor próprio
(`readCodePhoto`, o mesmo da foto escolhida). Sem `isSecureContext` ou sem câmera, explica (https ou o app do celular) e
abre a escolha da foto (`#barcode-file`, sem `capture`: no app do Home Assistant, o seletor com `capture` abria a galeria).
`tests/e2e/ec_camera.py` confere com a câmera de teste do Chromium.

## <img src="icons/monitor.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Uma altura só

Botões (`.btn`, `.ghost.big`), campos (`input.field`, `select.field`), botões de escolha (`.seg`, as abas de
Configurações em `.more-tab-row`, o Tema em `.seg.theme-list`, com o ícone ao lado) e as escolhas em botões (`.pick`) têm a altura
da família, 50 px (`--height`, no fim do `<style>` da página), a mesma dos outros apps. Ficam de fora os botões só
com ícone (com 40 px de área de toque, 1.144.0), os preços das lojas, os interruptores e as cores.
`tests/e2e/ec_heights.py` confere na Minha lista, em Casa, Lojas e nas abas de Configurações, em 390, 320 e 1280 px.

## <img src="icons/palette.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Cor do dia

Como no InventarIA, no GerencIA, no ResolvIA e no CronologIA: em Mais › Configurações › Aparência, a chave `#color-day`
(`ui.corDia`, guardada no aparelho em `ofertas-bairro:ui`; ligada até ser `false`) troca a cor do app a cada dia.
`dayColor()` pega uma de `DAY_COLORS` (as `APP_COLORS` sem o Grafite, na ordem; 1.9.0: as 11 da família) pelo número do dia na data local
(`numberOfDay`: `Date.UTC` do ano, mês e dia ÷ 86400000), a mesma o dia todo; amanhã, a seguinte. `currentColor()` é a do
dia ou, desligada, `ui.cor` (verde de começo), e é a etiqueta marcada em `#colors`. Escolher uma cor grava `ui.cor` e
`ui.corDia = false`. O script do `<head>` faz a mesma conta (com a lista das cores escrita nele) antes de pintar a tela.
Com o app aberto, `checksDayColor` (a cada minuto, no `focus` e ao voltar a ficar visível) troca a cor quando o dia muda.

## <img src="icons/info.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Mais › Sobre

A mesma página dos outros apps (o `about.js` do CronologIA), em JavaScript puro na fonte da página: `PRODUCTS_LIST` (nome,
repositório, ícone e a linha de cada app, na ordem), `IC_ABOUT` (os ícones, do `shared/icons/icon-set.js`), `brandName` (o "IA"
do nome num `<span>`, sem espaço) e `externalLink` (`target="_blank" rel="noopener"`) montam `#mp-sobre` uma vez. "Este app"
fica no `economia-ha`, com a versão lida do `#version-txt` (a do `config.yaml`, que o `tools/build_page.py` põe no lugar do `"__VERSAO__"`). É a última linha
do menu de Mais e segue as regras das outras telas de Mais (acima).

## <img src="icons/scale.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Comparar preço

Uma oferta "−49%" numa loja pode ser mais cara que o preço normal de outra. **Comparar preço** (`data-act="comparar"`
em cada oferta) manda `POST api/comparar` com o `id` da oferta; o servidor acha a oferta no documento `ofertas`
(`find_offer`: 400 com `OFFER_GONE` se ela saiu ou não tem preço) e roda `compare_offer` numa thread, com o mesmo
`state.SEARCH` do Buscar (uma busca de cada vez; o botão Buscar gira e o `api/busca` mostra o andamento).

- O que procurar: `offer_term`, o nome sem o tamanho que vem depois do " · ". Onde: a oferta de uma loja do bairro
  procura nas lojas do mesmo tipo e no online; a do online, em todas as categorias ligadas.
- Como: `search_scripts` com uma configuração só para a busca (`lista` = o termo, sem folhetos novos) e, se sobrarem
  menos de 2 preços e a IA estiver ligada, `focused_search`. Nada vai para o documento `ofertas` nem para a lista (não usa o
  `blend_result`); o vocabulário aprendido é gravado como numa busca.
- `compare_prices` junta as categorias (`merge_categories`) e devolve um preço por loja, do mais barato para o
  mais caro. A loja da oferta fica de fora (pelo nome ou pelo id sem o prefixo da categoria). `equivale` é o preço no
  tamanho da oferta (`offer_size`: `unidade` do preço por quilo, `tamanho` ou o tamanho no nome): outro tamanho
  vale pelo preço por quilo, litro ou unidade e leva `quantidade`/`unidade`; medidas diferentes ficam de fora. Online
  conta o frete (`total_value`); frete no carrinho vira `carrinho`.
- Guarda em `/data/comparacoes.json` (`{id: {em, produto, preco, precos, sem_resposta}}`; sai a de mais de um mês e, depois de um dia, a da oferta que saiu), que
  o `api/estado` devolve em `comparacoes`. O `avisos` do `state.SEARCH` diz o resultado ("mais barato em Mercado Sol.", "a oferta é o menor
  preço."; sem preço nas outras lojas, nenhum aviso, só o que houve com a IA se ela falhou, 1.108.0). Sem preço, o
  `compareBlock` não mostra nada.
- Na página: `COMP` (de `api/estado`), `comparando` (o id em andamento: o botão vira "Comparando…") e `compareBlock`,
  que pinta `.cmp` embaixo da oferta com o veredito pelo preço atual da oferta (`offerPrice`, com frete): "Mais barato
  em outra loja" (ou "em N lojas", na cor das ofertas), "Menor preço entre N lojas" ou "Não achei em outras lojas", a data
  quando não é de hoje e as lojas como os chips da Minha lista (`.i-others`, a mais barata `.cheap`, o link do produto).
  No fim, `reloads(comp)` troca o "Ofertas atualizadas" pelo aviso do resultado. No exemplo, o botão só explica.
- As ações da oferta (Comparar preço e Não mostrar, ou Mostrar de novo) ficam em `.d-acts`, uma linha na largura toda.

## <img src="icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A IA de cada uso

Como nos outros apps da família, **Mais › Configurações › Integrações › IA** tem a IA **Para conversar** (`ia.conversa`,
`ai_conversation()`: só tarefa de IA; vazia, a preferida do Home Assistant. A opção antiga `ai_task_entity`, da aba Configuração
do Home Assistant, saiu na 1.144.0), **Para ler fotos e PDFs** (`ia.fotos`) e **Para pesquisar na internet** (`ia.busca`, a busca das ofertas,
que pode ser um assistente de conversa com a Pesquisa Google). `chosen_ai(uso)`: a de fotos ou de pesquisar vazia é a
de conversar. A Conversa vai pela de conversar; com um arquivo (`uso="conversa-fotos"`), pela de fotos, se for tarefa de IA;
o **Vale a pena?** (`uso="avaliar"`), pela de pesquisar, se for tarefa de IA.

**Memória da IA**: a **Memória da IA** é uma só, da casa, de todos os apps, em `share/familia/memoria_ia.json` (`{versao: 1, gravado_em, lista: [{id, texto, em, app, quem?}]}`, até 1.000 frases, 60 mil letras ao todo e 4 mil em cada uma; `MEMORIA_IA_ARQ` troca o arquivo nos testes), e não depende mais da opção CorrerIA nem do arquivo do CorrerIA (o `share/correria/lembrancas.json` acabou). `shared/python/ai_memory.py`; aqui, `MEMORY_FILE` (a pasta acima do `OFERTAS_SHARE`), `home_memories()` = `ai_memory.to_the_ai` (no `call_ai_task`), `memory_state()`, `memory_change(c, quem)` e as rotas `GET`/`POST /api/memoria-ia` (`{acao: nova, texto}` | `{acao: apagar, id}` → `{lista, max}`; 400 `{erro}`); na página, a seção `#memoriaIa` (`only-ai`) logo antes do Falar (`loadsMemory`, `renderMemory`, `changeMemory`; o modo exemplo imita). É dado da casa na pasta share do Home Assistant, sem chave nem senha. Testes: `tests/test_ai_memory.py`, `tests/test_ai_memory_api.py`, o trecho no `tests/test_ia.py` e `tests/e2e/ec_memoria.py`. O texto do cartão é o mesmo em todos os apps: «Uma memória só, da casa, compartilhada por todos os apps: o que você escreve aqui a IA lembra em toda conversa, em qualquer um deles.» A memória não entra no Exportar nem no Começar do zero de um app.

**A vez de gravar a Memória da IA entre os apps (o `_turn` do `ai_memory.py`: uma pasta `memoria_ia.json.trava` ao lado do arquivo, criada num passo só; espera até 3 s, tira a que ficou de um app que caiu, há mais de 10 s, e sem a vez grava assim mesmo; o arquivo temporário leva um sufixo ao acaso). Antes, dois apps gravando no mesmo instante liam a mesma lista e um apagava a frase do outro (num teste com 40 gravações simultâneas, uma se perdia). Um caminho que não é uma pasta não prende o app (espera só o prazo).

**O campo da Memória da IA** cresce com o texto (`field-sizing: content`, até 40vh), sem rolagem dentro dele.

**Selecionar**: na Minha lista, `#selBtn` na `.list-bar` (escondido com o Comparar ligado ou sem itens), `SELL = {sel: {norm(produto): true}, alt, lista, vis}`, `selRow` (a linha compacta com a marca, `data-selit`), `renderSel` e a barra `#selBar` (`.cmp-bar.sel-bar`: `#sel-end`, `#selN`, `#sel-all`, os chips `data-selcampo` setor e lista, `#sel-actions`). `enterSel(k)` põe `{sell: true}` no histórico (o `popstate` sai; `SELL_BACK` ignora a entrada desfeita pelo X); segurar o dedo é o `contextmenu` do `#wish`; o `goTo` e a troca de lista pronta acabam com a seleção. `selDoes(msg, fazer)` guarda a lista, o histórico, as listas e a reposição antes e mostra o aviso com `#sel-undo` (`toastUndo`). Comprei hoje: a compra de hoje, `comprados` da lista pronta e o `repComprou`; Alterar: `setor` (`auto` tira) e `listas` (sai da aberta, entra na escolhida); Tirar da lista: `goesToHistory`, ou numa lista pronta só tira dela (se o item está em outra). A ferramenta `mudar_item` aceita `setor: automatico` (o `campos.setor = None`, que o `_apply_fields` tira) e `lista` (`campos.listas = [id]`). Teste: `tests/e2e/ec_select.py`.

## <img src="icons/layout-grid.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Agrupar por (Minha lista)

O bloco `#list-grouping` (depois da `.list-bar`) é pintado pelo `renderGroupBy(itens)` a cada `renderList`, só com dois itens ou mais e fora do Selecionar. As escolhas vêm do `groupByOptions()`: Nenhum, **Onde comprar** (só com mais de um setor em `enabledDepartments()`) e **Loja**. O `listGroups(itens, como)` monta os grupos: Onde comprar pelo `departmentOf` (na ordem de `DEPARTMENTS`; sem setor, Qualquer lugar, no fim); Loja pelo `storeOf(x, p)` (a `choiceOf`, a dica do `bestSize` ou o mais barato, a mesma regra do `summaryPrice`; a loja com mais itens primeiro; sem preço no fim). No `#wish`, cada grupo é um `li.wish-grp` (o `.grp-h` com `data-grupo="<como>:<chave>"`); desde a 1.88.0 ele é um cartão (o fundo, a borda e os cantos do `.panel`; fechado, `.is-closed`) com os cartões do grupo (o `cartao(x)` de sempre) dentro do `ul.grp-items`: sem a borda deles, a linha fina pelo `box-shadow` (em cima e à esquerda) e, no último, o `::after` que leva a linha de cima até o fim (o `overflow: clip` corta). O `contextmenu` acha o item por `#wish li[data-k]`. O que fica no aparelho: `ui.agrupar`, `ui.agruparFechado` e `ui.gruposLista` (os grupos fechados).

1.57.0 (PADROES.md, "O alto das listas"): o `groupByOptions()` põe o Nenhum por último (`nenhum`) e o `groupList` começa na primeira (Onde comprar ou Loja) quando o aparelho não tem escolha; o `.grouping-l` é a linha igual à dos outros apps (40 px, 15 px, peso 500, o ícone de 18 px na cor do app, o escolhido em cinza). Nos testes visuais, o `page()` do `base_e2e.py` deixa a lista sem grupos (`agrupar="nenhum"`, um `add_init_script` no `ofertas-bairro:ui`), a menos que o teste passe `agrupar=None` (o `ec_group_by`).

1.144.0 (PADROES.md, «O alto das listas»): o `closedTop(k)` diz se o Agrupar por (`agruparFechado`), o Ver como (`verFechado`), o Agrupar por da Reposição (`repAgruparFechado`) e o Filtros das Lojas (`lojasFiltrosFechado`) estão fechados: o que o `ui` guarda ou, na primeira vez, fechados no celular e abertos no computador. Nos testes visuais, o `page()` já os abre; `alto=False` é a primeira vez (`first_time`, no `ec_group_by`).

## <img src="icons/fuel.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Combustível (ANP)

`app/integrations/anp.py`: os arquivos das quatro últimas semanas do levantamento de preços da ANP (`find_files`: os links que a página dos dados abertos, `anp_prices` da `service-addresses`, põe embaixo de «Quatro últimas semanas», gasolina e etanol, diesel e GNV; sem a página, os da última vez, em `arquivos`; CSV com ponto e vírgula, do país todo, uns 4 MB cada). `download(url, cidade, uf)` lê linha a linha (UTF-8 ou latin-1, até `LIMIT`) e o `read` devolve só as linhas da cidade (as colunas achadas pelo nome no cabeçalho; data DD/MM/AAAA e vírgula decimal; até `MAX_LINES`); `summary(linhas)`: por produto, a coleta mais nova de cada posto nos 10 dias antes da última, a média e os postos do mais barato para o mais caro; `product(v)` entende «álcool», «aditivada», «s10».

No `services/fuel.py`: `fuel_city()` (a cidade e o estado do CEP, do `_cep` dos folhetos ou do `cep_city`), `fuel_state(buscar, esperar)` (`/data/combustivel.json`: `{cidade, uf, buscado_em, linhas, arquivos}`; com `buscar` e o guardado com mais de `COMB_DAYS` 3 dias ou de outra cidade, a `fuel_fetch` roda numa thread, uma de cada vez, `COMB`), que antes de abrir cada arquivo confere o robots.txt do site (`aggreg_allows`). Rota `GET /api/combustivel[?buscar=1]`. Ferramenta `combustivel` (`_tool_fuel`; `produto` opcional): sem nada guardado, começa a busca e pede para perguntar de novo em um minuto. `OFERTAS_ANP` troca a página nos testes. Com a coleta mais nova há mais de `STALE_DAYS` (15) dias, a tela e a ferramenta dizem de quando são os preços. Na página: `#combustivel` em Mais › Casa (`loadsFuel`, `renderFuel`, `#fuel-search-button`; buscando, pergunta de novo a cada 3 s; o modo exemplo imita). É um cache: fica fora do backup.

**A conta é uma só** (`services/fuel_choice.py`): o `answer` diz com o que abastecer pelos postos que contam (os do raio ou, sem o mapa, os da cidade), e dele leem a tela (`screen_state`, na `/api/combustivel`), a ferramenta (`assistant/fuel_tools.py`), os Gráficos, o Relatório e o sensor (`fuel_chart.py`, pelo `saved_answer`). Com a pesquisa parada há mais de `STALE_DAYS`, ninguém manda abastecer. `stations` junta os preços de cada posto e o `_weigh_trips` faz a conta da viagem contra o posto mais perto.

**Os abastecimentos** (`abastecimentos` e `carros` da config; `services/refuels.py`, `web/helpers/refuels.js`): `{id, dia, combustivel, litros, valor, km?, parcial?, posto?, rua?, carro?}`. O consumo vai de tanque cheio a tanque cheio, com um combustível só no trecho, e vale depois de dois tanques dele; o preço pago entra no resumo da ANP pelo `put_paid`.

**O botijão** é o terceiro arquivo da mesma página (`GAS_KIND`), opcional: sem ele, os postos seguem. As linhas dele ficam no mesmo `combustivel.json`, sem passar pelo mapa, e saem no `gas` do `fuel_state`. O `gas` guardado como `True` diz que a leitura já o procurou.

**O mapa dos postos** guarda a `casa` da leitura: a que mudou de lugar mais de 200 m pede outro.

## <img src="icons/clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O agora

A ferramenta de leitura `agora` do CorrerIA (`_tool_now` no `assistant/restock_tools.py`) dá ao **Agora** do CorrerIA 1.52.0 o que vale agora, em linhas curtas: `{"linhas": [{"texto", "detalhe"?, "tom"?}], "total"}`. Entram os itens da Reposição cujo `restock_next` já chegou e que ainda não estão na lista (pelo `norm` do nome), com o `tom` `hoje` e «desde dd/mm» quando passou, e, depois, cada item da lista de compras, na ordem dela, pelo `list_data`: o `texto` é o produto e o `detalhe` (`_now_detail`) diz quantas unidades (com mais de uma) e o mais barato da última busca («R$ 19,90 · Loja»); o mesmo nome entra uma vez. Desde a 1.133.0, «na lista» é na lista padrão (com as listas ligadas, `_names_in_list`), e entram também, depois da Reposição, os consumíveis do InventarIA que acabaram ou acabam no prazo do `next_trip.window` (7 dias; na véspera e no dia da compra, até a compra seguinte, pelos dias de mercado da casa ou pelo ritmo das compras de 3 itens ou mais) e ainda não estão na lista padrão (`running_out_consumables`, `tipo: "inventario"`, o `detalhe` «acabou em DD/MM no InventarIA», «acaba hoje no InventarIA»…; o InventarIA é lido no máximo a cada 60 s, `_stored_consumables`). A ferramenta `por_acabando` (`_tool_put_running_low`, `de`: `tudo`, `reposicao` ou `inventario`; `lista` opcional, senão a padrão) põe numa lista pronta o que está na hora de repor (recomeça o `desde`) e o que acaba no InventarIA, como o `por_na_lista`. São até `NOW_MAX` (40) linhas; o `total` conta todas. O CorrerIA pede a cada minuto, por isso a rota `/api/integracao/ferramentas` não grava o `CORRERIA_USAGE` para ela.

**A janela da família e os padrões novos**: a janela `#window.window-backdrop > .window` (`openDialog(tit, icOf, html, onClick)`, `dialogBody`, `closeDialog(viaGoBack)`; uma entrada `{janela: true}` no histórico, `histDlg`, `DLG_BACK`; o X `#window-x`, o Esc e o toque no fundo fecham). Em Dados, o `.row-form.two-cols` (`#backup-create` e `#backup-see`, uma grade de duas colunas iguais; 250 px cada no computador), as listas `htmlBackups`/`htmlVersions` na janela (`restoreRow`, a data pelo `dataAs`: «28/11/2026 às 15:37»; restaurar fecha a janela) e o `#zero-confirm` com o Cancelar e o Apagar tudo (os dois com ícone). No servidor, o `/api/zerar`, o `/api/versoes/restaurar` e o `/api/backup/restaurar` chamam o `_sync_soon()` com a lista do HA ligada (o `enviados` do `/data/sync_ha.json` que sai da Minha lista sai de lá); o `sync_list` esquece o uid do que o próprio app tirou de lá (antes, na volta seguinte a uma restauração, esses itens eram tidos como apagados no HA e saíam da Minha lista de novo). O `.btn.risk`/`.ghost.risk` com o contorno e o texto vermelhos e o `.link.risk`; as frases das chaves (`#use-iatxt`, `#sensors-txt`, `#correriaTxt`) sem «Ligado»/«Desligado». O `publishes_usage_sensor` tira só o `sensor.economia_ia_hoje` com o Usar IA desligado (na lista, a `.sensor-row.only-ai`). Testes: `test_comecar_do_zero_tira_da_lista_do_ha` no `tests/test_sync.py`, o `test_ligar_sensores_publica_no_ha` e os `ec_data_panel`, `ec_appearance`, `ec_correria` e `ec_restocking`.

**A revisão dos padrões da família** (o PADROES.md: «Nova coisa no fim da lista», os campos das janelas, o alto das telas, os cabeçalhos, «Apagar sempre em vermelho»): em Mais › Reposição, a lista `#restock-items` vem primeiro e o **Nova reposição** (`#repNova`, `.rep-nova`) no fim; o formulário `#restock-form` mora no `#restock-form-house` (escondido) e o `openRepeat(r)` o leva para a janela da família (`openDialog`, `#window-body`), com o título **Nova reposição** ou **Editar reposição**; o `JN.aoFechar` devolve o formulário à casa dele (o `closeDialog` chama antes de limpar, e o `openDialog` chama o da janela que estava aberta). Os campos da janela são `.window-field` com o título `.window-heading` (14 px, peso 500, o ícone de 18 px na cor do app); o **A cada** fecha pelo título (`renderEvery`, `toggleEach`, `economia.campos` no aparelho), com o escolhido ao lado (`#restock-every-val`). O título da tela (`#screenTitle`) com 34 px e o ícone num quadrado de 44 px (`.screen-ic`, o ícone da aba ou da linha do Mais, no `goTo`); os cabeçalhos (`h2.big`, `.sec-head h2`, `.set-head h2`) com 700 23 px e o `.h-ic` de 38 px. «Remover» virou **Tirar da lista** (o item) e **Tirar** (a loja); o cupom tem o **Apagar** em vermelho (`.rm-apagar`); o **Copiar** ganhou o ícone. Testes: `ec_restocking` e `ec_list`.

**A busca rápida e a pergunta de salvar** (o PADROES.md, «Busca rápida» e «Mudanças sem salvar»): o `#cfg-search` fica antes do `#more-tabs`, à vista só em Configurações (`goTo`); com algo escrito (`CFG_Q`, `applySearchCfg`), os quatro `mp-*` aparecem e as abas somem, e cada `section.panel` que não casa (`foldTxt` do texto) ganha a `.search-outside` (o `hidden` dos cartões fica com as opções do app); o primeiro caractere carrega o que só se carrega numa aba (Uso da IA, backups, Shopee, as diretas e as fontes da Reposição); o X (`#cfg-search-x`) volta para a aba guardada. Na Memória da IA, o `#mem-search` aparece com duas frases ou mais (`renderMemory`, `applyMemSearch`). Na janela da família, o `openRepeat` guarda a foto dos campos (`JN.foto`, `photoJn`) e o `JN.salvar` (o `requestSubmit` do `#restock-form`); o X, o fundo, o Esc e o Cancelar passam pelo `asksClose`, que com mudança mostra o `#leave-window` (**Descartar**, **Salvar**); no Voltar, o `popstate` volta para a entrada da janela com o `history.forward()` (o `DLG_SKIP` ignora o popstate dele) e mostra a pergunta, e o Voltar com a pergunta aberta só a fecha.

## <img src="icons/fuel.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O desconto fixo por loja e o combustível no roteiro

São duas partes: o desconto fixo por loja (cartão, cashback) e o custo do deslocamento no roteiro, pelo preço do combustível que o app já busca vezes os quilômetros.

**Desconto fixo.** `config.descontos`: `{rede: {pct, como}}` (o `pct` de 0,5 a 50, o `como` até 40 letras). No servidor, `discount_pct(cfg, rede)` e `store_value(cfg, rede, v, socio)` (o preço de clube, quando é sócio, e o desconto sobre ele; o frete fica de fora); a conta é em centavos inteiros, e o meio centavo sobe, na tela e no servidor; o `cheapest.py` usa o `store_value`, e o `mais_barato` leva o `desconto`. A ferramenta `desconto_loja` (`loja`, `pct`, `como`, `tirar`; `_tool_discount`) e o `descontos` no `opcoes`. Na página, o `normalizes` limpa o `descontos`; `discountOf(rid)`, `withDiscount(rid, v)` e `pctTxt(n)`; o `priceOf` aplica o desconto e marca `x.desc` (a `.chip.seal` «−X%» no mais barato, o `<small>` nos outros e nas linhas do roteiro); o `sizeOptions` desconta os tamanhos. Em Mais › Lojas, o `discountButton(l)` («Desconto» ou «Desconto 5%», `data-desc`) abre a janela da família **Desconto fixo** (`openDiscount`: o `#discount-pcts` com 2, 3, 5 e 10% e o Outro, `#discount-other`, `#discount-how-to`, `#discount-remove` e `#discount-save`; `JN.foto`/`JN.salvar`, com a pergunta de salvar) e o `saveDiscount` confere de 0,5 a 50.

**Combustível no roteiro** (saiu no 1.109.0: a tela, a conta, o `carro_cfg`/`preco_litro` do servidor e os argumentos do `economia_mudar_opcoes`; o guardado fica no `roteiro.carro`, normalizado pela página, para voltar; o código está no 1.108.0). `config.roteiro.carro`: `{ligado (false de início), km_l (3 a 40, 10 de início), combustivel: gasolina|etanol|diesel, litro (1 a 20) ou null}`. Os km: de casa à primeira parada (o `distancia_km` da loja), de uma loja à outra (`kmEntre`, haversine pelo `lat`/`lon` das lojas; sem as coordenadas, a média das duas distâncias de casa) e da última de volta, vezes `RUAS` (1,3, o desvio das ruas), no `kmRota(ids)`. O litro: o escrito, ou a `media` do produto no `COMB` (o `api/combustivel?buscar=1`, `carregaCombRot`; o exemplo usa o `COMB_EX`), no `precoLitro()`. `custoDesloc(ids)` → `{km, v}`; o `ratesPlan` põe `pl.desloc` e `pl.custo` (os produtos e o combustível), e o `bestPlan`, a recomendação do `computeRoute` (`out.melhor`) e o Compare usam o `custo`: uma parada a mais só entra quando a economia paga a ida. O `renderRouteCtrl` desenha a chave `#rotCarro` e o quadro recuado `#rotCarroOp` (`#rotComb`, `#rotKml`, `#rotLitro`, `#rotLitroHint`); o `renderItinerary` mostra a linha «R$ X nos produtos + R$ Y de combustível (N km, ida e volta)». No servidor, `carro_cfg(cfg)` e `preco_litro(carro)` (o escrito ou o `fuel_state()`, sem buscar); no Roteiro da ferramenta, cada loja leva «+ R$ X de combustível (N km ida e volta)» (o de ida e volta de casa, `2 × distancia_km × RUAS`) e a linha do combustível; sem o preço, «falta o preço do combustível». O `mudar_opcoes` aceita `carro`, `consumo_km_l`, `combustivel` e `preco_litro` (0 volta à média da ANP), e o `opcoes` diz o `carro`. Testes: `test_1_70_desconto_e_combustivel` no `tests/test_correria.py` e `tests/e2e/ec_car_discount.py`.

## <img src="icons/search.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Toda busca igual, o campo obrigatório e o Tab

- **Toda busca igual** (o PADROES.md): o `#of-search` e o `#store-search` dentro de uma `.search-magnifier` (a lupa à esquerda, 12 px de canto, 50 px, o fundo do `.field`; o X é o do próprio campo, que a `.search-quick` esconde porque tem o dela); dentro de toda busca, só «Procurar», e o `aria-label` diz o quê.
- **Campo obrigatório**: o `refuse(field, win)` (o `shared/web/parts/refuse-field.js`) põe o `aria-invalid` (o `input` tira, uma vez) e, no computador (`(hover: hover) and (pointer: fine)`), o foco com o `scrollIntoView`; no celular, só a rolagem, quando o campo está fora da tela. Usado no lugar do `.focus()` das recusas do `#addForm` (`#new-item`), do `#list-form` (`#list-name`), do `#restock-form` (`#restock-name` e `#restock-every`) e do `#barcode-by` (`#barcode-name`), todos com o `aria-required`. No CSS, o `.field[aria-required="true"]` com o `color-mix` de 55% do `--accent` com o `--line` e o `[aria-invalid="true"]` com o `--deal` (o vermelho do Apagar).
- **Fora do Tab**: o `tabindex="-1"` no `#window-x`, no `#chat-close`, no `.mem-del`, no `[data-rep-rm]`, no `[data-hist-rm]` e, pelo `fold-all.js` (igual em todos), em todo `.fold-all-button`; o `select-sheet.js` (igual em todos) com o `tabindex="-1"` no `.ss-x`. Teste: `tests/test_panel_fields.py`.

## <img src="icons/keyboard.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O foco só com o teclado, o mouse sem pintar e o Abrir tudo do Agora

- O `shared/web/keyboard-keys.js` marca o jeito da última mexida no `data-focus` do `<html>` («teclado» com o
  Tab e as setas, «ponteiro» no `pointerdown`). No fim do `<style>` da página, o `html:not([data-focus="teclado"])
  :focus-visible` sem o contorno (`!important`), o `:focus-visible` sem o `border-radius` (os cantos são os do elemento)
  e o `outline-offset: -2px` nas linhas (`.menu-row`, a barra lateral, `.row`, `.hist-row`, `.item`, `.deal`). O
  `select-sheet.js` (igual em todos) sem o `:hover`.
- Saíram os `:hover` que pintavam: o `.tab`, o `.btn` (o `filter`), o `.hide-btn`, as `.more-tab-row`, o `.sb-app`, o
  `.sug-op` e o `.tsw`; ficam os da barra lateral (`.side-link`, `.side-item`).
- No `#v-lista` (o Agora), a `.fold-all-line.now-fold-all` antes dos cartões, com o `.fold-all-button`
  (`.panel.fold > .sec-head`, `data-escopo="#v-lista"`, `data-min="1"`).
- Teste: `tests/test_panel_focus.py`.

## <img src="icons/clipboard-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A cobertura desde a importação

- O `tools/coverage.py`, da raiz, liga o rastreador antes do `discover` dos testes (como o do CorrerIA): as linhas que rodam na
  importação dos módulos do app (os imports, as constantes, os `def` e as `class`) também contam.

## <img src="icons/plus.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Adicionar do CorrerIA

O contrato é o mesmo nos 8 apps (no CorrerIA, o Adicionar ao lado do Tela cheia abre a janela de
cadastro do próprio app num quadro).
- O `correria.json` leva `novos` (`correria_new(cfg)`: `[{tipo, nome, ic}]`, o `item` «Item» `shopping-cart` e a
  `reposicao` «Reposição» `repeat`; o item só sem as listas prontas ligadas ou com uma lista, porque sem lista aberta nada
  entra) e `tela` (o `X-Ingress-Path` de um pedido da tela: o `_is_allowed` chama o `note_screen`, que confere o formato
  `/api/hassio_ingress/<token>` (`INGRESS_PATH_PREFIX`), guarda em `/data/tela.txt` (600, `SCREEN_PATH`; relido no começo pelo
  `read_screen`, em `SCREEN`) e chama o `publish_to_correria` quando muda; sem saber ainda, sem a chave). O `write_config` chama
  o `correria_check`, que grava o arquivo de novo só quando o ligado ou os `novos` mudaram (`CORRERIA_SEEN`); o
  `publish_to_correria` grava com a `_CORRERIA_LOCK`.
- A página com `?novo=<tipo>&janela=1` (`NEW`; o script do `<head>` põe a classe `only-window` no `<html>` antes de
  desenhar): o CSS do `html.only-window` esconde a barra lateral, o `.wrap` (menos o `.toast` e o `.cam`), a barra de baixo,
  a Conversa e as barras do Selecionar e do Comparar; o `.window-backdrop` sem a sombra e a `.window` na página toda, sem os
  cantos. Nesse modo, o `history.pushState` e o `history.replaceState` não fazem nada (nem a janela, nem a câmera, nem o
  Falar põem entrada: o Voltar é do CorrerIA), o `begin()` não chama o `syncNow` nem o `pullState` de 45 s e
  o `home-assistant/subscribe-properties` não vai para a página em volta.
- `opensNew` (no fim do `begin()`): `NEW_OPENS[tipo]` abre a janela e devolve a função dos nomes que entraram desde
  então: `openItemDialog` (o mesmo Novo item do + do app, 1.108.0: o `#addArea` sai do `#add-house`, escondido no fim do
  `#v-lista`, para a janela, com o `JN.fotoDe` do Item, do Onde comprar e da Lista e o `JN.salvar` do `#addForm`; o
  `JN.aoFechar` fecha o Histórico, o código e a foto e o devolve ao `#add-house`; o `ADD_LIST`/`addList()` é a lista
  escolhida, de início a do Agora; o Adicionar fecha a janela antes de gravar, o `addReady`) e `openRepeatDialog` (o `openRepeat(null)`). Os avisos (`notifiesNew`, só ao `window.parent` e com a origem
  `location.origin`): `pronto` depois de abrir; `salvo` com o `nome` (o `newSaved`, chamado pelo `save` depois de
  gravar: o que entrou desde que a janela abriu; vários, «N itens»), que fecha a janela; `fechou` quando a janela fecha sem
  nada novo (o `JN.aoFechar`). 1.153.9: aqui, limpar ou fechar espera gravar (`aoGravar`); sem gravar, a janela fica com o
  texto e o aviso, e a que a pessoa fechou no meio manda o `fechou` com `erro: "salvar"` (na falha, ou em 3 s sem resposta);
  um tipo que não há: `fechou` com `erro: "tipo"`. A ordem `{novo: "fechar"}` (só do `window.parent` e da mesma origem):
  com a pergunta aberta, fecha sem salvar; senão, o `asksClose` (a pergunta, se mudou algo).
- O caminho `/novo/<tipo>` (o `openPath`, pelo `home-assistant/properties`): `/novo/item` é o `addNow` (o
  F2: o Agora, com o foco no campo do produto novo); `/novo/reposicao`, Mais › Reposição com o `openRepeat(null)`, com as
  entradas no histórico de sempre.
- Testes: `test_1_79_novos_e_tela` e o `X-Ingress-Path` do `test_rota` no `tests/test_correria.py`; `tests/e2e/ec_new_item.py`
  (o app num quadro de um Home Assistant de mentira, com o ingress e a página em volta do CorrerIA).

## <img src="icons/house.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A Casa nas Configurações, os Combustíveis e a Reposição no padrão

- **Configurações › Casa**: o `#mp-casa` é a segunda aba (`CONFIG_TABS`). Quem tinha `ui.maisTela === 'casa'` guardado abre
  em `config`/`casa`. O `#cfg-search` procura também nela. Os textos do servidor que mandavam para Mais › Casa dizem
  Configurações › Casa («Salve o CEP em Configurações › Casa antes de buscar.»).
- **Onde sem Salvar**: o `saveWhere(avisa)` grava o CEP só com os 8 números (pela metade, o `whereNotice` diz «Digite os 8
  números do CEP.» no `change`), a distância e os tipos de loja (`markedCats()`) no toque.
- **Mais › Combustíveis** (`#mp-combustivel`): o `renderFuel` desenha um cartão por combustível do `combSel()` (os
  `estado.combustiveis` escolhidos em Opções; vazio, todos), com a média e os postos mais baratos; o Procurar (`COMB_Q`,
  pelo `foldTxt`) acha um posto ou um bairro. No servidor, o `fuels_cfg(cfg)` (as chaves do `anp.PRODUCTS_LIST`) filtra
  o que a ferramenta `combustivel` mostra.
- **Mais › Lojas**: o `#stores-line` (`.search-line`) com o Procurar e o `.fold-all-button` no alto; as Lojas perto de casa na
  largura toda e os Cupons do app embaixo.
- **Mais › Reposição**: o Procurar (`RESTOCK_Q`) e o Abrir tudo no alto, o Agrupar por (`RESTOCK_GROUP_BY`: Categoria pelo
  `departmentOf`, Quando repor pelo `restockUpcoming`, De onde veio pelo `origem`, Nenhum por último; `ui.repAgrupar`) no
  `#restock-upper` (`.panel.upper-list`), cada grupo num cartão que fecha. O toque na linha abre o Editar; o `#restock-delete` fica na
  janela, ao lado do Salvar, com o Desfazer. No computador, o Adicionar do alto é a Nova reposição (1.109.0: o botão do fim
  saiu também da lista vazia, o `#repNova` e o `.rep-vazia`).
- **O alto**: o Buscar ofertas (`data-acao="buscar"`) no `.top-acts`, a linha da última busca saiu do `#sync`; o Ler com
  IA é o `.mic-top.so-ia.ia-top` com o `.top-lbl`, que o `@container` esconde quando falta lugar.
- **Barra lateral**: os itens **Para comprar** (`itemsToBuy`), com o `#side-search-in` e a `#side-items`; o toque leva
  ao item na lista.
- **Falar**: o `openSection(el)` abre o cartão fechado antes do Falar, do Ler com IA e do Adicionar.
- O `fold-all.js` (igual em todos) mostra o botão já com um título que fecha (o `data-min` de início é 1).

## <img src="icons/fuel.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A distância dos postos

`comb_radius(cfg)`: a do Onde, a mesma das lojas (veja a seção seguinte).

- **O mapa**: `fetch_map_gas_stations(raio, cidade)` pede ao Overpass (o `integrations/overpass.py`) os
  `amenity=fuel` em volta da `home()` (`osm_gas_stations`: nome, operador, rua, número, cidade e km) e grava
  `/data/postos_mapa.json` (`{em, raio_km, cidade, postos, cidades}`; `cidades` são as outras cidades do mapa).
  `read_map_gas_stations(raio)` só devolve o de até `COMB_MAP_DAYS` 7 dias e da mesma distância. Sem abrir,
  `COMB["erro_mapa"]` (o aviso) e a última leitura da mesma distância e cidade (`_last_map`) ou, sem ela, a cidade toda.
- **A ANP**: `fuel_fetch(cidade, uf, raio)` busca o mapa antes e passa as `cidades` ao `anp.download(..., other_ones=)`;
  o `anp.read` guarda também as linhas dessas cidades, com a `cidade`. O `/data/combustivel.json` leva as `outras`.
- **A ligação**: `map_gas_station(linha, postos)` acha o posto da linha da ANP pela rua (`street_key`: sem o tipo, como
  Rua e Avenida, e o número à parte) e o número, pela rua e uma palavra do nome (`station_key`: sem as palavras de posto
  e as marcas), pelo único posto da rua ou, sem a rua, por um nome que só um tem. `gas_stations_in_radius` deixa só os ligados
  até o raio, com o `km`.
- **O estado**: `fuel_state` com a distância e o mapa, só os postos do raio e o `raio_km`; um mapa com uma
  cidade que o `/data/combustivel.json` não leu pede a ANP de novo; sem o mapa, o `aviso`; o Atualizar (`buscar`) tenta o
  mapa de novo também depois de um erro.
- **CorrerIA**: o `combustivel` diz «a até N km de casa» e o km de cada posto; o `opcoes` mostra a
  distância (`distancia_postos_km`).

Testes: `tests/test_fuel_radius.py` (uma ANP e um Overpass de mentira, cidades inventadas) e o `ec_fuel`.

## <img src="icons/fuel.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Os Postos no Onde, o preço a cada e o desconto em qualquer loja.

- **Os Postos**: `config.postos` (de início ligado; `gas_stations_on(cfg)`). Na página, o `.pick[data-v="postos"]` no fim do
  `#catsCfg` (o `markedCats` não conta ele); desligado, o `#menu-fuel` e o `#opCombSec` ficam escondidos e o
  `fuel_state` devolve `desligado` com o erro que diz onde ligar.
- **A distância**: o `comb_radius(cfg)` é o `raio_km` do Onde (1 a 100, o `RADIUS_MAX`); o `comb_raio_km` e o `COMB_RAIOS` saíram. Mudar o
  raio no Onde zera o `COMB` da página (o mapa é outro).
- **Etanol vale até quantos % da gasolina**: `config.etanol_ate` (50 a 100; vazio, o `ETHANOL_LIMIT`), o `#option-ethanol`. O `services/ethanol.py` lê e
  decide nos Gráficos, no Relatório, no `abasteca_com` do sensor e no `economia_combustivel`; o `economia_mudar_opcoes` muda (`etanol_compensa_ate_pct`).
- **O preço a cada**: `config.comb_cada` (0 a 365, `EVERY_LIMIT`; `comb_each(cfg)`; os prontos são 7, 15 e 30, e o **Outro** é da 1.144.0), o `#option-fuel-every` de Opções ›
  Combustíveis. O `fuel_right_away()` roda no relógio (`services/clock.py`): com um prazo, os postos ligados e o CEP, começa a
  busca (`_comb_start`) quando o `/data/combustivel.json` é de outra cidade ou passou do prazo.
- **Só o mapa**: com a ANP em dia e sem o mapa do raio, a busca é `map_only` (o `fuel_fetch(..., map_only=True)` lê o
  mapa e só baixa a ANP se ele trouxe uma cidade que ela não tem). A ferramenta `combustivel` pede com `mapa=False`: o mapa
  que não abriu só é tentado de novo pelo Atualizar da tela.
- **CorrerIA**: o `mudar_opcoes` com `postos` e `buscar_preco_a_cada_dias` (o `distancia_postos_km` saiu); o `opcoes` mostra
  os três (`distancia_postos_km` é a do Onde).
- **O desconto em qualquer loja**: o `desc_key(nome)` (`nome:` + o `norm` do nome) guarda o desconto da loja sem rede: o
  marketplace que a busca não trouxe (`mkt:<id>`) e a loja posta à mão (`lojas.adicionar`). O `discount_pct(cfg, rede, nome)`
  e o `store_value(..., nome)` olham a rede e depois o nome; na página, o `discountOf` faz o mesmo (`DISCOUNT_NAME`, `discountName`,
  `discountOfButton`), e o `removeDiscount` tira os dois. O `desconto_loja` aceita uma loja que não está nos preços.
- **Mais › Lojas**: o `#stores-upper` (`.upper-list`) com o `#stores-filters` (o título `#stores-filters-l`, `ui.lojasFiltrosFechado`;
  fechado, o `#stores-filters-val` com «· Só sem fonte de preço» ou «· Todas») e o `#only-no-source` dentro, embaixo do `#stores-line`.
- A barra lateral com o `.side-nav` e a `.side-items` em grade de uma coluna (o nome quebra a linha); a janela do Desconto fixo
  na `.window-form`; o `.fd-box` (o quadro recuado) nos Benefícios, no Como foi testado e na entrega.
- O 404 do `POST` e do `PUT` lê o corpo antes (`_small_body(1)`): no Windows, a conexão caía antes da resposta.

Testes: `tests/test_fuel_radius.py` (`OnTheSpot`), `tests/test_named_discount.py`, o `test_1_70_desconto_e_combustivel` e os e2e
`ec_fuel` (com o mapa dos postos guardado para os 5 km do Onde), `ec_stores` e `ec_car_discount` (a aba Online).

## <img src="icons/bell.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;As lojas e os benefícios a cada X, com o aviso no celular.

- **`app/services/phone_notices.py`**: as pessoas da casa (`person.*`) e os celulares de cada
  uma (`NOTICES.people_list`, pelo aparelho do app Home Assistant entre os rastreadores, guardadas por um minuto) e o envio
  (`NOTICES.submit`: o título com «EconomIA · », o `notification_icon` do app, o `group` e o `channel`, a `url` do painel
  mais o caminho). `stores_text(nomes)` e `benefits_text(linhas)`: até 5 linhas e «e mais N». O `app_address` lê o nome
  do contêiner (`ECONOMIA_HOST` nos testes). No `services/notices.py`, o `NOTICES` com o `ha_api` e o `ws_ha.ask`.
- **Config**: `lojas_cada` (`each_store(cfg)`; os prontos são 7, 15 e 30) e `ben_cada` (`ben_each(cfg)`; 30, 60 e 90), de 0 a
  365, `lojas_aviso`/`ben_aviso` e `lojas_para`/`ben_para` (os `person.*`). O `notify(cfg, k, message, group,
  channel, full_path)` manda só com a chave ligada e alguém escolhido. As lojas e os benefícios vão pelo `notify_found`: o que nenhum celular
  recebeu espera em `avisos_pendentes.json`, e o `notify_pending`, no relógio (`services/clock.py`), tenta de novo de 10 em 10 minutos, por 3 dias.
- **Encontrar lojas a cada**: o `stores_on_the_spot()` no relógio (`services/clock.py`), fora de uma busca, do teste das lojas e de outra
  rodada (`ROUTINE`), quando o `/data/lojas_mapa.json` passou do prazo; numa thread, o `run_stores_routine`: o `refresh_map_stores({})`
  e as lojas com endereço acompanhadas depois menos as de antes (`tracked_store_names`) vão para o aviso
  (`economia-lojas`). O mapa que falhou espera `STORES_WAIT_H` 6 horas.
- **Procurar os benefícios a cada**: o `ben_right_away()`, uma vez por dia (`ROUTINE["ben_dia"]`) e só com a IA: o
  `stores_from_benefits(cfg, of, dias)` (o `benefitStores` da tela: as farmácias, os mercados, os pet shops e as online
  acompanhados, das mais perto, e os marketplaces de Online, sem os procurados há menos de `dias`, até `BEN_BATCH` 20) e, numa
  thread, o `ben_run`: o `club_benefits` de cada uma; três erros seguidos ou a cota acabada param. O `ben_new(before,
  r)` diz o clube que apareceu ou o primeiro benefício que não havia; as linhas vão para o aviso (`economia-beneficios`).
- **Rotas**: `GET /api/avisos/pessoas` → `{pessoas: [{id, nome, celular, eu}]}` ou `{pessoas: null, erro}`;
  `POST /api/avisos/testar {tipo: lojas | beneficios | baixou}` → `{enviados}` ou 400 `{erro}` (o `testar_aviso`: o aviso com
  «Exemplo:» nos celulares de quem está usando, pelo `X-Remote-User-Id`).
- **Página**: o cartão `#opLojasSec` (`h-oplojas`) em Opções, antes da Reposição: o `#option-stores-every` e o `#option-ben-every` (`only-ai`)
  com o `.sub-op.notice-op` (a chave `#opLojas-notice`/`#opBen-notice` e o `#opLojas-who`/`#opBen-who`: o `whoGets(k, tipo)`,
  os `.picks.who` com `data-quem` e o `[data-testar]`). `noticePeople()` pede as pessoas uma vez (no exemplo, Ana e Beto);
  `renderStoresOp()` no `renderProfile`. O `openPath` abre `/mais/lojas` (e as outras telas do Mais), e o `/novo/item`
  vai antes ao Agora (`goTo('lista')`): em Mais › Reposição, o `addNow` abre a Nova reposição.
- **CorrerIA**: a `opcoes` com `encontrar_lojas_a_cada_dias`, `beneficios_a_cada_dias`, `avisar_lojas_novas` e
  `avisar_beneficios_novos`; a `mudar_opcoes` muda os quatro (o Quem recebe só na tela).

Testes: `tests/test_notices.py` e o e2e `ec_notices`.

Os visuais que caíam no GitHub desde a 1.98.0 (a Casa nas Configurações, o Combustíveis no Mais, o Onde sem o Salvar, a
barra lateral sem as categorias das Ofertas) acompanham as telas: `ec_shortcut` (o `#opCombSec` saiu de depois do `#opAtalho`,
que volta a ser o último de Opções), `ec_cov_stores_more` (o `.pick[data-v="postos"]` fora da conta dos tipos), `ec_cov_example` e
`ec_example` (a cidade do exemplo é Exemplópolis; o Buscar dos postos em Mais › Combustíveis), `ec_cov_taps` (o
`data-ir="mais"` abre Configurações), `ec_new_tab` (o caminho `/ofertas/mercados`), `ec_region` (a captura do `#lojasSec`),
`ec_no_connection` (o Combustíveis antes dos postos), `ec_new_item` e `ec_keyboard_keys` (o F4 no Nunca mostrar da Casa; o Adicionar do alto
no lugar do `#repNova`, que some com a lista cheia).


## <img src="icons/monitor.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;As Configurações em duas colunas

Os dois cartões de uma linha terminam sempre juntos, como nas Rondas do CorrerIA. A partir de 1000 px, os painéis `#mp-integracoes`,
`#mp-dados`, `#mp-aparencia` e `#mp-opcoes` (com a `.cfg-pairs`) ficam em linhas de dois, como as Rondas do CorrerIA: a
grade de duas colunas com o `gap` de 18 px e o `align-items: stretch`, então os dois cartões de uma linha têm a altura do
maior; o `.folded` fica com o `align-self: start`. Os escondidos (a busca, a IA desligada) não ocupam lugar. O
`cfgPairs()` só põe a `.mosaic-one` (menos de dois à vista: o que sobrou na largura toda), chamado pelo `ResizeObserver` de
cada cartão (`cfgPairsObserve`, no `begin()`; o `cfgPairsAfter()` junta os pedidos num `requestAnimationFrame`). A
Casa continua com as duas `.col` dela. No cartão de meia largura, o Criar backup e o Ver backups ficam com
`repeat(2, minmax(0, 280px))` e o Baixar de cada linha do Exportar vai para a direita (`margin-left: auto`). Teste:
`ec_desktop` (Dados, Integrações e Opções em linhas de dois terminando juntas, e nenhum botão fora do cartão).


## <img src="icons/clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Agora, as Ofertas e o Roteiro no padrão

As opções ocupam a largura toda; os Cupons e clubes ficam abaixo do Destaque para você, que fecha e abre; o Procurar fica no
alto, também com o abrir e fechar; e o Roteiro e a Preparação são dois cartões.

- **Agora**: o `.hero` virou um `div` com o `section.panel.lists-wrap#listasWrap` (o `.sec-head` com o `#h-listas`), o
  `.receipt-wrap` (com o `aria-label` de antes) e o `section.panel.opps#heroChips` (o `renderHero` põe o `id="h-opps"` no
  título e chama o `appliesFolds()`: as Oportunidades fecham como os outros cartões; o `.panel.opps` sem o respiro do
  `.panel`). A partir de 1000 px, o `grid-template-areas` `"recibo listas" "recibo opps"` (sem as listas, só `"recibo
  opps"`), com o `align-items: start`. A `.listas-bar` dentro do cartão quebra a linha (sem a rolagem de lado).
- **O cartão do item** (`cartao` no `renderList`): o `comprei` (o botão) e o `acoes` sem o chip do Home Assistant. No item
  sem preço, o `.i-best` só com o `.lbl`, o `.i-wait` e o `.i-tried` (a sugestão, `sug`, num `span` dele, com a frase do
  toque); o `.i-actions` com a `.quantity` (`grid-column: 1/-1`), o `.i-search` e o Comprei hoje (numa linha só, `white-space:
  nowrap`, com 8 px dos lados e 6 entre o ícone e o nome; o `.i-actions > .ic-btn` está nos botões do `semCorte`, que tira
  o ícone dos dois juntos quando falta lugar; em 320 px, os dois com 50 px); depois o `buttons('')`. O
  `.item > .i-actions{margin-top:auto}` deixa os botões embaixo dos cartões da grade (os de uma linha alinhados). Saiu o
  `.i-buttons` de 250 px à direita do computador: os botões na largura do cartão, dois por linha. No grupo, o último
  item com a sombra da direita (`1px 0 0`), a linha em pé até o fim.
- **Ofertas**: o `.cats` sem o `max-width`; o `#of-line` (`.search-line`, o `#of-search` e o `#of-fold-all`, com o
  `data-escopo="#v-ofertas"`) logo depois da `.catbar`; o `.of-filters` só com o `#filters`. O Procurar vale para os
  cupons (`findCoupon`, pelo `homeSearch` que o `findOffer` também usa; o `renderCoupons` filtra e diz «Nenhum cupom com
  “…”.»). O `#resumo` é a `section.panel.of-summary` com o `#h-ofresumo` e a `.summary` dentro (o `renderSummary` continua a
  esconder o cartão vazio); a seta do Destaque é a de ir (→). A `.of-grid` no lugar da `.cols`: a partir de 1000 px, a
  grade `"ofertas resumo" "ofertas cupons"` (`1.65fr` e `1fr`, o `align-items: stretch`); no celular, Resumo, Ofertas e
  Cupons.
- **Roteiro**: a `.fold-all-line` do `#v-roteiro`, a `section.panel.campos.route-prep#rotPrep` (o `#h-rotprep`, a frase e o
  `.route-ctrl` com os grupos e a `.rot-chaves`, as duas chaves numa linha) e a `section#roteiro` com o `#h-rot` e o
  `#route-result`. O `.route-ctrl` com 18 px entre os campos e o `.group` com 7 px do título às escolhas; o `.sub-op` do carro na
  largura toda.

Testes: `ec_offers` (o Procurar no alto e nos cupons, o Resumo que fecha), `ec_find` (o item sem preço), `ec_lists`
(o cartão Listas antes do cupom), `ec_desktop` (as Ofertas e o Resumo com os Cupons, as categorias na largura toda, o cupom
e as Oportunidades lado a lado), `ec_route_plan` (os dois cartões e os vãos) e o `test_panel_standards` (o Resumo).

## <img src="icons/map-pin.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O CEP pela BrasilAPI e o Roteiro sem o combustível

- `cep_address(cep, network=True)` (`integrations/postal_code.py`): `GET {BRASILAPI}/cep/{versão}/{8 números}`, com a versão da tabela `api-versions` (o `OFERTAS_BRASILAPI` aponta para a falsa
  do `tests/support.py` nos testes), com o `User-Agent` do app. Devolve `{cep, rua, bairro, cidade, uf[, lat, lon]}`, ou
  `{cep, nada: True}` (404/400), guardado em `/data/cep.json` (180 dias; o que não existe, 1 dia); sem resposta (sem
  internet, 5xx), `None` e nada guardado. As coordenadas da BrasilAPI (open-cep) são as do centro da cidade: guardadas, mas a
  distância continua da `zone.home` e do mapa. `address_txt(g)`: «Rua, Bairro, Cidade - UF».
- `GET /api/cep?cep=`: o achado com `ok` e `endereco`; `{ok: false}` sem resposta ou CEP incompleto.
- A busca com IA: «perto do CEP X (rua, bairro, cidade - UF)» só com o guardado (`_home_cep`, `network=False`: a busca não
  espera a BrasilAPI) e o `endereco` das lojas de `lojas.adicionar` (`{categoria, nome, site?, cep?, endereco?}`).
- CorrerIA: `economia_cep` (o endereço do CEP mandado). 1.113.0 (privacidade): o CEP e o endereço da casa nunca saem por
  uma ferramenta: sem `cep`, o `_tool_cep` pede o CEP (antes devolvia o da casa) e o da casa mandado não vem marcado; o
  `economia_opcoes` devolve `tem_cep` (sem o número) e o `cep` do `economia_mudar_opcoes` responde «CEP da casa trocado»,
  com a BrasilAPI só conferindo. A tela continua com o endereço (`/api/cep` e `/api/versoes`, só pelo ingress). Teste:
  `test_cep.HomeDoesNotLeave` (todas as ferramentas de leitura, com e sem argumentos). Os argumentos do carro do Roteiro respondem que ele saiu.
- A página: `zipAddress(cep, cb)` (o `CEP_ADDR` na memória; no exemplo, um endereço inventado), o `#cepEnd` embaixo do CEP
  de Configurações › Casa (`renderHomeCep`, também no `input`) e, em Mais › Lojas, o `#new-store-cep` que preenche o
  `#new-store-end` (`dataset.doCep`: só o vazio ou o que o CEP anterior pôs). Testes: `test_cep`, `ec_cep`.

### A foto do consumível na Reposição

O EconomIA não guarda foto de produto (nem da lista, nem do
código de barras, nem das ofertas); os remédios do CronologIA não têm foto. Do InventarIA 1.179.2: o `/api/integracao/consumiveis`
diz `foto: true` no consumível com foto, e `GET /api/integracao/consumiveis/<id>/foto` (com a chave, só leitura) dá a miniatura
da capa (a de `thumbs/`, JPEG). O `consumiveis_inventaria` passa o id como `foto` em cada item do `/api/reposicao/fontes`; o
`foto_inventaria(id)` pede a miniatura, confere o JPEG (até 600 KB) e guarda em `/data/fotos-rep/<id>.jpg` por um dia (sem
resposta, a guardada, mesmo velha; o 404 apaga a guardada; as sem pedido há 30 dias saem). A página pede
`/api/reposicao/foto?id=` (404 com a chave **Consumíveis do InventarIA** desligada): o navegador nunca fala com o InventarIA.
Na linha (`renderRestockList`, `restockPhotos`), o `img.restock-photo` à esquerda, como a `.thumb` do InventarIA (56 px; 48 px até 480 px;
cantos de 6 px; 14 px e 12 px até o nome), com o `data-rep` (o toque abre o Editar); a que não carrega sai da linha e fica em
`RESTOCK_PHOTO_FAILED`. Sem foto, a linha fica como era. Testes: `test_repeat_photo`, `ec_repeat_photo`.

### A busca de cada item, a fila e o parecido

Antes havia uma busca só para tudo: o segundo pedido era recusado, e a página guardava um item só. Agora o servidor tem a fila (`request_search`, `_advance_queue`): a busca de tudo
e o Comparar de cada oferta entram em `QUEUE`; os itens, em `SEARCH_ITEMS` (`fila`, `buscando`, `pronto` ou `erro`, com a
mensagem), juntados até `MAX_FOCUSED` na vez deles. Uma por vez, a mais antiga primeiro; nada é recusado (o `/api/buscar-itens`
devolve o estado de cada item; o `/api/buscar` e o `/api/comparar`, `fila`). Cada busca guarda a sua vez (`state.SEARCH["vez"]`) e
só solta a dela (`_release`); a que passa do tempo (`TIME_SEARCH`: 30 min a de tudo, 6 min as outras) solta a vez sozinha
(`busy_search`), e o item que estava buscando vira erro. O `/api/busca` (`search_state`) diz a fila, os itens, as ofertas
do Comparar (`comparando`: a que roda e as da fila) e a de tudo (`tudo`: `buscando` ou `fila`). Na página, `SEARCH_IT` (o estado
de cada item, pelo nome) e `COMPARING` (de cada oferta): o card diz **Na fila** ou **Buscando…**, o erro fica só nele
(`.i-error`), o toque de novo só diz o andamento, e o item que termina mostra o preço sem esperar os da fila. O Buscar ofertas
gira só com a busca de tudo. O CorrerIA (`buscar_agora`) usa a mesma fila. O diagnóstico ao vivo (as duas
lojas com busca no site, um lava-louças em pó de marca conhecida): as duas responderam e acharam; 4 de 5 jeitos de escrever
tinham preço nas duas. O que caía era o tipo escrito de outro jeito que a loja ("sabão em pó para lava-louças" contra
"Detergente em Pó para Lava-Louças"): uma loja não devolveu nada, a outra devolveu os produtos certos e o casamento recusou
todos (a primeira palavra não batia). O `direct_search` do Buscar item (`relax`), quando nada casa pelo nome, procura cada vez
mais solto (`relaxed_terms`: sem o tamanho e a embalagem; a marca e o tipo; só o tipo) e casa pelo `home_loose` (a marca,
as restrições e as palavras menos a primeira); o achado assim fica em `/data/parecidos.json` por loja (`store_similar`; o
achado pelo nome tira a marca), vem no `/api/estado` (`parecidos`) e o card diz **Parecido**. Não ensina o código de barras nem
a seção. Fora do Buscar item (a busca de tudo, o Comparar) não relaxa: seriam centenas de pedidos a mais. E o «não achei» só
quando alguma loja respondeu: o `http_json` e o `download` contam as respostas (`RESPONSES`); sem nenhuma, o
item fica com o erro `DID_NOT_REPLY`. Testes: `test_search_queue`, `ec_cov_item_search`.

### O Novo item, o Mover itens e a Preparação

O alto da janela não tem o Ler com IA, que já está no Adicionar. O `#text-btn` marca com o `aria-expanded` (o visual do `.read-tile[aria-expanded="true"]`, como o Histórico e o
Código de barras); `panelOpen` e `closePanels` fazem um de cada vez; o popstate da janela, com uma caixa aberta, fecha só
ela e volta a entrada da janela (`DLG_SKIP` e `history.forward`, como no «Salvar as mudanças?»); o `openItemDialog` abre com tudo
fechado (menos na volta do Falar, `ADD_SPEECH`). Saíram o `#fotoFechar` (a caixa das fotos sai com a última foto) e o
`[data-acao="ler"]` do alto. O Onde comprar e a Lista do Novo item (`#new-aisle-choice`, `#new-list-choice`, com o valor em
`#new-aisle` e `#new-list` escondidos) e o Mover para e o Todos do Mover itens são `.seg.choices`: 50 px, numa grade até a
borda do campo (`auto-fit`, no mínimo 6,5em), o escolhido cheio na cor do app, sem o ✓; o Todos, sozinho no campo, vai de borda
a borda. O select do Onde comprar no pé do cartão do item continua (não cabe em botões no meio cartão). Na Preparação do Roteiro,
o `.route-lists` perdia para o `.route-ctrl > .group` e a Lista ia para a linha do Paradas: agora a linha dela. Testes:
`ec_tiles`, `ec_choices`.

### O Escolher a marca

**O item sem marca** (`generic_item(nome, cfg)`): de 1 a 3 `search_words`; nenhuma palavra é marca (as `palavras` das linhas
«Marcas ·» da lista pronta que nenhuma linha sem marca usa, ou uma marca do `vocab()["marcas"]` que não é palavra de item comum
nem `is_kind`) e nenhuma sequência de 2 ou 3 palavras está no `vocab()["marcas"]` ("campo verde"); o item não tem código de
barras (`list_eans`); e não é a granel: uma linha igual do Hortifrúti, do Açougue ou das Frutas e verduras da lista
pronta, ou o começo de 2 ou mais delas ("Banana"; o "Feijão-verde" sozinho não tira o "Feijão"); da Padaria, só se nenhuma
linha de marca começa por ele ("Pão francês" sai, "Pão de forma" fica). `_ready_list_brands` lê o `common_items.txt` uma
vez (pelo caminho do `ITEMS_FILE`).

**A busca**: a página manda `POST /api/marcas {item, so_generico: true}` no `searchItem` (o antigo virou `searchPrice`; os
Similares e a Conversa usam ele); com marca, `{generico: false}` e a busca de sempre; sem resposta (servidor antigo, sem
conexão), também. Sem marca, `request_brands` põe `{"tipo": "marcas"}` na `QUEUE` (o `_advance_queue` chama `search_brands`, 6 min
no `TIME_SEARCH`), a não ser que haja uma busca fresca (`FRESH_BRANDS`, 6 h) ou ela já esteja na fila. `brands_in_stores`
usa o mesmo laço das lojas do CEP da busca direta (`_zip_direct`) e o mesmo casamento (`alternatives`, `search_vtex` com 40
produtos, `home_list`, `filter_section`; sem nada, `relax_vtex` e `parecido`), e guarda todos os produtos que casam, não só o
mais barato: o mesmo produto em várias lojas é uma linha (o EAN ou o `norm` do nome), com o menor preço, a loja, as lojas
(preço, link, categoria, site), `quantidade`, `unidade` e `por_unidade` (pelo `name_size`, também no "6x1L" e no "com 30 unidades") e a foto (o
`search_vtex` agora devolve `marca` e `foto`, o `imageUrl` do item). Ordem: a unidade da maioria primeiro, do menor preço por
unidade. Fica em `/data/marcas.json` (`store_brands`, uma por item; sai a de mais de um mês e, depois de um dia, a do que não está na lista, no Histórico nem na Reposição), com os endereços das fotos à parte, em `/data/marcas_fotos.json`. «Não achei» só com alguma loja
respondendo; sem nenhuma, `DID_NOT_REPLY`; sem loja no CEP, o aviso de Mais › Lojas. O erro fica em `BRAND_ERRORS` (o tempo
do `ITEM_GUARD`). O `showSearch` trata a `marcas` como a `itens` (o erro fica na janela).

**O que a janela lê**: `GET /api/marcas?item=` (`item_brands`): `{item, estado (fila, buscando, erro, pronto ou ""), msg,
gostos (o amar e o odiar ligados: `tastes_enabled`), em, parecido, lojas, linhas}`; cada linha ganha `amado` (`_loved_in`: as
palavras do amado no nome e na marca; o amado que é só o nome do item não conta) ou `odiado` (`disliked_at`), e a ordem é amados,
o resto, odiados. Os odiados aparecem só aqui (a exceção ao `without_disliked`). A foto vem por
`GET /api/marcas/foto?id=` (`brand_photo`): só o endereço que a loja deu na busca guardada, a VTEX na de 120 px (ou 600, na foto grande), JPEG, PNG,
WebP ou GIF conferidos pelos primeiros bytes, até 1,5 MB, guardada só na memória (`BRAND_PHOTOS`, 120): o EconomIA não guarda foto de
produto no disco, e a CSP (`img-src 'self'`) não deixa o navegador falar com a loja. `POST /api/marcas/escolher {item, chave}`
(`choose_brand`): os preços da linha, em cada loja, vão para o documento `ofertas` com o nome do produto (`build_item`,
`normalize`, `blend_result`) e o EAN para o `/data/casados.json`; a página troca o nome do item como o Trocar por este do
similar (o nome de antes para o Histórico, `SELL_UNDO` e o `toastUndo`) e põe o `ean`.

**O Amar e o Odiar**: `POST /api/gostos {nome, tipo, gosto, porque?, at?, by?}` (`mark_taste`) manda ao InventarIA
`POST /api/integracao/gostos` com a chave do `share/inventario/integracao.json` (o `url` e o `ip_url`, como o `foto_inventaria`),
só o nome, o tipo e o gosto (`porque`, `at` e `by` só no Desfazer, o que o InventarIA devolveu em `antes`). 409 com os
Consumíveis desligados ou o InventarIA sem a rota (404: «Atualize o InventarIA»); 400 e 409 de lá passam a mensagem; o resto,
502. Gravou, `_apply_taste` muda os gostos guardados (`TASTES`) na hora: a janela (que lê de novo e se reordena), a dica do
Novo item (o `TASTES_PG` da página vem na resposta) e o coração dos itens (`recarrega`). A página: `brandTaste`, `postTaste`,
`toastTaste` (o `#taste-undo`). `_clean_tastes` lê também os `amados` de fora do inventário (`{tipo, nome, porque?}`).

**A dica do Novo item**: `readTastesPg` (o `/api/gostos`, que agora diz `ligados`; de novo depois de 1 minuto), `tasteHint` (250 ms
depois da última tecla; `tasteMatches`: as palavras escritas dentro do nome, a última pela metade, ou o nome inteiro dentro do
que se escreveu, sem o plural) no `#add-taste`: até 2 amados (`[data-usar-gosto]` põe o nome no campo) e o primeiro odiado, na
cor `--warn`. Nunca impede o Adicionar.

**O CorrerIA**: `escolher_marca {produto}` (`_tool_brands`, só leitura): sem busca fresca, começa uma e diz para perguntar de
novo em 1 minuto; pronta, todas as linhas (até 7.000 letras; as outras pelo `a_partir_de`, que o fim da resposta diz) com o preço, a loja, o preço por litro, «Vocês amam» e «Vocês não gostam».
Testes: `test_brands` (e o `InventariaGostos` de mentira), `ec_brands`; o `ec_summarized`, o `ec_cov_item_search` e o
`ec_cov_stores_more` foram para o `searchPrice` (o «Arroz 5 kg» é sem marca).

### O que o Buscar item conta como o item

`home_list` e `home_loose` terminam em `_without_others`: o produto em que o tipo do item aparece numa forma composta de
`COMPOUNDS` ("leite de colonia", "doce de leite"), só se a pessoa não escreveu essa forma, sai; a forma geral ("<tipo> de
<x>", "<x> de <tipo>", achada por `_compound` na primeira vez que o tipo aparece) sai quando os achados do tipo sozinho são
2 ou mais e não menos que os compostos; o produto com uma palavra de `COSMETICS` (no nome ou na seção da VTEX) sai do item
sem nenhuma palavra de `PERSONAL`. A busca solta exige `kind_words(item)`: as do `core_kind` (o nome até a forma de
`KIND_SHAPE`, ou a primeira palavra) ou, com "para <uso>" depois da forma, a forma e o uso.

Preço à parte: `merge_item` anota em `dest["a_parte"]` ("tamanho") o preço de uma entrada sem base, ou de outra medida,
quando o item tem base; o `blend_result` guarda esse "tamanho" na próxima busca e a loja buscada de novo com tamanho
sai dele. `item_offers` junta o "kit" de `unusual` e só manda o `a_parte` quando sobra algum preço comparável (`set_aside`); o "baixo" vai sempre, também sozinho, quando a IA leu e o histórico desmente. Na
página, `pricesOf` deixa de fora o `a_parte` e põe o parecido (`SIMILAR`) depois; tudo o que o cartão calcula sai dela.

### O que a simulação achou

A simulação (`tests/simulation`, ~5 mil cenários sem internet, com o `known_failures.json` do que ainda falta) mostrou:
`_without_others` confere `COSMETICS` só no nome (o `home_list` e o `home_loose` recebem `nomes`, os nomes sem a marca e a seção
da VTEX); `_compound` só tira o "<x> de <tipo>"; `_only_denied` recusa a palavra do item que só vem depois de "sem" ou "zero";
`head_matches` aceita o tipo logo depois de outro tipo quando `_family` diz (a seção da loja fala do item, ou o `antes_de` dos
nomes vistos mostra que o item costuma vir assim) ou, na `direct_search`, com `segunda=True`, e depois a busca tira esses
produtos quando outra loja tem o item com o tipo na frente (`kind_in_front`). A `direct_search` deixa a busca solta para
depois do laço das lojas: `item_category` (o setor escolhido; a seção de bicho ou de saúde na metade ou mais dos achados;
as lojas que mais acharam) decide onde ela roda, e `without_outside_section` (também no `filter_section`) tira a seção de bicho do
item que não é de pet shop e a de saúde, numa loja de outra categoria, do item que não é de farmácia. `core_kind` guarda
o "<tipo> de <x>"; a busca solta tenta ainda a primeira palavra, e o `home_loose` recusa o "<tipo> de <outro tipo>"
(`_other_of`) e a outra variedade que os nomes vistos conhecem (`_other_subtype`). A medida do nome é lida só no
`matching/size.py`: o `read` devolve o total, quantos vêm, a medida de cada um e, no saco de lixo e no copo, o que cabe
(`capacity`: o que se compra são as unidades); antes ele tira o que não é o que vem (o que rende, a largura, a dose, o Pague). O
`fits` diz se o produto é do tamanho do item; o `_usual_size` do `build_item` escolhe o tamanho de sempre (os rolos antes dos
metros; no item contado em unidades que a loja só vende por quilo, o da loja, com `base.da_loja`, e a tela e a IA escrevem «o quilo»).
Um jeito novo de a loja escrever é mais uma linha na tabela do `tests/test_size.py`. `learn_names` zera `stats` e `assoc` quando entram nomes (o
`linked` dava KeyError e a loja sumia); `merge_item` larga a entrada de outra medida; `list_data` deixa o `a_parte`
fora do mais barato e da economia; `unusual` usa `qty_ok` (o `number` arredonda 3,5 g para zero).

O `search_items` grava em `/data/procurados.json` (`SEARCHED_ONES`, 60 itens) o que `_searched` anotou na `direct_search`,
na `search_shopee` e na `search_aliexpress` (achou, nada, falhou) e o estado da IA no online (ok, falhou, desligada,
sem_online e, da 1.153.0, `pela_api`, com todas as marcadas pela API, e `nenhuma`, sem loja marcada). Com a IA a caminho, ele junta antes o que os sites acharam e põe "online" na mensagem do item, que continua
"buscando" (a página recarrega nessa hora e mostra «Buscando online…»).

### O Avaliar

`request_rating(produto, atual, de_novo)` (o `POST /api/avaliar`) devolve a guardada (200) ou põe a busca numa thread
(202, `RATING_NOW[chave] = buscando`); a página lê o `GET /api/avaliar?produto=&atual=` a cada 2,5 s
(`rating_state`: buscando, pronto, erro ou novo; com a guardada e um erro novo, pronto com o `erro`). A chave é o
produto normalizado e, nos Similares e no Comparar tamanhos, o item de agora (`rating_key`), porque o veredito
muda. `rate_now` chama a IA com o uso `avaliar` (a de pesquisar, se for uma tarefa de IA) e as
`rating_instructions`; `{"erro": "sem_busca"}` vira o `without_search()`, texto solto vira erro. `clean_rating` só deixa o
que tem link (`url_ok`): as fontes (a nota de 0 a 5; "de" 10 vira 5; `_qty_ratings` lê "1.250 avaliações"), a média
pesada pelo número de avaliações, até 3 prós, 3 contras e 3 alertas, e o veredito (o `comparado` só com o item de agora;
sem link próprio, o da primeira fonte). Sem fonte, pró, contra nem alerta: `nada`. Fica em `/data/avaliacoes.json`
(`RATINGS`, 30 dias, as 300 mais novas). A ferramenta `avaliar_produto` do CorrerIA espera a IA (sem a thread) e
some sem a IA (`KEY_TOOLS`).

### As armadilhas da simulação

Os 5 maiores padrões das falhas conhecidas «armadilha» e o «macarrão de sêmola» da rodada ao vivo. `_compound` tira o
"<x> de|para|com|sem|sabor|em <tipo>" sempre (`LINKS_BEFORE`), menos o corte e a embalagem (`PORTION`) e a forma (`WORD_FORMS`:
"Detergente em Pó para Lava-Louças"; o tipo que é a forma com o resto do item depois: "pó lava louças"); a ordem conta (o "escrito" só quando a pessoa pôs o x antes do tipo). `_without_others`
chama `_something_else`: a palavra derivada (o tipo com mais de uma letra a mais que não é plural nem "-dor": "cafeteira"; o
"-ão" sem o o: "pimenta"), o hífen nos nomes brutos (`home_list` manda os textos quando não tem `nomes`: a Shopee) que o item
não cita, menos a marca, e `_qualified`. Esta usa `_kind_shapes(w)`: dos nomes vistos que começam por w, quantos são o
tipo sem "de|em <x>" logo depois nem "para" (`plano`) e quantos têm cada forma. "<tipo> para <x>" com x de `FOR_ANOTHER` sai
com a forma conhecida (3 ou mais), em minoria (até o `plano` e menos da metade); no item de uma palavra, "<tipo> [forma]
de|em <x>" sai com a forma conhecida abaixo do `plano` e de 40%. Abaixo do dobro do `plano` é "empate": a `direct_search` tira
(`over_qualified`, numa `poda`) quando outra loja tem o item sem isso e guarda `SIMPLE_FOUND`, que a `search_shopee`,
logo depois, confere. Na busca solta, `_other_specific` recusa o produto sem nenhuma palavra do item depois do tipo que
traz outra ("de <y>" ou "<tipo> <y>"), quando os nomes vistos conhecem as duas formas (`_seen`, 3 ou mais) e y não tem a raiz
de uma palavra do item ("dental" e "dentes"). No `home_list`, o `_other_subtype` também vale, com a variedade do item de 4
letras ou mais e `_other_variety` (a variedade do produto quase nunca vem com a do item nos nomes vistos: "instantâneo" e
"espaguete", não "UHT" e "integral").

### Os Gráficos e o Relatório

`charts_economia.py` é puro (sem o servidor): `data(paid_items, day_prices, expenses, rep_items, purchases, today, comb, item_list,
restock_time, …)` faz as contas (`comparacoes`, `pago_acima`, `economia`, `gasto`, `cesta`, `reposicao`, `combustivel`), os blocos
(`blocks`: id, título, pergunta, sinal, frase, o `vazio` (o que falta), desenho, `numbers`, legenda) e o `summary`. `to_screen(d, wid,
full_screen)` desenha o SVG (`svg`, do `chart_drawing.py`, com o título e os números para o leitor de tela e com `var(--accent)` e
`var(--deal)`, as cores do tema) na largura do cartão da página (1.144.0: a letra fica com 12 px em qualquer tela), `generate_pdf` faz o PDF pelo `pdf.py` (A4, o cartão do
app, os números, os blocos, os itens com `items=True`, a marca CorrerIA Code no pé) e `indicators(d, with_charts)` o
JSON do CorrerIA (com `graficos`, as séries em poucas linhas; menos de 6 KB).

No servidor, `charts_data(cfg, of, hoje)` lê documento `pagos`, documento `precos_dia` (o `_note_prices` guarda agora a média
das lojas como terceiro valor do dia, só com mais de uma loja e sem as à parte), documento `gastos` (`expenses_read`; sem o
arquivo, começa dos preços pagos), as compras da lista e do histórico, a Reposição (`restock_items`, a hora de repor
sem os que já estão na lista) e, com `gas_stations_on`, documento `combustivel_mes`. `expense_record(data, store, total, source,
product)` é chamado pelo `comprei` e pelo Quanto pagou? (`item`, ou `compra` para o total de vários) e pela nota lida pelo CorrerIA (`nota`; a mesma nota não soma duas vezes, o
mesmo item no mesmo dia e loja fica com o último preço); `comb_month_record` pela busca da ANP (a leitura com mais
postos fica; outra cidade começa de novo; os postos das vizinhas, com `cidade`, só entram na média quando a da casa não tem nenhum). As rotas: `GET /api/graficos?larg=&cheia=` (o `to_screen`) e `GET /api/relatorio.pdf?itens=1&cor=%23RRGGBB&tinta=%23RRGGBB`
(`Content-Disposition: attachment`). A ferramenta `indicadores` não marca o uso sem `graficos: true`.

Na página, `loadsCharts` busca `api/graficos` ao abrir Mais › Gráficos ou Relatório; enquanto carrega, o que está à
vista fica com a classe `lendo` (opacidade, com atraso de 0,15 s, sem animação com o movimento reduzido) e `aria-busy`.

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A oferta é o item (a IA do EconomIA)

As ferramentas do CorrerIA casavam a oferta com o
item pelas letras (`all(w in norm(produto))`): «ovo» no «Ovomaltine», «leite» no «Leite condensado», «arroz» na «Farinha de
arroz», e o número ficava de fora («Arroz 5 kg» no de 1 kg).

- `offers_for_item(item, ofertas)` → `(mesmas, outras)`: a regra do Buscar item (`home_list(..., translate=False)`: o tipo
  na frente, `word_matches`, os `COMPOUNDS` e o «<x> de <item>» do `_without_others`), sobre o `offer_term` (o nome sem o
  « · tamanho»), com o outro número das palavras curtas (`_in_item_number`: «ovo» ↔ «ovos», «pão» ↔ «pães», como alternativas
  do «ou»). Com tamanho no nome do item, a oferta de outro tamanho ou de outra medida (`offer_size`,
  `size.fits`) vai para `outras`; a sem tamanho e a por quilo (`unidade`) contam. Usam: `list_offers` (o sensor e o
  `economia_promocoes`), `_tool_price` (sem tamanho na pergunta, o do item da lista: «arroz» → «arroz 5 kg») e
  `_tool_offers` (a `busca`; sem nada, a palavra inteira no nome pelo `same_item.words`, com o aviso «Nenhuma é … mesmo»,
  menos para uma marca do vocabulário).
- `_live_offers` tira a oferta com `valido_ate` antes de hoje, como os cupons.
- O tamanho e o preço por medida: `size_txt` («500 g», «1,6 kg»), `by_measure_txt` («R$ 4,98 por kg»; nada com 1 da medida),
  `_list_bases` (o `base` de cada item do documento `ofertas`). `_offer_row` põe o tamanho (ou «por kg», com `unidade`);
  `_prices_row` (o `economia_preco`) põe, em cada loja, o preço por medida, o dia do `vistos[rede].em` quando não é o da
  busca e o porquê do à parte (`SEPARATE_TXT`); o `_tool_list` põe o tamanho de sempre e o preço por medida do mais barato,
  e os outros sem o à parte. O dia: `_when_search` («da busca de 12/12/2026», o `gerado_em`).
- **Este nome é aquele item?** tem uma regra só, o `matching/same_item.py` (`compare`), com três respostas: `SAME` (é), `MAYBE` (pode ser) e `OTHER` (não é).
  A irmã na tela é o `web/helpers/same-item.js`; o `tests/test_same_item.py` tem a tabela dos pares certos e compara as duas. O nome é lido sem a medida, o plural e
  as ligações («de», «com»), mas guarda a letra que diz qual é (a Vitamina C, a Fralda P), a dose e o «sem». O nome curto que só diz menos é o item (Leite e Leite
  integral); o que o outro diz a mais e muda o produto (`CHANGES`, `VAGUE`, um «de x» fora do `USUAL_PAIRS`) pode ser. O que cada parte faz com o «pode ser»:
  - **A IA** (`find_one`: a lista, a Reposição) e o histórico de preços perguntam, e nunca escolhem. A Conversa não oferece a ação.
  - **A Reposição, o InventarIA, a foto, os Gráficos e a nota** só usam o que é.
  - **O Já tem em casa** mostra, com o nome.
  - **O item novo** pergunta também no que é (`services/same_question.py` e `web/screens/same-question.js`): «Já há … É o mesmo?». O que entra sem ninguém para
    responder leva o campo `parecido_com` no item da lista, até a resposta.
  - **A busca** tem a regra dela (`match.home_list`), que só confere aqui a letra do item (`lacks_code`).
- `_index_in_list`: o `find_one` na lista; sem ninguém, com um erro de digitação por palavra (`_near_word`: 4 letras ou mais, a primeira igual, 1 erro, 2 a
  partir de 8 letras, pelo `_distance`). Mais de um, ou um que só pode ser: `AmbiguousError` (um `ToolError` com os candidatos), que o
  `_tool_price` mostra item por item.
- As perguntas de teste: `tests/llm/questions.json` (25, com as ferramentas esperadas, os argumentos-chave, o que é errado e
  o `nao_deve`), conferidas pelo `tests/llm/test_questions.py` (as ferramentas existem e os argumentos valem pelo esquema; a
  casa de teste responde). `tests/llm/run_app.py` pergunta à IA do Home Assistant de verdade (`ECONOMIA_HA_URL` e
  `ECONOMIA_HA_TOKEN`, só no ambiente), roda as de leitura numa casa de teste (`build_home`) e dá a nota; à mão, nunca no CI.
- A simulação: a categoria `oferta` do `tests/simulation/test_scenarios.py` (`c_offer`) passa as armadilhas, os cosméticos,
  o de outro tipo e os outros tamanhos de cada item do `items.json` pelo `offers_for_item`.

## <img src="icons/tags.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O gasto por tipo de loja no indicadores

São mais dados para o CorrerIA: o `mensal` do
`indicadores` só tinha o `gasto_mes`, e o «Orçamento × realizado» do CorrerIA lê `mercado` e `farmacia`.

- `charts_economia.expense(expenses, today, store_kind=None)`: cada mês ganha `tipos` ({mercado, farmacia, petshop}: o gasto de cada
  tipo, com a mesma regra do total: a nota vale pelo todo do dia na loja). A loja sem tipo e o gasto sem loja ficam só no
  total. `charts_economia.data(..., store_kind=None)` passa adiante; `indicadores` põe no `mensal` os `EXPENSE_KINDS` com valor.
- `store_kind(cfg, of)` devolve a função: primeiro as lojas do `followed_networks` (a categoria pelo
  `CAT_KIND`; o mercado da região, `regional`, é mercado; a online e o marketplace, nenhum), pelo nome igual ou um dentro
  do outro (o nome só de palavras gerais, «Mercado», não vira o «Mercado Livre»); depois o `mkt_id` (nenhum) e as palavras do
  `STORE_OWN_WORDS`. O `charts_data` passa `store_kind=store_kind(cfg, of)`.
- Os testes: `ExpenseByKind` e `Server.test_o_tipo_da_loja` /
  `test_o_gasto_por_tipo_no_indicadores`, no `tests/test_charts.py`.

## <img src="icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Comparar pelo sentido (embeddings do Gemini)


- `app/ai/embeddings.py` (só biblioteca padrão, sem nada do app: pode virar arquivo igual): `via_correria(texts, central, key, app)` («Embeddings pelo CorrerIA v1»: POST `<url><rota>` e, de reserva, o `ip_url`, com `Authorization: Bearer` a
  chave do `share/economia/correria.json` e `X-App: economia`; `{"textos", "tipo"}` → `{"modelo", "dim", "vetores"}`; 401 e
  403, 429 com `espera`, 503 com `erro`), `SemanticError` (`code`, `waits`), `Cache` (`/data/sentido.json`, 600, o
  sha256 do modelo, da dimensão e do texto normalizado → float16 em base64, as 4.000 mais novas) e `vectors(texts, ask_for,
  cache, model)`. O modelo e as medidas dele vêm da tabela `ai-models`; os textos por pedido, do `central.json` (sem ele dizer, `BATCH` = 100).
- No servidor: `HUB_FILE` (`share/correria/central.json`), `semantic_mode(cfg)` (o `cfg["sentido"]`: correria
  ou desligado; sem escolha, o CorrerIA quando o central.json tem os embeddings e a integração com o CorrerIA está ligada),
  `semantic_status` (para a tela), `semantic_vectors` (do cache e da rede; o 429 para os pedidos pelo `espera`; erro → None,
  com o motivo no `_SEMANTIC["erro"]` e no registro), `_semantic_request` (cada pedido no Uso da IA, o tipo `sentido`),
  `_meaning_of(cfg)` (None com tudo desligado: nada roda) e `testar_sentido`.
- A regra (`_by_meaning`, no `offers_for_item`): os candidatos passam pelo barato (a palavra do tipo inteira no nome, ou
  as letras já batendo; a oferta vencida já saiu e o tamanho continua à parte); a medida `aceita` (0,86, do `ai-models.json`) ou mais, com
  a `margem` (0,04) sobre o outro item da lista mais parecido, é o item; abaixo de a `recusa` (0,70), não é;
  no meio, as letras. `_best_by_meaning` desempata no `_index_in_list` com a mesma certeza e folga; sem ela, o
  `AmbiguousError` de sempre. Os limites são conservadores e ainda não foram medidos na API de verdade:
  `tests/llm/embeddings.py` (à mão, `GEMINI_API_KEY` no ambiente) mostra o cosseno dos pares inventados e sugere os valores.
- Rotas: o `GET /api/integracoes` traz o `sentido`; o `PUT` aceita `{"sentido": "correria" | "desligado"}`; o
  `POST /api/integracoes/testar`, o `sentido`. Na tela, é a **Para reconhecer o mesmo produto nas lojas e ofertas** do cartão da IA
  (`renderSemantic`). Testes: `test_embeddings.py` (vetores e servidores falsos) e `e2e/ec_embeddings.py`.

## <img src="icons/route.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;De carro pelo TomTom

- `integrations/tomtom.py`: `find_place` e `drive` pedem à API nova, a Orbis (`/maps/orbis/places/geocode` e `POST /maps/orbis/routing/routes/calculate`; a chave, a versão e os campos
  nos cabeçalhos; a longitude vem primeiro). As versões vêm da `api-versions` (`tomtom_orbis_*` e, da reserva, `tomtom_search` e `tomtom_routing`). `OFERTAS_TOMTOM` nos testes.
- **A reserva** (`_either`): a nova que não aceita a chave ou não responde passa a vez à de antes na mesma hora, e só é tentada de novo em 24 h, sem erro na tela. «Não achei» é resposta: não
  pergunta à outra. A chave só é dada como recusada quando as duas recusam (uma hora sem pedir, até outra chave). O `computeBestOrder` do Roteiro só existe na de antes, que ali vai
  na frente; sem ela, o caminho sai pela nova, na ordem da lista.
- Com a chave (`segredos.json`), a `time_to_leave` e o `itinerary_route` são dele, sem nenhuma chave do Google; com as duas, o Google entra no erro. A `store_routes` é só do Google.
- **Nada do que ele responde fica guardado**: a cláusula 11.4 dos termos (docs.tomtom.com/legal/terms-and-conditions) só deixa o que o cabeçalho de cache permitir. A 17 pede
  o crédito: o `credito` da resposta vai até a tela e o aviso do CronologIA. A 14.2 suspende quem passa do limite: a conta (`tomtom_lugares` e `tomtom_rotas`) para nos 90% da cota de graça, ou no tanto que a casa escolheu (`google_pct`).
- O endereço que não é o pedido não vale: melhor não avisar do que avisar errado. A nova não dá nota: o `_is_the_one` confere se a rua achada é a escrita e se um dos lugares escritos depois dela
  (o bairro, a cidade) também é. Na de antes, menos de 0,6 de `matchConfidence` fica de fora. O `sem_transito` da nova é o tempo menos o atraso do trânsito.
  Testes: `test_tomtom.py` e `e2e/ec_tomtom.py`.

## <img src="icons/route.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;De carro pelo Routes do Google

- A mesma chave do Google Places (`google_key()`); sem ela, nada roda. `store_routes(cfg, of)`: a ida da casa (`home()`)
  a cada loja acompanhada com o lugar no mapa (`_stores_with_place`, a última de cada rede, como o `STORE` da página), num
  `computeRouteMatrix` (`ROUTES_MATRIX`; `OFERTAS_ROTAS_MATRIZ` nos testes) só com as que faltam ou passaram de
  `ROUTES_DAYS` (30). `itinerary_route(cfg, of, ids)`: `computeRoutes` (`ROUTES_ROUTE`) da casa à casa pelas lojas, com
  `optimizeWaypointOrder` (até 25), guardado por 30 dias pela lista ordenada das lojas (as 40 mais novas).
- `/data/rotas.json` (600): `{"casa": resumo, "lojas": {rede: {m, s, em, ate}}, "roteiros": {...}}`; o resumo é o sha256 da casa
  (16 letras): outra casa apaga tudo. O `ate` é o resumo do lugar da loja: com outro endereço, ela é perguntada de novo. Nem a casa nem as lojas vão para o registro.
- Erros (`_routes_post`): 401 e 403 viram o `ROUTES_REFUSAL` (a linha na tela: «ative também a Routes API e inclua na
  restrição da chave») e `ROUTES_PAUSE` (uma hora) sem pedir; o resto fica só no registro. Sempre a linha reta de volta.
  `_test_routes`, no `testar_google`, pede uma vez (zera a pausa) e só fala quando respondeu ou recusou.
- Rotas: `GET /api/rotas` (`{ligado, lojas: {rede: {km, min}}, erro}`) e `POST /api/rotas/roteiro {"ids"}`. Página:
  `loadsRoutes` (ao abrir, depois de cada busca e do Testar), `ROUTE_LIST` no `storeDist` e na linha da parada (`cartTxt`),
  `googleOrder` (um pedido por conjunto de lojas), a linha `cmp-km` do `compareBlock` e o `#g-how-to` e `#g-routes-st` no
  cartão do Google Places. A ferramenta `roteiro` do CorrerIA ganhou as linhas «De carro…» e «a melhor ordem».
- O custo da viagem ficou de fora: o consumo do carro saiu no 1.109.0 e o app não sabe os
  km por litro; o Roteiro mostra só os km e o tempo. Testes: `test_routes.py` e `e2e/ec_routes.py`, com o Routes falso.
- Conserto do 1.116.0: a escolha do Comparar pelo sentido, gravada pelo `PUT /api/integracoes`, entra no `normalizes` da página (`sentido`): sem
  isso, o Salvar seguinte da página a tirava ou dava o conflito de outro aparelho.

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;«Esse preço está bom?»

- No servidor (`services/fair_price.py`): `good_price_mode` («ia» com o Usar IA), `good_price_state`, `_product_hist` (o documento `precos_dia` dos últimos `GOOD_PRICE_HIST_DAYS`, pela regra do
  `offers_for_item`, então outro tamanho não entra), `web_range` (`/data/preco_bom.json`, 600, `GOOD_PRICE_DAYS` = 7, as
  `GOOD_PRICE_MAX` mais novas; o 429 espera; cada pedido no Uso da IA, o tipo `preco_bom`) e `good_price` (a referência é a
  mediana daqui com `GOOD_PRICE_HIST_MIN` dias ou mais; senão, o típico da web; `GOOD_PRICE_CHEAP` 0,92 e `GOOD_PRICE_PRICEY`
  1,08). A pergunta leva só o produto e o tamanho (`_product_size`).
- Rotas: `POST /api/preco-bom` (`{"id"}` de uma oferta, com o tamanho dela, ou `{"produto", "preco", "tamanho"?}`); o
  `GET /api/integracoes` com o `preco_bom`. A ferramenta `preco_bom` só aparece com
  ela ligada (`features()["preco_bom"]`, `KEY_TOOLS`). Na página, o `renderGoodPrice`, o botão
  `data-act="precobom"` na oferta e o `goodPriceBlock`. Testes: `test_good_price.py` e `e2e/ec_good_price.py`.

## <img src="icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Claude e o Gemini pelo CorrerIA nas caixas da IA

O contrato é a «Central do CorrerIA (v1)» do `contract-central.md` da skill `ai-standards`.

- `shared/python/central_ai.py` (nada do app nele): `AIS` (os ids
  `correria.claude` e `correria.gemini` e os nomes da família), `read`, `options`, `attachments` (fotos e PDFs, em
  base64), `generate` (POST `<url><gerar.rota>` com `Authorization: Bearer <a chave do correria.json daqui>` e `X-App:
  economia`; o `ip_url` só quando o `url` não atende, nunca depois de um tempo esgotado) e o `Err` com o `code` (`gone`,
  `cota`, `central_negou`, `central_recusou`, `central_fora`, `formato`, `invalid_format`) e os textos dos apps em Node.
- No servidor: `correria_ready(cfg)` (a opção CorrerIA ligada e o `share/economia/correria.json` gravado) e
  `ai_hubs(cfg)` (`central_ai.options(HUB_FILE)`; desligada, nada, nem o arquivo é lido). O `GET /api/ias` ganha
  `centrais` (só quando há; também no 502 do Home Assistant fora). `ai_conversation()` e a de fotos aceitam os dois ids; a de
  pesquisar nunca (`chosen_ai("busca")` e `conversation_ai(web=True)`: um id do CorrerIA vira vazio, a padrão do Home
  Assistant), porque por lá a IA não busca na web. `testar_ia("fotos")` com um deles só confere o `central.json`.
- O caminho único: `call_ai_task(name, instructions, attachments=None, usage_info, files=(), prefix)`. Os arquivos `[(bytes,
  mime)]` vão pela pasta de mídia (`_attachments_media`, o nome começando pelo `prefix`: `lista-<job>`, `encarte`, `folheto`,
  `nota`; `MediaError` com o `MEDIA_EXCLUDED`; apagados no fim) para a tarefa de IA, ou em base64 para a central
  (`_via_the_central`). `_call_ai_task` é o único lugar com o `ai_task/generate_data` e o `central_ai.generate(`;
  `_ai_response` lê a resposta igual nos dois. A escolhida que saiu é um `CentralError` («O Claude pelo CorrerIA não está
  mais disponível: …»), nunca outra IA; o 429 é um `CentralQuotaError` (um `QuotaError`: a busca para como numa cota).
  `ai_with_files`, `read_list`, `read_flyer_photos`, o encarte do site e `read_correria_invoice` passam os arquivos.
- Uso da IA: `records_usage(..., expense)` com `{entrada, saida, custo_usd}` (os tokens de verdade no lugar da estimativa) e o
  `custo_usd` no dia e na chamada; `usage_summary` soma o `custo_usd` em hoje, semana e mês.
- Na página: `IA_CENTRAL` (os nomes «Claude pelo CorrerIA» e «Gemini pelo CorrerIA», também os do Uso da IA), `isCentral`,
  `hubLeft` e `usd`. O `renderAI` põe as `centrais` em `#ai-conversation` e `#ai-photos`; a de pesquisar vazia diz «Padrão do
  Home Assistant» com a de conversar pelo CorrerIA. A escolhida que saiu fica na caixa só com o nome (o «(não encontrada)»
  cortava a 390 px nos apps em Node) e o porquê vai no `#ai-reason`, o primeiro do quadro das IAs. Ligar ou desligar o
  CorrerIA lê as IAs de novo depois de gravar. No Uso da IA, o custo na linha da chamada e a nota «Claude e Gemini pelo
  CorrerIA: …» (sem a do Claude Console ou do Google AI Studio por eles).
- Testes: `tests/test_central_ai.py` (o CorrerIA de mentira em 127.0.0.1:0; o módulo, as caixas, cada caminho com
  arquivos, a escolhida que saiu, os erros, o Uso da IA, a rota e o caminho único) e `tests/e2e/ec_central.py` (as caixas,
  a escolhida que cabe fechada a 390 px, a Conversa e o Uso da IA, o arquivo que some e a opção desligada).

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;As ofertas e os preços pelo sentido

- O `_by_meaning` (a regra do 1.116.0: a `aceita` com a `margem` aceita, abaixo da `recusa` recusa, o
  meio fica com as letras) passa a valer em todo lugar que casa uma oferta ou um preço com o item: `_home_search(name, res,
  vet, rivals)` nos três casamentos do `direct_search` (o nome da loja, o núcleo e o corrigido), o `_tool_offers`
  e o `_tool_price` (com os itens da lista de rivais) e o `_product_hist(product, vet)` do `good_price`. O que o sentido
  não decide fica como as letras disseram (o «parecido» da busca também).
- Sem nada ligado, `_meaning_of(cfg)` é None: nenhum pedido. O cache (`/data/sentido.json`) e a espera do 429
  (`_SEMANTIC["espera_ate"]`) são os do `semantic_vectors`.
- Cenários: `tests/simulation/test_scenarios.py` roda sem internet, então pelas letras (o caminho de quem não liga nada). As
  51 falhas da categoria `oferta` ficam: 42 armadilhas e cosméticos (a palavra do item inteira no nome, a outra muda o
  produto) e 9 do mesmo produto com outro nome são limite das letras; o porquê vai no `known_failures.json` (`LIMITES`,
  `_limit`). O sentido é conferido com vetores falsos no `tests/test_embeddings.py` (`Paths`).

## <img src="icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Uso da IA, o Falar, o F3 e os «Como…» das chaves no padrão do CorrerIA

- `renderUsage`: o `details.usage-last` é o último do cartão (depois do `#usage-prov`, que some sem nota); o resumo tem a seta e o
  relógio do CorrerIA (`.last-ic`; só a primeira gira com o `[open]`), e o `renderUsage` troca só o texto
  («Últimos pedidos (n)», o número só com pedidos). As IAs em uso são as do `chosen_ai` do servidor (`conversa`; `fotos`
  e `busca` em branco são a de conversar): todas pelo CorrerIA (`isCentral`), só a nota do CorrerIA (as do mês e da semana
  não contam); senão, as de cada provedor das IAs em uso e das usadas no mês e na semana. Sem nota, nada (T5). O `USAGE_RES_PT`,
  os quadros, as barras e a legenda dizem «pedido» e «recusado pelo limite».
- `.usage-last` e `.ml-how-to` (o `#g-how-to` e o `#ml-how-to`): o resumo do `.usage-last` do CorrerIA (inline-flex, 6 px,
  600, a cor do app), com `margin-top: -6px` para o texto ficar a um vão do cartão (14 px) do que vem em cima e, por último
  no cartão, `margin-bottom: -6px`.
- `openSpeech`: a janela ganha o `.speak` (o `openDialog` tira de novo), e no computador (1000 px ou mais) `.window.speak`
  tem até 440 px; no celular, como antes.
- F3: um `keydown` depois do do Esc fecha a Conversa pelo `closeChatPanel` (o mesmo do X) quando ela está aberta e nada está por
  cima (`#window`, `#leave-window`, o selectsheet); o `keyboard-keys.js` (igual em todos os apps) abre e, com o `#chat` aberto (uma das
  `janelas` dele), deixa a tecla passar.
- `#usage-body` (`.usage`, um bloco: as distâncias são as do CorrerIA, não o vão de 14 px do `.panel`): `#usage-tiles`, `#usage-chart`
  e os dias, `#usage-cap`, `#usage-cost-panel` (`usageCost`), `#usage-prov` (`.usage-remark`: 10 px acima, 4 entre duas) e o `details.usage-last` (10 px
  acima). O `usageCost` só aparece com custo (`custo_usd` de hoje, da semana ou do mês): o título com a carteira, três
  `.usage-tile.money-tile` (o `.v` de 20 px em `nowrap`; abaixo de US$ 0,01, «US$ 0» e o `.s` «menos de 1 centavo») e a
  `.usage-cost` do `mes.custo_tipos` (grid: o nome e o valor numa linha, os tokens embaixo; `border-top`, 8 px, 14 px).
- `records_usage`: com custo, `custo_tipos[tipo] = {usd, tokens}` no dia; o `usage_summary` junta os `custo_tipos`
  dos dias (hoje, semana e mês).
- Gemini sem a chave própria: `GEMINI_MODES = ("correria", "desligado")`; `_hub_reason(cfg, central)` dá o que fazer
  (`ENABLE_CORRERIA_HERE`, `ENABLE_IN_CORRERIA`) ou ""; o `semantic_status` e o `good_price_state` dão `escolha`, `modo`,
  `correria: {ok, msg}` e `erro`; o «chave» de antes vale como sem escolha. `screen_gemini_error(e)` põe o `SemanticError` na
  tela (429 com a espera, 401, 403 e 503, o resto). `delete_gemini_key()` no `main()`:
  a chave própria que ficou de uma versão antiga sai do `segredos.json`. O PUT `/api/integracoes` aceita só os `GEMINI_MODES`; o
  GET e o PUT não têm mais `gemini`; o testar só tem `sentido` (`testar_sentido()`, «Pronto para comparar.»).
- Página: `reloadsGemini()` depois de ligar ou desligar o CorrerIA.
- O Adicionar: `#add-top` e `#tabAdd` dizem sempre «Adicionar»; a tela do Mais troca só o `aria-label`
  («Adicionar: nova reposição») e o `title` («Nova reposição»).
- `#more-footer b .ai-mark` na cor do `.brand span` (`--accent`).
- Textos: `MEDIA_EXCLUDED`, `NO_SHARE`, `NOT_A_BACKUP`, `NOT_AN_EXPORT`, `DAMAGED`, `NO_HA_ACCESS` no servidor; o
  `VOICE_HOW` troca o motivo do `voice_input.py` (igual ao do GerencIA) quando o Home Assistant não tem fala para texto; a recusa
  da IA do Home Assistant vai para o registro com o código e o corpo. Na página, a planilha do Importar (o
  pedido em base64, até 64 MB) e o porquê do Testar no meu celular numa `.op-why` embaixo do botão.

## <img src="icons/chart-column.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A Ordem dos cartões nos Gráficos e o mês dos preços no custo

- `charts_economia.py`: `CARD_GRAPHS` (`pago_acima`, `economia`, `gasto`, `inflacao`, `reposicao`, `combustivel`, a ordem do `blocks`); no `shared/python/card_order.py`,
  `chart_cards(ids, all_items)` (só os ids que existem, sem repetir), `charts_order(saved, all_items)` (a guardada primeiro e os que
  faltam no fim: um gráfico novo entra no fim, ligado), `cards_to_show(cfg)` (sem os `graficos_ocultos`) e
  `order_to_store(ids, all_items)` (a ordem de sempre vira `[]`). Um gráfico novo entra no `CARD_GRAPHS` e no `CARDS` da página.
- O Relatório com a ordem dele: `REL_CARDS`
  (`numeros`, os gráficos e `itens`) e `CARDS` (`{tela: cartões}`); as funções acima recebem a tela ou os cartões dela
  (`cards_to_show(cfg, "relatorio")`), e o `generate_pdf(…, card_list=)` desenha só esses, nessa ordem. O cabeçalho e a marca
  não são cartões. Um cartão com título logo embaixo do cabeçalho desce o que o quadro do ícone sobe, e a frase de um gráfico
  sem dados sai em até três linhas.
- `server.py`: `POST /api/graficos/ordem` `{graficos_ordem?, graficos_ocultos?, relatorio_ordem?, relatorio_ocultos?}` →
  `{ok, rev, <o que ficou>}` (`write_card_order`): listas de até 50 (senão 400 «Pedido inválido.»), limpas pelo
  `charts_economia.py`, só essas chaves no `config.json`, com o `note_page`. O `STAYS_ON_RESET` guarda as
  quatro.
- Página: `normalizes` com as quatro (`cardsOnly(tela, lista)`); `renderCharts` e `renderReport` na
  ordem e sem os escondidos (`cardsToShow(tela, config)`), com o `orderButton` (`#grOrdem`, `#relOrdem`: `.order-end`,
  `data-ordem`) no fim e o `.order-empty` com todos escondidos; `openOrder(tela)` (a janela da família, `JN.ordem`),
  `screenCards(tela)` (os que ela tem agora: no Relatório, também o Resumo e, com o Mostrar itens, os Itens), `bodyOrder`
  (as `.ord-line` com o `.h-ic`, o `.ord-name`, a `.grip[data-arrasta]` e o `.switch[data-mostrar]`; no pé, o `#ord-back`),
  `moveRow` (pelo ponteiro; o `DRAGGING` segura o redesenho da janela até o soltar), `releaseCard`, `showCard`,
  `changeOrder` (muda na hora, grava em fila no `ORD_QUEUE`, com erro volta e avisa) e `renderDialogOrder` (o foco fica na mesma
  chave).
- CSS: `#gr-body` em coluna com o vão de 18 px; `.order-end`, `.order-empty`, `.ord-note`, `.ord-list`, `.ord-line`
  (`.ord-off`, não o `.off`, que é o selo do desconto; `.drag-active`, `.opening`), `.ord-name`, `.grip`
  (`touch-action: none`) e `.ghost.big.ord-back`.
- Uso da IA: o `central_ai.py` do OdisseIA 0.60.2 passa o `precos_de` (`20AA-MM`) do `uso` do CorrerIA 1.141.0; o
  `records_usage` guarda no dia (`dias[d].precos_de`) e o `usage_summary` põe em `mes.precos_de` o do último dia deste mês
  que trouxe um. A nota do custo usava o `mesDosPrecos(p)` («com os preços de novembro de 2026»; sem o mês, nada); na
  1.134.1 a nota saiu do `renderUsage` (o `#usage-prov` só com as notas de onde ver o consumo) e o `mesDosPrecos` com ela. O
  `mes.precos_de` continua no `usage_summary`. Também na 1.134.1: no `usageCost`, cada linha da lista do custo começa por
  «EconomIA: ». O task_name de cada pedido à IA é `task_ai(tipo)`: «EconomIA: » e o nome claro do `AI_TASKS` (um
  por tipo, sem loja, clube nem categoria: o folheto, as capas e o post do Instagram são «Ler os encartes das lojas»; a
  busca de cada categoria é uma só). O CorrerIA agrupa o custo por esse nome. O `usage_kind` faz o caminho de volta (outro
  nome conta como `busca`), e o `USAGE_TYPE` da página é igual ao `AI_TASKS` (`test_cada_tipo_tem_nome_na_tela`). O
  `test_toda_chamada_tem_um_nome_claro` lê o server.py: todo `call_ai_task`, `ai_with_files` e `records_usage` usa
  `task_ai` com um tipo do mapa. Nos testes, o `ai_answers` do `fake_ha` aceita uma tupla (trecho do nome, trechos
  das instruções), para separar a categoria, a loja e o clube. A caixa **Para achar parecidos** virou **Para
  reconhecer o mesmo produto nas lojas e ofertas** (o nome do CorrerIA), com o aviso e a frase fora do Home Assistant.
- Testes: `tests/test_card_order.py`, `tests/e2e/ec_card_order.py` (com `PRINTS_REVISAO=<pasta>`, copia os prints
  da janela a 390 e 1280 px), `test_central_ai` e `ec_central`.

## <img src="icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A IA de pesquisar pelo CorrerIA, o Achar parecidos no cartão da IA e a Reposição

- O `central_ai.py` do GerencIA 1.174.0 (o `pesquisar` do CorrerIA 1.138.0). `hub_research(ent)` diz se a central
  escolhida pesquisa; o `chosen_ai("busca")` aceita a central e, em branco, cai na de conversar só quando ela pesquisa;
  o `conversation_ai(web=True)` o mesmo. `_via_the_central(..., do_research=usage_info in WEB_USAGES)` (`WEB_USAGES = ("busca", "avaliar")`).
  Sem o `pesquisar` no `central.json`, a escolhida é a que saiu (o `gone` do `central_ai.generate`). O `how_search` de uma
  central é «Tente de novo.» (não há o que ligar).
- Esse preço está bom?: o `web_range` pede pelo
  `call_ai_task("EconomIA: preço bom",..., uso="busca")` (o JSON `{min, max, tipico, resumo, fontes}` e o
  `NO_SEARCH_RULE`); o `SearchError` vira o `_GOOD_PRICE["erro"]` (o `QuotaError` espera 600 s); as fontes passam pelo
  `url_ok`, sem repetir, até 4. `good_price_mode(cfg)` é «ia» com o Usar IA; `good_price_state` dá `{modo, erro}`. O PUT
  `/api/integracoes` não grava mais o `preco_bom`.
- Achar parecidos: `semantic_mode` é None também sem o Usar IA. Na página, o `#ai-direction` (Gemini pelo CorrerIA ou Nenhuma)
  e o `#sentSt` no `#ai-detail`; `renderSemantic(j)` (sem a central, `disabled` e o motivo), `sentSt(msg, ok)` (sem texto, o
  `SENT_TXT`), o `change` grava `{sentido}` e testa (`testaSentido`); o Verificar de novo também. Saíram o `#iaGemini`, os
  cartões `h-sentido` e `h-precobom`, o `pintaGemini`, o `mudaGemini`, o `#sentOn` e o `#pbOn`. O `renderGoodPrice` só liga o
  `PB_ON`; o Usar IA chama o `reloadsGemini`. O `renderAI` lista as centrais com `pesquisar` na `#ai-search`.
- O Testar no meu celular (`avisos`) é `.row-form.is-wide`: a regra dos 280 px à direita no computador pula o `.is-wide`.
- `.g-nums` em `auto-fit` (os quadrinhos do Agora na largura toda).
- Reposição: `restockButtons` põe o `.restock-d.restock-erase-after[data-rep-apaga]` (`IC_L.lixo`, vermelho; fica também abaixo de 380 px);
  `restockDelete(x)` (o da janela e o da linha: o `SELL_UNDO` e o `toastUndo`). No computador, o `.rep-items` em grid de
  duas colunas (28 px; a segunda linha sem o traço de cima). O item escolhido do InventarIA guarda `foto` (o id do
  consumível); `restockPhotoOf(r, fotos)` usa ele antes do nome. No `#restock-source`, a opção do consumível com foto tem o
  `data-foto`, e o `select-sheet.js` (igual nos 8) põe a `img.ss-photo` de 40 px na opção (a que não carrega sai).
- Mercado Livre: os passos do DevCenter (`developers.mercadolivre.com.br/devcenter`): o Refresh Token no lugar do
  offline_access, Negócios = Mercado Livre e Usuários = Leitura.
- Testes: `test_good_price.py` (o Home Assistant e o CorrerIA falsos), `test_central_ai.py`
  (`test_a_de_pesquisar_pelo_correria_so_quando_ele_pesquisa`, `test_a_pesquisa_vai_com_o_pesquisar`), `test_embeddings.py`,
  `test_features.py`; `e2e/ec_good_price.py`, `ec_embeddings.py`, `ec_integrations.py`, `ec_more.py`, `ec_notices.py` e
  `ec_repeat_photo.py` (duas colunas, o Apagar e a foto na opção).

## <img src="icons/palette.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A cor das pessoas no Quem recebe

- A cor mora no CronologIA, no `pessoas` (`[{nome, pet, cor}]`) do
  `share/cronologia/integracao.json` (`CRONOLOGIA_FILE`; `OFERTAS_CRONOLOGIA` nos testes). O `shared/python/people_colors.py`
  (o mesmo arquivo nos apps em Python da família) lê o campo (`read`, de novo quando o arquivo muda; só os com nome e uma
  das 12 cores) e acha a pessoa pelo nome (`color_of`: o inteiro sem acento nem maiúsculas; senão, o primeiro nome que só
  uma tem). O `notice_people` põe a `cor` em cada pessoa achada.
- Na página, o `whoGets` troca o `IC_PERSON` pelo `.pdot` (10 px, `--c` com o `sw` do `APP_COLORS`) e põe o `.pcor`: marcada,
  o fundo com 18% da cor e a borda na cor, não na cor do app (o PADROES.md, «O tema prevalece»). Sem cor, como antes.
- Testes: `tests/test_people_colors.py`, `test_pessoas_com_a_cor_da_cronologia` no `tests/test_notices.py` e
  `tests/e2e/ec_people_colors.py` (o pontinho, o fundo marcado na cor, a sem cor na cor do app, a régua contra a pessoa sem
  cor, a cor do app igual, 390 e 1280 px, escuro e claro).

## <img src="icons/check-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A revisão final

Nada de recurso novo: o que falhava e o que estava fora do padrão da família.

### Abrir, gravar e juntar

- **Abrir** (`loads`, `arrived`, `loadScreen`): até o `/api/estado` chegar, a página só diz «Carregando…»; sem conexão, diz isso
  e tenta de novo sozinha. O exemplo só aparece fora do Home Assistant (`IN_HA`, o `/hassio_ingress/` do endereço). Um toque no
  **+** antes dos dados fica guardado (`EARLY_TAP`) e vale quando eles chegam. O `home_tastes(cfg, already=True)` do servidor não espera o
  InventarIA: devolve o que já leu, e a página pede os amados e os odiados depois (`reloads(comp, silenced)`).
- **Gravar**: a `BASE` é o config como o servidor o tem, e a `QUEUE` são as mudanças a caminho (`sendConfig`, `trySave`). Sem
  conexão, a mudança fica na tela e no aparelho (`KEY_PEND`, `storePend`), com a linha «Sem conexão: 1 mudança por salvar.»
  (`renderUnsaved`), e vai quando a rede volta, também depois de fechar o app.
- **Juntar**: no 409, o `mergeThree(base, myOne, theirs)` junta as duas mudanças campo a campo; numa lista, cada coisa pela chave
  dela (`listKeys`: o id, o produto, o nome). O que os dois mudaram na mesma coisa fica com o de quem gravou por último
  (`MERGE_WHOLE`: o que não se divide). O servidor continua respondendo 409.
- **O arquivo que estragou** (no banco, 1.173.0: veja **O banco**): `load_config` passa pelo `_open_config`; se o `config.json` existe e não abre, o `_rollback_version`
  guarda uma cópia dele (`_store_bad`) e põe no lugar a versão mais nova que abre (`/data/versoes`). Sem nenhuma, nada é
  gravado por cima: o `write_config` levanta `UnreadableData` (503), a não ser com `swap=True` (Restaurar, Importar, Começar do
  zero). O `dados` do `/api/estado` (`notice_data`) leva o que a tela conta (`renderData`, `#dadosAviso`, `#dadosNao`); o
  **Entendi** é o `POST /api/dados/entendi` (`forget_return`, o `/data/voltou.json`).
- **Os nomes**: `cuts(t, n)` corta por letra inteira, e o `json_bytes` tira a metade de emoji que já estiver guardada. O `norm`
  (na página, no servidor e nos gráficos) de um nome só com emoji ou noutro alfabeto é o próprio nome em minúsculas: dois assim
  não são mais o mesmo item. O item renomeado na lista do Home Assistant é o mesmo item daqui (`rename_item`).

### A busca de preços

- **A loja que não responde** (`QUERY`, `SILENT_STORES`, `GIVES_UP`, `reset_query` a cada busca): o `_queried(item, store,
  answered)` anota cada pergunta; com 3 erros seguidos, ou duas esperas estouradas (`_error_weight`), a loja fica para a próxima
  busca (`_went_mute`). O preço de antes só sai quando a loja dele respondeu pelo item (`_is_muted` no `blend_result`), e a busca
  com a IA guarda o que não pôde conferir (`_what_stays`). Se nenhuma respondeu (`_nobody_replied`), nada muda e o erro diz
  isso; senão, o `_silent_notice` diz quais. O `product_price` não guarda mais o erro como resposta.
- **O preço errado para baixo**: na VTEX, o `store_offer` fica com a oferta da própria loja (a que atende o CEP, o vendedor 1
  ou um com o nome dela), e não com a mais barata de quem vende no site. Abaixo de `MIN_PRICE` (R$ 0,10) não é preço. O
  `unusual(ent, already, usual)` põe à parte também o `baixo` (menos de um terço dos outros e do preço de costume, os
  `usual_prices()` do histórico) e o `confira` (só dois preços de rua, muito diferentes, sem histórico). Os textos são o
  `SEPARATE_TXT` do servidor e o `PQ_SEPARATE` da página.
- **A cidade** é a do CEP de agora (`cep_city`, `home_city`, `fuel_city`), e não a da última leitura dos
  encartes.

### A tela

- **A cor do app** são duas: a cheia (`--accent`, os fundos, com `--on-accent` em cima) e a da letra (`--accent-text`, os textos,
  os ícones e os contornos), com o `--accent-soft` do marcado. As 12 cores têm a mesma tabela dos outros apps. O PDF recebe a
  cheia em `cor` e a da letra em `tinta`. O `select-sheet.js` lê a da letra pelo `window.__selectSheet.theme`.
- **Um desenho para cada papel**: os botões de ação (`.btn`, `.ghost.big`) têm uma regra só; as escolhas são `picks` com o ícone;
  as abas das Ofertas, das Lojas e das Configurações são `.more-tab-row` (`markTabs`, `tabEnds`). As janelas têm o respiro
  num lugar só (`.window-body`).
- **Ações** que abrem embaixo: `actionsButton(cls, id, aberta)`, nas Ofertas (`OF_ACTIONS`) e nas Lojas (`STORE_ACTIONS`).
- **Desfazer** (`changeList(fazer)`, `SELL_UNDO`, `SELL_AFTER`, `toastUndo`): volta só o que aquele toque mudou; o que outra
  pessoa pôs no meio fica.
- **Fechar e abrir**: só o toque no título conta (`onOpen`). O que nasce aberto não fica guardado como escolha da pessoa.
- **O Outro** (`enableDueDate(id, c)`, `renderDueDate`, `dueDateTxt`, `DUE_DATES`): as escolhas de tempo com os prontos e o **Outro**, com o
  número e a unidade. O servidor aceita de 0 a `EVERY_LIMIT` (365) dias (`_each`, `mudar_opcoes`). O Espaço para estoque guarda o
  id de antes (`STOCK_ID`) ou o número com a unidade (`otherStock`).
- **O número do Agora** (`needActionItems`, `renderAccount`): as linhas do Para repor (`restockInNowList`) e do Acabando no InventarIA
  (`invRunningOut`) que não estão em nenhuma lista para comprar (`willBuy`). No servidor, o `names_to_buy` e o `_tool_now`
  fazem a mesma conta. O comprado nesta rodada de uma lista pronta não conta como «na lista» (`_names_in_list`).
- **A busca que não acha nada**: `NOTHING_FOUND` e `nothingFound(campo)`, com o **Limpar** (`data-limpa-busca`). As listas de resultado
  têm o `data-results`, e o `keyboard-keys.js` anda nelas com a seta.
- **O desenho do item** é o da palavra que vem primeiro no nome (`itemIcon`, `ITEM_ICONS`).
- **A foto aberta** tem a entrada dela no histórico (`histPhoto`, `openPhotoLb`, `closePhotoLb`): o Voltar do celular fecha só a foto.
- **Ler com IA**: a quantidade lida vai num campo ao lado do nome (`qtyRead`, `qtyRow`).
- **Exportar e Importar**: o JSON leva também o setor, o código de barras, as listas, o Histórico, a Reposição, os cupons, o perfil
  e a rotina; o `matters(dado)` junta tudo sem repetir, e o perfil só entra numa casa que não tem um.

### Os gráficos

- O `to_screen(d, wid, full_screen)` desenha na largura do cartão (`larg`) e na da fileira inteira (`cheia`), que a página mede
  (`chartWidth`) e pede de novo quando a tela muda. A letra tem 12 px (`FONT`) em qualquer tela; os meses e os números que não cabem
  saem de forma regular (`_months_that_fit`, `_numbers_that_fit`), e a margem é a do maior número da escala (`_margin`). O
  número da linha é o valor dela (`on_axis`). No computador, os cartões ficam em fileiras de dois (`blockGr`).
- O `summary(d)` conta o Para repor do Agora (`para_repor`). O sensor e o indicador do CorrerIA continuam com a `hora_de_repor`.
- Sem conexão, os Gráficos, o Relatório e os Combustíveis dizem o que houve, com o **Tentar de novo**, e carregam sozinhos quando
  a rede volta (`noResponse`, `tryCharts`, `tryFuel`).

### As mensagens de erro

- O texto do programa e o código do erro vão para o Registro; a tela diz o que houve e o que fazer. No servidor, as frases são
  constantes (`HA_MUTE`, `AI_MUTE`, `AI_QUOTA`…), o `with_reason(frase, motivo)` manda o motivo ao Registro, o `QuotaError` leva o
  motivo dele, e o `_ha_failed` escreve a mesma falha do Home Assistant uma vez só.
- Na página, o `read(r, frase)` lê toda resposta do app. O `window.fetch` da página anota em `OUT_MARK` por que o último pedido não
  voltou: sem rede (`rede`), uma página no lugar da resposta (`app`: o app parado ou reiniciando, um 502 do Home Assistant) ou um
  401 (`sessao`). O `noHA()` diz a frase da família para cada um; o `noHA(true)`, só o começo, onde o **Tentar de novo** está ao
  lado. O aviso e a linha «por salvar» seguem o mesmo `OUT_MARK`.
- Os dados que não abriram, sem nenhuma versão boa: `/api/graficos` e `/api/relatorio.pdf` respondem 503 com o porquê
  (`openJson`, do `web/api/server.js`), e o Baixar PDF fica apagado.
- A IA fora do ar (500, 503, 529, `UNAVAILABLE`, `overloaded`): o `shared/python/ai_errors.py` reconhece no texto do Home Assistant, com as
  palavras da tabela `ai-errors`; o pedido que o Home Assistant recusa é o `HA_REFUSED`.
- `tests/test_texts.py` confere as frases combinadas para os 8 apps e que nenhum texto de exceção chega à tela.

### A instalação e o CorrerIA

- O `config.yaml` diz o Home Assistant mais velho em que o app funciona inteiro (`homeassistant: "2025.8.0"`), igual nos 8 e na
  Instalação do `README.md`.
- O `Dockerfile` diz a imagem de base (no `FROM`). A opção de IA da
  aba **Configuração** do Home Assistant saiu.
- As ferramentas recusam o argumento que não existe e dizem os que valem (`check_arguments`). A `reposicao` marca o que já
  está no Para repor (`restock_in_now`) e o que já está na lista, e termina com o que está acabando no InventarIA.

### A conferência

- As lojas abrem por todos os IPs conferidos, um de cada vez (`checked_ips`, `_enable`); antes, só o primeiro do DNS, que numa casa
  sem IPv6 podia nunca responder.
- O valor do cupom cabe na largura dele (`--letters`, `cqi`); a lista das outras lojas (`.i-others`) cabe no cartão a 320 px.
- A resposta que se perde: o servidor gravou, a página não soube e manda de novo com a revisão de antes; o 409 e o `mergeThree` deixam
  cada coisa uma vez (`lost_response`, no `ec_unsaved`).

Testes novos: `tests/test_texts.py`, `ec_first_opening`, `ec_unsaved`, `ec_broken_data`, `ec_notebook` (de 1000 a 1199 px),
`ec_other_number`, `ec_house_choices`, `ec_names`, `ec_empty_search` e `ec_windows` (as 18 janelas em quatro larguras).

## <img src="icons/shopping-cart.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Salvar sempre à vista, as distâncias, as Ofertas e as compras do CronologIA

- **O pé das janelas** (`.window-body .window-actions`): `position: sticky`, com o fundo da janela, o respiro de cima numa sombra
  (`--footer-upper`) e a linha que só aparece com mais para baixo (`animation-timeline`); numa tela com menos de 420 px de altura, volta
  ao lugar dele. O pé é sempre o último da janela. Com uma janela aberta, o aviso (`.toast`) vai para o alto no celular. Confere
  o `shared/testing/python/window_footer.py`, que o `ec_window_footer` usa em todas as janelas com botão embaixo.
- **Novidades da versão** (`loadsNews`, `newVersion`, `negrito`): o `GET /api/novidades` ao abrir o Sobre, uma vez. O
  `release_notes.py` é igual nos apps em Python, e o `Dockerfile` copia o `CHANGELOG.md` para a imagem.
- **As distâncias** (`#raio`, `#delivery-km`): a `enableDueDate` com o `km` (uma casa decimal, com vírgula ou ponto; `faixa(un)` diz o
  menor e o maior). A da casa vai de 1 a 100 km (`DUE_DATE_MAX.km`; o `mudar_opcoes` tem a mesma faixa), e a dos mercados que entregam,
  da distância da casa até 200. No servidor, o `_km_txt` escreve o número com vírgula.
- **Ordenar por** (`ui.ofOrdem`, `sortOffers`, `renderOfferOrder`): `voce` (a `nota` de sempre), `desconto` (o empate vai para o mais
  barato) e `preco`; com menos de duas ofertas na tela, a linha sai (o `renderDeals`). **Só o que está na lista** (`ui.ofSoLista`,
  `listOnly`).
- **Está na sua lista** (`inList`, `asksFromList`): quem diz é o servidor, pelo `POST /api/ofertas/da-lista`, com a regra do Buscar
  item (`offers_for_item`), a mesma do `binary_sensor.economia_oferta` e do `economia_promocoes`. Antes, a página só via a oferta com
  as mesmas três primeiras palavras do item; essa conta vale até a resposta chegar. O `offers_on_list` guarda a conta de cada
  item (`_IN_LIST`) enquanto as ofertas forem as mesmas: 60 itens contra 900 ofertas levam uns 2 s, e um item novo, só o dele.
- **Compras pelos outros apps**: `SHOPPING_APPS` diz o nome, a chave do `repor` e a opção de cada um; `purchases_who(headers)` lê o
  `X-App`, e o `compras_de` do `integracao.json` leva os que estão ligados. O `write_config` chama o `check_integration`, que
  grava o arquivo de novo quando isso muda (até a 1.150.1, ligar a opção na tela só valia depois de reiniciar o app).

Testes novos: `test_list_offers`, `test_automatic_backup`, `test_news`, `ec_window_footer` e `ec_offers_list`.

## <img src="icons/shopping-cart.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Comprar agora, o Quanto pagou?, o Mandar a lista e o item que baixou de preço

- **Comprar agora** (`openPurchase`, `purchaseClick`, `tidyPurchase`, `finishPurchase`; a janela `.window.purchase`, no celular a tela toda):
  os itens da parada vêm do `ROT` (o plano que o Roteiro mostra), com os sem preço do mesmo tipo de loja no fim. O que está marcado
  fica em `ui.compras['<loja>|<lista>']` por `PURCHASE_MS` (12 horas desde o último toque): o botão vira Continuar a compra
  (`purchaseButton`), e a compra de uma loja que saiu das paradas aparece no alto (`loosePurchases`). A linha marcada só desce 450 ms
  depois do último toque, para um segundo toque no mesmo lugar não marcar a de baixo. O Terminar chama o `purchaseToday` (o mesmo do
  Comprei hoje e do Selecionar), e o `SELL_TOGETHER` devolve a compra marcada no Desfazer.
- **A tela acesa** (`screenOn`): o Wake Lock; sem ele (o app aberto em http) ou recusado, um vídeo mudo de um `canvas`
  (`.screen-awake`), que o navegador trata como vídeo na tela. O navegador solta a trava quando o app sai da tela: o
  `visibilitychange` pede de novo.
- **O Roteiro sem o que já foi comprado** (`leftToBuy`): numa lista pronta, o que não está marcado nela; sem as listas, o que não
  foi comprado hoje. 1.153.0: a ferramenta `roteiro` do CorrerIA e a Conversa, também (`totals_by_store(cfg, of, only_missing=True)` e
  `left_to_buy`); o sensor da melhor loja segue com a lista toda.
- **Quanto pagou?** (`openPaid`, `savePaid`, o `#toast-more` do `showUndo`): `POST /api/pago {data, loja, itens: [{produto, preco,
  qtd}], total}` → `{ok, id}` (o `store_paid`). De um item, o preço de cada um vai para o documento `pagos`, e o preço vezes a quantidade,
  para o gasto do dia; de uma compra, o `total` entra uma vez no gasto (a fonte `compra`), e o preço de cada item, só quando o total
  é o da lista. `{desfazer: id}` tira o que entrou e põe de volta o que foi trocado (`paid_undo`; as 30 últimas, em `PAID_DONE_LIST`).
  Sem conexão, o pedido fica em `KEY_PAID` e vai pelo `sendPaid`.
- **`comprei` com `desfazer`**: tira a compra de hoje (`_tool_undo_purchase`). O que ela mudou na Reposição e no consumível fica no
  `BOUGHT_BEFORE`, só na memória; sem ele, só a compra sai. A tela de compras do CorrerIA 1.183.0 dentro do Claude usa.
- **`comprei` do CorrerIA**: `outros` (os outros itens da mesma compra) e `total_pago`. Os nomes são achados antes de anotar o primeiro:
  um que não está na lista recusa o pedido inteiro. 1.153.0, o preço de um item só (`_bought_price`): `preco_pago` é o total (o
  valor da linha da nota), `preco_cada`, o de uma unidade, e `quantidade`, quantas vieram (ou os quilos; sem ela, a do item na
  lista). O documento `pagos` guarda sempre o preço de uma, e o gasto, o total: o CorrerIA de antes, que só manda o `preco_pago`, segue
  valendo.
- **O comprado das listas prontas** (`mark_bought`): a compra de hoje anotada pelo `comprei`, marcada na lista do Home Assistant
  (`_sync_list`) marca o item em todas as listas prontas dele; na tela, o `purchaseToday(its, lo)` marca
  na lista aberta e, sem o `lo` (o Comprei da Conversa), em todas. O contrário é o `reopen_item`: o item reaberto na lista do Home
  Assistant volta a faltar, e a compra de hoje que veio de lá (`de_la`, no arquivo da sincronização) sai; a anotada aqui fica.
- **Mandar a lista** (`listText`, `sendList`, `textCopy`): as paradas do Roteiro recomendado para a lista toda, também com ele no
  Acabando. O `navigator.share` só no celular; fechado sem escolher (`AbortError`), nada. Sem o `navigator.clipboard` (em http), copia
  por um campo fora da vista.
- **Item da lista baixou de preço** (`notify_what_dropped`, no fim do `buscar` que deu certo; `baixou_aviso`, `baixou_para`): o
  `below_average(cfg, of)` compara o melhor preço da busca com a média do documento `precos_dia` (a % do `options.drop_pct`, 5 de início, `DROPPED_DAYS` 3 dias).
  O documento `baixou` lembra o preço avisado: o mesmo ou um maior não avisa de novo; o que voltou ao normal e baixou outra vez, só 7 dias
  depois (`DROPPED_AGAIN`), porque uma loja que falha uma busca faz isso. O aviso que o Home Assistant recusa vai na busca seguinte.
- **As cores do limite** (`.api-quota`): o verde é o `--ok`, com a cor de cada tema, e o número, na `--font-display`; o `test_theme_colors.py`
  faz a conta do contraste e confere que toda variável usada no CSS existe.
- **O aviso que chega sozinho** (`toastAlone`: «Ofertas atualizadas», a mudança de outro aparelho) não passa por cima de um aviso com
  botões. Nos testes de tela, a espera de um aviso é o `listens_notices` antes do toque e o `did_notify` depois (`base_e2e.py`).

Testes novos: `test_amount_paid`, `test_theme_colors`, `ec_amount_paid`, `ec_purchase` e `ec_send_list`; o `ec_window_footer` mede as duas
janelas novas.

## <img src="icons/tag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Mais fontes de preço, o dia de cada preço e o Reclame Aqui

- **Mais fontes de preço** (`#h-fontes`): as integrações de preço num cartão só, uma linha para cada (`.grouping.source`, com o
  `data-fonte`), e os mesmos campos de antes dentro (`.source-c`). O cartão tem o `data-inicio-fechado`: a chave dele no
  `economia.fechadas` quer dizer que a pessoa abriu. `renderSources` escreve o estado ao lado do nome (a tabela `PRICE_SOURCES`, do `web/screens/price-sources.js`, e o `sourceEnabled`;
  «Com erro» com a chave recusada; nada enquanto a leitura não vem). `sortSources` põe as ligadas no alto só ao ler as chaves e com
  todas as linhas fechadas, para nada mudar de lugar debaixo do dedo. Na busca das Configurações, `searchSources` abre o cartão só com
  as linhas achadas (`FOUND_SOURCE`, e a classe `buscando`), e a única achada já vem aberta. A linha do Mercado Livre
  (`data-fonte="ml"`) só aparece com o `ml.app_id` guardado.
- **Salvar as chaves** do Brave, do Google e do Instagram passa pelo `writeKey`, que confere a resposta do servidor. O aviso da
  leitura sem conexão, com o Tentar de novo, fica no alto do cartão (`#sources-st`).
- **Preço direto da loja**, nas Lojas: `via_api()` diz os marketplaces com a chave e a opção ligadas (vai no `/api/estado`), e a chave que
  entrou ou saiu agora vale pelo `INTEG`. `howPrice` lê o teste de preço guardado com o que está ligado agora: o que veio da IA ou da
  API passa a vir de quem está ligada, ou de lugar nenhum.
- **O dia de cada preço**: `watchedAt` (na página) e `watched_before` (no servidor) comparam o `vistos` do preço com a última
  busca, a de todos ou a só do item, com 1 hora de folga para a que passa da meia-noite. `note_silent`, no fim de cada busca, conta as
  lojas perguntadas que não responderam por nenhum item; com mais de uma loja e nenhuma resposta de lugar nenhum, foi a internet da
  casa, e não conta. `sem_resposta` diz as com duas seguidas ou mais, e `responds_again` tira a que o teste de preço achou.
- **Reclame Aqui**: `reclame_aqui(nome, link)` procura no SerpApi (`engine=reclameaqui`, `tab=companies`) primeiro pelo
  site da loja, depois pelo nome. `_store_domain` só confia no link quando é da própria loja (`e_de_outro`), e
  `_right_company` pede o mesmo site ou o nome igual sem outra empresa parecida. Na página, o `compare_prices` marca as lojas da
  internet (`online`), e o toque chama o `openComplaint`.
- **Ferramentas do CorrerIA**: `reclame_aqui` (só com a chave do SerpApi, no `recursos`); a `lista` diz «visto em 21/12», e a
  `lojas`, «sem resposta desde 20/12».

Testes novos: `test_seen`, `test_reclame_aqui`, `gs1.test.mjs`, `ec_sources`, `ec_seen`, `ec_ml_serpapi` e `ec_reclame_aqui`.
O `open_sources` do `base_e2e.py` abre o cartão e as linhas pedidas.

## <img src="icons/smartphone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O Site novo

- **De onde vem a data**: o registro público do endereço (RDAP), sem chave, pelo `shared/python/site_registry.py`, o mesmo do «É golpe?» do CorrerIA. O servidor de cada
  final vem da lista da IANA (`rdap_list` da `service-addresses`), guardada em `rdap_servers.json` e renovada a cada 30 dias; o dia é o do evento `registration`. O 404, a
  resposta sem esse evento e um final sem registro são «não dá para saber» (`desde: null`). O 403 e o 429 param aquele registro por 6 horas
  (ou o `Retry-After`, até 24), e qualquer outro erro deixa para 10 minutos depois. Só o domínio vai para fora.
- **Qual é o site**: `site_do_link`, o domínio do link da oferta. O de um buscador, de um marketplace (`e_de_outro`) ou de uma
  plataforma de lojas (`PLATFORMS`: a data é a dela, e uma loja de ontem pareceria antiga) não serve. `store_since(nome, link)`, da
  janela, tenta ainda o do marketplace com esse nome.
- **Quando pergunta**: nunca ao abrir a tela. No fim do Buscar ofertas (até 6 sites, `SITES_BATCH`), do Buscar item (só os dele) e do
  Comparar preço (os achados), e o resto no relógio do servidor, 3 por minuto (`sites_on_the_spot`), fora de uma busca. O guardado do site antigo vale
  um ano; o do novo e o que não se sabe, 30 dias; o vencido continua valendo quando o registro não responde.
- **A marca** é posta na leitura (`mark_new_sites`, no começo do `without_disliked`), só nas redes `onli-`: no item, o preço vai para o
  `a_parte` como `novo`, com o dia em `sites_novos`, e o `unusual` é refeito sem ele, porque perto de um preço falso o certo parecia
  um kit. O histórico do dia (`_note_prices`), gravado antes de se saber a data, troca o preço do site novo pelo menor dos outros.
- **Na página**: `newChip(desde)`; `partOf` (também com os outros tamanhos), `sizeOptions` (só entram na escolha que a pessoa já fez),
  `sortOffers` (sempre por último), `renderSummary` (nunca o Destaque) e `compareBlock` (depois dos outros, nunca o mais barato). A janela
  (`openComplaint`) abre com ou sem a chave do SerpApi; quando ela descobre um site novo, o estado é lido de novo.
- **Fora da tela**: o `economia_promocoes` e o `binary_sensor.economia_oferta` não trazem essas ofertas, porque lá não há a etiqueta.

Testes: `test_new_site`, `ec_new_site` e `ec_reclame_aqui`.

## <img src="icons/pill.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;De graça na Farmácia Popular

- **A lista** é a do Ministério da Saúde, em PDF, com o produto, a indicação e o código de barras de cada um. É a tabela `popular-pharmacy` (veja **As
  tabelas do governo**): o mês e, por remédio, o nome, para que serve e os códigos. Dos 657 códigos do PDF de outubro de 2026, 656 entraram; o
  5000456095373 tem o dígito final errado na própria lista, e a câmera nunca o leria.
- **Trocar a lista** é com o robô das tabelas (`tools/tables/robot/`, na raiz), toda semana. A conferência daqui refaz a conta quando a tabela muda.
- **A conferência** (`farmacia_popular.checks(nome, codigo)`): com o código de barras, ele decide. Sem ele, o nome precisa ter todos os
  princípios ativos e exatamente as mesmas doses (`_doses`: mg, mcg e g na mesma conta, «250/25 mg», a vírgula e o ponto). Não casam: a
  concentração que não dá para comparar («20 mg/2 ml», «0,5%»), outro sal (`_SALT`), outro princípio ativo junto (`_OTHER`, pelo fim do nome), a
  insulina que não é a humana, o manipulado e o de bicho (`_OUT`).
- **Onde aparece**: `home_free_stuff(cfg)` confere os itens da lista e da Reposição (o código da lista ou do Histórico vale para o item da
  Reposição com o mesmo nome; o setor pet shop fica fora), e `free_offers(of)`, as ofertas pelo nome. Na página, `FP`, `freeChip` (as
  linhas curtas: a lista resumida, o Selecionar, a Reposição e a compra no mercado), `freeRow` (o cartão, o Para repor e a oferta, com o
  O que levar) e `htmlFree` (a janela e o Editar reposição). Na Conversa e no CorrerIA, `free_txt`.
- **Sem chave nas Opções**: é uma informação calculada no app, sem rede, sem IA e sem aviso no celular, como o «visto em» e o Site novo.

Testes: `test_popular_pharmacy` e `ec_popular_pharmacy`.

## <img src="icons/history.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Costuma baixar e a inflação da sua casa

- **O que é uma baixa** (`price_rhythm.account(days, today)`): um dia com o preço em até 92% (`LOW`) da mediana dos 90 dias antes e depois dele
  (`DIALOG`; o normal muda no ano). Os dias a até 7 dias um do outro (`MERGE_WINDOW`) são uma baixa só. Ela conta quando se viu o preço cair de um normal
  e voltar: um degrau que ficou e a baixa do primeiro dia do histórico não contam. São precisas 3 (`MINIMUM`).
- **O ritmo** é a mediana dos intervalos entre os começos, de 10 dias para cima (`EVERY_MIN`; menos que isso é o preço que oscila). Sem 3 em cada 4
  intervalos a até 40% dela (`SLACK`), não há ritmo e não há frase. Também não há com o último preço de mais de 10 dias (`STALE`) ou com a última
  baixa há mais de dois intervalos.
- **Dá para esperar** (`can_be_awaited`): o que há em casa (`_has_until`, no `services/price_history.py`) vai até o dia da próxima ou depois. No item que vem do
  InventarIA, é o `dura_ate` de lá; nos outros, a última compra anotada mais o A cada da Reposição. O `desde` da Reposição não serve: o Pôr
  na lista também o recomeça de hoje. O que deve acabar em até 3 dias, pelo ritmo das compras, não espera.
- **Quem lê**: `home_write_offs(cfg)` → `{nome sem acento: {txt, agora, proxima, esperar}}`, no `baixas` do `/api/estado`. A conta de cada item fica
  em `_WRITE_OFFS` até o documento `precos_dia` mudar ou o dia virar. Na página, `writeOffOf` (refaz o «esperar» com a última compra que está na tela),
  `lowRow` e `writeOffChip`. Nas ferramentas `preco`, `preco_bom`, `historico_precos` e `lista`, `_drop_txt`.
- **A inflação** (`charts_economia.basket_br`): por item, a mediana do preço em cada um dos 13 meses (de um ano atrás a este). Cada mês é comparado com o
  anterior que tem preço, só com os itens que têm preço nos dois (3 no mínimo, `BASKET_ITEMS`), e as mudanças se multiplicam. O preço que muda mais que o
  `SAME_SIZE` de um mês para o outro é outro produto: fica fora daquele elo. O peso é quantos a casa compra por mês (`_month_totals`, as compras
  do último ano) ou o A cada da Reposição; quem não tem nenhum dos dois pesa o meio dos outros; sem nenhum, todos iguais.
- **O cartão** `inflacao` só existe quando `basket_br` responde: nada de «O gráfico aparece com…». Mais de 5% é vermelho; 2% a menos ou mais que isso, verde.
  O indicador é o `inflacao_casa_pct`, do período inteiro: por isso ele não vai no `mensal`.

Testes: `test_price_drops`, `test_charts` (`Basket`) e `ec_price_drops`.

## <img src="icons/sheet.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;As tabelas que mudam por fora

- **De onde vêm**: o `services/official_tables.py` usa o `shared/python/live_tables.py`. Vale a mais nova entre a que vem com o app (`app/tables`, cópia de
  `shared/tables`) e a baixada do repositório `CorrerIA-Code/.github` (`/data/tabelas`), uma vez por dia, no `loop` do servidor. O `TABELAS_URL` troca o
  endereço nos testes.
- **O que confere cada uma**: `check_medicine_icms` (os 27 estados, a alíquota como a coluna da planilha, de 0 a 35, e a data) e `check_popular_pharmacy` (25
  remédios ou mais, os nomes e os códigos de barras certos, sem repetir). A que não passa inteira não entra.
- **O ICMS** (`medicine_icms(estado, dia)`): de cada estado, a linha de maior `desde` que já começou; o dos genéricos à parte, em MG e SP.
- **O clube de cada rede** é da `suggested-names`: `nomes_dos_clubes` no `/api/estado`, para o Sou do clube.
- **As que não aparecem no cartão**: entre outras, `robot-walls` (os sinais de que um site barrou, no `web.asks_robot`, pelo `shared/python/robot_walls.py`) e `ai-models` (as medidas do sentido e o fim de cada modelo).
- **Na página**: `tabelas` no `/api/estado`, o cartão do `web/screens/tables.js` e o `POST /api/tabelas` do **Atualizar agora**.

Testes: `test_official_tables` e `ec_tables`; os do robô, em `shared/tests/test_tables_robot.py`.

## <img src="icons/pill.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O mesmo remédio, mais barato

- **A fonte**: a página de preços da CMED no site da Anvisa (`cmed_prices`, na tabela `service-addresses`). `find_link` acha a planilha pelo que o link diz que é («PMC», ou «preço máximo ao consumidor»), no texto ou no nome do arquivo, e pega a mais nova, só do mesmo site; a data e a hora do nome são a `versao`. Sem um dia no nome, vale o dia em que ela chegou, com um código do nome. O robô confere toda semana a página e as colunas (`cmed-fields`). O robots.txt é conferido (`aggreg_allows`) para a página e para o arquivo.
- **Quando**: `cmed_start(cfg)`, no relógio do servidor (`cmed_right_away`) e no `POST /api/genericos`, só com `repor.generico`: sem a base, ou 7 dias (`CMED_DAYS`) depois da última conferência. A mesma versão não baixa de novo. Um erro fica em `CMED["erro"]` (a chave mostra) e espera 6 horas; com mais de 60 dias (`cmed.OLD_DAYS`), a chave, a linha do remédio e a IA dizem o dia da tabela (`velha`, `tabela_velha`); ligar a chave tenta na hora (`de_novo`). A base de antes segue valendo.
- **A leitura** (`_cmed_download`): a planilha (até 60 MB) vai para `/data/cmed-obra`; `python3 -I cmed.py planilha base versao` lê num processo à parte, sem o token e com 15 minutos no máximo, e o servidor troca a base de uma vez. A planilha tem uns 80 MB abertos, com 340 mil textos: `_chunks` lê o XML em partes de 256 KB, com teto por parte (`OPEN_MAX`), e `_Texts` guarda os textos num bloco só. As colunas são achadas pelo nome (`_header`).
- **A apresentação** (`presents`): «50 MG COM REV CT BL AL PLAS OPC X 30» → dose, forma e quantidade. A que não se entende inteira fica sem dose e não casa com nada; a de duas cartelas («CT 2 BL X 14») fica sem quantidade.
- **O remédio** (`Base.query(name, ean, rates)`): pelo código, a apresentação dele; pelo nome, a marca (`_brand`) ou as palavras da substância (`actives`: a água não conta, o sal conta), com a dose e a forma que o nome diz (`_choose_method`: sem dizer XR ou mastigável, a comum). Com `+` sem a segunda dose, palavra de outro princípio ativo, animal ou manipulado: `None`.
- **Os genéricos**: laboratórios (CNPJ) diferentes, com o genérico igual marcado como vendido na coluna da comercialização.
- **O máximo**: a coluna do ICMS do estado, pela tabela `medicine-icms` ou pelo que a pessoa escolheu em **ICMS do remédio no seu estado** (`repor.icms`, só um que a planilha tem: `own_rate`). O dos genéricos em MG e SP é sempre o da tabela. Sem ele: o liberado, o de «ICMS 0%», o estado que não se sabe, a quantidade que não se sabe e o nome que não diz a marca nem o laboratório.
- **`generics(itens)`** → `{ligado, buscando, aviso, tabela, velha, pagina, uf, icms: {tabela, conferida, opcoes}, itens: {nome: {genericos, receita, maximo, quantos, acima, acima_nomes, conferir, mais_barato, busca}}}`. `acima` só compara quando o nome diz a quantidade, sem o frete e sem os preços à parte. `conferir`: o código disse o laboratório e o nome não. `mais_barato` vem dos `similares`, das ofertas e do `/data/marcas.json` de até 7 dias, pelo `is_generic`.
- **Na página**: `asksGenerics` (pergunta de novo a cada 4 s enquanto a tabela baixa), `genericRow`, `aboveCls` e `openMarks(nome, j, troca)`: a busca é a do genérico (`busca`), e quem sai da lista é o remédio de agora.

Testes: `test_cmed` e `ec_generic_drugs`, com a planilha e a página de mentira da `tests/fake_cmed.py`.

## <img src="icons/lightbulb.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O que a casa pagou, onde costuma, quanto rende, as trocas e o que estraga

Cada conta tem uma só regra, no servidor e na tela, e um teste que compara as duas em casas sorteadas.

- **O pago**: `paid_here.py` lê o `pagos.json`, o último de cada loja. O `Prices.ranked` põe a linha (`pago`: o dia) na loja da rua, acompanhada e do setor do item, que a busca não trouxe. O valor já é o do caixa: sem desconto nem cupom por cima. Com mais de 30 dias, `a_parte: "pago_antes"`; com mais de um ano, ou na compra de outra embalagem (`levou` com `x`), nada. A página recebe em `pago_antes[nome].lojas`.
- **O costume**: `usual_store.py` conta os dias do `precos_dia.json` em 90 dias; precisa de 4 dias e de mais da metade. No `itinerary`, `costuma` é `{loja: [(item, {loja, vezes, de})]}`, que pode trazer uma parada que não está no `lojas`.
- **Quanto rende**: `matching/yields.py`. Num pacote com vários, só com «cada» no nome. O `bestSize` troca o tamanho pelo que rende quando todas as opções dizem (o real fica no `qr`).
- **As trocas**: `swaps.py`. O pacote do similar tem de 80% a 130% do que se vai comprar. O `POST /api/buscar-itens` com `similares: true` traz os similares sem ligar a chave de cada item (`state.SIMILARS_ASKED`, por uma hora).
- **Qual sai mais em conta?**: `shelf_price.py`, sem ler nada da casa.
- **O que estraga, a ração e a época**: as tabelas `food-storage`, `dog-food` e `produce-season`, pela `GET /api/cuidados`, com as que vieram no módulo até ela responder. No `bestSize`, o prazo é o menor entre o do tipo e o do estoque. O item guarda `congela` e `estragou: {em, q, un}`; a casa, `cotidiano.dura` e `perfil.caes`. O primeiro saco de ração entra no `running_out` antes de haver um ritmo. «Fora da época» pede menos de 7 meses no ano e a falta em três meses seguidos.

## <img src="icons/users.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Quem abre este módulo

- **`shared/python/access_control.py`** (o `shared/node/access.js` faz o mesmo nos três em Node): `Access.bar(headers, ip)` diz se a pessoa do `X-Remote-User-Id` abre. O `_is_allowed()` pergunta em cada pedido da tela. Quem não abre recebe a página do aviso no `/` e `{erro, codigo: "sem_acesso"}` no resto, com 403.
- **Fora disso**: as rotas de `/api/integracao/`, que têm a chave de cada app.
- **O menu**: o `panel_admin` é `false` porque a Supervisor 2026.10.2 recusa no Ingress quem não administra. No lugar dele, o app pede ao Home Assistant (`frontend/update_panel`) que o nome fique só para quem administra enquanto ninguém mais foi liberado (`Access.dashboard` e `Access.loop`).
- **Os outros apps**: `share/economia/acesso.json` tem só o começo do sha256 de cada login (`access_control.opens`). Aqui, o `painel` do InventarIA no `/api/reposicao/fontes` só vai para quem abre o InventarIA.
- **Na página**: `loadsAccess`, `renderAccess`, `changeAccess` e `toastDoes` (o aviso com o Desfazer do que não mora no config).
- **O caminho `/item/<nome>`**: o Procurar do CorrerIA 1.187.0 abre o item no Agora, na lista em que falta comprar.

Testes: `test_access`, `test_who_can_open` e `ec_access`.

## <img src="icons/camera.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Foto do que vocês compram

- **`purchase_photos.py`**: `finds(pedido, consumiveis)` escolhe o consumível com foto (o de mesmo nome ou, com vários parecidos, o comprado por último: `dura_ate` menos `dias`), com a comparação de nomes do `at_home_rules.matches`. `last` junta os preços pagos do item e do consumível.
- **As rotas**: `POST /api/fotos-da-lista` (`{nomes}`), `POST /api/foto-item` (o JPEG em base64, conferido pelos primeiros bytes) e `GET /api/foto-item?id=`. A do InventarIA segue pela `GET /api/reposicao/foto?id=`, que agora vale também com esta chave.
- **O item** guarda só o id, no campo `foto`, na lista e no `historico`. O `normalizes` da página o confere.
- **O backup** leva as fotos dos itens em `fotos-item/`; o Restaurar só aceita nomes de 16 letras e números hexadecimais.
- **A linha do Comprar agora** virou `.purchase-line`: o `.purchase-l` marca, e o `.purchase-photo`, por cima, abre a foto. O `tidyPurchase` move a `.purchase-line`.

Testes: `test_purchase_photos` e `ec_photos`.

## <img src="icons/lightbulb.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;1.169.0: «Como faço para…?», e a tela certa abre

- `shared/python/manual.py`: corta o `DOCS.md` (na imagem, ao lado do `server.py`) em trechos e acha pelas palavras os que falam da pergunta. `how(text)` diz se é uma pergunta de como usar; só aí o `block` entra no `chat_instructions`, com o `_tool_options`.
- `POST /api/chat` devolve também `caminhos`: até 2 listas de nomes (`["Mais", "Configurações", "Opções", "Lista de compras"]`), os que a resposta diz e o manual tem.
- `shared/web/open-path.js` (embutido pelo `build_page.py`): `abreCaminho.ir(nomes, screenMap())` abre a tela, a aba e o cartão e marca o lugar. Pelo Home Assistant, o endereço `/ir/<nome>/<nome>…` faz o mesmo.
- A ferramenta `como_usar {pergunta}` dá ao CorrerIA os trechos e a linha «Telas: …».

Testes: `test_manual` e `ec_how_to_use`.

## <img src="icons/database.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O banco

- `database.py` (igual nos apps em Python): o `Database` guarda «documentos». Cada arquivo de antes é um; as listas e os mapas que o
  `DOCS` do `data/documents.py` indica viram tabelas (uma linha por registro, com o JSON inteiro em `dados`), e o resto fica na `geral`. O
  `read` devolve o mesmo objeto, e o `write` só mexe nas linhas que mudaram. Sem WAL e sem ligação aberta: um arquivo só.
- `read_json` e `write_json` escolhem pelo nome do arquivo (`OF_BANK`, `_doc`): o resto do app não mudou. `_cleaned` tira a metade
  de emoji antes de gravar, como o `json_bytes`.
- **Ao ligar** (`open_datastore`): passa os arquivos de antes (o `_open_config` cuida do config que não abre) e confere o banco; o defeito
  que ainda deixa ler é refeito na hora (`_redo_database`). Sem conseguir passar, `DATABASE.failed` fica com o motivo, `sem_banco` vai no
  `/api/estado` e a aba Dados mostra o `#semBanco`; tudo segue nos arquivos.
- **O que estraga**: o config volta à mais nova entre as Versões anteriores e a cópia do dia (`_rollback_version`); os outros, à cópia do dia
  ou, sem ela, recomeçam. O banco ruim fica ao lado (`economia.db.ruim-…`).
- **Restaurar, importar e começar do zero** (`_replace_all`): os documentos novos entram num banco montado ao lado, que toma o lugar do de
  agora de uma vez. Nos arquivos de antes, um por um, com a volta do que havia se um falhar.
- `GET /api/dados/banco` (`download_database`): 403 para quem não administra, 409 sem banco e 503 com os dados que não abriram. As
  Versões anteriores e o backup continuam em JSON: um backup antigo entra no app novo, e o contrário também.
- As visões (`VIEW_MODES`) dão nome às colunas: `v_lista`, `v_compras`, `v_historico`, `v_reposicao`, `v_cupons`, `v_precos_das_lojas`,
  `v_ofertas`, `v_precos_por_dia`, `v_pagos`, `v_gastos` e `v_uso_ia`.

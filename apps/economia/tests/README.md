# <img src="../docs/icons/clipboard-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Testes do EconomIA

Três camadas, rodando a cada push no GitHub (aba Actions):

| Camada | Onde | Como rodar | O que confere |
|---|---|---|---|
| Unitários | `tests/test_*.py` | `tests/run.sh` (o mesmo que `python3 -m unittest discover -s tests -p "test_*.py"`) | cada parte do servidor (`app/server.py` e `voice_input.py`), sem Home Assistant de verdade e sem internet |
| Integração | `tests/test_api*.py` (no mesmo comando) | idem | o servidor pela API HTTP, num processo ou no mesmo, contra lojas e Home Assistant falsos |
| Visuais | `tests/e2e/ec_*.py` | `tests/e2e/run.sh` (ou `tests/e2e/run.sh ec_list ...`) | a página no Chromium (Playwright), num celular de 390 px (as de computador e de tamanhos, na largura delas): clica, digita, confere e grava capturas |

Só Python 3 para as duas primeiras (uns 60 segundos), e nada de internet: os pedidos para fora vão para um proxy que
não existe, e tudo o que o app consulta é falso e local. As visuais precisam de `pip install playwright` e
`python3 -m playwright install chromium`; as capturas ficam em `$E2E_TMP/shots`. Nada fica na pasta temporária do
sistema: os unitários guardam tudo numa pasta da rodada (`TURN_ROUND`, no `tests/support.py`: o `tempfile` e o `TMP` dos processos
que eles sobem), apagada no fim mesmo com falha; o `tests/e2e/run.sh` dá a cada script uma Temp própria (o perfil do
Chromium, os dados do servidor), apagada em seguida, e apaga a pasta do `mktemp` quando tudo passa (com falha, ela fica e o
caminho aparece no fim; um `E2E_TMP` que vem de fora nunca é apagado). Um script visual que falha por tempo esgotado
(`TimeoutError` do Playwright; o GitHub às vezes fica lento) roda mais uma vez: a linha `~~` e o `logs/<script>.1.txt`
guardam a 1ª falha. Uma conferência que falha não repete.

Um clique ou uma leitura que não acha o que procura desiste em 8 s (o `set_default_timeout(8000)` do contexto, no `page()` do `e2e/base_e2e.py`, e o `waits()` de lá; o padrão do Playwright é 30 s); um download espera até 30 s, com o motivo ao lado. No GitHub, os visuais rodam em 3 máquinas ao mesmo tempo: `E2E_PARTE=k E2E_PARTES=n tests/e2e/run.sh` roda um script a cada n, a partir do k-ésimo.

Cobertura de linhas (sem dependências): `tests/run.sh --cobertura` (o mesmo que `TZ=America/Sao_Paulo python3
tools/cobertura.py --linhas`) mostra o % de cada arquivo do servidor e as linhas que nenhum teste roda. Na 1.9.1: 98,1% do
`server.py` e 98,9% do `voice_input.py`.

Cobertura da tela (o JavaScript da página montada, `app/www/index.html`): `python3 tools/screen_coverage.py`
roda os visuais (o `tests/e2e/run.sh`, com os nomes dos scripts ou todos) com `COBERTURA_TELA=<pasta>` e mostra as
linhas, os caminhos e as funções de cada script da página: o do `<head>`, os arquivos iguais aos dos outros apps que o
`tools/build_page.py` embute e o do `painel.html`; `--linhas` e `--funcoes` dizem o que nenhum teste percorre. A
medida é a do `tests/screen_coverage.py` (o V8 pelo CDP, igual nos apps em Python da família); como os visuais daqui
usam a API assíncrona do Playwright, a ligação fica no `e2e/base_e2e.py` (`_cobertura_da_tela`, que também guarda o que
a página rodou antes de um `goto` ou `reload`). Sem a variável, os visuais rodam como sempre. Os scripts que já rodaram
com a variável: `python3 tools/screen_coverage.py --juntar <pasta>`.

Regras: nada de relógio real além do que o app já usa (o GitHub roda com `TZ=America/Sao_Paulo`), nada de `sleep` para
esperar (espera-se a condição: `Cenario.espera`, `espera()` nas visuais), sempre portas livres.

A IA de verdade, à mão (nunca no CI): `tests/llm/run_app.py` faz as 25 perguntas do `tests/llm/questions.json` à IA do Home
Assistant (o endereço e o token só nas variáveis `ECONOMIA_HA_URL` e `ECONOMIA_HA_TOKEN`), numa casa de teste, e dá a nota;
o `tests/llm/test_questions.py` (no `tests/run.sh`) confere as perguntas sem a IA.

## <img src="../docs/icons/wrench.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Peças de apoio

- `support.py`: `read_screen()` é a página como foi escrita, para o teste que lê o código (na montada, o esbuild troca as aspas e os nomes); `server()` carrega o `server.py` do zero numa pasta de dados temporária, sem internet; `FakeStores`
  responde como a busca da VTEX (regiões, texto, código de barras, seção), o OAuth e o previsor de categorias do
  Mercado Livre, o Open Food Facts, páginas soltas (com cabeçalhos, redirecionamento ou `FECHA`, a conexão fechada sem
  resposta) e rotas com função (`rotas[caminho] = f(pedido)`: Overpass, Google, Brave, Graph API, Shopee, AliExpress); `prod()` monta
  um produto da VTEX; `categoria()` uma categoria do `ofertas.json`; `Cenario` é a base dos testes novos (lojas falsas,
  Home Assistant falso e servidor ligados entre si, `config()`, `ofertas()`, `espera()`).
- `fake_ha.py`: o Home Assistant falso (REST e WebSocket): estados, `ai_task.generate_data` com roteiro por tarefa
  (resposta, função ou `Erro`), assistentes de conversa, listas de tarefas (`todo.*`), fala para texto (`/api/stt`),
  assistentes de voz pelo WebSocket, token conferido e tudo o que chegou guardado para conferir.
- `e2e/base_e2e.py`: o servidor do add-on num processo com as lojas falsas (`App`), o Chromium (`page`), `check`,
  `espera` e `abrir_mais(pg, onde)`, que abre Mais e a linha da tela (casa, lojas, config, sobre) ou Configurações numa
  aba (integracoes, dados, aparencia, opcoes).

## <img src="../docs/icons/clipboard-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Unitários e integração

- `test_helpers.py`: a resposta da IA fora do formato e o JSON no meio do texto, o tipo de cada chamada, preço e data,
  o @ do Instagram, blocos de texto da página, tamanho de imagem, períodos de folheto, robots.txt, o teste de um site que
  não responde (cada erro explicado), distância entre palavras, tamanhos repetidos e textos para a IA.
- `test_wedding.py`: palavras, "ou", tipo do produto, parecido, restrições, fragrâncias, dose (500 mg = 500mg),
  vocabulário (os mais recentes, palavras associadas), correção de digitação, código de barras e `casados.json`.
- `test_utilities.py`: números, tamanhos e pacotes, links, datas, robots.txt, meta tags e schema.org, nomes de loja.
- `test_normalizing.py`: a resposta da IA de cada categoria virando lojas, cupons, ofertas, preços da lista, tamanhos,
  a junção de categorias e o casamento do item.
- `test_merge.py`: montar os preços de um item, normalizar a resposta, juntar categorias, o `ofertas.json` gravado
  (a loja consultada de novo, a mesma loja em outra categoria, a busca completa e o relatório).
- `test_direct_search.py`: preço por peso, seção da loja, similares, "ou", item pelo código, produto pelo código (loja e
  Open Food Facts, fora do ar), nome corrigido, loja que não atende o CEP ou não responde, loja achada fora do bairro.
- `test_store_pages.py`: dados embutidos nos scripts, texto das páginas, página do produto, sitemap, busca do site e
  páginas de ofertas (limites, validade, robots.txt).
- `test_sites_and_data.py`: páginas das lojas sem IA, busca do site com robots.txt, Shopee (assinatura), versões, uso da
  IA, exportar (JSON e planilha, as lojas que não contam), categoria das lojas.
- `test_online_stores.py`: o robots.txt e a busca direta nas lojas VTEX achadas, sitemap, busca do site, página de
  ofertas, Shopee (busca e erros), o site das lojas pelo Brave e pela IA, o teste de cada loja, a ordem dos scripts
  (uma fonte que quebra não para as outras) e a busca com todas as lojas online desmarcadas (1.153.0).
- `test_store_probe.py`: o teste de preço de cada loja passo a passo (VTEX, sitemap, outro produto, página de ofertas,
  Instagram, folheto, marketplaces), as rodadas (Encontrar lojas e Testar agora) e o resultado posto em cada loja.
- `test_mercado_livre.py`: autorização, renovação, revogação, limite por hora, 429, cache (até 8000), erros e o filtro.
- `test_map.py`: OpenStreetMap e Google juntos, filial mais perto, falhas no meio, site pelo Google, Encontrar lojas,
  lojas sem localização (com erros e limite) e a cidade do CEP.
- `test_flyers.py`: Kimbino, Seus Folhetos, Portafolhetos e Catálogos Ofertas: links e validade, páginas e tamanho
  das imagens, robots.txt e `ai-input=no`, verificação de robô (não contorna), o site que recusa, quebra ou vem vazio,
  as capas, a leitura guardada até vencer e os limites por busca.
- `test_instagram.py`: a conta pela chave, a validade, os erros da Meta, os posts de oferta, as lojas com Instagram,
  a leitura guardada, imagens que não baixam e a IA que falha.
- `test_ia.py`: a chamada à IA do Home Assistant (estruturada, em texto, erros, cota, desligada), conversa, uso e
  sensor (120 dias, sensor que falha), lista de IAs, Testar a IA, os pedidos de cada categoria e o registro.
- `test_ai_search.py`: o Buscar de ponta a ponta (sites primeiro, uma pergunta por categoria, cota, IA desligada,
  encarte do site, itens sem preço) e o que não pode derrubar a busca; a busca de poucos itens.
- `test_reading.py`: Ler com IA (foto, mensagem, fala), cupons do app, encarte mandado pelo morador, encarte do site
  (limites de arquivos e tamanho) e os erros (pasta de mídia, erro inesperado, foto que não é base64).
- `test_sync.py`: a Minha lista com a lista de tarefas do Home Assistant, nos dois sentidos, o diário e o laço.
- `test_voice.py`: Falar (opções, escolha, áudio para texto, erros) e o WebSocket do Home Assistant falado à mão
  (ping, pedaços, mensagens grandes, wss, cada erro), contra um servidor de soquete com roteiro.
- `test_privacy.py`: o e-mail da pessoa nunca sai, cada chave só vai para o serviço dela, as chaves não ficam no
  config.json nem no arquivo exportado, as fotos saem da pasta de mídia.
- `test_api.py`: página e fontes, Mais como menu (as linhas, as abas de Configurações, nenhum texto com o caminho
  antigo), estado, config, integrações (chaves nunca voltam), Mercado Livre do começo ao fim, código de barras, correção,
  acesso só pelo Home Assistant (servidor num processo).
- `test_api_flows.py`: os fluxos pela API com o Home Assistant falso (busca, leitura, sincronizar, Falar, integrações)
  e o `main()`, com o servidor num processo.
- `test_compare.py`: Comparar preço (a oferta nas outras lojas): sites primeiro e a IA só se faltar, a loja da oferta
  de fora, outro tamanho pelo preço por quilo, medidas diferentes, online com frete, o que guarda e os erros.
- `test_restocking.py`: a Reposição no servidor: os remédios do `share/cronologia/integracao.json`, os consumíveis pela rota do InventarIA
  (de mentira), cada app com a sua chave (desligada, nada é lido) e a rota `/api/reposicao/fontes`.
- `test_correria.py`: o CorrerIA pelas ferramentas: o arquivo em share (só ligado, modo 600, chave guardada), a rota com
  a chave (401, 404, 400), cada ferramenta com as regras da tela, o diário que junta a gravação da página e as lojas
  desligadas em Online; 1.79.0: os `novos` e o `tela` (o `X-Ingress-Path`, o `/data/tela.txt`) no arquivo.
- `test_api_routes.py`: cada rota no mesmo processo, com os casos de sucesso e de erro (corpo inválido ou grande, IA
  desligada, HA fora, busca ou teste já rodando) e o acesso só pelo ingress.
- `test_texts.py` (1.144.0): o que a tela diz quando algo falha: as frases combinadas para os 8 apps, os nomes dos botões,
  nenhum texto de exceção na tela (vai para o Registro) e nenhuma função definida duas vezes no servidor.
- `test_people_colors.py` (1.139.0): o `people_colors.py` (o mesmo nos outros apps): o `pessoas` do CronologIA, lido de novo
  quando o arquivo muda, e a pessoa achada pelo nome.
- `test_seen.py` (1.153.0): o dia de cada preço, as lojas que não respondem há duas buscas ou mais e o que tira cada uma da conta.
- `test_reclame_aqui.py` (1.153.0): a empresa certa no Reclame Aqui (pelo site, pelo nome, nenhuma na dúvida), a nota guardada por 30
  dias, os erros do SerpApi, a rota e a ferramenta do CorrerIA.
- `test_new_site.py` (1.156.0): desde quando o site de uma loja existe (o registro de mentira do `support.py`, `lojas.sites`), o que é
  novo, as poucas perguntas por vez, a recusa do registro e o menor preço sem o site novo na lista, na Conversa e nas ferramentas.
- `test_price_drops.py` (1.164.0): o que é uma baixa de preço, o ritmo, as frases, o Dá para esperar, o estado da página e as ferramentas.
- `test_cmed.py` (1.165.0): a planilha de preços da Anvisa (a leitura, a dose, a consulta e o preço máximo por estado), a conferência semanal, o
  Começar do zero, a rota e as ferramentas. A planilha e a página são da `fake_cmed.py`, com o cabeçalho da de verdade.
- `test_purchase_photos.py` (1.168.0): qual consumível é o item da lista, o último preço, a foto que a pessoa põe, o backup e o Começar do zero.
- `test_allergy.py` (1.163.0): o que o nome e o código de barras dizem para cada alergia, a ficha guardada, a rota e as ferramentas.
- `test_at_home.py` (1.162.0): a comparação dos nomes com os itens do InventarIA, a rota, as ferramentas e a lista da escola.
- `test_popular_pharmacy.py` (1.157.0): a lista oficial que vem com o app, o que casa e o que não casa pelo código e pelo nome com a dose, e o
  que a página, a Conversa e as ferramentas recebem.
- `test_official_tables.py`: o que confere cada tabela do governo, a nova que vale na hora e o Atualizar agora, com um servidor de mentira.
- `test_gs1.py` (1.153.0): o `gs1.js` (igual no InventarIA), pelo `gs1.test.mjs` no Node.

## <img src="../docs/icons/eye.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Visuais

- `e2e/ec_stale_search.py`: com a última busca de mais de 3 dias, nenhuma linha de status embaixo do título nem na barra lateral (1.98.0); o Buscar ofertas à vista.
- `e2e/ec_list.py`: a lista com preços (busca de verdade contra lojas falsas), similares, escolher, roteiro, adicionar,
  "Quis dizer…?", Comprei hoje, histórico, limpar.
- `e2e/ec_code.py`: código de barras por foto (deitada, em pé, de ponta-cabeça, borrada, com ruído, pequena, EAN-8,
  UPC-A) e por número, loja, Open Food Facts, balança, número errado, item com o código.
- `e2e/ec_integrations.py`: Mercado Livre em Mais › Configurações › Integrações, do salvar ao apagar.
- `e2e/ec_sources.py` (1.153.0): o Mais fontes de preço: fechado no começo, uma linha por serviço com o estado, as ligadas no alto, a
  busca das Configurações, o que resta do mês nos Gráficos e sem conexão, em 390, 320 e 1280 px.
- `e2e/ec_undo_inventory.py` (1.153.0): o Desfazer do Comprei hoje chega ao InventarIA, depois do aviso da compra.
- `e2e/ec_what_changed.py`: com a tela aberta, só a pergunta curta de 45 em 45 segundos; a lista que mudou, a sincronização e o andamento da busca chegam sozinhos.
- `e2e/ec_seen.py` (1.153.0): o «visto em 21/12» em cada tela com preço e o «Sem resposta desde 20/12» nas Lojas.
- `e2e/ec_reclame_aqui.py` (1.153.0): a janela da loja no Comparar preço, com a nota do Reclame Aqui, sem achar, com erro e sem a chave.
- `e2e/ec_new_site.py` (1.156.0): o Site novo no Agora, nas Ofertas, no Comparar preço e na janela da loja, em 390, 320 e 1280 px.
- `e2e/ec_price_drops.py` (1.164.0): o Costuma baixar na lista e na Resumida, o Dá para esperar depois do Comprei hoje e a inflação da casa nos Gráficos.
- `e2e/ec_access.py` (1.167.0): o Quem abre este módulo em 390, 320 e 1280 px, quem não pode abrir e o caminho `/item/<nome>`. `e2e/who_can_open.py` abre o app dentro do Home Assistant de mentira, com quem o Ingress diz que é.
- `e2e/ec_generic_drugs.py` (1.165.0): a chave que baixa a tabela, os genéricos e o preço máximo na lista, o Procurar genéricos que troca o item, o site da
  Anvisa fora do ar e a casa sem CEP.
- `e2e/ec_allergy.py` (1.163.0): o aviso de alergia na lista, na Resumida, em Opções, na mensagem colada e ao pôr um item.
- `e2e/ec_photos.py` (1.168.0): a foto no Comprar agora e na lista, grande com o preço pago, e a que a pessoa põe e tira.
- `test_manual.py` (1.169.0, igual nos apps em Python): a pergunta de como usar, a busca no `DOCS.md`, os caminhos da tela e o que vai no pedido à IA. `e2e/ec_how_to_use.py`: a resposta com o Abrir em 390, 320 e 1280 px, o endereço `/ir/…` e todo caminho escrito no manual aberto um por um.
- `test_site_apps.py` (1.170.0, igual nos apps em Python): a lista de apps do site do CorrerIA, com a página do site em volta e sem ela.
- `e2e/ec_at_home.py` (1.162.0): o Já tem em casa na lista, em Opções e na lista da escola colada, com o InventarIA e a IA de mentira.
- `e2e/ec_popular_pharmacy.py` (1.157.0): o De graça no Agora, no Para repor, na Reposição e nas Ofertas, e a janela com o que levar, em
  390, 320 e 1280 px.
- `e2e/states.py`: uma tela em muitos estados para os `ec_cov_*.py`: a página do app com a API de mentira (`e2e/fake_api.py`: o que o
  servidor responde e, em `api.corpos`, o que a tela mandou) e as funções dela (`e2e/inside.py`), sem servidor nem lojas.
- `e2e/ec_cov_no_history.py` (sem o histórico do navegador), `e2e/ec_cov_options.py` (as chaves da lista em cada resposta),
  `e2e/ec_cov_route_plan_more.py` (o Roteiro e o Comprar agora), `e2e/ec_cov_brands_single.py` (as chaves das integrações, as marcas, a cor),
  `e2e/ec_cov_restocking_more.py` (a Reposição), `e2e/ec_cov_list_extra.py` (limpar os preços, o Quanto pagou?, as listas, quem abre, as contagens
  de um só) e `e2e/ec_cov_other_places.py` (a página solta, o site sem o Home Assistant, um navegador antigo).
- `e2e/ec_ml_serpapi.py` (1.153.0): o Mercado Livre pelo SerpApi, do Buscar ofertas ao Agora e às Lojas, sem a IA.
- `e2e/ec_integration_keys.py`: Shopee, Google, Brave e Instagram em Mais › Configurações › Integrações (salvar,
  testar, apagar, chave que nunca volta para a página), Usar IA e a escolha das IAs.
- `e2e/ec_stores.py`: Mais › Lojas: abas, procurar, só sem fonte, inativas, clube, loja sem localização e, da 1.153.0, todas as
  lojas online desmarcadas, da busca às Ofertas.
- `e2e/ec_store_actions.py`: Encontrar lojas, Testar agora, Como foi testado, adicionar e ignorar loja.
- `e2e/ec_aliexpress.py`: AliExpress Afiliados em Integrações (assinatura errada e certa, o exemplo, o App Secret só como ••••, marcado em Online com o Preço direto da loja, desmarcado, Apagar, 320 px).
- `e2e/ec_benefits_all.py`: Mais › Lojas › Benefícios de todas: uma loja por rede, também as online, o andamento, o Parar e as procuradas há pouco de fora.
- `e2e/ec_offers.py`: Ofertas e cupons por categoria, filtros, cupom que vence, online com frete; as escondidas no fim, em
  Escondidas (N), e os cupons vencidos em Vencidos (N), recolhidos até um toque.
- `e2e/ec_compare.py`: Comparar preço numa oferta (busca de verdade contra as lojas falsas): mais barato em outra loja,
  menor preço, não achado, "Comparando…", o aviso no fim, depois de recarregar; 390 px e 320 px.
- `e2e/ec_correria.py`: Integrações › CorrerIA: ligar (o arquivo), uma ferramenta grava e a página avisa "pela
  CorrerIA", o último uso, recarregar e desligar (o arquivo some e a rota fecha).
- `e2e/ec_new_item.py`: o Adicionar do CorrerIA (1.79.0): o app num quadro de um Home Assistant de mentira (o ingress com o
  `X-Ingress-Path`), a página em volta no papel do CorrerIA: só a janela de cadastro, os avisos pronto, salvo e fechou, a
  ordem fechar com e sem mudança, o Histórico, a Nova reposição, um tipo que não há, o `tela` no `correria.json`, nenhuma
  entrada no histórico e o `/novo/<tipo>` no app de sempre.
- `e2e/ec_route_plan.py`: o roteiro de compras por loja, distância e total.
- `e2e/ec_find.py`: o Buscar com o andamento, a cota, o erro e os avisos.
- `e2e/ec_read_ai.py`: Ler com IA (mensagem, foto, cupons, encarte) e o Falar com microfone falso do Chromium; no encarte,
  as lojas sugeridas no visual do app, embaixo do campo (sem `<datalist>`).
- `e2e/ec_tables.py`: Dados › Tabelas: o dia e a fonte de cada uma, o Atualizar agora e a lista nova que vale na hora (`fake_tables.py`).
- `e2e/ec_data_panel.py`: Mais › Configurações › Dados: exportar (downloads), importar, versões e restaurar.
- `e2e/ec_appearance.py`: tema claro e escuro, a Cor do dia (ligada de começo, escolher uma cor desliga, a troca na virada do dia com relógio de mentira), sem IA, estados vazios e textos sem inglês.
- `e2e/ec_sizes.py`: os tamanhos do item, a base e o preço por quilo ou litro.
- `e2e/ec_compare_ai.py`: Comparar com IA: marcar opções de itens diferentes (sem abrir a loja), o Voltar e o Cancelar, e a Conversa com as escolhidas e a resposta da IA.
- `e2e/ec_aisle.py`: a Melhor compra, o avulso e a economia por quilo ou litro; nada comparado entre setores (o automático e o escolhido no pé do cartão, que traz outro tamanho de sempre); Onde comprar ao adicionar.
- `e2e/ec_links.py`: o Abrir de um preço ou oferta da IA num marketplace vira a busca do marketplace; o anúncio do Mercado Livre (MLB) e o link do site da loja continuam.
- `e2e/ec_stock.py`: sem o ritmo de compra, quanto um tamanho dura vem de Quem mora; com o Espaço para estoque (e o Só o do mês), a caixa de 18 kg fica de fora; o próximo mais barato é o seguinte depois da melhor compra.
- `e2e/ec_restocking.py`: a Reposição: o cartão Para repor (até a 1.133.0, Hora de repor) na Minha lista (Pôr na lista, Já tenho), Mais › Reposição (adicionar, o A cada,
  editar, apagar), as chaves de Opções e a escolha entre os remédios do CronologIA e os consumíveis do InventarIA (de mentira).
- `e2e/ec_now_running_out.py`: o Agora com o Acabando no InventarIA (a foto, o Pôr na lista de contorno que também tira, o toque que abre a ficha no InventarIA, o Pôr todos na largura do cartão) e o Para repor do vencido até 7 dias antes; a Reposição na barra lateral do computador.
- `e2e/ec_more.py`: Mais é um menu (Casa, Lojas, Reposição, Configurações e Sobre por último): as linhas (ícone, título, o que tem,
  seta, alinhadas, nada cortado), cada tela com o ‹ Mais e só o painel dela, as abas de Configurações (só a aba aberta,
  as setas do teclado, a aba guardada, as quatro cabendo em 320 px), o ‹ Mais, o Voltar, arrastar e o Mais de baixo
  voltando ao menu, recarregar na mesma tela, o atalho Preencher o perfil (o Voltar volta para a Minha lista), quem vinha
  das abas da 1.2 e o endereço #lojas; 390 px escuro, 320 px claro e o computador.
- `e2e/ec_about.py`: Mais › Sobre, a última linha do menu de Mais: os textos, os 8 links para o GitHub, a versão em Este
  app, o Voltar, o ‹ Mais e arrastar de volta para o menu, recarregar em Sobre; 390 px escuro, 320 px claro e o computador.
- `e2e/ec_selection.py`: as caixas de seleção (`page/select-sheet.js`, igual nos outros apps): tocar abre a
  janela do app (não a do celular), título, opções, a atual marcada, cores do app no escuro e no claro; escolher grava;
  Voltar, X e tocar fora fecham só ela; no computador, no meio e pelo teclado; fechada, igual aos outros campos (altura,
  cantos, borda) e com a seta do app.
- `e2e/ec_turned_off.py`: com a opção ou a integração desligada, nada promete o que não acontece: Rotina de compras sem
  Avisar no celular, as opções de Online só com a aba Online, a ordem da busca sem as etapas desligadas, Similares e código de
  barras sem a busca direta, Lista do Home Assistant sem sincronizar, Instagram e Shopee, loja adicionada sem IA.
- `e2e/ec_desktop.py`: no computador (1280 px): barra lateral, ações no alto e colunas lado a lado.
- `e2e/ec_example.py`: a página sozinha, sem o add-on (o modo exemplo, servida pelo próprio Chromium, sem servidor nem
  porta): o aviso no alto, o Colar mensagem e o Falar que separam os itens sem a IA, a Conversa de exemplo, o Uso da IA,
  o aviso de cada botão que só funciona no Home Assistant (Buscar, backups, versões, Apagar tudo, as integrações) e os
  postos de combustível do exemplo.
- `e2e/ec_keyboard_keys.py`: o teclado no computador (o `keyboard-keys.js`, igual em todos os apps), na página sozinha a 1280 px: o
  `data-foco`, o F2 e o F4 (no cartão e na janela, com a dica «Salvar (F4)»), as setas, o Home e o End nas escolhas em
  botões, o Tab preso na janela, o Esc e a busca com a lista de resultados (`data-resultados`).
- `e2e/ec_new_tab.py`: a aba nova pela barra lateral (o `new-tab.js`, igual em todos os apps), dentro de um Home
  Assistant de mentira (o painel `/a1b2c3d4_economia` com o app num iframe do ingress): o botão do meio e o Ctrl + clique
  abrem a aba nova já na tela da linha (o caminho pelo `home-assistant/properties`, também uma categoria das Ofertas), o
  clique comum fica no app e, dentro de outro app, nada abre.
- `e2e/ec_folding.py`: o Abrir tudo e o Fechar tudo (o `fold-all.js`, igual em todos os apps), na página sozinha: nos
  cartões do Agora (já com um, e o aparelho lembra) e nas Configurações, nos cartões das quatro abas; o Tab não para nele.
- `e2e/ec_light_theme.py`: o tema do Home Assistant quando ele não diz o modo (o `ha-theme.js`): o app decide pela luz do
  fundo do tema, usa o cartão dele ou o do padrão, acompanha a troca com o app aberto, volta ao padrão sem fundo e, dentro
  de outro app, lê o Home Assistant lá do alto (o `ec_ha_theme` confere o modo dito).
- `e2e/ec_select_boxes.py`: as caixas de seleção (o `select-sheet.js`), além do `ec_selection`: o toque, o Voltar que fecha só a caixa,
  o fundo e o X, o teclado no computador (Alt+seta, F4, as setas, o Enter e o Esc), a caixa numa janela modal, os grupos, as
  opções desligadas e escondidas, o título pelo `aria-labelledby` e as cores e o ícone que um app pode dar.
- `e2e/ec_no_connection.py`: quando o Home Assistant falha, com a API de mentira do `e2e/fake_api.py` (a página do add-on
  servida pelo próprio Chromium, sem servidor nem porta): sem conexão e com a resposta de erro, cada botão (Buscar, o
  código de barras, a Conversa, o encarte, os cupons, as integrações, a Memória da IA, os backups, as versões, o Apagar
  tudo, a cor) diz o que aconteceu em português, nada de «Failed to fetch» (1.79.1).
- `e2e/ec_readings.py`: com a mesma API de mentira, o que a IA leu (a mensagem colada, o encarte e os cupons do app, e
  o erro da leitura), o Encontrar lojas que acompanha o teste e oferece o Buscar, e as janelas Backups e Versões anteriores
  (o Restaurar, o Cancelar, o backup que não restaura e a versão que volta).
- `e2e/ec_text_areas.py`: os campos que aumentam puxando o canto (o `text-areas.js`) dentro do Shadow DOM (e o que
  cresce sozinho, de fora), sem como guardar (a navegação privada) e sem o `ResizeObserver`: a página segue sem erro.
- `e2e/ec_people_colors.py` (1.139.0): no Quem recebe, a pessoa com a cor do CronologIA com o pontinho e, marcada, o fundo
  e a borda na cor; a sem cor como antes; a régua; a cor do app igual; 390 e 1280 px, escuro e claro.
- `e2e/ec_first_opening.py` (1.144.0, como os seguintes): com o sinal ruim, sem conexão ou com o InventarIA travado, a lista do
  Exemplo nunca aparece no lugar da casa; a casa nova começa vazia.
- `e2e/ec_unsaved.py`: sem rede, a mudança espera na tela e vai sozinha; duas pessoas na mesma lista; o disco cheio.
- `e2e/ec_broken_data.py`: o `config.json` cortado pela metade, com e sem uma versão boa: o aviso, o Restaurar e o Importar.
- `e2e/ec_notebook.py`: de 1000 a 1199 px, o alto da tela numa linha só e as Configurações em duas colunas sem nada espremido.
- `e2e/ec_other_number.py`: o Outro nas cinco escolhas de tempo, as Opções no fim da janela e os botões de escolha até a borda.
- `e2e/ec_house_choices.py`: a Casa e as escolhas em botões, com o ícone de cada uma, e o respiro dos cartões.
- `e2e/ec_names.py`: nomes com emoji ou noutro alfabeto: o corte por letra inteira e dois itens diferentes na lista.
- `e2e/ec_empty_search.py`: a busca que não acha nada, com o Limpar, em cada tela; os Combustíveis sem resposta; o Exportar.
- `e2e/ec_lit.py`: a tela em Lit: o campo em que se escreve continua o mesmo na pintura seguinte, o ícone acompanha o texto do botão, e nada do que uma
  pessoa ou uma loja escreve vira marcação.
- `e2e/ec_windows.py`: as janelas do app em quatro larguras: o título, os 18 px dos quatro lados, as escolhas e o contraste.

`python3 tools/build_page.py --conferir` (também no GitHub) garante que a página do add-on foi montada da fonte.

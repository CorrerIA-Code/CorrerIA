# <img src="../docs/icons/clipboard-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Testes do GerencIA

Três camadas, rodando a cada push no GitHub (aba Actions):

| Camada | Onde | Como rodar | O que confere |
|---|---|---|---|
| Unitários e servidor | `tests/test_*.py` (fora `test_screen*`) | `tests/run.sh` (o mesmo que `python3 -m unittest discover -s tests -t .`; `tests/run.sh test_calc.py` roda só um) | cada parte do servidor (`calc.py`, `house_goods.py`, `voice_input.py`, `shared_data.py`, `ferramentas.py`, `subscription_tips.py`, `rate_opportunities.py`, `benefit_reading.py`, `miles.py`, `promotion_search.py`, `pdf.py`, `locked_pdf.py`, `emails.py`, `phone_notices.py`, `chat.py`, `server.py`), a versão igual nos três lugares (`test_version.py`), nenhuma função da tela com o nome de outra (`test_app_js.py`), funções e rotas HTTP, com a IA, a fala, o Banco Central e o Home Assistant de mentira |
| Tela | `tests/test_screen*.py` | o mesmo comando (precisa do playwright) | o `app.js` de verdade num Chromium, sem servidor: os cálculos um a um (iguais ao `calc.py`) e o que a pessoa faz em cada área: caixa, investimentos, aplicar/transferir/gráficos, IA/câmera/fala, início/mais/navegação, chat e sistema (o caminho do servidor com um fetch falso, o microfone de verdade do Chromium, arrastar, tema, opções) |
| Visuais | `tests/e2e/*.py` | `tests/e2e/run.sh` (ou `tests/e2e/run.sh main_flow goods_e2e`) | o app inteiro com o servidor de verdade: clica, digita, confere e grava capturas |

O GitHub instala o Chromium, o `qpdf` e o `pdftotext` e falha se algum teste for pulado. No computador: `pip install playwright && playwright install chromium` (sem ele, os testes da tela são pulados) e `apt install qpdf poppler-utils` (sem eles, os testes que abrem o PDF num leitor de verdade são pulados). As faturas com senha de `tests/fixtures/locked_pdf` são inventadas (ver o LEIAME de lá).

## <img src="../docs/icons/monitor.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Testes da tela (`tests/screen_base.py`)

A página abre por `file://` com `window.GERENCIA_DEMO = true` (a prévia: os dados ficam na memória) e `window.GERENCIA_TESTE = true`. Com isso, o `app.js` entrega qualquer função ou variável de dentro pelo nome: `T.totais(...)`, `T.S` (estado da tela), `T.LF` (formulário aberto), `T.api` (dá para trocar uma função por uma falsa). Fora dos testes isso não existe. A marcação do Lit que uma função devolve chega ao teste em texto, como a página a
mostra (o `AS_TEXT` do `screen_base.py`). O teste que lê o código usa o `base.screen_source()`, com as partes da `web/`: o `app.js` é montado, com
outras aspas e outros nomes.

O relógio fica parado em 02/11/2026 10:00 (São Paulo) e a tela tem 390 px. A classe `Tela` tem os ajudantes: `abrir(dados)` (grava os dados e abre na tela Início), `ir("caixa")`, `clicar`, `digitar` (dinheiro entra em centavos: 5990 = 59,90), `preencher`, `texto`, `folha()` (título da janela de cima), `niveis()`, `voltar()` (o Voltar do celular), `dados()`, `aviso()` e `js("expressão com T")`. Cada teste começa com `abrir(...)` com só os dados de que precisa.

## <img src="../docs/icons/eye.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Visuais (`tests/e2e`)

Cada script confere com `tests/e2e/_checks.py` (`is_equal`, `has`, `yes`, `near`, `values`...): cada verificação imprime `ok ...` ou `FALHOU ...`. O `run.sh` dá o script como falho se aparecer `FALHOU`, uma exceção ou erro de JavaScript (linha `ERROS [...]` não vazia), e mostra quantas verificações passaram. Usa as portas 8099 (GerencIA) e 8098 (InventarIA, para os testes de bens, a partir de `../inventaria`): não rode duas baterias ao mesmo tempo, nem junto com as dos outros apps da família (que usam as mesmas portas). Para rodar ao lado de outra, isole a rede: `unshare -n` com o loopback ligado. As capturas ficam em `$E2E_TMP/shots`. Valores que dependem do dia (juros, datas) são conferidos por relação (antes + aporte = depois) ou calculados a partir de hoje.

Um clique ou uma leitura que não acha o que procura desiste em 8 s (o `set_default_timeout(8000)` de cada página ou contexto; o padrão do Playwright é 30 s); um download espera até 30 s, com o motivo ao lado. No GitHub, os visuais rodam em 3 máquinas ao mesmo tempo: `E2E_PARTE=k E2E_PARTES=n tests/e2e/run.sh` roda um script a cada n, a partir do k-ésimo.

## <img src="../docs/icons/wrench.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Peças que ajudam (`tests/base.py`)

- `Server()`: sobe o `server.py` num processo, numa porta livre, com pastas temporárias, a IA e a fala simuladas e o Banco Central desligado; `get`, `post`, `put` devolvem `(status, cabeçalhos, corpo)`.
- `importar_servidor()`: importa o `server.py` com as mesmas pastas temporárias, para testar as funções direto.
- `ServidorFalso(rotas)`: um servidor HTTP de mentira (o InventarIA, o Home Assistant, o Banco Central, a página de preços) que guarda os pedidos.
- `WSFalso(responder)`: a API WebSocket do Home Assistant, só o bastante para o `voice_input.py` e a escuta dos e-mails (`emails.Escuta`).

## <img src="../docs/icons/lightbulb.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;«Como faço para…?» (1.224.0)

`test_site_apps.py` (1.225.0, igual nos apps em Python): a lista de apps do site do CorrerIA, com a página do site em volta e sem ela.

`test_manual.py` confere o `manual.py` (igual nos apps em Python): a pergunta de como usar, a busca no `DOCS.md`, os caminhos da tela e o que vai no pedido à IA. `test_how_to_use.py`, a Conversa e a ferramenta `como_usar`. `test_screen_how_to_use.py`, a resposta com o Abrir, o endereço `/ir/…` e todo caminho escrito no manual, aberto um por um: um caminho novo no `DOCS.md` com um nome que a tela não tem reprova.

## <img src="../docs/icons/circle-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Cobertura

`python3 tools/cobertura.py` roda os testes (e diz quais deram problema) e mostra quanto de cada arquivo do servidor foi percorrido (inclusive o `server.py` que os testes HTTP sobem em outro processo) e do `app.js` nos testes da tela (pelo Profiler do Chromium: linhas e funções); `--faltando server.py` ou `--faltando app.js` lista as linhas que nenhum teste passou. Só biblioteca padrão (e o playwright, para a tela). Os testes visuais não entram nessa conta (Aplicar, Transferir e a conversa com o servidor de verdade estão neles). A meta é pelo menos 95% das linhas em cada arquivo, com testes que conferem o resultado (não só passam pela linha).

A tela tem a medida da família: `python3 tools/screen_coverage.py` roda os `tests/test_screen*.py` e mostra as linhas, os caminhos e as funções do `app.js` (`--linhas` e `--funcoes`: o que falta; `--minimo 95` falha abaixo disso). Quem mede é o `tests/screen_coverage.py` (igual nos apps em Python), ligado pelo `tests/__init__.py` quando há `COBERTURA_TELA=<pasta>` no ambiente; com ela, o `screen_base.py` abre a página por um servidor local numa porta livre (a medida só conta o que vem por http) e o `_checks.py` liga a medida nos visuais. Para juntar os dois: `COBERTURA_TELA=<pasta> tests/run.sh "test_screen*.py"`, `COBERTURA_TELA=<pasta> tests/e2e/run.sh` e `python3 tools/screen_coverage.py --juntar <pasta>`. Sem a variável, nada muda.

## <img src="../docs/icons/settings-2.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Variáveis do servidor para testar

`GERENCIA_DEV=1` (aceita qualquer endereço), `GERENCIA_IA_MOCK=1` (IA e fala simuladas), `GERENCIA_FONTES_MOCK=<pasta>` (páginas de preço das assinaturas, ver `tests/e2e/fixtures/fonts`), `GERENCIA_DOLAR=5.04`, `GERENCIA_BCB=<url>` (Banco Central), `GERENCIA_TESOURO=<url>` e `GERENCIA_TESOURO_DADOS=<url>` (o Tesouro Direto: a tabela Investir e os dados abertos; nos testes, um endereço que não responde ou `tests/e2e/fixtures/treasury_invest.csv`), `TABELAS_URL=<url>` (de onde vem a tabela do imposto dos investimentos; nos testes, um endereço que não responde), `GERENCIA_PROMOS_BASE=<url>` (as páginas das assinaturas em promoção viram `<url><id>`; nos testes, um endereço que não responde), `GERENCIA_DATA`, `GERENCIA_SHARE`, `GERENCIA_MEDIA`, `GERENCIA_INVENTARIO` (o integracao.json do InventarIA), `GERENCIA_CRONOLOGIA` (1.187.0: o integracao.json da CronologIA, com as cores das pessoas), `GERENCIA_URL_INTERNA` e `GERENCIA_PORTA`.

Dados de exemplo e de testes sempre inventados: nada de nomes, bancos ou valores reais de ninguém.

# <img src="../docs/icons/clipboard-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Testes

- `tests/run.sh`: todos (servidor e tela). A tela precisa do playwright: `pip install playwright && python -m playwright install chromium`.
- `tests/run.sh --cobertura`: a cobertura de linhas do servidor (`app/*.py`), que fica acima de 95%.
- `tests/e2e/run.sh` (ou `tests/e2e/run.sh central_e2e`): os visuais de ponta a ponta (0.59.0), que conferem e gravam
  capturas numa pasta nova (mktemp); ela sai no fim quando tudo passa e fica, com o caminho, quando algo falha.
- `python3 tools/screen_coverage.py` (`--linhas`, `--funcoes`): a cobertura da tela (`app/www/app.js`) nos testes que
  a desenham no Chromium (`tests/test_screen*.py`): as linhas, os caminhos e as funções. Quem mede é o `tests/screen_coverage.py`
  (o mesmo nos apps em Python da família): com `COBERTURA_TELA=<pasta>`, cada página liga a cobertura do V8 pelo CDP e grava
  na pasta ao fechar; os caminhos são os blocos do V8, como o c8 e o `node --test` contam. No GitHub, o passo dos testes já
  mede (`COBERTURA_TELA`) e o `--juntar` só junta.

Os testes não deixam lixo na pasta temporária: o `support.py` põe tudo o que o `tempfile` cria (a pasta do app, as dos
testes, os perfis do Chromium do Playwright e o que os processos filhos criam) numa pasta só do processo (`RAIZ_TEMP`,
`odisseia-testes-…`), apagada no fim, também quando um teste falha; o `tests/run.sh` ainda roda numa pasta da rodada
(mktemp), apagada no fim (também com Ctrl+C).

| Arquivo | O que confere |
|---|---|
| `support.py` | o TMDB de mentira (títulos e capas inventados) e o servidor numa porta livre |
| `test_rules.py` | limpar, achar, criar, mudar, o próximo episódio e a série que acaba |
| `test_tmdb.py` | a chave nas duas formas, a busca, os detalhes, onde assistir no Brasil, as capas e os erros |
| `test_server.py` | as rotas: a chave, adicionar, mudar, as capas, os Dados, o laço, o CorrerIA |
| `test_screen.py` | a tela no Chromium: adicionar, marcar, o Voltar, Buscar, Vistos, Configurações, Sobre, 320 px e o computador |
| `test_screen_more.py` | a tela no que o `test_screen.py` não passa: as chaves do TMDB e do IGDB, os Dados (backup, restaurar, importar, começar do zero), a janela de um título (situação, quem, apagar), as perguntas prontas, a Memória da IA, o tema e as respostas que falham |
| `test_central_ai.py` | o Claude e o Gemini pelo CorrerIA (0.59.0), contra um CorrerIA de mentira em 127.0.0.1: o `central_ai.py`, as caixas, a Conversa e as fotos pela central, a escolhida que saiu, a de pesquisar, o Uso da IA e o caminho único |
| `test_screen_central.py` | o mesmo na tela: as caixas com e sem o CorrerIA, a escolhida que saiu (só o nome, que cabe a 390 px) e o Uso da IA |
| `e2e/central_e2e.py` | de ponta a ponta a 390 px: ligar o CorrerIA, escolher o Claude, a Conversa por ele, o Uso da IA e a chave que sai |
| `test_people_colors.py` | o `people_colors.py` (o mesmo nos outros apps): o `pessoas` da CronologIA, lido de novo quando o arquivo muda, e a pessoa achada pelo nome |
| `test_screen_people_colors.py` | a cor das pessoas na tela (0.70.0): a bolinha na da CronologIA (o arquivo de mentira) ou na da ordem; o botão com o pontinho e o fundo marcado na cor (ou neutro, sem cor lá) em Quem, Quem recebe, Alterar e no filtro; a régua; o tema igual; 390 e 1280 px |
| `test_version.py` | a versão do config.yaml e a seção do CHANGELOG |
| `test_add_correria.py` | o Adicionar do CorrerIA no servidor: o `tela` (o X-Ingress-Path) e os `novos` no correria.json |
| `test_screen_add_correria.py` | o Adicionar do CorrerIA na tela: o `?novo=<tipo>&janela=1` num quadro (os avisos, a ordem fechar, nenhuma entrada no histórico) e o `/novo/<tipo>` |
| `window_footer.py` | o pé das janelas, medido no Chromium (igual nos 8 apps, de `shared/`) |
| `test_screen_window_footer.py` | o pé de cada janela com botões (a lista `dialogs()`: uma nova entra nela), o aviso que nunca cobre os botões e a tela baixa |
| `test_manual.py` | o `manual.py` (igual nos apps em Python): a pergunta de como usar, a busca no `DOCS.md`, os caminhos da tela e o que vai no pedido à IA |
| `test_how_to_use.py` | «Como faço para…?»: a Conversa, a ferramenta `como_usar`, a tela da resposta com o Abrir, o endereço `/ir/…` e todo caminho escrito no manual aberto um por um |
| `test_site_apps.py` | 0.100.0, igual nos apps em Python; a lista de apps do site do CorrerIA, com a página do site em volta e sem ela. |
| `test_news.py` | as novidades da versão: o que sai do CHANGELOG.md (igual nos apps em Python) |
| `test_automatic_backup.py` | o Criar backup sozinho (um por semana, quando não cria, o disco quase cheio, o laço, as opções do CorrerIA) e a rota das novidades da versão |
| `test_screen_version.py` | o Novidades da versão, no Sobre, e o Criar backup sozinho, nos Dados |
| `test_title_kept.py`, `test_list_everyday.py`, `test_small_sums.py` | o que um título guarda e o que cada mudança vale no limite; a lista no dia a dia (as capas, a busca, o que andou, as cópias); as contas pequenas |
| `test_report_numbers.py`, `test_report_layout.py` | os números do Relatório no limite de cada conta; o PDF medido, peça por peça: nada fora da folha nem em cima de outro texto, as barras do tamanho do número |
| `test_history_reading.py`, `test_history_into_list.py` | o Importar o que já vi com o arquivo torto, e do título achado até a lista |
| `test_sources_answers.py`, `test_stores_answers.py`, `test_kindle_answers.py` | as fontes, as lojas e a Amazon quando a resposta vem torta ou pela metade (as respostas são do próprio teste) |
| `test_stores_rounds.py`, `test_leaving_limits.py` | o laço das lojas e dos preços; o que sai do streaming, as sagas e os avisos |
| `test_ai_replies.py`, `test_house_and_server.py` | o que a IA lê e ouve de volta; o que o servidor recebe, as pessoas, os sensores e a cota dos livros |
| `test_screen_cov_*.py` | cada tela em muitos estados, com o servidor de verdade e a resposta mudada pelo caso (o `screen_states.py`): os botões que o servidor recusa (`recusas`), as Configurações (`config`), a importação, o Escolher juntos, as fichas e o caminho que chega antes dos dados (`estados`) |

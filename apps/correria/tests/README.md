# <img src="../docs/icons/clipboard-check.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Testes do CorrerIA

```
tests/run.sh                  todos (o mesmo que python3 -m unittest discover -s tests -t .)
tests/e2e/run.sh              só a tela (tests/test_screen.py); tests/e2e/run.sh test_sobre ... só esses
tests/run.sh --cobertura      todos, com a cobertura de linhas do servidor (python3 tools/cobertura.py --linhas)
```

Só biblioteca padrão, mais o **playwright** com o Chromium para a tela (`pip install playwright && python -m playwright install chromium`) e o **openssl** para o teste do https. No GitHub, falha também se algum teste for pulado.

**Cobertura**: o `tools/cobertura.py` (só biblioteca padrão, a mesma ferramenta do EconomIA) roda todos os testes com um
rastreador ligado nos arquivos de `app/*.py`, desde a importação, e mostra o % de cada um e as linhas que nenhum
teste percorre (`--minimo 95` falha abaixo de 95%). O servidor da tela do `test_screen.py` roda numa thread do próprio teste,
então entra na conta. Na 0.10.1, 99,6% das linhas (o GitHub exige 95%; só ficam de fora o `if __name__` e uns poucos ramos de defesa).

**No GitHub** (1.169.0), cinco máquinas ao mesmo tempo: cada uma fica com os arquivos de teste dela (`da_parte`: arquivos inteiros, do
mais pesado para o mais leve; o que abre a tela num navegador pesa 5 vezes), roda cada teste uma vez só, já medindo o servidor e a tela, e guarda o que
mediu; o trabalho **CorrerIA, coverage** soma as cinco e confere os 95%. Para repetir aqui a parte 2:
`COBERTURA_TELA=medidas/tela python3 tools/cobertura.py --parte 2 --partes 5 --guardar medidas`. Um teste pulado reprova.

**Cobertura da tela**: `python3 tools/screen_coverage.py` (`--linhas`, `--funcoes`) roda os testes que desenham a tela no
Chromium (`tests/test_screen*.py`) e mostra as linhas, os caminhos e as funções do `www/app.js` que eles percorrem. Quem mede
é o `tests/screen_coverage.py` (o mesmo nos apps em Python da família): com `COBERTURA_TELA=<pasta>`, cada página liga a
cobertura do V8 pelo CDP (`Profiler.startPreciseCoverage`) e grava na pasta ao fechar; os caminhos são os blocos do V8 (cada
lado de um if, de um `?:` e de um `||`, cada função), como o c8 e o `node --test` contam. No GitHub, cada parte dos testes já
mede (`COBERTURA_TELA`) e o `--juntar` só junta.

| Arquivo | O que testa |
|---|---|
| `test_whatsapp.py` | a assinatura do webhook, as mensagens e as falhas no que a Meta manda, o texto no jeito do WhatsApp (negrito, partes), os números do Brasil com e sem o 9 e o cliente da Graph API |
| `test_telegram.py` | o Telegram contra um de mentira (`fake_telegram.py`): o texto com o formato e partido, os erros sem o token, o código que liga uma pessoa, a escuta, a mensagem repetida e a conversa pelo mesmo caminho do WhatsApp |
| `test_screen_telegram.py` | o cartão Telegram, do token à pessoa ligada: os passos, o token recusado, o código que venceu, o que parou e quem saiu da casa, em 390, 320 e 1280 px |
| `test_radio.py` | a rádio contra um Radio Browser de mentira (`fake_radio.py`): os servidores, a busca, o endereço da rede da casa recusado, a estação fora do ar, as favoritas, as caixas, as ferramentas da IA e as rotas |
| `test_screen_radio.py` | a tela Rádio, do cartão ao som: procurar, favoritar, tocar aqui e numa caixa, o que o navegador recusa, um som de cada vez na Tela cheia e o pedido da IA, em 390, 320 e 1280 px |
| `test_speech.py` | o áudio em texto: o do WhatsApp (o motor que aceita OGG/Opus) e o do microfone da Conversa (PCM de 16 kHz), o cabeçalho, o idioma, os erros |
| `test_apps.py` | achar os apps (`share/*/correria.json`), escolher o app da pergunta, perguntar (chave, IP de reserva, erros), listar e chamar as ferramentas de um app |
| `test_tools.py` | as ferramentas de todos os apps juntas (`<app>_<nome>`), o `<app>_perguntar` de quem só tem rota, erros e app fora do ar |
| `test_ia.py` | a IA do WhatsApp e da tela com as ferramentas: ler e responder, propor mudanças, ferramenta errada, só texto, rodadas, a IA simulada |
| `test_mcp.py` | o protocolo MCP: initialize, tools/list (com as dicas de leitura e de apagar), tools/call, notificações, listas, erros; e a era sem sessão, com a versão e os cabeçalhos em cada pedido |
| `test_mcp_protocol.py` | o que os dois lados do MCP dividem: as versões, os valores nos cabeçalhos e os campos que uma ferramenta manda também num cabeçalho |
| `test_oauth.py` | o login do Claude e do Gemini: registro, pedido com PKCE, aprovar e recusar, token, renovar (gira), desconectar, prazos, erros, limites |
| `test_server.py` | a configuração (o token nunca volta), quem conversa, responder (conversa, número sem cadastro, repetida, áudio, pausado, sem app, erros), com as ferramentas (ler, o sim, o não, o prazo, a IA do Home Assistant fora do ar), o webhook (token de verificação, assinatura, só /webhook, https com certificado e renovação), o Claude e o Gemini pela porta pública (do registro ao MCP, desligado, erros), a tela (rotas, só pelo painel) e os casos raros (respostas quebradas, o app que saiu antes do sim, o certificado estragado, o aviso no sino, o corpo que não chega inteiro, o `main()`) |
| `test_version.py` | a versão num lugar só (o `config.yaml`; o servidor lê de lá, no contêiner e no computador; a tela não tem a versão escrita; a seção do CHANGELOG) |
| `test_backup_ha.py` | onde está o último backup do Home Assistant: os lugares e os motivos em palavras de casa, a dúvida e o canal que mudou (só a data), a leitura guardada e a chave da cópia, que não passa (1.172.0) |
| `test_last_one_out.py` | Saiu e esqueceu ligado: quem está em casa, as frases, a chuva, a volta rápida, o aviso que não repete, o Home Assistant reiniciando, o botão Apagar luzes e as ligações do servidor (1.174.0) |
| `test_screen_last_one_out.py` | as escolhas do Saiu e esqueceu ligado, quem está sem localização e o Home Assistant sem resposta, em 390, 320 e 1280 px (1.174.0) |
| `test_alarm_clock.py` | o Despertador de amanhã: os celulares, o primeiro compromisso da manhã, as frases, a dúvida que cala, o aviso uma vez por noite, o que não respondeu e as opções (1.184.0) |
| `test_screen_alarm_clock.py` | as escolhas do Despertador de amanhã, com o Outro, o celular que não conta o despertador e o Home Assistant sem resposta, em 390, 320 e 1280 px (1.184.0) |
| `test_arrival.py` | Chegou em casa: o que se guarda, as frases, onde a pessoa está, a chegada, o atraso, a meia-noite, o descanso pela agenda, quem pode mudar e o aviso a quem é acompanhado (1.189.0) |
| `test_screen_arrivals.py` | a janela da chegada, o que falta, o Salvar, o Apagar com o Desfazer, quem não administra e quem não tem localização, em 390, 320 e 1280 px (1.189.0) |
| `test_sold.py` | o item vendido no InventarIA: o que era dele em cada app, o que é de outro, o app de antes ou mudo, parar só o escolhido, voltar na ordem certa, o que não deu e as rotas com a chave (1.185.0) |
| `test_parcels.py` | Encomendas por e-mail: o que vai para a IA, a conferência, os e-mails da mesma compra, as frases, o aviso da manhã, o Procurar lojas, o guardar no InventarIA, o quadro e as ferramentas (1.186.0) |
| `test_parcel_tracking.py` | o Rastreio de encomendas: o código, a resposta do PacoteVício de mentira (`fake_tracking.py`), as horas e a cota, a junção com os e-mails, a chave e o CPF, os avisos, as ferramentas, o backup e o Começar do zero |
| `test_screen_tracking.py` | o cartão do Rastreio de encomendas, a janela Acompanhar encomenda, o histórico com o crédito e o que a tela diz quando parou, em 390, 320 e 1280 px |
| `test_watch_rules.py` | as páginas vigiadas: o miolo da página, o preço e o estoque, o que muda sozinho, a frase do que mudou, o que vai para a IA e as páginas feitas para prender o programa |
| `test_page_watch.py` | as páginas vigiadas no servidor, com um site de mentira que muda: a hora de cada uma, o navegador só quando precisa, fora do ar, recusado, um aviso por dia, as ferramentas, o link montado, o que uma IA conectada pede e os dados |
| `test_followed_topics.py` | os assuntos acompanhados no servidor, com a IA de mentira: a segunda busca sem repetir, só o que tem fonte, os sites de preferência, a resposta cortada, o limite do dia, a casa desligada, os avisos no celular e no Telegram, as ferramentas e os dados |
| `test_web_research.py` | a pesquisa deles em cada serviço (Claude, ChatGPT, Gemini, Tavily e a IA do Home Assistant), com respostas na forma da documentação |
| `test_screen_followed_topics.py` | o cartão Acompanhar assuntos, a janela com os sites de preferência, a lista com as novidades e o que cada botão faz |
| `test_screen_watched_pages.py` | o cartão Vigiar páginas, a janela, a lista com o de antes e o de agora, o Vigiar do que uma IA pediu e o Apagar com o Desfazer, em 390, 320 e 1280 px |
| `test_screen_parcels.py` | as lojas, a hora do aviso, Mais › Encomendas, o Chegou com o Desfazer e a janela Guardar no InventarIA, em 390, 320 e 1280 px (1.186.0) |
| `test_access.py` | quem abre cada app: a escolha, os administradores, o Home Assistant fora do ar, o menu e o que os outros apps leem (igual nos cinco apps em Python; 1.187.0) |
| `test_who_can_open.py` | o CorrerIA com quem não abre um app: os quadros, o Hoje, a Conversa e as rotas sem os dados dele, e o cartão Quem abre este módulo, em 390, 320 e 1280 px (1.187.0) |
| `test_phone_share.py` | o Mandar do celular: o evento, o nome do que chegou, guardar e desfazer em cada app, quem vê o quê, a escuta, as rotas e a tela em 390, 320 e 1280 px (1.188.0) |
| `test_internet.py` | abrir uma página de fora: a rede da casa, o redirecionamento e o endereço estranho são recusados (1.188.0) |
| `test_search_apps.py` | o Procurar na casa toda: as linhas de cada app, as palavras, a rota, o app fora do ar, quem não abre, e a tela em 390, 320 e 1280 px (1.187.0) |
| `test_calendars.py` | as agendas do Google e as listas do Google Tasks no site do CorrerIA: as permissões, as escolhas, a ida à ponte de mentira, o login que venceu, a outra conta e o Começar do zero (1.201.0) |
| `test_outlook.py` | a Conta do Outlook: o ID do aplicativo, o código, o que a Microsoft recusa, o acesso que se renova e as agendas (1.201.0) |
| `test_screen_cloud_calendars.py` | a Conta do Google e a do Outlook no site: dos passos às agendas escolhidas, o que deu errado, o login vencido e o Home Assistant, onde nada aparece, em 390, 320 e 1280 px (1.201.0) |
| `test_manual.py` | o manual (igual nos apps em Python): a pergunta de como usar, a busca no `DOCS.md`, os caminhos da tela e o que vai à IA (1.190.0) |
| `test_how_to_use.py` | o «Como faço para…?»: a `como_usar` de cada app na Conversa, o Abrir daqui e o de outro app em 390, 320 e 1280 px, e todo caminho do manual aberto um por um (1.190.0) |
| `test_site_apps.py` | 1.191.0, igual nos apps em Python; a lista de apps do site do CorrerIA, com a página do site em volta e sem ela. |
| `test_missing_receipt.py` | a nota de um item do InventarIA no Gmail: as palavras, as procuras, os arquivos que servem, a ordem, quem pode e as rotas (1.186.0) |
| `test_voice.py` | Perguntar por voz: as ferramentas que a voz vê em Só ver e em Ver e mudar, a busca das outras, o aviso ao Supervisor com a chave, a porta de dentro, a versão do Home Assistant e o cartão |
| `test_chat_apps.py` | Telas dentro do Claude: o que cada tela mostra, quem recebe, a página numa conversa de mentira (sem internet, como no Claude), marcar e desmarcar, a recusa do app, a conversa reaberta e a chave (1.183.0) |
| `test_round_stages.py` | as etapas prontas e os quadros: o que some com a opção desligada no módulo (na ronda, no Adicionar etapa e na IA), o que cada leitura conta, a frase de quando não há nada e onde o Abrir leva |
| `test_watch_app.py` | O aplicativo do relógio: o dia só com o que é da pessoa, o Feito que não repete e volta atrás, a lista sem preço, a pergunta curta com o Sim da mudança, o dinheiro que não aparece e o que não passa por ali |
| `test_house_speakers.py` | Falar nas caixas da casa: quais são as caixas, a voz, as frases sem o nome do remédio, o horário de silêncio, o que não se repete, as opções pelas IAs e as ligações do servidor (1.175.0) |
| `test_email_events.py`, `test_email_calendar.py` | Compromissos por e-mail: as datas e as horas escritas, a conferência do que a IA devolveu, os remetentes, a pergunta no celular, o Sim e o Não, e as ferramentas (1.176.0) |
| `test_year.py`, `test_screen_year.py` | O ano da casa: o cartão de cada app, as rondas daqui, quem falta atualizar, os valores só com a chave, o PDF e a tela (1.179.0) |
| `test_scam.py` | o É golpe?: os endereços, o registro dos sites (falso), as marcas, o Pix, os sinais do texto, a resposta, e os caminhos na Conversa, no WhatsApp e na ferramenta (1.178.0) |
| `test_screen_scam_signs.py` | o É golpe? na Conversa, com a mensagem e com o print colados, em 390, 320 e 1280 px (1.178.0) |
| `test_access_log.py` | o que cada IA conectada leu em 7 dias, sem o conteúdo; o endereço de quem chama, direto e pelo túnel; o aviso de acesso estranho e o Desconectar dele (1.177.0) |
| `test_screen_access_log.py` | o Leu nos últimos 7 dias e o Avisar acesso estranho em Conectados, em 390, 320 e 1280 px (1.177.0) |
| `test_buttons.py` | os botões dos avisos que valem por dias: o segredo, o login, uma resposta só, o app que reinicia (1.176.0) |
| `test_screen_email_events.py` | os Compromissos por e-mail no quadro dos E-mails do governo e o Pôr na agenda na Conversa, em 390, 320 e 1280 px (1.176.0) |
| `test_screen_house_speakers.py` | o cartão Caixas de som: as escolhas, o Outro do horário de silêncio, a casa sem caixa e o Home Assistant sem resposta, em 390, 320 e 1280 px (1.175.0) |
| `test_ha_alerts.py` | a correção urgente do Home Assistant: as versões, as faixas escritas à mão, o que conta de cada lista, uma leitura por dia, sem internet, o aviso uma vez só e para quem administra (1.173.0) |
| `test_screen_update_today.py` | o Atualize hoje do Casa em dia, a linha no alto dos Gráficos e a chave Correção urgente, em 390, 320 e 1280 px (1.173.0) |
| `test_screen_last_backup.py` | a linha do backup no Casa em dia e a do alto dos Gráficos com os passos, em 390, 320 e 1280 px (com `CORRERIA_PRINTS=<pasta>`, os prints) (1.172.0) |
| `test_ai_usage.py` | Uso da IA: as chamadas por dia, tipo (WhatsApp, Conversa) e resultado (ok, sem cota, erro), os 120 dias e as 40 últimas, o arquivo estragado e a IA contando o canal |
| `test_people_colors.py` | o `people_colors.py` (o mesmo nos outros apps em Python): o `pessoas` da CronologIA, lido de novo quando o arquivo muda, e a pessoa achada pelo nome (1.154.0) |
| `test_screen_people_colors.py` | o Quem recebe com a cor da CronologIA: o pontinho, o fundo e a borda na cor quando marcada, a pessoa sem cor como antes, a régua contra ela, a cor do app igual; 390 e 1280 px, escuro e claro (com `CORRERIA_PRINTS=<pasta>`, os prints) (1.154.0) |
| `test_screen_states.py` | a tela nos estados que a casa de teste não tem, com as respostas trocadas no caminho (`page.route`): o WhatsApp e o conector em cada estado (túnel, certificado, porta), os apps, a IA, o Falar e o Uso da IA, os Gráficos (tempo, energia, placar, cartões), as falhas de cada pedido, o aparelho sem armazenamento, o painel do Home Assistant (os links), o editor do quadro e os blocos, a conversa (arquivo, link do app, Desfazer, outro app, a faixa da ronda) e as rondas (a escolha, o aviso, o prazo) |
| `test_screen_cov_*.py` | cada tela desenhada em muitos estados, numa página só (a tabela de casos do `screen_states.py`), e os botões um por um: o que o toque manda e o aviso. `config` (as Configurações), `contas` (as contas de fora e os avisos), `ligacoes` (a Alexa, o Programar, os MCPs), `graficos` (os Gráficos, o Relatório e O ano da casa), `conversa` (a Conversa, os Roteiros, a voz e o Voltar), `cheia` (a nota bipada, o Adicionar, as fotos, o YouTube e o Chrome virtual), `botoes` e `outra_versao` (o servidor de outra versão) |
| `test_screen_lit.py` | a pintura do Lit: a caixa da pergunta, a linha que muda de lugar e o campo continuam os mesmos elementos, o negrito e o itálico da resposta, e nenhum texto do estado vira elemento em nenhuma tela |
| `test_screen.py` | a tela num Chromium a 390 px: abre na conversa, o Mais (Configurações e Sobre por último), Configurações em abas (guardadas, numa linha até 320 px), Dados (onde ficam, sem o token), Aparência (o tema no aparelho, a cor da casa, a Cor do dia), Uso da IA, configurar e conferir, pausar, webhook e copiar, quem conversa, os apps (o que cada um faz), o conector MCP (ligar, endereço, pedido no alto, aprovar e recusar, conectados, desconectar), Conversar com a IA (texto, sugestão, foto, Falar com um microfone de mentira, sem microfone ou sem fala para texto, conversa guardada, Voltar do celular), últimas mensagens, Sobre, tudo pronto, tema claro e escuro |

Ajuda em `base.py`: `import_server()` (o `server.py` com pastas temporárias), `FakeServer` (um servidor HTTP que guarda os pedidos), `FakeGoal` (a Graph API), `FakeApp` (um app da família com as ferramentas) e `certificate()` (um certificado próprio, como o do Duck DNS). Pessoas e números inventados (Ana, Beto).

O site do CorrerIA tem os testes dele, em `site/tests/` (`site/README.md` diz como rodar); no GitHub, a ação **CorrerIA - Site**, só quando a pasta `site` muda.

## <img src="../docs/icons/music.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;À mão: o Spotify com uma conta de verdade

Os testes usam um Spotify e um tocador de mentira (`fake_spotify.py` e o `SDK` do `test_screen_spotify.py`). O que só uma conta que o Spotify aceita prova, em uns cinco minutos:

1. **Entrar**, no computador, pelo endereço https: siga o cartão de **Configurações › Integrações › Spotify** até o **Conectado**. O endereço da barra não pode ficar com o `code=`.
2. **Tocar aqui**: na Tela cheia, abra o Spotify e toque numa playlist. O som sai do computador, e **Onde tocar** marca **Nesta tela**.
3. **Outro aparelho**: com o Spotify aberto no celular, abra **Onde tocar**, escolha o celular, mude o volume e passe a música. O cartão mostra a música certa em até 10 segundos.
4. **Um som de cada vez**: com a música tocando, abra o YouTube. A música para.
5. **A barra**: recolha o cartão com a música tocando. A capa e o nome ficam embaixo, e o painel, inteiro em cima.
6. **No aplicativo do Android** (um tablet deitado, de 1100 pixels ou mais), repita o 2. Se o som sair, pronto. Se não, o cartão abre sozinho em **Onde tocar**
   e diz o motivo: anote a frase, o modelo do tablet e a versão do **Android System WebView**, e repita o 3.
7. **Sair da conta** nas Configurações: na Tela cheia, o cartão pede para entrar.

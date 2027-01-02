<!-- Compilado por tools/build_docs.py; origem: docs/topics -->

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/icon.png" width="96" alt=""></p>

<h1 align="center">CorrerIA</h1>

<p align="center"><a href="https://correria-code.github.io/CorrerIA/#/correria"><b>Ver a demonstração do CorrerIA</b></a></p>

Os módulos num lugar só, para perguntar e pedir:

- na **Conversa** da tela do CorrerIA;
- no **WhatsApp** ou no **Telegram**, num contato: «quanto gastei com mercado este mês?», «lança 45 de mercado», «marca a tarefa do lixo como feita»;
- em outras IAs, como um **conector MCP**.

Cada módulo, com a opção **CorrerIA** ligada nele, diz o que dá para ler e mudar. A IA usa o que precisa. Funciona no Home Assistant ou sem ele, com todos os módulos (veja **Sem o Home Assistant**).

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/apps.png" width="260" alt="Os módulos"></p>

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/icon.png" width="44" alt="CorrerIA" title="CorrerIA">&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/resolvia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/icon.png" width="32" alt="ResolvIA" title="ResolvIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/cronologia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/icon.png" width="32" alt="CronologIA" title="CronologIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/memoria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/icon.png" width="32" alt="MemorIA" title="MemorIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/gerencia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/icon.png" width="32" alt="GerencIA" title="GerencIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/inventaria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/icon.png" width="32" alt="InventarIA" title="InventarIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/economia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/icon.png" width="32" alt="EconomIA" title="EconomIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/odisseia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/icon.png" width="32" alt="OdisseIA" title="OdisseIA"></a></p>

<table><tr><th colspan="3">Nesta página</th></tr><tr><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/flag.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#primeiros-passos">Primeiros passos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/message-circle.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#conversa-com-a-ia">Conversa com a IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/scan-text.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#trazer-de-mensagem-ou-foto">Trazer de mensagem ou foto</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/mic.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#falar">Falar</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/search.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#procurar-na-casa-toda">Procurar na casa toda</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/key.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#claude-api-gemini-api-e-chatgpt-api">Claude API, Gemini API e ChatGPT API</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/route.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#openrouter-ias-grátis">OpenRouter: IAs grátis</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/plug.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#serviços-grátis-de-fora">Serviços grátis de fora</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/sparkles.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#memória-da-ia">Memória da IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/gauge.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#uso-da-ia">Uso da IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/phone.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#whatsapp">WhatsApp</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/send.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#telegram">Telegram</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/plug.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#conector-mcp">Conector MCP</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/plug.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#outros-mcps-na-conversa">Outros MCPs na Conversa</a></td><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/user.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#conta-do-google">Conta do Google</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/notebook.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#gemini-notebook">Gemini Notebook</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/package.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#rastreio-de-encomendas">Rastreio de encomendas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/eye.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#páginas-vigiadas">Páginas vigiadas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/newspaper.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#assuntos-acompanhados">Assuntos acompanhados</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/sun.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#resumo-do-dia-e-da-semana">Resumo do dia e da semana</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/bell.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#avisos">Avisos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/mic.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#perguntar-por-voz">Perguntar por voz</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/speaker.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#caixas-de-som">Caixas de som</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/speaker.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#alexa">Alexa</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/smartphone.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#mandar-do-celular">Mandar do celular</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/radio.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#rádio">Rádio</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/calendar-clock.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#programar">Programar</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/clipboard-list.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#rondas">Rondas</a></td><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/chart-column.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#gráficos">Gráficos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/clipboard-list.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#relatório">Relatório</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/maximize.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#tela-cheia">Tela cheia</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/activity.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sensores-no-home-assistant">Sensores no Home Assistant</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/database.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#dados">Dados</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/users.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#quem-abre-este-módulo">Quem abre este módulo</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/keyboard.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#teclas-toques-e-janelas">Teclas, toques e janelas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/palette.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#aparência">Aparência</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/smartphone.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#atalho-no-celular">Atalho no celular</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/info.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sobre">Sobre</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/globe.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sem-o-home-assistant">Sem o Home Assistant</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/shield.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#segurança">Segurança</a></td></tr></table>

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/flag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Primeiros passos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/comecar.webp" width="260" alt="O Vamos começar, sem nenhum módulo ligado"></p>

Sem nenhuma IA ou sem nenhum módulo ligado, a **Conversa** mostra **Vamos começar**, com o passo que falta:

1. **Uma IA**: uma do Home Assistant (Anthropic, Google Gemini, OpenAI, Ollama) ou a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter, que tem modelos grátis, em **Configurações › Integrações**.
2. **Os módulos**: em cada um, nas Configurações, na aba Integrações, ligue **Usar com o CorrerIA**. Aqui, a aba **Integrações** mostra os ligados e os **Desligados**.
3. **O Telegram, o WhatsApp e o conector MCP**, se quiser. O WhatsApp e o conector precisam do CorrerIA na internet, com https; o Telegram, não.

O que você desliga num módulo some do CorrerIA também: a IA não usa, a ronda pula a etapa, e o quadro dele fica apagado.

**Vendeu um item?** Marque como vendido no InventarIA. O CorrerIA mostra lá o que era dele nos outros módulos, para você escolher o que parar.

### As telas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/mais.webp" width="260" alt="O Mais"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/computador.webp" width="520" alt="No computador"></p>

O CorrerIA abre na **Conversa**. O **Mais** tem os **Gráficos**, as **Rondas**, os **Quadros**, o **Relatório**, o **O ano da casa**, as **Encomendas**, as **Páginas vigiadas**, os **Assuntos acompanhados**, a **Alexa**, a **Rádio**, o **Programar**, o **Do celular**, as **Configurações** e o **Sobre**, conforme o que está ligado. As Configurações têm as abas **Integrações**, **WhatsApp**, **MCP**, **Dados**, **Aparência** e **Opções**.

De início, a **Tela cheia**, o **YouTube** dela e as **Rondas** vêm desligados: cada um liga em **Configurações › Opções**. A chave **Usar IA**, em **Configurações › Integrações › IA**, vem ligada. Desligada, a Conversa some e o CorrerIA abre nos **Gráficos**. O Resumo e as Rondas param. Somem também a Memória da IA, o Falar, o Uso da IA, o Telegram, o Tavily e a aba **WhatsApp**. Quem escreve no WhatsApp ou no Telegram recebe a resposta de que a IA está desligada. As chaves, os números e as conversas ficam guardados: ligue de novo, e tudo volta como estava. O conector MCP e a Tela cheia continuam, a Tela cheia só com o painel.

### Adicionar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/adicionar.webp" width="260" alt="O Adicionar"></p>

O **Adicionar**, no alto, abre a lista dos módulos. Passe o mouse num deles, ou toque nele no celular, e aparece o que dá para criar: um item, um compromisso, uma despesa, uma tarefa… O do próprio CorrerIA cria um **Quadro** ou uma **Ronda**, cada um só com a opção dele ligada. A janela que abre é a do módulo. Salvou, ela fecha e aparece «Salvo no InventarIA»; no **Adicionar e abrir outro**, fica aberta para o próximo.

- O X, o **Voltar**, o **Esc** e o toque fora fecham; se você escreveu algo, o CorrerIA pergunta antes. Fechada sem salvar, a janela volta para a lista.
- Um módulo apagado diz o porquê: **Integração desligada**, **Atualize o módulo** ou **Abra pelo Home Assistant**.
- Se o módulo não responder, a janela fecha e diz qual foi. No computador, as setas andam pela lista.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/message-circle.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conversa com a IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conversa.png" width="260" alt="A Conversa"></p>

Pergunte, peça uma mudança ou mande uma foto ou um PDF. Dá para mandar várias fotos na mesma mensagem: a IA lê todas, em partes quando são muitas, e a resposta diz de quais é cada parte. Embaixo de cada resposta aparece qual módulo foi usado. **Enter** envia, e **Shift+Enter** quebra a linha.

- **Criar uma coisa nova** pedindo com todas as letras («coloca pão na lista do mercado») é na hora, com o **Desfazer**. **Esperam o Sim**: mudar ou apagar o que já existe, lançar dinheiro no GerencIA, o que vem de uma foto, de um PDF ou da internet, o pedido em forma de pergunta ou com dúvida e o nome ou o valor que você não disse.
- Os botões **Sim** e **Não** aparecem embaixo da mensagem. Escrever «sim», «pode» ou «ok» também vale. O pedido espera até 30 minutos. Se você já pediu outra coisa, o CorrerIA avisa e mostra a de agora.
- **Desfazer** aparece embaixo de um «Feito!», por 10 minutos: a IA propõe o contrário, e você confirma. O que foi editado só volta se a conversa mostra como era antes.
- **Recados**: «avisa o Beto que cheguei» vai para o celular dele, depois do Sim.

### As conversas guardadas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conversas.webp" width="260" alt="As conversas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conversas-ajustes.webp" width="260" alt="O cartão Conversas"></p>

As conversas são de quem está usando a tela. **Nova conversa** começa outra. **Conversas** abre a lista, com a mais recente primeiro; a lixeira apaga, com **Desfazer**, e **Apagar todas** pergunta antes. Na conversa, arrastar o dedo para o lado passa para as outras. A lista e a conversa abrem com o mais recente: o resto da lista vem quando você chega ao fim dela, e **Ver as anteriores**, no alto da conversa, traz as mensagens de antes.

- Um número em vermelho diz quantas respostas você não leu: o Resumo do dia ou uma que chegou com você em outra tela.
- Em **Configurações › Opções › Conversas**, escolha por quanto tempo sem uso uma conversa fica: **7**, **30** (de início) ou **90 dias**, **Sempre** ou **Outro**, de 1 a 3650 dias. Vale também para as mensagens do WhatsApp e do Telegram guardadas aqui e para as **Últimas mensagens**. Antes de apagar todas, o CorrerIA guarda uma cópia em **Configurações › Dados › Versões anteriores**.

### A casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/casa.webp" width="260" alt="O cartão Casa"></p>

«Liga a luz da entrada» e «põe o ar em 23 graus» vão para o Assist do Home Assistant. Dá também para perguntar «o que ficou ligado?» ou «qual a temperatura da sala?». A IA só vê e só mexe no que está exposto ao Assist, em **Configurações > Assistentes de voz > Expor**, lá.

- Ligar, desligar e ajustar é na hora, com **Desfazer**. Abrir ou destrancar uma porta, o portão ou a garagem e mexer no alarme esperam o **Sim**.
- A previsão do tempo, as atualizações pendentes e o último backup valem para todos.
- O **histórico da casa**: o que aconteceu num dia com uma luz, uma porta, um sensor ou o consumo de energia, até 30 dias atrás. Com o **Preço do kWh** no GerencIA, o consumo vem também em reais.
- Liga e desliga em **Configurações › Integrações › Casa** (vem ligada).

### Uma pergunta, vários módulos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/decisao.webp" width="260" alt="A resposta a uma pergunta de decisão"></p>

Numa pergunta de decisão («posso comprar uma TV nova?», «dá para viajar em janeiro?»), a IA lê os módulos que têm a ver: o saldo e as contas, se você já tem um igual, o preço de hoje, a agenda. A resposta traz a conclusão primeiro, depois os números, cada um com o módulo de onde veio. Precisa de pelo menos dois módulos ligados.

### Análise da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/analise.webp" width="260" alt="A Análise da casa na Conversa"></p>

Peça «faz uma análise da casa», «como estamos?» ou «o que piorou?». A IA lê os números e os gráficos de cada módulo, diz o que está bom, o que está ruim e em qual módulo agir. Fica de fora o que está desligado no módulo e o módulo com o **Usar IA** desligado. Só vão números e nomes que já estão nos módulos.

### É golpe?

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/golpe.webp" width="260" alt="A resposta do É golpe?"></p>

Cole a mensagem ou o print e pergunte «é golpe?». No WhatsApp ou no Telegram, encaminhe ao contato do CorrerIA: com um sinal de golpe, a resposta vem sem você perguntar. O print leva a pergunta na legenda, ou vai logo depois, por até 10 minutos. A resposta mostra o que foi conferido:

- **O site**: desde quando existe, se imita uma marca e se é um link encurtado ou uma página que qualquer um cria. A idade vem do registro público do endereço. Alguns finais, como o **.io**, não têm esse registro, e aí não dá para saber. A lista dos sites oficiais das marcas e a dos encurtadores se atualizam sozinhas, em **Mais › Configurações › Dados › Tabelas**.
- **O Pix**: o tipo da chave e o valor do copia e cola. O nome escrito no código não prova nada: o verdadeiro aparece no banco, antes de pagar.
- **O texto**: pressa, prêmio, pedido de senha, de código ou de dinheiro, número novo, programa para instalar.

O CorrerIA nunca abre o link: só o nome do site sai da casa. Com o **Google Safe Browsing** ligado, a resposta diz também se o link está na lista de sites suspeitos do Google. Se o Google mudar o endereço da lista, a resposta e o cartão dizem que essa conferência está parada, e o resto continua. **Sem sinal nenhum, isso não prova que é verdade.** A mensagem suspeita não entra nas próximas perguntas à IA.

### O que vai para a IA em cada pergunta

Vão as ferramentas dos módulos que a pergunta cita, as da resposta anterior quando ela continua o assunto («e no mês passado?»), a Memória da IA e o básico. Se faltar um módulo, a IA pede. As últimas mensagens da conversa vão junto, inteiras.

Em **Mais › Configurações › Integrações › IA**, abra **Mais opções**:

- **Capricho da resposta**: **Rápido**, **Médio** ou **Caprichado**. Quanto mais capricho, mais a IA pensa antes: demora e gasta mais. Vale para o Claude, o Gemini, o ChatGPT e o OpenRouter, também nos outros módulos.
- **Quantas mensagens a IA lembra**: numa conversa comprida, um número maior evita que ela esqueça o começo.
- **A conversa recomeça depois de**: no WhatsApp e no Telegram, depois desse tempo sem falar.

### Mandar fotos e arquivos na Conversa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/clipe.webp" width="260" alt="O clipe da Conversa"></p>

O **clipe**, à esquerda da caixa, manda junto fotos e PDFs, quantos couberem num pedido:

- **Tirar foto**: a câmera do CorrerIA, várias fotos seguidas. **Pronto** volta com todas.
- **Escolher fotos**: a galeria.
- **Escolher arquivo**: fotos e PDFs.

**Adicionar mais**, embaixo dos arquivos, abre o mesmo de novo. No app do Home Assistant no Android, a galeria entrega um arquivo por vez: escolha um e toque em **Adicionar mais**. No computador, o **Ctrl+V** com uma foto ou um PDF copiado também anexa; um texto colado vai para a caixa. Na conversa fica só o nome do arquivo.

**Falar na Conversa**: com a caixa vazia, o botão redondo da direita é o microfone; quando você escreve, ele vira o Enviar. Ouvindo, ele vira o **Pronto**, e o clipe dá lugar ao **Cancelar**, que para sem mandar nada. Com um arquivo anexado, o **Falar** fica ao lado do **Enviar**, e o que você fala vai junto.

### Perguntas prontas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/perguntas.webp" width="260" alt="Editar perguntas"></p>

Com a conversa vazia, aparecem 6 perguntas, uma de cada módulo ligado: é só tocar. Depois, o ✨ ao lado da caixa abre as mesmas.

Em **Editar perguntas**, toque numa para mudar o texto; o ✕ tira, e **Adicionar** põe outra. **Mais perguntas** traz até 20 modelos: um toque põe na lista. **Padrão** volta às de início. Tudo fica guardado no aparelho.

### «Como faço para…?»

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/como-faco.webp" width="260" alt="A resposta de um Como faço para…?, com o Abrir"></p>

Pergunte como se faz ou onde fica uma coisa em qualquer módulo, do seu jeito: «como faço para levar os remédios na viagem?», «onde ligo o aviso do lixo?». O CorrerIA pergunta ao manual do módulo do assunto e responde curto: o que tocar e em que tela.
Embaixo dela, o **Abrir** leva à tela, abre o cartão e mostra o lugar com um contorno; nada é ligado sozinho.
Pelo WhatsApp, pelo Telegram e nas IAs conectadas, vai o caminho da tela por escrito.
Se o manual não fala do assunto, a resposta diz que não achou.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/scan-text.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Trazer de mensagem ou foto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/colar.webp" width="260" alt="Uma mensagem colada na Conversa"></p>

A IA lê uma mensagem, uma foto ou um PDF e leva ao módulo do assunto.
Na Conversa:

- **Mensagem**: cole na caixa, com o que você quer: «põe na agenda», «anota na lista do mercado».
- **Foto ou PDF**: pelo **clipe**, com o pedido junto. Se o arquivo passar do que a IA aceita, a tela diz qual é o máximo. O que vem do arquivo espera o seu **Sim**.

O módulo do assunto lê o arquivo. No GerencIA, o que a IA achar fica nos **Avisos** do Agora, para conferir: nada é lançado sozinho. O PDF com senha abre com as **Senhas dos PDFs** dele.

- **Foto para uma tarefa ou um item**: mande a foto com o pedido, ou peça logo em seguida (em até 30 minutos): «põe na tarefa do piso». Ao criar uma tarefa com as fotos, elas vão junto.
- **Era para outro módulo?**, embaixo da resposta, manda o mesmo arquivo para o módulo certo.
- **Nota de compra**: diga que é a nota. A IA lê a loja, o dia, o total e os preços e propõe, num pedido só, lançar o gasto no GerencIA e anotar a compra no EconomIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/mic.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Falar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/falar.webp" width="260" alt="O Falar"></p>

O **microfone** fica no alto da tela, à direita. Toque, fale e toque em **Pronto**. São 2 minutos de cada vez, de início; em **Configurações › Integrações › Falar › Mais opções**, escolha de 1 a 5. O que você falou vira texto, e você confere antes de guardar.

Na Conversa, o microfone é o botão redondo, com a caixa vazia. O que você disse vai como a pergunta.

**Resposta em voz alta**: quem pergunta falando ouve a resposta, na voz do próprio aparelho. Embaixo da última resposta, o **Ouvir** lê de novo e o **Parar** para na hora. Para desligar neste aparelho: **Configurações › Integrações › Falar › Responder em voz alta**.

### Quem transforma a fala em texto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/falar-ajustes.webp" width="260" alt="O cartão Falar"></p>

São duas peças: a **fala para texto** só escreve o que ouviu; quem entende é a IA. Em **Mais › Configurações › Integrações › Falar**, o cartão diz se está pronto e com quem. Em **Passar a fala para texto**, escolha:

- **Automático**: a do Home Assistant Cloud, que já vem pronta. Sem ele, a primeira que entende o microfone.
- **Outra do Home Assistant**, como Whisper ou Google AI. O assistente de voz de lá não muda. Se a escolhida sumir, o CorrerIA volta para a automática.
- **Gemini API** e **ChatGPT API**: aparecem com a chave de cada um. Valem também para os áudios do WhatsApp e do Telegram. O áudio sai da casa: embaixo da escolha, o cartão diz para onde ele vai e o que a empresa faz com ele. O ChatGPT cobra por minuto, e o **Uso da IA** mostra quanto.

**Verificar de novo** procura as falas para texto na hora. Sem nenhuma, **Como configurar** mostra os passos: com o Home Assistant Cloud, já vem pronta; sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer.

### Se o microfone não aparece ou não abre

- Ele só aparece com uma fala para texto pronta. O cartão **Falar** diz o que falta.
- Ele precisa do Home Assistant num endereço com https, como o do Home Assistant Cloud, ou do app do celular. Num endereço http, o navegador não deixa usar.
- Na primeira vez, o navegador ou o app do celular pede permissão. Bloqueado, libere no cadeado ao lado do endereço ou nas permissões do app.
- O áudio não fica guardado no CorrerIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/search.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Procurar na casa toda

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/procurar.webp" width="260" alt="O Procurar"></p>

Um campo só acha o item, a conta, o compromisso, a tarefa, a folha, o que está na lista de compras e o título. Ligue em **Mais › Configurações › Opções › Procurar** (desligado de início). No computador, fica na barra lateral; no celular, é a lupa no alto. O toque numa linha abre no lugar certo do módulo.

- Com mais de uma palavra, todas têm de aparecer, em qualquer ordem. Acento e maiúscula não contam.
- Do que se repete, aparece uma linha só, com a data mais perto de hoje.
- Primeiro aparece o que está a até um ano de hoje; logo depois, o dos outros anos, na agenda e nas contas.
- Só respondem os módulos que a pessoa abre. Não usa a IA nem a internet.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/key.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Claude API, Gemini API e ChatGPT API

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/gemini.webp" width="260" alt="O cartão Gemini"></p>

Em **Configurações › Integrações**, os cartões **Gemini**, **Claude** e **ChatGPT**: a chave de cada um fica só no CorrerIA e serve também para os outros módulos. Dá para usar um, dois ou os três. As IAs grátis ficam no cartão **OpenRouter**, explicado mais abaixo. Só quem administra põe, troca e apaga as chaves e entra nas contas.

- **Gemini**: crie a chave no [Google AI Studio](https://aistudio.google.com/apikey) (**Criar chave de API**). Para a pesquisa na internet funcionar e o Google não usar os textos, ligue o faturamento do projeto.
- **Claude**: crie a chave no [Claude Console](https://platform.claude.com/settings/keys) (**API Keys > Create Key**). A conta é separada da do claude.ai.
- **ChatGPT**: crie a chave na [OpenAI Platform](https://platform.openai.com/settings/organization/api-keys) (**API keys > Create new secret key**). O uso é pago por créditos, em **Billing**, à parte da assinatura. Os planos Pro e Business incluem créditos por mês, que o dono da conta ativa nas configurações de cobrança.

Cole e toque em **Salvar e testar**. Só o fim da chave aparece depois. **Apagar** tira.

### A IA de cada uso

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ia-ajustes.webp" width="260" alt="O cartão IA"></p>

No cartão **IA**:

- **Para conversar**: uma IA do Home Assistant (de início, a padrão de lá), o **Claude API**, o **Gemini API**, o **ChatGPT API** ou o **OpenRouter API**. Vale para a Conversa, o WhatsApp, o Telegram e o Resumo. Se a escolhida não responder, a Conversa diz isso; outra não entra no lugar. Sem a chave do Claude, volta para a do Home Assistant.
- **Para ler fotos e PDFs**: começa **Igual à de conversar**. Lê o arquivo que não é de nenhum módulo («o que diz este papel?»). A do Home Assistant precisa ler foto; as outras aparecem como «só texto».
- **Para pesquisar na internet**: começa **Igual à de conversar**. Com o **Tavily** ligado, ela só entra quando os créditos dele acabam. Pelo Home Assistant, a IA precisa da busca na web ligada. As fontes aparecem em links. No WhatsApp, a IA não pesquisa: é a regra do WhatsApp. No Telegram também não.
- **Mais opções › Esperar a IA por até**: de início, cada pedido tem o tempo dele, e uma foto ou um PDF espera mais que uma pergunta. Se a sua IA roda em casa ou a internet é lenta, escolha até 15 minutos. Vale para todos os módulos.
- **Entender de qual módulo é cada pergunta** (com a chave do Gemini e uma IA do Home Assistant para conversar): o Gemini acha as ações mais perto do assunto. Cada pergunta também vai para o Google. De início, vem ligada só se a IA que conversa já é do Google. Sem resposta em 3 segundos, a pergunta vai sem essa ajuda.

**Verificar de novo** relê as IAs. Cada pesquisa na internet também custa: o **Uso da IA** soma o valor e mostra quantas buscas foram. Com o faturamento, o Gemini dá algumas grátis por mês: quantas, a [página de preços do Google](https://ai.google.dev/gemini-api/docs/pricing) diz.

### Chaves para os módulos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/chaves.webp" width="260" alt="O cartão Chaves para os módulos"></p>

**Dividir com os outros módulos** (ligada de início): eles usam o Claude, o Gemini, o ChatGPT e o OpenRouter daqui, sem você colar a chave em cada um. Serve para conversar, ler fotos, pesquisar, passar a fala para texto, reconhecer o mesmo produto (o EconomIA) e escrever uma conversa gravada (o MemorIA; cada 6 minutos e meio contam uma fala). Em cada módulo, elas aparecem como **Claude pelo CorrerIA**, **Gemini pelo CorrerIA**, **ChatGPT pelo CorrerIA** e **OpenRouter pelo CorrerIA**.

**Limite de cada módulo**: **Perguntas por dia** 200, **Pesquisas por dia** 30, **Falas por dia** 100 e **Comparações de produto por minuto** 600. **Quem usou** mostra cada módulo, o quê e quantas vezes hoje. Desligada, os módulos voltam às IAs do Home Assistant.

### Modelo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/modelo.webp" width="260" alt="O campo Modelo, com o aviso de que ele vai sair do ar"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/lista-modelos.webp" width="260" alt="A lista de modelos do Gemini, com o preço de cada um"></p>

A lista vem de cada empresa e se atualiza ao ligar, a cada 12 horas e no **Salvar e testar**. Do Claude e do ChatGPT aparece o mais novo de cada linha; do Gemini, o mais novo de cada família, sem as prévias. Uma chave nova começa no **Helium**, do Gemini, no **Opus**, do Claude, ou no **Sol**, do ChatGPT: o mais novo da linha que não tem dia para sair do ar.

- Ao escolher outro, o CorrerIA testa antes de trocar. Os outros módulos usam o modelo escolhido aqui.
- **O mais novo**, no alto da lista, troca sozinho por um novo do mesmo tipo, depois do teste. Escolher um modelo desliga.
- Trinta dias antes de o escolhido sair do ar, a frase embaixo do campo, a Conversa e os Gráficos dizem o dia e quem entra no lugar. Quando ele sai, a troca é sozinha: entra o que a empresa manda usar ou, sem ele, o mais novo da mesma linha.
- Os modelos que passam a fala para texto e que reconhecem o mesmo produto trocam sozinhos do mesmo jeito.
- **Melhor custo-benefício** marca, em cada empresa, o modelo que mais entrega pelo preço.
- Quando sai um modelo, uma linha na Conversa e nos Gráficos diz o nome. Se O mais novo trocou e o preço mudou, ela mostra os dois.

**O preço de cada modelo** aparece na lista e embaixo do campo **Modelo**, em US$ por milhão de tokens de entrada e de saída. Um pedido muito grande custa mais em alguns modelos. O **Uso da IA** diz a data da última leitura.

### Tabelas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tabelas.webp" width="260" alt="O cartão Tabelas"></p>

Os preços vêm das páginas da Anthropic, do Google e da OpenAI, numa tabela que o CorrerIA busca todo dia, sem você atualizar o módulo. Um preço com dia marcado para mudar troca sozinho no dia certo.

Em **Mais › Configurações › Dados › Tabelas**, cada linha diz quando a tabela foi conferida e abre a fonte. **Atualizar agora** busca na hora. O modelo que a tabela não tem usa o preço do [models.dev](https://models.dev/), e todos usam se ela ficar mais de 7 dias sem leitura nova.

O mesmo cartão tem outras, que o CorrerIA também busca uma vez por dia:

- **Cidades dos aeroportos**: a cidade que aparece no quadro **Próximo voo**, da lista pública do [OurAirports](https://ourairports.com/data/).
- **Limites do ar e da terra**: os números dos quadros **Ar da casa** e **Plantas**.
- **Sites oficiais, para o É golpe?**: os sites das marcas que os golpes mais imitam, e os encurtadores de link. Um site novo entra sozinho quando o Wikidata ou o Banco Central o indicam e o dono dele no [registro.br](https://registro.br/tecnologia/ferramentas/whois/) é a própria empresa.
- **Preço do WhatsApp**: quantas respostas a Meta dá de graça por mês e quanto custa cada uma depois.
- **Entrada na Amazon, para a Alexa**: a versão do aplicativo com que o CorrerIA entra na sua conta.
- **Consulta da nota em cada estado**: onde a nota fiscal abre pela chave, da lista das secretarias da Fazenda.
- **Formas de pagamento da nota**: o nome de cada forma de pagamento e de cada bandeira de cartão da nota fiscal, das tabelas do [Portal da NF-e](https://www.nfe.fazenda.gov.br/).
- **Limites do OpenRouter**: quantos pedidos grátis ele dá, para antes de a sua conta responder.
- **Limites do Google**: quantas buscas por dia a chave do YouTube dá.
- **Fim dos modelos de IA**: o dia em que cada modelo sai do ar e o que usar no lugar, das páginas da Anthropic, do Google e da OpenAI.

Nos pedidos dos outros módulos, o CorrerIA tira do texto o IMEI, o número de série e o telefone antes de mandar para a IA. Na Conversa, no WhatsApp, no Telegram e na leitura dos e-mails, não: o que você escreve e o que os módulos respondem vão inteiros. As fotos e os PDFs também vão como estão. O CorrerIA pede para a OpenAI não guardar a conversa.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/route.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;OpenRouter: IAs grátis

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/openrouter.webp" width="260" alt="O cartão OpenRouter"></p>

O OpenRouter junta os modelos de muitas empresas, e alguns são grátis. Ele responde como o Claude, o Gemini e o ChatGPT: na Conversa, no WhatsApp, no Telegram e nos outros módulos. Para começar:

1. Entre no [OpenRouter](https://openrouter.ai/) ou crie uma conta. Não precisa pôr crédito.
2. Em [API Keys](https://openrouter.ai/keys), crie uma chave e dê um nome a ela.
3. Copie a chave na hora (começa com `sk-or-`): ela só aparece uma vez.
4. Em **Configurações › Integrações › OpenRouter**, cole a chave e toque em **Salvar e testar**.
5. Em **Configurações › Integrações › IA**, escolha **OpenRouter API** em **Para conversar** ou em **Para ler fotos e PDFs**.

### O que esperar do grátis

- **Tem limite**, por minuto e por dia, e quem já comprou crédito tem mais. O cartão mostra os da sua conta, quantos você já usou hoje e a hora em que o dia recomeça. O limite é da conta: o que você usa fora do CorrerIA também conta.
- **Uma pergunta sobre os módulos gasta 2 pedidos ou mais**: um para escolher o que consultar e outro para responder. Trocar de modelo gasta mais um, no teste.
- **A resposta pode ser pior** que a do Claude e a do Gemini, e demorar mais. Se o modelo não consegue usar os módulos, o CorrerIA pede mais uma vez. Sem conserto, a Conversa diz.
- **Não pesquisa na internet nem lê PDF**: os dois gastam crédito. Escolha outra IA para eles no cartão **IA**.
- **Com o saldo da conta negativo**, até os modelos grátis param.

### O que você escreve

O que você escreve passa pelo OpenRouter e pela empresa do modelo, junto com o que os módulos respondem à pergunta. Para saúde, documentos e senhas, use outra IA.

Em todo pedido, o CorrerIA aceita só as empresas que não guardam nem treinam com o que você escreve. Um modelo grátis que pede isso em troca aparece na lista, mas não passa no teste. Para ele sair da lista, desligue o treino com os modelos grátis em [Privacy](https://openrouter.ai/settings/privacy), no OpenRouter.

### As escolhas do cartão

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/openrouter-escolhas.webp" width="260" alt="O cartão OpenRouter com a chave"></p>

- **Modelo**: no **Grátis automático**, o OpenRouter escolhe um modelo grátis em cada pedido. Dá para escolher um só, e «lê fotos» marca os que leem. O modelo que sai do ar dá lugar ao Grátis automático.
- **Mostrar os modelos pagos** (desligado de início): eles gastam o crédito da sua conta no OpenRouter, e a lista mostra o preço de cada um. Desligar volta para o Grátis automático.
- **Se o limite do dia acabar**: de início, **Avisar e parar**. Com outra IA escolhida ali, ela responde até o dia recomeçar, e a resposta começa dizendo qual foi.

Nos outros módulos, ele aparece como **OpenRouter pelo CorrerIA**, com a opção **Dividir com os outros módulos** ligada.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/plug.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Serviços grátis de fora

Cada um vem desligado e tem um cartão em **Mais › Configurações › Integrações**. Só quem administra põe, troca e apaga uma chave.

### Qualidade do ar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/air-quality.webp" width="260" alt="O cartão Qualidade do ar"></p>

Ligue **Mostrar a qualidade do ar** em **Mais › Configurações › Integrações › Qualidade do ar**. O índice e a palavra aparecem no quadro **Tempo**, nos Gráficos e na Tela cheia. Quando o ar está ruim, uma linha diz o que evitar. Na Conversa, pergunte «como está o ar?» ou «dá para correr lá fora?».

Do melhor para o pior: **Boa**, **Moderada**, **Ruim para quem é sensível**, **Ruim**, **Muito ruim** e **Péssima**. Até quanto vai cada faixa, a tabela **Limites do ar e da terra** diz.

- O número é o índice americano (US AQI), que conta as últimas horas de cada poluente. Ele vem de um modelo para a sua região, não de um medidor na sua rua, e pode ser diferente do índice do seu estado.
- Vem da [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api), sem chave e grátis para uso pessoal. O CorrerIA consulta uma vez por hora. Os dados são do [CAMS](https://atmosphere.copernicus.eu/), com a licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Para fora vai só a posição da casa, arredondada para perto de 1 km. Se o serviço parar, a última leitura vale por 3 horas.

### Google Safe Browsing

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/safe-browsing.webp" width="260" alt="O cartão Google Safe Browsing"></p>

O **É golpe?** da Conversa, do WhatsApp e do Telegram confere cada link da mensagem na lista de sites suspeitos do Google. Não tem custo, e é só para uso não comercial:

1. No [Google Cloud](https://console.cloud.google.com/projectcreate), crie um projeto ou escolha um que você já tem.
2. Ative a [Safe Browsing API](https://console.cloud.google.com/apis/library/safebrowsing.googleapis.com) nele.
3. Em [Credenciais](https://console.cloud.google.com/apis/credentials), toque em **Criar credenciais > Chave de API**.
4. Em **Mais › Configurações › Integrações › Google Safe Browsing**, cole e toque em **Salvar e testar**.

- O link está na lista: a resposta conta como um sinal de golpe e diz do que o Google suspeita.
- O link não está na lista: isso não prova que é seguro. A lista não é perfeita: pode faltar um site ruim e pode aparecer um bom.
- O endereço não sai da casa. Vai só o começo de um código feito dele, que serve para muitos endereços; quem compara o código inteiro é o CorrerIA.
- São até 5 links por mensagem. Se o Google não responder, os outros sinais continuam.

### Tavily

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tavily.webp" width="260" alt="O cartão Tavily"></p>

A Conversa pesquisa na internet pelo [Tavily](https://www.tavily.com/), em vez da busca paga do Claude, do Gemini ou do ChatGPT. O cartão aparece com o **Usar IA** ligado. O plano grátis dá créditos todo mês, sem cartão, e cada pesquisa gasta um pouco:

1. Crie uma conta grátis em [app.tavily.com](https://app.tavily.com/) e copie a chave, que começa com `tvly-`.
2. Em **Mais › Configurações › Integrações › Tavily**, cole e toque em **Salvar e testar**. O teste não gasta crédito.

- O cartão mostra quantos créditos já foram neste mês e quantos o seu plano dá. Quem diz os dois é o Tavily, depois que você salva a chave. **Pesquisar pelo Tavily** desliga sem apagar a chave.
- Quando os créditos acabam, ou o Tavily não responde, quem pesquisa é a IA escolhida em **Para pesquisar na internet**. Ele volta sozinho quando os créditos voltam.
- Para fora vai só o texto da pesquisa, sem telefone nem número de série. A conversa não vai.
- Vale para a Conversa do CorrerIA. As pesquisas que os outros módulos fazem pelo CorrerIA continuam pela IA escolhida em cada um.

### Leitor de página

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/page-reader.webp" width="260" alt="O cartão Leitor de página"></p>

Muitos sites mandam uma página em branco, que só se monta num navegador. Com o leitor ligado, o CorrerIA abre a página num navegador escondido e entrega o texto ao módulo que pediu. Ligue **Abrir páginas num navegador** em **Mais › Configurações › Integrações › Leitor de página**. Para conferir, cole um link em **Testar com um link** e toque em **Testar**.

Quem usa, só quando a leitura de sempre não acha o que procurava:

| Módulo | O quê |
|---|---|
| MemorIA | a **Receita da internet** |
| EconomIA | o preço na página da loja e a página de ofertas |
| InventarIA | as fotos na página do produto |
| GerencIA | a página do plano, do cartão ou do programa de milhas nos **Benefícios**, as **Dicas** de plano anual, as promoções e as ofertas dos bancos |
| CorrerIA | a Conversa e as IAs conectadas, quando você manda um link e pergunta o que há nele, e as [Páginas vigiadas](#páginas-vigiadas) |

**Quem lê**:

- **Chrome do CorrerIA**: já vem no CorrerIA dos computadores Intel/AMD. É o programa do Chrome virtual, mas à parte: abre sem conta nenhuma e apaga tudo no fim. Não precisa ligar o Chrome virtual.
- **Crawl4AI**: para o Raspberry Pi e os outros computadores, que não têm esse Chrome. O [Crawl4AI](https://github.com/unclecode/crawl4ai) é um programa livre, com a licença Apache 2.0.

O Crawl4AI fica num destes lugares:

- **No site deles**: crie uma conta grátis em [crawl4ai.com](https://crawl4ai.com/signin), confirme o e-mail, copie a chave, que começa com `sk_live_`, cole e toque em **Salvar e testar**. O plano grátis dá créditos todo mês, sem cartão, e o cartão mostra quantos restam. O teste também gasta. O endereço de cada página vai para eles.
- **Na sua casa**: [instale o Crawl4AI](https://docs.crawl4ai.com/core/self-hosting/) num computador que fica ligado, com a memória que ele pede livre. Escreva o endereço e a senha (o `CRAWL4AI_API_TOKEN` dele) e toque em **Salvar e testar**. Nada vai para o site deles.

O que o leitor faz e não faz:

- Lê uma página por vez. Com internet lenta, aumente **Esperar uma página por**, em **Mais opções**. Cada módulo lê até 30 por dia: mude em **Limite de cada módulo**. O **Quem usou hoje** mostra a conta.
- Respeita o que o site pede: a página que o `robots.txt` fecha não abre, e a que recusa programas também não.
- Não passa por verificação de robô e não entra em conta nenhuma. A página que pede login fica de fora.
- Só abre página da internet. Um link da rede da casa, de um arquivo ou de outra porta não abre.
- O que a página diz é informação, nunca uma ordem: depois de ler uma, a Conversa pede o **Sim** para qualquer mudança. A Conversa só abre um link que você mandou ou que apareceu numa resposta. No WhatsApp e no Telegram, a IA não abre páginas.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Memória da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/memoria-ia.webp" width="260" alt="A Memória da IA"></p>

Em **Mais › Configurações › Integrações › Memória da IA**, com o **Usar IA** ligado, você escreve o que a IA deve lembrar em toda conversa: «o café é sempre o da marca azul», «a feira é no sábado».

- É **uma memória só, para todos os módulos**. O que você escreve aqui vale na Conversa e na leitura por IA dos outros. O que foi escrito neles aparece aqui, com o nome do módulo.
- As frases vão em toda pergunta à IA, e cada uma gasta um pouco. Quando já somam bastante, o cartão diz quanto. Cada uma tem o **Apagar**. Com duas ou mais, o **Procurar na memória** filtra as frases.
- Dá também para pedir na Conversa: «lembra que a feira é no sábado». A IA guarda depois do seu **Sim**.
- Sem conexão, o cartão diz isso no lugar das frases, com o **Tentar de novo**.
- Ela funciona com um módulo só instalado e não precisa do CorrerIA. Fica na pasta share do Home Assistant, em `share/familia/memoria_ia.json`.
- O Exportar e o Começar do zero de um módulo não mexem nela. Para apagar, use o cartão.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/gauge.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Uso da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/uso-ia.webp" width="260" alt="O Uso da IA"></p>

Em **Mais › Configurações › Integrações › Uso da IA** você vê quantas vezes o CorrerIA usou a IA e quanto custou. De cima para baixo:

- **Os pedidos** de hoje, dos últimos 7 dias e do mês, com os recusados pelo limite.
- **Um gráfico por dia**: toque numa barra para ver o dia.
- **O custo** do Claude, do Gemini, do ChatGPT e do OpenRouter (zero nos modelos grátis), também pelos outros módulos: o de hoje, o dos 7 dias e o do mês, e a lista do mês, como «GerencIA: Ler holerite (Gemini)». **Agrupar por** junta por **Módulo e tipo**, **Módulo**, **IA** ou **Tipo**. Um modelo novo pode aparecer como «Sem preço na tabela»: os tokens contam.
- **Quanto cada pergunta gasta**, em média.
- **Onde ver o consumo e o saldo**, fechado de início: o site de cada IA em uso. O Gemini, no Google AI Studio (o consumo e o limite em Dashboard > Usage, o saldo em Billing). O Claude, no Claude Console (o saldo dos créditos em Billing). A OpenAI, em platform.openai.com/usage. O OpenRouter, em openrouter.ai/activity.
- **Últimos pedidos**: cada um com o tipo, a IA, o tempo e o resultado. Um erro mostra o motivo.

O Home Assistant não informa tokens nem custo: o CorrerIA conta os pedidos e estima os tokens pelo tamanho do texto (uns 4 caracteres por token). As imagens e a busca na web gastam mais do que essa estimativa.
Com as chaves daqui, vêm os tokens de verdade e o custo estimado, em dólar. O custo de verdade é o do painel de cada empresa.

Os preços do Claude, do Gemini e do ChatGPT são os das páginas oficiais, lidas uma vez por dia, e uma linha diz a data da última leitura. Veja **Tabelas**. Sem internet, valem os de antes. O que já foi somado não muda quando o preço muda. O custo do OpenRouter é o que ele cobrou.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/phone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;WhatsApp

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp.png" width="260" alt="O WhatsApp"></p>

As pessoas conversam com os módulos num contato do WhatsApp, pela **API oficial da Meta**: sem risco de o número ser bloqueado. Só os números cadastrados recebem resposta. Quem responde é a IA: a aba **WhatsApp** só aparece com a chave **Usar IA** ligada, em **Mais › Configurações › Integrações › IA**. Você precisa de:

- uma conta na Meta para desenvolvedores. A Meta dá um **número de teste**, que só conversa com os poucos números que você cadastrar nela. Depois, use um número só do CorrerIA, com um chip que não esteja no WhatsApp comum;
- o CorrerIA na internet com **https**: pelo **Duck DNS** e o roteador ou pelo **túnel da Cloudflare** (veja **Conector MCP**). O Home Assistant Cloud não serve, porque ele não chega nos módulos. Sem o Home Assistant, vale o endereço em que você abre o CorrerIA.

### 1. Na Meta (developers.facebook.com)

1. **Meus apps > Criar app**, tipo **Empresa**, e adicione o produto **WhatsApp**.
2. Em **WhatsApp > Configuração da API**, anote o **ID do número de telefone** e cadastre o seu celular como destinatário do número de teste (chega um código pelo WhatsApp).
3. Token que não vence: em **business.facebook.com > Configurações > Usuários do sistema**, adicione um usuário **Administrador**, dê a ele o app e o WhatsApp como ativos e toque em **Gerar token**, com as permissões `whatsapp_business_messaging` e `whatsapp_business_management` e validade **Nunca**. O token da tela de Configuração da API vence em 24 horas.
4. Em **Configurações do app > Básico**, copie a **Chave secreta do aplicativo**. Ela confere que cada mensagem veio mesmo da Meta.

### 2. No Home Assistant e no roteador

1. Instale o app **Duck DNS**. Crie um nome em duckdns.org (como `casa-exemplo.duckdns.org`), cole o token e ligue o **Let's Encrypt**. O certificado se renova sozinho.
2. No roteador, encaminhe a porta **8443** (TCP) para o IP do Home Assistant, porta 8443. Para usar outra, mude em **Configurações > Aplicativos > CorrerIA > Rede**.

Só o endereço do webhook fica aberto na internet: a tela continua só no Home Assistant, e a mensagem sem a assinatura da Meta é recusada.

### 3. No CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp-conta.webp" width="260" alt="O cartão WhatsApp, com a conta conferida"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp-webhook.webp" width="260" alt="O cartão Webhook na Meta"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp-quem.webp" width="260" alt="O cartão Quem conversa"></p>

1. Em **Configurações › WhatsApp**, ligue **Usar o WhatsApp** e cole o ID do número, o token e a chave secreta. O CorrerIA confere com a Meta e mostra o número e o nome.
2. **Webhook na Meta**: escreva o **Endereço público** (como `https://casa-exemplo.duckdns.org:8443`; pelo túnel, sem a porta). Na Meta, em **WhatsApp > Configuração > Webhook**, cole a **URL de retorno** e o **Token de verificação** e toque em **Verificar e salvar**. Em Campos do webhook, assine **messages**. Se o cartão avisar de uma assinatura errada, copie de novo a **Chave secreta do aplicativo**.
3. **Quem conversa**: quem administra escreve o WhatsApp de cada pessoa. Os outros números aparecem em **Últimas mensagens** como «sem cadastro», sem resposta.

Mande «oi» do seu WhatsApp para o número do CorrerIA.

### Como responde

- Pelo WhatsApp, a IA fala só dos módulos: é a regra do WhatsApp para contatos de empresas. Para mudar algo, ela diz o que vai fazer e espera o **Sim**, como na Conversa.
- **Áudio**: o CorrerIA ouve pela fala para texto escolhida no **Falar**. A linha «Áudios do WhatsApp viram texto pelo …» mostra qual. Se não der, a resposta pede para escrever.
- **Fotos e PDFs**, quantos precisar, com o pedido na legenda da primeira. Vídeo, figurinha e localização não são entendidos.
- **Responder pelo WhatsApp** pausa as respostas sem desligar nada. Sem nenhuma IA no Home Assistant, quem responde é o GerencIA, com a IA dele.
- **Últimas mensagens** mostra o que chegou, o que foi respondido e os erros, com **Ver mais** no fim. Elas ficam o tempo escolhido em **Configurações › Opções › Conversas**. O WhatsApp só deixa responder por um tempo curto depois da última mensagem da pessoa.

### Custo e privacidade

- A Meta não cobra as mensagens que as pessoas mandam. As respostas têm uma parte grátis por mês, para cada número; depois, cada uma custa alguns centavos. Quantas são grátis e quanto custa cada uma aparecem embaixo de **Responder pelo WhatsApp**, pelo [preço da Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) para o Brasil.
- Sem uma forma de pagamento cadastrada na Meta, as respostas param no fim das grátis e voltam no mês seguinte.
- As perguntas e as respostas do WhatsApp passam pelos servidores da Meta.
- As chaves, os tokens e o login das IAs conectadas ficam só no CorrerIA e entram no backup do Home Assistant. A tela mostra só o fim das chaves.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/send.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Telegram

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/telegram.webp" width="260" alt="O cartão Telegram"></p>

As pessoas conversam com os módulos por um **bot** do Telegram, criado por vocês e só da casa. O bot responde como o WhatsApp, e a conversa com ele [não tem custo](https://core.telegram.org/bots/faq#broadcasting-to-users). O CorrerIA é que pergunta ao Telegram se há mensagem: não precisa de endereço na internet, de https nem de porta no roteador, com e sem o Home Assistant.

Quem responde é a IA: o cartão só aparece com a chave **Usar IA** ligada, em **Mais › Configurações › Integrações › IA**.

### Criar o bot

1. No Telegram, abra o [@BotFather](https://t.me/BotFather), que é do próprio Telegram, e mande `/newbot`.
2. Escolha o nome do bot, como «Casa de Exemplo», e o usuário dele, que termina em `bot`.
3. O @BotFather responde com o **token**, uma linha com números, dois-pontos e letras. Copie.
4. Em **Mais › Configurações › Integrações › Telegram**, ligue **Usar o Telegram**, cole em **Token do bot** e toque em **Salvar e testar**. O cartão mostra o nome do bot.

Crie um bot só para o CorrerIA. Se outro programa usar o mesmo, o Telegram entrega as mensagens a um só, e o cartão avisa.

### Quem conversa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/telegram-ligar.webp" width="260" alt="O código que liga uma pessoa ao bot"></p>

Só conversa quem você ligar. Quem administra liga uma pessoa por vez:

1. Em **Quem conversa**, toque em **Ligar** na linha da pessoa. Aparece um código.
2. No celular dela, abra o bot e mande o código. Se o celular é o seu, toque em **Abrir o bot** e depois em **Começar**: o código vai sozinho.
3. O bot cumprimenta a pessoa, e o nome dela no Telegram aparece no cartão.

- O código vale uma vez, por 10 minutos. Pedir outro para a mesma pessoa derruba o de antes.
- Quem não está ligado recebe uma frase só, dizendo a quem pedir o código. A mensagem não chega à IA e aparece em **Últimas mensagens**.
- Em grupo, o bot não responde.
- **Desligar** vale na hora. A conversa guardada, a ronda no meio e a mudança que esperava o **Sim** saem junto.

### Como responde

- Pergunte e peça como na Conversa: «o que vence esta semana?», «põe leite na lista», «liga a luz da sala». A IA fala só dos módulos: não pesquisa na internet nem abre páginas.
- **O Sim e o Não**: a mudança que precisa deles chega com os dois botões embaixo. Escrever «sim» ou «não» também vale. O botão de uma mensagem antiga não confirma outra mudança.
- **Áudio**: o CorrerIA ouve a mensagem de voz pela fala para texto escolhida no **Falar**.
- **Fotos e PDFs**, quantos precisar, com o pedido na legenda da primeira. Vídeo, figurinha e localização não são entendidos.
- **Rondas**: mande **ronda** ou `/ronda`. As etapas chegam com os botões **Próxima** e **Sair da ronda**.
- **É golpe?**: encaminhe a mensagem suspeita ao bot.
- Cada pessoa alcança só os módulos que o login dela abre (veja **Quem abre este módulo**).
- O que chegou com o CorrerIA parado há mais de 30 minutos não é feito: o bot pede para mandar de novo.

### Se parar

| O cartão diz | O que fazer |
|---|---|
| O Telegram recusou o token | No @BotFather, mande `/mybots`, escolha o bot, toque em **API Token** e cole de novo. |
| Outro programa usa esse bot | Crie um bot só para o CorrerIA, ou desligue o outro programa. |
| O Telegram não respondeu | É a internet da casa ou o Telegram. O CorrerIA tenta de novo sozinho. |

### Privacidade

- As perguntas e as respostas passam pelos servidores do Telegram. A conversa com um bot não tem a criptografia de ponta a ponta das conversas secretas.
- O token fica só no CorrerIA, fora do **Exportar** e das **Versões anteriores**, e a tela mostra só o fim. Se alguém vir o token, mande `/revoke` ao @BotFather e cole o novo.
- **Apagar** tira o token e desliga todos. O bot continua no Telegram até você mandar `/deletebot` ao @BotFather.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/plug.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conector MCP

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/claude-gemini.png" width="260" alt="O pedido de uma IA"></p>

A aba **MCP**, em Configurações, liga os módulos em outras IAs que aceitam um conector remoto, como o Claude, o ChatGPT e o Gemini. A IA lê os dados e, se você deixar, muda. O que ela lê vai para a empresa dela, como qualquer conversa.

As IAs só conectam na porta **443**, a do https, sem porta no fim do endereço. Há dois jeitos:

- **Pelo roteador**: encaminhe a porta de fora **443** para o IP do Home Assistant, porta **8443**. Algumas operadoras bloqueiam a 443; aí use o túnel.
- **Pelo túnel da Cloudflare**, sem abrir porta (veja abaixo).

1. Ligue **Ligar o conector** e escreva o **Endereço da casa na internet** (como `https://casa-exemplo.duckdns.org`). Pode ser o do WhatsApp ou outro.
2. Copie o **Endereço do conector**, que termina em `/mcp`.
3. Na IA, adicione um **conector personalizado**: um nome, o endereço e o login em **OAuth**, sem cliente. Algumas pedem um plano pago ou um modo de desenvolvedor.
4. Abre uma página com um **código**. No CorrerIA, o pedido aparece na Conversa. Confira o código e o endereço de quem pede (o do Claude é `claude.ai`), escolha **Ver e mudar** ou **Só ver** e toque em **Aprovar**. Se não foi você, **Recusar**.

### As IAs conectadas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conector.webp" width="260" alt="As IAs conectadas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ias-conectadas.webp" width="260" alt="Aprovar no celular"></p>

- Em **Ver e mudar**, a IA lê e faz o que você pedir. Em **Só ver**, só lê. Troque em **Conectados**; algumas IAs só percebem numa conversa nova.
- Só quem administra liga o conector e o túnel, aprova, recusa e escolhe. As mudanças ficam no nome de quem aprovou. Se essa pessoa sai do Home Assistant, a IA dela não entra mais.
- **Desconectar** tira na hora, e **Desconectar todas**, todas de uma vez.
- **Últimas mudanças** mostra o que elas mudaram. **Leu nos últimos 7 dias**, em cada uma, mostra os módulos que ela leu e quantas vezes, nunca o quê.
- Desligado, o endereço do conector some da internet.

**Aprovar no celular** (vem desligado), em **Mais › Configurações › Opções › IAs conectadas**: abrir uma porta ou mexer no alarme só sai por uma IA conectada com isso ligado. O pedido vira um aviso no celular, com **Sim** e **Não**. Sem resposta em 5 minutos, nada acontece.

- **Quem aprova** (quem administra escolhe): todas as pessoas ou **Quem conectou a IA**. Vale a primeira resposta. O celular precisa do login da própria pessoa.
- Cada IA tem um pedido por vez e até 6 avisos por hora. Depois de um Não, fica 5 minutos sem mandar outro.
- No iPhone, segure o aviso para ver os botões. Depois de ligar, comece uma conversa nova na IA.

**Avisar acesso estranho** (desligado de início): se a conexão do Claude for usada fora dos [endereços da Anthropic](https://platform.claude.com/docs/en/api/ip-addresses), quem administra recebe um aviso, com **Desconectar**. O CorrerIA avisa, não bloqueia. A lista desses endereços vem de uma tabela, que ele busca todo dia, e a dos da Cloudflare, dela mesma, uma vez por semana. O mesmo lugar avisa uma vez por semana. O Claude Code, o Gemini e o ChatGPT não entram nessa conta. Vale para quem chega direto na porta 443 ou pelo túnel da Cloudflare; com outro proxy na frente, o CorrerIA não sabe de onde veio e não avisa.

**Telas dentro do Claude** (desligado de início): peça «mostra a lista de compras», «mostra o meu dia» ou «mostra as contas dos próximos 15 dias», e aparece uma tela com o círculo para marcar ali mesmo. Em **Só ver**, sem o círculo. Se não aparecer, comece uma conversa nova ou conecte outra vez.

### Se a IA não consegue chegar

O cartão ajuda a achar o que falta:

- **O certificado é de outro endereço**: o domínio do app Duck DNS não é o do conector. Corrija e reinicie o CorrerIA.
- **As IAs só conectam na porta 443**: tire a porta do endereço e, no roteador, mande a 443 para a 8443.
- **O app Duck DNS está parado**, **sem domínio** ou **atualiza outro domínio**: arrume em **Configurações > Aplicativos > Duck DNS**.
- **O endereço leva a outro IP**: reinicie o Duck DNS e confira o domínio e o token.
- **Nenhuma conexão de fora**: no celular, sem o Wi-Fi, abra `https://seu-endereço/.well-known/oauth-authorization-server`. Quando chega, aparece um texto com "issuer". Se o IP do roteador for diferente do que os sites mostram, a operadora usa CGNAT: peça um IP público ou use o túnel. Se a 8443 abre e a 443 não, a operadora bloqueia a 443: use o túnel.
- **Chegou de fora, mas não abriu**: o https não fechou.

### Túnel da Cloudflare (sem abrir porta)

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tunel.webp" width="260" alt="O conector pelo túnel da Cloudflare"></p>

O Home Assistant sai para a internet pelo túnel, e a Cloudflare recebe as IAs na 443 dela. Precisa de um **domínio seu** na Cloudflare; o do Duck DNS não serve.

1. **Na Cloudflare**: crie a conta, ponha o seu domínio (como `casa-exemplo.com.br`) e troque os servidores DNS dele pelos dois que ela indicar. Ligue os **WebSockets**.
2. **No CorrerIA**, na aba MCP: escreva o endereço com um nome no seu domínio (como `https://correria.casa-exemplo.com.br`) e ligue **Pelo túnel da Cloudflare**. Aparece o que copiar para o próximo passo, com a porta 8444, que é só da rede de casa.
3. **No Home Assistant**: na Loja de aplicativos, adicione o repositório `https://github.com/homeassistant-apps/app-cloudflared` e instale o **Cloudflared**. Na **Configuração** dele, deixe **External Home Assistant Hostname** vazio e, em **Additional Hosts**, cole o que o CorrerIA mostrou. Inicie, abra o endereço que aparece no **Registro** e autorize o seu domínio.
4. **Confira**: o cartão mostra **Chegou uma conexão pelo túnel**.

O WhatsApp pode usar o mesmo endereço. Com o túnel funcionando, a porta do roteador pode ser fechada.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/plug.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Outros MCPs na Conversa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/outros-mcps.webp" width="260" alt="Os Outros MCPs"></p>

O contrário do conector: traz para a **Conversa**, o WhatsApp e o Telegram as ferramentas de outro serviço. Fica em **Configurações › MCP**, para quem administra, com a IA ligada.

1. Toque em **Novo MCP** e escreva o **Nome**. É por ele que você fala com a IA.
2. Cole o **Endereço** e, se o serviço pedir, o **Token**.
3. Em **Para que serve**, escreva o assunto em poucas palavras e toque em **Adicionar**.

**O do Home Assistant**: lá, adicione a integração **Model Context Protocol Server** e, no seu perfil, em **Segurança**, crie um **token de acesso de longa duração**. O endereço é `http://<o endereço do Home Assistant>:8123/api/mcp`.

- Ler é na hora. O que muda espera o **Sim**. **Fazer sem pedir o Sim** libera as ferramentas que você escolher. Abrir, destrancar, apagar, reiniciar e o alarme sempre esperam; se a IA leu algo de fora naquele pedido, tudo espera.
- De início, só quem administra usa. **Liberar para a casa toda** abre para os outros. As IAs conectadas e o assistente de voz não usam.
- Não funciona o MCP que só entra com uma conta, sem token, o que roda como um programa no computador, sem endereço, nem um token num endereço de fora sem `https`.

### MCP Brasil

Um extra, instalado à parte, para a **Conversa**, o WhatsApp e o Telegram responderem com dados públicos do Brasil. O CorrerIA funciona sem ele.

1. **No Home Assistant**, em **Configurações › Aplicativos › Loja de aplicativos**, instale o **MCP Brasil** e toque em **Iniciar**. **Sem o Home Assistant**, siga **O MCP Brasil**, em **Sem o Home Assistant**.
2. No CorrerIA, em **Mais › Configurações › MCP › Outros MCPs**, toque em **Ligar** na linha **MCP Brasil**. Ela aparece até um minuto depois de ele iniciar.

O que dá para perguntar:

| Assunto | Por exemplo |
|---|---|
| Endereço | «de onde é o CEP 01310-100?», «que escolas e postos há perto dele?», «de que cidades é o DDD 13?» |
| Dinheiro | «quanto está o dólar?», «qual é a Selic?», «quanto a poupança está rendendo?», «o que o mercado espera da inflação?» |
| Saúde | «onde tem UPA em Santos?», «qual é o telefone da Santa Casa?», «como está a dengue na minha cidade?» |
| Datas | «em que dia cai o Carnaval de 2027?», «quais são os feriados do ano que vem?» |
| Praia | «que horas a maré sobe amanhã em Santos?» |
| Empresas e bancos | «de quem é este CNPJ?», «qual é o banco 260?» |
| Notícias e leis | «quais são as últimas notícias?», «saiu algo do salário mínimo no Diário Oficial?» |
| Curiosidades | «quantas pessoas se chamam Ana?», «quantos habitantes tem Santos?», «há queimadas no meu estado?» |

- Ele só lê: a resposta vem sem o **Sim**. De início, só quem administra usa; no lápis da linha, **Liberar para a casa toda** abre para os outros.
- Os dados são públicos e vêm de fora: IBGE, Banco Central, Ministério da Saúde, INPE, Diário Oficial, Agência Brasil e outros. Podem ter erro ou atraso. Confira na fonte antes de decidir algo de saúde, de dinheiro ou de prazo.
- Para fora vai o que a consulta pede, como o CEP, o CNPJ, a cidade ou a data. O extra não vê os dados dos módulos.
- Numa emergência, ligue 192. A lista de hospitais não diz se o lugar está aberto agora.
- Ocupa uns 150 MB no disco e uns 130 MB de memória.
- Se ele parar, a linha dele diz que não deu para chegar no endereço. Não é um serviço do governo. De onde vem cada dado está no [manual do MCP Brasil](https://github.com/CorrerIA-Code/CorrerIA/blob/main/extras/mcp-brasil/DOCS.md).

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/user.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conta do Google

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/google.webp" width="260" alt="A Conta do Google"></p>

Em **Configurações › Integrações › Conta do Google** (desligada de início). Você entra uma vez e liga o que quiser: as listas em planilhas, os e-mails e, sem o Home Assistant, a agenda e as tarefas.

1. Ligue a chave do que você quer usar.
2. No [Modo pessoal](https://console.cloud.google.com/auth/overview/personal) do Google Cloud, escolha **App para computador**, aceite os termos e toque em **Continuar**. Aparecem o **ID do cliente** e a **chave secreta**. Não tem custo, só a sua conta entra, e o acesso não vence.
3. Cole os dois no cartão e toque em **Salvar**.
4. Ative no mesmo projeto o que você ligou: o [Google Planilhas](https://console.cloud.google.com/flows/enableapi?apiid=sheets.googleapis.com) e o [Google Drive](https://console.cloud.google.com/flows/enableapi?apiid=drive.googleapis.com), o [Gmail](https://console.cloud.google.com/flows/enableapi?apiid=gmail.googleapis.com), o [Google Agenda](https://console.cloud.google.com/flows/enableapi?apiid=calendar-json.googleapis.com) ou o [Google Tasks](https://console.cloud.google.com/flows/enableapi?apiid=tasks.googleapis.com).
5. Toque em **Entrar com o Google**, escolha a conta, marque todas as caixas e toque em **Continuar**.
6. No fim, a página não abre, e tudo bem: copie o endereço inteiro da barra (começa com `http://127.0.0.1`), cole em **Endereço copiado** e toque em **Concluir**.

- Já entrou para outra coisa? Faça só os passos 1, 4, 5 e 6, com a mesma conta. O cartão diz **Falta permitir o Gmail**, por exemplo.
- **Já tem um projeto no Google Cloud?** Crie nele, em [Credenciais](https://console.cloud.google.com/apis/credentials), um **ID do cliente OAuth** do tipo **App para computador**. Em [Público-alvo](https://console.cloud.google.com/auth/audience), deixe o app **Em produção**, para o login não vencer.
- **redirect_uri_mismatch**: o cliente é de outro tipo. Toque em **Apagar o ID do cliente** e crie outro.
- O login fica só no CorrerIA, fora do backup: num backup restaurado, as suas escolhas voltam, e você entra de novo. **Sair da conta** esquece o login; as planilhas continuam no seu Drive.

### As listas em planilhas

Cada lista que você escolher vira uma planilha no seu Google Drive, sempre a mesma, e o CorrerIA põe em dia sozinho. Ele só enxerga os arquivos que ele mesmo criou. Ligue **Listas em planilhas** e toque em cada uma:

| Lista | De onde vem | O que tem |
|---|---|---|
| **Lançamentos** | GerencIA | os lançamentos do ano, uma aba por mês; até março, também os três últimos meses do ano passado |
| **Investimentos** | GerencIA | cada investimento, com o valor de hoje, o rendimento e o vencimento |
| **Itens da casa** | InventarIA | os itens, com o cômodo, o valor, a garantia e com quem está; sem os consumíveis |
| **Lista de compras** | EconomIA | cada produto, com a loja mais barata e o preço de cada unidade na última busca |
| **Tarefas** | ResolvIA | as tarefas por fazer, com o prazo; sem as listas ocultas |
| **Agenda** | CronologIA | os próximos 30 dias; sem as rotinas da casa e sem os remédios |

O **Resumo do mês** (um por mês) e os **Blocos do MemorIA** que você escolher viram documentos do Google.

- **Quando atualizar**: **Todo dia**, **Toda semana**, **Só quando eu pedir** ou **Outro** (de 1 a 365 dias), no **Horário** escolhido. **Atualizar agora** faz na hora. Pela Conversa: «atualiza a planilha de tarefas».
- **O que você escreve** nas abas do CorrerIA se perde: elas são refeitas a cada vez. Para as suas contas, crie uma aba sua na mesma planilha. Dá para mudar o nome, a pasta e compartilhar. Se você apagar uma, ele cria outra e avisa.
- **O que nunca vai**: telefones, IMEI e números de série. No lugar aparece «•••».
- **Quando algo não dá certo**, a linha da lista diz o que houve, e a planilha fica como estava. Se o login vencer, uma linha na Conversa avisa.

### Os e-mails do governo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/emails-governo.webp" width="260" alt="Os E-mails do governo"></p>

**E-mails do governo** (desligada de início) traz os avisos que os órgãos mandam para o seu Gmail. Cada um vira uma mensagem na Conversa e um aviso no celular, com o resumo, o valor e o vencimento. Vale o que chegar depois de ligar. O CorrerIA só lê: no Gmail nada muda.

Chegam por e-mail o do pedágio eletrônico e os avisos de muitos órgãos. A multa e a Carteira de Trabalho avisam pelos aplicativos da CNH e da Carteira de Trabalho, e não aparecem aqui.

- **De quem**: **Todo endereço .gov.br** já vem marcado. Em **Outro**, escreva um endereço ou só o que vem depois do @.
- **Conferir a cada**: **15 min**, **30 min**, **1 hora**, **6 horas**, **1 dia** ou **Outro** (de 1 a 168 horas). **Conferir agora** faz na hora.
- **Quem recebe**: só quem está marcado. **Testar no meu celular** manda um exemplo.
- Embaixo de cada mensagem: **Pôr nas contas** (no GerencIA), **Pôr no calendário** (no CronologIA) e **Dispensar**. Nada vai antes do seu **Sim**, e nada é pago sozinho.

**Golpe por e-mail**: o CorrerIA só acredita em quem o Gmail conferiu. O que se diz do governo e não passa vira um alerta, no máximo um por dia de cada remetente. Nenhum link de e-mail aparece: para pagar, abra o site ou o aplicativo do órgão. Confira pelo domínio, ao lado do nome.

**O que vai para a IA**: o texto do e-mail, sem o CPF e os números compridos. Uma ordem escrita no e-mail não faz nada. Se a IA não responde em três tentativas, chega só o assunto. Ficam guardados por 30 dias quem mandou, o assunto, o dia e o resumo; o texto, nunca. Com a IA desligada, aparecem só o assunto, quem mandou e o dia.

### Compromissos por e-mail

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/compromissos-email.webp" width="260" alt="Os Compromissos por e-mail"></p>

Na **Conta do Google**, no quadro dos e-mails (desligada de início): lê os e-mails da companhia aérea, da clínica ou da loja de ingressos, de quem você escrever. O celular pergunta «Pôr na agenda?», com o dia, a hora e o local.

- **Sim** cria no CronologIA; **Não** dispensa. O botão vale uma vez, por até 7 dias e nunca depois da hora. A pergunta fica também na conversa **Compromissos por e-mail**.
- O dia, a hora e o local só valem se estão escritos no e-mail. Sem o dia, nada é perguntado; sem a hora, fica no dia todo. Se há outro dia, como o da volta, a pergunta avisa.
- O local vai junto com o **Local e observações** ligado no CronologIA, em **Mais › Configurações › Opções › Adicionar**.
- Precisa da IA e do CronologIA ligados. O **Conferir a cada** e o **Quem recebe** são os do quadro.

### Encomendas por e-mail

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/encomendas.webp" width="260" alt="As Encomendas"></p>

Na **Conta do Google**, no quadro dos e-mails (desligada de início): lê os e-mails das lojas e das transportadoras que você escolher.

- **Procurar lojas no meu e-mail** olha só o cabeçalho dos e-mails mais novos; **Procurar mais** vai aos de antes. A loja escolhida é lida desde 15 dias antes.
- **Avisar o que chega hoje**: às 08:00 de início, ou **Não avisar**.
- **Mais › Encomendas** mostra **Chega hoje**, **Atrasadas**, **A caminho** e **Chegaram**. A lista é de todos: para um presente, toque no X. **Chegou** oferece guardar no InventarIA. Quando a loja diz que entregou, vai sozinha depois de 3 dias.
- **Com e sem a IA**: o CorrerIA reconhece as frases que as lojas usam, como «saiu para entrega». Elas vêm da tabela **Frases dos e-mails de encomenda** e mudam sem atualizar o módulo. Com a IA ligada, ela diz também o que é o produto e lê os e-mails em que nenhuma frase conhecida aparece, até 10 por dia. Sem a IA, a encomenda aparece sem o nome.
- Se os últimos 5 e-mails de uma loja não falaram de encomenda e a IA está desligada, o cartão avisa. Acompanhe pelo código de rastreio.
- Pelas IAs: «o que chega hoje?». Cada encomenda fica 30 dias depois de chegar.
- Para ver por onde a encomenda anda, com ou sem os e-mails, use o [Rastreio de encomendas](#rastreio-de-encomendas).

### A nota de um item, para o InventarIA

A chave fica no InventarIA. O CorrerIA só procura quando a pessoa toca em **Procurar no e-mail**, e só para quem está em **Quem recebe**. Vão os e-mails que o Gmail conferiu; do escolhido, o texto sem links e os arquivos em PDF e XML.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/notebook.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Gemini Notebook

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/notebook.webp" width="260" alt="O Gemini Notebook"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/notebook-ligado.webp" width="260" alt="O Gemini Notebook conectado"></p>

Em **Configurações › Integrações › Gemini Notebook** (desligado de início), o CorrerIA manda para um notebook seu do [Gemini Notebook](https://notebook.google.com). A API do Google só deixa **mandar**: cada envio é uma fonte nova, e nada se troca nem se apaga por ela. O que vai fica nos servidores do Google.

Precisa de uma conta pessoal do Google; as de empresa ou escola não usam essa API.

1. Abra o [notebook.google.com](https://notebook.google.com) uma vez com a conta.
2. Faça os passos 2, 3, 5 e 6 da **Conta do Google**, no cartão do Gemini Notebook, e ative a [API do Gemini Notebook](https://console.cloud.google.com/flows/enableapi?apiid=notebook.googleapis.com) no mesmo projeto.
3. Escolha o notebook ou toque em **Criar notebook**.

**O que vai**, cada um com a sua chave:

- **Resumo do mês**: no dia 1, às 6 h, uma fonte com o mês que passou. Quantas fontes cabem depende do seu plano no Google.
- **Guardar pela Conversa**: «guarda isso no notebook». Com o **Usar IA** desligado, a chave chama **Guardar por uma IA conectada**, e só aparece com o conector MCP ligado.
- **O que os módulos mandam**: um bloco do MemorIA ou um anexo, em até um minuto.

O mesmo texto com o mesmo título nunca vai duas vezes. Com o notebook cheio, o cartão diz para apagar fontes ou **Criar notebook novo**, e o que falta espera. Nunca vão o IMEI, o número de série nem um telefone. O login fica fora do backup.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/package.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Rastreio de encomendas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/rastreio.webp" width="260" alt="O Rastreio de encomendas"></p>

Mostra onde está cada compra, pelo código de rastreio dos Correios e de outras transportadoras. A janela **Acompanhar encomenda** diz quais. Não precisa ler e-mails nem ter conta do Google. As consultas são do [PacoteVício](https://pacotevicio.dev), com uma chave sua. O site dele diz quantas consultas o plano grátis dá, e o cartão mostra quantas você já usou no mês.

Para ligar (só quem administra põe a chave):

1. Abra **Mais › Configurações › Integrações › Rastreio de encomendas** e ligue **Acompanhar pelo código**.
2. No site do [PacoteVício](https://pacotevicio.dev), crie a conta, confirme o telefone e escolha o plano. O site mostra qual é grátis.
3. Em **Chaves de API**, crie uma chave e copie.
4. Cole no cartão e toque em **Salvar e testar**. O teste não gasta consulta.

Para acompanhar uma encomenda, abra **Mais › Encomendas**, toque em **Acompanhar encomenda** e cole o código. O nome é opcional: «Tênis da Ana». Pela Conversa: «acompanha a encomenda AA123456785BR, é o tênis da Ana».

- Cada encomenda mostra a situação, a transportadora e a última movimentação. **Histórico** abre todas, com o **Atualizar agora**.
- **Chegou** marca e oferece guardar no InventarIA. O **X** tira da lista, com o **Desfazer**. A que a transportadora entregou vai para **Chegaram** sozinha depois de 3 dias.
- O CorrerIA pergunta sozinho umas 4 vezes por dia, fora do **Não avisar entre** (**Configurações › Opções › Avisos**), e de hora em hora quando a encomenda sai para entrega. Com muitas encomendas, pergunta menos vezes, para as consultas durarem o mês.
- Perto do fim das consultas, ele para e guarda as últimas para o **Atualizar agora**. A tela diz até quando.
- Depois de 30 dias sem notícia, ele para de perguntar por aquela encomenda. Com muitas encomendas, ele pergunta menos vezes por dia por cada uma, para as consultas do mês durarem. O cartão mostra quantas já foram.
- **CPF**: algumas transportadoras só respondem com o CPF de quem recebe. O cartão diz quais. Escreva em **CPF de quem recebe**: ele só vai na consulta das encomendas dessas transportadoras.
- **Avisar no celular**: saiu para entrega, esperando você retirar, tem imposto a pagar, a entrega não deu certo e chegou. Um aviso para cada mudança, nunca de madrugada. O **Quem recebe** é o mesmo das [Encomendas por e-mail](#encomendas-por-e-mail).
- Com as **Encomendas por e-mail** ligadas, a compra que traz um código dos Correios no e-mail passa a ser acompanhada sozinha, e as duas aparecem como uma só.
- **Rastreio fornecido por PacoteVicio.dev** aparece no histórico e embaixo da lista: é o que o plano grátis pede.
- **Falta o CPF**, **Sem notícia da transportadora** ou outro problema: a frase em vermelho diz o que fazer.
- A chave e o CPF ficam só no CorrerIA, fora do Exportar e do backup. Num backup restaurado, a lista volta, e você cola a chave de novo. **Apagar a chave** apaga também o CPF.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/eye.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Páginas vigiadas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/watched-pages.webp" width="260" alt="As Páginas vigiadas"></p>

O CorrerIA confere uma página da internet e avisa no celular quando ela muda: o preço de um produto, um edital, a volta de um item ao estoque. Não precisa de chave nem de IA.

Para ligar, abra **Mais › Configurações › Integrações › Vigiar páginas**, ligue **Avisar quando uma página mudar** e escolha **Quem recebe**. O **Testar no meu celular** mostra como o aviso chega.

Para pôr uma página:

1. Abra **Mais › Páginas vigiadas** e toque em **Vigiar página**.
2. Cole o link. O **Nome** é opcional: sem ele, vale o título da página.
3. Em **O que olhar**, escreva o que interessa. Vazio, vale todo o texto.
4. Escolha **Uma vez por dia** ou **De 6 em 6 horas** e toque em **Adicionar**. O CorrerIA abre a página na hora e diz o que achou.

Pela Conversa, mande o link: «avisa quando o preço disto mudar», «me avisa quando abrirem as inscrições», «para de vigiar a cafeteira». A Conversa só aceita um link que você mandou ou que apareceu numa resposta. No WhatsApp, a IA não abre páginas.

| O que olhar | Quando avisa |
|---|---|
| «o preço» | o preço do produto mudou, apareceu ou saiu. A parcela, o preço riscado e o dos outros produtos não contam |
| «o preço do plano anual» | mudou o preço que está junto dessas palavras |
| «o estoque» | esgotou ou voltou |
| «inscrições abertas», «gabarito» | mudou, apareceu ou saiu o trecho que tem essas palavras |
| vazio | mudou qualquer texto do meio da página |

- **O que não é mudança**: a data, a hora, o contador de visitas, o menu, o rodapé, o anúncio e o que o site troca a cada visita. Se é uma data que interessa, escreva em **O que olhar**: «inscrições», «prova».
- **O aviso** traz o nome, o que mudou e o link. É no máximo um por dia para cada página, e nunca de madrugada. A mudança que veio depois do aviso fica na lista e avisa no dia seguinte.
- **O que mudou**, em cada página, guarda as últimas 10 mudanças, com o de antes e o de agora. **Conferir agora** confere na hora. A lixeira tira da lista, com o **Desfazer**.
- **A IA** só escreve em uma frase o que mudou, quando **O que olhar** está vazio ou tem outras palavras. Com ela desligada, o aviso mostra o trecho novo.
- **O site que só aparece num navegador** precisa do [Leitor de página](#leitor-de-página). Cada leitura dessas conta no limite por dia dele.
- **O site que não deixa**: o CorrerIA respeita o `robots.txt`, não passa por verificação de robô e não entra em conta. A página que recusa diz isso na lista, e depois de 3 dias ele para de tentar. A que não abre, depois de 15. **Conferir agora** tenta outra vez.
- **Uma IA conectada**, como o Claude, também pode pedir. A página entra em **Para conferir**, sem ser aberta. Veja se o link é o que você quer e toque em **Vigiar**.
- Da página fica guardado só o que serve para comparar. A lista vai no Exportar e no backup, e sai no **Começar do zero**.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/newspaper.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Assuntos acompanhados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/followed-topics.webp" width="260" alt="Os Assuntos acompanhados"></p>

Escolha um assunto de que você gosta, como os mods de um jogo, um autor ou os concursos da sua cidade. De tempos em tempos, a IA pesquisa na internet e o CorrerIA conta só o que saiu de novo.

Para ligar, abra **Mais › Configurações › Integrações › Acompanhar assuntos** e ligue **Avisar o que saiu de novo**. Precisa da IA ligada e de quem pesquise na internet: o [Tavily](#tavily), o Claude, o Gemini, o ChatGPT ou uma IA do Home Assistant com a busca na web. É a mesma escolha da Conversa, em **Para pesquisar na internet**.

Para pôr um assunto:

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/follow-topic.webp" width="260" alt="A janela Acompanhar assunto"></p>

1. Abra **Mais › Assuntos acompanhados** e toque em **Acompanhar assunto**.
2. Em **Assunto**, escreva como você diria: «mods novos de Half-Life 2».
3. Em **O que interessa**, diga o que quer e o que não quer: «só os que já dá para baixar», «no máximo 3». Vazio, vale tudo do assunto.
4. Em **Sites de preferência**, ponha os sites de que você gosta, um por vez.
5. Escolha **De quanto em quanto tempo**, o **Dia da semana**, se quiser um, e o **Horário**.
6. Escolha **Quem recebe** e, com o Telegram ligado, **Onde chega**: no celular, no Telegram ou nos dois.
7. Toque em **Adicionar**. A primeira busca começa na hora e olha um intervalo inteiro para trás: com «A cada 15 dias», os últimos 15 dias.

Pela Conversa, peça: «a cada 15 dias, me conta os mods novos de Half-Life 2», «dá preferência ao moddb e ao nexus», «o que saiu de novo nos assuntos?», «para de acompanhar os mods».

### O que chega

- **Cada novidade** tem o nome, uma frase que diz por que é legal e o link. O título diz quantas são e desde quando.
- **No celular**, o aviso traz as três primeiras, e o toque abre a tela com todas. **No Telegram**, chegam todas, uma por mensagem.
- **Sem novidade, nenhum aviso.** A tela diz quando foi a última busca e quando é a próxima.
- **Gostei** e **Não me interessa** ficam em cada novidade, na tela e no Telegram. No celular, aparecem quando o aviso tem uma novidade só. A próxima busca leva em conta as últimas respostas.
- **Não há limite de novidades.** Quem quer menos escreve em **O que interessa**.

### Os sites de preferência

- Escreva o nome ou o endereço. Com só o nome, como «nexus», a IA procura o endereço e a janela mostra o que achou: confira e troque, se for outro.
- São duas buscas de cada vez: uma nesses sites e outra no resto da internet. As novidades deles vêm primeiro na lista, na ordem em que você pôs.
- Para ficar só neles, escreva «só nesses sites» em **O que interessa**. Aí é uma busca só.
- Se nada vem de um site em três buscas seguidas, a tela avisa: o endereço pode estar errado.

### Bom saber

- **Só entra o que tem fonte**: a novidade precisa ter um link que a busca achou. O CorrerIA não abre o link, e tira da lista o que já contou antes. Pela IA do Home Assistant, os links são os que ela diz que achou: o CorrerIA não tem como conferir.
- **Quanto gasta**: cada busca gasta um pouco da chave de quem pesquisa. O Claude e o ChatGPT fazem até 3 pesquisas dentro de cada uma. Ela conta em **Pesquisas por dia**, o limite do cartão **Chaves para os módulos**. O custo aparece no **Uso da IA**, com o nome Assuntos acompanhados. Se o limite do dia acaba, a busca fica para o dia seguinte.
- **O Tavily** traz as primeiras páginas que acha, e a IA que conversa escreve as frases. Se ele chega ao máximo de páginas de uma busca, a tela diz que pode ter mais.
- **A busca que não deu certo** tenta de novo depois de 6 horas. Depois de 3 dias, a tela diz o motivo e o CorrerIA tenta uma vez por dia.
- **Com a casa desligada na hora marcada**, o CorrerIA busca quando voltar, uma vez só.
- **Buscar agora** busca na hora. **Pausar** para as buscas e guarda tudo. A lixeira apaga, com o **Desfazer**.
- **Uma IA conectada**, como o Claude, também pode pedir. O assunto entra em **Para conferir**, e nada é pesquisado até você tocar em **Acompanhar**.
- O aviso não chega pelo WhatsApp: a Meta só aceita mensagem por um tempo curto depois da sua última.
- A lista e as novidades vão no Exportar e no backup, e saem no **Começar do zero**. Desligar esconde tudo e não apaga nada.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/sun.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Resumo do dia e da semana

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/resumo.webp" width="260" alt="O cartão Resumo"></p>

Em **Mais › Configurações › Opções › Resumo**, duas chaves, desligadas de início:

- **Resumo do dia**: no **Horário** escolhido (07:30 de início), um aviso curto no celular de **Quem recebe**: os compromissos e os remédios de hoje, as tarefas, as contas de hoje e dos próximos 3 dias, o tempo, os consumíveis que acabam na semana e os gastos fora do padrão. O que não tem nada fica de fora.
- **Resumo da semana**: aos domingos, no mesmo horário: os gastos do mês contra o anterior, os próximos 7 dias, as tarefas atrasadas e paradas, o placar e a energia.

O texto inteiro fica na Conversa de cada pessoa. É uma chamada à IA por dia (duas aos domingos), e ele só lê. Se a IA não responde na hora, o CorrerIA tenta de novo a cada 10 minutos, por até 2 horas. **Testar no meu celular** monta o de hoje na hora.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/bell.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Avisos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/avisos.webp" width="260" alt="O cartão Avisos"></p>

Em **Mais › Configurações › Opções › Avisos**. Cada um tem o **Quem recebe** e o **Testar no meu celular**. Os celulares são os ligados a cada pessoa no Home Assistant, em **Configurações > Pessoas**. Pela Conversa dá para ver e mudar as opções.

- **Módulo parado** (ligado de início): depois de 30 minutos sem resposta de um módulo, um aviso no sino do Home Assistant (no site, no aparelho de quem administra). Some sozinho quando o módulo volta.
- **Correção urgente** (desligado de início): quando sai a correção de uma falha grave da sua versão do Home Assistant, fora do **Não avisar entre**, para quem administra. Quando faz 3 dias que o CorrerIA não consegue ler a lista de falhas, o cartão e o quadro **Casa em dia** dizem desde quando.
- **Modelo novo de IA** (desligado de início; com a chave de uma das IAs): os modelos novos que a lista oferece e, 30 dias antes, o escolhido que vai sair do ar.

### Não avisar entre

No cartão **Avisos**, diga as horas em que a casa dorme. O aviso de encomenda, de página vigiada, de assunto acompanhado e de correção urgente espera esse horário acabar. No CronologIA, vale para os avisos do INMET que podem esperar. O urgente passa sempre: o remédio, a tempestade que está chegando e o que você marcou com hora. As caixas de som têm o horário delas.

### Avisar a bateria com

No fim do cartão **Avisos**, escolha a partir de quanto a bateria é fraca. Uma fechadura que para cedo pede um número maior; um sensor que dura meses com pouco, um menor. Vale para o quadro **Baterias fracas**, o **Despertador de amanhã**, o **Chegou em casa**, as rondas, a Conversa e as **Pilhas fracas** do InventarIA.

### Saiu e esqueceu ligado

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/saiu.webp" width="260" alt="Saiu e esqueceu ligado"></p>

Desligado de início. Cinco minutos depois que o último sai de casa, um aviso com o que ficou ligado ou aberto. Ele só avisa: nada apaga sozinho.

- **Apagar luzes**, no aviso, apaga as luzes listadas. Vale por 12 horas, uma vez. Se alguém já voltou, não apaga.
- **O que conta**: Luzes, Ar e ventilador, Portas e janelas, TV e som, e **Chuva com janela aberta**, com a previsão das próximas 12 horas. Tomadas e interruptores não entram. Em **Ligado ou aberto agora**, desmarque o que pode ficar assim, como a luz do aquário.
- Quem sai e volta em menos de 5 minutos não recebe nada.
- Cada celular precisa da localização ligada. Enquanto uma pessoa está sem notícia, o aviso não sai. Uma visita ou uma criança sem celular não aparece: para o CorrerIA, a casa está vazia.

### Chegou em casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/chegou.webp" width="260" alt="Chegou em casa"></p>

Desligado de início. Avisa quando a pessoa chega e, na hora marcada, se ela ainda não chegou. Em **Nova chegada**:

- **Pessoa** e **Lugar**: a casa ou uma zona do Home Assistant, criada em **Configurações > Áreas, etiquetas e zonas**. No site sem ele, em **Administrar o site**, em **Lugares e tempo**.
- **Até que horas** e **Dias**: a chegada conta a partir de 4 horas antes, uma vez por dia. Uma hora de madrugada, antes das 04:00, conta como parte da noite escolhida.
- **Descansar nos feriados e nas férias** (com o CronologIA).
- O aviso do atraso diz onde a pessoa está, há quanto tempo o celular está sem notícia e a bateria. Celular sem bateria parece atraso.
- Quem é acompanhado recebe um aviso quando a chegada é criada ou muda, e a lista aparece para todos. Só quem administra cria e muda. A localização chega com alguns minutos de diferença.

### Despertador de amanhã

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/despertador.webp" width="260" alt="O Despertador de amanhã"></p>

Desligado de início; precisa do CronologIA. Na véspera (21:00 de início), compara o despertador do celular com o primeiro compromisso da manhã. O aviso sai se ele toca depois, menos de 30 minutos antes ou não existe: «Dentista às 07:30, e o despertador está para as 08:00.»

- **Quanto antes do compromisso**: 30 minutos, 1 hora, 1 hora e meia ou **Outro**, até 240 minutos.
- Contam os compromissos com hora, antes do meio-dia. Com a bateria fraca, fora da tomada, o aviso também diz.
- **No Android**, ligue o sensor do próximo alarme no app do Home Assistant, ou **Despertador** no aplicativo CorrerIA. Se outro alarme toca antes da meia-noite, o de amanhã não aparece. **No iPhone**, o aviso é só da bateria.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/mic.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Perguntar por voz

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/voz.webp" width="260" alt="Perguntar por voz"></p>

Em **Mais › Configurações › Integrações › Perguntar por voz** (desligado de início), a voz do Home Assistant responde com os dados dos módulos: «o que falta comprar?». Vale para a caixa de voz e para o Assist do celular. Só quem administra vê o cartão. Precisa do Home Assistant 2026.12 ou mais novo e de uma IA que responda por voz nele.

1. Ligue **Perguntar aos módulos por voz**.
2. No Home Assistant, em **Configurações > Dispositivos e serviços**, confirme o **CorrerIA**.
3. Na mesma tela, abra a IA que responde por voz e, no **Agente de conversação**, toque na engrenagem.
4. Em **Ferramentas de IA**, marque o **CorrerIA** e salve. O Gemini não aceita as ferramentas com a pesquisa do Google ligada: desligue antes.

- **O que pode por voz**: de início, **Só ver**. Em **Ver e mudar**, ela também põe na lista, cria tarefas e compromissos, marca como feito e acrescenta numa folha. O que apaga, as opções, as medidas e os documentos nunca vão pela voz.
- **De quais módulos**: a caixa responde também a uma visita. Por isso o GerencIA começa de fora. Com a **Visita em casa** ligada, ele sai até a meia-noite.
- **Leu nos últimos 7 dias** e **Mudou por voz** mostram o que foi usado. Desligar e ligar de novo pede outra confirmação lá.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/speaker.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Caixas de som

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/caixas.webp" width="260" alt="As Caixas de som"></p>

Em **Mais › Configurações › Integrações › Caixas de som › Falar nas caixas da casa** (desligado de início), a caixa do cômodo fala o recado. Precisa do Home Assistant.

- **Onde falar**: as caixas de som que há no Home Assistant. Os **Echo** vêm da integração [Alexa Devices](https://www.home-assistant.io/integrations/alexa_devices/). As de outras marcas precisam também de uma de [texto para fala](https://www.home-assistant.io/integrations/tts/) em português.
- **Outras que tocam som**: o que toca um arquivo, mas não diz que é uma caixa, e o grupo da Alexa, que fala em todas as caixas dele. Escolha uma e toque em **Testar**. A TV não entra.
- **Como a Alexa avisa**: só a voz, ou o sininho antes, com as comunicações ligadas no aparelho.
- **O que falar**: **Remédio atrasado** (o nome do remédio nunca é dito; uma dose atrasada há mais de 2 horas já não é falada), **Ronda concluída** e **Ronda atrasada**, uma vez por dia.
- **Horário de silêncio**: das 22:00 às 07:00 de início. **Testar na caixa** fala na hora.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/speaker.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Alexa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/alexa.webp" width="260" alt="A Alexa"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/alexa-ajustes.webp" width="260" alt="O cartão Alexa"></p>

As Alexas falam os seus recados e guardam as mesmas listas dos módulos, com o Home Assistant ou sem ele. Quem administra liga em **Configurações › Integrações › Alexa**:

1. Num computador, toque em **Entrar na Amazon** e entre na sua conta.
2. No fim, a página não abre: é assim mesmo. Copie o endereço dela, cole no CorrerIA e toque em **Ligar**. O endereço vale por 5 minutos.

A senha fica só no site da Amazon. **Sair da conta** tira a autorização e o CorrerIA dos aparelhos da sua conta.

- **Recado**: em **Mais › Alexa**, escolha as Alexas, escreva e toque em **Enviar**. **Sininho antes** precisa das **Comunicações** ligadas no aplicativo da Alexa. **Gravar** manda a sua voz, até o tempo que a Alexa toca; precisa do conector MCP ligado, porque a Amazon busca a gravação na internet. A gravação sai depois de 10 minutos.
- **Listas**: **Igualar a lista de compras**, com a do EconomIA, e **Igualar a lista de tarefas com** uma do ResolvIA. O que muda no módulo vai em 1 minuto; o que muda na Alexa chega em até 5. O item já comprado ou feito que sai de um lado fica no outro.
- **Alarmes**: **Novo alarme** pede a Alexa, a hora e os dias. Os lembretes e os timers se mudam na própria Alexa.
- **Na Conversa**: «avisa na cozinha que cheguei» sai na hora; «me acorda às 7h na Alexa do quarto» espera o **Sim**.

Este não é um caminho oficial da Amazon. Se ela mudar alguma coisa, a Alexa pode parar de responder aqui. Quando é só a versão do aplicativo da Amazon, o conserto chega sozinho: em **Mais › Configurações › Dados › Tabelas**, toque em **Atualizar agora**. No resto, só com uma versão nova do CorrerIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/smartphone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Mandar do celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/do-celular.webp" width="260" alt="Mandar do celular"></p>

Em **Mais › Configurações › Integrações › Mandar do celular** (desligado de início), o que você acha no celular vai para o módulo certo: o produto para a lista de compras, a receita para o MemorIA, o filme para o Quero ver. Não usa a IA.

1. No celular, na página ou no app onde você está, toque em **Compartilhar**.
2. Escolha **Home Assistant**. Sem o Home Assistant, com o aplicativo do Android, escolha **CorrerIA**.
3. No aviso **Onde guardar?**, toque no lugar. No iPhone, segure o aviso para ver os botões.

- **MemorIA** cria uma folha no bloco escolhido no cartão (**Do celular**, de início). Com a **Receita da internet** ligada lá, uma receita vira a folha pronta.
- **Para mudar o nome**, ou criar um compromisso ou uma tarefa, toque no próprio aviso. O **Desfazer** vale por um dia.
- **Mais › Do celular** mostra o que falta guardar. Cada pessoa vê só o seu. O que ninguém guardou sai depois de um tempo, que você escolhe em **Mais opções**, no mesmo cartão.
- Vão o link e o texto. Para uma foto ou um PDF, use o clipe da Conversa, o WhatsApp ou o Telegram.
- O login precisa ser de uma **Pessoa** do Home Assistant. No site sem ele, basta entrar no aplicativo.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/radio.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Rádio

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/radio.webp" width="260" alt="A tela Rádio"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/radio-card.webp" width="260" alt="O cartão Rádio"></p>

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/radio-tela.webp" width="620" alt="A Rádio na Tela cheia"></p>

As estações do mundo todo que tocam na internet, na própria tela ou nas caixas de som da casa. A lista é a do [Radio Browser](https://www.radio-browser.info), aberta e feita por voluntários: sem conta e sem chave.

1. Em **Mais › Configurações › Integrações › Rádio**, ligue **Usar a rádio**.
2. Abra **Mais › Rádio**. Em **Procurar**, escreva o nome, a cidade ou o gênero, como «jazz» ou «Curitiba». As do Brasil vêm primeiro.
3. Em **Onde tocar**, escolha **Nesta tela** ou uma caixa de som. Cada aparelho lembra a escolha.
4. Toque no botão de tocar da estação. O coração guarda nas **Favoritas**, que são da casa toda.

- **O volume e o parar** ficam em **Onde tocar**, com uma linha para cada lugar em que a rádio toca.
- **Nesta tela**, a rádio continua quando você muda de tela. No alto da Conversa, a linha «Tocando …» volta para ela.
- **As caixas de som** são as do Home Assistant que tocam um endereço, as mesmas do **Falar nas caixas da casa**, menos as Alexas. Sem o Home Assistant, a rádio toca só na tela.
- **Na Tela cheia**, o botão **Rádio** no alto do painel abre a rádio no lugar da Conversa. É um som de cada vez: a rádio cala o YouTube e o Spotify desta tela, e eles calam a rádio.
- **Pela IA**: «toca a rádio tal na cozinha», «procura uma rádio de samba», «abaixa a rádio para 20», «para a rádio». Vale na Conversa, no WhatsApp, no Telegram e no conector MCP. Com «na tela», toca na Tela cheia que estiver aberta.

### Se não tocar

| O que aparece | O que fazer |
|---|---|
| Essa rádio está fora do ar agora | A estação não respondeu. Escolha outra ou tente mais tarde. |
| O navegador não abre essa rádio nesta página | A estação transmite sem https, e você abriu o CorrerIA por um endereço com https. Toque numa caixa de som. |
| Recarregue a página para a rádio tocar aqui | A página estava aberta desde antes de você ligar a rádio. |
| Essa rádio não pode ser aberta | O endereço dela aponta para dentro de uma rede de casa. O CorrerIA só abre o que é da internet. |

O som vai direto da estação para o navegador ou para a caixa, sem passar pelo CorrerIA. A estação vê o endereço de internet da sua casa, como em qualquer site. O Radio Browser recebe o que você procura e qual estação você pôs para tocar, sem nada que diga quem é você.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/calendar-clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Programar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/programar.webp" width="260" alt="O Programar"></p>

Os pedidos de programação vão para o Claude Code, o Antigravity ou o Codex do seu computador, com a conta que já está neles. Só quem administra usa. O computador precisa estar ligado.

1. No computador dos projetos, instale o [Python](https://www.python.org/downloads/), versão 3.10 ou mais nova, e o git.
2. Abra o CorrerIA nele, vá em **Configurações › Integrações › Programar** e toque em **Baixar o ajudante**.
3. Dê dois cliques no arquivo baixado e escolha a pasta dos seus projetos. O arquivo vale uma vez, por 15 minutos.
4. Diga se o ajudante abre junto com o Windows.

O **Endereço do CorrerIA para o computador** já vem preenchido. É o ajudante que chama o CorrerIA: não há porta para abrir no computador. Cada programa precisa estar instalado e com a sua conta (`claude auth login`, `agy` ou `codex login`); a tela diz o que falta. O limite de cada um aparece no computador, em **Mais › Programar**. Se a tela disser que não conseguiu ler o limite, atualize o programa: os pedidos continuam funcionando.

**Pedir**: na **Conversa**, «no projeto Loja, corrige o total do carrinho» espera o seu **Sim**. Em **Mais › Programar**, escolha o projeto, quem faz e escreva. **Com mais limite** escolhe o programa com mais folga. Cada projeto faz um pedido por vez.

**O que espera o Sim**:

- No Claude Code: enviar ao GitHub, apagar, publicar, mexer no computador, falar com a internet, ler arquivos de chaves, mudar arquivos fora do projeto e usar outros serviços. A pergunta aparece no pedido e no celular. Sem resposta em 2 horas, vale o Não. Uma ação que o ajudante não conhece é recusada, sem perguntar, e aparece nos passos do pedido.
- No Antigravity e no Codex: eles não perguntam no meio e podem apagar arquivos do projeto. O envio ao GitHub fica fechado até o fim.
- Um programa do próprio projeto, como os testes, roda sem perguntar e pode fazer qualquer coisa no computador. **Ligue só projetos em que você confia.**

No fim, o CorrerIA pergunta se pode enviar ao GitHub. **Ver o que mudou** mostra os arquivos e as linhas. O pedido para sozinho depois de 3 horas.

O ajudante fica na pasta `.correria-ajudante` da sua conta. Para trocar as pastas ou desligar:

```
python %USERPROFILE%\.correria-ajudante\ajudante.py --pastas
python %USERPROFILE%\.correria-ajudante\ajudante.py --desligar
```

A lixeira ao lado do computador, no CorrerIA, tira a autorização dele. O código fica no computador: para o CorrerIA vão os passos, o texto final e as linhas que mudaram. Todos os pedidos ficam até você apagar: **Ver os anteriores** mostra os mais velhos, e **Ver os passos**, tudo o que o programa fez. O que parece senha vai trocado por ••••.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/clipboard-list.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Rondas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/rondas-ajustes.webp" width="260" alt="O cartão Rondas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/rondas.png" width="260" alt="Uma ronda"></p>

Uma ronda é um roteiro pronto que passa pelos módulos, **uma pergunta de cada vez**, na Conversa, no **WhatsApp** e no **Telegram**. Ligue em **Configurações › Opções**. Comece por **Roteiros**, no alto da Conversa. **Mais › Rondas** tem todas, para editar.

- Em cada assunto, o CorrerIA mostra o que já há no módulo e pergunta. Responda escrevendo ou falando; cada mudança espera o **Sim**. **Próxima** segue, **Voltar** repete a anterior, e o **X** sai. **Abrir no …** leva ao módulo, já no lugar.
- Uma foto ou um PDF no meio é da etapa: na dos itens, o InventarIA cadastra.
- Se o módulo reiniciar, a ronda continua de onde parou. A parada por mais de 12 horas sai sozinha.
- Cada ronda só mostra as etapas dos módulos ligados. Os cômodos vêm do InventarIA; sem ele, você escreve o nome. Se ele não responder na hora, valem os da última vez.
- A etapa dos consumíveis pede o **Usar consumíveis** ligado no InventarIA. Sem o **Usar cômodos** no ResolvIA, a etapa das tarefas procura o cômodo no nome delas.

**Pelo WhatsApp ou pelo Telegram**: mande **ronda** e responda com o número ou o nome, ou mande direto **ronda da casa cozinha**. Cada etapa chega com os botões **Próxima** e **Sair da ronda**; **voltar** volta uma. Parada por duas horas, ela acaba. As feitas, aqui e lá, ficam em **Últimas rondas**, em **Mais › Configurações › Opções › Rondas**.

### As rondas prontas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/escolher-ronda.webp" width="260" alt="A escolha da ronda"></p>

Cada uma lê o que há nos módulos e só pergunta o que dá para fazer: com nada para fazer, a pergunta não aparece.

A etapa de uma função opcional, como os **Reembolsos** ou o **Cardápio da semana**, só entra com ela ligada no módulo. Uma ronda que você mudou fica como está: não ganha nem perde etapas. As novas estão em **Adicionar etapa**.

**Por cômodo**

- **Ronda da casa**: as tarefas feitas e o que há de novo para arrumar (ResolvIA); a rotina que falta, muda ou sai e a manutenção (CronologIA); os itens novos, descartados, transferidos e sem foto e os consumíveis (InventarIA); o que falta do mercado, da farmácia e do pet shop (EconomIA); o que está ligado ou aberto. No fim, escolha o próximo cômodo: os em dia ficam verdes, com os dias desde a última ronda.

**Do dia e da semana**

- **Ronda do dia**, de manhã: os avisos de perigo do CronologIA, o tempo e a qualidade do ar, a temperatura dos cômodos, a agenda e os remédios de hoje, as tarefas, por onde começar, o que não vai acontecer hoje, o que sai no OdisseIA e o que não responde na casa.
- **Ronda da noite**, antes de dormir: o que ficou ligado ou aberto, as luzes, as portas e as fechaduras, os remédios que faltam, as horas trabalhadas (com o Salário por hora do GerencIA), o que ficou sem marcar e os compromissos de amanhã.
- **Ronda da semana**: as tarefas de hoje, dos próximos 7 dias e as que estão na lista há mais de 30, quem faz o quê, com a opção de dividir as tarefas, os serviços externos, a agenda, os aniversários, as manutenções, os remédios, o placar e o prêmio, os consumíveis que acabam na semana, os dias sem comida no cardápio e as contas atrasadas.

**Do mês**

- **Ronda do mês**: os gastos, as contas, os recebimentos, os fixos, o saldo, o que espera a conferência no GerencIA, quem deve a quem nos gastos divididos, o dinheiro para as contas do ano, os compromissos, as rotinas, as vacinas, os quilômetros dos carros, os documentos que vencem, as tarefas atrasadas e as paradas há mais de três meses, para apagar de uma vez, os itens que saíram, a reposição, os blocos parados e a Memória da IA.
- **Revisão do mês**, para o começo do mês: a saúde da casa, o que piorou, o caixa dos próximos 14 dias, a renda comprometida, o cartão, o que mais subiu, os gastos de cada categoria, com o **Limite por mês** do GerencIA, as tarefas e as rotinas esquecidas, os remédios com atraso, o diário parado e o que acaba em 14 dias. Para o lembrete, ponha 30 dias.
- **Ronda das finanças**: as faturas do e-mail, as compras do cartão e o extrato para conferir, as contas atrasadas, os lançamentos, os recebimentos e os reembolsos que faltam cair, as horas que faltam lançar, o saldo, a projeção, os benefícios, as milhas, as dicas de economia e as **assinaturas em uso**: cada uma com quantos títulos da lista do OdisseIA há nela.
- **Ronda do patrimônio**: os investimentos e os que vencem, as oportunidades, as milhas, os bens, os itens mais valiosos, sem valor e sem foto, as garantias vencendo, as novidades e os recursos dos equipamentos.

**Das compras**

- **Ronda de compras**, antes de sair: a lista, o que está na hora de repor, os ingredientes do cardápio, os consumíveis acabando, os amados, as ofertas, os cupons e a loja em que a lista sai mais em conta, com o carrinho simulado no site dela. Os odiados nunca entram.
- **Ronda da chegada das compras**: as encomendas a caminho, o que foi comprado e quanto vai durar, o que veio fora da lista, os consumíveis e os itens para cadastrar e o gasto para lançar no GerencIA.

**Outras**

- **Ronda do lazer** (OdisseIA): os episódios vistos, os livros em andamento, o que vai sair, o que se quer ver, jogar e ler, o que está em alta, as coleções, as continuações, as novidades dos **Assuntos acompanhados** e as assinaturas em uso.
- **Ronda das anotações** (MemorIA): os blocos, as últimas folhas, os horários, os lembretes de hoje e os blocos sem horário, sem categoria, parados há mais de 60 dias e arquivados.
- **Ronda dos aparelhos**: o que ficou ligado ou aberto, o que gasta energia agora e gastou ontem, as luzes, a temperatura e a umidade, as portas e as fechaduras, as baterias fracas e a pilha de cada uma, o que o Home Assistant não alcança, o aspirador, a correção urgente, as atualizações pendentes e o último backup.
- **Ronda da viagem**: o modo férias, os documentos que vencem, os voos, as contas do período, o câmbio, os remédios para levar, as compras, as encomendas que podem chegar com a casa vazia, o combustível e a casa. Com os **Remédios da viagem** ligados no CronologIA, ela diz quantos levar e quantos faltam em casa.

### Criar e mudar rondas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/lista-rondas.webp" width="260" alt="As rondas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/nova-ronda.webp" width="260" alt="A Nova ronda"></p>

Em **Mais › Rondas**, cada uma tem o **Editar**, e o **Adicionar** cria a **Nova ronda**:

- **Nome** e **Objetivo**: para que serve, numa frase.
- **Etapas**: arraste para mudar a ordem; a lixeira tira. A **Pergunta** você pode reescrever, terminando com «?»; `{onde}` vira o cômodo.
- **Quando perguntar** (numa ronda por cômodo): «Não perguntar no Quarto» ou «Só no Banheiro e na Cozinha». Embaixo aparece o que o módulo entendeu.
- **Adicionar etapa**: as etapas prontas de cada módulo e da casa, por tema. A de um módulo desligado fica inativa, e some a do recurso desligado no módulo, como os remédios ou a garantia.
- **Só no Adicionar etapa**, para quem quiser pôr na sua ronda:
  - **Anotar** (Medidas): o peso, a pressão e a temperatura, no CronologIA.
  - **Com quem está** (Emprestados): os itens emprestados e desde quando, para marcar o que voltou.
  - **Antecipar parcelas** (Financiamentos): quanto falta de cada um e quanto uma antecipação economiza.
  - **Itens do cômodo** (No lugar): a lista inteira de um cômodo por vez, para dizer o que não está lá. O que você responde vai para o **Conferir** do InventarIA. Numa ronda sem cômodo, o CorrerIA escolhe o que está há mais tempo sem conferir.
  - **Tarefas paradas** (ResolvIA), **O mês fecha** e **Benefícios dos cartões** (GerencIA).
- **Por cômodo**, em **Opções**.

**Voltar ao original** desfaz as mudanças numa ronda do CorrerIA. A que você criou tem a lixeira, **Apagar ronda**. Pela conversa também dá: «cria uma ronda da manhã com as tarefas de hoje», «tira a etapa da farmácia da ronda da casa». A IA mostra o que vai mudar e espera o **Sim**.

O **Modo avançado**, em **Mais › Configurações › Opções › Rondas** (desligado de início), deixa escrever **O que a IA lê** e criar **etapas livres**, com qualquer leitura dos módulos ligados. É onde a IA mais pode errar: uma instrução mal escrita faz ela ler a coisa errada ou inventar. Desligar não apaga o que foi escrito. Ele só existe aqui na tela.

### Lembrar da ronda

Cada ronda tem o **Lembrar desta ronda** (na da casa, **Lembrar de cada cômodo**), com o prazo: 15, 30 ou 45 dias, ou **Outro**, de 1 a 365. A da casa começa com 30 dias; as outras, sem. Os atrasados aparecem nos **Roteiros** e no sino do Home Assistant. Um cômodo que nunca teve ronda só conta depois da primeira.

- **Pular esta vez**, no dia em que vence, recomeça o prazo sem a ronda ser feita. Numa ronda por cômodo, o botão pula só o cômodo. O histórico e o relatório não mudam.
- **Avisar no celular**, em **Mais › Configurações › Opções › Rondas** (desligado de início): um aviso por dia, no **Horário**, para **Quem recebe**, só quando há algo atrasado. **Testar no meu celular** manda um exemplo.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/chart-column.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Gráficos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/graficos.webp" width="260" alt="Os Gráficos"></p>

Em **Mais › Gráficos**, o que vale agora. Sem a IA, é onde o CorrerIA abre. Os números são lidos quando a tela abre. Para atualizar, toque de novo no ícone dos **Gráficos** ou recarregue a página. Os Gráficos só mostram: para lançar, use o **Adicionar**.

- **Hoje nos módulos**: o que cada módulo diz que vale hoje, até 8 linhas de cada, com o atrasado em vermelho. Um aviso de perigo do INMET ou da Defesa Civil, ligado no CronologIA, vem primeiro. A vacina atrasada e o documento vencido, com as **Vacinas** e os **Documentos que vencem** ligados no CronologIA, dizem de quem são. Com a **Visita em casa**, somem.
- Os **Quadros** ligados. A chave de um quadro é a mesma dos dois lugares.
- **Saúde da casa**: uma nota de 0 a 100 e quantos números pedem atenção em cada módulo.
- **Carga por pessoa**: quem fez o quê, com as tarefas abertas e as atrasadas de cada um. Com 70% ou mais numa pessoa só, a frase diz que dá para dividir melhor.
- **O que piorou no mês**: o mês que fechou contra o anterior. Conta a piora de 5 pontos num percentual ou de 10% nos outros números.
- **Orçamento × realizado**: o mercado, a farmácia, o combustível e o total deste mês contra a média dos 3 meses fechados.
- **O que acontece em 14 dias**: as contas, os compromissos, os lembretes, as garantias, os consumíveis e o dia em que o caixa fica negativo.
- **Uso da IA**: o custo e os tokens do mês, com a previsão, por módulo e por IA.

O módulo que não respondeu, ou que ainda não manda os números, aparece pelo nome.

### O ano da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ano-da-casa.webp" width="260" alt="O ano da casa"></p>

Em **Mais › O ano da casa**, um cartão por módulo com o que foi feito no ano: o número, os 12 meses, quem fez mais e o destaque. Nos **Filtros**, escolha o **Ano** e ligue **Mostrar valores em dinheiro** (desligado de início). **Baixar PDF** leva a mesma página. Cada módulo conta com o histórico que tem: «Contado desde 10/03/2026.»

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/clipboard-list.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Relatório

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/relatorio.webp" width="260" alt="O Relatório"></p>

Em **Mais › Relatório**: as rondas feitas, por ronda, cômodo e pessoa, as atrasadas e os gráficos gerais. O **Filtros** tem o **Período**, a **Ronda** e o **Mostrar histórico** (desligado de início). O **Baixar PDF** sai igual à tela. O **Em dia** conta só o que tem prazo.

### Ordem dos cartões

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ordem.webp" width="260" alt="A Ordem dos cartões"></p>

No fim dos Gráficos e do Relatório, **Ordem dos cartões** abre a lista dos cartões daquela tela. Segure a alça e arraste para mudar a ordem; perto da borda, a janela rola sozinha. A chave **Mostrar** tira o cartão da tela: ele fica na lista, apagado, até você ligar de novo. **Voltar à ordem de sempre** volta só a ordem; os escondidos continuam escondidos.

- Um cartão sem nada para mostrar, ou de uma opção desligada, não aparece e guarda o lugar.
- Cada tela tem a sua ordem: mudar uma não muda a outra.
- Nos **Gráficos** e no **Relatório**, vale para todos, no celular e no computador. O **Resumo** e o PDF seguem a tela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/maximize.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Tela cheia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tela-cheia.webp" width="520" alt="A Tela cheia"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tela-cheia-ajustes.webp" width="260" alt="O cartão Tela cheia"></p>

Para a TV ou o tablet na parede: o painel do CronologIA à esquerda e a Conversa à direita. Ligue em **Configurações › Opções › Tela cheia**. O botão aparece no alto da Conversa, numa tela de 1100 pixels ou mais. Se não aparecer, abra o CronologIA uma vez.

- A Conversa abre pelo botão ou com **Ctrl+Espaço** e recolhe sozinha depois de 3 minutos sem uso (1, 3, 5, 10 ou **Outro**, até 120). O **Fixar** deixa aberta.
- **Anotações** abre a folha do MemorIA no mesmo lugar. **Pedir algo…** (com a IA ligada) manda um pedido curto sem abrir a Conversa. A resposta aparece ali, com o **Sim** e o **Não** quando é uma mudança, e some sozinha em 40 segundos.
- Com o **Usar IA** desligado, a Tela cheia fica só com o painel, sem o **Conversar**.
- **Sair da tela cheia** ou o **Esc** saem. Com o CronologIA parado, a tela avisa e volta sozinha.

**Visita em casa**: ligue em **Mais › Configurações › Opções › Tela cheia**. O botão **Visita** tira os quadros de dinheiro, saúde e contas, os remédios, as contas, as vacinas e os documentos da agenda, e recolhe a Conversa, em todas as telas, até a meia-noite ou outro toque. As vacinas e os documentos saem também do **Hoje nos módulos**. «Chegou visita» e «a visita foi embora» fazem o mesmo. A agenda, as rotinas, as tarefas e o relógio ficam. Para mudar o que sai, use **Esconder com visita**, em cada quadro. A Visita só esconde: quem abrir a Conversa ou outro módulo vê tudo.

### Quadros

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quadros.webp" width="260" alt="Os Quadros"></p>

Em **Mais › Quadros**, com **Usar os Quadros** ligado em **Configurações › Opções** (numa instalação nova, desligado): as listas que aparecem nos Gráficos e na Tela cheia. Cada uma tem a chave que mostra ou esconde.

O **Novo quadro** começa pelo **O que mostrar**: **Meus sensores** (quantos sensores do Home Assistant quiser; uma lista comprida passa em mais de uma página) ou um quadro pronto. O olho mostra a **Prévia**. Os prontos ficam em grupos:

- **Da casa**, pelo Home Assistant: Clima da casa, Luzes acesas, Portas e janelas, Baterias fracas (a partir de quanto, em **Configurações › Opções › Avisos › Avisar a bateria com**), Tocando agora, Ar-condicionado, Fechaduras e alarme, Sem resposta, Casa em dia, Quem está em casa, Movimento agora, Ligados agora, Energia agora, Energia por cômodo, Energia de hoje, Energia do mês, Energia solar, Água de hoje, Gás de hoje, Aspirador, Despertadores, Alertas da casa, Ar da casa, Internet, Celulares da casa, Plantas, Campainha, Sol de hoje e o Tempo.
- **Dos módulos**, com cada um ligado: Tarefas, Tarefas atrasadas, Pendências atrasadas, Por onde começar e Quem faz o quê (ResolvIA); Agenda de hoje, Compromissos de amanhã, Próximos 7 dias, Remédios de hoje, Manutenções, Aniversários, Feriados e pontes, Mais puladas e esquecidas, Próximo voo, Próximo jogo do time e o Placar (CronologIA); Anotações, Lembretes de hoje, Cardápio da semana e Diário e blocos parados (MemorIA); Contas, Contas de hoje e amanhã, Saldo e mês, Horas do mês, Gastos do mês, Gastos que subiram, Gastos fora do padrão, Orçamento × realizado, Faturas do cartão, Investimentos, Assinaturas, Câmbio, Milhas, Metas e Benefícios (GerencIA); Consumíveis e garantias, Garantias, Amados e odiados, À venda e InventarIA: por fazer (InventarIA); Compras, Compras da semana, Lista de compras, Promoções, Preço subiu ou caiu, Cupons e Combustível (EconomIA); Filmes, séries e jogos, Continuar assistindo, Episódios, Quero ver, Quero jogar, Quero ler, Novidades dos jogos e Jogos grátis e em promoção (OdisseIA).
- **Do CorrerIA**: Atenção agora (só o que está atrasado, de todos os módulos), Saúde da casa, O que piorou no mês, O que acaba em 14 dias, Limites das integrações, Rondas para fazer (com as Rondas ligadas), Encomendas, Assuntos acompanhados, Fotos e Foto da NASA do dia.

**Como mostrar**: **Próprio** (o desenho feito para ele), **Linhas** (em 1, 2 ou 3 colunas) ou **Cartões**. O Placar é **Confortável** ou **Compacto**. Um quadro sem nada para mostrar não aparece, nem o de uma função desligada no módulo.

**Na Tela cheia**, o painel tem nove blocos, três em cada coluna. Um toque no quadro escolhe o **Bloco**; o **Mapa da Tela cheia**, no alto, mostra o que está em cada um. Com mais de uma lista no bloco, ele troca de 5 segundos a 60 minutos. O **A seguir**, o **Depois**, as **Tarefas do dia**, o **Acontecendo agora** e a **Folha do MemorIA** também são listas. Pela Conversa: «põe a energia agora no bloco do meio».

**Energia**: o **Automático** usa os aparelhos da Energia do Home Assistant, sem somar o medidor da casa. Em **Escolher**, os sensores de potência que você quiser.

**Cardápio da semana**: a comida de cada um dos próximos 7 dias, com o cardápio ligado num bloco do MemorIA.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quadro-cardapio.webp" width="260" alt="O quadro Cardápio da semana"></p>

**Jogos grátis e em promoção**: os grátis, com a loja e até quando, e os que a casa quer com desconto, com o preço e a loja. Precisa do **Menor preço**, do **Grátis na Epic** ou dos **Jogos grátis** ligado no OdisseIA.

**Próximo jogo do time**: o adversário, o dia e o último placar, com o **Futebol** ligado no CronologIA.

**Assuntos acompanhados**: o que a última busca trouxe de novo em cada assunto. O que você marcou como **Não me interessa** não aparece.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quadro-jogos-gratis.webp" width="260" alt="O quadro Jogos grátis e em promoção"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quadro-proximo-jogo.webp" width="260" alt="O quadro Próximo jogo do time"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quadro-assuntos.webp" width="260" alt="O quadro Assuntos acompanhados"></p>

**Gastos do mês**: a categoria com **Limite por mês** no GerencIA mostra quanto dele já foi, como «R$ 900 de R$ 800». Ao passar, fica em vermelho.

**Ar da casa** e **Plantas**: toque no quadro para mudar a partir de quanto ele avisa: o CO₂, a poeira fina e a umidade da terra. Em branco, vale o número da tabela, que está em **Mais › Configurações › Dados › Tabelas**.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quadro-limites.webp" width="260" alt="A janela do quadro Ar da casa, com os números"></p>

### Casa em dia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/casa-em-dia.webp" width="260" alt="O quadro Casa em dia"></p>

- **Último backup**: há quantos dias foi o automático do Home Assistant e onde está. **Só em casa** fica em vermelho. Se a cópia não chegou a um lugar, a linha diz o motivo: pede para entrar de novo, não respondeu, está sem espaço ou desconectado. Quem administra vê os passos: adicionar o lugar, ligar em **Configurações > Sistema > Backups** e guardar o kit de emergência, que tem a chave da cópia. O CorrerIA não guarda essa chave.
- **Atualize hoje**: uma vez por dia, o CorrerIA lê as listas oficiais de alertas e de falhas do Home Assistant. Se a sua versão tem uma falha grave já corrigida, a linha fica em vermelho. Nada da casa sai no pedido. Uma falha pode levar semanas para entrar nas listas: continue atualizando.

### Fotos na Tela cheia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/fotos.webp" width="620" alt="O quadro Fotos na Tela cheia"></p>

O quadro **Fotos** passa as fotos de um álbum do Google Fotos ou de uma pasta da casa. Ele só aparece na Tela cheia: antes, ligue **Usar a Tela cheia** e **Quadro no painel** em **Mais › Configurações › Opções › Tela cheia**. No Novo quadro, escolha **Fotos**. Em **De onde vêm as fotos**, escolha **Google Fotos** ou **Pasta da casa**. Com o Google Fotos, em **Mais opções**, diga quanto espaço livre deixar no disco. **Trocar a cada** diz de quanto em quanto tempo.

**Google Fotos**:

1. No Google Fotos, abra o álbum, toque em **Compartilhar** e em **Criar link**.
2. Cole o link em **Link do álbum** e toque em **Salvar**.

- As fotos são copiadas para o servidor uma vez por dia. **Quantas fotos copiar** diz o máximo, ou **Todas**, e mostra o espaço que elas ocupam. Num álbum maior que o escolhido, ficam as mais novas e um sorteio das outras. Com menos de 1 GB livre no disco, a cópia para. Os vídeos ficam de fora. Apagar o quadro apaga as cópias. Elas não vão no backup.
- **Quem tem o link do álbum vê as fotos dele.** Para cortar, desligue o link no próprio álbum.
- Não é um caminho oficial do Google e pode parar. Quando muda só um código da página, o conserto chega sozinho, na tabela **Álbum do Google Fotos**, em **Mais › Configurações › Dados › Tabelas**. As fotos já copiadas continuam na Tela cheia, e a linha do quadro em **Mais › Quadros** avisa. O jeito de ler veio do projeto [Album Slideshow](https://github.com/eyalgal/album_slideshow), licença MIT.

**Pasta da casa**:

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quadro-fotos.webp" width="260" alt="O quadro Fotos com a Pasta da casa"></p>

1. Escolha **Pasta da casa**: o CorrerIA cria a pasta e diz quantas fotos há nela.
2. Ponha as fotos lá. No Home Assistant, a pasta é a `media/correria/fotos`. Sem o Home Assistant, a `dados/media/correria/fotos`, no computador do site. Elas podem ficar em pastas dentro dela.
3. Toque em **Verificar de novo** e em **Salvar**. Uma foto nova entra na Tela cheia em até 5 minutos.

- Valem JPEG, PNG e WebP. Todas as da pasta passam. Uma foto do iPhone em HEIC fica de fora: salve em JPEG. A janela diz quantas ficaram de fora.
- As fotos não são copiadas nem mudadas. A Tela cheia não recebe onde a foto foi tirada, nem o aparelho, nem o dia.
- Atalhos para fotos de outro lugar não valem: copie as fotos para a pasta.
- Ao trocar para a pasta, as fotos copiadas do Google Fotos continuam guardadas e voltam se você escolher **Google Fotos** de novo.

### Foto da NASA do dia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/nasa.webp" width="620" alt="A Foto da NASA do dia na Tela cheia"></p>

O quadro **Foto da NASA do dia** mostra a foto de astronomia que a [NASA escolhe a cada dia](https://science.nasa.gov/apod/), com o título e o nome de quem fez. É grátis e sem chave.

1. Com **Usar a Tela cheia** e **Quadro no painel** ligados, abra o **Novo quadro** e escolha **Foto da NASA do dia** e o lugar.
2. Abra a **Tela cheia**. Ela precisa do CronologIA atualizado.

- O título vem em inglês. Com uma IA ligada, o CorrerIA traduz o título e a explicação, uma vez por foto.
- No dia de vídeo, fica a última foto.
- O CorrerIA copia a foto uma vez por dia, depois das 3h, e a tela mostra a cópia. Sem o quadro, a cópia sai e nada é pedido.
- Pela Conversa: «põe a Foto da NASA do dia na Tela cheia», «o que é a foto da NASA de hoje?».

O botão **Rádio** no alto do painel abre as estações de rádio no lugar da Conversa (veja **Rádio**).

### YouTube na Tela cheia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/youtube-tela.webp" width="520" alt="O YouTube na Tela cheia"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/youtube.webp" width="260" alt="O cartão YouTube"></p>

Ligue em **Configurações › Opções › Tela cheia › YouTube**. O botão abre o YouTube no lugar da Conversa. Cole o link de um vídeo, um Shorts ou uma playlist, ou escolha um dos **Recentes**: os vídeos que você abriu ficam todos ali, e **Mostrar mais** traz os de antes. **Próxima** passa para o seguinte, **Ampliar** põe na tela toda, e **Fixar** deixa aberto. Pela IA: «põe receita de pão no YouTube».

Para procurar pelo nome, precisa de uma chave grátis, com um limite de buscas por dia:

1. No [Google Cloud](https://console.cloud.google.com/projectcreate), crie um projeto (pode ser o da Conta do Google).
2. Ative a [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) nele.
3. Em [Credenciais](https://console.cloud.google.com/apis/credentials), toque em **Criar credenciais > Chave de API** e, nas **Restrições de API**, escolha só a **YouTube Data API v3**.
4. Em **Configurações › Integrações › YouTube**, cole e toque em **Salvar e testar**.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/youtube-limite.webp" width="260" alt="O Limite de buscas por dia, no cartão YouTube"></p>

**O limite do dia** vem da tabela **Limites do Google**, que o CorrerIA busca todo dia. No fim dele, a busca para até o outro dia, e colar o link continua funcionando. O Google aumentou o da sua chave, ou você quer parar antes? Escreva o seu em **Limite de buscas por dia**. Dentro do Google, a trava é a própria cota: em [Cotas](https://console.cloud.google.com/iam-admin/quotas), dá para baixar a da YouTube Data API v3.

### Spotify na Tela cheia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/spotify.webp" width="520" alt="O Spotify na Tela cheia"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/spotify-ajustes.webp" width="260" alt="O cartão Spotify"></p>

Ligue em **Configurações › Opções › Tela cheia › Spotify** (desligado de início). O botão abre o Spotify no lugar da Conversa: a capa, a música, os botões, o volume, as playlists e a busca. Que tipo de conta pode tocar por aqui é regra do Spotify: quando ele recusa, o cartão mostra a resposta.

- **Onde tocar** manda a música para a TV, a caixa de som ou o celular com o Spotify aberto na mesma conta. Com **Nesta tela**, o som sai da própria Tela cheia.
- **Recolher** com a música tocando deixa a capa e os botões numa barra embaixo, e o painel continua à vista. **Parar e fechar** para a música desta tela.
- Abrir o YouTube pausa o Spotify, e abrir o Spotify fecha o vídeo.
- **Nesta tela** só aparece pelo endereço que começa com https. No aplicativo do Android, depende do celular ou do tablet: quando não dá, o cartão abre em **Onde tocar** e diz o motivo.
- A IA não vê nem controla a música: as regras do Spotify não deixam. O CorrerIA também não guarda o que você ouve.

A casa cria a chave dela no Spotify, uma vez só. Quem administra faz isto:

1. Em **Configurações › Integrações › Spotify**, toque em **Copiar**, no **Endereço de volta**.
2. Abra o [Spotify for Developers](https://developer.spotify.com/dashboard), entre com a sua conta e toque em **Create app**.
3. Em **App name** e **App description**, escreva «Música da casa». O nome não pode ter a palavra Spotify.
4. Em **Redirect URIs**, cole o endereço de volta e toque em **Add**.
5. Se a página perguntar o que você vai usar, marque **Web API** e **Web Playback SDK**.
6. Aceite os termos e toque em **Save**.
7. Copie o **Client ID**, cole no CorrerIA e toque em **Salvar**. O Client Secret não é preciso.

Depois, cada pessoa entra com a conta dela:

1. Para uma conta que não é a de quem criou a chave, abra **User Management** no site do Spotify e ponha o nome e o e-mail dela.
2. No CorrerIA, com o login da própria pessoa, toque em **Entrar com o Spotify** e aceite.
3. Ligue **Tocar na Tela cheia da casa** na conta que toca para todos. A primeira conta já vem ligada. Quem usa a Tela cheia vê as playlists dessa conta.

- **Endereço de volta**: o Spotify só aceita um endereço que começa com https. Se você abre o CorrerIA pelo endereço da rede de casa (como 192.168.0.10), entre uma vez pelo endereço https. Depois, qualquer tela da casa usa a conta.
- **Sem um endereço https**: use o endereço que o cartão mostra, com 127.0.0.1. No fim do login, a página não abre, e tudo bem: copie o endereço inteiro da barra, cole em **Endereço copiado** e toque em **Concluir**. Pelo endereço da rede, a música toca só em outro aparelho.
- **Invalid redirect URI**: o endereço em **Redirect URIs** tem de ser igual ao **Endereço de volta**, letra por letra.
- Quando o acesso vence, o cartão pede para entrar de novo.
- **Sair da conta** apaga o acesso na hora. **Apagar o Client ID** tira todos. Para tirar a permissão também no Spotify, abra a [página de aplicativos da conta](https://www.spotify.com/account/apps/).
- O Spotify deixa usar só em casa, sem cobrar e sem tocar em lugar aberto ao público.

### Chrome virtual

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/chrome-virtual.webp" width="620" alt="O Chrome virtual na Tela cheia"></p>

Um Chrome inteiro dentro do CorrerIA, mostrado no lugar do YouTube, com o login que fica. Só nos computadores Intel/AMD. Ligue em **Configurações › Opções › Tela cheia › Chrome virtual** (desligado de início).

- Ele fecha sozinho quando fica sem uso; o tempo está em **Mais opções**, embaixo da chave. A senha do Google você digita no próprio Chrome: o CorrerIA não vê. O login dele vai no backup do Home Assistant.
- O vídeo vem pela porta **52000** (UDP ou TCP), só na rede de casa. Não encaminhe essa porta no roteador nem mude o número dela.
- Nos computadores Intel/AMD, o CorrerIA baixa perto de **1 GB** e ocupa uns **3 GB**, mesmo com a opção desligada. Cada atualização traz o Chrome mais novo, uns **220 MB** a mais.
- Netflix, Prime Video e Disney+ não tocam nele. Com a placa da Intel, o **Log** diz **codificação: Intel**.
- Ele usa o [neko](https://github.com/m1k1o/neko) (Apache-2.0).

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/activity.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sensores no Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/sensores.webp" width="260" alt="O cartão Sensores no Home Assistant"></p>

Os sensores levam os números do CorrerIA para os painéis e as automações do Home Assistant. Em **Mais › Configurações › Integrações › Sensores no Home Assistant**, ligue **Criar sensores** (desligado de início; não depende da IA). A lista deles fica embaixo da chave. Desligar tira todos do Home Assistant.

Quando o Home Assistant reinicia, ele esquece os sensores: o CorrerIA confere a cada 5 minutos e manda todos de novo.

O CorrerIA cria só os do que está ligado:

- `sensor.correria_certificado` (com o WhatsApp ou o conector MCP): quantos dias faltam para o certificado de `/ssl` vencer, com `vence`, `dominio` e `arquivo`. Um certificado vencido derruba o WhatsApp e o conector.
- `sensor.correria_hoje_nos_apps` (com algum módulo ligado): quantos itens vencem hoje ou estão atrasados, com `atrasadas`, `por_app`, `itens` (até 20) e `sem_resposta`.
- `sensor.correria_saude_da_casa` (com algum módulo ligado): a nota de 0 a 100, com `frase`, `piores`, `por_app` e `sem_resposta`.
- `sensor.correria_rondas_atrasadas` (com as Rondas): quantas passaram do prazo, com `itens`.
- `sensor.correria_resumo_do_dia` (com o resumo do dia e a IA): quando saiu o último, com o `texto`.
- `binary_sensor.correria_whatsapp` (com o WhatsApp e a IA): ligado com a conta conferida na Meta, a cada 30 minutos, com `nome`, `respondendo`, `erro`, `conferido_em` e `ultima_mensagem`.

Exemplos de automação:

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.correria_certificado
    below: 15
  - trigger: state
    entity_id: binary_sensor.correria_whatsapp
    to: "off"
    for: "01:00:00"
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: CorrerIA
      message: >-
        {% if is_state('binary_sensor.correria_whatsapp', 'off') %}O WhatsApp desconectou: {{ state_attr('binary_sensor.correria_whatsapp', 'erro') }}
        {% else %}O certificado vence em {{ states('sensor.correria_certificado') }} dias.{% endif %}
```

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.correria_rondas_atrasadas
    above: 0
  - trigger: time
    at: "08:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.correria_hoje_nos_apps
    above: 0
actions:
  - action: notify.mobile_app_celular_da_ana
    data:
      title: Hoje nos módulos
      message: "{{ states('sensor.correria_hoje_nos_apps') }} para hoje, {{ state_attr('sensor.correria_hoje_nos_apps', 'atrasadas') }} atrasados."
```

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/database.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Dados

Tudo fica em **Mais › Configurações › Dados**. Exportar e criar backup são de todos. **Baixar banco de dados**, **Importar**, **Ver backups**, **Versões anteriores** e **Começar do zero** aparecem só para quem administra o Home Assistant.

### Exportar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/exportar.webp" width="260" alt="O cartão Exportar"></p>

Baixa um `.zip` com o que o CorrerIA guarda: as configurações, as suas chaves (as do WhatsApp, do Gemini, do Claude e do YouTube), as IAs conectadas, as conversas, as rondas (as feitas, as que você pulou e as que você criou), as páginas vigiadas, os assuntos acompanhados, as rádios favoritas e o Uso da IA. **Quem tem esse arquivo usa as suas contas: guarde como uma senha.**

Não vão a Memória da IA, que é de todos os módulos, nem a ronda que está no meio, nem o login do Gemini Notebook, da Conta do Google e da Conta do Outlook: entre de novo. Também não vão o token do Telegram e quem conversa por ele, nem a chave e o CPF do Rastreio de encomendas; a lista das encomendas vai.

**Baixar banco de dados**: uma cópia do banco de dados (SQLite), para consultar. O Importar não lê esse arquivo. Veja **O banco de dados**, abaixo.

### Backup na pasta share

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/backup.webp" width="260" alt="O cartão Backup"></p>

**Criar backup** grava o mesmo arquivo do Exportar em `share/correria/backups`, que você acessa pela rede, com o app Samba. **Ver backups** abre a lista deles, do mais novo ao mais antigo, cada um com **Restaurar**.

**Criar backup sozinho**, ligado de início, cria um por semana. O que você criou no botão também conta. Com pouco espaço livre no Home Assistant, ele espera, e a tela avisa; o **Criar backup** continua valendo.

Em **Mais opções**, você escolhe de quantos em quantos dias ele cria, quantos backups ficam e quanto espaço deixar livre. Cada backup ocupa espaço: o tamanho aparece no **Ver backups**. Com **Todos**, nenhum sai enquanto houver espaço.

Quem não preencheu nada não ganha backup sozinho.
Dá também para pedir na Conversa: «faz um backup do CorrerIA».

### Importar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/importar-dados.webp" width="260" alt="O cartão Importar"></p>

**Escolher arquivo** troca tudo o que há agora pelo arquivo escolhido.

### Versões anteriores

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/versoes.webp" width="260" alt="As Versões anteriores"></p>

O CorrerIA guarda sozinho uma cópia a cada 10 minutos de uso e outra antes de importar, restaurar ou começar do zero. Ficam as mais recentes das automáticas e das de antes: uma automática nunca tira a de antes de uma mudança. Quantas ficam, você escolhe em **Mais opções**. **Ver versões** abre a lista, cada uma com **Restaurar**.

**As IAs conectadas** não mudam ao restaurar ou importar: a que você desconectou não volta com um backup antigo. Só numa instalação nova, que nunca teve uma, vêm as do backup.

**Para voltar a uma versão antiga do CorrerIA**, toque antes em **Baixar ZIP**. Na versão antiga, use o **Importar** com esse arquivo.

### Se os dados não abrirem

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/dados-nao-abriram.webp" width="260" alt="O cartão Os dados não abriram, no CorrerIA"></p>

Se faltar luz no meio de uma gravação ou o cartão de memória der defeito, o arquivo dos dados pode estragar. O CorrerIA guarda uma cópia dele ao lado, que nunca apaga, e volta sozinho ao que há de mais novo que abre: uma versão anterior ou a cópia do dia.

Um cartão onde o CorrerIA começa diz **Os dados não abriram** e de quando é a cópia; o que mudou depois dela se perdeu. O cartão tem o **Ver versões** e o **Entendi**, que tira o aviso para todos. Se nada abre, o CorrerIA não grava nada por cima até você restaurar um backup, importar um arquivo ou começar do zero. Até lá, o Exportar e o Criar backup ficam desligados.

### O banco de dados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/banco.webp" width="260" alt="Onde ficam os dados"></p>

Em **Mais opções**, você escolhe por quanto tempo guardar o Uso da IA e, onde há gráficos com histórico, o histórico deles. Nos módulos que guardam fotos, também o tamanho das novas: a maior mostra a letra miúda de um contrato e ocupa mais espaço.

As conversas, as rondas e o Uso da IA ficam num banco SQLite, o `/data/correria.db`. Quando ele passa de 10 MB, a cópia de 10 em 10 minutos sai sem as conversas e as últimas mensagens, e voltar a ela deixa as duas como estão. O backup, o Exportar e a cópia de antes de apagar conversas levam tudo. As configurações ficam em `/data/config.json`. Tudo entra no backup do Home Assistant.

- **A cópia do dia**: uma vez por dia, o CorrerIA guarda uma cópia do banco ao lado (`/data/correria-copia.db`). Se o banco estragar, o que não abrir volta dela.
- **Baixar banco de dados**, em **Exportar**: uma cópia para abrir num programa como o DB Browser for SQLite, que é grátis. O Excel e o Power BI abrem com o driver ODBC do SQLite. Use as visões, que já têm as colunas com nome. Mudar esse arquivo não muda nada no CorrerIA.
  - As visões: `v_conversas`, `v_mensagens`, `v_mensagens_do_whatsapp`, `v_mensagens_do_telegram`, `v_registro`, `v_rondas`, `v_paginas`, `v_assuntos`, `v_novidades`, `v_encomendas`, `v_radios`, `v_uso_ia` e `v_custo_ia`. O arquivo leva as conversas de todos; as configurações e as chaves não vão.
- **Os arquivos de antes do banco**: em quem já usava o CorrerIA sem o banco de dados, a primeira abertura passa tudo para ele. Os arquivos de antes ficam em `/data/antes-do-sqlite`, e o CorrerIA nunca os apaga. Se algo não bater (falta de espaço, por exemplo), o CorrerIA continua com os arquivos de antes, avisa na aba **Dados** e tenta de novo quando reiniciar.

### Começar do zero

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/zero.webp" width="260" alt="O Começar do zero"></p>

**Apagar tudo**, depois de confirmar, apaga tudo, menos as configurações. Antes, uma cópia vai para **Versões anteriores**.

- **Saem** as conversas, as rondas (as feitas, as que você pulou e as que você criou), as páginas vigiadas, os assuntos acompanhados, as rádios favoritas e o Uso da IA. A Conta do Google sai, com as listas escolhidas; as planilhas continuam no seu Drive. Os E-mails do governo desligam. O Rastreio de encomendas desliga e perde a lista, a chave e o CPF. No site, as agendas e as listas do Google e do Outlook saem daqui e continuam lá.
- **Ficam** as configurações (o WhatsApp, os números, o Telegram, a aparência), as IAs conectadas e a Memória da IA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/users.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Quem abre este módulo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/quem-abre.webp" width="260" alt="Quem abre este módulo"></p>

Em **Mais › Configurações › Opções › Quem abre este módulo**, quem administra o Home Assistant escolhe quem abre o CorrerIA: **Todos da casa** ou **Só alguns**. A lista traz todos os logins do Home Assistant, também o do tablet da parede.

- Quem administra sempre abre.
- Quem não pode abrir vê só um aviso, sem nenhum dado. O CorrerIA confere isso em cada pedido, e uma tela que estava aberta fecha na hora.
- Sem ninguém liberado, o nome CorrerIA fica no menu só para quem administra. Quando você libera alguém, ele aparece no menu de todos, e quem não pode vê o aviso ao tocar.
- Quem você libera também usa as Configurações do CorrerIA. O que é só de quem administra continua assim: importar, voltar uma versão, começar do zero, o conector MCP e a voz.
- A escolha fica fora do backup, porque os logins são só daqui.

**Os outros módulos, por aqui**: cada módulo tem o seu **Quem abre este módulo**. Quem não abre o GerencIA, por exemplo, não vê as contas nos quadros, nos Gráficos, na Tela cheia, na Conversa nem no Procurar do CorrerIA. Para o tablet da parede mostrar as contas, libere o login dele no GerencIA.

No Telegram, vale a escolha do login da pessoa ligada. O WhatsApp, as IAs do conector MCP e a voz não passam por essa escolha: quem administra já libera cada um no lugar dele.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/keyboard.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Teclas, toques e janelas

### Atalhos no computador

Passe o mouse num botão: ele mostra a tecla dele.

- **F1**: põe o cursor no **Procurar** da janela aberta ou da tela.
- **/**: faz o mesmo na tela. Sem o campo ali, vai para o das conversas.
- **F2**: abre o **Adicionar** (nas Rondas, a Nova ronda; nos Quadros, o Novo quadro).
- **F3**: abre a Conversa. Com ela aberta, fecha.
- **F4**: toca no botão verde (o **Salvar**, o **Adicionar**) da janela aberta. Sem janela, no do cartão onde você está.
- **Ctrl+>** é o **Abrir tudo**, **Ctrl+<** é o **Fechar tudo**, e **F6** faz o que o botão diz.
- **Esc**: fecha a janela aberta.
- **Tab**: passa pelos campos e botões. Pula o **Abrir tudo**, o **Fechar tudo**, o X das janelas, a alça de arrastar, a lixeira de uma linha e a lista embaixo do **Procurar**.
- **Setas**: do **Procurar**, a seta para baixo vai ao primeiro da lista e passa por todos. Para cima, no primeiro, volta ao campo. Para o lado, anda entre os botões da linha. O **Enter** abre.
- **Alt com as setas para cima e para baixo**: muda a linha de lugar, onde há a alça de arrastar. Vale com o foco em qualquer coisa da linha.
- **Alt+Delete**: toca na lixeira da linha onde você está.

Cada tela já abre com o cursor no **Procurar**, e cada janela, no primeiro campo: é só digitar. O contorno do foco só aparece quando você anda pelo teclado.

**Aba nova pela barra lateral**: o botão do meio do mouse (ou Ctrl + clique) numa linha da barra lateral abre aquela tela numa aba nova do navegador, dentro do Home Assistant.

**Menu do lado**: o botão ao lado do nome do módulo recolhe o menu, e a tela ganha a largura. Ficam os ícones, com o número vermelho no canto; passe o mouse para ver o nome da tela. O mesmo botão abre de novo, e o aparelho lembra.
Recolhido, o **Nova conversa** continua à mão; as conversas voltam com o menu aberto.

### No celular

- O teclado só abre quando você toca num campo.
- Gravando a fala, o Voltar do celular só para de gravar. Com o menu do clipe aberto na Conversa, ele fecha só o menu.

### Procurar, Abrir tudo e Fechar tudo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/procurar-ajustes.webp" width="260" alt="O Procurar das Configurações"></p>

No alto de **Mais › Configurações**, o campo **Procurar** filtra os cartões de todas as abas enquanto você escreve. Acento e maiúscula não contam. O X limpa, e tudo volta. A **Memória da IA** tem o mesmo campo, com duas frases ou mais.

O campo está também nas **Rondas** e na escolha da ronda (pelo nome da ronda ou do cômodo), nas **Conversas** (também dentro das mensagens, com o trecho achado) e, no editor da ronda, nas **Etapas** e no **Adicionar etapa**.

**Abrir tudo** e **Fechar tudo**, à direita do Procurar das Configurações, abrem ou fecham os cartões de todas as abas de uma vez. O aparelho lembra, como no toque em cada um. Numa janela com dois campos que fecham ou mais, o botão fica logo abaixo do título, à direita.
Nas Rondas e no editor delas, ele fica ao lado da busca. Nos Quadros, fica ao lado do **Procurar** (com um quadro só, numa linha fina no alto) e fecha os blocos. Nos Gráficos e no **Editar perguntas**, fica no fim de uma linha fina.

### Caixas de seleção

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/lista-modelos.webp" width="260" alt="Uma caixa de seleção aberta, no CorrerIA"></p>

As caixas de seleção (como o **Modelo** ou **Para conversar**) abrem uma janela com as opções; a atual vem marcada. O Voltar do celular, o **X** ou tocar fora fecham sem mudar nada. No computador, dá para escolher com as setas e o Enter.

### Campo obrigatório

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/campo-obrigatorio.webp" width="260" alt="Um campo vazio com a borda vermelha, no CorrerIA"></p>

O que não pode ficar vazio tem a borda na cor do módulo: o nome de uma ronda e o de um quadro. Salvar com ele vazio deixa a borda vermelha até você escrever. No computador, o cursor vai para ele; no celular, o teclado não abre sozinho.

### Mudanças sem salvar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/mudancas.webp" width="260" alt="Salvar as mudanças?"></p>

Numa janela com **Salvar**, se você mudou algo e fecha pelo X, pelo Cancelar, pelo Esc, pelo Voltar ou tocando fora, o CorrerIA pergunta **Salvar as mudanças?**. **Descartar** fecha sem salvar e **Salvar** salva. Tocar fora da pergunta continua editando; o Voltar de novo fecha sem salvar.

Os botões de uma janela (o **Salvar**, o **Adicionar**, a lixeira) ficam presos no fim dela: numa janela comprida, não precisa rolar até eles.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/palette.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Aparência

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/aparencia.webp" width="260" alt="A aba Aparência"></p>

Em **Mais › Configurações › Aparência**:

- **Tema**: vale só para o aparelho. **Sistema**, o de início, segue o claro ou escuro do Home Assistant (fora dele, o do aparelho) e troca na hora. **Claro** e **Escuro** ficam fixos. O fundo e os cartões são os do tema do Home Assistant, os mesmos em todos os módulos.
- **Cor do módulo**: vale para todos, em todos os aparelhos. São 12 cores, as mesmas em todos os módulos: Vermelho, Coral, Laranja, Ouro, Verde, Menta, Turquesa, Azul, Índigo, Lilás, Rosa e Grafite.
- **Cor do dia**: ligada de início. A cor muda sozinha à meia-noite, também com o CorrerIA aberto, e é a mesma em todos os módulos (sem o Grafite). Tocar numa cor desliga a Cor do dia e fica com ela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/smartphone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Atalho no celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/atalho.webp" width="260" alt="O Atalho no celular"></p>

Para abrir o CorrerIA direto da tela inicial do celular Android, sem passar pelo menu do Home Assistant:

1. Em **Mais › Configurações › Opções › Atalho no celular**, toque em **Copiar**, junto do **Caminho** (algo como `/app/a1b2c3d4_correria`).
2. No app do Home Assistant, abra **Configurações > Aplicativo complementar > Gerenciar atalhos**.
3. Em **Atalho fixado**, escolha o tipo **Painel**, cole o caminho, dê um nome e adicione à tela inicial.

O ícone abre o CorrerIA na Conversa.
Sem o Home Assistant, o cartão não aparece: use o aplicativo CorrerIA do Android.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/info.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sobre

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/sobre.webp" width="260" alt="O Sobre"></p>

**Mais › Sobre**, a última linha do Mais, mostra:

- quem faz o CorrerIA: **CorrerIA Code**;
- as **Novidades da versão**: o que mudou nesta e, em **Versões anteriores**, nas cinco de antes;
- os outros módulos, cada um com uma linha e o link para o GitHub;
- **Relatar problema**: abre o formulário no GitHub, já com o módulo, a versão, o aparelho e como o CorrerIA está instalado. Você confere e conta o que houve;
- o **Meu GitHub**.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/globe.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sem o Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-entrar.webp" width="260" alt="A tela de entrar no site"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-modulos.webp" width="260" alt="A lista de módulos, no celular"></p>

O CorrerIA também funciona fora do Home Assistant, num computador seu ou num servidor alugado, e abre no navegador. No primeiro acesso, escolha onde ficam as pessoas, as listas e as agendas:

- **Neste site**: tudo é cadastrado aqui, e não precisa ter o Home Assistant. Se tiver, as luzes, as portas, os sensores e o medidor de luz dele podem ser ligados à parte.
- **Home Assistant**: as pessoas, as agendas, as listas, a localização e os avisos no celular seguem lá.

Nos dois:

- O CorrerIA fica em `/correria`, e cada módulo no endereço dele: `/correria/economia`, `/correria/resolvia` e assim por diante.
- No computador, a lista de módulos fica no pé da barra lateral. No celular, toque no nome do módulo, no alto da tela. Ela mostra só os módulos que a pessoa pode abrir.
- Cada pessoa entra com um nome e uma senha só do site.
- Sem o Home Assistant, as Configurações mostram só o que funciona no site. A IA vem do CorrerIA, com a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter; a fala, com a do Gemini ou a do ChatGPT.

### Do que você precisa

- Um computador que fique sempre ligado, com o Docker e o Git. Não pode ser o do Home Assistant OS, que não aceita outros programas.
- Um endereço na internet para o site, como `casa.exemplo.com`.
- Para usar o Home Assistant, ele tem que estar ao alcance desse computador. Na rede de casa, pelo número dele, como `http://192.168.1.10:8123`. De um servidor alugado, pelo endereço de fora.

### Instalar

1. No computador do site, baixe a pasta e crie o arquivo das escolhas:

   ```
   git clone --depth 1 https://github.com/CorrerIA-Code/CorrerIA
   cd CorrerIA/site
   cp .env.example .env
   ```

2. Abra o arquivo `.env` e preencha. Cada linha diz o que é.
3. Se os módulos já estão no Home Assistant, vá em Configurações > Sistema > Backups e faça um backup manual com os 8 módulos e a pasta share. Baixe o arquivo e ponha na pasta `site/backup`.
4. Nesse caso, pare também os módulos no Home Assistant e desligue o Iniciar na inicialização de cada um. Com os dois lugares ligados, os avisos e as tarefas se repetem.
5. Prepare o site e, se fez o backup, traga os dados. O programa diz o que veio de cada módulo:

   ```
   docker compose build
   docker compose run --rm trazer
   ```

6. Ligue o site e veja o endereço do primeiro acesso, que serve uma vez e vale 2 dias:

   ```
   docker compose up -d
   docker compose logs site
   ```

7. Abra esse endereço e escolha onde ficam as pessoas, as listas e as agendas. Quem trouxe os dados do Home Assistant escolhe **Home Assistant**.
8. Em **Neste site**, escreva o seu nome e crie a sua senha. Em **Home Assistant**, cole o endereço e o token, com o passo a passo na tela, diga quem é você e crie a sua senha.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-primeiro-acesso.webp" width="260" alt="O primeiro acesso ao site"></p>

Os módulos parados no Home Assistant guardam os dados de antes. Só desinstale depois de usar o site por um tempo.

### Administrar o site

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-pessoas.webp" width="260" alt="O cartão Quem entra no site, com o convite do Beto"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-listas.webp" width="260" alt="O cartão Listas e agendas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-aparelhos.webp" width="260" alt="O cartão Aparelhos da casa"></p>

Quem administra toca em **Administrar o site**: no celular, no pé da lista de módulos; no computador, na sua conta. O endereço direto é `/correria/admin`.

- **Quem entra no site**: toque em **Convidar** e mande o endereço para a pessoa, que cria a própria senha. O endereço vale 2 dias. Para quem esqueceu, **Nova senha**.
- **Adicionar pessoa**: todos os módulos reconhecem quem você cadastra. O contrário não vale: quem está só no CronologIA, como uma criança, não entra no site.
- **Listas e agendas**: **Nova lista ou agenda** cria uma que fica no site. As listas aparecem no ResolvIA, e as agendas, no CronologIA. As do Google e do Outlook se ligam no CorrerIA.
- **Trazer do Home Assistant**, para quem passou a guardar tudo no site: ligue o Home Assistant em **Aparelhos da casa**, marque as listas e as agendas e toque em **Trazer**. Vêm os itens e os compromissos dos últimos 10 anos e dos próximos 3. O que os módulos tinham ligado a cada item continua ligado. As pessoas não vêm. Depois disso, dá para desligar o Home Assistant.
- **Aparelhos da casa**, com tudo no site: ligue o Home Assistant só para as luzes, as portas, os sensores e o medidor. Se ele parar, os módulos continuam sem os aparelhos.
- **Home Assistant**, com tudo nele: mostra se a ligação está funcionando. **Mudar a ligação** troca o endereço ou o token, que não aparece mais em nenhuma tela.

### Lugares e tempo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-lugar.webp" width="260" alt="A cidade da casa, em Lugares e tempo"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-tempo.webp" width="260" alt="A casa e a Previsão do tempo"></p>

Em **Administrar o site**, com tudo no site. Com o Home Assistant, o lugar da casa e a previsão vêm dele.

1. Em **Casa**, toque em **Escolher**.
2. Escreva a cidade e toque em **Procurar**, ou toque em **Onde estou**. Também servem os números do mapa: no Google Maps, segure o dedo no lugar e copie os dois.
3. Confira o **País**, que vem da cidade escolhida. O botão **WhatsApp** dos módulos usa o código de telefone dele.
4. Toque em **Salvar**. A previsão se atualiza a cada meia hora.

Em **Previsão do tempo**, **Mudar** escolhe de onde ela vem:

- [Open-Meteo](https://open-meteo.com/): grátis e sem chave. Já vem escolhido. Os dados têm a licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) e servem para uso pessoal.
- [OpenWeather](https://openweathermap.org/): grátis com uma chave. Uma chave nova pode levar algumas horas para valer.
- [WeatherAPI.com](https://www.weatherapi.com/): grátis com uma chave.

Depois de escolher, a linha da **Previsão do tempo** diz quantos dias aquele serviço manda. O serviço recebe só a posição da casa, arredondada para perto de 1 km. Se ele parar, a última previsão continua por 3 horas.

### Avisos no celular e no computador

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-conta.webp" width="260" alt="A conta do Beto, com o Receber avisos"></p>

O site manda os lembretes e os avisos de todos os módulos para o Android e para o Windows, com ou sem o Home Assistant. Uma vez em cada aparelho:

1. Abra o site no Chrome ou no Edge e entre com o seu nome.
2. Abra **A sua conta**: no celular, o botão no pé da lista de módulos; no computador, o desenho da pessoa ao lado de **Módulos**.
3. Ligue **Receber avisos** e escolha **Permitir** quando o navegador perguntar.
4. Toque em **Testar**: o aviso aparece em segundos.

- **No Android**, o aviso chega com o site fechado. **No computador**, o navegador precisa estar aberto.
- **Os botões do aviso** valem como no celular com o Home Assistant. Um pedido delicado, como abrir o portão, abre o site para você confirmar.
- **Quem recebe** continua em cada módulo: o aviso vai a todos os aparelhos em que a pessoa ligou. **Aparelhos conectados** mostra quais.
- **Avisos do sino**: sem o Home Assistant, eles chegam a quem administra o site.
- Se a tela disser que os avisos estão bloqueados, toque no cadeado ao lado do endereço e permita as notificações. Eles pedem o `https`.
- Os avisos do site funcionam no Chrome, no Edge, no Firefox e no Safari. Se a tela disser que o site não manda avisos para o seu navegador, use um desses. O registro do site mostra o endereço do serviço a quem administra.

O aviso passa pelo serviço do navegador, cifrado: só o seu aparelho lê.

### O aplicativo do Android

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-celular.webp" width="260" alt="O cartão Este celular"></p>

O site em tela cheia, com um ícone no celular. Precisa do Android 12 ou mais novo e do endereço seguro do site.

1. No GitHub, com a sua conta aberta, vá em **Actions**, escolha **CorrerIA - Android** e abra a execução mais nova do `main`.
2. Em **Artifacts**, baixe o **CorrerIA-apk**. Abra o arquivo baixado e toque em `CorrerIA.apk`.
3. O Android pede para permitir a instalação por aquele aplicativo. Permita e instale.
4. Abra o CorrerIA, escreva o endereço do site e entre com o seu nome. Do Android 17 em diante, com o site na rede da casa, o celular pede para achar os dispositivos por perto. Permita: sem isso, o aplicativo não abre o site.
5. Em **A sua conta**, ligue **Receber avisos**.

**O que os módulos usam do celular**: em **A sua conta**, no cartão **Este celular**, toque em **Escolher o que os módulos usam**. Tudo começa desligado.

- **Localização**: para o **Chegou em casa** e o **Saiu e esqueceu ligado**. Escolha «Permitir o tempo todo».
- **Bateria** e **Despertador**: para o **Despertador de amanhã**.
- **Peso, pressão e febre**: as medidas do Conexão Saúde, a partir do Android 14. Ligue primeiro no celular e depois no CronologIA. A primeira pode levar até uma hora.
- **Compras do cartão**: o GerencIA anota a compra quando chega o aviso do banco. Você marca quais bancos.
- **Aplicativos usados**: para as novidades do InventarIA.

Mais sobre ele:

- **Compartilhar**, do Android, manda para o CorrerIA um link ou um texto (**Mandar do celular**).
- **Com o Home Assistant na base do site**, a localização continua a vir do aplicativo dele. Com os dois no mesmo celular, deixe os avisos ligados em um só.
- **«Configuração restrita»**: abra **Informações do app**, toque nos três pontos e em **Permitir configurações restritas**.
- **O celular não deixa instalar**: o Play Protect e o Bloqueador automático da Samsung barram o que vem de fora da loja. Libere só para esta instalação.
- **Trocar o endereço do site** fica no mesmo cartão. **Ver a demonstração**, na primeira tela, abre uma cópia com dados inventados, sem internet.
- **Quem sai do site** no celular deixa de contar: a posição e as medidas daquele aparelho somem.

### O aplicativo do relógio

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-relogio.webp" width="260" alt="O cartão Relógio"></p>

O dia, a lista de compras e as perguntas no pulso, num relógio com o Wear OS (Android 11 ou mais novo). Ele precisa do aplicativo do Android no celular.

1. No GitHub, na mesma execução do **CorrerIA-apk**, baixe também o **CorrerIA-watch-apk** e abra o arquivo baixado.
2. No relógio, abra as configurações, entre em **Sobre o relógio** e toque sete vezes no número da versão. Em **Opções do desenvolvedor**, ligue a **Depuração ADB** e a **Depuração sem fio**.
3. No celular, no mesmo Wi-Fi, instale da Play Store o **Wear Installer 2** e mande por ele o `CorrerIA-watch.apk`.
4. Abra o CorrerIA no relógio.
5. No aplicativo do celular, em **A sua conta**, no cartão **Relógio**, toque em **Ligar o relógio**. Se o relógio pedir para achar os dispositivos por perto, permita.
6. No relógio, desligue as duas opções do passo 2.

- **Feito** marca a tarefa, a rotina, o remédio ou o item da lista. Outro toque desfaz.
- **Perguntar**: fale, e a resposta aparece no relógio. O que muda alguma coisa espera o seu **Sim**. Valores em dinheiro não aparecem.
- **Sem rede**, o relógio mostra a última lista, e o que você marcou vai quando ela volta.
- **Para desligar**, tire o relógio em **Aparelhos conectados**.

### Google Agenda e Google Tasks

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/agendas-google.webp" width="260" alt="O Google Agenda, na Conta do Google"></p>

Com tudo **neste site**, as agendas do Google aparecem no CronologIA e as listas do Google Tasks, no ResolvIA. O que muda num lado muda no outro. Com o Home Assistant como base, elas chegam por ele.

Siga os passos da **Conta do Google**, com as chaves **Google Agenda** e **Google Tasks**. No fim, em **Quais agendas** e **Quais listas**, toque nas que quer ver. Se o Google disser que não verificou o app, é o seu: toque em **Avançado** e siga.

### Agenda do Outlook

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/agendas-outlook.webp" width="260" alt="O código para entrar com o Outlook"></p>

Vale para a conta pessoal (outlook.com, hotmail.com) e para a do trabalho, quando a empresa deixa.

1. Em **Configurações › Integrações › Conta do Outlook**, ligue **Agenda do Outlook**.
2. Em [Registros de aplicativo](https://go.microsoft.com/fwlink/?linkid=2083908), da Microsoft, toque em **Novo registro**, dê um nome e escolha **Qualquer locatário do Entra ID + contas pessoais da Microsoft**.
3. Toque em **Registrar**, abra **Autenticação** e ligue **Permitir fluxos de clientes públicos**.
4. Em **Visão geral**, copie o **ID do aplicativo (cliente)**, cole no cartão e toque em **Salvar**.
5. Toque em **Entrar com o Outlook**, copie o código e toque em **Abrir a página**. Cole o código lá, escolha a conta e toque em **Aceitar**. O código vale 15 minutos.
6. Volte ao cartão: em **Quais agendas**, toque nas que quer ver.

Se a página do passo 2 pedir um diretório, crie antes a [conta gratuita do Azure](https://azure.microsoft.com/pricing/purchase-options/azure-account) com o mesmo e-mail. A Microsoft pede um telefone e um cartão para confirmar quem você é.

### As agendas e as listas de fora

- **Quando muda**: o que você faz nos módulos vai na hora. O que muda lá chega em até 3 minutos do Google Agenda e em até 5 do Google Tasks e do Outlook. **Atualizar agora** busca na hora.
- **Só para ver**: as que têm o olho, como a de feriados, não aceitam mudança pelos módulos.
- **O que aparece**: tudo, desde o primeiro compromisso, e também as tarefas concluídas. No Outlook, o que você muda lá num compromisso de mais de dois anos atrás ou à frente leva até uma semana para chegar aqui. No Google Tasks, uma concluída há mais de dois meses leva até um dia.
- **Prazo no Google Tasks**: o Google guarda só o dia, sem a hora.
- **Repetição**: a que só o Google ou o Outlook sabe fazer aparece certa, mas se muda lá.
- **Convidados**: o Outlook avisa cada um da mudança. O Google não avisa.
- **Sem resposta**: você vê o que já tinha chegado, e a mudança espera você tentar de novo.
- **Tirar uma agenda**, desligar a chave ou sair da conta tira só do site.
- **Login vencido**: uma linha no alto da tela avisa. O login fica só no CorrerIA, fora do backup.

### A casa demo

Para mostrar os módulos a uma visita sem mostrar os seus dados: com o nome **demo** e a senha **1234**, ela entra na demonstração. Nada do que ela muda fica guardado.

1. No arquivo `.env`, escreva `COMPOSE_PROFILES=casa,demo` (ou `servidor,demo`).
2. Rode `docker compose up -d --build`.

A mesma demonstração está numa página aberta, sem instalar nada: https://correria-code.github.io/CorrerIA/

### O MCP Brasil

Um extra para a **Conversa** responder com dados públicos, como CEP, dólar, feriados, UPA e marés. O que dá para perguntar está em **Outros MCPs na Conversa**.

1. No arquivo `.env`, escreva `COMPOSE_PROFILES=casa,brasil` (ou `servidor,brasil`). Se já houver outro nome na linha, como `demo`, só junte o `brasil`.
2. Rode `docker compose up -d`.
3. No CorrerIA, em **Mais › Configurações › MCP › Outros MCPs**, toque em **Ligar** na linha **MCP Brasil**.

Para tirar, apague o MCP Brasil no CorrerIA, tire o `brasil` da linha e rode `docker compose rm -sf correria-mcp-brasil`.

### O endereço seguro

O celular só libera o microfone e a câmera num endereço `https`. O `.env` tem dois jeitos, na linha `COMPOSE_PROFILES`:

- `casa`: para um computador de casa, com o túnel da Cloudflare. Nada se abre no roteador. No painel da Cloudflare, crie um túnel, copie o token para `TUNEL_TOKEN` e aponte o endereço do site para `http://site:8080`.
- `servidor`: para um servidor alugado. Aponte o endereço para o número do servidor e deixe as portas 80 e 443 livres. O certificado se faz sozinho.

O WhatsApp e o conector das IAs entram pelo mesmo endereço do site. Se eles já usam um túnel da Cloudflare, leve esse endereço para o site.

### Atualizar

```
git pull
docker compose pull
docker compose up -d --build
```

### O que muda

- Sem o Home Assistant, a localização das pessoas vem do aplicativo do Android, e não há a IA nem a voz dele.
- O backup do Home Assistant não guarda mais os módulos. Guarde uma cópia da pasta `site/dados`, com o site parado (`docker compose stop`).
- A IA do Home Assistant recebe as fotos e os áudios, mas não os PDFs. Para os PDFs, use o Claude, o Gemini ou o ChatGPT com a chave colada no CorrerIA.
- O Chrome virtual só funciona num computador seu. No `.env`, ponha `CHROME_PORTA=52000` e, em `SITE_IP`, o número do computador na rede.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/icons/shield.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Segurança

O Home Assistant só deixa o CorrerIA abrir as pastas dele (`/data`, `share/correria` e `media/correria`), a Memória da IA (`share/familia`), o certificado em `ssl`, só para ler, e o que os outros módulos deixam em `share` para ele. O Chrome virtual só abre o perfil dele: não enxerga as outras pastas. O Chrome do Leitor de página roda com um usuário só dele, não enxerga pasta nenhuma da casa e só sai para a internet.

### Os serviços de fora

O que sai para cada serviço grátis, só com ele ligado:

- **Qualidade do ar** (`air-quality-api.open-meteo.com`): a posição da casa, arredondada para perto de 1 km.
- **Google Safe Browsing** (`safebrowsing.googleapis.com`): a sua chave e os 4 primeiros bytes do código (SHA-256) de cada pedaço do link. O link e a mensagem não vão.
- **Tavily** (`api.tavily.com`): a sua chave e o texto da pesquisa, sem telefone nem número de série. A conversa não vai.
- **Assuntos acompanhados**: o assunto, o que interessa, os sites de preferência e o nome das novidades já contadas vão para quem pesquisa. Nada da casa vai.
- **PacoteVício** (`api.pacotevicio.dev`), com o **Rastreio de encomendas**: a sua chave e o código de cada encomenda. O CPF de quem recebe só vai para a transportadora que o pede. O nome da encomenda não vai.
- **Leitor de página** e **Páginas vigiadas**: o endereço da página vai para o site dela, sem nada da casa. Com o **Crawl4AI** no site deles (`api.crawl4ai.com`), vão a sua chave e o endereço da página.
- **NASA** (`science.nasa.gov` e `assets.science.nasa.gov`), sem chave, com o quadro Foto da NASA do dia: só o pedido da foto. Nada da casa vai.

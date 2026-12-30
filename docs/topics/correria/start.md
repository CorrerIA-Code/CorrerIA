<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/icon.png" width="96" alt=""></p>

<h1 align="center">CorrerIA</h1>

<p align="center"><a href="https://correria-code.github.io/CorrerIA/#/correria"><b>Ver a demonstração do CorrerIA</b></a></p>

Os módulos num lugar só, para perguntar e pedir:

- na **Conversa** da tela do CorrerIA;
- no **WhatsApp** ou no **Telegram**, num contato: «quanto gastei com mercado este mês?», «lança 45 de mercado», «marca a tarefa do lixo como feita»;
- em outras IAs, como um **conector MCP**.

Cada módulo, com a opção **CorrerIA** ligada nele, diz o que dá para ler e mudar. A IA usa o que precisa. Funciona no Home Assistant ou sem ele, com todos os módulos (veja **Sem o Home Assistant**).

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/apps.png" width="260" alt="Os módulos"></p>

## <img src="../../../apps/correria/docs/icons/flag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Primeiros passos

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

> Este arquivo monta o manual de vários módulos. O trecho com o nome de um módulo em cima só entra no manual dele.

## <img src="../../icons/gauge.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Uso da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/{{app}}/docs/uso-ia.webp" width="260" alt="O Uso da IA"></p>

Em **Mais › Configurações › Integrações › Uso da IA** você vê quantas vezes o {{nome}} usou a IA e quanto custou. De cima para baixo:

- **Os pedidos** de hoje, dos últimos 7 dias e do mês, com os recusados pelo limite.
- **Um gráfico por dia**: toque numa barra para ver o dia.
###### Menos: CorrerIA
- **Custo pelo CorrerIA**: aparece quando há custo. Mostra o de hoje, o dos 7 dias e o do mês (menos de 1 centavo aparece como US$ 0) e a lista do mês por tipo, como «{{nome}}: {{uso}}», com o valor, os tokens e quantos pedidos.
###### Só: CorrerIA
- **O custo** do Claude, do Gemini, do ChatGPT e do OpenRouter (zero nos modelos grátis), também pelos outros módulos: o de hoje, o dos 7 dias e o do mês, e a lista do mês, como «GerencIA: Ler holerite (Gemini)». **Agrupar por** junta por **Módulo e tipo**, **Módulo**, **IA** ou **Tipo**. Um modelo novo pode aparecer como «Sem preço na tabela»: os tokens contam.
- **Quanto cada pergunta gasta**, em média.
###### Só: GerencIA, InventarIA
  **Agrupar por** junta essa lista por **Tipo e IA**, **Tipo** ou **IA**; o aparelho lembra a escolha. Um pedido em que o {{nome}} não anotou a IA aparece como «IA não anotada».
###### Em todos
- **Onde ver o consumo e o saldo**, fechado de início: o site de cada IA em uso. O Gemini, no Google AI Studio (o consumo e o limite em Dashboard > Usage, o saldo em Billing). O Claude, no Claude Console (o saldo dos créditos em Billing). A OpenAI, em platform.openai.com/usage. O OpenRouter, em openrouter.ai/activity.
###### Menos: CorrerIA
  Com todas pelo CorrerIA, o consumo e o custo ficam no **Uso da IA** do CorrerIA, e o limite de cada módulo, em **Chaves para os módulos**.
###### Em todos
- **Últimos pedidos**: cada um com o tipo, a IA, o tempo e o resultado. Um erro mostra o motivo.

O Home Assistant não informa tokens nem custo: o {{nome}} conta os pedidos e estima os tokens pelo tamanho do texto (uns 4 caracteres por token). As imagens e a busca na web gastam mais do que essa estimativa.
###### Menos: CorrerIA
Pelo CorrerIA, vêm os tokens de verdade e o custo estimado, em dólar.
###### Só: CorrerIA
Com as chaves daqui, vêm os tokens de verdade e o custo estimado, em dólar. O custo de verdade é o do painel de cada empresa.

Os preços do Claude, do Gemini e do ChatGPT são os das páginas oficiais, lidas uma vez por dia, e uma linha diz a data da última leitura. Veja **Tabelas**. Sem internet, valem os de antes. O que já foi somado não muda quando o preço muda. O custo do OpenRouter é o que ele cobrou.
###### Só: GerencIA
Embaixo do custo, uma nota diz de que mês são os preços usados na conta.
###### Só: ResolvIA, CronologIA
O {{nome}} guarda 120 dias. Para guardar mais, vá em **Dados › Onde ficam os dados › Mais opções**.

###### Só: ResolvIA
Os tipos: Ler mensagem colada, Ler fotos e PDF, Ler anexo da tarefa, Ler arquivo pelo CorrerIA, Sugestões de tarefas para começar e Conversa por chat.
###### Só: CronologIA
Os tipos: Ler mensagem colada, Ler fotos e PDF, Ler anexo de conta, remédio ou manutenção, Ler arquivo pelo CorrerIA, Informações médicas e Conversa por chat.
###### Só: MemorIA
Os tipos: Ler mensagem colada, Ler fotos e PDF, Escrever a conversa gravada, Resumir a conversa gravada e Conversa por chat.
###### Só: EconomIA
Os tipos: Pesquisar preços da lista na internet, Pesquisar de novo os itens sem preço, Ler os encartes das lojas, Ler a lista de uma foto ou mensagem, Ler a lista de compras falada, Ler os cupons de desconto de um print, Ler a nota ou o cupom fiscal da compra, Achar o site de cada loja, Avaliar um produto pelas avaliações, Reconhecer o mesmo produto nas lojas e ofertas, Conferir se o preço está bom, Achar os benefícios do clube de uma loja, Conversa por chat e Testar a IA.

Para gastar menos do limite, desligue em **Mais › Configurações › Opções** a busca extra dos itens sem preço e a leitura automática de encartes.
###### Só: OdisseIA
Os tipos: Conversa por chat, Conversa por chat com foto, Conversa por chat e pesquisa na internet e Novidades dos jogos.

## Uso da IA

Em **Mais › Configurações › Integrações › Uso da IA** você vê quantas vezes o app usou a IA e quanto custou. De cima para baixo:

- **Os pedidos** de hoje, dos últimos 7 dias e do mês, com os recusados pelo limite.
- **Um gráfico por dia**: toque numa barra para ver o dia.
<!-- except: correria -->
- **Custo pelo CorrerIA**: aparece quando há custo. Mostra o de hoje, o dos 7 dias e o do mês (menos de 1 centavo aparece como US$ 0) e a lista do mês por tipo, como «{{nome}}: {{uso}}», com o valor, os tokens e quantos pedidos.
<!-- end -->
<!-- only: correria -->
- **O custo** do Claude, do Gemini e do ChatGPT, também pelos outros apps: o de hoje, o dos 7 dias e o do mês, e a lista do mês, como «GerencIA: Ler holerite (Gemini)». **Agrupar por** junta por **App e tipo**, **App**, **IA** ou **Tipo**. Um modelo novo pode aparecer como «Sem preço na tabela»: os tokens contam.
- **Quanto cada pergunta gasta**, em média.
<!-- end -->
<!-- only: gerencia, inventario -->
  **Agrupar por** junta essa lista por **Tipo e IA**, **Tipo** ou **IA**; o aparelho lembra a escolha. Um pedido em que o app não anotou a IA aparece como «IA não anotada».
<!-- end -->
- **Onde ver o consumo e o saldo**, fechado de início: o site de cada IA em uso. O Gemini, no Google AI Studio (o consumo e o limite em Dashboard > Usage, o saldo em Billing). O Claude, no Claude Console (o saldo dos créditos em Billing). A OpenAI, em platform.openai.com/usage.
<!-- except: correria -->
  Com todas pelo CorrerIA, o consumo e o custo ficam no **Uso da IA** do CorrerIA, e o limite de cada app, em **Chaves para os apps**.
<!-- end -->
- **Últimos pedidos**: cada um com o tipo, a IA, o tempo e o resultado. Um erro mostra o motivo.

O Home Assistant não informa tokens nem custo: o app conta os pedidos e estima os tokens pelo tamanho do texto (uns 4 caracteres por token). As imagens e a busca na web gastam mais do que essa estimativa.
<!-- except: correria -->
Pelo CorrerIA, vêm os tokens de verdade e o custo estimado, em dólar.
<!-- end -->
<!-- only: correria -->
Com as chaves daqui, vêm os tokens de verdade e o custo estimado, em dólar. O custo de verdade é o do painel de cada empresa.
<!-- end -->
<!-- only: gerencia -->
Embaixo do custo, uma nota diz de que mês são os preços usados na conta.
<!-- end -->
<!-- only: resolvia, cronologia -->
O app guarda 120 dias.
<!-- end -->

<!-- only: resolvia -->
Os tipos: Ler mensagem colada, Ler fotos e PDF, Ler anexo da tarefa, Ler arquivo pelo CorrerIA, Sugestões de tarefas para começar e Conversa por chat.
<!-- end -->
<!-- only: cronologia -->
Os tipos: Ler mensagem colada, Ler fotos e PDF, Ler anexo de conta, remédio ou manutenção, Ler arquivo pelo CorrerIA, Informações médicas e Conversa por chat.
<!-- end -->
<!-- only: memoria -->
Os tipos: Ler mensagem colada, Ler fotos e PDF, Escrever a conversa gravada, Resumir a conversa gravada e Conversa por chat.
<!-- end -->
<!-- only: economia -->
Os tipos: Pesquisar preços da lista na internet, Pesquisar de novo os itens sem preço, Ler os encartes das lojas, Ler a lista de uma foto ou mensagem, Ler a lista de compras falada, Ler os cupons de desconto de um print, Ler a nota ou o cupom fiscal da compra, Achar o site de cada loja, Avaliar um produto pelas avaliações, Reconhecer o mesmo produto nas lojas e ofertas, Conferir se o preço está bom, Achar os benefícios do clube de uma loja, Conversa por chat e Testar a IA.

Para gastar menos do limite, desligue em **Mais › Configurações › Opções** a busca extra dos itens sem preço e a leitura automática de encartes.
<!-- end -->
<!-- only: odisseia -->
Os tipos: Conversa por chat, Conversa por chat com foto, Conversa por chat e pesquisa na internet e Novidades dos jogos.
<!-- end -->

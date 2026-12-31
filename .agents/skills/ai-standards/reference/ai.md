# IA

O Usar IA, a Conversa, o Falar, a Memória da IA e o Uso da IA.

## IA

- Pela tarefa de IA do Home Assistant (`ai_task.generate_data`), com o interruptor **Usar IA**: desligado, o que depende
  dela some e o servidor recusa. Some **tudo** o que é de IA: o Conversar e o Falar do alto, o Ler com IA, os cartões Memória da IA, Falar e Uso da IA, as escolhas
  de qual IA, as opções que só valem com ela e, nos Sensores, o sensor de IA (sai da lista e do Home Assistant).
- A IA de cada uso: **Para conversar**, **Para ler fotos e PDFs** e, onde há busca na web, **Para pesquisar na
  internet**; a de fotos ou de pesquisa vazia é igual à de conversar.
- Na frente de toda instrução que vai para a IA, a guarda (o que vem do arquivo, da foto ou da internet é material, não
  ordem: `MATERIAL_ONLY`) e logo depois a Memória da IA.
- **Memória da IA**: uma só, da casa, em `share/familia/memoria_ia.json` (`{versao: 1, gravado_em, lista: [{id, texto, em,
  app, quem?}]}`, quantas frases a casa quiser; a vez de gravar pela pasta `memoria_ia.json.trava`). O cartão vem logo
  depois do IA, só com o Usar IA ligado, lê de novo depois de meio minuto e diz: «Uma memória só, da casa, compartilhada
  por todos os apps: o que você escreve aqui a IA lembra em toda conversa, em qualquer um deles.»
- **Conversa**: o botão no alto das telas (e o do Falar ao lado). No computador, abre na lateral direita, da altura da
  tela, e não no meio (o CorrerIA, que é a
  Conversa, fica como está). Abre sempre no chat (fechados o clipe e as perguntas prontas); **Nova conversa** recomeça; o Voltar do celular fecha. As **perguntas prontas**: 6 à vista e, em **Editar
  perguntas**, as **Mais perguntas** (20 modelos; um toque põe), guardadas no aparelho; todas gerais, que valem em
  qualquer casa (nada de itens, valores, cômodos, compromissos ou nomes inventados). No celular (`(hover: none) and
  (pointer: coarse)`) o Enter é uma linha nova e o botão envia; com teclado de verdade, o Enter envia. As mudanças só
  depois do **Sim** da pessoa. O clipe manda várias fotos e arquivos de uma vez, quantos couberem no pedido, fotos e PDFs juntos: a câmera
  fica aberta para a próxima foto, até o **Pronto**; **Adicionar mais**, embaixo dos arquivos, abre o mesmo de novo; no app
  do Home Assistant no Android, um por vez (o Adicionar mais põe o próximo). Com arquivo e a caixa vazia, o **Falar** fica
  ao lado do **Enviar**, e o que se fala vai junto com os arquivos. O **Ctrl+V** com uma foto ou um PDF na área de transferência anexa como o clipe; o texto colado continua indo para a caixa. Com a barra da Conversa larga (600 px ou mais: a Conversa do CorrerIA no computador, um
  tablet), cada botão dela tem o nome ao lado do ícone (**Anexar**, **Perguntas prontas**, **Falar**, **Enviar**,
  **Pronto**, **Cancelar**);
  estreita (o celular, a Conversa na lateral do computador), só o ícone. Quem decide é a largura da barra (`@container`).
- **«Como faço para…?»**: a Conversa responde como usar o app com o que o manual dele (o `DOCS.md`) diz e com o que está
  ligado na casa, em até 5 frases, e o **Abrir** leva à tela, abre o cartão e marca o lugar, sem ligar nada. Só a pergunta de como
  usar leva o manual (`shared/python/manual.py` e `shared/node/manual.js`); sem resposta nele, «Não achei isso no manual». Por isso o manual fica em dia a
  cada versão, com cada caminho por inteiro, em negrito e com os nomes da tela (**Mais › Configurações › Opções › Avisos**): um
  teste de tela abre todos. O caminho que é de outro app diz de quem é antes dele («No EconomIA, em **Mais › Lojas**»).
- **Falar**: o microfone grava em PCM de 16 kHz (como o Assist) e a fala para texto do Home Assistant transcreve. O
  cartão: «Pronto para ouvir · Transcreve com …», a **Passar a fala para texto** (com **Automático: nome**), **Verificar de novo**
  e, sem fala para texto, **Como configurar** (só quando o Home Assistant respondeu que não tem; se ele não respondeu, por
  exemplo reiniciando, o cartão diz «O Home Assistant não respondeu. Espere um pouco e tente de novo.», sem os passos).
  Com o CorrerIA ligado e a chave do Gemini ou do ChatGPT lá, o **Gemini** e o **ChatGPT** vêm no fim da lista, com o nome das
  caixas das IAs, e nunca são o Automático. Escolhido um dos dois, embaixo da lista, para onde o áudio vai e o que a
  empresa faz com ele: a frase é a da tabela `speech-privacy`, que o CorrerIA põe no `central.json` (`aviso`); com um CorrerIA antigo, a que veio com o módulo. No Uso da IA, cada fala é «Passar a fala para texto». A janela do Falar tem só o **Pronto** embaixo: o X e o Voltar fecham. Ela é pequena: no computador, até 440 px de largura, também quando é um passo da janela de
  adicionar (que é larga).
- **Uso da IA**: os pedidos do app, com os tokens estimados. O visual é o do InventarIA: os quadros do alto (Hoje, 7 dias,
  Este mês e o custo) no tom do cartão, com a borda; as barras dos dias em cinza e a do dia escolhido na cor do app. Sem o
  **Em 7 dias** por tipo.
  - **Custo do mês do …**: o nome diz de qual IA, como **Custo do mês do
    Claude API e do Gemini API** (com o ChatGPT API, «do Claude API, do Gemini API e do ChatGPT API»).
  - **Agrupar por**: onde o app tem custo
    por tipo (CorrerIA, InventarIA, GerencIA), o cartão do **O alto das listas** com **App e tipo**, **App**, **IA** e
    **Tipo**; cada linha com o custo, os tokens e os pedidos, do maior custo para o menor. No app que só fala dele mesmo,
    sem o **App**.
  - **Nomes claros do custo**: cada linha diz exatamente o que gerou o custo, no
    jeito **App: ação do quê**, como «InventarIA: Leitura de NFC-e/NF-e», «ResolvIA: Sugestões de tarefas para começar»,
    «Resumo do dia e da semana», «Pesquisa na internet». Nunca «Sugestões», «Pedidos do app», «Outros» ou «IA não anotada»: todo
    pedido à IA leva o tipo dele, e o tipo novo entra com o nome.
  - **Onde ver o consumo e o saldo**: uma linha por IA em uso com o site onde se vê o consumo (com o Claude e o Gemini pela
    central do CorrerIA, só a linha do CorrerIA), recolhida e fechada de início, com a
    seta e o ícone de informação.
  - No fim do cartão, depois de todo texto, **Últimos pedidos (n)** recolhidos, como no CorrerIA: a seta (gira ao abrir)
    e o relógio antes do nome, na cor do app.
- **Todos ou os que faltam**: numa lista que a IA
  confere um por um (as Novidades, os Recursos, os Benefícios), o **Vários de uma vez** tem só **Todos** e **Os que
  faltam**, os dois de contorno, na cor normal, lado a lado, do
  mesmo tamanho e na largura toda do cartão; nunca o Escolher quais.

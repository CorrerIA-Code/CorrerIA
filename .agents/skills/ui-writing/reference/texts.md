# Textos

As regras de sempre dos textos da tela. O jeito de escrever, com exemplos, está no `SKILL.md`.

## Textos

- Tudo em português do Brasil, sem palavras em inglês na tela.
- **Menos é mais**: textos curtos, cada coisa dita uma vez na tela, sem explicar o óbvio nem o que a tela já mostra, sem
  avisos repetidos nem limites do app do celular (a aba Documentação pode explicar).
- Palavras: **Apagar** (nunca Excluir); **Testar no meu celular**; **Home Assistant Cloud** (não Nabu Casa);
  **Nova conversa**; **Colar mensagem**, **Escolher fotos** (ou **Escolher fotos ou PDF**) e **Digitalizar com IA**; a
  janela da IA é a **Conversa**. Todo app é «o»: «no CronologIA», «do EconomIA», nunca «na».
- **Os mesmos nomes em todos os apps**: **Salvar**, **Cancelar**, **Apagar**, **Desfazer**, **Fechar**; **Nova <coisa>** (o + no fim da lista);
  **Criar backup**, **Ver backups**, **Ver versões**, **Restaurar**, **Escolher arquivo**, **Baixar CSV**, **Baixar JSON**,
  **Baixar ZIP**, **Baixar banco de dados**, **Apagar tudo**; **Selecionar**, **Alterar**, **Todos**; **Descartar** (sair sem salvar); **Adicionar na memória** (o botão da Memória da
  IA, com o +); **Adicionar mais** (mais arquivos na Conversa); **Adicionar e abrir outro**; **Abrir tudo** e **Fechar tudo**; **Compromisso** (nunca evento), **Tarefa** (o que há para fazer; **item** é o da lista de compras e o do InventarIA), **Rotina** (o que se repete), **Começa** (o dia), **Repete** (Não,
  Todo dia, Toda semana…) e **Observações** (o texto livre; num campo de uma linha só, **Observação**); **Limites das integrações** (o cartão dos Gráficos) e «limite», nunca «cota». Uma palavra nova que vale em mais de um app entra nesta lista.
- **Vazio, espera e erro com as mesmas frases**:
  - Sem conexão: «Sem conexão com o Home Assistant. Tente de novo.» Onde a tela não carregou, a primeira frase e, embaixo, o
    botão **Tentar de novo**, com contorno. Quando a conexão volta, a tela carrega sozinha.
  - O app parado ou reiniciando: «O GerencIA não respondeu. Espere um pouco e tente de novo.», com o nome do app. A sessão que
    acabou (401 ou 403): «A sessão do Home Assistant expirou. Recarregue a página.» Uma página no lugar dos dados (a de
    entrar, a do Home Assistant fora do ar) é um desses dois casos, nunca «Unexpected token» nem «Erro 502».
  - O que um cartão busca sozinho e não chegou: a frase e o **Tentar de novo** no lugar dele, nunca um vazio que não é verdade
    («Nenhuma senha cadastrada.») nem um Carregando que não acaba. Ele não pede de novo a cada desenho da tela.
  - A busca que não acha: «Nada com esse nome. Tente outra palavra.» e, embaixo, o botão **Limpar**, com contorno.
  - A IA: «A IA chegou ao limite de uso por agora. Tente de novo mais tarde.» ou «A IA não respondeu. Tente de novo.» Respondeu de um
    jeito que o app não lê: «Não deu para ler a resposta da IA. Tente de novo.» Quando o
    app sabe que o problema é do lado dela (os erros 500, 503 e 529): «A IA está fora do ar ou sobrecarregada agora. Tente de
    novo daqui a pouco.» O texto técnico vai para o Registro, nunca para a tela.
  - O Home Assistant demorou: «O Home Assistant não respondeu. Espere um pouco e tente de novo.» Respondeu que não (um erro
    que não é o limite de uso): «O Home Assistant recusou o pedido. Tente de novo.»
  - O microfone: «Não consegui abrir o microfone. Tente de novo.»
- O CorrerIA é descrito como os apps «no WhatsApp e em qualquer IA com MCP»: nada de citar uma IA pelo nome como se fosse a única.
- Um site citado na tela é um link que abre o site (o nome, nunca o endereço escrito).
- Em http (sem https) não há câmera, microfone nem área de transferência: explicar e oferecer escolher a foto.

## Como escrever

**Como escrever**. A base: a Linguagem Simples
(a Política Nacional, Lei 15.263/2025, e a ABNT NBR ISO 24495-1: a informação fácil de achar, entender e usar), o
clara, curta e útil do texto de interface e o guia da Wikipédia dos sinais de texto feito por IA.

- Escreva como se fala com alguém da casa: «você», nunca «o usuário»; o verbo no começo dos botões (Salvar, Criar
  backup).
- Ordem direta (quem, faz, o quê) e voz ativa: «O app guarda uma cópia», não «Uma cópia é guardada pelo app».
- Uma ideia por frase; até 20 palavras; a forma afirmativa («Fica em casa», não «Não sai de casa»).
- A palavra comum, não a técnica: «apagar», não «remover permanentemente»; sigla só explicada.
- O mais importante primeiro; o texto diz o que a pessoa precisa para decidir, e para ali.
- Sem os vícios do texto de IA: o «não só… mas também», a lista de três só para soar bem, «vale destacar», «é importante
  notar», «além disso» ou «ademais» abrindo frase, a frase que resume o que acabou de ser dito, o travessão (—) para dar
  efeito, os elogios ao próprio app («poderoso», «incrível», «perfeito», «experiência»), o negrito espalhado, o emoji de
  enfeite e a pergunta retórica.
- O mesmo nome para a mesma coisa em toda a tela (a lista de **Palavras** acima).
- Antes de publicar, leia em voz alta: se ninguém da casa falaria assim, reescreva mais curto.

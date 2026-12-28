# Os apps conversam

O que um app grava para o outro. O contrato do CorrerIA está em `contract.md`; o que cada app grava, em `apps/<app>/docs/rules/integrations.md`.

## Os apps conversam

- Pela pasta `/share` do Home Assistant e por eventos. Mudar um formato exige mudar o outro app junto.
- **O outro app fechado** (26/12, com os 8 ligados entre si e fechados um por vez): o que uma pessoa manda a outro app nunca se
  perde em silêncio. O que dá para esperar fica numa fila (no `/data`, ou no `recados.json` do `shared/recados.js`) e vai quando
  ele volta, uma vez só e com o dia em que foi feito, e a tela diz que vai depois: um evento não chega a um app fechado. O que
  ele recusa sai da fila, e o que alguém mudou lá depois vale mais. O que não dá para esperar falha na hora, com «O GerencIA não
  respondeu. Espere um pouco e tente de novo.»; a gravação que pode ter chegado não vai de novo sozinha. O que se lê do outro
  fica guardado da última vez, com o dia, e um quadro só diz «em dia» ou «nenhum» quando ele respondeu. O item do outro app se
  acha pelo id; pelo nome, também pelos de antes.
- `share/<app>/integracao.json` começa igual em todos: `app` (o id, como no `correria.json`), `nome`, `versao` e
  `gravado_em` (ISO 8601 com o fuso), depois os campos de cada app. O ResolvIA e o CronologIA ainda gravam o nome em
  `app` e quem lê aceita os dois.
- **CorrerIA** (o contrato no `contract.md` da skill `ai-standards`): com a opção **CorrerIA** ligada no app (desligada de início, sem depender
  do Usar IA), o app grava `share/<app>/correria.json` (600) com a chave própria e responde em
  `/api/integracao/ferramentas` (`GET` a lista, com `grava`, `apaga` e `anexo`; `POST {nome, argumentos, pessoa, cliente}`
  → `{texto}`; 400 `{erro}` que diz o que vale, como «Argumento desconhecido: cor. Valem: …»; desligado, 401). As ferramentas usam as mesmas regras e funções da tela.
  O último uso aparece no cartão CorrerIA do app.
  **Adicionar pelo CorrerIA**: o arquivo leva também `tela` (o endereço da tela no navegador) e `novos` (o que dá para criar,
  só o que está ligado); em `?novo=<tipo>&janela=1`, o app abre só a janela de cadastro daquele tipo, sem entradas no
  histórico, avisa `pronto`, `salvo` e `fechou` à página em volta e obedece ao `fechar`; em `/novo/<tipo>`, abre normal
  com essa janela aberta.
- **Pessoas, não aparelhos**: os avisos vão para as pessoas (`person.*`); os celulares de cada uma são os do app Home
  Assistant entre os rastreadores dela. Nada de escolher um celular nem mostrar nome de aparelho. O título começa pelo
  nome do app, uma vez só («ResolvIA · 📅 Vence hoje»), o ícone pequeno é o do app (`notification_icon`) e o canal e o
  grupo ficam como estão. O componente: a chave, o Horário (de meia em meia hora), o A cada embaixo dele (em botões, com o
  Outro no fim), o Quem recebe (um botão por pessoa) e o **Testar no meu celular**, na largura toda, num quadro recuado embaixo da chave.
- **Sensores** do Home Assistant: opcionais (desligados de início), no fim de Integrações, com a lista do que o app cria.

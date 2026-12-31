## <img src="../../../apps/correria/docs/icons/newspaper.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Assuntos acompanhados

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

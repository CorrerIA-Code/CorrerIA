<!-- Compilado por tools/build_docs.py; origem: docs/topics -->

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/icon.png" width="96" alt=""></p>

<h1 align="center">CronologIA</h1>

<p align="center"><a href="https://correria-code.github.io/CorrerIA/#/correria/cronologia"><b>Ver a demonstração do CronologIA</b></a></p>

A agenda: compromissos, rotinas, remédios, contas e recompensas.

- **No Home Assistant**, são os calendários de lá (`calendar.*`): calendário local, Google Agenda, Outlook, CalDAV, calendários remotos (.ics), feriados… Nada é copiado: o CronologIA mostra e edita os mesmos calendários. Se um compromisso muda no Google ou no Outlook, ele muda aqui assim que o Home Assistant fica sabendo.
- **Sem o Home Assistant**, os calendários ficam no próprio site, e os do Google e do Outlook podem aparecer ao lado. Veja **Sem o Home Assistant**.

<p align="center"><a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/correria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/icon.png" width="32" alt="CorrerIA" title="CorrerIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/resolvia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/icon.png" width="32" alt="ResolvIA" title="ResolvIA"></a>&nbsp;&nbsp;<img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/icon.png" width="44" alt="CronologIA" title="CronologIA">&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/memoria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/icon.png" width="32" alt="MemorIA" title="MemorIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/gerencia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/icon.png" width="32" alt="GerencIA" title="GerencIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/inventaria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/icon.png" width="32" alt="InventarIA" title="InventarIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/economia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/icon.png" width="32" alt="EconomIA" title="EconomIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/odisseia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/icon.png" width="32" alt="OdisseIA" title="OdisseIA"></a></p>

<table><tr><th colspan="3">Nesta página</th></tr><tr><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/flag.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#primeiros-passos">Primeiros passos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/clock.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#agora">Agora</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/calendar.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#calendário">Calendário</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/calendar-plus.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#criar-editar-e-apagar">Criar, editar e apagar</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/scan-text.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#trazer-de-mensagem-ou-foto">Trazer de mensagem ou foto</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/layers.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#modelos">Modelos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/pill.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#remédios-de-hoje">Remédios de hoje</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/paperclip.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#anexos">Anexos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/users.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#família">Família</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/shield.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#vacinas">Vacinas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/thermometer.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#peso-pressão-e-febre">Peso, pressão e febre</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/moon.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#a-noite">A noite</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/file.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#documentos-que-vencem">Documentos que vencem</a></td><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/car.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#o-carro-pelos-quilômetros">O carro pelos quilômetros</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/house.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#o-dia-da-diarista">O dia da diarista</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/bell.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#avisos-da-agenda-no-celular">Avisos da agenda no celular</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/trophy.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#recompensas">Recompensas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/chart-column.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#gráficos">Gráficos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/clipboard-list.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#relatório">Relatório</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/list-checks.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#tarefas-do-resolvia">Tarefas do ResolvIA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/wallet.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#contas-do-gerencia">Contas do GerencIA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/bell.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#o-que-sai-no-odisseia">O que sai no OdisseIA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/notebook-text.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#memoria-no-agora">MemorIA no Agora</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/calendar-plus.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#outlook-google-e-alexa">Outlook, Google e Alexa</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/mic.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#falar">Falar</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/message-circle.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#conversa-com-a-ia">Conversa com a IA</a></td><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/sparkles.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#ia">IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/sparkles.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#memória-da-ia">Memória da IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/gauge.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#uso-da-ia">Uso da IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/zap.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#correria">CorrerIA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/activity.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sensores-no-home-assistant">Sensores no Home Assistant</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/database.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#dados">Dados</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/users.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#quem-abre-este-módulo">Quem abre este módulo</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/keyboard.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#teclas-toques-e-janelas">Teclas, toques e janelas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/palette.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#aparência">Aparência</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/smartphone.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#atalho-no-celular">Atalho no celular</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/globe.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sem-o-home-assistant">Sem o Home Assistant</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/info.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sobre">Sobre</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/shield.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#segurança">Segurança</a></td></tr></table>

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/flag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Primeiros passos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/comecar.webp" width="260" alt="O Vamos começar, numa casa nova"></p>

No Home Assistant:

1. Depois de instalar, toque em **Iniciar**.
2. Ative **Mostrar na barra lateral** (e, se quiser, **Watchdog**).
3. Abra o **CronologIA** pela barra lateral.

No começo, o **Agora** mostra **Vamos começar**: a primeira rotina, o primeiro compromisso ou um backup. Sem nenhum calendário no Home Assistant, a tela mostra como adicionar um. O mais simples é o **Calendário local**, que aceita tudo.

- Com **Mais › Rotinas** vazia, três exemplos abrem o **Adicionar** já preenchido, para você conferir e salvar: **Tirar o lixo**, **Trocar o filtro** e **Vitamina D**.
- Numa instalação nova em que os calendários já têm rotinas do CronologIA, o **Agora** oferece **Restaurar um backup**, que traz de volta as marcações, os pontos e as configurações. **Agora não** tira o cartão para todos.

### As telas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/mais.webp" width="260" alt="O Mais"></p>

A barra de baixo tem **Agora**, **Calendário**, **Adicionar**, **Recompensas** e **Mais**. Com o placar desligado, **Rotinas** fica no lugar das Recompensas.

O **Mais** é um menu. Cada linha abre a sua tela, e o **‹ Mais** no alto, o Voltar do celular e arrastar para a direita voltam:

- **Calendários**, **Rotinas**, **Pontuação** (com o **Usar recompensas** ligado), **Gráficos**, **Relatório** e **Família**.
- **Configurações**, com as abas **Integrações**, **Dados**, **Aparência** e **Opções**. Nas Opções, você escolhe também se a semana começa na segunda, como vem, ou no domingo; vale para o calendário e para o placar.
- **Sobre**.

O que está oculto ou pausado de propósito fica no fim da lista, fechado, com quantos são (**Ocultos (2)**, **Pausadas (3)**). Tocar abre.

### No computador

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/computador.webp" width="520" alt="No computador"></p>

Com a tela larga (1000 pixels ou mais), as abas de baixo viram uma **barra lateral**, com as telas e um **mês pequeno**. Ele tem os pontinhos dos compromissos, o dia verde com tudo feito, o vermelho com algo que ficou para trás e a faixa das férias. Toque num dia para abri-lo no Calendário; o **Hoje** volta para a semana de hoje.

O **Agora** fica em duas colunas, com o **Procurar** no alto e o botão **Tela cheia** entre as ações. O Calendário não repete o mês grande, e as janelas abrem no meio da tela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Agora

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/agora.png" width="260" alt="O Agora"></p>

A tela de hoje: os próximos dias ficam no **Calendário**. De cima para baixo:

- **Remédios de hoje** e **Contas a pagar**, quando há.
- O compromisso que está acontecendo, com quanto falta para terminar, ou o próximo de hoje (**A seguir**). Vários no mesmo horário aparecem todos.
- Os compromissos do dia todo e a lista de hoje.
- A folha do **MemorIA** que vale agora, com a integração ligada.
- A **Rotina da casa**, com quantas já foram feitas num anel, e a **Manutenção** que está vencendo. As feitas ficam recolhidas em **Concluídas (n)**.
- As **Tarefas** do ResolvIA.

O número vermelho ao lado de **Agora** conta o que precisa de atenção: remédios atrasados, contas vencidas ou de hoje, rotinas atrasadas e manutenções vencidas. Com todos os remédios tomados ou todas as rotinas feitas, o cartão sai do Agora quando você sai da tela. O Calendário continua mostrando tudo.

### Lembrar alguém

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/lembrar.webp" width="260" alt="Lembrar alguém"></p>

Na ficha de uma **rotina** ou **manutenção** que falta, o botão abre as pessoas que têm o celular ligado no Home Assistant. A escolhida recebe «Ana lembrou», com o nome da rotina e os botões **Concluir** e **Mais tarde (1 h)**. É um lembrete por rotina a cada hora. O aviso sai do celular quando ela é feita em qualquer lugar.

### Ordem dos cartões

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/ordem.webp" width="260" alt="A Ordem dos cartões"></p>

No fim do Agora, dos Gráficos e do Relatório, **Ordem dos cartões** abre a lista dos cartões daquela tela. Segure a alça e arraste para mudar a ordem; perto da borda, a janela rola sozinha. A chave **Mostrar** tira o cartão da tela: ele fica na lista, apagado, até você ligar de novo. **Voltar à ordem de sempre** volta só a ordem; os escondidos continuam escondidos.

- Um cartão sem nada para mostrar, ou de uma opção desligada, não aparece e guarda o lugar.
- Cada tela tem a sua ordem: mudar uma não muda a outra.
- No **Agora**, cada pessoa tem a sua ordem e os seus escondidos, pelo login do Home Assistant.
- Nos **Gráficos** e no **Relatório**, vale para todos, no celular e no computador. O **Resumo** e o PDF seguem a tela.

### Tela cheia

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/tela-cheia.webp" width="520" alt="A Tela cheia"></p>

O painel para um tablet na parede ou a TV. O botão fica à direita do **Hoje** e só aparece numa tela grande (1100 pixels ou mais). Somem a barra do CronologIA, a busca, as tarefas sem prazo e os **Avisos do GerencIA**; quando o navegador deixa, some também a barra do Home Assistant.

- **Primeira coluna**: **Acontecendo agora**, em destaque; o **A seguir**, a próxima coisa com horário de qualquer pessoa; e **Depois**, o resto do dia, o **Amanhã cedo** e os compromissos do dia todo. Com o placar ligado, ele fica embaixo (desliga em **Configurações › Opções › Placar › Na tela cheia do Agora**).
- **Segunda coluna**: as **Tarefas do dia**, pelo prazo. As **Atrasadas**, a parte do dia de agora, as próximas, **Qualquer hora** e as **Contas a pagar** (as atrasadas e as dos próximos 3 dias). Cada linha tem o seu botão: **Tomei**, **Paguei**, **Feito** ou as iniciais de quem fez.
- **Terceira coluna**: a folha do MemorIA que vale agora para todos. As setas **‹** e **›** (ou **←** e **→** no teclado) passam para as folhas dos próximos horários, até 8 adiante. Depois de 3 minutos sem mexer, ou o tempo de **Integrações › MemorIA › Voltar para a folha de agora**, ela volta sozinha.

O **Procurar**, no alto, acha pelo nome o que a tela mostra e o que vem pela frente: os compromissos dos próximos 90 dias, os remédios, as rotinas, as manutenções, as contas (também as do GerencIA), as tarefas do ResolvIA, as folhas do MemorIA e, com o placar ligado e fora das férias, os deméritos. São até 5 de cada tipo. Um toque abre a ficha; num demérito, o **Quem foi?**, que desconta os pontos.

- **Anotações**, com o MemorIA ligado em Integrações: abre a folha a qualquer hora. Fora do horário dela, mostra a próxima e some sozinha depois do tempo de **Voltar para a folha de agora** (3 minutos de início; em **Outro**, de 1 a 1.440).
- **Divisórias**: arraste a linha entre duas colunas para mudar a largura, e a linha em cima do bloco de baixo para mudar a altura. O aparelho lembra; dois cliques voltam ao de sempre.
- **Para sair**: o mesmo botão (**Sair da tela cheia**), o Voltar do celular ou o Esc. Virar o tablet em pé também sai. Ao abrir o CronologIA de novo, ele volta ao normal.

**Dentro do CorrerIA**, o mesmo painel aparece na Tela cheia dele, com a Conversa ao lado. Tudo o que muda ali se escolhe no CorrerIA, em **Configurações › Opções › Tela cheia**:

- **Conversar** mostra em vermelho quantas mensagens você não leu. Some quando a IA do CorrerIA está desligada. **Pedir algo**, com a IA do CorrerIA ligada, manda um pedido curto sem abrir a Conversa; a resposta aparece embaixo, com **Sim** e **Não** quando é uma mudança.
- **Anotações** abre a folha no lugar da Conversa: a de agora; sem ela, a última aberta neste aparelho; sem nenhuma, a próxima. Ela fecha sozinha no tempo do **Recolher** da Conversa, até 120 minutos, e o **Fixar** deixa aberta. Com uma das duas fixada, ficam as duas.
- **Visita**, com a **Visita em casa** ligada lá: tira do painel e do **Procurar** os remédios, as contas e o valor que falta no cofrinho do Placar. Dos quadros do CorrerIA, tira também as vacinas e os documentos. Volta com outro toque ou à meia-noite.
- **Os quadros**: são nove blocos, três em cada coluna, para as listas de sensores do Home Assistant, os quadros prontos, as fotos de um álbum do Google Fotos ou de uma pasta da casa e as partes do painel (o A seguir, o Depois, as Tarefas do dia, o Acontecendo agora, a folha do MemorIA e o Placar). As setas **‹ ›** de um bloco passam de lista.
- **Qualidade do ar**: com ela ligada no CorrerIA, o quadro **Tempo** diz se o ar está bom e, quando está ruim, o que evitar.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/calendar.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Calendário

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/semana.webp" width="260" alt="A semana"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/mes.png" width="260" alt="O mês"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/3dias.png" width="260" alt="Os 3 dias"></p>

- **Mês**: pontinhos na cor de cada calendário. Arraste para os lados para trocar. A lista do dia escolhido tem o **Procurar** em cima, pelo título, o local, quem faz e a lista do ResolvIA.
- **Semana**, **3 dias** e **Dia**: com as horas do dia. No Dia, toque num horário vazio para criar um compromisso ali.
- **Lista**: os próximos 30 dias, com busca dos últimos 14 dias aos próximos 90.

O número de um dia que já passou fica **verde** quando tudo o que havia nele foi marcado **Feito**, também os compromissos, e **vermelho** quando algo ficou para trás. Hoje só fica verde. Um compromisso de vários dias aparece em cada dia («Dia 2/6»), e o **Feito** vale só para o dia marcado.

- Em cada dia, primeiro vêm os **compromissos** e os **remédios**, na ordem do horário. Embaixo, em **Rotinas, tarefas e lembretes**, o que pode ser feito a qualquer hora.
- Na **Semana** e no **Dia**, os remédios têm pílula e listras. A faixa **dia todo** é só para compromissos. O que não tem horário vira um contador por dia, **feitas/total**, embaixo da data (no Dia, a barra **Qualquer hora**). Tocar abre a lista para marcar ali mesmo.
- A rotina que **volta depois de feita** vai para a próxima data quando você marca, mas continua no dia em que foi feita, como concluída.

### Os calendários

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/calendarios.webp" width="260" alt="Os calendários"></p>

**Mais › Calendários** traz os calendários por integração. Em cada um: o nome, a cor, **De quem** e mostrar ou esconder. Com uma pessoa em De quem, o CronologIA mostra o nome dela no lugar do calendário. Ali ficam também o calendário padrão para compromissos novos e os atalhos para adicionar calendários.

### Jogos do time

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/football.webp" width="260" alt="O cartão Futebol"></p>

Os jogos do seu time de futebol entram na agenda, só para ver, com o campeonato e o adversário. Depois do jogo, o placar aparece no nome. No CorrerIA, há o quadro **Próximo jogo do time**. Vem desligado.

1. Crie uma chave grátis em [football-data.org](https://www.football-data.org/client/register). Ela chega por e-mail.
2. Em **Mais › Configurações › Integrações › Futebol**, cole a chave e toque em **Salvar e testar**. Só quem administra põe, troca e apaga a chave.
3. Escolha o **Campeonato** e o **Time**.

- Os campeonatos são os do plano da sua chave: a lista vem da football-data.org. O plano grátis tem o Brasileirão, a Champions League e os principais da Europa; [veja todos](https://www.football-data.org/coverage). Se o do seu time sair do plano, o cartão avisa.
- Aparecem os jogos das últimas 2 semanas e dos próximos 90 dias. O jogo sem horário certo e o adiado ficam no dia todo.
- O CronologIA pergunta de 6 em 6 horas e, durante um jogo, de 10 em 10 minutos. No plano grátis, o placar chega com atraso.
- Os jogos não vão para os seus calendários, não contam como algo a fazer e não avisam no celular. **Mostrar os jogos na agenda** desliga sem apagar a chave.
- Pela Conversa, com o CorrerIA: «quando é o próximo jogo?», «quanto foi o jogo de ontem?».

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/calendar-plus.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Criar, editar e apagar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/novo-evento.webp" width="260" alt="Um compromisso novo"></p>

O **Adicionar** cria um compromisso, uma **tarefa do ResolvIA** ou um **modelo** (remédio, conta, rotina, manutenção), ou traz compromissos de uma mensagem, de uma foto ou de um arquivo .ics. Num compromisso, **De quem** escolhe a pessoa, e ele vai para o calendário dela, ou um calendário que não é de ninguém, como Casa.

O que dá para fazer depende do calendário, e o CronologIA só mostra os botões que cada um permite:

| Calendário | Ler | Criar | Editar e apagar |
|---|---|---|---|
| Calendário local | sim | sim | sim |
| Google Agenda | sim | sim | sim: o CronologIA cria o novo e só depois apaga o de antes, com os anexos e as marcações. Num compromisso que se repete, a série toda recomeça no dia editado. Se o Home Assistant cair no meio, o CronologIA termina quando ele voltar |
| Outlook pelo MS365 Calendar (HACS) | sim | sim, com a opção de editar ligada | sim, com a opção de editar ligada |
| CalDAV | sim | sim | não |
| Calendário remoto (.ics), feriados | sim | não | não |

- **Num compromisso que se repete**, ao salvar ou apagar você escolhe **só este compromisso** ou **este e os próximos** (para apagar, também **toda a série**).
- **Apagar** tem o **Desfazer** no aviso. Depois, os **Apagados** trazem de volta (veja **Dados**).
- **Se outra pessoa mudou o compromisso** enquanto a sua janela estava aberta, o **Salvar** diz o que mudou: **Ver o novo** abre como está agora, e **Salvar o meu** guarda o que está na sua janela. Se a outra pessoa apagou, **Adicionar de novo** cria com o que você escreveu; num compromisso que se repete, só o dia que estava aberto. Se houver um compromisso parecido, a janela diz qual, e **Ver o dia** abre o dia dele.
- **Sem conexão**, o **Salvar** avisa na hora, e o que você escreveu fica na janela.
- **Mudar de calendário** cria uma cópia no novo e apaga a original.
- **Pela Conversa**, um compromisso que passa da meia-noite, como «festa das 22h à 1h», termina no dia seguinte, e o cartão diz isso antes de você confirmar.
- **Adicionar e abrir outro** deixa a janela aberta, limpa, no mesmo calendário e no mesmo tipo, para o próximo. Vale também na janela que o CorrerIA abre; no Duplicar, não.

### Os campos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/campos.webp" width="260" alt="Os campos de um compromisso"></p>

O nome vem primeiro e fica sempre aberto. Os outros campos fecham num toque no título e mostram ao lado o escolhido (**Começa · Hoje**); o aparelho lembra. As chaves da janela, como o **Pular feriados**, ficam em **Opções**, no fim.

- **Começa** é o dia: **Hoje**, **Amanhã**, **Sábado**, **Próx. semana** ou **Outra data**, que abre o mês. ‹ e › trocam o mês, e tocar no nome dele mostra os meses do ano. Numa data que já passou, os atalhos são **Hoje** e **Ontem**.
- **Horário**: **Dia todo**; **Manhã**, **Tarde** e **Noite** põem a parte do dia inteira, e as horas aparecem embaixo (a casa muda as partes em **Configurações › Opções › Partes do dia**); **15 min**, **30 min** e **1 h** põem a duração. Embaixo ficam a hora de começar e a de terminar. O horário é sempre em 24 horas: toque na hora e depois nos minutos, de 5 em 5.
- **Repete**: Não, Todo dia, Toda semana, Todo mês, Todo ano ou **Outro**: a cada quantos dias (até 365), semanas (até 52), meses (até 120) ou anos (até 10). Em **Toda semana**, marque um ou mais dias; o compromisso começa no primeiro deles a partir da data.
- **No fim do mês**: o que se repete todo mês no dia 29, 30 ou 31 cai no último dia dos meses curtos. Na **Conta** e na **Rotina**, os botões embaixo do Repete dizem o dia: **No dia** da data, **Último dia do mês** ou **Último dia útil** (o último de segunda a sexta; um feriado não muda).
- **Local** e **Observações** começam desligados: ligue em **Mais › Configurações › Opções › Adicionar**. Um compromisso que já tem um deles continua mostrando os dois. Desligados, a IA também não escreve o local nem as observações de um compromisso pela Conversa. As de um remédio, uma rotina, uma conta ou uma manutenção ela escreve sempre.

### A data escrita no nome

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/data-no-nome.webp" width="260" alt="A data escrita no nome"></p>

No compromisso, na tarefa e na conta, «Dentista sexta às 15h» já marca o dia e a hora. O trecho fica pintado no campo e, ao adicionar, sai do nome. Um toque na data que aparece embaixo desfaz: ela fica no nome, e o dia volta ao de antes. O compromisso mantém a duração que tinha.

- Valem hoje, amanhã, depois de amanhã, os dias da semana, «dia 15», «15/01», «15 de janeiro», «daqui a 3 dias», «semana que vem», «fim de semana», «mês que vem», «fim do mês» e a hora («às 10h», «às 3 da tarde», «ao meio-dia»); na conta, só o dia. Com a janela aberta num dia do calendário, «às 15h» vale nesse dia.
- O que parece parte do nome fica nele, como «pão de segunda» e «toda sexta».
- Com o dia já escolhido nos botões, o CronologIA não mexe em nada. Na rotina, no remédio e na manutenção, a data continua nos botões. Funciona sem IA e sem internet.

### Achar um horário livre

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/horario-livre.webp" width="260" alt="Achar um horário livre"></p>

Ligue em **Mais › Configurações › Opções › Adicionar**. No **Horário** do compromisso aparece o botão **Achar um horário livre**. Escolha **Quem vai**, a **Duração**, a semana e a parte do dia: a janela mostra três horários em que ninguém tem nada, um por dia, e **Mostrar outros** traz os seguintes. Toque num deles, e o compromisso volta com o dia e a hora preenchidos.

- Contam os compromissos do calendário de cada pessoa (**Mais › Família**) e os dos calendários sem dono. Um calendário só de leitura, como o dos feriados, não conta. Os remédios, as rotinas, as contas e as tarefas também não.
- Uma viagem de dois dias ou mais ocupa os dias dela, e nos dias de **Ninguém em casa** não aparece horário. Um compromisso de dia todo de um dia só, como um aniversário, não ocupa: aparece escrito ao lado do horário.
- Sem escolher a parte do dia, os horários vão das 8h às 22h; com ela, seguem as **Partes do dia** da casa, e dá para achar o treino das 6h. Quem não anota os compromissos parece sempre livre.

Com a chave ligada, a **Conversa** e o CorrerIA respondem a «quando dá para jantar todo mundo?» para as próximas duas semanas.

### Mandar para quem é de fora

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/mandar.webp" width="260" alt="Mandar"></p>

Ligue em **Mais › Configurações › Opções › Adicionar**. Num compromisso que não acabou, **Mandar** mostra a mensagem pronta: o nome, o dia, a hora, o endereço, o mapa e um link que abre o Google Agenda de quem recebe com o compromisso preenchido. **WhatsApp** abre a lista de conversas para você escolher e enviar; **Copiar** serve para outro lugar, como o e-mail.

As observações só vão com **Com as observações** marcado. Se o compromisso mudar depois, quem recebeu não fica sabendo: mande de novo.

### Contar os dias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/contar-dias.webp" width="260" alt="Contar os dias"></p>

Ligue em **Mais › Configurações › Opções › Adicionar**. Num compromisso de hoje em diante, **Contar os dias** mostra 12 figuras, com a do nome do compromisso já escolhida. Daí em diante, o cartão **Contando os dias** aparece no Agora, e uma faixa, no alto da **Tela cheia**.

- As contagens são da casa toda. Quem esconde um calendário não vê as dele.
- O compromisso mudou de dia ou de nome? A contagem muda junto, também quando isso aconteceu com o CronologIA desligado. Apagado e criado de novo noutro dia, a contagem o acha pelo nome, se só um compromisso daquele calendário tem esse nome. Num compromisso que se repete, conta só aquela vez.
- No dia, o cartão diz **É hoje!**. No dia seguinte, a contagem sai sozinha.
- **Mudar a contagem**, no mesmo compromisso, troca a figura; a lixeira para de contar, com **Desfazer**.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/scan-text.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Trazer de mensagem ou foto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/colar.webp" width="260" alt="Colar mensagem"></p>

A IA lê uma mensagem, uma foto ou um PDF e encontra as datas, os horários e os locais.
Você confere e corrige antes de guardar.
No **Adicionar**:

- **Colar mensagem**: cole uma mensagem do WhatsApp, um e-mail ou uma anotação.
- **Escolher fotos ou PDF**: prints ou fotos da galeria, ou um PDF. No app do Home Assistant no Android, vem uma foto por vez: use **Mais fotos** na revisão para juntar outras.
- **Digitalizar com IA**: abre a câmera dentro do CronologIA para fotografar um papel, mesmo escrito à mão. Dá para tirar várias páginas e usar a lanterna. Na primeira vez, o celular pede permissão de câmera. Sem https, abre a câmera do próprio celular, uma foto por vez.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/importar.png" width="260" alt="Compromissos de uma mensagem"></p>

- **Arquivo .ics**: um convite de e-mail ou a exportação de outra agenda. Fica também em **Mais › Configurações › Dados**.

Você revisa o título, a data e o horário de cada compromisso e escolhe o calendário. Se o calendário recusar algum, ele fica na janela, com o motivo. Corrigiu alguma coisa e fechou antes de adicionar? Aparece **Salvar as mudanças?**: **Salvar** adiciona os marcados, e **Descartar** sai sem adicionar.

No Novo de uma **Tarefa**, um **Remédio**, uma **Conta**, uma **Rotina** ou uma **Manutenção**, o **Trazer de mensagem ou foto** lê um item daquele tipo e preenche a janela: o prazo da tarefa; a dose, os horários e por quantos dias do remédio; o valor, o vencimento e a repetição da conta; o horário e os dias da rotina; o intervalo e a última vez da manutenção. O que a mensagem não diz fica como estava. Sem nada daquele tipo, o aviso diz, e o texto fica para você mudar.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/layers.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Modelos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/modelos.webp" width="260" alt="Uma rotina nova"></p>

Em **Adicionar**, escolha o modelo no alto, e o formulário muda:

| Modelo | O que pede | No Agora |
|---|---|---|
| **Remédio** | remédio, dose, quem toma, horários (1x, 2x, 3x, de 8 em 8 h ou à mão), quando se repete, por quanto tempo, quantos há em casa | **Remédios de hoje**, com **Tomei** |
| **Conta** | conta, valor, vencimento, se repete todo mês, todo ano ou de tempos em tempos | **Contas a pagar**, com **Paguei** |
| **Rotina** | rotina, quem faz (uma pessoa ou **Revezar**), horário (qualquer hora, manhã, tarde, noite ou num horário), quando se repete (ou **depois de feita**) | **Rotina da casa**, com o círculo de feito |
| **Manutenção** | o que fazer, a cada quanto tempo, quando foi feito pela última vez, quantos dias antes mostrar | **Manutenção da casa**, com o anel do prazo e **Feito** |

- **Repete**, no remédio e na rotina: **todo dia**, **dia sim, dia não**, **dias da semana**, **a cada N** dias, semanas, meses ou anos, todo mês (rotina) ou **só uma vez**. Por quanto tempo: uso contínuo, **por N dias** ou até uma data.
- Cada horário vira um compromisso que se repete no calendário escolhido. Prefira um calendário local, que aceita editar.
- A rotina que não foi feita no dia fica no Agora também no dia seguinte («ficou de ontem»). A de **só uma vez** continua lá, em vermelho, até você marcar, pular ou apagar (num calendário CalDAV, só até o dia seguinte).
- No calendário, os modelos aparecem com o ícone deles e, quando feitos, com o círculo verde.

O modelo fica escrito na descrição do compromisso. Por isso ele aparece no Google e no Outlook, e qualquer aparelho com o CronologIA reconhece. Dá para criar um à mão, com `#remédio`, `#conta`, `#rotina` ou `#manutenção` na primeira linha:

```
#remédio
Dose: 1 comprimido
Quem toma: Ana
Tomar em jejum
```

**Quem toma** pode ser uma pessoa do Home Assistant, outro nome ou um pet.

### Mais › Rotinas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/casa.png" width="260" alt="As rotinas"></p>

Tudo o que está cadastrado: rotinas, remédios, manutenções e contas. O **+** cria uma rotina (o **Tipo** troca), e o lápis de cada linha abre o **Editar**.

- **Agrupar por**: **Tipo**, **Quem faz**, **Cômodo** (com os cômodos ligados) ou **Repete** (Todo dia, Até uma semana, Até um mês, Mais de um mês, Uma vez). O aparelho lembra.
- **Selecionar**, ou segurar o dedo numa linha, marca vários do mesmo tipo, ou **Todos**. **Alterar** muda, deste dia em diante, quem faz (ou quem toma), os pontos e os cômodos; cada um começa em **Manter**. **Apagar** tira da agenda deste dia em diante, depois de confirmar. O que já passou fica no calendário. O **X** ou o Voltar saem da seleção.

### Período da rotina

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/periodo.webp" width="260" alt="O período"></p>

Uma rotina sem horário pode ter um período: **Manhã**, **Tarde** ou **Noite**. As listas de hoje seguem o dia: primeiro o período de agora, depois o que ficou de um que já passou, as de qualquer hora e, por fim, os que vão chegar. Uma rotina num horário entra no período dele.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/partes-do-dia.webp" width="260" alt="As partes do dia"></p>

A hora em que cada parte começa fica em **Configurações › Opções › Partes do dia**, para a casa que acorda ou janta em outro horário. A noite vai até a manhã seguinte. A Tela cheia e os botões **Manhã**, **Tarde** e **Noite** seguem a mesma escolha.

### Rotina que volta depois de feita

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/depois-de-feita.webp" width="260" alt="Depois de feita"></p>

O **Depois de feita**, em **Repete**, serve para o que conta a partir da última vez: «limpar o aquário 3 dias depois de limpo». Escolha em quantos dias volta e a **Primeira vez**.

- Na agenda fica só a próxima vez. Se não for feita, ela continua no Agora nos dias seguintes, no alto e em vermelho («atrasada há 2 dias»).
- **Feito** leva a próxima vez para hoje mais os dias, guarda o dia em «Feito em» e dá os pontos. Ela fica marcada como feita na lista de hoje («feito por Beto · volta terça»). **Desmarcar** (ou **Desfazer**) volta tudo.
- Já feita hoje, por outra pessoa ou em outro aparelho: o aviso diz quem fez, sem repetir os pontos.
- Duas pessoas podem ter a mesma rotina, com o mesmo nome: cada uma tem o seu **Feito**.
- Funciona em qualquer calendário que cria e apaga compromissos. No Google, o CronologIA cria o compromisso na próxima data e apaga o antigo. Se uma cópia ficar lá, ele a esconde ou tira (veja **Limpeza do Google**, em **Dados**).
- Ao editar, dá para mudar os dias e a próxima vez. Uma rotina que se repete por calendário não vira «Depois de feita» pela edição: crie uma nova.
- Com **Levar para o ResolvIA** ligado, ela vai para a lista com a próxima data. Concluir lá vale como Feito aqui.

No compromisso ficam `Volta: 2 dias depois de feita` e `Feito em: 25/10/2026`.

### Revezar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/revezar.webp" width="260" alt="Revezar"></p>

Para a rotina que é cada vez de uma pessoa, como lavar a louça: em **Quem faz**, toque em **Revezar** e depois nas pessoas, na ordem da vez. São duas ou mais, numa rotina que se repete.

- A vez passa quando a rotina fica **feita**, faça quem fizer. Os pontos são de quem fez.
- O **Pular**, o **Amanhã**, o **Feito em parte** e o dia em que ninguém fez não passam a vez. O **Desfazer** devolve.
- O Agora, a Tela cheia, a ficha, **Mais › Rotinas** e o Relatório dizem de quem é: «vez de Beto». No Calendário, os dias que vêm já dizem de quem vai ser cada um.
- Quem é removido sai da ordem, e a vez vai para quem vinha depois.

### Pular uma rotina

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/pular.webp" width="260" alt="A janela da rotina"></p>

Toque na rotina e escolha **Pular**, ao lado do Feito. Ela sai da lista sem pontos e sem contar como feita. A que se repete pelo calendário fica como **pulada**; a que volta depois de feita vai para a próxima data, contando de quando vencia, nunca antes de hoje. A **manutenção** também tem **Pular**, na tela dela: vai para a próxima vez, sem entrar no «Feito em». Dá para desfazer pelo aviso ou pela tela.

### Deixar para amanhã

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/amanha.webp" width="260" alt="O Pular, o Hoje e o Amanhã de uma manutenção atrasada"></p>

**Amanhã**, ao lado do **Pular**, deixa só esta vez para amanhã, no mesmo horário, sem pontos e sem entrar no «Feito em». A rotina que se repete pelo calendário não tem o **Amanhã**: a próxima já está na agenda, então é **Pular**. Numa atrasada aparece também o **Hoje**, que traz essa vez para hoje. Dá para desfazer pelo aviso.

### Feito em parte

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/rotinas-hoje.webp" width="260" alt="As rotinas de hoje"></p>

A faixa **25% · 50% · 75% · Tudo** fica acima das rotinas e começa em **Tudo**. Para uma rotina feita só em parte, escolha a porcentagem e toque em quem fez. O CronologIA pergunta o que fazer com o resto:

- **Concluir com 50%**: a rotina fica feita hoje, só com aquela parte dos pontos (50% de +20 = +10).
- **O resto amanhã**: quem fez ganha aquela parte, e a rotina aparece amanhã com «falta 50%» e os pontos que faltam, para quem terminar. As partes somam; escolher mais do que falta termina a rotina.

O que mais saber:

- A que volta depois de feita só recomeça a contar quando termina. A de dia fixo fica como «ficou de ontem» por até uma semana.
- **Pular** encerra assim mesmo, com os pontos da parte feita. Cada parte se desfaz pelo aviso, no círculo ou na janela.
- Um calendário que não deixa mudar compromissos não aceita a parte da rotina que volta depois de feita.
- Uma parte que ninguém terminou em 30 dias é esquecida.

### Pular feriados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/feriados.webp" width="260" alt="O cartão Feriados"></p>

A chave **Mais › Configurações › Opções › Feriados** vem ligada. Os feriados nacionais aparecem no **Agora** (o de hoje ou o próximo, em até 7 dias) e no **Calendário**, sem ir para os calendários do Home Assistant.

Na janela da rotina, em **Opções**, a chave **Pular feriados** faz o feriado não contar: nesse dia a rotina não aparece para fazer nem fica atrasada depois. Feita mesmo assim, aparece como feita e ganha os pontos.

Os feriados vêm da internet (a BrasilAPI) uma vez por ano. Sem internet, o CronologIA calcula as datas, também o Carnaval, a Sexta-feira Santa e o Corpus Christi, com a tabela de **Mais › Configurações › Dados › Tabelas**, que se atualiza sozinha todo dia. Com a chave **Feriados** desligada, o CronologIA não busca nada, os feriados somem, e o **Pular feriados** some da rotina; o que estava marcado volta quando você ligar de novo.

### Etiqueta de encostar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/etiqueta.webp" width="260" alt="As opções da rotina"></p>

Uma etiqueta NFC no pote do remédio ou na porta da área de serviço marca **Feito** com um toque do celular. Serve qualquer etiqueta NFC em branco, como a NTAG213.

Sem o Home Assistant, com o aplicativo CorrerIA do Android:

1. Na janela da rotina ou do remédio, abra **Opções** e toque em **Ler agora**.
2. Encoste o celular na etiqueta e segure um instante. A etiqueta em branco já sai gravada. No **Editar**, ela já fica valendo; no **Adicionar**, vale ao salvar.
3. Daí em diante, encoste o celular desbloqueado na etiqueta. O aplicativo pode estar fechado: ele marca e mostra o que foi feito.

- **Etiqueta com outra coisa gravada**: o CronologIA pergunta antes. O **Gravar por cima** apaga o que está nela.
- **NFC desligado no celular**: o **Ligar o NFC** leva ao ajuste do Android. Na volta, é só encostar.
- **Sem internet na hora**: o toque fica guardado e vai sozinho quando a internet voltar, com a hora em que você encostou. Vale também depois de semanas sem internet, e a resposta chega num aviso.
- **O que fica na etiqueta**: só um código sorteado. Quem achar a etiqueta não descobre nada da casa, e o toque só vale no celular de quem entrou no site.
- Num navegador, a opção diz que precisa do aplicativo. A etiqueta já ligada aparece, com o **Tirar**.

No Home Assistant, com o aplicativo dele:

1. Grave a etiqueta no app Home Assistant, em **Configurações > Tags**. É preciso uma vez só por etiqueta.
2. Na janela da rotina ou do remédio, abra **Opções**, toque em **Ler agora** e encoste o celular na etiqueta.
3. Na primeira vez, o celular pergunta se pode abrir a etiqueta. No iPhone, só do XS em diante a leitura funciona sem abrir nada.

Nos dois jeitos:

- **Quem encosta é quem fez**: a rotina, a dose e os pontos vão para a pessoa do celular, e ela vê o que foi marcado.
- **Remédio**: marca a dose mais perto daquela hora, a partir de 1 hora antes. Encostar de novo não marca outra dose.
- **Rotina**: marca a de hoje ou a atrasada. Se não é dia dela, a resposta diz quando é a próxima.
- Cada etiqueta é de um item: lida em outro, ela passa para ele. O **Tirar** desliga.
- A etiqueta que abria um cômodo no InventarIA, lida aqui pelo aplicativo CorrerIA, passa a ser só da rotina ou do remédio.

### O aparelho marca a rotina

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/aparelho.webp" width="260" alt="A janela Aparelho"></p>

O robô passou o aspirador, e a rotina já aparece feita. A lavadora parou, e o celular lembra de estender a roupa. Na janela da rotina, em **Opções**, toque em **Escolher** no campo **Aparelho**:

- **Marcar sozinha**: a rotina de hoje, ou a que ficou de ontem, aparece feita, com o nome do aparelho. Os pontos não vão para ninguém.
- **Lembrar depois**: a rotina só aparece no dia em que o aparelho termina, com um aviso no celular de quem faz (sem ninguém, no de todos). O **Feito** do aviso marca em nome de quem tocou. O dia em que o aparelho não trabalhou não conta como atrasado. Para uma lavadora sem dia certo, deixe a rotina em **Todo dia**.
- **Quando**: a lista traz os aparelhos do Home Assistant que dizem quando terminam (robôs, cortadores de grama, lavadoras e tomadas que medem a energia), quando abrem (portas, portões e fechaduras) e quando desligam (interruptores, luzes, ventiladores, ar-condicionado e TV).

#### A máquina que não aparece na lista

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/outro-aparelho.webp" width="260" alt="O estado que quer dizer que terminou"></p>

Toque em **Outro aparelho**: a lista passa a ser a dos sensores que dizem o estado com uma palavra que o CronologIA não conhece. Escolha a sua e, em **Terminou quando o estado é**, toque na palavra que quer dizer que acabou. São as que o aparelho já teve; se não houver nenhuma, use o aparelho uma vez e volte.

A mesma escolha aparece para a máquina que o CronologIA já conhece: em **Automático**, ele decide; a palavra que você marcar vale mais. As palavras conhecidas vêm da tabela **Estados dos aparelhos**, em **Mais › Configurações › Dados › Tabelas**.

Na tomada que mede, o campo **Ligado a partir de** diz com quantos watts o aparelho está trabalhando, e mostra quanto ele gasta agora. Ele terminou depois de 5 minutos abaixo disso. Se a rotina nunca aparece feita, o aparelho gasta parado: ponha um número maior que o de agora. Menos de 3 minutos trabalhando é só um teste. No **Editar**, a escolha vale na hora; no **Adicionar**, ao salvar. A lixeira tira o aparelho.

### Mais puladas e Esquecidas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/esquecidas.webp" width="260" alt="As Esquecidas"></p>

Dois cartões no fim de **Mais › Rotinas**, quando há alguma:

- **Mais puladas**: as rotinas puladas em 80% ou mais das vezes nos últimos 90 dias, e pelo menos 2 vezes. Só o **Pular** conta; o **Amanhã** não.
- **Esquecidas**: as paradas há pelo menos o dobro da frequência, como uma de 30 dias sem ser feita há 60. A que nunca foi feita conta desde que foi criada.

Os feriados pulados e os dias de férias não contam. Em cada linha, **Fazer hoje** traz a próxima para hoje, e **Mudar a repetição** abre o Editar.

### Manutenção da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/manutencao.webp" width="260" alt="Uma manutenção nova"></p>

Para o que se faz de tempos em tempos e conta **a partir da última vez**: trocar o filtro de água a cada 6 meses, limpar o ar-condicionado a cada 3. No calendário fica só a próxima data. **Feito** leva para hoje mais o intervalo e guarda o dia no histórico do compromisso; **Desfazer** volta.

O item aparece no Agora alguns dias antes de vencer (você escolhe quantos) e fica vermelho quando vence. **Todas as manutenções** mostra a lista inteira, com o anel de cada prazo.

### Cômodos e equipamentos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/comodos.webp" width="260" alt="O Cômodo e o Equipamento de uma manutenção"></p>

Com os cômodos e os equipamentos do InventarIA ligados no ResolvIA, a rotina, a manutenção e a tarefa podem dizer onde é.

- Dá para marcar vários cômodos; **Todos** marca tudo. A etiqueta fica na cor do cômodo; com mais de um, **Vários cômodos** ou **Todos os cômodos**. Abra o item para ver quais são.
- A manutenção e a tarefa podem ter um ou vários equipamentos (**Outro equipamento**). Aí o cômodo é o deles. A lista mostra os 10 primeiros, e o **Ver mais** traz o resto.
- Com a área **Bens** do InventarIA (casa, terreno, carro), a janela pergunta primeiro: **Nenhum**, o de início; **Casa**, com os cômodos e os equipamentos; ou **Bens**, com os bens, sem cômodo. O Bens não aparece como um cômodo nem no **Todos**.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/pill.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Remédios de hoje

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/remedios-hoje.webp" width="260" alt="Os remédios de hoje"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/remedio.png" width="260" alt="Um remédio novo"></p>

Fica no topo do Agora, por pessoa: o horário, o remédio, a dose e o botão **Tomei** (para outra pessoa ou um pet, **Tomado**). A dose da hora fica destacada, e a que passou do tempo, vermelha.

- Tomada, a dose sai da lista. **Tomados (n)** mostra as tomadas, com o horário e quem marcou; tocar no ✓ desfaz.
- **Pular**, na tela do remédio: a dose não fica atrasada, não avisa e sai da conta do dia. Em **Tomados (n)** ela tem a marca amarela, e tocar nela desfaz.
- A marcação vale para todos os aparelhos na hora.
- **Informações médicas**, na ficha e no cadastro: a IA diz para que serve, como tomar ou dar, os efeitos colaterais, os cuidados e o que não misturar, com o perfil, a idade, a dose e os horários. Mudou o nome para o de outro remédio, ou quem toma? Elas saem da janela: aparecem as que já estavam guardadas daquele remédio para aquela pessoa ou pet ou, se não houver, o **Buscar com a IA**. Se só a dose mudou no nome, elas ficam.
- **A idade nas informações médicas** vem do **Nascimento**, em **Mais › Família**, na janela da pessoa ou do pet. Sem a data, a IA responde sem saber a idade. Se as informações já estavam guardadas, toque em **Atualizar com a IA** depois de preencher.
- **O que vai para a IA** quando você busca: o remédio, a dose, os horários, de quanto em quanto tempo ele se repete, as observações, o perfil e a idade. Abaixo de 2 anos, a idade vai em meses. O nome e a data de nascimento de quem toma não vão.
- **Informações médicas sem dono**: as guardadas sem dizer de quem são aparecem só na ficha das pessoas, com um aviso e o botão **Buscar para** e o nome de quem toma. Num pet, não aparecem. O **Salvar** não dá dono a elas: a pessoa só passa a ter as dela quando busca.

### Quanto resta do remédio

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/quanto-resta.webp" width="260" alt="Tenho em casa"></p>

No remédio, em **Opções**, escreva em **Tenho em casa** quantos comprimidos, cápsulas, gotas ou ml há na caixa. Cada dose tomada desconta o que a **Dose** diz («2 cápsulas», «meio comprimido»). Se a dose só diz a força («50 mg»), preencha também **Quantos vão em cada dose**.

- Com 5 dias ou menos, o remédio aparece em **Remédios acabando**: «Acaba em 5 dias», «Acaba amanhã», «Acabou».
- **Comprei mais** soma o que você comprou. Desfazer o **Tomei** devolve a dose. O **Pular** não desconta.
- Os horários do mesmo remédio, da mesma pessoa, descontam da mesma caixa. Para parar de contar, apague o número.
- **Pôr na lista** põe o remédio na lista de compras do EconomIA, e o mesmo botão tira. Ligue lá os **Remédios e limpeza do CronologIA**, nas Opções, em Reposição. Só o nome do remédio vai: quem toma, a dose e quanto resta ficam aqui.

**Remédios no EconomIA**: com a mesma chave, o EconomIA escolhe um remédio daqui para a **Reposição** dele. Vão só o nome, a dose e quantas vezes ele aparece; quem toma, não.

### Remédios da viagem

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/remedios-viagem.webp" width="260" alt="O cartão Família"></p>

Ligue em **Mais › Configurações › Opções › Família**. Num compromisso de dois dias ou mais, ou nos **Dias fora** de **Mais › Família**, **Remédios da viagem** mostra o que levar:

- **Quem vai**: as pessoas e os pets que tomam remédio. Começa com a pessoa do calendário; se ela não toma nada, ou o calendário não tem dono, com todos.
- **Reserva**: os dias a mais, se a volta atrasar. Começa em 2 dias; **Outro** vai até 30.
- A conta é a das doses da agenda, uma por uma, da saída até a volta. Se a dose não diz a quantidade («50 mg»), aparecem só as doses; com 2 ou mais em **Quantos vão em cada dose**, também as unidades.
- **Em casa na saída** é o que há no **Tenho em casa**, menos o que se toma até lá. Em vermelho, quantos faltam até a volta, com a reserva. **Pôr na lista** vale aqui também.
- **De vez em quando: leve também**: o que alguém tomou uma vez ou outra nos últimos 90 dias. Não tem conta.
- Toque no remédio que já foi para a mala. Se depois a viagem ou a reserva aumentar, ele volta a aparecer sem a marca.
- **Copiar a lista** copia o texto, para mandar a alguém.

Tudo fica guardado com a viagem para todos, até uma semana depois da volta. Com **Visita** na Tela cheia, o botão some. Leve também a receita de cada remédio: a [Anvisa](https://www.gov.br/anvisa/pt-br/assuntos/paf/cruzeiros/dicas-de-saude) recomenda viajar com ela.

### Levar para o médico

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/medico.webp" width="260" alt="Levar para o médico"></p>

Em **Rotinas › Remédios**, no fim da lista, **Levar para o médico** monta uma folha em PDF de uma pessoa ou de um pet:

- **Em uso**: cada remédio com a dose, os horários, a repetição, as observações e, quando o CronologIA viu começar, desde quando.
- **Doses tomadas**: quantas das previstas foram marcadas no período. A que ninguém marcou conta como não tomada.
- **Parou no período**: o que a pessoa tomava e não toma mais. Se a dose mudou, a de antes aparece aqui.
- **Período**: 30 dias, 3 meses, 6 meses, 1 ano ou **Outro**. As doses contam desde quando o CronologIA guarda as marcas, e a janela diz o dia.
- **Receitas**: as dos **Anexos** dos remédios, cada uma no seu arquivo.

A folha só sai quando alguém baixa: ela não vai para a IA nem para o CorrerIA. Se um calendário não responder, a janela e a folha dizem qual faltou.

### Avisos de remédio no celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/avisos-remedio.webp" width="260" alt="Os avisos de remédio"></p>

Em **Configurações › Opções**, no cartão **Avisos de remédio no celular**, ligue **Avisar no celular** (numa instalação nova, começa desligado):

- **Na hora** de cada dose, o celular de quem toma recebe um aviso com **Tomei** e **Adiar**. Quando a dose é marcada, o aviso some dos celulares. Se nenhum celular recebe (o Home Assistant reiniciando), ele tenta de novo a cada minuto, por 30 minutos.
- **Se não tomar** (15 min, 30 min, 1 hora ou, em **Outro**, até um dia depois), avisa de novo, também para **Quem cuida**.
- **Adiar por**: em quanto tempo o aviso volta depois de um toque em **Adiar**.
- Quem não tem celular, como uma criança ou o gato, avisa já na hora a pessoa escolhida nos **Avisos no celular** dele, em **Mais › Família**, ou **Quem cuida**.
- **Tocar no silencioso**, em **Opções**, na janela do remédio, começa desligado. Se ninguém marcar **Tomei**, o aviso seguinte toca alto, como um despertador, também no celular de quem cuida: o do atraso, o do **Adiar** ou, com o atraso em **Não**, um 30 minutos depois da dose. No iPhone, ele toca também no Não Perturbe, com a permissão de **Avisos críticos**. No Android, toca pelo volume do despertador; para passar pelo Não Perturbe, libere o canal **alarm_stream** nas notificações do app Home Assistant.
- **Testar no celular de Ana**, na janela da pessoa, e **Testar no meu celular**, no fim do cartão, mandam um aviso igual ao de verdade. Tocar num botão dele confirma que chegou ao CronologIA.

Os avisos vão para os celulares ligados a cada pessoa no Home Assistant, em **Configurações > Pessoas**. Um rastreador do roteador não é celular. Cada remédio pode ficar sem aviso, no formulário.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/paperclip.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Anexos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/anexos.webp" width="260" alt="Os Anexos"></p>

No **Adicionar** e no **Editar** de uma **conta**, de uma **manutenção** ou de um **remédio**, a seção **Anexos** guarda arquivos:

- na conta, o **Boleto**, a **Fatura** e o **Comprovante**;
- na manutenção, a **Nota**, o **Laudo**, a **Garantia** e o **Manual**;
- no remédio, a **Receita** e a **Bula**. Num remédio com vários horários, a receita aparece em todos.

Escolha o que é, depois **Escolher arquivo** ou **Tirar foto**. Vale PDF, JPG, PNG ou WebP, até 15 MB cada e até 6 por item. Rotina, tarefa e compromisso comum não têm anexos.

- No **Adicionar**, os arquivos vão junto quando você salva. No **Editar**, entram na hora. Mudar o item de calendário leva os anexos.
- Cada arquivo tem **Baixar** e **Apagar**, que pergunta antes. Apagar o item apaga os anexos dele. Se o item for apagado fora do CronologIA, os anexos saem depois de 30 dias.
- **Ler com a IA**, com o **Usar IA** ligado, sugere: o valor, o vencimento e a repetição da conta; o intervalo e a última vez da manutenção; a dose e por quanto tempo do remédio. Nada vem marcado: você marca o que usar, e o **Usar** abre o **Editar**, para conferir e salvar. A garantia e a validade da receita viram um **lembrete** no dia, se você marcar. Número de série, IMEI, telefone, CPF, cartão, conta bancária e a linha do boleto ficam de fora.
- Depois do **Paguei** de uma conta do calendário, o CronologIA pergunta: **Quer anexar o comprovante?** **Agora não** pula.
- **Mandar ao Gemini Notebook** aparece quando o CorrerIA está conectado a ele. O anexo mostra **Na fila**, **Enviado em 13/12** ou o erro. Receita e bula são dados de saúde: só vão com **Mais › Configurações › Opções › Anexos › Permitir mandar receitas ao Gemini Notebook** (vem desligada).
- Os anexos vão no ZIP do Exportar e do backup e voltam no Importar e no Restaurar. Um backup sem a pasta deixa os de agora. O CorrerIA vê só os nomes, nunca o que está escrito neles.
- A receita vale para todos os horários do remédio. Se você apaga um horário, ela fica com os outros.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/users.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Família

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/familia.webp" width="260" alt="A Família"></p>

**Mais › Família** traz as **Pessoas e pets**. O **+** abre a **Nova pessoa ou pet**, e um toque na linha abre a janela da pessoa:

- **Tipo** e **Perfil**: mulher, homem, criança, cachorro, gato ou outro pet.
- **Nascimento**: pode ficar em **Sem data**. Com a data, a IA explica os remédios pela idade da pessoa ou do pet, e as **Vacinas** mostram as doses de cada idade. Na **Conversa**, a IA só vê a data e a idade quando você pergunta das pessoas, dos remédios ou das vacinas.
- **Calendário**: um compromisso dela vai para ele, no **De quem** do Adicionar e pelo CorrerIA («jantar às 21h10 para a Ana»). Sem escolha, vale o calendário com o nome da pessoa, como «Pessoal (Ana)».
- **Avisos no celular**: quem não tem celular avisa **Quem cuida** ou uma pessoa.
- **Cor**: aparece no avatar, nos botões de pessoa e no placar. Sem escolha, vale a cor do calendário da pessoa ou a próxima cor livre. O ResolvIA e o MemorIA usam as mesmas cores.
- **Alergias**: o que a pessoa não pode comer: leite, lactose, glúten, ovo, amendoim, castanhas, soja, peixe, frutos do mar, gergelim ou o que você escrever em **Outra**, separado por vírgula. O EconomIA avisa na lista de compras. Um pet não tem esse campo. As alergias não vão para a internet; a IA da Conversa só as vê quando você pergunta das pessoas.

**Apagar** só aparece para quem foi adicionado aqui. No mesmo lugar ficam os **Dias fora** e, com as opções ligadas, as vacinas, as medidas, os documentos e os carros.

### Modo férias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/ferias.webp" width="260" alt="Os Dias fora"></p>

Em **Mais › Família**, no cartão **Dias fora**, ligue **Ninguém em casa** e escolha de quando até quando. A chave **De férias** só troca o nome que aparece no Agora. Nesses dias:

- As **rotinas**, as **tarefas do ResolvIA**, a **manutenção da casa** e os **deméritos** ficam pausados: saem do Agora, das listas do dia e do calendário. Em **Rotinas**, ficam em **Pausadas (n)**. Os **Pontos avulsos** somem até as férias acabarem.
- Os **remédios** continuam, com os avisos no celular.
- O Agora mostra o cartão das férias: até quando, em que dia estão, o que fica pausado e **Encerrar férias**.
- Na volta, nada aparece como atrasado por causa dos dias fora.

**No Google** e em outros calendários de fora, que avisam sozinhos, as férias mudam os compromissos de verdade. Cada rotina ou manutenção que se repete termina no dia antes e recomeça no primeiro dia dela depois da volta; o que vence nas férias vai para o dia da volta. Ao encerrar, cancelar ou mudar as datas, o CronologIA traz de volta os dias que deixaram de ser de férias. Fica de fora a rotina que se repete um número de vezes («10 vezes»), e o calendário local do Home Assistant não muda. A série nova é outro compromisso: uma mudança feita à mão num dia só da antiga não passa para ela. Nada sai antes de o novo aparecer no calendário: por alguns minutos, os dois podem estar lá. Se o calendário não deixar tirar o de antes, o Agora diz «ficou em dois dias» e qual apagar, e o CronologIA continua tentando. O CronologIA só apaga do calendário o que ele mesmo criou ou mudou de dia. Quando não tem certeza de qual é o dele, ele não mexe em nenhum, e o Agora diz o que ficou e em que dia.

### Voos nas férias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/voos.webp" width="260" alt="O cartão Voos"></p>

No cartão **Dias fora**, cadastre os códigos dos voos (por exemplo, `LA3021` ou `G31234`), com a data e, se quiser, uma observação. Precisa de uma chave grátis da **AirLabs**, em **Mais › Configurações › Integrações › Voos (AirLabs)**. O cartão mostra quantas consultas o seu plano dá por mês e quantas faltam, pelo que a AirLabs diz. Só quem administra põe, troca ou apaga a chave, que fica só no Home Assistant.

Da véspera ao dia seguinte, o cartão das férias no **Agora** mostra a situação, o horário, o atraso, o terminal e o portão. O celular avisa num atraso de 10 minutos ou mais, na mudança de portão e no cancelamento. Dá também para perguntar pelo CorrerIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/shield.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Vacinas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/vacinas.webp" width="260" alt="As vacinas"></p>

A lista de vacinas de cada pessoa e de cada pet, com o que falta e as próximas. Começa desligada.

1. Ligue **Mais › Configurações › Opções › Família › Vacinas**.
2. Abra **Mais › Família › Vacinas** e toque na pessoa.
3. Se faltar a data, toque em **Preencher o nascimento**, escolha o **Nascimento** e salve. As vacinas da idade aparecem. A data fica na janela da pessoa, em **Mais › Família**.
4. Marque as que ela já tomou: uma a uma, com **Já tomou todas** ou com **Ler a caderneta com IA**.

- **Confira na caderneta** tem as que já passaram da idade e não estão marcadas. O toque na dose abre **Quando tomou**, com **Hoje**, **Ontem** e **Outra data**, e também **Tomou, sem o dia** e **Não precisa**.
- **Próximas** tem as doses com a data. **Pôr na agenda** abre o compromisso já preenchido, e você escolhe a hora e o lugar.
- **Tomadas** tem as marcadas. O toque troca o dia ou desmarca.
- **Outra vacina** põe na lista uma que não está nela, como a V10 do cachorro ou a de herpes-zóster.
- **Ler a caderneta com IA** precisa da IA ligada. A foto vai para a IA escolhida e não fica guardada. Confira cada dose antes de marcar: a IA pode errar uma data escrita à mão.
- O **Agora** mostra quem tem vacina atrasada ou nas próximas duas semanas. Quem nunca marcou nenhuma dose não aparece ali. A atrasada aparece também no CorrerIA: no **Hoje nos módulos** e nos quadros **Agenda de hoje** e **Atenção agora**. Com a **Visita**, some.
- **Avisar das vacinas no celular** manda um aviso antes de cada dose. Escolha em **Quanto antes** e em **Horário**. Vai para o celular da pessoa ou, sem celular, para o de quem cuida.

As idades e os intervalos são os do [calendário nacional de vacinação](https://www.gov.br/saude/pt-br/vacinacao/publicacoes/instrucao-normativa-que-instrui-o-calendario-nacional-de-vacinacao-2026.pdf), do Ministério da Saúde. Quando ele muda, a tabela nova chega sozinha, uma vez por dia, sem atualizar o CronologIA. Em **Mais › Configurações › Dados › Tabelas**, você vê de quando ela é e busca na hora com **Atualizar agora**. A dose de daqui a mais de 12 anos não aparece. A lista não vale para gestante, povos indígenas, profissional de saúde nem quem tem doença crônica, que têm outras vacinas. A da raiva, para cão e gato, é uma por ano. O posto, o médico ou o veterinário decide a dose e a data.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/thermometer.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Peso, pressão e febre

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/medidas.webp" width="260" alt="As medidas"></p>

As medidas de cada pessoa e de cada pet, com o gráfico. Começa desligado, em **Mais › Configurações › Opções › Família**.

- **Anotar medida**, no cartão do **Agora**: a pessoa, a medida (**Peso**, **Pressão** ou **Temperatura**), o número, o dia e a hora. Na pressão, 12 e 8 valem 120 e 80.
- Um toque na pessoa, no **Agora** ou em **Mais › Família**, abre as medidas dela: a última, o gráfico e a lista. O **Período** vai de 30 dias a **Tudo**, e o **Outro** aceita quantos dias, semanas, meses ou anos você quiser. Um toque numa linha da lista muda ou apaga a medida.
- A linha tracejada no gráfico é o dia em que um remédio começou. Só aparece o começo que o CronologIA viu.
- **Levar para o médico** monta o PDF com os remédios e as medidas do período.
- O CronologIA mostra os números e não diz se estão bons ou ruins. Quem avalia é o médico ou o veterinário.
- O cartão do **Agora** mostra as medidas dos últimos 60 dias. Na Tela cheia, ele não aparece.

### As medidas que chegam sozinhas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/sensores-medidas.webp" width="260" alt="Os sensores de uma pessoa"></p>

Com **Trazer do celular ou da balança**, embaixo de **Peso, pressão e febre**, a medida entra sem ninguém digitar. Você escolhe qual sensor da casa vale para cada pessoa e pet:

1. Toque no nome da pessoa. Se o CronologIA achar os sensores no celular dela, toque em **Usar as sugestões**.
2. Para escolher outro, toque em **Escolher** ou **Mudar**. A lista mostra o nome e o valor de agora de cada sensor que serve. **Nenhum** tira.

A pressão só entra com a máxima e a mínima. Se um sensor sair do Home Assistant, a linha da pessoa pede para escolher de novo.

O celular ainda não aparece na lista? Ligue os sensores nele:

1. No celular de cada pessoa, no app Home Assistant, abra **Configurações > Aplicativo complementar**.
2. No Android, abra **Gerenciar sensores**. No iPhone, abra **Sensores > Apple Health**.
3. Ligue o peso, as duas pressões e a temperatura do corpo, e deixe o app ler os dados do Saúde.

**Sem o Home Assistant**, quem manda é o aplicativo CorrerIA, no Android 14 ou mais novo: no celular, abra **A sua conta › Este celular › Escolher o que os módulos usam** e ligue **Peso, pressão e febre**. A primeira medida pode levar até 1 hora. Depois, escolha os sensores aqui do mesmo jeito.

O sensor manda só a última medida, então as de antes não vêm. O iPhone e a balança não dizem de que dia é a medida: a primeira que chega não entra na lista. As que vieram de um sensor têm o ícone do celular. A lista dos sensores do celular está na [documentação do aplicativo](https://companion.home-assistant.io/docs/core/sensors/).

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/moon.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;A noite

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/noite.webp" width="260" alt="Os sensores do sono"></p>

O **Agora** mostra quanto cada pessoa dormiu e de que horas a que horas, pelo relógio, pela pulseira ou pelo celular ligado ao Home Assistant. O toque abre a ficha com o que o aparelho mediu: o sono profundo, leve e REM, o tempo acordado, os batimentos em repouso, a oxigenação e a respiração. Só a noite que acabou hoje aparece.

1. No Home Assistant, configure o que mede o sono: a integração do relógio ou da pulseira (como a **Google Health**) ou, no celular, os sensores do sono do app Home Assistant.
2. Aqui, ligue **Mais › Configurações › Integrações › Sono › A noite no Agora** (vem desligado).
3. Toque no nome da pessoa e em **Usar as sugestões**, ou escolha o sensor de cada campo. Basta o **Quanto dormiu**, ou as duas horas. Quem fica sem nenhum sensor não aparece no cartão.

O sono de cada pessoa só aparece no CronologIA: não vai para a IA, para o CorrerIA nem para os outros módulos.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/file.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Documentos que vencem

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/documentos.webp" width="260" alt="Os documentos"></p>

A validade dos documentos de cada pessoa e de cada pet. Começa desligado.

1. Ligue **Mais › Configurações › Opções › Família › Documentos que vencem**.
2. Abra **Mais › Família › Documentos que vencem**, toque na pessoa e em **Novo documento**.
3. Escolha o documento e a data em **Vence em**. Para ir mais depressa até o ano, toque no mês e depois no ano.

- O visto, o seguro e o **Outro** têm um nome, como «Seguro do carro». O CronologIA não pede o número de nenhum documento.
- **Não vence** serve para a identidade de quem não precisa renovar.
- **Anexos** guarda a foto ou o PDF, até 6 arquivos por documento. Eles ficam no CronologIA e nos backups dele. Não vão para a IA, para o Gemini Notebook nem para os outros módulos.
- O **Agora** mostra o que venceu ou vence em até 30 dias. A Tela cheia não tem esse cartão. O que já venceu aparece também no CorrerIA: no **Hoje nos módulos** e nos quadros **Agenda de hoje** e **Atenção agora**. Com a **Visita**, some.
- **Avisar dos documentos no celular** manda um aviso antes de cada documento vencer. Em **Quanto antes**, marque um ou mais, como **6 meses** para o passaporte e **No dia**; em **Horário**, a hora. Vai para o celular da pessoa ou, sem celular, para o de quem cuida.
- **Nas Férias**: com um voo marcado, o cartão mostra em vermelho o passaporte ou o visto que vence antes do voo ou da volta. Alguns países pedem mais meses de validade: confira a regra do país.
- Ao apagar um documento, as fotos dele saem um dia depois. Até lá, o **Desfazer** traz tudo de volta.

O passaporte não se prorroga: pede-se um novo, segundo a [Polícia Federal](https://www.gov.br/pf/pt-br/assuntos/passaporte/ajuda/duvidas_/caderneta/caderneta-validade-do-passaporte). O prazo da habilitação é com o Detran do seu estado.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/car.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O carro pelos quilômetros

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/carro.webp" width="260" alt="Um carro novo"></p>

A troca de óleo, os pneus e a revisão vencem pelo tempo ou pelos quilômetros, o que vier primeiro. Começa desligado.

1. Ligue **Carro pelos quilômetros** em **Mais › Configurações › Opções › Família**.
2. Em **Mais › Família › Carros**, toque em **Novo carro**: o nome, os quilômetros do painel e quanto ele anda por mês.
3. Crie a manutenção (**Adicionar › Manutenção**). Em **Quilômetros**, escolha de quantos em quantos e o carro.

- **Anotar os quilômetros**: toque no carro, escreva o número do painel e o dia. Com 14 dias ou mais entre duas leituras, o CronologIA passa a usar o que o carro anda de verdade. O número não pode ser menor que o de um dia antes.
- O dia da manutenção muda sozinho no calendário quando o carro anda mais ou menos. Se você escolher outro dia, ele fica até o **Feito**.
- **Feito** pergunta os quilômetros do painel. Com **Não sei**, vale a conta do CronologIA.
- A ficha e a janela do carro dizem de quando é a última leitura. Os quilômetros de hoje são uma conta: confira no painel.
- Depois de 30 dias sem leitura, o **Agora** pergunta quantos quilômetros o carro tem. Na Tela cheia, não.
- **Ligado ao Home Assistant**: se o carro tem lá um sensor do total de quilômetros (o hodômetro), escolha-o no cadastro. O CronologIA lê o painel sozinho.
- Pelo CorrerIA: «abasteci, o carro está com 45.230».
- **Vendeu o carro?** Apague-o em **Carros** ou peça pelo CorrerIA. Quem apagou sem querer pode pedir na conversa, em até 30 dias, que ele volte com as leituras.
- O InventarIA mostra os quilômetros e as manutenções na ficha do carro, quando o nome é o mesmo nos dois módulos.

A ideia de contar os dois veio do [LubeLogger](https://docs.lubelogger.com/Records/Reminders).

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/house.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O dia da diarista

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/diarista.webp" width="260" alt="O Dia da diarista"></p>

Na véspera e no dia em que a diarista vem, um cartão no **Agora** traz a mensagem pronta. Começa desligado.

1. Ligue **Mais › Configurações › Opções › Dia da diarista › Preparar a mensagem**.
2. Ponha a visita na agenda, com «Diarista» no título. Se na sua agenda ela tem outro nome, escreva em **Nome na agenda**.
3. Escreva o **WhatsApp da diarista**, com o DDD; o de outro país, com o + e o código dele. Sem o número, o WhatsApp pergunta para quem mandar.

O cartão diz por onde começar (os cômodos com rotina atrasada ou manutenção vencida) e o que falta comprar.

- **Mandar no WhatsApp** abre a conversa com o texto escrito. O CronologIA não manda nada sozinho.
- **Avisar na véspera** manda um aviso, com o mesmo botão, para o celular de quem tem o compromisso na agenda. Escolha a hora em **Horário**.
- **Pôr o pagamento no GerencIA** cria a conta com o **Valor do dia**, no dia da visita. Precisa da integração com o GerencIA.
- **O que falta comprar** vem do EconomIA. Ligue lá os **Remédios e limpeza do CronologIA**, nas Opções, em Reposição.

**Guia do eSocial**: quem trabalha na mesma casa mais dias por semana do que a lei deixa para uma diarista é empregado doméstico. A guia do mês vence no mês seguinte, no dia que o cartão mostra. Quantos dias a lei deixa, o dia da guia e o que acontece quando ele não é útil vêm da tabela **Guia do eSocial**, que o CronologIA busca todo dia: veja o dia dela em **Mais › Configurações › Dados › Tabelas**, com o **Atualizar agora**. Paga em outro dia? Escreva em **Vencimento da guia do eSocial**. O CronologIA conta os dias na agenda. Quando passam do que a lei deixa, em pelo menos 2 semanas do mês, o cartão mostra a guia 7 dias antes de vencer. **Já paguei** tira o aviso.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/bell.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Avisos da agenda no celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/avisar-antes.webp" width="260" alt="Avisar antes"></p>

- **Avisar antes**: na janela de um compromisso, escolha **10 minutos**, **1 hora**, **1 dia** ou, em **Outro**, até 600 minutos, 72 horas ou 30 dias. O aviso traz o nome, a hora e o local. O compromisso de dia todo avisa às 9h: **No dia**, **1 dia** antes ou os dias que você escrever em **Outro**.
- **Quem recebe**: a pessoa do calendário (em **Mais › Família**). Num calendário sem pessoa, todos que têm celular ligado no Home Assistant. Quem não tem celular avisa no de quem cuida.
- Num compromisso que se repete, o aviso vale para todos os dias. Ao editar **Só este**, muda só o daquele dia. Mover ou trocar de calendário leva o aviso junto. Nada é escrito no compromisso.
- Um aviso escolhido depois da hora dele não toca ao salvar.
- **Avisar quando outra pessoa mudar**: em **Configurações › Opções › Avisos da agenda no celular**, começa desligado. Quando alguém adiciona, muda ou apaga pelo CronologIA, ou pelo CorrerIA, um compromisso no calendário de outra pessoa, ela recebe «Ana mudou Dentista», com o horário de antes e o novo. Várias mudanças seguidas chegam num aviso só.
- **Bate com**: no Adicionar e no Editar, embaixo do horário, aparece o outro compromisso do mesmo calendário na mesma hora.
- O calendário do Google ou do Outlook pode já avisar no celular pelo aplicativo dele. Na primeira vez que você escolhe um aviso num calendário, o CronologIA pergunta: em **Já avisa**, o **Avisar antes** some daquele calendário, e o aviso não chega em dobro. A resposta fica em **Mais › Calendários**: toque no calendário e use **Já avisa no celular**.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/ja-avisa.webp" width="260" alt="A chave Já avisa no celular"></p>

### A hora de sair

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/hora-de-sair.webp" width="260" alt="A Hora de sair"></p>

O celular avisa a hora de sair de casa para um compromisso com **Local**, com o trânsito daquele momento. Começa desligado.

1. No **EconomIA**, em **Mais › Configurações › Integrações › Mais fontes de preço**, ponha a chave grátis do **TomTom**, sem cartão, e ligue **Hora de sair do CronologIA**. Quem já tem a chave do **Google Places** pode usar a dela: a mesma opção está lá.
2. Aqui, ligue **Mais › Configurações › Integrações › Hora de sair**.
3. No compromisso, preencha o **Local** e escolha em **Avisar a hora de sair, para chegar**: **Na hora**, **10 min antes**, **2 h antes** ou, em **Outro**, até 12 horas antes.

- Embaixo da escolha aparece o lugar achado. O TomTom acha pelo endereço; o Google, também pelo nome do lugar. Se for outro, escreva no **Local** a rua, o número e a cidade.
- Meia hora antes de sair, a contagem aparece na tela bloqueada, no iPhone com iOS 17.2 e no Android 16 ou mais novos. Nos outros, chega um aviso comum. Se o trânsito muda, ela muda calada; se piora 5 minutos ou mais, toca de novo.
- Na hora de sair, o aviso toca, com o botão **Abrir o mapa**. Com um voo acompanhado no mesmo dia, que sai até 8 horas depois do começo do compromisso, traz o horário, o terminal e o portão.
- Recebe a pessoa do calendário; num calendário sem dono, todos. Vale também nos calendários do Google e do Outlook.
- A conta sai de casa, de carro: nos dias marcados em **Dias fora**, não avisa. O compromisso de dia todo e a reunião pela internet também não têm o aviso.
- Se o endereço não for achado, ou o trânsito não vier até uma hora antes de chegar, o celular avisa que não conseguiu, sem inventar uma hora.

**O que vai para o TomTom ou para o Google**: só o texto do **Local** e o endereço da casa, pelo EconomIA. O nome do compromisso e de quem ele é não saem daqui. Cada compromisso usa até 10 consultas, e o EconomIA para antes do limite grátis do mês.

### O tempo na agenda

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/tempo.webp" width="260" alt="O cartão Tempo"></p>

Em **Mais › Configurações › Integrações › Tempo**. Tudo começa desligado.

- **Mostrar o tempo nos compromissos**: a linha mostra a hora em que a chuva começa e a temperatura, como **Chuva às 16h · 27°**. Usa a previsão do tempo do Home Assistant. Sem a previsão da hora, vale a do dia: **Chuva no dia · 18° a 27°**. A ficha mostra também a chance de chuva. O compromisso de dia todo só tem o tempo na ficha.
- Ficam sem o tempo as reuniões pela internet (um link no **Local**), os remédios, as rotinas, as contas e os **Dias fora**.
- **Avisar na véspera se vai chover**: no **Horário** que você escolher, cada pessoa recebe no celular os compromissos de amanhã com chuva, num aviso só. No calendário da casa, todos recebem. Conta como chuva a chance de 50% ou mais.
- **Avisos de tempestade**: escolha o estado e a região. O CronologIA lê os avisos do INMET sozinho e manda **Perigo** e **Grande Perigo** para o celular de todos, uma vez cada um. O que começa em mais de 3 horas espera o **Não avisar entre** acabar. No alto do **Agora**, o aviso fica até acabar, com o texto e o link do INMET. No CorrerIA, ele aparece no **Hoje nos módulos** e na **Ronda do dia**. O **Perigo Potencial** não aparece.
- **Alertas da Defesa Civil**: aparece depois da região. Escolha a cidade, e os alertas altos e extremos dela chegam no celular de todos: tempestade, vendaval, inundação, deslizamento, onda de calor e outros. No alto do **Agora**, o alerta fica até acabar, com o que fazer. O que só prorroga um alerta que ainda vale não toca de novo.
- **Não avisar entre**: as horas em que a casa dorme. O urgente passa sempre. Com o CorrerIA ligado, vale o de lá, em **Configurações › Opções › Avisos**.
- **Mais opções › Ler os avisos a cada**: de 15 minutos a 6 horas. O cartão mostra quanto isso gasta de internet por dia, porque a lista da Defesa Civil é grande. Numa internet de celular ou por antena, um tempo maior gasta menos, e o aviso pode demorar esse tempo para chegar.

A região é a do IBGE (mesorregião). O CronologIA só baixa as listas públicas de avisos: a sua região e a sua cidade não vão para o INMET nem para a Defesa Civil. A lista de cidades vem do IBGE, que recebe só o estado e o código da cidade. Fontes: [INMET](https://avisos.inmet.gov.br) e [Defesa Civil](https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil).

> A lista da Defesa Civil é grande: uns 15 MB a cada leitura. Numa internet com limite de dados, deixe desligada.

Se o INMET ou a Defesa Civil ficar mais de 6 horas sem responder, o **Agora** avisa que os avisos não estão chegando, e desde quando. Se a lista mudar de formato, o aviso sai em 1 hora. A previsão e a outra lista continuam. O cartão **Tempo** diz o mesmo embaixo da cidade.

O nome de cada desastre vem do próprio alerta. O CronologIA troca o nome técnico pelo de todo dia; um tipo novo aparece com o nome que a Defesa Civil usou.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/trophy.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Recompensas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/recompensas.png" width="260" alt="As recompensas"></p>

Um placar para quem faz mais em casa, na aba **Recompensas**. Ligue **Configurações › Opções › Placar › Usar recompensas** e escolha quem participa. Desligado, somem o placar, a **Pontuação** do Mais, os deméritos e os pontos das rotinas e das manutenções; ligado de novo, volta tudo, com as mesmas pessoas.

- **Pontos nas tarefas**: a **Rotina** e a **Manutenção** têm o campo **Pontos para quem fizer** (5, 10, 20, 30, 50 ou outro valor).
- **Quem fez ganha**: ao marcar **Feito**, os pontos vão para quem está usando o CronologIA. Se foi outra pessoa, o aviso oferece **Foi Ana**. Num aparelho sem usuário conhecido, o CronologIA pergunta **Quem fez?**. **Todos** dá os pontos inteiros a cada pessoa do placar.
- **Marcar por outras pessoas** (desligado de início): cada rotina e manutenção ganha as iniciais de quem participa, e um toque marca como feito por aquela pessoa.
- **Placar**: os pontos de cada um no período, quem está na frente e quantos dias faltam para fechar.
- **Prêmio do período**: toque em **Definir** e escolha **O mesmo para todos** (quem somar mais pontos leva) ou **Um para cada pessoa** («Se Beto vencer: jantar fora»). Dá para deixar já o do próximo período. O empate fica registrado como empate.
- **Pontos avulsos**: para o que não está na agenda, como «lavou o carro, +20».

### Fechamento e Histórico

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/historico.webp" width="260" alt="O Histórico"></p>

O período fecha **toda semana** (no dia em que a semana começa), **a cada 15 dias**, **todo mês** ou **Outro**: até 365 dias, 52 semanas, 24 meses ou 2 anos. O resultado vai para o **Histórico** e, com a opção ligada, para o celular de quem participa. Trocar o período recomeça a contagem no de agora, sem apagar os pontos.

O **Histórico** traz os períodos que já fecharam, com quem venceu, o placar e o prêmio; **Ver mais** mostra os de antes. O presente, à direita, marca o prêmio como entregue; de novo, desfaz. Toque num período para ver o extrato dele, que fica guardado para sempre.

### Extrato

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/extrato.webp" width="260" alt="O Extrato"></p>

Tudo o que mexeu nos pontos no período de agora, do mais novo para o mais antigo, por dia: quem ganhou, quem marcou, os deméritos, o que foi desmarcado e o que veio do ResolvIA, do CorrerIA ou de uma automação.

O **×** (**Tirar do placar**) tira aqueles pontos; num demérito, os pontos voltam. O aviso tem o **Desfazer**, e a retirada vira uma linha nova. A tarefa continua marcada como feita. Para dar os pontos a outra pessoa, desmarque e marque de novo por ela.

### Deméritos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/demeritos.webp" width="260" alt="A Pontuação"></p>

A lista do que tira pontos, como «Toalha molhada na cama −5». Ela se monta em **Mais › Pontuação**: o **+** abre o **Novo demérito**, e um toque num deles muda os pontos ou apaga. A mesma tela mostra em **Valem pontos** as rotinas, as manutenções e os remédios que dão pontos.

Quando acontecer, na aba Recompensas, toque na inicial de quem foi, ou em **Todos**: desconta na hora, com **Desfazer**. O placar pode ficar negativo.

### As opções do placar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/placar.webp" width="260" alt="O cartão Placar"></p>

No mesmo cartão **Placar**:

- **Configurações › Opções › Placar › Marcar pontos em Recompensas**: a aba mostra **Para pontuar hoje**, com o que falta hoje e vale pontos (as atrasadas em cima), as **Concluídas hoje (n)** e as **Rotinas futuras**. Uma feita antes do dia conta como feita hoje. Desligado, marque no Agora e no ResolvIA.
- **Na tela cheia do Agora**: o placar embaixo do **Depois** (começa ligado).
- **Lembrete diário**: uma vez por dia, na hora escolhida, o celular de quem está em **Quem recebe** mostra os pontos e quem está ganhando. **Testar no meu celular** manda agora. Não vai nas férias.
- **Mesada pelos pontos** (começa desligada; precisa do GerencIA com a integração ligada): para cada pessoa, um valor fixo cada vez que o placar fecha e quanto vale **Por ponto**. Preencha só quem ganha mesada, e só um dos dois, se quiser. Quando o placar fecha, o valor vai para o **cofrinho** da pessoa no GerencIA, uma vez só. Os deméritos descontam, mas a mesada nunca fica abaixo de zero. No GerencIA você marca o que a pessoa gastou e o que ela quer comprar. O cartão **Mesada** de Recompensas mostra quanto já deu, o que há no cofrinho e quanto falta. O CronologIA só faz a conta: o dinheiro continua com você.

**Tarefas do ResolvIA**: com **Usar recompensas** ligado no ResolvIA, cada tarefa pode ter **Pontos para quem concluir**, que vão para este placar. Concluir aqui ou lá dá os mesmos pontos. A mesma tarefa no mesmo dia conta uma vez só; reabrir tira.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/chart-column.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Gráficos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/graficos.webp" width="260" alt="Os Gráficos"></p>

Em **Mais › Gráficos**. O **Filtros** tem o **Período** e o **De quem é**. A frase em cima de cada gráfico tem o ícone verde na notícia boa e vermelho na ruim.

- **Resumo**: os números do período. Vazio, diz «Nada registrado nesse período».
- **Quem faz o quê**: as rotinas e manutenções feitas, por pessoa e ao longo do período. Quando uma pessoa faz 70% ou mais, a frase avisa que o trabalho está pesando para ela.
- **Doses de remédio**: um quadrado por dia. Verde com todas no horário, laranja com alguma mais de 30 minutos atrasada, vermelho com alguma esquecida. A dose pulada não conta.
- **Feito × esperado por mês**: os 12 últimos meses, com quanto das rotinas e manutenções foi feito e quanto dos remédios foi tomado.
- **Pontos por pessoa** (com o placar ligado).
- **Rotinas atrasadas por cômodo** (quando alguma tem cômodo): as de agora, com as manutenções vencidas. A frase diz por onde começar. A que tem dois cômodos conta nos dois, e aparecem todos os cômodos com alguma atrasada.
- **Remédios**: cada um, tomadas de previstas.

Os três primeiros vêm de um histórico que o CronologIA guarda: cada dia fechado e o total de cada mês. Fica para sempre e vai no backup; para apagar os mais velhos, escolha o prazo em **Dados › Onde ficam os dados › Mais opções**. O que você marca depois, até uns 4 meses atrás, acerta o dia. Ele guarda números e o nome de quem fez, nunca o nome dos itens. Com menos de 2 semanas, o gráfico diz quantos dias já tem.

Os dias só entram nesse histórico com todos os calendários lidos, para nenhum número sair pela metade. Quando um não responde, os três gráficos dizem até que dia contam e qual calendário falta: «Conta só até 23/11: o calendário Escola não respondeu». O CronologIA tenta de novo a cada hora, e o resto entra quando ele voltar. Se o calendário não existe mais, tire-o do Home Assistant.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/clipboard-list.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Relatório

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/relatorio.webp" width="260" alt="O Relatório"></p>

Em **Mais › Relatório**, tudo no período: o **Resumo**, os mesmos gráficos e um cartão para cada parte.

- **Período**, no **Filtros**: de **Esta semana** a **Último ano**, ou **Outro**, com o **De** e o **Até**. Um período de vários anos demora mais para abrir.
- **Baixar PDF**, embaixo dos Filtros: sai igual à tela.
- **Deméritos**, só no Relatório, com o placar ligado e algum no período: todos os que foram marcados e quantas vezes cada um.
- As rotinas, os remédios e os compromissos dizem quantos foram feitos de quantos até agora, e o que ainda vem aparece à parte: **mais 8 até o dia 31**. Um compromisso conta como realizado depois que acaba. A manutenção e a rotina que volta depois de feita contam no dia em que venceram.
- Se um calendário não responder, a tela e o PDF dizem qual ficou de fora.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/list-checks.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Tarefas do ResolvIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/resolvia.webp" width="260" alt="O cartão Tarefas do ResolvIA"></p>

O **ResolvIA** guarda as tarefas nas listas do Home Assistant (`todo.*`), e o CronologIA mostra essas mesmas tarefas na agenda. Vem desligado: ligue em **Mais › Configurações › Integrações › Tarefas do ResolvIA › Usar a integração**. No mesmo cartão, escolha quais listas entram e se elas aparecem no calendário.

As tarefas **com prazo** aparecem:

- no cartão **Tarefas com prazo** do Agora: as atrasadas em vermelho, as de hoje e as de amanhã, com o quadradinho de **Concluir** (e **Desfazer**);
- no calendário, no dia ou no horário do prazo;
- num toque, na janela de editar do próprio ResolvIA, se ele já foi aberto uma vez; sem ele, na ficha daqui.

Com **Mais › Configurações › Integrações › Tarefas do ResolvIA › Tarefas sem prazo no Agora** ligado, aparecem também as sem data, num grupo **Sem prazo**. No mesmo dia, vêm primeiro as que se repetem mais: todo dia, a cada 2 dias, toda semana…

- **Concluir** aqui marca a tarefa no ResolvIA na hora, e a repetição de lá continua valendo. Nas que valem pontos, um toque na inicial de uma pessoa conclui e dá os pontos para ela.
- **Adicionar › Tarefa** cria na lista: o nome, a lista, o prazo, as observações e, com o InventarIA ligado no ResolvIA, o cômodo e o equipamento. O CronologIA lembra a última lista usada. Na lista que não aceita data, o prazo fica guardado no ResolvIA.
- **De quem é cada lista** se escolhe no ResolvIA, no **Personalizar** da lista. A lista de uma pessoa só aparece para ela. Num aparelho cujo login não é de uma pessoa cadastrada, como o tablet da cozinha, aparecem todas. **Criar tarefas nas listas dos outros** (desligado de início) deixa o **Adicionar › Tarefa** usar também as listas das outras pessoas.
- A data que a própria integração da lista preenche, como a da Problem List, não conta como prazo. Com os prazos desligados no ResolvIA, aqui também não há prazo, e a opção do cartão vira **Tarefas na Agora**.
- Com a integração desligada, nenhuma tarefa aparece aqui, o **Levar para o ResolvIA** tira as que tinha posto na lista, e os pontos de lá não contam.

### Levar para o ResolvIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/levar-resolvia.webp" width="260" alt="Levar para o ResolvIA"></p>

As **manutenções** e as **rotinas da casa** podem aparecer também como tarefas numa lista do ResolvIA. Em **Mais › Configurações › Integrações › Tarefas do ResolvIA › Levar para o ResolvIA**, escolha a lista das **Manutenções** e a da **Rotina da casa**. Podem ser a mesma; **Nenhuma** não leva. A lista precisa aceitar criar e editar tarefas: a **Lista de tarefas local** serve, as da Alexa, não.

- Cada uma vira **uma** tarefa, com a próxima data, o horário e os pontos. A de só uma vez que ficou por fazer continua na lista, atrasada.
- **Concluir no ResolvIA vale como Feito aqui**, e quem concluiu ganha os pontos. Logo depois, a tarefa volta com a data seguinte. **Foi Ana** passa os pontos; **Desfazer** desfaz aqui também. Concluída pela tela do Home Assistant ou pela Alexa, conta como feita, sem pontos.
- O nome, a data, as observações e os pontos se mudam aqui, no compromisso, e a tarefa acompanha. Tocar nela no ResolvIA abre o Editar daqui.
- **Apagar** a tarefa no ResolvIA tira da lista até a próxima data. Trocar de lista leva todas para a nova.
- **Com um dos dois módulos fechado**, o que um manda ao outro (os pontos, o prazo, o cômodo e a repetição) espera por até 7 dias. O que espera não vai no backup, e o **Começar do zero** tira.

### Trazer uma lista para o CronologIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/trazer-lista.webp" width="260" alt="Trazer uma lista"></p>

O caminho contrário. Em **Mais › Configurações › Integrações › Tarefas do ResolvIA › Trazer uma lista para o CronologIA**, escolha uma lista. Cada tarefa vai virar uma **Rotina da casa**:

- a que se repete vira **Depois de feita**, com os mesmos dias; a que não se repete vira **Só uma vez**;
- os pontos e as observações vão junto; os **anexos**, não: a tarefa que tem um vem desmarcada e diz isso;
- a data é o prazo da tarefa; sem prazo, hoje. Uma atrasada continua atrasada, e uma que já foi concluída começa na data em que voltaria.

Desmarque o que não quiser, escolha o calendário e toque em **Trazer**. O que já tem uma rotina com o mesmo nome vem desmarcado. As tarefas trazidas **saem da lista do ResolvIA**, com a repetição e os pontos. Se a lista não deixar apagar, elas ficam lá também.

### Preparar festas e viagens

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/preparar.webp" width="260" alt="Preparar festas e viagens"></p>

As tarefas de uma festa ou de uma viagem, com o prazo contado para trás a partir do dia do compromisso. Começa desligado.

1. Ligue **Mais › Configurações › Integrações › Tarefas do ResolvIA › Preparar festas e viagens**.
2. Toque num compromisso que ainda vem e em **Preparar**.
3. Escolha **Festa**, **Viagem**, **Volta às aulas** ou **Novo modelo**. O nome do compromisso já sugere um deles.
4. Confira as tarefas, escolha a **Lista do ResolvIA** e toque em **Criar**. A lista precisa aceitar prazo, ou ser uma em que o ResolvIA guarda o prazo.

- Toque numa tarefa para mudar o nome ou o **Quando**: no dia, na véspera, 3, 7, 15 ou 30 dias antes, ou outro número de dias. Desmarque a que não serve desta vez.
- O modelo guarda as suas mudanças. **Voltar ao modelo original** traz as tarefas de fábrica.
- O prazo que cairia antes de hoje fica para hoje.
- O compromisso mostra os **Preparativos**. Ali você conclui uma tarefa, adiciona outra ou apaga as que faltam.
- Se o compromisso muda de dia, aqui ou no Google Agenda, os prazos das tarefas abertas mudam juntos. O prazo que você mudou à mão anda o mesmo número de dias. A tarefa feita fica como está.
- Ao apagar o compromisso, **Apagar também as tarefas dos preparativos** já vem ligado. O **Desfazer** traz tudo de volta. Se o compromisso sair por outro caminho, o **Agora** pergunta.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/wallet.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Contas do GerencIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/contas.png" width="260" alt="As contas do GerencIA"></p>

As **contas a pagar, os fixos e as faturas do cartão** do GerencIA aparecem no cartão **Contas a pagar** e no calendário, no dia do vencimento. A atrasada continua ali até você pagar ou apagar no GerencIA. As de mesmo nome ficam numa linha só, que diz quantas mais faltam. Vem desligado: ligue em **Mais › Configurações › Integrações › Contas do GerencIA › Usar a integração**. Não há mais nada a configurar. No mesmo cartão, dá para tirar as contas do calendário. Para cortar pelo outro lado, desligue **Compartilhar com os outros módulos** nas Integrações do GerencIA; vale para todos os módulos.

- **Paguei** dá baixa no GerencIA: o fixo do mês fica pago, e a fatura, toda paga. **Desfazer** volta.
- **Avisos do GerencIA**, no Agora: as faturas que chegaram por e-mail para conferir, o investimento que vence logo, os valores para atualizar, os índices parados e os benefícios para usar. Um toque abre o GerencIA no lugar certo.
- **Adicionar › Conta** cria a conta no GerencIA, com a **Categoria** em botões. Lá, o **Último dia útil** também foge do feriado.
- **Copiar código**, na conta que tem o código do boleto ou do Pix guardado no GerencIA: um toque, e é só colar no app do banco. **Confira antes de pagar** diz quando o valor ou o vencimento do código não é o da conta. O código se guarda e se troca no GerencIA, e a IA não vê.
- **Pagar hoje**, **Pagar amanhã** e **Outro dia** (até um ano na frente), na ficha da conta, guardam o dia em que você vai pagar; o vencimento fica. Na **Tela cheia**, a conta aparece nas **Tarefas do dia** nesse dia. Um toque no marcado tira o dia; o dia que passou sai sozinho.
- **Já foi paga?** Abra o **Outro dia** e toque no dia do pagamento, mesmo que faça tempo: a conta fica paga no GerencIA naquele dia, e o **Desfazer** volta.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/bell.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O que sai no OdisseIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/odisseia.webp" width="260" alt="O cartão OdisseIA"></p>

Os **episódios**, as **estreias** dos filmes e os **lançamentos** dos jogos da lista do OdisseIA aparecem na agenda, no dia em que saem, até 30 dias à frente. Vem desligado: ligue em **Mais › Configurações › Integrações › OdisseIA › O que sai na agenda**.

É só para ler: não tem **Feito** e não conta no número do Agora. O toque abre a ficha, com o episódio, o dia, de quem é e o **Abrir o OdisseIA**.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/notebook-text.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;MemorIA no Agora

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/memoria.webp" width="260" alt="A folha no Agora"></p>

O **Agora** ganha um cartão com a folha do MemorIA que vale agora, desenhada como lá. Vem desligado: ligue em **Mais › Configurações › Integrações › MemorIA › Trechos no Agora**. Não há mais nada a configurar.

- O cartão mostra o bloco, desde quando e o texto. Um texto comprido aparece recolhido, com **Ver mais**, e as caixas marcadas, riscadas. Tocar abre o MemorIA.
- Valem os horários do MemorIA: os de cada folha, os de cada bloco e os períodos do dia. Cada pessoa vê os blocos dela e os de todos. Vale o relógio do aparelho de quem olha.
- Com o **Fica no Agora** do MemorIA, o cartão diz até quando a folha vale. Passado esse tempo, ele some até a próxima.

### Como se faz

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/como-se-faz.webp" width="260" alt="O cartão MemorIA"></p>

Uma rotina, uma manutenção ou um remédio pode ter a folha do MemorIA que explica o passo a passo. Serve para os filhos, a babá e a diarista.

1. Ligue **Como se faz** em **Mais › Configurações › Integrações › MemorIA**. Funciona com o **Trechos no Agora** ligado ou desligado.
2. Ao cadastrar ou editar, escolha a folha em **Como se faz**. O × tira.

- O botão **Como se faz** aparece no Agora, na ficha e na **Tela cheia**. O toque abre a folha no MemorIA e não marca nada como feito. Ele só aparece dentro do Home Assistant, onde a folha abre.
- A folha vale para a rotina inteira, também quando você muda um dia só.
- Aqui ficam só o nome da folha e o caminho até ela. Mudou a folha lá, já vale aqui. As dos blocos **Só eu vejo** não aparecem na escolha.
- Desligado, o botão e o campo somem, e o que você escolheu continua guardado.
- Pelo CorrerIA: «ponha a folha Limpar o filtro na limpeza do ar».

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/calendar-plus.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Outlook, Google e Alexa

- **Outlook**: pelo **MS365 Calendar** (HACS), que cria calendários normais no Home Assistant e, com a opção de editar, deixa criar e mudar compromissos por aqui. Precisa de um registro de app no Microsoft Entra (Azure), gratuito, que pede uma conta de trabalho ou escola ou um diretório do Entra. A outra forma é publicar o calendário no Outlook na web (Configurações > Calendário > Calendários compartilhados) e adicionar o link ICS como **Calendário remoto**: só leitura, e o Home Assistant atualiza sozinho.
- **Google Agenda**: a integração oficial do Home Assistant, que a atualiza sozinho.
- **Alexa**: ela grava compromissos na agenda vinculada no app dela (Google, Outlook ou Apple). Se essa mesma agenda estiver no Home Assistant, o que você pedir por voz aparece aqui.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/mic.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Falar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/falar.webp" width="260" alt="O Falar"></p>

O **microfone** fica no alto da tela, à direita. Toque, fale e toque em **Pronto**. São 2 minutos de cada vez, de início; em **Configurações › Integrações › Falar › Mais opções**, escolha de 1 a 5. O que você falou vira texto, e você confere antes de guardar.

Fale o compromisso: «dentista quinta às 15h na Clínica Sorriso», «aniversário da Ana sábado, o dia todo». A IA encontra os compromissos, como numa mensagem colada.

O X fecha sem mandar nada.

### Quem transforma a fala em texto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/falar-ajustes.webp" width="260" alt="O cartão Falar"></p>

São duas peças: a **fala para texto** só escreve o que ouviu; quem entende é a IA. Em **Mais › Configurações › Integrações › Falar**, o cartão diz se está pronto e com quem. Em **Passar a fala para texto**, escolha:

- **Automático**: a do assistente de voz preferido do Home Assistant (**Configurações > Assistentes de voz**). Com o Home Assistant Cloud ela já vem pronta, em português.
- **Outra do Home Assistant**, como Whisper ou Google AI. O assistente de voz de lá não muda. Se a escolhida sumir, o CronologIA volta para a automática.
- **Gemini pelo CorrerIA** e **ChatGPT pelo CorrerIA**: aparecem com o **CorrerIA** ligado aqui e a chave de cada um lá. O áudio sai da casa: embaixo da escolha, o cartão diz para onde ele vai e o que a empresa faz com ele.

**Verificar de novo** procura as falas para texto na hora. Sem nenhuma, **Como configurar** mostra os passos: com o Home Assistant Cloud, já vem pronta; sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer.

### Se o microfone não aparece ou não abre

- Ele só aparece com uma fala para texto pronta e a **Usar IA** ligada.
- Ele precisa do Home Assistant num endereço com https, como o do Home Assistant Cloud, ou do app do celular. Num endereço http, o navegador não deixa usar.
- Na primeira vez, o navegador ou o app do celular pede permissão. Bloqueado, libere no cadeado ao lado do endereço ou nas permissões do app.
- O áudio não fica guardado no CronologIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/message-circle.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conversa com a IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/conversar.webp" width="260" alt="A Conversa"></p>

O **balão**, ao lado do microfone, abre a Conversa. Pergunte sobre a tela em que está ou sobre qualquer outro assunto, escrevendo ou falando. Com **Usar IA** desligado, o balão some. Cada mensagem conta no **Uso da IA**.

**O que ela vê**: quem está usando o CronologIA e de quem é cada compromisso (a pessoa do calendário, em **Mais › Família › Pessoas e pets**; sem pessoa, é de todos). O próximo mês da agenda, com o local e as observações. As rotinas e os remédios de hoje, tudo o que está cadastrado, as contas, a manutenção, o placar (com o prêmio, o extrato e os deméritos) e as tarefas do ResolvIA. Pergunte «o que tenho hoje?», «estou livre amanhã à tarde?» ou «quem está ganhando?».

**O que ela faz**: peça «marca dentista sexta às 15h», «fiz arrumar a cama» ou «tomei a cálcio». Ela mostra cada ação num cartão e só faz quando você toca em **Fazer** (ou **Fazer todas**). O compromisso vai para o calendário do **Adicionar**.

**Nova conversa** começa outra. Se o espaço do aparelho acabar, as mensagens mais antigas saem, e a tela diz.

### Mandar fotos e arquivos na Conversa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/clipe.webp" width="260" alt="O clipe da Conversa"></p>

O **clipe**, à esquerda da caixa, manda junto fotos e PDFs, quantos couberem num pedido:

- **Tirar foto**: a câmera do CronologIA, várias fotos seguidas. **Pronto** volta com todas.
- **Escolher fotos**: a galeria.
- **Escolher arquivo**: fotos e PDFs.

**Adicionar mais**, embaixo dos arquivos, abre o mesmo de novo. No app do Home Assistant no Android, a galeria entrega um arquivo por vez: escolha um e toque em **Adicionar mais**. No computador, o **Ctrl+V** com uma foto ou um PDF copiado também anexa; um texto colado vai para a caixa. Na conversa fica só o nome do arquivo.

As células copiadas de uma planilha entram na caixa como texto.

A IA olha o arquivo para responder e pode propor marcar o compromisso que vê, de um convite ou de um cartão de consulta.

**Falar na Conversa**: com a caixa vazia, o botão redondo da direita é o microfone; quando você escreve, ele vira o Enviar. Ouvindo, ele vira o **Pronto**, e o clipe dá lugar ao **Cancelar**, que para sem mandar nada. Com um arquivo anexado, o **Falar** fica ao lado do **Enviar**, e o que você fala vai junto.

### Perguntas prontas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/perguntas.webp" width="260" alt="Editar perguntas"></p>

Com a conversa vazia, aparecem 6 perguntas: é só tocar. Depois, o ✨ ao lado da caixa abre as mesmas.

Em **Editar perguntas**, toque numa para mudar o texto; o ✕ tira, e **Adicionar** põe outra. **Mais perguntas** traz até 20 modelos: um toque põe na lista. **Padrão** volta às de início. Tudo fica guardado no aparelho.

### «Como faço para…?»

Na Conversa, pergunte como se faz ou onde fica uma coisa do CronologIA, do seu jeito: «como faço para avisar o remédio no celular?», «onde ligo os feriados?», «dá para contar os dias para a viagem?». A resposta vem curta, tirada deste manual e do que está ligado.
Embaixo dela, o **Abrir** leva à tela, abre o cartão e mostra o lugar com um contorno; nada é ligado sozinho.
Se o manual não fala do assunto, a resposta diz que não achou.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/ia-ajustes.webp" width="260" alt="O cartão IA"></p>

O CronologIA não tem IA própria e não guarda chave de API. Ele usa a IA que você configurou no Home Assistant ou, pelo CorrerIA, o Claude, o Gemini e o ChatGPT. Dá para trocar quando quiser.

Em **Mais › Configurações › Integrações › IA**, a chave **Usar IA** liga e desliga tudo o que usa IA, em todos os aparelhos.
Começa ligada. Desligada, somem o **Falar**, a **Conversa** e, no **Adicionar**, o **Colar mensagem**, o **Escolher fotos ou PDF** e o **Digitalizar com IA**. O **arquivo .ics** continua em **Mais › Configurações › Dados**.

### Uma IA para cada uso

- **Para conversar**: a Conversa, o Falar e as mensagens coladas.
- **Para ler fotos e PDFs**: o Escolher fotos ou PDF, o Digitalizar com IA e a Conversa com um arquivo. Começa **Igual à de conversar**.

«Padrão do Home Assistant» usa a IA preferida de lá, em **Configurações > Sistema > Geral**. Assim uma IA mais barata, como o Claude Haiku ou o Gemini Flash-Lite, conversa, e uma mais caprichada, como o Claude Sonnet, lê as fotos. **Verificar de novo** confere se a IA está pronta.

### Claude, Gemini e ChatGPT pelo CorrerIA

1. No CorrerIA, ponha a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter e ligue **Dividir com os outros módulos**, em **Chaves para os módulos**.
2. Aqui, em **Mais › Configurações › Integrações › CorrerIA**, ligue **Usar com o CorrerIA**.
3. Nas caixas da IA, escolha **Claude pelo CorrerIA**, **Gemini pelo CorrerIA**, **ChatGPT pelo CorrerIA** ou **OpenRouter pelo CorrerIA**.

- A chave fica só no CorrerIA. As fotos e os PDFs vão por ele. Se passarem do tamanho que cabe num pedido, a tela diz.
- O **OpenRouter pelo CorrerIA** tem modelos grátis, com limite por dia. Ele não lê PDF nem pesquisa na internet, e alguns modelos dele não leem foto.
- Cada módulo tem um limite de pedidos por dia, de início 200. Ele fica no CorrerIA, em **Chaves para os módulos**.
- Se a chave sair do CorrerIA ou você desligar a ligação aqui, a IA escolhida continua na caixa, só com o nome, e o alto do cartão diz por quê. O CronologIA fica sem IA até você escolher outra: ele nunca troca sozinho.
- No limite, o CronologIA diz «O limite do dia no CorrerIA acabou. Tente de novo em …». Se o CorrerIA recusa, «O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA». Sem resposta, «O Claude pelo CorrerIA não respondeu. Tente de novo.», com o nome da IA escolhida.

### Configurar uma IA no Home Assistant

1. Em **Configurações > Dispositivos e serviços > Adicionar integração**, escolha a integração e siga os passos.
2. Na página da integração, adicione uma **tarefa de IA** (AI Task). Para ler fotos, escolha um modelo que entenda imagens.
3. No CronologIA, abra **Mais › Configurações › Integrações › IA** e escolha essa IA.

| Integração | Observação |
|---|---|
| Anthropic (Claude) | Precisa de chave da API da Anthropic. Lê fotos. |
| OpenAI | Precisa de chave da API da OpenAI. Lê fotos. |
| Google Gemini | Costuma ter uma cota gratuita. Lê fotos. |
| Ollama | Roda na sua rede, sem custo e sem mandar nada para fora. Para fotos, use um modelo que entenda imagens, como `qwen2.5vl` ou `gemma3`. |

Para a IA do Home Assistant ler uma foto, o CronologIA copia a foto por alguns segundos para `media/cronologia/ia-temp` e apaga a cópia em seguida. Pelo CorrerIA, a foto vai direto.
A IA recebe a data e o fuso de hoje, para entender «amanhã» ou «quinta». Nas **Informações médicas** de um remédio, ela recebe também o perfil e a idade de quem toma, sem o nome nem a data de nascimento.

Sem IA configurada, todo o resto funciona, inclusive importar arquivos .ics.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Memória da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/memoria-ia.webp" width="260" alt="A Memória da IA"></p>

Em **Mais › Configurações › Integrações › Memória da IA**, com o **Usar IA** ligado, você escreve o que a IA deve lembrar em toda conversa: «o café é sempre o da marca azul», «a feira é no sábado».

- É **uma memória só, para todos os módulos**. O que você escreve aqui vale na Conversa e na leitura por IA dos outros. O que foi escrito neles aparece aqui, com o nome do módulo.
- As frases vão em toda pergunta à IA, e cada uma gasta um pouco. Quando já somam bastante, o cartão diz quanto. Cada uma tem o **Apagar**. Com duas ou mais, o **Procurar na memória** filtra as frases.
- Sem conexão, o cartão diz isso no lugar das frases, com o **Tentar de novo**.
- Ela funciona com um módulo só instalado e não precisa do CorrerIA. Fica na pasta share do Home Assistant, em `share/familia/memoria_ia.json`.
- O Exportar e o Começar do zero de um módulo não mexem nela. Para apagar, use o cartão.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/gauge.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Uso da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/uso-ia.webp" width="260" alt="O Uso da IA"></p>

Em **Mais › Configurações › Integrações › Uso da IA** você vê quantas vezes o CronologIA usou a IA e quanto custou. De cima para baixo:

- **Os pedidos** de hoje, dos últimos 7 dias e do mês, com os recusados pelo limite.
- **Um gráfico por dia**: toque numa barra para ver o dia.
- **Custo pelo CorrerIA**: aparece quando há custo. Mostra o de hoje, o dos 7 dias e o do mês (menos de 1 centavo aparece como US$ 0) e a lista do mês por tipo, como «CronologIA: Ler fotos e PDF», com o valor, os tokens e quantos pedidos.
- **Onde ver o consumo e o saldo**, fechado de início: o site de cada IA em uso. O Gemini, no Google AI Studio (o consumo e o limite em Dashboard > Usage, o saldo em Billing). O Claude, no Claude Console (o saldo dos créditos em Billing). A OpenAI, em platform.openai.com/usage. O OpenRouter, em openrouter.ai/activity.
  Com todas pelo CorrerIA, o consumo e o custo ficam no **Uso da IA** do CorrerIA, e o limite de cada módulo, em **Chaves para os módulos**.
- **Últimos pedidos**: cada um com o tipo, a IA, o tempo e o resultado. Um erro mostra o motivo.

O Home Assistant não informa tokens nem custo: o CronologIA conta os pedidos e estima os tokens pelo tamanho do texto (uns 4 caracteres por token). As imagens e a busca na web gastam mais do que essa estimativa.
Pelo CorrerIA, vêm os tokens de verdade e o custo estimado, em dólar.
O CronologIA guarda 120 dias. Para guardar mais, vá em **Dados › Onde ficam os dados › Mais opções**.

Os tipos: Ler mensagem colada, Ler fotos e PDF, Ler anexo de conta, remédio ou manutenção, Ler arquivo pelo CorrerIA, Informações médicas e Conversa por chat.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/zap.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/ligar-correria.webp" width="260" alt="O cartão CorrerIA"></p>

O **CorrerIA** junta os módulos na Conversa dele, no WhatsApp, no Telegram e em qualquer IA com MCP (o Claude, o ChatGPT, o Gemini e outras). Com ele, dá para usar o CronologIA sem abrir o CronologIA: «o que tem hoje?», «marca dentista sexta às 15h», «tomei o remédio da manhã».

1. Aqui, em **Mais › Configurações › Integrações › CorrerIA**, ligue **Usar com o CorrerIA**. Começa desligado e não depende do **Usar IA**: quem pensa é a IA do CorrerIA ou a IA conectada a ele.
2. No CorrerIA, conecte o Telegram, o WhatsApp ou uma IA com MCP. O passo a passo está no manual dele. Ele acha o CronologIA sozinho.

- As mudanças seguem as mesmas regras da tela e aparecem nela na hora. Mudar ou apagar o que já existe espera o seu **Sim**.
- O CorrerIA só recebe o que está ligado aqui. Se você pedir algo desligado, a resposta diz onde ligar.
- O cartão mostra o último uso, como «Claude usou hoje às 09:41».
- Desligar corta o acesso na hora: a chave da ligação, em `share/cronologia/correria.json`, deixa de valer.
- Restaurar, importar e começar do zero ficam só na tela.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/pedir-cronologia.webp" width="260" alt="Um pedido ao CronologIA pela Conversa do CorrerIA"></p>

**O que dá para pedir**:

- O resumo de agora: os compromissos de hoje e de amanhã, os remédios, as rotinas, as contas perto do vencimento, a manutenção, o placar e as férias.
- Buscar na agenda de um período e ver os calendários, o que está cadastrado, o placar com o extrato e os próximos **feriados**.
- Criar um compromisso, um remédio, uma rotina (também a de **Revezar**), uma conta ou uma manutenção, com as mesmas regras do **Adicionar**.
- Mudar e apagar um compromisso (só este dia, este e os próximos ou a série toda), mudar a **repetição** ou parar de repetir, e ligar ou desligar o **Pular feriados** de uma rotina.
- Marcar um remédio como tomado, uma rotina ou manutenção como feita ou uma conta como paga, também num dia que já passou. Desfazer, pular e dizer em que dia você vai pagar uma conta do GerencIA.
- Dizer quanto resta de um remédio, somar uma compra, pôr na lista do EconomIA e saber quantos levar numa viagem.
- Dar pontos avulsos ou um demérito, pôr ou tirar o **prêmio**, marcar como **entregue**, tirar uma linha do **Extrato** ou passar os pontos para outra pessoa, e criar, mudar e apagar os deméritos.
- Mudar de uma vez quem faz, os pontos ou os cômodos de várias rotinas, manutenções ou remédios. Ver as **mais puladas** e as **esquecidas**.
- Marcar ou cancelar as **Férias**, e ver os **Apagados** e trazer de volta.
- Escolher as listas do **Levar para o ResolvIA** e **trazer tarefas do ResolvIA** como rotinas.
- Ver e mudar as **opções**, os ajustes das **Recompensas**, os **avisos dos remédios** e as **pessoas e pets**, e **criar um backup**.

Quem ganha os pontos é quem fez, ou a pessoa que conectou. No **Extrato**, o que veio pelo CorrerIA diz por onde («pelo WhatsApp», «pelo Claude»).

### Adicionar pelo CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/adicionar.webp" width="260" alt="O Adicionar do CorrerIA"></p>

No CorrerIA, o **Adicionar**, ao lado do **Tela cheia**, mostra os outros módulos. No CronologIA, ele cria um **Compromisso**, uma **Tarefa**, um **Remédio**, uma **Conta**, uma **Rotina**, uma **Manutenção**, os **Dias fora**, uma pessoa ou pet da **Família** ou um **Demérito**. A janela que abre é a do próprio CronologIA, a mesma do **+**, por cima do CorrerIA. Salvou, ela fecha. O X, o Cancelar, o Esc, o Voltar e o toque fora fecham sem salvar; se você mudou algo, vem antes a pergunta **Salvar as mudanças?**.

O CorrerIA aprende o endereço dessa janela quando você abre o CronologIA uma vez. Antes disso, ele leva você ao CronologIA, já com a janela aberta.

A **Tarefa** só aparece com uma lista do ResolvIA que aceita tarefas novas, e o **Demérito**, com o placar ligado. Os **Dias fora** são o De e o Até de **Mais › Família**.

### Ler foto ou PDF pelo CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/foto.webp" width="260" alt="Uma foto mandada na Conversa do CorrerIA"></p>

Mande no CorrerIA a foto de um convite, de um bilhete ou de uma receita, ou um PDF, e peça para pôr na agenda. A IA do CronologIA lê, com o **Usar IA** ligado, e o CorrerIA mostra o que achou antes de guardar.

### Análises e O ano da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ano-da-casa.webp" width="260" alt="O ano da casa"></p>

Pergunte ao CorrerIA «como estamos?» ou «o que piorou?»: ele lê os números dos **Gráficos** daqui, cada um com o sinal de bom ou ruim. A página **O ano da casa** do CorrerIA usa os mesmos números, ano a ano. Ele só lê.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/activity.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sensores no Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/sensores.webp" width="260" alt="O cartão Sensores no Home Assistant"></p>

Os sensores levam os números do CronologIA para os painéis e as automações do Home Assistant. Em **Mais › Configurações › Integrações › Sensores no Home Assistant**, ligue **Criar sensores** (desligado de início; não depende da IA). A lista deles fica embaixo da chave. Desligar tira todos do Home Assistant.

Quando o Home Assistant reinicia, ele esquece os sensores: o CronologIA confere a cada 5 minutos e manda todos de novo.

- `sensor.cronologia_remedios_hoje`: quantas doses faltam hoje, com `tomados`, `pulados`, `total`, `atrasados`, `proximo` e `pendentes`;
- `binary_sensor.cronologia_remedio_atrasado`: ligado quando alguma dose passou do tempo;
- `sensor.cronologia_proximo_remedio`: a hora da próxima dose de hoje, com `remedio`, `dose`, `quem` e `minutos` (quanto falta); sem outra dose hoje, fica desconhecido;
- `sensor.cronologia_rotinas_pendentes`: quantas rotinas da casa faltam hoje, com `feitas`, `total`, quantas faltam de `manha`, `tarde` e `noite`, e `pendentes`;
- `sensor.cronologia_rotinas_atrasadas`: quantas estão atrasadas agora, com `itens` (a `rotina`, `quem` faz e o `periodo`);
- `sensor.cronologia_manutencoes_vencidas`: quantas manutenções venceram, com `vencidas` e `proximas`; nas férias, zero;
- `sensor.cronologia_proxima_manutencao`: o dia da próxima que ainda não venceu, com `titulo` e `dias`;
- `sensor.cronologia_proximo`: quando começa o próximo compromisso com horário dos calendários que aparecem (nos próximos 2 dias, sem os remédios e os já marcados como feitos), com `titulo`, `fim`, `local`, `calendario`, `minutos` e `agora` (o que está acontecendo); sem nada pela frente, fica desconhecido;
- `binary_sensor.cronologia_ferias`: ligado no modo férias, com `de` e `ate`;
- `sensor.cronologia_placar` (com o placar ligado): quem está na frente, com `pontos` de cada um, `premio`, `periodo` e `termina`;
- `sensor.cronologia_ia_hoje`: os pedidos à IA de hoje, com erros, limite e tokens estimados.

O Home Assistant guarda o histórico longo dos que contam doses, rotinas e manutenções e desenha o gráfico de estatística. Exemplos de automação:

```yaml
# na hora do remédio, a Alexa do quarto lembra (com offset: "-00:10:00", 10 minutos antes)
triggers:
  - trigger: time
    at:
      entity_id: sensor.cronologia_proximo_remedio
actions:
  - action: notify.alexa_media_quarto
    data:
      message: "{{ state_attr('sensor.cronologia_proximo_remedio', 'quem') or 'Pessoal' }}, hora de tomar {{ state_attr('sensor.cronologia_proximo_remedio', 'remedio') }}."
```

```yaml
# de férias: a casa em modo ausente
triggers:
  - trigger: state
    entity_id: binary_sensor.cronologia_ferias
    to: "on"
actions:
  - action: alarm_control_panel.alarm_arm_away
    target:
      entity_id: alarm_control_panel.casa
```

```yaml
# às 20h, se ainda falta rotina, a Alexa lembra
triggers:
  - trigger: time
    at: "20:00:00"
conditions:
  - condition: numeric_state
    entity_id: sensor.cronologia_rotinas_pendentes
    above: 0
actions:
  - action: notify.alexa_media_sala
    data:
      message: "Ainda faltam {{ states('sensor.cronologia_rotinas_pendentes') }} rotinas hoje."
```

### Marcar de fora do CronologIA

Estes dois eventos do Home Assistant funcionam com os sensores ligados ou não.

`cronologia_feito` marca como feita a manutenção, a rotina ou o remédio de hoje com esse nome. Com `quem: Ana`, os pontos vão para ela e, se houver dois itens com o mesmo nome, vale o dela. Para uma etiqueta NFC, use a **Etiqueta de encostar**.

```yaml
event: cronologia_feito
event_data:
  nome: Trocar o filtro de água
```

`cronologia_demerito` marca um **demérito**, com o nome dele e de quem foi. Nas férias, não vale.

```yaml
event: cronologia_demerito
event_data:
  nome: Toalha molhada na cama
  quem: Beto
```

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/database.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Dados

Tudo fica em **Mais › Configurações › Dados**. Exportar e criar backup são de todos. **Baixar banco de dados**, **Importar**, **Ver backups**, **Versões anteriores** e **Começar do zero** aparecem só para quem administra o Home Assistant.

### Exportar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/exportar.webp" width="260" alt="O cartão Exportar"></p>

- **Tudo (ZIP)**: os dados do CronologIA (`cronologia.json`), os compromissos de cada calendário em .ics (do último ano aos próximos 13 meses) e, para o Excel, `eventos.csv` e `pontos.csv`.
- **Compromissos (CSV)** e **Dados completos (JSON)**.
- **Agenda (.ics)**: escolha os calendários e o período. Em **Outro**, o **De** e o **Até**, até 10 anos por vez.

O ZIP e o JSON levam também os remédios, as rotinas, as contas e as manutenções dos calendários, para voltarem num Restaurar ou num Importar. No .ics, o que se repete vai uma vez só, com a repetição, os dias apagados e os dias mudados.

**Baixar banco de dados**: uma cópia do banco de dados (SQLite), para consultar. O Importar não lê esse arquivo. Veja **O banco de dados**, abaixo.

### Backup na pasta share

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/backup.webp" width="260" alt="O cartão Backup"></p>

**Criar backup** grava um `.zip` em `share/cronologia`, que você acessa pela rede (por exemplo `\\homeassistant.local\share\cronologia`, com o app Samba) ou pelo File editor. **Ver backups** abre a lista deles, do mais novo ao mais antigo, cada um com **Restaurar**.

**Criar backup sozinho**, ligado de início, cria um por semana. O que você criou no botão também conta. Com pouco espaço livre no Home Assistant, ele espera, e a tela avisa; o **Criar backup** continua valendo.

Em **Mais opções**, você escolhe de quantos em quantos dias ele cria, quantos backups ficam e quanto espaço deixar livre. Cada backup ocupa espaço: o tamanho aparece no **Ver backups**. Com **Todos**, nenhum sai enquanto houver espaço.

- Se um calendário não responder, o backup pelo botão é criado sem ele, e o aviso diz qual. O automático espera por ele até um dia.
- Se o calendário não mostrar as manutenções para daqui a mais de um ano, o aviso também diz.

### Apagados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/apagados.webp" width="260" alt="Os Apagados"></p>

Em **Mais › Configurações › Dados › Apagados**: o que você apagou pelo CronologIA, na tela, no **Selecionar** ou pelo CorrerIA, com o nome, o que era e o dia. Fica 30 dias, ou o tempo que você escolher em **Mais opções**. **Trazer de volta** cria de novo no mesmo calendário, com a repetição, a hora, quem faz, os pontos, as observações, os dias que tinham saído, os anexos e o que já estava marcado.

- Uma série volta com o último ano e com o que vem pela frente. O dia que você apagou de uma série volta como um compromisso só daquele dia.
- Se o calendário não existe mais, escolha outro.
- O que foi apagado fora do CronologIA (no Google, no próprio Home Assistant) não aparece.
- A lista não vai no Exportar nem no backup.

**Limpeza do Google** só aparece quando há cópias antigas de rotinas: as que ficaram no Google quando uma rotina **Depois de feita** mudou de dia, e que o CronologIA já esconde. **Ver as cópias** mostra o nome e o dia de cada uma, e **Tirar do Google** apaga todas, depois de confirmar. Antes, o CronologIA lê o calendário de novo, e só sai o que continua sendo cópia. As rotinas de verdade, as marcações e os pontos ficam. As cópias não vão para os **Apagados**.

### Importar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/importar-dados.webp" width="260" alt="O cartão Importar"></p>

**Escolher arquivo** traz os dados do CronologIA de um `.zip` ou `.json` do CronologIA: nome e cor das agendas, preferências, pessoas e avisos, placar e marcações. Ele cria de novo, nos calendários, os remédios, as rotinas, as contas e as manutenções que faltarem. Um arquivo quebrado ou de outro módulo é recusado antes de mexer nos dados.

- O que já está no calendário não se repete, e os outros compromissos não mudam.
- O que mudou de dia ou de horário depois do backup fica como está. A tela mostra os dois horários, e o **Adicionar** põe também o do backup.
- Num calendário do Google, o que mudou de nome há mais de 30 dias pode voltar também com o nome de antes.
- Se algum não voltar, a tela diz qual e por quê. São até 2.000 de cada vez em cada calendário: fazer de novo traz o resto.
- Um backup muito antigo pode trazer só os dados do CronologIA, sem esses compromissos.

**Escolher .ics** traz os compromissos de um .ics (um convite, outra agenda). O que já está no calendário vem desmarcado.

### Versões anteriores

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/versoes.webp" width="260" alt="As Versões anteriores"></p>

O CronologIA guarda sozinho uma cópia a cada 10 minutos de uso e outra antes de importar, restaurar ou começar do zero. Ficam as mais recentes das automáticas e das de antes: uma automática nunca tira a de antes de uma mudança. Quantas ficam, você escolhe em **Mais opções**. **Ver versões** abre a lista, cada uma com **Restaurar**.

A cópia de antes guarda também os anexos. Sem espaço no disco para ela, o CronologIA avisa e não muda nada.

### Se os dados não abrirem

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/dados-nao-abriram.webp" width="260" alt="O cartão Os dados não abriram, no CorrerIA"></p>

Se faltar luz no meio de uma gravação ou o cartão de memória der defeito, o arquivo dos dados pode estragar. O CronologIA guarda uma cópia dele ao lado, que nunca apaga, e volta sozinho ao que há de mais novo que abre: uma versão anterior ou a cópia do dia.

Um cartão onde o CronologIA começa diz **Os dados não abriram** e de quando é a cópia; o que mudou depois dela se perdeu. O cartão tem o **Ver versões** e o **Entendi**, que tira o aviso para todos. Se nada abre, o CronologIA não grava nada por cima até você restaurar um backup, importar um arquivo ou começar do zero. Até lá, o Exportar e o Criar backup ficam desligados.

**Com o disco cheio**, uma faixa no alto de toda tela avisa que o que você mudar não fica guardado. O CronologIA tenta guardar de novo sozinho, a cada 30 segundos.

### O banco de dados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/banco.webp" width="260" alt="Onde ficam os dados"></p>

Em **Mais opções**, você escolhe por quanto tempo guardar o Uso da IA e, onde há gráficos com histórico, o histórico deles. Nos módulos que guardam fotos, também o tamanho das novas: a maior mostra a letra miúda de um contrato e ocupa mais espaço.

Os compromissos ficam nos próprios calendários (no Home Assistant, no Google, no Outlook…). O que o CronologIA guarda fica num banco SQLite, o `/data/cronologia.db`, que entra no backup do Home Assistant:

- o nome, a cor e a visibilidade de cada calendário, e as preferências, com as pessoas e pets e quem recebe os avisos de cada um;
- as marcações de **Tomei, Paguei e Feito** e o extrato dos pontos, sem prazo, os avisos já enviados, quanto resta de cada remédio e de quem é a vez nas rotinas de revezar;
- o placar (os pontos do último ano, os prêmios e o histórico), os **Apagados**, o histórico dos **Gráficos**, os voos e o Uso da IA.

O histórico das manutenções fica no próprio compromisso. O modo do calendário (mês, semana…) é de cada aparelho. Os anexos (`/data/anexos` e, os dos Apagados, `/data/apagados`), as versões anteriores (`/data/versoes`) e as chaves ficam em arquivos à parte, que também entram no backup.

- **A cópia do dia**: uma vez por dia, o CronologIA guarda uma cópia do banco ao lado (`/data/cronologia-copia.db`). Se o banco estragar, o que não abrir volta dela.
- **Baixar banco de dados**, em **Exportar**: uma cópia para abrir num programa como o DB Browser for SQLite, que é grátis. O Excel e o Power BI abrem com o driver ODBC do SQLite. Use as visões, que já têm as colunas com nome. Mudar esse arquivo não muda nada no CronologIA.
  - Os calendários e o que foi feito: `v_calendarios`, `v_marcacoes` (Tomei, Paguei e Feito), `v_feitas_em_parte`, `v_revezam`, `v_levadas_ao_resolvia`, `v_apagados`, `v_dias`, `v_dias_das_pessoas` e `v_meses` (o histórico dos Gráficos).
  - O placar: `v_pontos`, `v_extrato` e `v_placares`.
  - A família e a saúde: `v_pessoas`, `v_vacinas`, `v_documentos`, `v_medidas`, `v_remedios_em_casa`, `v_sobre_os_remedios` e `v_malas`.
  - O resto: `v_carros`, `v_carros_km`, `v_contagens`, `v_preparativos`, `v_voos`, `v_uso_ia` e `v_uso_ia_pedidos`.
  - Os compromissos ficam nos calendários: para uma planilha deles, use **Compromissos (CSV)**. Na `v_marcacoes`, o nome aparece quando o CronologIA o guarda junto (o que valeu pontos, o que mudou de dia e o remédio com a conta de quantos restam).
- **Os arquivos de antes do banco**: em quem já usava o CronologIA sem o banco de dados, a primeira abertura passa tudo para ele. Os arquivos de antes ficam em `/data/antes-do-sqlite`, e o CronologIA nunca os apaga. Se algo não bater (falta de espaço, por exemplo), o CronologIA continua com os arquivos de antes, avisa na aba **Dados** e tenta de novo quando reiniciar.
- **Voltar a uma versão do CronologIA sem o banco**: antes, toque em **Criar backup**. Na versão antiga, abra **Ver backups** e toque em **Restaurar**. Ao atualizar de novo, vale o que foi usado por último, e o outro fica em **Versões anteriores**.
  O **Baixar ZIP** com o **Importar** também serve.

### Começar do zero

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/zero.webp" width="260" alt="O Começar do zero"></p>

**Apagar tudo**, depois de confirmar, apaga tudo, menos as configurações. Antes, uma cópia vai para **Versões anteriores**.

- Precisa do Home Assistant no ar.
- **Saem** o que o CronologIA pôs nos calendários ligados aqui (as rotinas, os remédios, as contas e as manutenções, a série toda), as marcações de **Tomei, Paguei e Feito**, o placar (pontos, prêmios, histórico e extrato) e os **Apagados**.
- **Ficam** os compromissos que você criou fora do CronologIA, mesmo nesses calendários, os calendários escondidos e os que não deixam o CronologIA apagar, as pessoas, os deméritos e as preferências.
- Restaurar a cópia cria esses compromissos de novo; os que já estão lá não se repetem. Se um calendário não deixar apagar algum, a tela diz qual ficou.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/users.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Quem abre este módulo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/quem-abre.webp" width="260" alt="Quem abre este módulo"></p>

Em **Mais › Configurações › Opções › Quem abre este módulo**, quem administra o Home Assistant escolhe quem abre o CronologIA: **Todos da casa** ou **Só alguns**. A lista traz todos os logins do Home Assistant, também o do tablet da parede.

- Quem administra sempre abre.
- Quem não pode abrir vê só um aviso, sem nenhum dado. O CronologIA confere isso em cada pedido, e uma tela que estava aberta fecha na hora.
- Sem ninguém liberado, o nome CronologIA fica no menu só para quem administra. Quando você libera alguém, ele aparece no menu de todos, e quem não pode vê o aviso ao tocar.
- Os outros módulos deixam de mostrar um caminho para o CronologIA a quem não pode abrir.
- A escolha fica fora do backup, porque os logins são só daqui.

O que vem de outro módulo segue a escolha de lá. Quem não abre o GerencIA não vê aqui as contas, os avisos e os cofrinhos dele. Quem não abre o MemorIA não vê a folha do Agora e o **Como se faz**. Quem não abre o OdisseIA não vê o que sai nos próximos dias. A conta que você pôs num calendário, as rotinas e as tarefas das listas continuam para todos.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/keyboard.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Teclas, toques e janelas

### Atalhos no computador

Passe o mouse num botão: ele mostra a tecla dele.

- **F1**: põe o cursor no **Procurar** da janela aberta ou da tela.
- **/**: faz o mesmo na tela. Sem o campo ali, abre o **Calendário › Lista**.
- **F2**: abre o **Adicionar**.
- **F3**: abre a Conversa. Com ela aberta, fecha.
- **Ctrl+Espaço**: faz o mesmo que o F3.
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

### No celular

- O teclado só abre quando você toca num campo.
- Gravando a fala, o Voltar do celular só para de gravar. Com o menu do clipe aberto na Conversa, ele fecha só o menu.

### Procurar, Abrir tudo e Fechar tudo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/procurar-ajustes.webp" width="260" alt="O Procurar das Configurações"></p>

No alto de **Mais › Configurações**, o campo **Procurar** filtra os cartões de todas as abas enquanto você escreve. Acento e maiúscula não contam. O X limpa, e tudo volta. A **Memória da IA** tem o mesmo campo, com duas frases ou mais.

Em **Mais › Rotinas**, o campo procura nas rotinas, nos remédios e nos outros cadastros.

**Abrir tudo** e **Fechar tudo**, à direita do Procurar das Configurações, abrem ou fecham os cartões de todas as abas de uma vez. O aparelho lembra, como no toque em cada um. Numa janela com dois campos que fecham ou mais, o botão fica logo abaixo do título, à direita.

### Caixas de seleção

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/lista-modelos.webp" width="260" alt="Uma caixa de seleção aberta, no CorrerIA"></p>

As caixas de seleção (como **Calendário padrão** ou os horários) abrem uma janela com as opções; a atual vem marcada. O Voltar do celular, o **X** ou tocar fora fecham sem mudar nada. No computador, dá para escolher com as setas e o Enter.

### Campo obrigatório

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/campo-obrigatorio.webp" width="260" alt="Um campo vazio com a borda vermelha, no CorrerIA"></p>

O que não pode ficar vazio tem a borda na cor do módulo: o nome (de um compromisso, de um cadastro, de uma tarefa) e o valor de uma conta. Salvar com ele vazio deixa a borda vermelha até você escrever. No computador, o cursor vai para ele; no celular, o teclado não abre sozinho.

### Mudanças sem salvar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/mudancas.webp" width="260" alt="Salvar as mudanças?"></p>

Numa janela com **Salvar**, se você mudou algo e fecha pelo X, pelo Cancelar, pelo Esc, pelo Voltar ou tocando fora, o CronologIA pergunta **Salvar as mudanças?**. **Descartar** fecha sem salvar e **Salvar** salva. Tocar fora da pergunta continua editando; o Voltar de novo fecha sem salvar.

Um link que chega com a janela aberta, de um aviso ou do CorrerIA, faz a mesma pergunta e abre depois da resposta. Se você continuar editando, ele não abre.

Numa janela aberta de dentro de outra, como o **Aparelho** da rotina, o **Descartar** volta para a janela de antes, com o que você já tinha escrito nela.

Os botões de uma janela (o **Salvar**, o **Adicionar**, a lixeira) ficam presos no fim dela: numa janela comprida, não precisa rolar até eles.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/palette.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Aparência

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/aparencia.webp" width="260" alt="A aba Aparência"></p>

Em **Mais › Configurações › Aparência**:

- **Tema**: vale só para o aparelho. **Sistema**, o de início, segue o claro ou escuro do Home Assistant (fora dele, o do aparelho) e troca na hora. **Claro** e **Escuro** ficam fixos. O fundo e os cartões são os do tema do Home Assistant, os mesmos em todos os módulos.
- **Cor do módulo**: vale para todos, em todos os aparelhos. São 12 cores, as mesmas em todos os módulos: Vermelho, Coral, Laranja, Ouro, Verde, Menta, Turquesa, Azul, Índigo, Lilás, Rosa e Grafite.
- **Cor do dia**: ligada de início. A cor muda sozinha à meia-noite, também com o CronologIA aberto, e é a mesma em todos os módulos (sem o Grafite). Tocar numa cor desliga a Cor do dia e fica com ela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/smartphone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Atalho no celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/atalho.webp" width="260" alt="O Atalho no celular"></p>

Para abrir o CronologIA direto da tela inicial do celular Android, sem passar pelo menu do Home Assistant:

1. Em **Mais › Configurações › Opções › Atalho no celular**, toque em **Copiar**, junto do **Caminho** (algo como `/app/a1b2c3d4_cronologia`).
2. No app do Home Assistant, abra **Configurações > Aplicativo complementar > Gerenciar atalhos**.
3. Em **Atalho fixado**, escolha o tipo **Painel**, cole o caminho, dê um nome e adicione à tela inicial.

Sem o Home Assistant, o cartão não aparece: use o aplicativo CorrerIA do Android.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/globe.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sem o Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-computador.webp" width="620" alt="Os módulos no pé da barra lateral, no computador"></p>

O CorrerIA também funciona fora do Home Assistant, num computador seu ou num servidor alugado, e abre no navegador. O CronologIA fica em `/correria/cronologia`.

- No computador, a lista de módulos fica no pé da barra lateral.
- No celular, toque no nome do módulo, no alto da tela.
- A lista mostra só os módulos que a pessoa pode abrir.
- Sem o Home Assistant, as Configurações mostram só o que funciona no site. A IA e a fala vêm do CorrerIA.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-modulos.webp" width="260" alt="A lista de módulos, no celular"></p>

O passo a passo do site está no manual do CorrerIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/info.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sobre

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/sobre.webp" width="260" alt="O Sobre"></p>

**Mais › Sobre**, a última linha do Mais, mostra:

- quem faz o CronologIA: **CorrerIA Code**;
- as **Novidades da versão**: o que mudou nesta e, em **Versões anteriores**, nas cinco de antes;
- os outros módulos, cada um com uma linha e o link para o GitHub;
- **Relatar problema**: abre o formulário no GitHub, já com o módulo, a versão, o aparelho e como o CorrerIA está instalado. Você confere e conta o que houve;
- o **Meu GitHub**.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/icons/shield.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Segurança

O Home Assistant só deixa o CronologIA abrir as pastas dele (`/data`, `share/cronologia` e `media/cronologia`), a Memória da IA (`share/familia`) e os avisos que os outros módulos deixam em `share`. Nenhum outro programa roda dentro do CronologIA.

### Os serviços de fora

O que sai para cada serviço grátis, só com ele ligado:

- **football-data.org** (`api.football-data.org`): a sua chave, o campeonato, o número do time e as datas. A agenda e as pessoas não vão.
- **TomTom** (`api.tomtom.com`), pelo EconomIA, com a Hora de sair: o texto do **Local** e onde fica a casa.

O CronologIA só faz isto no Home Assistant:

- Lê, cria, edita e apaga compromissos dos calendários. Lê as pessoas, os celulares e as listas de tarefas.
- Marca uma tarefa como feita quando você toca em Concluir. Cria, muda e tira as tarefas do **Levar para o ResolvIA**, só na lista escolhida, e apaga as que você trouxer em **Trazer uma lista**.
- Manda os avisos no celular e escuta os botões deles, os eventos `cronologia_feito` e `cronologia_demerito` e os pontos do ResolvIA.
- Cria os sensores, com **Criar sensores** ligado. Com o **Tempo** ligado, lê a previsão e a lista pública do INMET. Com a **Hora de sair**, manda ao EconomIA o **Local** dos compromissos em que você escolheu o aviso.

Ele não controla nenhuma outra entidade. Só lê outra quando você liga a função que precisa dela: o **Aparelho** de uma rotina, os quilômetros do carro, os sensores que você escolheu para o sono e para as medidas. O CorrerIA entra só pela chave da ligação e faz só o que a tela faz.

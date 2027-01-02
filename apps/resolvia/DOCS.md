<!-- Compilado por tools/build_docs.py; origem: docs/topics -->

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/icon.png" width="96" alt=""></p>

<h1 align="center">ResolvIA</h1>

<p align="center"><a href="https://correria-code.github.io/CorrerIA/#/correria/resolvia"><b>Ver a demonstração do ResolvIA</b></a></p>

Um painel para as **listas de tarefas**.

- **No Home Assistant**, são as listas de lá (`todo.*`): Lista de tarefas local, Shopping list, Alexa, Google Tasks, CalDAV… Nada é copiado: o ResolvIA mostra e edita as mesmas listas.
- **Sem o Home Assistant**, as listas ficam no próprio site, e as do Google Tasks podem aparecer ao lado. Veja **Sem o Home Assistant**.

<p align="center"><a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/correria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/icon.png" width="32" alt="CorrerIA" title="CorrerIA"></a>&nbsp;&nbsp;<img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/icon.png" width="44" alt="ResolvIA" title="ResolvIA">&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/cronologia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/icon.png" width="32" alt="CronologIA" title="CronologIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/memoria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/memoria/icon.png" width="32" alt="MemorIA" title="MemorIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/gerencia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/icon.png" width="32" alt="GerencIA" title="GerencIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/inventaria/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/icon.png" width="32" alt="InventarIA" title="InventarIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/economia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/economia/icon.png" width="32" alt="EconomIA" title="EconomIA"></a>&nbsp;&nbsp;<a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/odisseia/DOCS.md"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/icon.png" width="32" alt="OdisseIA" title="OdisseIA"></a></p>

<table><tr><th colspan="3">Nesta página</th></tr><tr><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/flag.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#primeiros-passos">Primeiros passos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/clock.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#agora">Agora</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/list-checks.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#tarefas">Tarefas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/list.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#listas-e-tarefas">Listas e tarefas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/scan-text.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#trazer-de-mensagem-ou-foto">Trazer de mensagem ou foto</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/calendar-days.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#prazos">Prazos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/repeat.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#tarefas-que-voltam-sozinhas">Tarefas que voltam sozinhas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/paperclip.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#anexos">Anexos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/plug.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#serviço-externo">Serviço externo</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/door-open.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#cômodos-e-equipamentos-inventaria">Cômodos e equipamentos (InventarIA)</a></td><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/trophy.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#recompensas-pontos">Recompensas (pontos)</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/wrench.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#manutenções-e-rotinas-do-cronologia">Manutenções e rotinas do CronologIA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/chart-column.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#gráficos">Gráficos</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/clipboard-list.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#relatório">Relatório</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/mic.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#falar">Falar</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/message-circle.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#conversa-com-a-ia">Conversa com a IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/sparkles.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#ia">IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/sparkles.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#memória-da-ia">Memória da IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/gauge.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#uso-da-ia">Uso da IA</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/zap.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#correria">CorrerIA</a></td><td width="300" valign="top"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/activity.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sensores-no-home-assistant">Sensores no Home Assistant</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/database.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#dados">Dados</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/users.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#quem-abre-este-módulo">Quem abre este módulo</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/keyboard.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#teclas-toques-e-janelas">Teclas, toques e janelas</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/palette.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#aparência">Aparência</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/smartphone.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#atalho-no-celular">Atalho no celular</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/globe.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sem-o-home-assistant">Sem o Home Assistant</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/info.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#sobre">Sobre</a><br><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/shield.svg" width="16" height="16" align="absmiddle" alt="">&nbsp; <a href="#segurança">Segurança</a></td></tr></table>

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/flag.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Primeiros passos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/mais.webp" width="260" alt="O Mais"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/comecar.webp" width="260" alt="O Vamos começar, numa casa nova"></p>

No Home Assistant:

1. Depois de instalar, toque em **Iniciar**.
2. Ative **Mostrar na barra lateral** (e, se quiser, **Watchdog**).
3. Abra o **ResolvIA** pela barra lateral.

No começo, o **Agora** mostra **Vamos começar**: a primeira lista e, com ela, a primeira tarefa.

A barra de baixo tem **Agora**, onde o ResolvIA abre, **Tarefas**, **Adicionar**, **Catálogo** e **Mais**. No celular, arrastar para o lado troca de aba.

O **Mais** é um menu. Cada linha abre a sua tela, e o **‹ Mais** no alto, o Voltar do celular e arrastar para a direita voltam:

- **Listas**: o nome, a cor, o ícone, mostrar ou esconder e criar lista. São dois cartões: **Ativas** e **Inativas**, que começa fechado.
- **Gráficos** e **Relatório**.
- **Consertos**, com **Quem consertou** ligado.
- **Configurações**, com as abas **Integrações**, **Dados**, **Aparência** e **Opções**.
- **Sobre**.

Tocar no título de um cartão fecha ou abre; o aparelho lembra. Nas janelas, o mesmo vale para cada campo de escolhas, como Prazo, Cômodo e Cor. Fechado, o campo mostra ao lado o que está escolhido (**Lista · Casa**, **Prazo · Amanhã**).

### No computador

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/computador.webp" width="520" alt="No computador"></p>

Com a tela larga (1000 pixels ou mais), as abas de baixo viram uma **barra lateral**, com as telas e as **listas**, cada uma com o que falta, e o **Procurar** acima delas. No alto, à direita, ficam a **Conversa**, o **Falar** e o **Adicionar**.

No **Agora**, os cartões do lado da folha do caderno levam ao que mostram: **Atrasados** e **Para hoje**, ao cartão deles; **Próximo prazo** e **Mais cheia**, à lista. As tarefas e as listas ficam em duas colunas, e as janelas abrem no meio da tela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Agora

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/agora.png" width="260" alt="O Agora"></p>

A tela onde o ResolvIA abre. No alto, o caderno diz quantas tarefas estão pendentes, em quantas listas, quantas são para hoje e quantas estão atrasadas. Sem nada pendente, **Tudo resolvido**. Depois vêm **Atrasados** e **Hoje**, o **Comece por aqui**, **Amanhã**, **Próximos 7 dias**, **Mais adiante** e **Voltam sozinhas**.

O número em vermelho ao lado do **Agora** é o que está atrasado ou vence hoje. Sem nada disso, é quantas tarefas esperam no **Comece por aqui**. Um cartão escondido na **Ordem dos cartões** não conta.

**Adiar**, no cartão **Atrasados**, põe o novo prazo no toque: **Amanhã**, **Sábado**, **Próx. semana** ou **Outra data**. O horário continua, e o **Desfazer** volta ao prazo de antes. As tarefas que o CronologIA põe nas listas mudam de data lá.

### Comece por aqui

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/comece.webp" width="260" alt="O Comece por aqui"></p>

São 5 tarefas, ou todas, se houver menos, cada uma com o motivo. As de motivo mais forte vêm primeiro, no máximo 2 da mesma lista enquanto outras têm o que sugerir. As que já estão num grupo de prazo ficam fora.

- Os motivos: há quanto tempo está na lista, se faltam 1 ou 2 para zerar a lista, se vale pontos, se é uma repetição que voltou, se o CronologIA pôs data para hoje ou a data já passou. Sem motivo, vem a ordem da lista: «Primeiro da lista», «2º da lista»…
- O Home Assistant não guarda quando uma tarefa foi criada. O ResolvIA conta a partir do dia em que viu a tarefa pela primeira vez. As listas que guardam «desde quando», como a Problem List, usam essa data.
- **Sugerir com IA**, no fim do cartão, com **Usar IA** ligado: a IA olha as tarefas pendentes, com cômodos, equipamentos e quem faz, e escolhe outras, com o porquê de cada uma. Só roda quando você toca. A escolha fica guardada; **Sugerir de novo** pede outra e **Voltar ao automático** volta para a do ResolvIA.
- A IA dá preferência ao que está atrasado ou vence hoje e ao que dá para resolver em casa. Um **serviço externo sem prazo** ainda não foi combinado com ninguém: entra no máximo um, por último, com o primeiro passo (pedir um orçamento ou marcar o dia).

### Quanto tempo você tem?

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/tempinho.webp" width="260" alt="Quanto tempo você tem?"></p>

Ligue **Tenho um tempinho** em **Mais › Configurações › Opções › No Agora**. O Agora ganha um cartão com **10 min**, **20 min**, **1 hora** e **Outro**. Toque num deles e veja até três tarefas que cabem, das mais urgentes para as outras; **Mostrar outras** traz as seguintes. O que é de um serviço externo não entra.

Cada tarefa ganha o campo **Quanto tempo leva**, no Editar tarefa e na Nova tarefa. Com o **Usar IA** ligado, a IA dá um palpite para as que não têm o tempo dito, todas num pedido só, quando você toca num dos botões do cartão. O palpite aparece como **Cerca de 10 min**; o que você escolhe fica no lugar dele. Sem a IA, o cartão mostra só as tarefas com o tempo dito por você.

Pelo CorrerIA, peça «tenho 20 minutos, o que dá para fazer?».

### Ainda vale?

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/paradas.webp" width="260" alt="Ainda vale?"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/no-agora.webp" width="260" alt="O cartão No Agora, nas Opções"></p>

Ligue **Rever as paradas** em **Mais › Configurações › Opções › No Agora**. Uma vez por mês, o Agora diz quantas tarefas estão paradas. **Rever** mostra uma por vez, da mais velha para a mais nova:

- **Fazer nesta semana**: a tarefa ganha o prazo até sábado (some com o **Controlar prazos** desligado).
- **Deixar para depois**: o ResolvIA não pergunta por ela de novo por 3 meses.
- **Não preciso mais**: a tarefa sai da lista.

No mesmo cartão das Opções, **Parada depois de** diz com quantos dias na lista uma tarefa conta como parada. Vale também para os **Gráficos**, o **Relatório**, o sensor e o CorrerIA.

Cada resposta tem o **Desfazer**. **Agora não** esconde o cartão até o mês seguinte, só para você. Ficam de fora as tarefas com prazo de hoje em diante, as que se repetem e as que vêm do CronologIA.

### Como se faz

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/como-se-faz.webp" width="260" alt="As folhas do MemorIA, no Editar tarefa"></p>

Ligue **Como se faz** em **Mais › Configurações › Integrações › MemorIA**. Em **Nova tarefa** ou **Editar tarefa**, o campo **Como se faz** mostra as folhas do MemorIA, com as mudadas por último na frente. Procure pelo nome ou pelo bloco e escolha a que explica a tarefa. A tarefa ganha o botão **Como se faz**, na lista e na janela **Passos**: um toque abre a folha no MemorIA, com as fotos.

O ResolvIA guarda só o nome da folha: o texto continua no MemorIA. As folhas dos blocos **Só eu vejo** não aparecem aqui. Com a chave desligada, o botão e o campo somem, e a escolha fica guardada. Pelo CorrerIA: «a folha do filtro explica a tarefa Limpar o ar».

### Ordem dos cartões

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/ordem.webp" width="260" alt="A Ordem dos cartões"></p>

No fim do Agora, dos Gráficos e do Relatório, **Ordem dos cartões** abre a lista dos cartões daquela tela. Segure a alça e arraste para mudar a ordem; perto da borda, a janela rola sozinha. A chave **Mostrar** tira o cartão da tela: ele fica na lista, apagado, até você ligar de novo. **Voltar à ordem de sempre** volta só a ordem; os escondidos continuam escondidos.

- Um cartão sem nada para mostrar, ou de uma opção desligada, não aparece e guarda o lugar.
- Cada tela tem a sua ordem: mudar uma não muda a outra.
- No **Agora**, cada pessoa tem a sua ordem e os seus escondidos, pelo login do Home Assistant.
- Nos **Gráficos** e no **Relatório**, vale para todos, no celular e no computador. O **Resumo** e o PDF seguem a tela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/list-checks.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Tarefas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/tarefas.webp" width="260" alt="As Tarefas"></p>

A aba **Tarefas** mostra os pendentes de todas as listas que aparecem; as ocultas ficam fora. Digitar procura no texto, nas observações e, com o InventarIA, no cômodo e no equipamento, sem ligar para acentos nem para a ordem das palavras.

**Agrupar por** junta por **Lista** (de início), **Prazo** (Atrasados, Hoje, Amanhã, Próximos 7 dias, Mais adiante e Sem prazo), **Cômodo** ou **De quem é**, conforme o que está ligado. O **Filtros** e o Agrupar por começam fechados no celular e abertos no computador, e o aparelho lembra como você deixou. No **Filtros**:

- **Concluídos**.
- **Serviços externos**: acha por quem faz (com **Serviços externos** ligado nas Opções).
- **Cômodos** e **Equipamentos**: acham pelo nome ou pela zona (com **Usar cômodos** e **Usar equipamentos** ligados).
- **De quem é**, quando alguma lista é de uma pessoa: **Todos** mostra todas as listas; uma pessoa mostra as dela e as de todos. Abre sempre em quem está usando o ResolvIA; outra escolha vale até fechar o ResolvIA.

### Selecionar: mover, alterar ou apagar vários

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/selecionar.webp" width="260" alt="Selecionar"></p>

Segure uma tarefa ou toque em **Selecionar**, ao lado da contagem. Toque nas outras que vão junto, ou em **Todos**, que pega as que estão à vista. O **×**, o Voltar do celular e sair da tela desfazem a seleção.

- **Mover** (dentro de uma lista): cada tarefa vai com o prazo, a repetição, os pontos, os cômodos, os equipamentos, quem faz e os anexos. A tarefa concluída que você leva para outra lista pelo **Editar** chega concluída, sem contar os pontos de novo.
- **Alterar**: abre uma janela com **Prazo**, **Horário**, **Cômodo**, **Equipamento**, **Quem faz** e **Lista**, cada um começando em **Manter**. Só muda o que você escolher.
- **Apagar**: apaga os marcados das listas que apagam, depois de perguntar. O **Desfazer** põe de volta cada um com tudo o que tinha.
- **Dividir**: veja **Dividir as tarefas**.

O que uma lista não aceita fica como estava: prazo numa lista sem datas, mover de uma lista que não apaga e, numa tarefa com equipamento, o cômodo, que vem dele. O aviso no fim diz quantos mudaram. As manutenções e rotinas do CronologIA não entram: mude por lá.

### Dividir as tarefas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/dividir.webp" width="260" alt="Dividir as tarefas"></p>

Ligue **Dividir as tarefas** em **Mais › Configurações › Opções › Quem faz**. Em **Tarefas** ou numa lista, toque em **Selecionar**, marque duas tarefas ou mais e toque em **Dividir**. A janela já abre com a parte de cada pessoa:

- **Quem está em casa**: vem marcado quem o Home Assistant diz que está em casa. Tire ou ponha pessoas, e a divisão se refaz.
- **Dividir por**: **Quantidade** dá o mesmo número de tarefas para todos. **Pontos** (com os pontos ligados) e **Tempo** (com o **Tenho um tempinho** ligado) igualam a soma. Uma tarefa sem tempo conta 15 minutos; sem pontos, conta 1.
- **Toque numa tarefa** para passar para outra pessoa ou para dizer que alguém não faz aquilo, como o vidro para uma criança pequena. O ResolvIA lembra e não dá mais essa tarefa para ela. O mesmo botão tira.
- **Avisar no celular**: cada pessoa recebe a sua parte, no celular ligado a ela no Home Assistant (**Configurações > Pessoas**).

Nada vale antes do **Dividir**, e o **Desfazer** volta tudo. A tarefa ganha a etiqueta com o nome da pessoa, e o **De quem é** aparece no Editar tarefa, nos **Filtros** e no **Agrupar por**. O aviso do que vence hoje dessa tarefa vai só para ela. A tarefa que se repete volta sem ninguém, pronta para outra divisão.

Pelo CorrerIA, peça «divide a faxina entre a Ana e o Beto»: ele mostra a proposta antes de gravar.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/list.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Listas e tarefas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/inicio.png" width="260" alt="As listas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/lista.png" width="260" alt="Uma lista"></p>

Na aba **Catálogo**, as listas com mais pendentes vêm primeiro. O **Procurar nas listas** filtra pelo nome. O **Agrupar por** junta as listas, e o aparelho lembra:

- **De quem é** (com a opção ligada): cada pessoa e, depois, **De todos**.
- **De onde vem** (com o **De onde vem** ligado nas Opções): as listas que vêm do mesmo lugar. «Notas da Assistente To-do list» vira **To-do list** no grupo *Notas da Assistente*. As outras ficam em **Listas locais**.
- **Nenhum**: um cartão só.

Dentro de uma lista:

- O **+** da barra de baixo adiciona uma tarefa nela. O campo do alto procura nas tarefas.
- Tocar no quadrado conclui, com **Desfazer** no aviso. A alça à direita arrasta para mudar a ordem.
- Os **Concluídos** ficam no último grupo, que começa fechado e tem o **Limpar** no fim.
- **Agrupar por** junta as tarefas por **Prazo** (de início), **Cômodo** (com Usar cômodos) ou **Quem faz** (com Serviços externos). A escolha vale para todas as listas e fica no aparelho. Arrastar vale dentro do grupo quando ele segue a ordem da lista: por Cômodo, por Quem faz e no Sem prazo.
- Um link vira uma etiqueta curta: `https://github.com/fulano/projeto` mostra `fulano/projeto`.

### Nova tarefa e Editar tarefa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/novo-item.webp" width="260" alt="A Nova tarefa"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/item.png" width="260" alt="Uma tarefa"></p>

A **Nova tarefa** abre com a **Tarefa**, a **Lista** e o **Prazo**. Numa lista de compras, a mesma janela se chama **Novo item**. Os outros campos ficam em **Mais detalhes**: fechado, ele diz o que já foi escolhido, e o aparelho lembra se fica aberto. Tocar numa tarefa abre o **Editar tarefa**. Só aparece o que a lista e as opções ligadas permitem:

- **Repete** (veja **Tarefas que voltam sozinhas**).
- **Prazo**: Hoje, Amanhã, Sábado, Próx. semana ou **Outra data**, que abre o mês. **‹** e **›** trocam o mês, e tocar no nome do mês mostra os meses do ano.
- **Horário**, quando a lista aceita: **Dia todo**, **08:00** ou **Outro horário**, de meia em meia hora.
- **Cômodo** e **Equipamento**, com o InventarIA.
- **Quem faz**, com **Serviços externos** ligado.
- **Pontos para quem concluir**, com as Recompensas.
- **Observações** e **Lista**, no fim. Trocar a lista move a tarefa. O **Observações** se desliga em **Mais › Configurações › Opções › Exibição**; as que já existem continuam aparecendo. Desligado, a IA também não escreve observações pela Conversa.

Os campos de texto aumentam puxando o canto de baixo, e o aparelho lembra o tamanho.

**Adicionar e abrir outro**, ao lado do **Adicionar**, deixa a janela aberta, limpa, na mesma lista e no mesmo cômodo, para o próximo. Vale também na Nova lista, no que a IA leu e na janela que o CorrerIA abre.

### A data escrita no nome

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/data-no-nome.webp" width="260" alt="A data escrita no nome"></p>

Na Nova tarefa, «ligar para o dentista sexta às 10h» já vem com o prazo. O trecho fica pintado no campo, o prazo aparece embaixo e, ao adicionar, o trecho sai do nome. Um toque nesse prazo desfaz: a data fica no nome, e a tarefa, sem prazo.

- Valem hoje, amanhã, depois de amanhã, os dias da semana, «dia 15», «15/01», «15 de janeiro», «daqui a 3 dias», «semana que vem», «fim de semana», «mês que vem», «fim do mês» e a hora («às 10h», «às 3 da tarde», «ao meio-dia»).
- O que parece parte do nome fica nele, como «pão de segunda», «segunda via» e «toda sexta».
- Com um prazo já escolhido nos botões, o ResolvIA não mexe em nada. Funciona sem IA e sem internet.

### Lembrar alguém

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/lembrar.webp" width="260" alt="Lembrar alguém"></p>

Em **Editar tarefa**, o botão abre as pessoas que têm o celular ligado no Home Assistant. A escolhida recebe «Ana lembrou», com o nome da tarefa e os botões **Concluir** e **Mais tarde (1 h)**. É um lembrete por tarefa a cada hora. O aviso sai do celular quando a tarefa é feita em qualquer lugar.

### Passos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/passos.webp" width="260" alt="Os passos"></p>

Na **Nova tarefa** (em **Mais detalhes**) e no **Editar tarefa**, escreva um passo por linha ou cole a lista inteira. Na lista, a tarefa mostra quantos já foram («3 de 7»). Um toque nela abre a janela **Passos**, com cada um para riscar, o **Editar tarefa** e o **Concluir**.

Quando uma tarefa que se repete volta, os passos voltam sem riscos. Eles ficam no ResolvIA: a Alexa e a lista do Home Assistant mostram só o nome da tarefa. No **Trazer** do CronologIA, vão para as observações da rotina.

### Quando chegar em

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/quando-chegar.webp" width="260" alt="Os lugares, na Nova tarefa"></p>

Na **Nova tarefa** (em **Mais detalhes**) e no **Editar tarefa**, escolha um ou mais lugares do mapa do Home Assistant (Casa, Mercado, Trabalho). Quem chega a um deles recebe a tarefa no celular, com os botões **Concluir** e **Mais tarde (1 h)**. Se a lista é de uma pessoa, só ela recebe.

- Mais de 5 tarefas no mesmo lugar chegam num aviso só. Quem sai e volta em menos de 15 minutos não recebe de novo.
- O celular precisa do app do Home Assistant com a localização ligada. A janela da tarefa diz de quem falta.
- Um lugar novo se marca no Home Assistant, em **Configurações > Áreas, etiquetas e zonas**.
- No **Trazer** do CronologIA, o lugar não vai.

### Personalizar uma lista

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/personalizar.webp" width="260" alt="Personalizar"></p>

Em **Mais › Listas**, toque na lista. A janela **Personalizar** tem o nome, a **Cor**, o **Ícone**, o **De quem é** e, em **Opções**, o **Mostrar a lista** e os **Prazos**.

- **Sem cor** deixa a lista nas cores do tema, e **Sem ícone**, sem o quadrinho. **Padrão** volta à cor e ao ícone automáticos.
- **De quem é** aparece com **Mais › Configurações › Opções › Exibição › De quem é** ligado: **Todos** (o de início) ou uma pessoa. O aviso de prazos de uma lista com dono vai só para essa pessoa, e no CronologIA a lista só aparece para ela. Desligado, todas as listas valem para todos, e o que estava escolhido fica guardado. Se o CronologIA já tinha o dono de alguma lista, ele vem sozinho, uma vez.
- Com o CronologIA, cada pessoa aparece na cor escolhida lá, em **Mais › Família**: nos botões, nos Filtros, no **Quem recebe**, no **Quem fez?** e no **Agrupar por**.

### O que dá para fazer em cada lista

Depende de onde a lista vem, e o ResolvIA só mostra o que ela aceita. A Lista de tarefas local aceita tudo: prazo, horário, observações e mudar a ordem. A Shopping list aceita mudar a ordem, mas não prazos. As da Alexa aceitam adicionar, editar e apagar.

O **prazo** (veja **Prazo nas listas sem data**) e as **observações** valem em todas. Onde a lista não aceita observações, elas ficam guardadas no ResolvIA, pelo nome da tarefa:

- Aparecem na tarefa, no **Editar**, em **Tarefas** e no CorrerIA, e a IA lê e escreve nelas. Não aparecem no app da Alexa nem na tela de listas do Home Assistant.
- Concluída, a tarefa fica com elas. Renomeada aqui, leva junto. Movida para uma lista que aceita observações, elas vão para o Home Assistant. Apagada, em qualquer lugar, perde.
- Entram no exportar e no backup, e saem no **Começar do zero**.

### Sem conexão

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/sem-conexao.webp" width="260" alt="O cartão Vai quando a conexão voltar"></p>

Com o ResolvIA já aberto, o celular pode ficar sem sinal, no mercado ou na garagem. O que você adicionar ou marcar fica guardado no aparelho, no cartão **Vai quando a conexão voltar**, que aparece no **Agora**, em **Tarefas** e na lista de onde é. Quando a conexão volta, vai tudo sozinho, uma vez só, com o prazo, a repetição, os pontos, os cômodos, os equipamentos e quem faz. Se você fechar o ResolvIA antes, ele manda na próxima vez que abrir.

- Um toque no que é novo abre a janela, para mudar antes de ir. O **X** desiste: o novo não vai, e o que estava marcado volta a ficar como era.
- O que outra pessoa já concluiu ou apagou não é mandado. A tarefa que repete e já voltou com outro prazo não é concluída de novo.
- O que não for aceito (a lista não existe mais, por exemplo) fica no cartão com o motivo e o **Tentar de novo**, e conta no número vermelho do **Agora**.
- Num aparelho usado por mais de uma pessoa, cada uma vê e manda só o que é dela.
- **Editar**, **Apagar**, **Mover**, **Adiar** e os anexos precisam da conexão: a janela fica aberta com o que você escreveu e diz o motivo.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/scan-text.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Trazer de mensagem ou foto

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/colar.webp" width="260" alt="Colar mensagem"></p>

A IA lê uma mensagem, uma foto ou um PDF e separa cada coisa da lista.
Você confere e corrige antes de guardar.
No **Adicionar**:

- **Colar mensagem**: cole uma mensagem do WhatsApp, um e-mail ou uma anotação.
- **Escolher fotos ou PDF**: prints ou fotos da galeria, ou um PDF. No app do Home Assistant no Android, vem uma foto por vez: use **Mais fotos** na revisão para juntar outras.
- **Digitalizar com IA**: abre a câmera dentro do ResolvIA para fotografar um papel, mesmo escrito à mão. Dá para tirar várias páginas e usar a lanterna. Na primeira vez, o celular pede permissão de câmera. Sem https, abre a câmera do próprio celular, uma foto por vez.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/importar.png" width="260" alt="A lista lida pela IA"></p>

Embaixo de cada linha fica a lista para onde ela vai, sugerida pela IA (comprar leite → a lista de compras, consertar a pia → Casa), e, com o InventarIA, o cômodo e o equipamento. Toque para trocar. **Todos em** manda todos para uma lista só. Uma linha com mais de 255 letras não perde nada: o nome vai até ali, e o resto entra nas **Observações** da tarefa. Os três botões ficam em **Fotos e mensagens**, na Nova tarefa, e no ícone ao lado do campo de adicionar de uma lista.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/calendar-days.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Prazos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/outra-data.webp" width="260" alt="Outra data"></p>

O que tem prazo aparece no **Agora**, junto por dia. Prazo é só o que você define. Algumas integrações preenchem sozinhas a data das tarefas: a Problem List, por exemplo, põe ali desde quando o aparelho está fora do ar. Essa data aparece só como informação, em cinza: não atrasa, não entra no **Agora** nem no número da aba, e o CronologIA também não a trata como prazo.

As tarefas com prazo aparecem também no CronologIA, no **Agora** e no calendário, com a integração com o ResolvIA ligada lá. O aviso de prazos vem só daqui.

**Desligar os prazos**:

- Numa lista: em **Mais › Listas › (a lista) › Controlar prazos**.
- Em tudo, deixando as datas para o CronologIA: em **Mais › Configurações › Opções › Prazos › Controlar prazos**. Somem o que vence do Agora, o campo Prazo da tarefa e a opção de prazos em Personalizar. As datas que as tarefas já têm continuam guardadas e aparecem em cinza. No CronologIA, o **Adicionar › Tarefa** também deixa de oferecer prazo.

### Prazo nas listas sem data

Nas listas que não aceitam data (as da Alexa, a Shopping list), o prazo fica guardado no ResolvIA, pelo nome da tarefa. Ele vale como qualquer prazo: fica vermelho quando atrasa e entra no **Agora**, no **Avisar o que vence hoje**, no **Relatório**, na repetição e no CorrerIA. O **Adicionar › Tarefa** do CronologIA e a **Nova tarefa** do InventarIA também põem prazo nessas listas.

- Ele não aparece no app da Alexa nem na tela de listas do Home Assistant.
- Concluída, a tarefa fica sem o prazo, e o **Desfazer** devolve. Apagada, em qualquer lugar, perde. Renomeada aqui, leva junto; renomeada lá fora, perde.
- Entra no exportar e no backup.

### Avisar o que vence hoje

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/aviso-prazos.webp" width="260" alt="O cartão Prazos"></p>

Em **Mais › Configurações › Opções › Prazos**, desligado de início. Uma vez por dia, no horário escolhido (08:00 de início, de meia em meia hora), cada pessoa recebe no celular o que vence hoje nas listas dela e nas de todos: um por linha, com o horário quando tem, e quantos estão atrasados. Tocar no aviso abre o **Agora**.

- **Quando avisar**: **Na véspera**, **3 dias antes** ou **Outro** (até 30 dias) põem no mesmo aviso o que vence naquele dia, também quando nada vence hoje.
- **Quem recebe**: um botão para cada pessoa; toque para tirar ou pôr. De início, todos recebem. O aviso vai para os celulares ligados à pessoa no Home Assistant, em **Configurações > Pessoas**. Quem não tem aparece como «sem celular».
- Se faltou luz ou o ResolvIA estava parado no horário, o aviso sai quando ele volta, no mesmo dia, e diz isso. Os dias parados não viram avisos.
- Se uma lista não responder no horário, o aviso espera por ela até meia hora. Se ela continuar sem responder, ele sai com o que há nas outras e diz qual faltou. Uma lista que você não usa mais não segura o aviso se estiver escondida.
- **Testar no meu celular** manda o aviso de hoje para você, mesmo fora dos escolhidos.
- Se nada vence para alguém, essa pessoa não recebe. Valem as listas que aparecem e que têm prazo.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/repeat.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Tarefas que voltam sozinhas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/repetir.webp" width="260" alt="O Repete"></p>

Ligue **Mais › Configurações › Opções › Repetição › Repetir tarefas** (numa instalação nova, começa desligado). Depois, abra uma tarefa e escolha em **Repete**:

- **Depois de concluir**: volta N dias depois de feita (todo dia, 2 ou 3 dias, 1 ou 2 semanas, 1 mês ou outro número de dias).
- **Dias da semana**: volta no próximo dia marcado (D S T Q Q S S), como o lixo reciclável toda segunda.
- **Todo mês**: volta todo mês naquele dia, como uma conta no dia 5. O dia 31 vira o último dia num mês mais curto.
- **Todo ano**: volta no mesmo dia e mês, como o IPTU em 10 de janeiro. O 29 de fevereiro cai no dia 28 nos anos sem ele.
- **De meses em meses**: volta a cada 6 meses (ou outro número, até 120), num dia do mês, como o filtro e a vacina. A conta parte do prazo escolhido.

Sem o dia (nenhum marcado na semana, ou o número vazio), o **Salvar** não fecha a janela e pede o que falta.

Exemplo: «Passar pano» com **3 dias**. Você conclui no domingo, e ele volta como pendente na quarta, logo no começo do dia. Se a lista aceita datas, ele volta com prazo **Hoje**.

**Somente dias úteis**: a volta que cairia num sábado, num domingo ou num feriado nacional vai para o dia útil seguinte. **Todo dia** vira todo dia útil, e a conta do dia 2 que cai em Finados volta no dia 3. Os feriados vêm da internet (a BrasilAPI) uma vez por ano, com **Controlar prazos** ligado. Sem internet, o ResolvIA calcula as datas, também o Carnaval, a Sexta-feira Santa e o Corpus Christi, com a tabela de **Mais › Configurações › Dados › Tabelas**, que se atualiza sozinha todo dia. O prazo que cai num feriado mostra o nome dele ao lado da data.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/tabelas.webp" width="260" alt="O cartão Tabelas"></p>

**Quando ela volta**: menos no **Depois de concluir**, a tarefa volta no dia certo do calendário, não importa quando foi feita.

- Numa lista com prazos, ela volta no dia seguinte ao que foi feita, já com o próximo dia como prazo. Sem prazos, volta no próprio dia.
- O próximo dia conta a partir do prazo: a conta de 10 de novembro, paga no dia 2, volta para 10 de dezembro.
- Feita com semanas de atraso, ela vai para o próximo dia que ainda não passou.
- Numa tarefa sem prazo, o prazo já vem preenchido com o primeiro dia.

**O que mais saber**:

- Funciona também se você concluir pela Alexa, pela tela do Home Assistant ou por automação.
- Se as concluídas forem apagadas antes da hora, a tarefa é criada de novo. Desmarcar a tarefa antes da hora cancela a volta daquela vez. Apagar uma tarefa pendente remove a repetição.
- Todas as repetições aparecem embaixo da chave, com a lista e quando cada uma volta; o **X** para de repetir, com uma pergunta antes. As próximas voltas ficam em **Voltam sozinhas**, no Agora, com Controlar prazos ligado.
- No CronologIA, as tarefas aparecem por frequência: as de todo dia primeiro, e as que não se repetem por último.
- Desligar a chave só pausa: nada volta sozinho até você ligar de novo. Para tirar todas, toque em **Apagar** embaixo da chave. As tarefas continuam nas listas.
- Repetições pausadas que sobraram de antes aparecem no mesmo lugar, com o botão **Apagar**.

Para uma rotina com horário na agenda, use a **Rotina da casa** do CronologIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/paperclip.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Anexos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/anexos.webp" width="260" alt="Os Anexos"></p>

As fotos e os PDFs de uma tarefa: um boleto, uma guia, um orçamento, um manual, uma nota fiscal. São quantos você quiser, de até 15 MB cada. Na Nova tarefa, ficam em **Mais detalhes**; no Editar tarefa, logo abaixo do nome. **Tirar foto** abre a câmera, e **Escolher arquivo** pega uma foto ou um PDF. A foto diminui antes de ir; o PDF vai como está. Na lista, a tarefa mostra quantos tem. Cada anexo mostra o nome, o tipo, o tamanho e a data, com:

- **Baixar**: o arquivo com o nome que tinha.
- **Apagar**: pergunta antes. Um anexo já salvo sai da tarefa na hora.
- **Ler com a IA** (com **Usar IA** ligado): a IA sugere o nome da **Tarefa** e o **Prazo**, como o vencimento de um boleto. Cada sugestão tem o seu **Usar**, e nada muda sem ele e sem o Salvar. Número de série, IMEI, telefone, CPF, cartão, conta de banco e linha digitável ficam de fora.
- **Mandar ao Gemini Notebook** (com o CorrerIA ligado aqui e conectado ao Gemini Notebook lá): uma cópia vai para o notebook. Embaixo do nome aparece como foi: **Na fila do CorrerIA**, **Enviado ao Gemini Notebook em 13/12** ou o erro.

O que mais saber:

- Os anexos acompanham a tarefa ao renomear ou mover. Vão no .zip do Exportar e do backup e voltam no Importar e no Restaurar.
- Os de uma tarefa apagada ficam com ela nos **Apagados**, e o **Trazer de volta** devolve os dois. O que sobrou de uma janela fechada sem salvar sai depois de 30 dias.
- Só as tarefas têm anexos: as listas e o histórico, não.
- O ResolvIA confere o que o arquivo é pelo conteúdo, não pelo nome: vale PDF, JPG ou PNG.
- Pelo CorrerIA, uma foto mandada com um pedido, como «põe na tarefa do piso» ou «cadastra a tarefa trocar a lâmpada», fica guardada na tarefa. Ele vê só os nomes dos anexos, nunca o conteúdo.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/plug.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Serviço externo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/servico.webp" width="260" alt="Quem faz"></p>

**Quem faz** diz se a tarefa é com vocês (**Nós mesmos**) ou com um **Serviço externo**: um eletricista, a assistência técnica, a diarista. Dá para escrever quem, ou deixar em branco. A tarefa ganha uma etiqueta com o capacete e o nome, e a busca de **Tarefas** acha por quem faz. O **Sugerir com IA** e a **Conversa** sabem que o que vocês fazem é chamar, marcar ou cobrar.

Para não usar, desligue **Mais › Configurações › Opções › Quem faz › Serviços externos**: somem o campo, as etiquetas, o filtro e o gráfico **Quem faz**, e a IA não fica sabendo quem faz. O que já estava marcado fica guardado e volta ao religar.

### Quem consertou

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/consertos.webp" width="260" alt="Os Consertos"></p>

Ligue em **Mais › Configurações › Opções › Quem faz**. Ao concluir uma tarefa de **Serviço externo**, o ResolvIA pergunta quem fez, o telefone, o valor, o dia e a garantia do serviço. Ela começa no prazo que a lei dá para reclamar, da tabela **Prazos do Código do Consumidor** (**Mais › Configurações › Dados › Tabelas**); quem prometeu mais, escolha **6 meses**, **1 ano** ou **Outra data**. **Agora não** fecha sem guardar. Uma tarefa que volta toda semana, como a diarista, não pergunta.

- Com o GerencIA, **Lançar no GerencIA** põe o valor lá como despesa paga, no dia do conserto, na categoria de manutenção se houver uma. Vai uma vez só: mudou o valor depois, mude lá também.
- Na próxima tarefa do mesmo equipamento, ou com o mesmo nome em **Quem faz**, aparece quem consertou da outra vez, quanto cobrou, a garantia e o botão **WhatsApp**.
- Tudo fica em **Mais › Consertos**, para corrigir, apagar ou pôr um conserto antigo (**Novo conserto**). Com o InventarIA, os consertos aparecem também na ficha do item.
- O **WhatsApp** usa o código do país da casa, o do Home Assistant ou o do site. Um telefone de outro país, escreva com o **+** e o código.
- O telefone fica só na casa: a IA e o CorrerIA sabem quem consertou, o valor e a garantia, mas não o telefone.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/door-open.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Cômodos e equipamentos (InventarIA)

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/comodos.webp" width="260" alt="O cartão InventarIA"></p>

Com o **InventarIA**, cada tarefa pode dizer em que cômodo é e de que equipamento é. Ligue em **Mais › Configurações › Integrações › InventarIA › Usar cômodos** e, no mesmo cartão, **Usar equipamentos** (desligados de início).

**Usar cômodos**:

- Cada tarefa pode ter um cômodo ou vários. **Todos** marca tudo, e **Nenhum** limpa. Eles aparecem como etiquetas, na cor escolhida no InventarIA; com todos marcados, uma só: **Todos os cômodos**.
- Ao ler uma mensagem, uma foto ou o Falar, a IA sugere o cômodo de cada tarefa, e dá para trocar. O **Sugerir com IA** junta o que dá para fazer no mesmo lugar.
- O **CronologIA** mostra o cômodo das tarefas e pede o cômodo em **Adicionar › Tarefa**.

**Usar equipamentos**:

- A tarefa pode apontar para itens do InventarIA, um ou vários (**Outro equipamento**). A lista mostra os 10 primeiros, e o **Ver mais** traz o resto.
- Com equipamento, o cômodo é o dele, e acompanha o item que muda de cômodo no InventarIA.
- Na lista, com um equipamento aparecem o cômodo e o equipamento. Com vários, uma etiqueta só: **Vários equipamentos** ou **Vários cômodos**. Abra a tarefa para ver quais são.
- A IA e o CronologIA também usam o equipamento.

**Usar bens**: para o que fica fora de casa (casa, terreno, carro), se o InventarIA usa **Bens**. A tarefa pergunta primeiro onde: **Nenhum**, o de início; **Casa**, com os cômodos e os equipamentos dela; ou **Bens**, com os bens, sem cômodo para escolher. O Bens não aparece como um cômodo da lista nem no **Todos**. Ele liga também sozinho, sem os cômodos e os equipamentos.

**No InventarIA**, a ficha de cada item mostra as tarefas abertas ligadas a ele. **Nova tarefa** abre a janela **Nova tarefa** daqui, já com o item escolhido; antes, abra o ResolvIA uma vez. Tocar numa tarefa abre o **Editar tarefa** dela, e o ✓ ao lado conclui sem sair do InventarIA.

O ResolvIA só lê os cômodos e os itens, sem mudar nada lá. Os de cada tarefa ficam guardados pelo nome dela e entram no exportar e no backup.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/trophy.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Recompensas (pontos)

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/pontos.webp" width="260" alt="O cartão CronologIA"></p>

As tarefas daqui podem valer pontos no placar do CronologIA. Precisa do CronologIA, com a integração com o ResolvIA e o placar ligados lá.

1. Em **Mais › Configurações › Integrações › CronologIA**, ligue **Usar recompensas** (começa desligado). O cartão mostra se achou o placar, quem participa e para quem vão os seus pontos.
2. Abra uma tarefa e escolha **Pontos para quem concluir**: +5, +10, +20, +30, +50 ou outro valor. A tarefa passa a mostrar os pontos ao lado do nome.
3. Ao concluir, os pontos vão para a pessoa ligada ao seu login do Home Assistant, ou para quem você escolher em **Quem fez?**. Com duas pessoas no placar, o aviso tem **Foi** e o nome da outra, para trocar. Desmarcar a tarefa tira os pontos do dia.

- Os pontos ficam pelo nome da tarefa em cada lista: valem também quando ela volta. A mesma tarefa no mesmo dia conta uma vez só, mesmo concluída no CronologIA.
- Concluir pela Alexa ou pela tela do Home Assistant não dá pontos, porque o ResolvIA não sabe quem foi.
- Com o CronologIA fechado, os pontos esperam ele abrir, se faz menos de 2 dias que ele fechou. O que espera não vai no backup, e o **Começar do zero** tira.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/wrench.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Manutenções e rotinas do CronologIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/levar-resolvia.webp" width="260" alt="O Levar para o ResolvIA, no CronologIA"></p>

No CronologIA, o **Levar para o ResolvIA**, em **Tarefas do ResolvIA**, põe as manutenções e as rotinas da casa como tarefas numa lista daqui, escolhida lá. Cada uma aparece uma vez, com a próxima data e, com **Usar recompensas** ligado, os pontos dela.

- **Concluir** aqui vale como Feito no CronologIA. Os pontos vão para quem concluiu ou para quem você escolher em **Quem fez?**, com o **Foi…** do aviso para trocar. Logo depois, a tarefa volta pendente com a data seguinte.
- **Desmarcar** (ou **Desfazer**) desfaz no CronologIA também. **Apagar** tira da lista até a próxima data.
- Tocar na tarefa abre o **Editar** do próprio CronologIA, por cima daqui. Sem o CronologIA aberto no Home Assistant, a janela só mostra o nome, a data, os pontos e as observações.
- Nas observações vai uma marcação, `[cr:…]`, que liga a tarefa à do CronologIA. O ResolvIA a esconde.

### Levar uma lista para o CronologIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/trazer-lista.webp" width="260" alt="O Trazer uma lista, no CronologIA"></p>

No CronologIA, o **Trazer uma lista para o CronologIA**, também em **Tarefas do ResolvIA**, transforma as tarefas de uma lista daqui em **Rotinas da casa** de lá. As que se repetem viram «Depois de feita» com os mesmos dias, e os pontos vão junto. As tarefas levadas saem da lista daqui e perdem a repetição, os pontos, o cômodo e o equipamento, para não voltarem sozinhas. Com o ResolvIA fechado nessa hora, ele faz isso ao abrir, e também guarda o prazo e o cômodo de uma tarefa criada lá.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/chart-column.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Gráficos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/graficos.webp" width="260" alt="Os Gráficos"></p>

Em **Mais › Gráficos**. Uma frase no alto de cada um fica verde quando melhora e vermelha quando piora. Os gráficos só mostram: nada dentro deles abre outra tela.

- **Resumo**: os pendentes, os concluídos nos últimos 7 dias com os criados ao lado e, com prazos, os atrasados e os de hoje.
- **Atrasados ao longo do tempo** (com **Controlar prazos**), **Criados × concluídos por semana** e **Há quanto tempo estão pendentes**: vêm do histórico que o ResolvIA guarda.
- **Por lista**: as 6 com mais pendentes; «+N listas» diz quantas faltam.
- **Por cômodo** e **Por equipamento** (com os dois ligados): uma tarefa com dois equipamentos conta nos dois e nos cômodos deles. Estes três mostram também os atrasados e quanto cada um mudou em 7 dias; a frase fica vermelha quando os pendentes cresceram, e diz onde.
- **Por prazo** (com **Controlar prazos**): atrasados, hoje, próximos 7 dias, mais adiante e sem prazo. A frase diz quanto os atrasados são dos que têm prazo, ou «Nada atrasado».
- **Concluídos por pessoa**: as últimas 4 semanas, cada pessoa na cor dela.
- **Repetidos: em dia × atrasados** (com **Repetir tarefas**): os últimos 90 dias.
- **Quem faz** (com **Serviços externos** e alguma tarefa de fora): nós mesmos × serviço externo, e quantos de fora estão atrasados.

As listas ocultas e os concluídos ficam fora.

### Histórico dos gráficos

O ResolvIA guarda o que alimenta os gráficos de tendência, o Relatório e o CorrerIA. Fica para sempre; para apagar o mais velho, escolha o prazo em **Dados › Onde ficam os dados › Mais opções**. Ele conta a partir do dia em que começou: nada é inventado para trás. Com poucos dados, o gráfico diz quando aparece, como «O gráfico aparece com 2 semanas de histórico.».

- **O retrato do dia**: as pendentes, as atrasadas, as que vencem hoje, as criadas e as concluídas de cada lista; as pendentes de cada cômodo e equipamento; e as pendentes e atrasadas de cada pessoa. É tirado quando uma lista muda e a cada 15 minutos.
- **As conclusões**: quando, por quem e se foi no prazo. Quem concluiu vem de quem estava na tela do ResolvIA ou do Home Assistant, dos pontos do placar, do **Foi Beto** ou do CorrerIA; sem saber, fica sem pessoa. Desfazer em até 30 minutos tira a conclusão.
- **A idade**: as tarefas que já estavam nas listas quando o ResolvIA começou a contar aparecem como «Desde» a data.
- O histórico guarda os nomes das pessoas e o nome das tarefas que se repetem. O texto das outras tarefas, não.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/clipboard-list.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Relatório

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/relatorio.webp" width="260" alt="O Relatório"></p>

Em **Mais › Relatório** e, no computador, na barra lateral: as tarefas abertas das listas marcadas, com os números, os gráficos e quando foi gerado. As listas ocultas não entram.

- **Filtros**: a lista (todas as marcadas ou uma só) e o **Mostrar o que falta**, que põe uma parte por lista, com o dono e os atrasados primeiro. O aparelho lembra.
- **Baixar PDF**, embaixo dos Filtros: o celular abre o arquivo, de onde dá para imprimir ou compartilhar. O PDF sai sempre claro, igual à tela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/mic.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Falar

O **microfone** fica no alto da tela, à direita. Toque, fale e toque em **Pronto**. São 2 minutos de cada vez, de início; em **Configurações › Integrações › Falar › Mais opções**, escolha de 1 a 5. O que você falou vira texto, e você confere antes de guardar.

Fale o que precisa: «comprar pilhas, trocar a lâmpada da sala e ligar para o encanador». A IA separa cada coisa e sugere a lista dela; dá para trocar uma por uma. Dentro de uma lista, na dúvida, fica nela. Sem IA, o ResolvIA separa pelas vírgulas e pelo «e».

O X fecha sem mandar nada.

### Quem transforma a fala em texto

São duas peças: a **fala para texto** só escreve o que ouviu; quem entende é a IA. Em **Mais › Configurações › Integrações › Falar**, o cartão diz se está pronto e com quem. Em **Passar a fala para texto**, escolha:

- **Automático**: a do assistente de voz preferido do Home Assistant (**Configurações > Assistentes de voz**). Com o Home Assistant Cloud ela já vem pronta, em português.
- **Outra do Home Assistant**, como Whisper ou Google AI. O assistente de voz de lá não muda. Se a escolhida sumir, o ResolvIA volta para a automática.
- **Gemini pelo CorrerIA** e **ChatGPT pelo CorrerIA**: aparecem com o **CorrerIA** ligado aqui e a chave de cada um lá. O áudio sai da casa: embaixo da escolha, o cartão diz para onde ele vai e o que a empresa faz com ele.

**Verificar de novo** procura as falas para texto na hora. Sem nenhuma, **Como configurar** mostra os passos: com o Home Assistant Cloud, já vem pronta; sem ele, instale o app Whisper e aceite a integração que o Home Assistant oferecer.

### Se o microfone não aparece ou não abre

- Ele só aparece com uma fala para texto pronta e a **Usar IA** ligada.
- Ele precisa do Home Assistant num endereço com https, como o do Home Assistant Cloud, ou do app do celular. Num endereço http, o navegador não deixa usar.
- Na primeira vez, o navegador ou o app do celular pede permissão. Bloqueado, libere no cadeado ao lado do endereço ou nas permissões do app.
- O áudio não fica guardado no ResolvIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/message-circle.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conversa com a IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/conversar.webp" width="260" alt="A Conversa"></p>

O **balão**, ao lado do microfone, abre a Conversa. Pergunte sobre a tela em que está ou sobre qualquer outro assunto, escrevendo ou falando. Com **Usar IA** desligado, o balão some. Cada mensagem conta no **Uso da IA**.

**O que ela vê**: quem está usando o ResolvIA, as listas visíveis e de quem é cada uma, as tarefas pendentes (com o prazo, os pontos, o cômodo, o equipamento, as observações e a repetição) e as concluídas. Pergunte «o que é mais urgente aqui?» ou «o que está atrasado?».

**O que ela faz**: peça «adiciona pilhas e lâmpada na lista Casa» ou «conclui passar pano». Ela mostra cada ação num cartão e só faz quando você toca em **Fazer** (ou **Fazer todas**).

A conversa fica no aparelho enquanto o ResolvIA está aberto, também se você fechar a janela. **Nova conversa** começa outra. Se o espaço do aparelho acabar, as mensagens mais antigas saem, e a tela diz.

### Mandar fotos e arquivos na Conversa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/clipe.webp" width="260" alt="O clipe da Conversa"></p>

O **clipe**, à esquerda da caixa, manda junto fotos e PDFs, quantos couberem num pedido:

- **Tirar foto**: a câmera do ResolvIA, várias fotos seguidas. **Pronto** volta com todas.
- **Escolher fotos**: a galeria.
- **Escolher arquivo**: fotos e PDFs.

**Adicionar mais**, embaixo dos arquivos, abre o mesmo de novo. No app do Home Assistant no Android, a galeria entrega um arquivo por vez: escolha um e toque em **Adicionar mais**. No computador, o **Ctrl+V** com uma foto ou um PDF copiado também anexa; um texto colado vai para a caixa. Na conversa fica só o nome do arquivo.

As células copiadas de uma planilha entram na caixa como texto.

A IA olha o arquivo para responder e pode propor adicionar às listas o que vê.

**Falar na Conversa**: com a caixa vazia, o botão redondo da direita é o microfone; quando você escreve, ele vira o Enviar. Ouvindo, ele vira o **Pronto**, e o clipe dá lugar ao **Cancelar**, que para sem mandar nada. Com um arquivo anexado, o **Falar** fica ao lado do **Enviar**, e o que você fala vai junto.

### Perguntas prontas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/perguntas.webp" width="260" alt="Editar perguntas"></p>

Com a conversa vazia, aparecem 6 perguntas: é só tocar. Depois, o ✨ ao lado da caixa abre as mesmas.

Em **Editar perguntas**, toque numa para mudar o texto; o ✕ tira, e **Adicionar** põe outra. **Mais perguntas** traz até 20 modelos: um toque põe na lista. **Padrão** volta às de início. Tudo fica guardado no aparelho.

### «Como faço para…?»

Na Conversa, pergunte como se faz ou onde fica uma coisa do ResolvIA, do seu jeito: «como faço para receber aviso do que vence hoje?», «onde ligo os pontos?», «dá para dividir as tarefas?». A resposta vem curta, tirada deste manual e do que está ligado.
Embaixo dela, o **Abrir** leva à tela, abre o cartão e mostra o lugar com um contorno; nada é ligado sozinho.
Se o manual não fala do assunto, a resposta diz que não achou.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/ia-ajustes.webp" width="260" alt="O cartão IA"></p>

O ResolvIA não tem IA própria e não guarda chave de API. Ele usa a IA que você configurou no Home Assistant ou, pelo CorrerIA, o Claude, o Gemini e o ChatGPT. Dá para trocar quando quiser.

Em **Mais › Configurações › Integrações › IA**, a chave **Usar IA** liga e desliga tudo o que usa IA, em todos os aparelhos.
Começa ligada. Desligada, somem o **Colar mensagem**, o **Escolher fotos ou PDF**, o **Digitalizar com IA**, o **Falar**, a **Conversa**, o **Sugerir com IA** e o **Uso da IA**.

### Uma IA para cada uso

- **Para conversar**: a Conversa, o Falar, as mensagens coladas e as sugestões.
- **Para ler fotos e PDFs**: o Escolher fotos ou PDF, o Digitalizar com IA e a Conversa com um arquivo. Começa **Igual à de conversar**.

«Padrão do Home Assistant» usa a IA preferida de lá, em **Configurações > Sistema > Geral**. Assim uma IA mais barata, como o Claude Haiku ou o Gemini Flash-Lite, conversa, e uma mais caprichada, como o Claude Sonnet, lê as fotos. **Verificar de novo** confere se a IA está pronta.

### Claude, Gemini e ChatGPT pelo CorrerIA

1. No CorrerIA, ponha a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter e ligue **Dividir com os outros módulos**, em **Chaves para os módulos**.
2. Aqui, em **Mais › Configurações › Integrações › CorrerIA**, ligue **Usar com o CorrerIA**.
3. Nas caixas da IA, escolha **Claude pelo CorrerIA**, **Gemini pelo CorrerIA**, **ChatGPT pelo CorrerIA** ou **OpenRouter pelo CorrerIA**.

- A chave fica só no CorrerIA. As fotos e os PDFs vão por ele. Se passarem do tamanho que cabe num pedido, a tela diz.
- O **OpenRouter pelo CorrerIA** tem modelos grátis, com limite por dia. Ele não lê PDF nem pesquisa na internet, e alguns modelos dele não leem foto.
- Cada módulo tem um limite de pedidos por dia, de início 200. Ele fica no CorrerIA, em **Chaves para os módulos**.
- Se a chave sair do CorrerIA ou você desligar a ligação aqui, a IA escolhida continua na caixa, só com o nome, e o alto do cartão diz por quê. O ResolvIA fica sem IA até você escolher outra: ele nunca troca sozinho.
- No limite, o ResolvIA diz «O limite do dia no CorrerIA acabou. Tente de novo em …». Se o CorrerIA recusa, «O CorrerIA não deixou: confira Chaves para os módulos no CorrerIA». Sem resposta, «O Claude pelo CorrerIA não respondeu. Tente de novo.», com o nome da IA escolhida.

### Configurar uma IA no Home Assistant

1. Em **Configurações > Dispositivos e serviços > Adicionar integração**, escolha a integração e siga os passos.
2. Na página da integração, adicione uma **tarefa de IA** (AI Task). Para ler fotos, escolha um modelo que entenda imagens.
3. No ResolvIA, abra **Mais › Configurações › Integrações › IA** e escolha essa IA.

| Integração | Observação |
|---|---|
| Anthropic (Claude) | Precisa de chave da API da Anthropic. Lê fotos. |
| OpenAI | Precisa de chave da API da OpenAI. Lê fotos. |
| Google Gemini | Costuma ter uma cota gratuita. Lê fotos. |
| Ollama | Roda na sua rede, sem custo e sem mandar nada para fora. Para fotos, use um modelo que entenda imagens, como `qwen2.5vl` ou `gemma3`. |

Para a IA do Home Assistant ler uma foto, o ResolvIA copia a foto por alguns segundos para `media/resolvia/ia-temp` e apaga a cópia em seguida. Pelo CorrerIA, a foto vai direto.

Sem IA configurada, a mensagem colada é separada por linhas, vírgulas e «e». Só a leitura de fotos fica desligada.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Memória da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/memoria-ia.webp" width="260" alt="A Memória da IA"></p>

Em **Mais › Configurações › Integrações › Memória da IA**, com o **Usar IA** ligado, você escreve o que a IA deve lembrar em toda conversa: «o café é sempre o da marca azul», «a feira é no sábado».

- É **uma memória só, para todos os módulos**. O que você escreve aqui vale na Conversa e na leitura por IA dos outros. O que foi escrito neles aparece aqui, com o nome do módulo.
- As frases vão em toda pergunta à IA, e cada uma gasta um pouco. Quando já somam bastante, o cartão diz quanto. Cada uma tem o **Apagar**. Com duas ou mais, o **Procurar na memória** filtra as frases.
- Sem conexão, o cartão diz isso no lugar das frases, com o **Tentar de novo**.
- Ela funciona com um módulo só instalado e não precisa do CorrerIA. Fica na pasta share do Home Assistant, em `share/familia/memoria_ia.json`.
- O Exportar e o Começar do zero de um módulo não mexem nela. Para apagar, use o cartão.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/gauge.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Uso da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/uso-ia.webp" width="260" alt="O Uso da IA"></p>

Em **Mais › Configurações › Integrações › Uso da IA** você vê quantas vezes o ResolvIA usou a IA e quanto custou. De cima para baixo:

- **Os pedidos** de hoje, dos últimos 7 dias e do mês, com os recusados pelo limite.
- **Um gráfico por dia**: toque numa barra para ver o dia.
- **Custo pelo CorrerIA**: aparece quando há custo. Mostra o de hoje, o dos 7 dias e o do mês (menos de 1 centavo aparece como US$ 0) e a lista do mês por tipo, como «ResolvIA: Ler fotos e PDF», com o valor, os tokens e quantos pedidos.
- **Onde ver o consumo e o saldo**, fechado de início: o site de cada IA em uso. O Gemini, no Google AI Studio (o consumo e o limite em Dashboard > Usage, o saldo em Billing). O Claude, no Claude Console (o saldo dos créditos em Billing). A OpenAI, em platform.openai.com/usage. O OpenRouter, em openrouter.ai/activity.
  Com todas pelo CorrerIA, o consumo e o custo ficam no **Uso da IA** do CorrerIA, e o limite de cada módulo, em **Chaves para os módulos**.
- **Últimos pedidos**: cada um com o tipo, a IA, o tempo e o resultado. Um erro mostra o motivo.

O Home Assistant não informa tokens nem custo: o ResolvIA conta os pedidos e estima os tokens pelo tamanho do texto (uns 4 caracteres por token). As imagens e a busca na web gastam mais do que essa estimativa.
Pelo CorrerIA, vêm os tokens de verdade e o custo estimado, em dólar.
O ResolvIA guarda 120 dias. Para guardar mais, vá em **Dados › Onde ficam os dados › Mais opções**.

Os tipos: Ler mensagem colada, Ler fotos e PDF, Ler anexo da tarefa, Ler arquivo pelo CorrerIA, Sugestões de tarefas para começar e Conversa por chat.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/zap.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/ligar-correria.webp" width="260" alt="O cartão CorrerIA"></p>

O **CorrerIA** junta os módulos na Conversa dele, no WhatsApp, no Telegram e em qualquer IA com MCP (o Claude, o ChatGPT, o Gemini e outras). Com ele, dá para usar o ResolvIA sem abrir o ResolvIA: «o que está atrasado?», «põe leite e café na lista de compras», «marca lavar o carro como feito, fui eu».

1. Aqui, em **Mais › Configurações › Integrações › CorrerIA**, ligue **Usar com o CorrerIA**. Começa desligado e não depende do **Usar IA**: quem pensa é a IA do CorrerIA ou a IA conectada a ele.
2. No CorrerIA, conecte o Telegram, o WhatsApp ou uma IA com MCP. O passo a passo está no manual dele. Ele acha o ResolvIA sozinho.

- As mudanças seguem as mesmas regras da tela e aparecem nela na hora. Mudar ou apagar o que já existe espera o seu **Sim**.
- O CorrerIA só recebe o que está ligado aqui. Se você pedir algo desligado, a resposta diz onde ligar.
- O cartão mostra o último uso, como «Claude usou hoje às 09:41».
- Desligar corta o acesso na hora: a chave da ligação, em `share/resolvia/correria.json`, deixa de valer.
- Restaurar, importar e começar do zero ficam só na tela.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/pedir-resolvia.webp" width="260" alt="Um pedido ao ResolvIA pela Conversa do CorrerIA"></p>

**O que dá para pedir**:

- O resumo do dia (o que está atrasado, vence hoje e nos próximos 7 dias) e buscar tarefas por lista, texto, prazo ou cômodo.
- As tarefas que se repetem, quanto vale cada uma no placar e quantas **cada pessoa** tem abertas, atrasadas e para hoje. As das listas de todos contam como de todos.
- Criar tarefas, várias de uma vez, com prazo, horário, observações, repetição, pontos, cômodos, equipamentos e quem faz, conforme o que a lista aceita e o que está ligado.
- Editar, mover para outra lista, concluir, desfazer e apagar. Também várias de uma vez: o prazo, os cômodos, os equipamentos, quem faz ou a lista.
- Ver o **Comece por aqui** e, com o **Usar IA** ligado, pedir para a IA escolher de novo.
- Tirar as fotos de uma tarefa, ver os nomes dos **anexos** (nunca o que está dentro) e apagar todas as repetições.
- Criar uma **lista** nova, com a cor, e **personalizar** uma lista: o nome no ResolvIA, a cor, de quem é e se fica ativa.
- Ver e mudar as **opções** e **fazer um backup** na pasta share.

Ao concluir uma tarefa que vale pontos, eles vão para quem está falando ou para quem a pessoa disser; sem saber quem foi, o CorrerIA pergunta. As manutenções e rotinas do CronologIA se concluem por aqui, mas se editam lá.

No **Hoje** do CorrerIA e nas rondas aparecem dois avisos: **Atrasadas crescendo**, com mais atrasadas do que 7 dias atrás, e **Paradas há mais de** tantos dias, os do **Parada depois de** das Opções.

### Adicionar pelo CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/adicionar.webp" width="260" alt="O Adicionar do CorrerIA"></p>

No CorrerIA, o **Adicionar**, ao lado do **Tela cheia**, mostra os outros módulos. No ResolvIA, ele cria uma **Tarefa** ou uma **Lista**. A janela que abre é a do próprio ResolvIA, a mesma do **+**, por cima do CorrerIA. Salvou, ela fecha. O X, o Cancelar, o Esc, o Voltar e o toque fora fecham sem salvar; se você mudou algo, vem antes a pergunta **Salvar as mudanças?**.

O CorrerIA aprende o endereço dessa janela quando você abre o ResolvIA uma vez. Antes disso, ele leva você ao ResolvIA, já com a janela aberta.

A **Lista** abre a **Nova lista**, com o Nome e a Cor (a nova vem com a cor que menos listas usam). Só quem administra o Home Assistant cria listas; para as outras pessoas, a janela diz isso.
**Adicionar e abrir outro** adiciona e deixa a janela aberta, limpa, para o próximo.

### Ler foto ou PDF pelo CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/foto.webp" width="260" alt="Uma foto mandada na Conversa do CorrerIA"></p>

Mande no CorrerIA a foto de uma lista ou de um bilhete, ou um PDF, e peça as tarefas. A IA do ResolvIA lê, com o **Usar IA** ligado, e o CorrerIA mostra o que achou antes de guardar.

### Análises e O ano da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ano-da-casa.webp" width="260" alt="O ano da casa"></p>

Pergunte ao CorrerIA «como estamos?» ou «o que piorou?»: ele lê os números dos **Gráficos** daqui, cada um com o sinal de bom ou ruim. A página **O ano da casa** do CorrerIA usa os mesmos números, ano a ano. Ele só lê.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/activity.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sensores no Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/sensores.webp" width="260" alt="O cartão Sensores no Home Assistant"></p>

Os sensores levam os números do ResolvIA para os painéis e as automações do Home Assistant. Em **Mais › Configurações › Integrações › Sensores no Home Assistant**, ligue **Criar sensores** (desligado de início; não depende da IA). A lista deles fica embaixo da chave. Desligar tira todos do Home Assistant.

Quando o Home Assistant reinicia, ele esquece os sensores: o ResolvIA confere a cada 5 minutos e manda todos de novo.

- `sensor.resolvia_atrasados`: quantas tarefas estão atrasadas, com cada uma (a tarefa, a lista e o prazo) nos atributos. Com **De quem é** ligado, cada tarefa diz de quem é a lista (`quem`; vazio numa lista de todos), e `por_pessoa` diz quantas cada pessoa tem, como `{"Ana": 2, "Beto": 1}`.
- `sensor.resolvia_vence_hoje`: quantas vencem hoje, com o horário de cada uma (e o `quem`).
- `sensor.resolvia_paradas`: quantas estão na lista há mais dias do que o **Parada depois de** das Opções, com a tarefa, a lista e desde quando (`desde`), da mais velha para a mais nova.
- `binary_sensor.resolvia_compras`: ligado quando uma lista de compras (a de ícone de carrinho, ou com compra, mercado ou feira no nome) tem algo para comprar, com os itens nos atributos.
- `sensor.resolvia_ia_hoje`: os pedidos à IA de hoje, com os erros, o limite e os tokens estimados. Só com o **Usar IA** ligado.

Uma lista muito comprida vai até o tamanho que o Home Assistant guarda, e `mais` diz quantos ficaram de fora.

Valem as listas que aparecem. Com **Controlar prazos** desligado, os dois sensores de prazo saem. O Home Assistant guarda o histórico longo dos três que contam tarefas e desenha o gráfico de estatística.

Exemplos: ao chegar em casa, se `sensor.resolvia_atrasados` for maior que 0, a Alexa diz quantos são. Ao entrar na zona do mercado, com `binary_sensor.resolvia_compras` ligado, o celular recebe os itens (`{{ state_attr('binary_sensor.resolvia_compras', 'itens') | map(attribute='item') | join(', ') }}`). Quando Beto chega em casa com tarefas atrasadas nas listas dele, só o celular dele avisa:

```yaml
triggers:
  - trigger: state
    entity_id: person.beto
    to: home
conditions:
  - condition: template
    value_template: "{{ (state_attr('sensor.resolvia_atrasados', 'por_pessoa') or {}).get('Beto', 0) > 0 }}"
actions:
  - action: notify.mobile_app_celular_do_beto
    data:
      message: "{{ state_attr('sensor.resolvia_atrasados', 'por_pessoa')['Beto'] }} tarefas atrasadas nas suas listas do ResolvIA."
```

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/database.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Dados

Tudo fica em **Mais › Configurações › Dados**. Exportar e criar backup são de todos. **Baixar banco de dados**, **Importar**, **Ver backups**, **Versões anteriores** e **Começar do zero** aparecem só para quem administra o Home Assistant.

### Exportar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/exportar.webp" width="260" alt="O cartão Exportar"></p>

- **Planilha (CSV)**: uma linha para cada tarefa ou item, com lista, situação, prazo, notas, repetição e pontos. Abre direto no Excel.
- **Dados completos (JSON)**: o mesmo conteúdo do `resolvia.json` do ZIP.
- **Tudo (ZIP)**: `resolvia.json`, com todas as listas e o que há nelas (prazo, notas, concluídos), as configurações, desde quando cada coisa está na lista e o histórico dos **Gráficos**; `resolvia.csv`; uma pasta `listas`, com um arquivo de texto por lista (marcado `[x]` quando concluído); e um `README.txt`.

**Baixar banco de dados**: uma cópia do banco de dados (SQLite), para consultar. O Importar não lê esse arquivo. Veja **O banco de dados**, abaixo.

### Backup na pasta share

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/backup.webp" width="260" alt="O cartão Backup"></p>

**Criar backup** grava um `.zip` em `share/resolvia`, que você acessa pela rede (por exemplo `\\homeassistant.local\share\resolvia`, com o app Samba) ou pelo File editor. **Ver backups** abre a lista deles, do mais novo ao mais antigo, cada um com **Restaurar**.

**Criar backup sozinho**, ligado de início, cria um por semana. O que você criou no botão também conta. Com pouco espaço livre no Home Assistant, ele espera, e a tela avisa; o **Criar backup** continua valendo.

Em **Mais opções**, você escolhe de quantos em quantos dias ele cria, quantos backups ficam e quanto espaço deixar livre. Cada backup ocupa espaço: o tamanho aparece no **Ver backups**. Com **Todos**, nenhum sai enquanto houver espaço.

- Se uma lista não responder (a da Alexa ou a do Google, por exemplo), o backup pelo botão é criado sem ela, e o aviso diz qual. O automático espera por ela até um dia.
- Restaurar um backup desses não tira nada da lista que ficou de fora.

### Apagados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/apagados.webp" width="260" alt="Os Apagados"></p>

O que você apaga pelo ResolvIA fica guardado por 30 dias, ou o tempo que você escolher em **Mais opções**. **Ver apagados** mostra cada um, com a lista e o dia. **Trazer de volta** põe de novo na lista, com tudo o que tinha: o prazo, as observações, os anexos, a repetição, os pontos, os cômodos, os equipamentos e quem faz. De duas com o mesmo nome, volta só a que você tocou. O que foi apagado fora do ResolvIA e os concluídos que o **Limpar** tira não entram.

### Importar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/importar-dados.webp" width="260" alt="O cartão Importar"></p>

Escolha um `.zip` ou `.json` exportado pelo ResolvIA, até 500 MB. O arquivo de outro programa é recusado, sem mudar nada.

- As configurações do ResolvIA (nomes, cores, ícones, listas ocultas, repetições, pontos, cômodos, equipamentos e quem faz) passam a ser as do arquivo. O histórico dos **Gráficos** também, até o dia do arquivo; dali em diante, vale o que já estava aqui.
- O que está **pendente** no arquivo e não está nas listas volta, com prazo, observações e o tempo que já estava na lista. O ResolvIA compara o nome e o prazo e conta quantos há de cada, para não duplicar. O que já foi concluído fica só no arquivo.
- As listas são encontradas pelo nome. A que não existir aparece no aviso («Lista não encontrada»): crie a lista e importe de novo.
- A lista que não deixa adicionar, ou só aceita prazo sem horário, recebe o que for possível.
- A lista que não responder na hora fica como está, para não duplicar, e o aviso diz qual. Importe de novo mais tarde.

### Versões anteriores

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/versoes.webp" width="260" alt="As Versões anteriores"></p>

O ResolvIA guarda sozinho uma cópia a cada 10 minutos de uso e outra antes de importar, restaurar ou começar do zero. Ficam as mais recentes das automáticas e das de antes: uma automática nunca tira a de antes de uma mudança. Quantas ficam, você escolhe em **Mais opções**. **Ver versões** abre a lista, cada uma com **Restaurar**.

Restaurar volta as configurações e as repetições; o que está nas listas não muda.

### Se os dados não abrirem

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/dados-nao-abriram.webp" width="260" alt="O cartão Os dados não abriram, no CorrerIA"></p>

Se faltar luz no meio de uma gravação ou o cartão de memória der defeito, o arquivo dos dados pode estragar. O ResolvIA guarda uma cópia dele ao lado, que nunca apaga, e volta sozinho ao que há de mais novo que abre: uma versão anterior ou a cópia do dia.

Um cartão onde o ResolvIA começa diz **Os dados não abriram** e de quando é a cópia; o que mudou depois dela se perdeu. O cartão tem o **Ver versões** e o **Entendi**, que tira o aviso para todos. Se nada abre, o ResolvIA não grava nada por cima até você restaurar um backup, importar um arquivo ou começar do zero. Até lá, o Exportar e o Criar backup ficam desligados.
O Baixar PDF também fica desligado, e o Relatório e os Gráficos mostram o aviso no lugar dos números.

**Com o disco cheio**, uma faixa no alto de toda tela avisa que o que você mudar não fica guardado. O ResolvIA tenta guardar de novo sozinho, a cada 30 segundos.

### O banco de dados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/banco.webp" width="260" alt="Onde ficam os dados"></p>

Em **Mais opções**, você escolhe por quanto tempo guardar o Uso da IA e, onde há gráficos com histórico, o histórico deles. Nos módulos que guardam fotos, também o tamanho das novas: a maior mostra a letra miúda de um contrato e ocupa mais espaço.

As tarefas continuam nas listas do Home Assistant. O que o ResolvIA guarda fica num banco SQLite, o `/data/resolvia.db`, que entra no backup do Home Assistant: o nome, a cor e o ícone de cada lista, as configurações, as repetições, o que o ResolvIA guarda de cada tarefa (os pontos, os cômodos, os equipamentos, quem faz e desde quando ela está na lista), os Apagados, o histórico dos Gráficos e o Uso da IA. Os anexos (`/data/fotos`), as versões anteriores (`/data/versoes`) e as chaves ficam em arquivos à parte, que também entram.

- **A cópia do dia**: uma vez por dia, o ResolvIA guarda uma cópia do banco ao lado (`/data/resolvia-copia.db`). Se o banco estragar, o que não abrir volta dela.
- **Baixar banco de dados**, em **Exportar**: uma cópia para abrir num programa como o DB Browser for SQLite, que é grátis. O Excel e o Power BI abrem com o driver ODBC do SQLite. Use as visões, que já têm as colunas com nome. Mudar esse arquivo não muda nada no ResolvIA.
  - As visões: `v_listas`, `v_tarefas` (o que o ResolvIA guarda de cada uma: prazo, pontos, cômodos, equipamentos, quem faz, observações e passos), `v_repeticoes`, `v_consertos`, `v_anexos`, `v_apagados`, `v_pendentes_desde`, `v_concluidas`, `v_dias`, `v_dias_das_pessoas`, `v_uso_ia` e `v_uso_ia_pedidos`. O prazo e as observações que a própria lista guarda ficam no Home Assistant: a **Planilha (CSV)** traz esses também.
- **Os arquivos de antes do banco**: em quem já usava o ResolvIA sem o banco de dados, a primeira abertura passa tudo para ele. Os arquivos de antes ficam em `/data/antes-do-sqlite`, e o ResolvIA nunca os apaga. Se algo não bater (falta de espaço, por exemplo), o ResolvIA continua com os arquivos de antes, avisa na aba **Dados** e tenta de novo quando reiniciar.
- **Voltar a uma versão do ResolvIA sem o banco**: antes, toque em **Criar backup**. Na versão antiga, abra **Ver backups** e toque em **Restaurar**. Ao atualizar de novo, vale o que foi usado por último, e o outro fica em **Versões anteriores**.
  O **Baixar ZIP** com o **Importar** também serve.

### Começar do zero

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/zero.webp" width="260" alt="O Começar do zero"></p>

**Apagar tudo**, depois de confirmar, apaga tudo, menos as configurações. Antes, uma cópia vai para **Versões anteriores**.

- **Sai** tudo o que está nas listas ligadas aqui, no Home Assistant, e o que o ResolvIA guarda (repetições, pontos, cômodos, equipamentos e quem faz), os **Apagados** e o histórico dos **Gráficos**.
- **Ficam** os nomes, as cores, os ícones e as opções, as listas deixadas de fora, as rotinas que o CronologIA põe nas listas e o que está nas listas que não deixam o ResolvIA apagar e devolver (a janela diz quais são).
- Restaurar a cópia põe de volta os pendentes.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/users.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Quem abre este módulo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/quem-abre.webp" width="260" alt="Quem abre este módulo"></p>

Em **Mais › Configurações › Opções › Quem abre este módulo**, quem administra o Home Assistant escolhe quem abre o ResolvIA: **Todos da casa** ou **Só alguns**. A lista traz todos os logins do Home Assistant, também o do tablet da parede.

- Quem administra sempre abre.
- Quem não pode abrir vê só um aviso, sem nenhum dado. O ResolvIA confere isso em cada pedido, e uma tela que estava aberta fecha na hora.
- Sem ninguém liberado, o nome ResolvIA fica no menu só para quem administra. Quando você libera alguém, ele aparece no menu de todos, e quem não pode vê o aviso ao tocar.
- Os outros módulos deixam de mostrar um caminho para o ResolvIA a quem não pode abrir.
- A escolha fica fora do backup, porque os logins são só daqui.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/keyboard.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Teclas, toques e janelas

### Atalhos no computador

Passe o mouse num botão: ele mostra a tecla dele.

- **F1**: põe o cursor no **Procurar** da janela aberta ou da tela.
- **/**: faz o mesmo na tela. Sem o campo ali, abre as **Tarefas**.
- **F2**: abre o **Adicionar**.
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

### No celular

- O teclado só abre quando você toca num campo.
- Gravando a fala, o Voltar do celular só para de gravar. Com o menu do clipe aberto na Conversa, ele fecha só o menu.

### Procurar, Abrir tudo e Fechar tudo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/procurar-ajustes.webp" width="260" alt="O Procurar das Configurações"></p>

No alto de **Mais › Configurações**, o campo **Procurar** filtra os cartões de todas as abas enquanto você escreve. Acento e maiúscula não contam. O X limpa, e tudo volta. A **Memória da IA** tem o mesmo campo, com duas frases ou mais.

O campo está também dentro de cada lista, em **Mais › Listas** e nas **Tarefas que se repetem**. Numa lista, ele procura no nome e nas observações.

**Abrir tudo** e **Fechar tudo**, à direita do Procurar das Configurações, abrem ou fecham os cartões de todas as abas de uma vez. O aparelho lembra, como no toque em cada um. Numa janela com dois campos que fecham ou mais, o botão fica logo abaixo do título, à direita.
Nos Gráficos e no Agora, ele fica no fim de uma linha fina (no Agora, já com um cartão). Numa lista e em Tarefas, fica ao lado da busca e vale para os grupos e os Concluídos.

### Caixas de seleção

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/lista-modelos.webp" width="260" alt="Uma caixa de seleção aberta, no CorrerIA"></p>

As caixas de seleção (como **Passar a fala para texto** ou o horário do aviso) abrem uma janela com as opções; a atual vem marcada. O Voltar do celular, o **X** ou tocar fora fecham sem mudar nada. No computador, dá para escolher com as setas e o Enter.
A data (**Outra data**) abre um mês no visual do ResolvIA, e os horários vêm de meia em meia hora, sem AM/PM.

### Campo obrigatório

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/campo-obrigatorio.webp" width="260" alt="Um campo vazio com a borda vermelha, no CorrerIA"></p>

O que não pode ficar vazio tem a borda na cor do módulo: o nome da **Tarefa**. Salvar com ele vazio deixa a borda vermelha até você escrever. No computador, o cursor vai para ele; no celular, o teclado não abre sozinho.

### Mudanças sem salvar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/mudancas.webp" width="260" alt="Salvar as mudanças?"></p>

Numa janela com **Salvar**, se você mudou algo e fecha pelo X, pelo Cancelar, pelo Esc, pelo Voltar ou tocando fora, o ResolvIA pergunta **Salvar as mudanças?**. **Descartar** fecha sem salvar e **Salvar** salva. Tocar fora da pergunta continua editando; o Voltar de novo fecha sem salvar.

Um link que chega com a janela aberta, de um aviso ou do CorrerIA, faz a mesma pergunta e abre depois da resposta. Se você continuar editando, ele não abre.

A janela só fecha depois que tudo foi guardado. Se algo não foi, ela continua aberta e diz o que faltou; tocar em **Salvar** de novo manda só isso. O que é novo não espera: sem conexão, fica guardado no aparelho (veja **Sem conexão**).

Os botões de uma janela (o **Salvar**, o **Adicionar**, a lixeira) ficam presos no fim dela: numa janela comprida, não precisa rolar até eles.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/palette.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Aparência

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/aparencia.webp" width="260" alt="A aba Aparência"></p>

Em **Mais › Configurações › Aparência**:

- **Tema**: vale só para o aparelho. **Sistema**, o de início, segue o claro ou escuro do Home Assistant (fora dele, o do aparelho) e troca na hora. **Claro** e **Escuro** ficam fixos. O fundo e os cartões são os do tema do Home Assistant, os mesmos em todos os módulos.
- **Cor do módulo**: vale para todos, em todos os aparelhos. São 12 cores, as mesmas em todos os módulos: Vermelho, Coral, Laranja, Ouro, Verde, Menta, Turquesa, Azul, Índigo, Lilás, Rosa e Grafite.
- **Cor do dia**: ligada de início. A cor muda sozinha à meia-noite, também com o ResolvIA aberto, e é a mesma em todos os módulos (sem o Grafite). Tocar numa cor desliga a Cor do dia e fica com ela.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/smartphone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Atalho no celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/atalho.webp" width="260" alt="O Atalho no celular"></p>

Para abrir o ResolvIA direto da tela inicial do celular Android, sem passar pelo menu do Home Assistant:

1. Em **Mais › Configurações › Opções › Atalho no celular**, toque em **Copiar**, junto do **Caminho** (algo como `/app/a1b2c3d4_resolvia`).
2. No app do Home Assistant, abra **Configurações > Aplicativo complementar > Gerenciar atalhos**.
3. Em **Atalho fixado**, escolha o tipo **Painel**, cole o caminho, dê um nome e adicione à tela inicial.

Sem o Home Assistant, o cartão não aparece: use o aplicativo CorrerIA do Android.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/globe.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sem o Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-computador.webp" width="620" alt="Os módulos no pé da barra lateral, no computador"></p>

O CorrerIA também funciona fora do Home Assistant, num computador seu ou num servidor alugado, e abre no navegador. O ResolvIA fica em `/correria/resolvia`.

- No computador, a lista de módulos fica no pé da barra lateral.
- No celular, toque no nome do módulo, no alto da tela.
- A lista mostra só os módulos que a pessoa pode abrir.
- Sem o Home Assistant, as Configurações mostram só o que funciona no site. A IA e a fala vêm do CorrerIA.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-modulos.webp" width="260" alt="A lista de módulos, no celular"></p>

O passo a passo do site está no manual do CorrerIA.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/info.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sobre

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/sobre.webp" width="260" alt="O Sobre"></p>

**Mais › Sobre**, a última linha do Mais, mostra:

- quem faz o ResolvIA: **CorrerIA Code**;
- as **Novidades da versão**: o que mudou nesta e, em **Versões anteriores**, nas cinco de antes;
- os outros módulos, cada um com uma linha e o link para o GitHub;
- **Relatar problema**: abre o formulário no GitHub, já com o módulo, a versão, o aparelho e como o CorrerIA está instalado. Você confere e conta o que houve;
- o **Meu GitHub**.

## <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/icons/shield.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Segurança

O Home Assistant só deixa o ResolvIA abrir as pastas dele (`/data`, `share/resolvia` e `media/resolvia`), a Memória da IA (`share/familia`) e os avisos que os outros módulos deixam em `share`. Nenhum outro programa roda dentro do ResolvIA.

O ResolvIA só mexe nas listas de tarefas do Home Assistant (`todo.*`) e usa a IA e a fala para texto de lá. Ele não lê nem controla nenhuma outra entidade. As que ele cria são os sensores, só com **Criar sensores** ligado.

Na pasta `share`, ele grava os backups e o que os outros módulos leem dele: se controla prazos, as listas sem prazo, os pontos e de quanto em quanto tempo cada tarefa volta. Do CronologIA e do InventarIA, ele só lê: o placar, as tarefas que vêm de lá e, com **Usar cômodos** ou **Usar equipamentos** ligado, os cômodos e os itens. O CorrerIA entra só pela chave da ligação e faz só o que a tela faz.

## <img src="../../../apps/resolvia/docs/icons/list-checks.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Tarefas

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

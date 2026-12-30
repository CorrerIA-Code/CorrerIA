## <img src="../../../apps/resolvia/docs/icons/list.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Listas e tarefas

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

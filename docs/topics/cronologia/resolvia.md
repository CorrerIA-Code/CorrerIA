## <img src="../../../apps/cronologia/docs/icons/list-checks.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Tarefas do ResolvIA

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

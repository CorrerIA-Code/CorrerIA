## <img src="../../../apps/cronologia/docs/icons/calendar-plus.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Criar, editar e apagar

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

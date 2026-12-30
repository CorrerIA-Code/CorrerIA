## <img src="../../../apps/cronologia/docs/icons/bell.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Avisos da agenda no celular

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

- **Mostrar o tempo nos compromissos**: a linha mostra a hora em que a chuva começa e a temperatura, como **Chuva às 16h · 27°**. Usa a previsão do tempo do Home Assistant, lida a cada 30 minutos. Sem a previsão da hora, vale a do dia: **Chuva no dia · 18° a 27°**. A ficha mostra também a chance de chuva. O compromisso de dia todo só tem o tempo na ficha.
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

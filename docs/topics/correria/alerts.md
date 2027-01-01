## <img src="../../../apps/correria/docs/icons/sun.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Resumo do dia e da semana

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/resumo.webp" width="260" alt="O cartão Resumo"></p>

Em **Mais › Configurações › Opções › Resumo**, duas chaves, desligadas de início:

- **Resumo do dia**: no **Horário** escolhido (07:30 de início), um aviso curto no celular de **Quem recebe**: os compromissos e os remédios de hoje, as tarefas, as contas de hoje e dos próximos 3 dias, o tempo, os consumíveis que acabam na semana e os gastos fora do padrão. O que não tem nada fica de fora.
- **Resumo da semana**: aos domingos, no mesmo horário: os gastos do mês contra o anterior, os próximos 7 dias, as tarefas atrasadas e paradas, o placar e a energia.

O texto inteiro fica na Conversa de cada pessoa. É uma chamada à IA por dia (duas aos domingos), e ele só lê. Se a IA não responde na hora, o CorrerIA tenta de novo a cada 10 minutos, por até 2 horas. **Testar no meu celular** monta o de hoje na hora.

## <img src="../../../apps/correria/docs/icons/bell.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Avisos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/avisos.webp" width="260" alt="O cartão Avisos"></p>

Em **Mais › Configurações › Opções › Avisos**. Cada um tem o **Quem recebe** e o **Testar no meu celular**. Os celulares são os ligados a cada pessoa no Home Assistant, em **Configurações > Pessoas**. Pela Conversa dá para ver e mudar as opções.

- **Módulo parado** (ligado de início): depois de 30 minutos sem resposta de um módulo, um aviso no sino do Home Assistant (no site, no aparelho de quem administra). Some sozinho quando o módulo volta.
- **Correção urgente** (desligado de início): quando sai a correção de uma falha grave da sua versão do Home Assistant, fora do **Não avisar entre**, para quem administra. Quando faz 3 dias que o CorrerIA não consegue ler a lista de falhas, o cartão e o quadro **Casa em dia** dizem desde quando.
- **Modelo novo de IA** (desligado de início; com a chave de uma das IAs): os modelos novos que a lista oferece e, 30 dias antes, o escolhido que vai sair do ar.

### Não avisar entre

No cartão **Avisos**, diga as horas em que a casa dorme. O aviso de encomenda, de página vigiada, de assunto acompanhado e de correção urgente espera esse horário acabar. No CronologIA, vale para os avisos do INMET que podem esperar. O urgente passa sempre: o remédio, a tempestade que está chegando e o que você marcou com hora. As caixas de som têm o horário delas.

### Avisar a bateria com

No fim do cartão **Avisos**, escolha a partir de quanto a bateria é fraca. Uma fechadura que para cedo pede um número maior; um sensor que dura meses com pouco, um menor. Vale para o quadro **Baterias fracas**, o **Despertador de amanhã**, o **Chegou em casa**, as rondas, a Conversa e as **Pilhas fracas** do InventarIA.

### Saiu e esqueceu ligado

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/saiu.webp" width="260" alt="Saiu e esqueceu ligado"></p>

Desligado de início. Cinco minutos depois que o último sai de casa, um aviso com o que ficou ligado ou aberto. Ele só avisa: nada apaga sozinho.

- **Apagar luzes**, no aviso, apaga as luzes listadas. Vale por 12 horas, uma vez. Se alguém já voltou, não apaga.
- **O que conta**: Luzes, Ar e ventilador, Portas e janelas, TV e som, e **Chuva com janela aberta**, com a previsão das próximas 12 horas. Tomadas e interruptores não entram. Em **Ligado ou aberto agora**, desmarque o que pode ficar assim, como a luz do aquário.
- Quem sai e volta em menos de 5 minutos não recebe nada.
- Cada celular precisa da localização ligada. Enquanto uma pessoa está sem notícia, o aviso não sai. Uma visita ou uma criança sem celular não aparece: para o CorrerIA, a casa está vazia.

### Chegou em casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/chegou.webp" width="260" alt="Chegou em casa"></p>

Desligado de início. Avisa quando a pessoa chega e, na hora marcada, se ela ainda não chegou. Em **Nova chegada**:

- **Pessoa** e **Lugar**: a casa ou uma zona do Home Assistant, criada em **Configurações > Áreas, etiquetas e zonas**. No site sem ele, em **Administrar o site**, em **Lugares e tempo**.
- **Até que horas** e **Dias**: a chegada conta a partir de 4 horas antes, uma vez por dia. Uma hora de madrugada, antes das 04:00, conta como parte da noite escolhida.
- **Descansar nos feriados e nas férias** (com o CronologIA).
- O aviso do atraso diz onde a pessoa está, há quanto tempo o celular está sem notícia e a bateria. Celular sem bateria parece atraso.
- Quem é acompanhado recebe um aviso quando a chegada é criada ou muda, e a lista aparece para todos. Só quem administra cria e muda. A localização chega com alguns minutos de diferença.

### Despertador de amanhã

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/despertador.webp" width="260" alt="O Despertador de amanhã"></p>

Desligado de início; precisa do CronologIA. Na véspera (21:00 de início), compara o despertador do celular com o primeiro compromisso da manhã. O aviso sai se ele toca depois, menos de 30 minutos antes ou não existe: «Dentista às 07:30, e o despertador está para as 08:00.»

- **Quanto antes do compromisso**: 30 minutos, 1 hora, 1 hora e meia ou **Outro**, até 240 minutos.
- Contam os compromissos com hora, antes do meio-dia. Com a bateria fraca, fora da tomada, o aviso também diz.
- **No Android**, ligue o sensor do próximo alarme no app do Home Assistant, ou **Despertador** no aplicativo CorrerIA. Se outro alarme toca antes da meia-noite, o de amanhã não aparece. **No iPhone**, o aviso é só da bateria.

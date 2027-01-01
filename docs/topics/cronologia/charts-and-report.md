## <img src="../../../apps/cronologia/docs/icons/chart-column.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Gráficos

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

## <img src="../../../apps/cronologia/docs/icons/clipboard-list.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Relatório

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/relatorio.webp" width="260" alt="O Relatório"></p>

Em **Mais › Relatório**, tudo no período: o **Resumo**, os mesmos gráficos e um cartão para cada parte.

- **Período**, no **Filtros**: de **Esta semana** a **Último ano**, ou **Outro**, com o **De** e o **Até**. Um período de vários anos demora mais para abrir.
- **Baixar PDF**, embaixo dos Filtros: sai igual à tela.
- **Deméritos**, só no Relatório, com o placar ligado e algum no período: todos os que foram marcados e quantas vezes cada um.
- As rotinas, os remédios e os compromissos dizem quantos foram feitos de quantos até agora, e o que ainda vem aparece à parte: **mais 8 até o dia 31**. Um compromisso conta como realizado depois que acaba. A manutenção e a rotina que volta depois de feita contam no dia em que venceram.
- Se um calendário não responder, a tela e o PDF dizem qual ficou de fora.

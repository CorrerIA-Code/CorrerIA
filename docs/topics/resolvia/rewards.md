## <img src="../../../apps/resolvia/docs/icons/trophy.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Recompensas (pontos)

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/pontos.webp" width="260" alt="O cartão CronologIA"></p>

As tarefas daqui podem valer pontos no placar do CronologIA. Precisa do CronologIA, com a integração com o ResolvIA e o placar ligados lá.

1. Em **Mais › Configurações › Integrações › CronologIA**, ligue **Usar recompensas** (começa desligado). O cartão mostra se achou o placar, quem participa e para quem vão os seus pontos.
2. Abra uma tarefa e escolha **Pontos para quem concluir**: +5, +10, +20, +30, +50 ou outro valor. A tarefa passa a mostrar os pontos ao lado do nome.
3. Ao concluir, os pontos vão para a pessoa ligada ao seu login do Home Assistant, ou para quem você escolher em **Quem fez?**. Com duas pessoas no placar, o aviso tem **Foi** e o nome da outra, para trocar. Desmarcar a tarefa tira os pontos do dia.

- Os pontos ficam pelo nome da tarefa em cada lista: valem também quando ela volta. A mesma tarefa no mesmo dia conta uma vez só, mesmo concluída no CronologIA.
- Concluir pela Alexa ou pela tela do Home Assistant não dá pontos, porque o ResolvIA não sabe quem foi.
- Com o CronologIA fechado, os pontos esperam ele abrir, se faz menos de 2 dias que ele fechou. O que espera não vai no backup, e o **Começar do zero** tira.

## <img src="../../../apps/resolvia/docs/icons/clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Agora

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

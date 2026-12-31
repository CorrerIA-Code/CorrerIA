## <img src="../../../apps/resolvia/docs/icons/calendar-days.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Prazos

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

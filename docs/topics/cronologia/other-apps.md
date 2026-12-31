## <img src="../../../apps/cronologia/docs/icons/wallet.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Contas do GerencIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/contas.png" width="260" alt="As contas do GerencIA"></p>

As **contas a pagar, os fixos e as faturas do cartão** do GerencIA aparecem no cartão **Contas a pagar** e no calendário, no dia do vencimento. A atrasada continua ali até você pagar ou apagar no GerencIA. As de mesmo nome ficam numa linha só, que diz quantas mais faltam. Vem desligado: ligue em **Mais › Configurações › Integrações › Contas do GerencIA › Usar a integração**. Não há mais nada a configurar. No mesmo cartão, dá para tirar as contas do calendário. Para cortar pelo outro lado, desligue **Compartilhar com os outros módulos** nas Integrações do GerencIA; vale para todos os módulos.

- **Paguei** dá baixa no GerencIA: o fixo do mês fica pago, e a fatura, toda paga. **Desfazer** volta.
- **Avisos do GerencIA**, no Agora: as faturas que chegaram por e-mail para conferir, o investimento que vence logo, os valores para atualizar, os índices parados e os benefícios para usar. Um toque abre o GerencIA no lugar certo.
- **Adicionar › Conta** cria a conta no GerencIA, com a **Categoria** em botões. Lá, o **Último dia útil** também foge do feriado.
- **Copiar código**, na conta que tem o código do boleto ou do Pix guardado no GerencIA: um toque, e é só colar no app do banco. **Confira antes de pagar** diz quando o valor ou o vencimento do código não é o da conta. O código se guarda e se troca no GerencIA, e a IA não vê.
- **Pagar hoje**, **Pagar amanhã** e **Outro dia** (até um ano na frente), na ficha da conta, guardam o dia em que você vai pagar; o vencimento fica. Na **Tela cheia**, a conta aparece nas **Tarefas do dia** nesse dia. Um toque no marcado tira o dia; o dia que passou sai sozinho.
- **Já foi paga?** Abra o **Outro dia** e toque no dia do pagamento, mesmo que faça tempo: a conta fica paga no GerencIA naquele dia, e o **Desfazer** volta.

## <img src="../../../apps/cronologia/docs/icons/bell.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O que sai no OdisseIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/odisseia.webp" width="260" alt="O cartão OdisseIA"></p>

Os **episódios**, as **estreias** dos filmes e os **lançamentos** dos jogos da lista do OdisseIA aparecem na agenda, no dia em que saem, até 30 dias à frente. Vem desligado: ligue em **Mais › Configurações › Integrações › OdisseIA › O que sai na agenda**.

É só para ler: não tem **Feito** e não conta no número do Agora. O toque abre a ficha, com o episódio, o dia, de quem é e o **Abrir o OdisseIA**.

## <img src="../../../apps/cronologia/docs/icons/notebook-text.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;MemorIA no Agora

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/memoria.webp" width="260" alt="A folha no Agora"></p>

O **Agora** ganha um cartão com a folha do MemorIA que vale agora, desenhada como lá. Vem desligado: ligue em **Mais › Configurações › Integrações › MemorIA › Trechos no Agora**. Não há mais nada a configurar.

- O cartão mostra o bloco, desde quando e o texto. Um texto comprido aparece recolhido, com **Ver mais**, e as caixas marcadas, riscadas. Tocar abre o MemorIA.
- Valem os horários do MemorIA: os de cada folha, os de cada bloco e os períodos do dia. Cada pessoa vê os blocos dela e os de todos. Vale o relógio do aparelho de quem olha.
- Com o **Fica no Agora** do MemorIA, o cartão diz até quando a folha vale. Passado esse tempo, ele some até a próxima.

### Como se faz

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/como-se-faz.webp" width="260" alt="O cartão MemorIA"></p>

Uma rotina, uma manutenção ou um remédio pode ter a folha do MemorIA que explica o passo a passo. Serve para os filhos, a babá e a diarista.

1. Ligue **Como se faz** em **Mais › Configurações › Integrações › MemorIA**. Funciona com o **Trechos no Agora** ligado ou desligado.
2. Ao cadastrar ou editar, escolha a folha em **Como se faz**. O × tira.

- O botão **Como se faz** aparece no Agora, na ficha e na **Tela cheia**. O toque abre a folha no MemorIA e não marca nada como feito. Ele só aparece dentro do Home Assistant, onde a folha abre.
- A folha vale para a rotina inteira, também quando você muda um dia só.
- Aqui ficam só o nome da folha e o caminho até ela. Mudou a folha lá, já vale aqui. As dos blocos **Só eu vejo** não aparecem na escolha.
- Desligado, o botão e o campo somem, e o que você escolheu continua guardado.
- Pelo CorrerIA: «ponha a folha Limpar o filtro na limpeza do ar».

## <img src="../../../apps/cronologia/docs/icons/calendar-plus.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Outlook, Google e Alexa

- **Outlook**: pelo **MS365 Calendar** (HACS), que cria calendários normais no Home Assistant e, com a opção de editar, deixa criar e mudar compromissos por aqui. Precisa de um registro de app no Microsoft Entra (Azure), gratuito, que pede uma conta de trabalho ou escola ou um diretório do Entra. A outra forma é publicar o calendário no Outlook na web (Configurações > Calendário > Calendários compartilhados) e adicionar o link ICS como **Calendário remoto**: só leitura, e o Home Assistant atualiza sozinho.
- **Google Agenda**: a integração oficial do Home Assistant, que a atualiza sozinho.
- **Alexa**: ela grava compromissos na agenda vinculada no app dela (Google, Outlook ou Apple). Se essa mesma agenda estiver no Home Assistant, o que você pedir por voz aparece aqui.

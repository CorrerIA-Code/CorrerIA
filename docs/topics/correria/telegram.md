## <img src="../../../apps/correria/docs/icons/send.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Telegram

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/telegram.webp" width="260" alt="O cartão Telegram"></p>

As pessoas conversam com os módulos por um **bot** do Telegram, criado por vocês e só da casa. O bot responde como o WhatsApp, e a conversa com ele [não tem custo](https://core.telegram.org/bots/faq#broadcasting-to-users). O CorrerIA é que pergunta ao Telegram se há mensagem: não precisa de endereço na internet, de https nem de porta no roteador, com e sem o Home Assistant.

Quem responde é a IA: o cartão só aparece com a chave **Usar IA** ligada, em **Mais › Configurações › Integrações › IA**.

### Criar o bot

1. No Telegram, abra o [@BotFather](https://t.me/BotFather), que é do próprio Telegram, e mande `/newbot`.
2. Escolha o nome do bot, como «Casa de Exemplo», e o usuário dele, que termina em `bot`.
3. O @BotFather responde com o **token**, uma linha com números, dois-pontos e letras. Copie.
4. Em **Mais › Configurações › Integrações › Telegram**, ligue **Usar o Telegram**, cole em **Token do bot** e toque em **Salvar e testar**. O cartão mostra o nome do bot.

Crie um bot só para o CorrerIA. Se outro programa usar o mesmo, o Telegram entrega as mensagens a um só, e o cartão avisa.

### Quem conversa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/telegram-ligar.webp" width="260" alt="O código que liga uma pessoa ao bot"></p>

Só conversa quem você ligar. Quem administra liga uma pessoa por vez:

1. Em **Quem conversa**, toque em **Ligar** na linha da pessoa. Aparece um código.
2. No celular dela, abra o bot e mande o código. Se o celular é o seu, toque em **Abrir o bot** e depois em **Começar**: o código vai sozinho.
3. O bot cumprimenta a pessoa, e o nome dela no Telegram aparece no cartão.

- O código vale uma vez, por 10 minutos. Pedir outro para a mesma pessoa derruba o de antes.
- Quem não está ligado recebe uma frase só, dizendo a quem pedir o código. A mensagem não chega à IA e aparece em **Últimas mensagens**.
- Em grupo, o bot não responde.
- **Desligar** vale na hora. A conversa guardada, a ronda no meio e a mudança que esperava o **Sim** saem junto.

### Como responde

- Pergunte e peça como na Conversa: «o que vence esta semana?», «põe leite na lista», «liga a luz da sala». A IA fala só dos módulos: não pesquisa na internet nem abre páginas.
- **O Sim e o Não**: a mudança que precisa deles chega com os dois botões embaixo. Escrever «sim» ou «não» também vale. O botão de uma mensagem antiga não confirma outra mudança.
- **Áudio**: o CorrerIA ouve a mensagem de voz pela fala para texto escolhida no **Falar**.
- **Fotos e PDFs**, quantos precisar, com o pedido na legenda da primeira. Vídeo, figurinha e localização não são entendidos.
- **Rondas**: mande **ronda** ou `/ronda`. As etapas chegam com os botões **Próxima** e **Sair da ronda**.
- **É golpe?**: encaminhe a mensagem suspeita ao bot.
- Cada pessoa alcança só os módulos que o login dela abre (veja **Quem abre este módulo**).
- O que chegou com o CorrerIA parado há mais de 30 minutos não é feito: o bot pede para mandar de novo.

### Se parar

| O cartão diz | O que fazer |
|---|---|
| O Telegram recusou o token | No @BotFather, mande `/mybots`, escolha o bot, toque em **API Token** e cole de novo. |
| Outro programa usa esse bot | Crie um bot só para o CorrerIA, ou desligue o outro programa. |
| O Telegram não respondeu | É a internet da casa ou o Telegram. O CorrerIA tenta de novo sozinho. |

### Privacidade

- As perguntas e as respostas passam pelos servidores do Telegram. A conversa com um bot não tem a criptografia de ponta a ponta das conversas secretas.
- O token fica só no CorrerIA, fora do **Exportar** e das **Versões anteriores**, e a tela mostra só o fim. Se alguém vir o token, mande `/revoke` ao @BotFather e cole o novo.
- **Apagar** tira o token e desliga todos. O bot continua no Telegram até você mandar `/deletebot` ao @BotFather.

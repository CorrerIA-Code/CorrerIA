## <img src="../../../apps/odisseia/docs/icons/gamepad-2.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Novidades dos jogos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/novidades-jogos.webp" width="260" alt="As Novidades dos jogos"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/jogo.webp" width="260" alt="Um jogo"></p>

Em **Configurações › Opções › Novidades dos jogos** (desligada de início; aparece com o **Usar IA** e os **Jogos** ligados). A IA procura na internet as novidades dos jogos que você acompanha: atualizações, temporadas, expansões, eventos, o fim dos servidores e anúncios. Cada uma tem um resumo curto, a data e o link da fonte. São só as dos últimos 6 meses e as já anunciadas, até 4 por jogo.

- **Quem é acompanhado**: os jogos em **Quero jogar** entram sozinhos. Na ficha, **Deixar de fora** tira e **Acompanhar** põe de volta. Um **Jogado** só entra com o **Acompanhar**.
- **Mais › Pesquisas da IA**: os jogos acompanhados, primeiro os que têm novidade **Nova**, e os **Deixados de fora**. **Os que faltam** procura até 8 jogos por vez, os mais antigos primeiro; os conferidos há menos de 3 dias ficam para a próxima. **Todos** confere também esses. **Limpar** apaga as novidades achadas.
- **Conferir a cada**: Só quando eu pedir, Todo dia, A cada 3 dias, Toda semana (de início), A cada 15 dias, Todo mês ou **Outro**, de 1 a 365 dias, no **Horário** escolhido.
- **Avisar no celular** (desligado de início): depois de cada conferência sozinha, um aviso só, com uma linha de cada jogo. **Avisar de**: **Grandes** (temporada nova, expansão e fim dos servidores; de início) ou **Todas**. **Quem recebe** começa sem ninguém, e sem ninguém não há aviso.

Desligar tira tudo isso da tela e não chama mais a IA. O que foi achado continua guardado.

### Jogos grátis

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/free-games.webp" width="260" alt="Os Jogos grátis no Agora"></p>

Em **Configurações › Opções › Novidades dos jogos › Jogos grátis** (desligado de início; não usa a IA), marque as lojas: Steam, Epic, GOG, itch.io, PlayStation, Xbox, Switch, Android ou iPhone. Os jogos completos que estão de graça nelas aparecem no Agora, com a loja e o último dia. O toque abre a página do jogo.

- Entram só os jogos completos. Itens de jogo, DLC e testes ficam de fora.
- O OdisseIA olha de 6 em 6 horas. O que o **Grátis na Epic** já mostra não aparece de novo.
- Com o **Avisar no celular** das Novidades ligado, um jogo grátis novo avisa as mesmas pessoas.
- A lista é da [GamerPower.com](https://www.gamerpower.com), grátis e sem chave. As lojas marcadas não saem da casa. Uma loja nova de lá aparece na lista, com o nome que veio.
- Pela Conversa, com o CorrerIA: «tem jogo grátis hoje?», «liga os jogos grátis da Steam e da GOG».

## <img src="../../../apps/odisseia/docs/icons/gamepad-2.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;As lojas de jogos e o Menor preço

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/lojas-jogos.webp" width="260" alt="As Lojas de jogos"></p>

Em **Configurações › Integrações › Lojas de jogos**, com os **Jogos** ligados, cada loja tem a sua chave (desligada de início). As lojas só são lidas: o OdisseIA nunca compra, muda ou instala nada. A senha nunca fica guardada; a chave ou a sessão de cada loja fica só no OdisseIA.

- **Steam**: a biblioteca, as horas, as conquistas e a lista de desejos. Crie a chave grátis em [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey) (em Domínio, `localhost`), cole aqui com o endereço do seu perfil (ou o número, que começa com 7656119) e toque em **Conectar**. No perfil, em Privacidade, deixe **Detalhes do jogo** como **Público**.
- **Epic**: a biblioteca e as horas (sem os DLCs nem os pacotes da Unreal). Toque em **Entrar na Epic** e entre com a sua conta. A página mostra um texto com o `authorizationCode`: copie tudo, cole aqui e toque em **Conectar**. O código vale por poucos minutos.
- **GOG**: a biblioteca e as horas do GOG Galaxy (sem os DLCs). Toque em **Entrar na GOG** e entre com a sua conta. No fim, a página fica em branco: copie o endereço dela (começa com `embed.gog.com/on_login_success`), cole aqui e toque em **Conectar**. As horas chegam aos poucos (20 jogos por leitura).
- **Xbox**: os jogos que você jogou (do Xbox e do PC), quando jogou, as conquistas e as horas. Toque em **Entrar na Microsoft** e entre com a conta do Xbox. No fim, a página fica em branco: copie o endereço dela (começa com `login.live.com/oauth20_desktop.srf`), cole aqui e toque em **Conectar**. O Xbox mostra o que foi jogado, não tudo o que a conta tem.
- **Amazon Games**: a biblioteca, também os jogos do Prime Gaming, sem as horas. Toque em **Entrar na Amazon** e entre com a sua conta. No fim, copie o endereço da página inicial (tem `openid.oa2.authorization_code`), cole aqui e toque em **Conectar**. O OdisseIA aparece na sua conta como um aparelho do Amazon Games. **Desconectar** aqui esquece a sessão; para tirar o aparelho, use **Seus dispositivos** na Amazon.
- **EA**: a biblioteca (os jogos completos de PC) e as horas. Entre primeiro no site da EA (**ea.com**), no mesmo navegador. Toque em **Pegar o acesso da EA**: a página mostra um texto com o `access_token`; copie tudo, cole aqui e toque em **Conectar**. O acesso vale poucas horas, e o OdisseIA lê a biblioteca logo ao conectar. Para ler de novo, repita; os jogos lidos ficam na Biblioteca.
- **Ubisoft**: a biblioteca, sem as horas. O e-mail e a senha vão direto para a Ubisoft, só nesse pedido, e não ficam guardados. Com a verificação em 2 etapas, ponha o código e toque em **Conectar** de novo.
- **Battle.net**: os jogos da conta, sem as horas. Entre primeiro na sua conta, em **account.battle.net**, no mesmo navegador. Toque em **Abrir a lista da Battle.net**: a página mostra um texto com os jogos; copie tudo, cole aqui e toque em **Conectar**. Comprou um jogo, toque em **Colar de novo** e repita. Diablo II e Warcraft III clássicos não vêm na lista.
- **PlayStation**: os jogos de PS4 e PS5 comprados e jogados, as horas, quando jogou e os troféus. O de PS4 e o de PS5 do mesmo jogo aparecem como um só, com as horas somadas. Os de PS3 e PS Vita só entram quando têm troféu, sem as horas. Entre primeiro na sua conta, em **playstation.com**, no mesmo navegador. Toque em **Pegar o acesso da PlayStation**: a página mostra um texto com o `npsso`; copie tudo, cole aqui e toque em **Conectar**. Esse texto vale como a sua senha: não mande para ninguém. O OdisseIA usa uma vez e não guarda. Não saia da conta no site da PlayStation, porque sair cancela o acesso. O acesso dura uns 2 meses. Os troféus chegam aos poucos. A Sony não tem um acesso oficial para isto; se ela mudar o site, a leitura pode parar.

Conectada, a loja é lida uma vez por dia e no **Ler de novo**; a Battle.net, só quando você cola a lista. Uma biblioteca grande da Epic ou da GOG entra em partes, e o cartão diz quantos jogos faltam. Se a chave ou a sessão acabar, o cartão pede para conectar de novo.
Se uma loja mudar o acesso, aparece «A Steam mudou o acesso» só nela. Quando é só um código do programa da loja, o conserto chega sozinho: em **Mais › Configurações › Dados › Tabelas**, toque em **Atualizar agora**. **Desconectar** esquece a sessão e os jogos daquela loja; a lista não muda.

### Biblioteca de jogos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/biblioteca.webp" width="260" alt="A Biblioteca de jogos"></p>

**Mais › Biblioteca de jogos** (com uma loja ligada) junta os jogos de todas as lojas, um por jogo, com as lojas, as horas somadas e quando jogou, os últimos primeiro. Embaixo, a **Lista de desejos da Steam**, com o preço. Nada entra sozinho na lista: toque num jogo e em **Pôr na lista**. O que já está na lista tem o **Abrir na lista**.

### Preços dos jogos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/precos-jogos.webp" width="260" alt="Os Preços dos jogos"></p>

Também em Integrações:

- **Menor preço** (desligado de início): o melhor preço de agora e o menor de todos dos jogos em **Quero jogar** e da lista de desejos da Steam, sem os que você já tem. Com a chave grátis do [IsThereAnyDeal](https://isthereanydeal.com/apps/my/) (crie um app e copie a **API key**), as lojas do Brasil, em reais; sem ela, a [CheapShark](https://www.cheapshark.com), em dólar.
- **Conferir a cada**: Só quando eu pedir, Todo dia (de início), A cada 3 dias, Toda semana ou **Outro**, de 1 a 365 dias, no **Horário** escolhido. **Conferir agora** faz na hora. Uma lista com centenas de jogos é conferida em partes, sozinha, e a tela diz quantos faltam.
- **Avisar no celular** (desligado de início): um aviso com os jogos que entraram em promoção, com desconto e até 10% acima do menor preço de todos. É um aviso por queda, para quem estiver em **Quem recebe**.
- **Grátis na Epic** (desligado de início): os grátis da semana na Epic Games Store, no Agora, olhados de 6 em 6 horas, com um **Avisar no celular** só dele.

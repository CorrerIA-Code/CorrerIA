## <img src="../../../apps/correria/docs/icons/globe.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sem o Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-entrar.webp" width="260" alt="A tela de entrar no site"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-modulos.webp" width="260" alt="A lista de módulos, no celular"></p>

O CorrerIA também funciona fora do Home Assistant, num computador seu ou num servidor alugado, e abre no navegador. No primeiro acesso, escolha onde ficam as pessoas, as listas e as agendas:

- **Neste site**: tudo é cadastrado aqui, e não precisa ter o Home Assistant. Se tiver, as luzes, as portas, os sensores e o medidor de luz dele podem ser ligados à parte.
- **Home Assistant**: as pessoas, as agendas, as listas, a localização e os avisos no celular seguem lá.

Nos dois:

- O CorrerIA fica em `/correria`, e cada módulo no endereço dele: `/correria/economia`, `/correria/resolvia` e assim por diante.
- No computador, a lista de módulos fica no pé da barra lateral. No celular, toque no nome do módulo, no alto da tela. Ela mostra só os módulos que a pessoa pode abrir.
- Cada pessoa entra com um nome e uma senha só do site.
- Sem o Home Assistant, as Configurações mostram só o que funciona no site. A IA vem do CorrerIA, com a chave do Claude, do Gemini, do ChatGPT ou do OpenRouter; a fala, com a do Gemini ou a do ChatGPT.

### Do que você precisa

- Um computador que fique sempre ligado, com o Docker e o Git. Não pode ser o do Home Assistant OS, que não aceita outros programas.
- Um endereço na internet para o site, como `casa.exemplo.com`.
- Para usar o Home Assistant, ele tem que estar ao alcance desse computador. Na rede de casa, pelo número dele, como `http://192.168.1.10:8123`. De um servidor alugado, pelo endereço de fora.

### Instalar

1. No computador do site, baixe a pasta e crie o arquivo das escolhas:

   ```
   git clone --depth 1 https://github.com/CorrerIA-Code/CorrerIA
   cd CorrerIA/site
   cp .env.example .env
   ```

2. Abra o arquivo `.env` e preencha. Cada linha diz o que é.
3. Se os módulos já estão no Home Assistant, vá em Configurações > Sistema > Backups e faça um backup manual com os 8 módulos e a pasta share. Baixe o arquivo e ponha na pasta `site/backup`.
4. Nesse caso, pare também os módulos no Home Assistant e desligue o Iniciar na inicialização de cada um. Com os dois lugares ligados, os avisos e as tarefas se repetem.
5. Prepare o site e, se fez o backup, traga os dados. O programa diz o que veio de cada módulo:

   ```
   docker compose build
   docker compose run --rm trazer
   ```

6. Ligue o site e veja o endereço do primeiro acesso, que serve uma vez e vale 2 dias:

   ```
   docker compose up -d
   docker compose logs site
   ```

7. Abra esse endereço e escolha onde ficam as pessoas, as listas e as agendas. Quem trouxe os dados do Home Assistant escolhe **Home Assistant**.
8. Em **Neste site**, escreva o seu nome e crie a sua senha. Em **Home Assistant**, cole o endereço e o token, com o passo a passo na tela, diga quem é você e crie a sua senha.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-primeiro-acesso.webp" width="260" alt="O primeiro acesso ao site"></p>

Os módulos parados no Home Assistant guardam os dados de antes. Só desinstale depois de usar o site por um tempo.

### Administrar o site

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-pessoas.webp" width="260" alt="O cartão Quem entra no site, com o convite do Beto"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-listas.webp" width="260" alt="O cartão Listas e agendas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-aparelhos.webp" width="260" alt="O cartão Aparelhos da casa"></p>

Quem administra toca em **Administrar o site**: no celular, no pé da lista de módulos; no computador, na sua conta. O endereço direto é `/correria/admin`.

- **Quem entra no site**: toque em **Convidar** e mande o endereço para a pessoa, que cria a própria senha. O endereço vale 2 dias. Para quem esqueceu, **Nova senha**.
- **Adicionar pessoa**: todos os módulos reconhecem quem você cadastra. O contrário não vale: quem está só no CronologIA, como uma criança, não entra no site.
- **Listas e agendas**: **Nova lista ou agenda** cria uma que fica no site. As listas aparecem no ResolvIA, e as agendas, no CronologIA. As do Google e do Outlook se ligam no CorrerIA.
- **Trazer do Home Assistant**, para quem passou a guardar tudo no site: ligue o Home Assistant em **Aparelhos da casa**, marque as listas e as agendas e toque em **Trazer**. Vêm os itens e os compromissos dos últimos 10 anos e dos próximos 3. O que os módulos tinham ligado a cada item continua ligado. As pessoas não vêm. Depois disso, dá para desligar o Home Assistant.
- **Aparelhos da casa**, com tudo no site: ligue o Home Assistant só para as luzes, as portas, os sensores e o medidor. Se ele parar, os módulos continuam sem os aparelhos.
- **Home Assistant**, com tudo nele: mostra se a ligação está funcionando. **Mudar a ligação** troca o endereço ou o token, que não aparece mais em nenhuma tela.

### Lugares e tempo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-lugar.webp" width="260" alt="A cidade da casa, em Lugares e tempo"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-tempo.webp" width="260" alt="A casa e a Previsão do tempo"></p>

Em **Administrar o site**, com tudo no site. Com o Home Assistant, o lugar da casa e a previsão vêm dele.

1. Em **Casa**, toque em **Escolher**.
2. Escreva a cidade e toque em **Procurar**, ou toque em **Onde estou**. Também servem os números do mapa: no Google Maps, segure o dedo no lugar e copie os dois.
3. Confira o **País**, que vem da cidade escolhida. O botão **WhatsApp** dos módulos usa o código de telefone dele.
4. Toque em **Salvar**. A previsão se atualiza a cada meia hora.

Em **Previsão do tempo**, **Mudar** escolhe de onde ela vem:

- [Open-Meteo](https://open-meteo.com/): grátis e sem chave. Já vem escolhido. Os dados têm a licença [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) e servem para uso pessoal.
- [OpenWeather](https://openweathermap.org/): grátis com uma chave. Uma chave nova pode levar algumas horas para valer.
- [WeatherAPI.com](https://www.weatherapi.com/): grátis com uma chave.

Depois de escolher, a linha da **Previsão do tempo** diz quantos dias aquele serviço manda. O serviço recebe só a posição da casa, arredondada para perto de 1 km. Se ele parar, a última previsão continua por 3 horas.

### Avisos no celular e no computador

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-conta.webp" width="260" alt="A conta do Beto, com o Receber avisos"></p>

O site manda os lembretes e os avisos de todos os módulos para o Android e para o Windows, com ou sem o Home Assistant. Uma vez em cada aparelho:

1. Abra o site no Chrome ou no Edge e entre com o seu nome.
2. Abra **A sua conta**: no celular, o botão no pé da lista de módulos; no computador, o desenho da pessoa ao lado de **Módulos**.
3. Ligue **Receber avisos** e escolha **Permitir** quando o navegador perguntar.
4. Toque em **Testar**: o aviso aparece em segundos.

- **No Android**, o aviso chega com o site fechado. **No computador**, o navegador precisa estar aberto.
- **Os botões do aviso** valem como no celular com o Home Assistant. Um pedido delicado, como abrir o portão, abre o site para você confirmar.
- **Quem recebe** continua em cada módulo: o aviso vai a todos os aparelhos em que a pessoa ligou. **Aparelhos conectados** mostra quais.
- **Avisos do sino**: sem o Home Assistant, eles chegam a quem administra o site.
- Se a tela disser que os avisos estão bloqueados, toque no cadeado ao lado do endereço e permita as notificações. Eles pedem o `https`.
- Os avisos do site funcionam no Chrome, no Edge, no Firefox e no Safari. Se a tela disser que o site não manda avisos para o seu navegador, use um desses. O registro do site mostra o endereço do serviço a quem administra.

O aviso passa pelo serviço do navegador, cifrado: só o seu aparelho lê.

### O aplicativo do Android

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-celular.webp" width="260" alt="O cartão Este celular"></p>

O site em tela cheia, com um ícone no celular. Precisa do Android 12 ou mais novo e do endereço seguro do site.

1. No GitHub, com a sua conta aberta, vá em **Actions**, escolha **CorrerIA - Android** e abra a execução mais nova do `main`.
2. Em **Artifacts**, baixe o **CorrerIA-apk**. Abra o arquivo baixado e toque em `CorrerIA.apk`.
3. O Android pede para permitir a instalação por aquele aplicativo. Permita e instale.
4. Abra o CorrerIA, escreva o endereço do site e entre com o seu nome. Do Android 17 em diante, com o site na rede da casa, o celular pede para achar os dispositivos por perto. Permita: sem isso, o aplicativo não abre o site.
5. Em **A sua conta**, ligue **Receber avisos**.

**O que os módulos usam do celular**: em **A sua conta**, no cartão **Este celular**, toque em **Escolher o que os módulos usam**. Tudo começa desligado.

- **Localização**: para o **Chegou em casa** e o **Saiu e esqueceu ligado**. Escolha «Permitir o tempo todo».
- **Bateria** e **Despertador**: para o **Despertador de amanhã**.
- **Peso, pressão e febre**: as medidas do Conexão Saúde, a partir do Android 14. Ligue primeiro no celular e depois no CronologIA. A primeira pode levar até uma hora.
- **Compras do cartão**: o GerencIA anota a compra quando chega o aviso do banco. Você marca quais bancos.
- **Aplicativos usados**: para as novidades do InventarIA.

Mais sobre ele:

- **Compartilhar**, do Android, manda para o CorrerIA um link ou um texto (**Mandar do celular**).
- **Com o Home Assistant na base do site**, a localização continua a vir do aplicativo dele. Com os dois no mesmo celular, deixe os avisos ligados em um só.
- **«Configuração restrita»**: abra **Informações do app**, toque nos três pontos e em **Permitir configurações restritas**.
- **O celular não deixa instalar**: o Play Protect e o Bloqueador automático da Samsung barram o que vem de fora da loja. Libere só para esta instalação.
- **Trocar o endereço do site** fica no mesmo cartão. **Ver a demonstração**, na primeira tela, abre uma cópia com dados inventados, sem internet.
- **Quem sai do site** no celular deixa de contar: a posição e as medidas daquele aparelho somem.

### O aplicativo do relógio

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/site-relogio.webp" width="260" alt="O cartão Relógio"></p>

O dia, a lista de compras e as perguntas no pulso, num relógio com o Wear OS (Android 11 ou mais novo). Ele precisa do aplicativo do Android no celular.

1. No GitHub, na mesma execução do **CorrerIA-apk**, baixe também o **CorrerIA-watch-apk** e abra o arquivo baixado.
2. No relógio, abra as configurações, entre em **Sobre o relógio** e toque sete vezes no número da versão. Em **Opções do desenvolvedor**, ligue a **Depuração ADB** e a **Depuração sem fio**.
3. No celular, no mesmo Wi-Fi, instale da Play Store o **Wear Installer 2** e mande por ele o `CorrerIA-watch.apk`.
4. Abra o CorrerIA no relógio.
5. No aplicativo do celular, em **A sua conta**, no cartão **Relógio**, toque em **Ligar o relógio**. Se o relógio pedir para achar os dispositivos por perto, permita.
6. No relógio, desligue as duas opções do passo 2.

- **Feito** marca a tarefa, a rotina, o remédio ou o item da lista. Outro toque desfaz.
- **Perguntar**: fale, e a resposta aparece no relógio. O que muda alguma coisa espera o seu **Sim**. Valores em dinheiro não aparecem.
- **Sem rede**, o relógio mostra a última lista, e o que você marcou vai quando ela volta.
- **Para desligar**, tire o relógio em **Aparelhos conectados**.

### Google Agenda e Google Tasks

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/agendas-google.webp" width="260" alt="O Google Agenda, na Conta do Google"></p>

Com tudo **neste site**, as agendas do Google aparecem no CronologIA e as listas do Google Tasks, no ResolvIA. O que muda num lado muda no outro. Com o Home Assistant como base, elas chegam por ele.

Siga os passos da **Conta do Google**, com as chaves **Google Agenda** e **Google Tasks**. No fim, em **Quais agendas** e **Quais listas**, toque nas que quer ver. Se o Google disser que não verificou o app, é o seu: toque em **Avançado** e siga.

### Agenda do Outlook

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/agendas-outlook.webp" width="260" alt="O código para entrar com o Outlook"></p>

Vale para a conta pessoal (outlook.com, hotmail.com) e para a do trabalho, quando a empresa deixa.

1. Em **Configurações › Integrações › Conta do Outlook**, ligue **Agenda do Outlook**.
2. Em [Registros de aplicativo](https://go.microsoft.com/fwlink/?linkid=2083908), da Microsoft, toque em **Novo registro**, dê um nome e escolha **Qualquer locatário do Entra ID + contas pessoais da Microsoft**.
3. Toque em **Registrar**, abra **Autenticação** e ligue **Permitir fluxos de clientes públicos**.
4. Em **Visão geral**, copie o **ID do aplicativo (cliente)**, cole no cartão e toque em **Salvar**.
5. Toque em **Entrar com o Outlook**, copie o código e toque em **Abrir a página**. Cole o código lá, escolha a conta e toque em **Aceitar**. O código vale 15 minutos.
6. Volte ao cartão: em **Quais agendas**, toque nas que quer ver.

Se a página do passo 2 pedir um diretório, crie antes a [conta gratuita do Azure](https://azure.microsoft.com/pricing/purchase-options/azure-account) com o mesmo e-mail. A Microsoft pede um telefone e um cartão para confirmar quem você é.

### As agendas e as listas de fora

- **Quando muda**: o que você faz nos módulos vai na hora. O que muda lá chega em até 3 minutos do Google Agenda e em até 5 do Google Tasks e do Outlook. **Atualizar agora** busca na hora.
- **Só para ver**: as que têm o olho, como a de feriados, não aceitam mudança pelos módulos.
- **O que aparece**: tudo, desde o primeiro compromisso, e também as tarefas concluídas. No Outlook, o que você muda lá num compromisso de mais de dois anos atrás ou à frente leva até uma semana para chegar aqui. No Google Tasks, uma concluída há mais de dois meses leva até um dia.
- **Prazo no Google Tasks**: o Google guarda só o dia, sem a hora.
- **Repetição**: a que só o Google ou o Outlook sabe fazer aparece certa, mas se muda lá.
- **Convidados**: o Outlook avisa cada um da mudança. O Google não avisa.
- **Sem resposta**: você vê o que já tinha chegado, e a mudança espera você tentar de novo.
- **Tirar uma agenda**, desligar a chave ou sair da conta tira só do site.
- **Login vencido**: uma linha no alto da tela avisa. O login fica só no CorrerIA, fora do backup.

### A casa demo

Para mostrar os módulos a uma visita sem mostrar os seus dados: com o nome **demo** e a senha **1234**, ela entra na demonstração. Nada do que ela muda fica guardado.

1. No arquivo `.env`, escreva `COMPOSE_PROFILES=casa,demo` (ou `servidor,demo`).
2. Rode `docker compose up -d --build`.

A mesma demonstração está numa página aberta, sem instalar nada: https://correria-code.github.io/CorrerIA/

### O MCP Brasil

Um extra para a **Conversa** responder com dados públicos, como CEP, dólar, feriados, UPA e marés. O que dá para perguntar está em **Outros MCPs na Conversa**.

1. No arquivo `.env`, escreva `COMPOSE_PROFILES=casa,brasil` (ou `servidor,brasil`). Se já houver outro nome na linha, como `demo`, só junte o `brasil`.
2. Rode `docker compose up -d`.
3. No CorrerIA, em **Mais › Configurações › MCP › Outros MCPs**, toque em **Ligar** na linha **MCP Brasil**.

Para tirar, apague o MCP Brasil no CorrerIA, tire o `brasil` da linha e rode `docker compose rm -sf correria-mcp-brasil`.

### O endereço seguro

O celular só libera o microfone e a câmera num endereço `https`. O `.env` tem dois jeitos, na linha `COMPOSE_PROFILES`:

- `casa`: para um computador de casa, com o túnel da Cloudflare. Nada se abre no roteador. No painel da Cloudflare, crie um túnel, copie o token para `TUNEL_TOKEN` e aponte o endereço do site para `http://site:8080`.
- `servidor`: para um servidor alugado. Aponte o endereço para o número do servidor e deixe as portas 80 e 443 livres. O certificado se faz sozinho.

O WhatsApp e o conector das IAs entram pelo mesmo endereço do site. Se eles já usam um túnel da Cloudflare, leve esse endereço para o site.

### Atualizar

```
git pull
docker compose pull
docker compose up -d --build
```

### O que muda

- Sem o Home Assistant, a localização das pessoas vem do aplicativo do Android, e não há a IA nem a voz dele.
- O backup do Home Assistant não guarda mais os módulos. Guarde uma cópia da pasta `site/dados`, com o site parado (`docker compose stop`).
- A IA do Home Assistant recebe as fotos e os áudios, mas não os PDFs. Para os PDFs, use o Claude, o Gemini ou o ChatGPT com a chave colada no CorrerIA.
- O Chrome virtual só funciona num computador seu. No `.env`, ponha `CHROME_PORTA=52000` e, em `SITE_IP`, o número do computador na rede.

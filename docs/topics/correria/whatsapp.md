## <img src="../../../apps/correria/docs/icons/phone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;WhatsApp

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp.png" width="260" alt="O WhatsApp"></p>

As pessoas conversam com os módulos num contato do WhatsApp, pela **API oficial da Meta**: sem risco de o número ser bloqueado. Só os números cadastrados recebem resposta. Quem responde é a IA: a aba **WhatsApp** só aparece com a chave **Usar IA** ligada, em **Mais › Configurações › Integrações › IA**. Você precisa de:

- uma conta na Meta para desenvolvedores. A Meta dá um **número de teste**, que só conversa com os poucos números que você cadastrar nela. Depois, use um número só do CorrerIA, com um chip que não esteja no WhatsApp comum;
- o CorrerIA na internet com **https**: pelo **Duck DNS** e o roteador ou pelo **túnel da Cloudflare** (veja **Conector MCP**). O Home Assistant Cloud não serve, porque ele não chega nos módulos. Sem o Home Assistant, vale o endereço em que você abre o CorrerIA.

### 1. Na Meta (developers.facebook.com)

1. **Meus apps > Criar app**, tipo **Empresa**, e adicione o produto **WhatsApp**.
2. Em **WhatsApp > Configuração da API**, anote o **ID do número de telefone** e cadastre o seu celular como destinatário do número de teste (chega um código pelo WhatsApp).
3. Token que não vence: em **business.facebook.com > Configurações > Usuários do sistema**, adicione um usuário **Administrador**, dê a ele o app e o WhatsApp como ativos e toque em **Gerar token**, com as permissões `whatsapp_business_messaging` e `whatsapp_business_management` e validade **Nunca**. O token da tela de Configuração da API vence em 24 horas.
4. Em **Configurações do app > Básico**, copie a **Chave secreta do aplicativo**. Ela confere que cada mensagem veio mesmo da Meta.

### 2. No Home Assistant e no roteador

1. Instale o app **Duck DNS**. Crie um nome em duckdns.org (como `casa-exemplo.duckdns.org`), cole o token e ligue o **Let's Encrypt**. O certificado se renova sozinho.
2. No roteador, encaminhe a porta **8443** (TCP) para o IP do Home Assistant, porta 8443. Para usar outra, mude em **Configurações > Aplicativos > CorrerIA > Rede**.

Só o endereço do webhook fica aberto na internet: a tela continua só no Home Assistant, e a mensagem sem a assinatura da Meta é recusada.

### 3. No CorrerIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp-conta.webp" width="260" alt="O cartão WhatsApp, com a conta conferida"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp-webhook.webp" width="260" alt="O cartão Webhook na Meta"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/whatsapp-quem.webp" width="260" alt="O cartão Quem conversa"></p>

1. Em **Configurações › WhatsApp**, ligue **Usar o WhatsApp** e cole o ID do número, o token e a chave secreta. O CorrerIA confere com a Meta e mostra o número e o nome.
2. **Webhook na Meta**: escreva o **Endereço público** (como `https://casa-exemplo.duckdns.org:8443`; pelo túnel, sem a porta). Na Meta, em **WhatsApp > Configuração > Webhook**, cole a **URL de retorno** e o **Token de verificação** e toque em **Verificar e salvar**. Em Campos do webhook, assine **messages**. Se o cartão avisar de uma assinatura errada, copie de novo a **Chave secreta do aplicativo**.
3. **Quem conversa**: quem administra escreve o WhatsApp de cada pessoa. Os outros números aparecem em **Últimas mensagens** como «sem cadastro», sem resposta.

Mande «oi» do seu WhatsApp para o número do CorrerIA.

### Como responde

- Pelo WhatsApp, a IA fala só dos módulos: é a regra do WhatsApp para contatos de empresas. Para mudar algo, ela diz o que vai fazer e espera o **Sim**, como na Conversa.
- **Áudio**: o CorrerIA ouve pela fala para texto escolhida no **Falar**. A linha «Áudios do WhatsApp viram texto pelo …» mostra qual. Se não der, a resposta pede para escrever.
- **Fotos e PDFs**, quantos precisar, com o pedido na legenda da primeira. Vídeo, figurinha e localização não são entendidos.
- **Responder pelo WhatsApp** pausa as respostas sem desligar nada. Sem nenhuma IA no Home Assistant, quem responde é o GerencIA, com a IA dele.
- **Últimas mensagens** mostra o que chegou, o que foi respondido e os erros, com **Ver mais** no fim. Elas ficam o tempo escolhido em **Configurações › Opções › Conversas**. O WhatsApp só deixa responder por um tempo curto depois da última mensagem da pessoa.

### Custo e privacidade

- A Meta não cobra as mensagens que as pessoas mandam. As respostas têm uma parte grátis por mês, para cada número; depois, cada uma custa alguns centavos. Quantas são grátis e quanto custa cada uma aparecem embaixo de **Responder pelo WhatsApp**, pelo [preço da Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) para o Brasil.
- Sem uma forma de pagamento cadastrada na Meta, as respostas param no fim das grátis e voltam no mês seguinte.
- As perguntas e as respostas do WhatsApp passam pelos servidores da Meta.
- As chaves, os tokens e o login das IAs conectadas ficam só no CorrerIA e entram no backup do Home Assistant. A tela mostra só o fim das chaves.

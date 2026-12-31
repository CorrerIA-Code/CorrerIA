## <img src="../../../apps/correria/docs/icons/plug.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conector MCP

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/claude-gemini.png" width="260" alt="O pedido de uma IA"></p>

A aba **MCP**, em Configurações, liga os módulos em outras IAs que aceitam um conector remoto, como o Claude, o ChatGPT e o Gemini. A IA lê os dados e, se você deixar, muda. O que ela lê vai para a empresa dela, como qualquer conversa.

As IAs só conectam na porta **443**, a do https, sem porta no fim do endereço. Há dois jeitos:

- **Pelo roteador**: encaminhe a porta de fora **443** para o IP do Home Assistant, porta **8443**. Algumas operadoras bloqueiam a 443; aí use o túnel.
- **Pelo túnel da Cloudflare**, sem abrir porta (veja abaixo).

1. Ligue **Ligar o conector** e escreva o **Endereço da casa na internet** (como `https://casa-exemplo.duckdns.org`). Pode ser o do WhatsApp ou outro.
2. Copie o **Endereço do conector**, que termina em `/mcp`.
3. Na IA, adicione um **conector personalizado**: um nome, o endereço e o login em **OAuth**, sem cliente. Algumas pedem um plano pago ou um modo de desenvolvedor.
4. Abre uma página com um **código**. No CorrerIA, o pedido aparece na Conversa. Confira o código e o endereço de quem pede (o do Claude é `claude.ai`), escolha **Ver e mudar** ou **Só ver** e toque em **Aprovar**. Se não foi você, **Recusar**.

### As IAs conectadas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/conector.webp" width="260" alt="As IAs conectadas"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/ias-conectadas.webp" width="260" alt="Aprovar no celular"></p>

- Em **Ver e mudar**, a IA lê e faz o que você pedir. Em **Só ver**, só lê. Troque em **Conectados**; algumas IAs só percebem numa conversa nova.
- Só quem administra liga o conector e o túnel, aprova, recusa e escolhe. As mudanças ficam no nome de quem aprovou. Se essa pessoa sai do Home Assistant, a IA dela não entra mais.
- **Desconectar** tira na hora, e **Desconectar todas**, todas de uma vez.
- **Últimas mudanças** mostra o que elas mudaram. **Leu nos últimos 7 dias**, em cada uma, mostra os módulos que ela leu e quantas vezes, nunca o quê.
- Desligado, o endereço do conector some da internet.

**Aprovar no celular** (vem desligado), em **Mais › Configurações › Opções › IAs conectadas**: abrir uma porta ou mexer no alarme só sai por uma IA conectada com isso ligado. O pedido vira um aviso no celular, com **Sim** e **Não**. Sem resposta em 5 minutos, nada acontece.

- **Quem aprova** (quem administra escolhe): todas as pessoas ou **Quem conectou a IA**. Vale a primeira resposta. O celular precisa do login da própria pessoa.
- Cada IA tem um pedido por vez e até 6 avisos por hora. Depois de um Não, fica 5 minutos sem mandar outro.
- No iPhone, segure o aviso para ver os botões. Depois de ligar, comece uma conversa nova na IA.

**Avisar acesso estranho** (desligado de início): se a conexão do Claude for usada fora dos [endereços da Anthropic](https://platform.claude.com/docs/en/api/ip-addresses), quem administra recebe um aviso, com **Desconectar**. O CorrerIA avisa, não bloqueia. A lista desses endereços vem de uma tabela, que ele busca todo dia, e a dos da Cloudflare, dela mesma, uma vez por semana. O mesmo lugar avisa uma vez por semana. O Claude Code, o Gemini e o ChatGPT não entram nessa conta. Vale para quem chega direto na porta 443 ou pelo túnel da Cloudflare; com outro proxy na frente, o CorrerIA não sabe de onde veio e não avisa.

**Telas dentro do Claude** (desligado de início): peça «mostra a lista de compras», «mostra o meu dia» ou «mostra as contas dos próximos 15 dias», e aparece uma tela com o círculo para marcar ali mesmo. Em **Só ver**, sem o círculo. Se não aparecer, comece uma conversa nova ou conecte outra vez.

### Se a IA não consegue chegar

O cartão ajuda a achar o que falta:

- **O certificado é de outro endereço**: o domínio do app Duck DNS não é o do conector. Corrija e reinicie o CorrerIA.
- **As IAs só conectam na porta 443**: tire a porta do endereço e, no roteador, mande a 443 para a 8443.
- **O app Duck DNS está parado**, **sem domínio** ou **atualiza outro domínio**: arrume em **Configurações > Aplicativos > Duck DNS**.
- **O endereço leva a outro IP**: reinicie o Duck DNS e confira o domínio e o token.
- **Nenhuma conexão de fora**: no celular, sem o Wi-Fi, abra `https://seu-endereço/.well-known/oauth-authorization-server`. Quando chega, aparece um texto com "issuer". Se o IP do roteador for diferente do que os sites mostram, a operadora usa CGNAT: peça um IP público ou use o túnel. Se a 8443 abre e a 443 não, a operadora bloqueia a 443: use o túnel.
- **Chegou de fora, mas não abriu**: o https não fechou.

### Túnel da Cloudflare (sem abrir porta)

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/tunel.webp" width="260" alt="O conector pelo túnel da Cloudflare"></p>

O Home Assistant sai para a internet pelo túnel, e a Cloudflare recebe as IAs na 443 dela. Precisa de um **domínio seu** na Cloudflare; o do Duck DNS não serve.

1. **Na Cloudflare**: crie a conta, ponha o seu domínio (como `casa-exemplo.com.br`) e troque os servidores DNS dele pelos dois que ela indicar. Ligue os **WebSockets**.
2. **No CorrerIA**, na aba MCP: escreva o endereço com um nome no seu domínio (como `https://correria.casa-exemplo.com.br`) e ligue **Pelo túnel da Cloudflare**. Aparece o que copiar para o próximo passo, com a porta 8444, que é só da rede de casa.
3. **No Home Assistant**: na Loja de aplicativos, adicione o repositório `https://github.com/homeassistant-apps/app-cloudflared` e instale o **Cloudflared**. Na **Configuração** dele, deixe **External Home Assistant Hostname** vazio e, em **Additional Hosts**, cole o que o CorrerIA mostrou. Inicie, abra o endereço que aparece no **Registro** e autorize o seu domínio.
4. **Confira**: o cartão mostra **Chegou uma conexão pelo túnel**.

O WhatsApp pode usar o mesmo endereço. Com o túnel funcionando, a porta do roteador pode ser fechada.

## <img src="../../../apps/correria/docs/icons/plug.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Outros MCPs na Conversa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/outros-mcps.webp" width="260" alt="Os Outros MCPs"></p>

O contrário do conector: traz para a **Conversa**, o WhatsApp e o Telegram as ferramentas de outro serviço. Fica em **Configurações › MCP**, para quem administra, com a IA ligada.

1. Toque em **Novo MCP** e escreva o **Nome**. É por ele que você fala com a IA.
2. Cole o **Endereço** e, se o serviço pedir, o **Token**.
3. Em **Para que serve**, escreva o assunto em poucas palavras e toque em **Adicionar**.

**O do Home Assistant**: lá, adicione a integração **Model Context Protocol Server** e, no seu perfil, em **Segurança**, crie um **token de acesso de longa duração**. O endereço é `http://<o endereço do Home Assistant>:8123/api/mcp`.

- Ler é na hora. O que muda espera o **Sim**. **Fazer sem pedir o Sim** libera as ferramentas que você escolher. Abrir, destrancar, apagar, reiniciar e o alarme sempre esperam; se a IA leu algo de fora naquele pedido, tudo espera.
- De início, só quem administra usa. **Liberar para a casa toda** abre para os outros. As IAs conectadas e o assistente de voz não usam.
- Não funciona o MCP que só entra com uma conta, sem token, o que roda como um programa no computador, sem endereço, nem um token num endereço de fora sem `https`.
- De cada MCP entram até 200 ferramentas.

### MCP Brasil

Um extra, instalado à parte, para a **Conversa**, o WhatsApp e o Telegram responderem com dados públicos do Brasil. O CorrerIA funciona sem ele.

1. **No Home Assistant**, em **Configurações › Aplicativos › Loja de aplicativos**, instale o **MCP Brasil** e toque em **Iniciar**. **Sem o Home Assistant**, siga **O MCP Brasil**, em **Sem o Home Assistant**.
2. No CorrerIA, em **Mais › Configurações › MCP › Outros MCPs**, toque em **Ligar** na linha **MCP Brasil**. Ela aparece até um minuto depois de ele iniciar.

O que dá para perguntar:

| Assunto | Por exemplo |
|---|---|
| Endereço | «de onde é o CEP 01310-100?», «que escolas e postos há perto dele?», «de que cidades é o DDD 13?» |
| Dinheiro | «quanto está o dólar?», «qual é a Selic?», «quanto a poupança está rendendo?», «o que o mercado espera da inflação?» |
| Saúde | «onde tem UPA em Santos?», «qual é o telefone da Santa Casa?», «como está a dengue na minha cidade?» |
| Datas | «em que dia cai o Carnaval de 2027?», «quais são os feriados do ano que vem?» |
| Praia | «que horas a maré sobe amanhã em Santos?» |
| Empresas e bancos | «de quem é este CNPJ?», «qual é o banco 260?» |
| Notícias e leis | «quais são as últimas notícias?», «saiu algo do salário mínimo no Diário Oficial?» |
| Curiosidades | «quantas pessoas se chamam Ana?», «quantos habitantes tem Santos?», «há queimadas no meu estado?» |

- Ele só lê: a resposta vem sem o **Sim**. De início, só quem administra usa; no lápis da linha, **Liberar para a casa toda** abre para os outros.
- Os dados são públicos e vêm de fora: IBGE, Banco Central, Ministério da Saúde, INPE, Diário Oficial, Agência Brasil e outros. Podem ter erro ou atraso. Confira na fonte antes de decidir algo de saúde, de dinheiro ou de prazo.
- Para fora vai o que a consulta pede, como o CEP, o CNPJ, a cidade ou a data. O extra não vê os dados dos módulos.
- Numa emergência, ligue 192. A lista de hospitais não diz se o lugar está aberto agora.
- Ocupa uns 150 MB no disco e uns 130 MB de memória.
- Se ele parar, a linha dele diz que não deu para chegar no endereço. Não é um serviço do governo. De onde vem cada dado está no [manual do MCP Brasil](https://github.com/CorrerIA-Code/CorrerIA/blob/main/extras/mcp-brasil/DOCS.md).

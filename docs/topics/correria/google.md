## <img src="../../../apps/correria/docs/icons/user.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Conta do Google

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/google.webp" width="260" alt="A Conta do Google"></p>

Em **Configurações › Integrações › Conta do Google** (desligada de início). Você entra uma vez e liga o que quiser: as listas em planilhas, os e-mails e, sem o Home Assistant, a agenda e as tarefas.

1. Ligue a chave do que você quer usar.
2. No [Modo pessoal](https://console.cloud.google.com/auth/overview/personal) do Google Cloud, escolha **App para computador**, aceite os termos e toque em **Continuar**. Aparecem o **ID do cliente** e a **chave secreta**. Não tem custo, só a sua conta entra, e o acesso não vence.
3. Cole os dois no cartão e toque em **Salvar**.
4. Ative no mesmo projeto o que você ligou: o [Google Planilhas](https://console.cloud.google.com/flows/enableapi?apiid=sheets.googleapis.com) e o [Google Drive](https://console.cloud.google.com/flows/enableapi?apiid=drive.googleapis.com), o [Gmail](https://console.cloud.google.com/flows/enableapi?apiid=gmail.googleapis.com), o [Google Agenda](https://console.cloud.google.com/flows/enableapi?apiid=calendar-json.googleapis.com) ou o [Google Tasks](https://console.cloud.google.com/flows/enableapi?apiid=tasks.googleapis.com).
5. Toque em **Entrar com o Google**, escolha a conta, marque todas as caixas e toque em **Continuar**.
6. No fim, a página não abre, e tudo bem: copie o endereço inteiro da barra (começa com `http://127.0.0.1`), cole em **Endereço copiado** e toque em **Concluir**.

- Já entrou para outra coisa? Faça só os passos 1, 4, 5 e 6, com a mesma conta. O cartão diz **Falta permitir o Gmail**, por exemplo.
- **Já tem um projeto no Google Cloud?** Crie nele, em [Credenciais](https://console.cloud.google.com/apis/credentials), um **ID do cliente OAuth** do tipo **App para computador**. Em [Público-alvo](https://console.cloud.google.com/auth/audience), deixe o app **Em produção**, para o login não vencer.
- **redirect_uri_mismatch**: o cliente é de outro tipo. Toque em **Apagar o ID do cliente** e crie outro.
- O login fica só no CorrerIA, fora do backup: num backup restaurado, as suas escolhas voltam, e você entra de novo. **Sair da conta** esquece o login; as planilhas continuam no seu Drive.

### As listas em planilhas

Cada lista que você escolher vira uma planilha no seu Google Drive, sempre a mesma, e o CorrerIA põe em dia sozinho. Ele só enxerga os arquivos que ele mesmo criou. Ligue **Listas em planilhas** e toque em cada uma:

| Lista | De onde vem | O que tem |
|---|---|---|
| **Lançamentos** | GerencIA | os lançamentos do ano, uma aba por mês; até março, também os três últimos meses do ano passado |
| **Investimentos** | GerencIA | cada investimento, com o valor de hoje, o rendimento e o vencimento |
| **Itens da casa** | InventarIA | os itens, com o cômodo, o valor, a garantia e com quem está; sem os consumíveis |
| **Lista de compras** | EconomIA | cada produto, com a loja mais barata e o preço de cada unidade na última busca |
| **Tarefas** | ResolvIA | as tarefas por fazer, com o prazo; sem as listas ocultas |
| **Agenda** | CronologIA | os próximos 30 dias; sem as rotinas da casa e sem os remédios |

O **Resumo do mês** (um por mês) e os **Blocos do MemorIA** que você escolher viram documentos do Google.

- **Quando atualizar**: **Todo dia**, **Toda semana**, **Só quando eu pedir** ou **Outro** (de 1 a 365 dias), no **Horário** escolhido. **Atualizar agora** faz na hora. Pela Conversa: «atualiza a planilha de tarefas».
- **O que você escreve** nas abas do CorrerIA se perde: elas são refeitas a cada vez. Para as suas contas, crie uma aba sua na mesma planilha. Dá para mudar o nome, a pasta e compartilhar. Se você apagar uma, ele cria outra e avisa.
- **O que nunca vai**: telefones, IMEI e números de série. No lugar aparece «•••».
- **Quando algo não dá certo**, a linha da lista diz o que houve, e a planilha fica como estava. Se o login vencer, uma linha na Conversa avisa.

### Os e-mails do governo

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/emails-governo.webp" width="260" alt="Os E-mails do governo"></p>

**E-mails do governo** (desligada de início) traz os avisos que os órgãos mandam para o seu Gmail. Cada um vira uma mensagem na Conversa e um aviso no celular, com o resumo, o valor e o vencimento. Vale o que chegar depois de ligar. O CorrerIA só lê: no Gmail nada muda.

Chegam por e-mail o do pedágio eletrônico e os avisos de muitos órgãos. A multa e a Carteira de Trabalho avisam pelos aplicativos da CNH e da Carteira de Trabalho, e não aparecem aqui.

- **De quem**: **Todo endereço .gov.br** já vem marcado. Em **Outro**, escreva um endereço ou só o que vem depois do @.
- **Conferir a cada**: **15 min**, **30 min**, **1 hora**, **6 horas**, **1 dia** ou **Outro** (de 1 a 168 horas). **Conferir agora** faz na hora.
- **Quem recebe**: só quem está marcado. **Testar no meu celular** manda um exemplo.
- Embaixo de cada mensagem: **Pôr nas contas** (no GerencIA), **Pôr no calendário** (no CronologIA) e **Dispensar**. Nada vai antes do seu **Sim**, e nada é pago sozinho.

**Golpe por e-mail**: o CorrerIA só acredita em quem o Gmail conferiu. O que se diz do governo e não passa vira um alerta, no máximo um por dia de cada remetente. Nenhum link de e-mail aparece: para pagar, abra o site ou o aplicativo do órgão. Confira pelo domínio, ao lado do nome.

**O que vai para a IA**: o texto do e-mail, sem o CPF e os números compridos. Uma ordem escrita no e-mail não faz nada. Se a IA não responde em três tentativas, chega só o assunto. Ficam guardados por 30 dias quem mandou, o assunto, o dia e o resumo; o texto, nunca. Com a IA desligada, aparecem só o assunto, quem mandou e o dia.

### Compromissos por e-mail

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/compromissos-email.webp" width="260" alt="Os Compromissos por e-mail"></p>

Na **Conta do Google**, no quadro dos e-mails (desligada de início): lê os e-mails da companhia aérea, da clínica ou da loja de ingressos, de quem você escrever. O celular pergunta «Pôr na agenda?», com o dia, a hora e o local.

- **Sim** cria no CronologIA; **Não** dispensa. O botão vale uma vez, por até 7 dias e nunca depois da hora. A pergunta fica também na conversa **Compromissos por e-mail**.
- O dia, a hora e o local só valem se estão escritos no e-mail. Sem o dia, nada é perguntado; sem a hora, fica no dia todo. Se há outro dia, como o da volta, a pergunta avisa.
- O local vai junto com o **Local e observações** ligado no CronologIA, em **Mais › Configurações › Opções › Adicionar**.
- Precisa da IA e do CronologIA ligados. O **Conferir a cada** e o **Quem recebe** são os do quadro.

### Encomendas por e-mail

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/encomendas.webp" width="260" alt="As Encomendas"></p>

Na **Conta do Google**, no quadro dos e-mails (desligada de início): lê os e-mails das lojas e das transportadoras que você escolher.

- **Procurar lojas no meu e-mail** olha só o cabeçalho dos e-mails mais novos; **Procurar mais** vai aos de antes. A loja escolhida é lida desde 15 dias antes.
- **Avisar o que chega hoje**: às 08:00 de início, ou **Não avisar**.
- **Mais › Encomendas** mostra **Chega hoje**, **Atrasadas**, **A caminho** e **Chegaram**. A lista é de todos: para um presente, toque no X. **Chegou** oferece guardar no InventarIA. Quando a loja diz que entregou, vai sozinha depois de 3 dias.
- **Com e sem a IA**: o CorrerIA reconhece as frases que as lojas usam, como «saiu para entrega». Elas vêm da tabela **Frases dos e-mails de encomenda** e mudam sem atualizar o módulo. Com a IA ligada, ela diz também o que é o produto e lê os e-mails em que nenhuma frase conhecida aparece, até 10 por dia. Sem a IA, a encomenda aparece sem o nome.
- Se os últimos 5 e-mails de uma loja não falaram de encomenda e a IA está desligada, o cartão avisa. Acompanhe pelo código de rastreio.
- Pelas IAs: «o que chega hoje?». Cada encomenda fica 30 dias depois de chegar.
- Para ver por onde a encomenda anda, com ou sem os e-mails, use o [Rastreio de encomendas](#rastreio-de-encomendas).

### A nota de um item, para o InventarIA

A chave fica no InventarIA. O CorrerIA só procura quando a pessoa toca em **Procurar no e-mail**, e só para quem está em **Quem recebe**. Vão os e-mails que o Gmail conferiu; do escolhido, o texto sem links e os arquivos em PDF e XML.

## <img src="../../../apps/correria/docs/icons/notebook.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Gemini Notebook

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/notebook.webp" width="260" alt="O Gemini Notebook"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/notebook-ligado.webp" width="260" alt="O Gemini Notebook conectado"></p>

Em **Configurações › Integrações › Gemini Notebook** (desligado de início), o CorrerIA manda para um notebook seu do [Gemini Notebook](https://notebook.google.com). A API do Google só deixa **mandar**: cada envio é uma fonte nova, e nada se troca nem se apaga por ela. O que vai fica nos servidores do Google.

Precisa de uma conta pessoal do Google; as de empresa ou escola não usam essa API.

1. Abra o [notebook.google.com](https://notebook.google.com) uma vez com a conta.
2. Faça os passos 2, 3, 5 e 6 da **Conta do Google**, no cartão do Gemini Notebook, e ative a [API do Gemini Notebook](https://console.cloud.google.com/flows/enableapi?apiid=notebook.googleapis.com) no mesmo projeto.
3. Escolha o notebook ou toque em **Criar notebook**.

**O que vai**, cada um com a sua chave:

- **Resumo do mês**: no dia 1, às 6 h, uma fonte com o mês que passou. Quantas fontes cabem depende do seu plano no Google.
- **Guardar pela Conversa**: «guarda isso no notebook». Com o **Usar IA** desligado, a chave chama **Guardar por uma IA conectada**, e só aparece com o conector MCP ligado.
- **O que os módulos mandam**: um bloco do MemorIA ou um anexo, em até um minuto.

O mesmo texto com o mesmo título nunca vai duas vezes. Com o notebook cheio, o cartão diz para apagar fontes ou **Criar notebook novo**, e o que falta espera. Nunca vão o IMEI, o número de série nem um telefone. O login fica fora do backup.

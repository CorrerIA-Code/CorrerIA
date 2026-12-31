## <img src="../../../apps/correria/docs/icons/mic.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Perguntar por voz

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/voz.webp" width="260" alt="Perguntar por voz"></p>

Em **Mais › Configurações › Integrações › Perguntar por voz** (desligado de início), a voz do Home Assistant responde com os dados dos módulos: «o que falta comprar?». Vale para a caixa de voz e para o Assist do celular. Só quem administra vê o cartão. Precisa do Home Assistant 2026.12 ou mais novo e de uma IA que responda por voz nele.

1. Ligue **Perguntar aos módulos por voz**.
2. No Home Assistant, em **Configurações > Dispositivos e serviços**, confirme o **CorrerIA**.
3. Na mesma tela, abra a IA que responde por voz e, no **Agente de conversação**, toque na engrenagem.
4. Em **Ferramentas de IA**, marque o **CorrerIA** e salve. O Gemini não aceita as ferramentas com a pesquisa do Google ligada: desligue antes.

- **O que pode por voz**: de início, **Só ver**. Em **Ver e mudar**, ela também põe na lista, cria tarefas e compromissos, marca como feito e acrescenta numa folha. O que apaga, as opções, as medidas e os documentos nunca vão pela voz.
- **De quais módulos**: a caixa responde também a uma visita. Por isso o GerencIA começa de fora. Com a **Visita em casa** ligada, ele sai até a meia-noite.
- **Leu nos últimos 7 dias** e **Mudou por voz** mostram o que foi usado. Desligar e ligar de novo pede outra confirmação lá.

## <img src="../../../apps/correria/docs/icons/speaker.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Caixas de som

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/caixas.webp" width="260" alt="As Caixas de som"></p>

Em **Mais › Configurações › Integrações › Caixas de som › Falar nas caixas da casa** (desligado de início), a caixa do cômodo fala o recado. Precisa do Home Assistant.

- **Onde falar**: as caixas de som que há no Home Assistant. Os **Echo** vêm da integração [Alexa Devices](https://www.home-assistant.io/integrations/alexa_devices/). As de outras marcas precisam também de uma de [texto para fala](https://www.home-assistant.io/integrations/tts/) em português.
- **Outras que tocam som**: o que toca um arquivo, mas não diz que é uma caixa, e o grupo da Alexa, que fala em todas as caixas dele. Escolha uma e toque em **Testar**. A TV não entra.
- **Como a Alexa avisa**: só a voz, ou o sininho antes, com as comunicações ligadas no aparelho.
- **O que falar**: **Remédio atrasado** (o nome do remédio nunca é dito; uma dose atrasada há mais de 2 horas já não é falada), **Ronda concluída** e **Ronda atrasada**, uma vez por dia.
- **Horário de silêncio**: das 22:00 às 07:00 de início. **Testar na caixa** fala na hora.

## <img src="../../../apps/correria/docs/icons/speaker.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Alexa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/alexa.webp" width="260" alt="A Alexa"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/alexa-ajustes.webp" width="260" alt="O cartão Alexa"></p>

As Alexas falam os seus recados e guardam as mesmas listas dos módulos, com o Home Assistant ou sem ele. Quem administra liga em **Configurações › Integrações › Alexa**:

1. Num computador, toque em **Entrar na Amazon** e entre na sua conta.
2. No fim, a página não abre: é assim mesmo. Copie o endereço dela, cole no CorrerIA e toque em **Ligar**. O endereço vale por 5 minutos.

A senha fica só no site da Amazon. **Sair da conta** tira a autorização e o CorrerIA dos aparelhos da sua conta.

- **Recado**: em **Mais › Alexa**, escolha as Alexas, escreva e toque em **Enviar**. **Sininho antes** precisa das **Comunicações** ligadas no aplicativo da Alexa. **Gravar** manda a sua voz, até o tempo que a Alexa toca; precisa do conector MCP ligado, porque a Amazon busca a gravação na internet. A gravação sai depois de 10 minutos.
- **Listas**: **Igualar a lista de compras**, com a do EconomIA, e **Igualar a lista de tarefas com** uma do ResolvIA. O que muda no módulo vai em 1 minuto; o que muda na Alexa chega em até 5. O item já comprado ou feito que sai de um lado fica no outro.
- **Alarmes**: **Novo alarme** pede a Alexa, a hora e os dias. Os lembretes e os timers se mudam na própria Alexa.
- **Na Conversa**: «avisa na cozinha que cheguei» sai na hora; «me acorda às 7h na Alexa do quarto» espera o **Sim**.

Este não é um caminho oficial da Amazon. Se ela mudar alguma coisa, a Alexa pode parar de responder aqui. Quando é só a versão do aplicativo da Amazon, o conserto chega sozinho: em **Mais › Configurações › Dados › Tabelas**, toque em **Atualizar agora**. No resto, só com uma versão nova do CorrerIA.

## <img src="../../../apps/correria/docs/icons/smartphone.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Mandar do celular

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/do-celular.webp" width="260" alt="Mandar do celular"></p>

Em **Mais › Configurações › Integrações › Mandar do celular** (desligado de início), o que você acha no celular vai para o módulo certo: o produto para a lista de compras, a receita para o MemorIA, o filme para o Quero ver. Não usa a IA.

1. No celular, na página ou no app onde você está, toque em **Compartilhar**.
2. Escolha **Home Assistant**. Sem o Home Assistant, com o aplicativo do Android, escolha **CorrerIA**.
3. No aviso **Onde guardar?**, toque no lugar. No iPhone, segure o aviso para ver os botões.

- **MemorIA** cria uma folha no bloco escolhido no cartão (**Do celular**, de início). Com a **Receita da internet** ligada lá, uma receita vira a folha pronta.
- **Para mudar o nome**, ou criar um compromisso ou uma tarefa, toque no próprio aviso. O **Desfazer** vale por um dia.
- **Mais › Do celular** mostra o que falta guardar. Cada pessoa vê só o seu. O que ninguém guardou sai depois de um tempo, que você escolhe em **Mais opções**, no mesmo cartão.
- Vão o link e o texto. Para uma foto ou um PDF, use o clipe da Conversa, o WhatsApp ou o Telegram.
- O login precisa ser de uma **Pessoa** do Home Assistant. No site sem ele, basta entrar no aplicativo.

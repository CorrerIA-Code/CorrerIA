## <img src="../../../apps/cronologia/docs/icons/car.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O carro pelos quilômetros

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/carro.webp" width="260" alt="Um carro novo"></p>

A troca de óleo, os pneus e a revisão vencem pelo tempo ou pelos quilômetros, o que vier primeiro. Começa desligado.

1. Ligue **Carro pelos quilômetros** em **Mais › Configurações › Opções › Família**.
2. Em **Mais › Família › Carros**, toque em **Novo carro**: o nome, os quilômetros do painel e quanto ele anda por mês.
3. Crie a manutenção (**Adicionar › Manutenção**). Em **Quilômetros**, escolha de quantos em quantos e o carro.

- **Anotar os quilômetros**: toque no carro, escreva o número do painel e o dia. Com 14 dias ou mais entre duas leituras, o CronologIA passa a usar o que o carro anda de verdade. O número não pode ser menor que o de um dia antes.
- O dia da manutenção muda sozinho no calendário quando o carro anda mais ou menos. Se você escolher outro dia, ele fica até o **Feito**.
- **Feito** pergunta os quilômetros do painel. Com **Não sei**, vale a conta do CronologIA.
- A ficha e a janela do carro dizem de quando é a última leitura. Os quilômetros de hoje são uma conta: confira no painel.
- Depois de 30 dias sem leitura, o **Agora** pergunta quantos quilômetros o carro tem. Na Tela cheia, não.
- **Ligado ao Home Assistant**: se o carro tem lá um sensor do total de quilômetros (o hodômetro), escolha-o no cadastro. O CronologIA lê o painel sozinho.
- Pelo CorrerIA: «abasteci, o carro está com 45.230».
- **Vendeu o carro?** Apague-o em **Carros** ou peça pelo CorrerIA. Quem apagou sem querer pode pedir na conversa, em até 30 dias, que ele volte com as leituras.
- O InventarIA mostra os quilômetros e as manutenções na ficha do carro, quando o nome é o mesmo nos dois módulos.

A ideia de contar os dois veio do [LubeLogger](https://docs.lubelogger.com/Records/Reminders).

## <img src="../../../apps/cronologia/docs/icons/house.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O dia da diarista

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/diarista.webp" width="260" alt="O Dia da diarista"></p>

Na véspera e no dia em que a diarista vem, um cartão no **Agora** traz a mensagem pronta. Começa desligado.

1. Ligue **Mais › Configurações › Opções › Dia da diarista › Preparar a mensagem**.
2. Ponha a visita na agenda, com «Diarista» no título. Se na sua agenda ela tem outro nome, escreva em **Nome na agenda**.
3. Escreva o **WhatsApp da diarista**, com o DDD; o de outro país, com o + e o código dele. Sem o número, o WhatsApp pergunta para quem mandar.

O cartão diz por onde começar (os cômodos com rotina atrasada ou manutenção vencida) e o que falta comprar.

- **Mandar no WhatsApp** abre a conversa com o texto escrito. O CronologIA não manda nada sozinho.
- **Avisar na véspera** manda um aviso, com o mesmo botão, para o celular de quem tem o compromisso na agenda. Escolha a hora em **Horário**.
- **Pôr o pagamento no GerencIA** cria a conta com o **Valor do dia**, no dia da visita. Precisa da integração com o GerencIA.
- **O que falta comprar** vem do EconomIA. Ligue lá os **Remédios e limpeza do CronologIA**, nas Opções, em Reposição.

**Guia do eSocial**: quem trabalha na mesma casa mais dias por semana do que a lei deixa para uma diarista é empregado doméstico. A guia do mês vence no mês seguinte, no dia que o cartão mostra. Quantos dias a lei deixa, o dia da guia e o que acontece quando ele não é útil vêm da tabela **Guia do eSocial**, que o CronologIA busca todo dia: veja o dia dela em **Mais › Configurações › Dados › Tabelas**, com o **Atualizar agora**. Paga em outro dia? Escreva em **Vencimento da guia do eSocial**. O CronologIA conta os dias na agenda. Quando passam do que a lei deixa, em pelo menos 2 semanas do mês, o cartão mostra a guia 7 dias antes de vencer. **Já paguei** tira o aviso.

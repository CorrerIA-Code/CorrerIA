## <img src="../../../apps/cronologia/docs/icons/layers.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Modelos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/modelos.webp" width="260" alt="Uma rotina nova"></p>

Em **Adicionar**, escolha o modelo no alto, e o formulário muda:

| Modelo | O que pede | No Agora |
|---|---|---|
| **Remédio** | remédio, dose, quem toma, horários (1x, 2x, 3x, de 8 em 8 h ou à mão), quando se repete, por quanto tempo, quantos há em casa | **Remédios de hoje**, com **Tomei** |
| **Conta** | conta, valor, vencimento, se repete todo mês, todo ano ou de tempos em tempos | **Contas a pagar**, com **Paguei** |
| **Rotina** | rotina, quem faz (uma pessoa ou **Revezar**), horário (qualquer hora, manhã, tarde, noite ou num horário), quando se repete (ou **depois de feita**) | **Rotina da casa**, com o círculo de feito |
| **Manutenção** | o que fazer, a cada quanto tempo, quando foi feito pela última vez, quantos dias antes mostrar | **Manutenção da casa**, com o anel do prazo e **Feito** |

- **Repete**, no remédio e na rotina: **todo dia**, **dia sim, dia não**, **dias da semana**, **a cada N** dias, semanas, meses ou anos, todo mês (rotina) ou **só uma vez**. Por quanto tempo: uso contínuo, **por N dias** ou até uma data.
- Cada horário vira um compromisso que se repete no calendário escolhido. Prefira um calendário local, que aceita editar.
- A rotina que não foi feita no dia fica no Agora também no dia seguinte («ficou de ontem»). A de **só uma vez** continua lá, em vermelho, até você marcar, pular ou apagar, por até 62 dias (num calendário CalDAV, só até o dia seguinte).
- No calendário, os modelos aparecem com o ícone deles e, quando feitos, com o círculo verde.

O modelo fica escrito na descrição do compromisso. Por isso ele aparece no Google e no Outlook, e qualquer aparelho com o CronologIA reconhece. Dá para criar um à mão, com `#remédio`, `#conta`, `#rotina` ou `#manutenção` na primeira linha:

```
#remédio
Dose: 1 comprimido
Quem toma: Ana
Tomar em jejum
```

**Quem toma** pode ser uma pessoa do Home Assistant, outro nome ou um pet.

### Mais › Rotinas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/casa.png" width="260" alt="As rotinas"></p>

Tudo o que está cadastrado: rotinas, remédios, manutenções e contas. O **+** cria uma rotina (o **Tipo** troca), e o lápis de cada linha abre o **Editar**.

- **Agrupar por**: **Tipo**, **Quem faz**, **Cômodo** (com os cômodos ligados) ou **Repete** (Todo dia, Até uma semana, Até um mês, Mais de um mês, Uma vez). O aparelho lembra.
- **Selecionar**, ou segurar o dedo numa linha, marca vários do mesmo tipo, ou **Todos**. **Alterar** muda, deste dia em diante, quem faz (ou quem toma), os pontos e os cômodos; cada um começa em **Manter**. **Apagar** tira da agenda deste dia em diante, depois de confirmar. O que já passou fica no calendário. O **X** ou o Voltar saem da seleção.

### Período da rotina

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/periodo.webp" width="260" alt="O período"></p>

Uma rotina sem horário pode ter um período: **Manhã**, **Tarde** ou **Noite**. As listas de hoje seguem o dia: primeiro o período de agora, depois o que ficou de um que já passou, as de qualquer hora e, por fim, os que vão chegar. Uma rotina num horário entra no período dele.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/partes-do-dia.webp" width="260" alt="As partes do dia"></p>

A hora em que cada parte começa fica em **Configurações › Opções › Partes do dia**, para a casa que acorda ou janta em outro horário. A noite vai até a manhã seguinte. A Tela cheia e os botões **Manhã**, **Tarde** e **Noite** seguem a mesma escolha.

### Rotina que volta depois de feita

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/depois-de-feita.webp" width="260" alt="Depois de feita"></p>

O **Depois de feita**, em **Repete**, serve para o que conta a partir da última vez: «limpar o aquário 3 dias depois de limpo». Escolha em quantos dias volta e a **Primeira vez**.

- Na agenda fica só a próxima vez. Se não for feita, ela continua no Agora nos dias seguintes, no alto e em vermelho («atrasada há 2 dias»).
- **Feito** leva a próxima vez para hoje mais os dias, guarda o dia em «Feito em» e dá os pontos. Ela fica marcada como feita na lista de hoje («feito por Beto · volta terça»). **Desmarcar** (ou **Desfazer**) volta tudo.
- Já feita hoje, por outra pessoa ou em outro aparelho: o aviso diz quem fez, sem repetir os pontos.
- Duas pessoas podem ter a mesma rotina, com o mesmo nome: cada uma tem o seu **Feito**.
- Funciona em qualquer calendário que cria e apaga compromissos. No Google, o CronologIA cria o compromisso na próxima data e apaga o antigo. Se uma cópia ficar lá, ele a esconde ou tira (veja **Limpeza do Google**, em **Dados**).
- Ao editar, dá para mudar os dias e a próxima vez. Uma rotina que se repete por calendário não vira «Depois de feita» pela edição: crie uma nova.
- Com **Levar para o ResolvIA** ligado, ela vai para a lista com a próxima data. Concluir lá vale como Feito aqui.

No compromisso ficam `Volta: 2 dias depois de feita` e `Feito em: 25/10/2026`.

### Revezar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/revezar.webp" width="260" alt="Revezar"></p>

Para a rotina que é cada vez de uma pessoa, como lavar a louça: em **Quem faz**, toque em **Revezar** e depois nas pessoas, na ordem da vez. São duas ou mais, numa rotina que se repete.

- A vez passa quando a rotina fica **feita**, faça quem fizer. Os pontos são de quem fez.
- O **Pular**, o **Amanhã**, o **Feito em parte** e o dia em que ninguém fez não passam a vez. O **Desfazer** devolve.
- O Agora, a Tela cheia, a ficha, **Mais › Rotinas** e o Relatório dizem de quem é: «vez de Beto». No Calendário, os dias que vêm já dizem de quem vai ser cada um.
- Quem é removido sai da ordem, e a vez vai para quem vinha depois.

### Pular uma rotina

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/pular.webp" width="260" alt="A janela da rotina"></p>

Toque na rotina e escolha **Pular**, ao lado do Feito. Ela sai da lista sem pontos e sem contar como feita. A que se repete pelo calendário fica como **pulada**; a que volta depois de feita vai para a próxima data, contando de quando vencia, nunca antes de hoje. A **manutenção** também tem **Pular**, na tela dela: vai para a próxima vez, sem entrar no «Feito em». Dá para desfazer pelo aviso ou pela tela.

### Deixar para amanhã

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/amanha.webp" width="260" alt="O Pular, o Hoje e o Amanhã de uma manutenção atrasada"></p>

**Amanhã**, ao lado do **Pular**, deixa só esta vez para amanhã, no mesmo horário, sem pontos e sem entrar no «Feito em». A rotina que se repete pelo calendário não tem o **Amanhã**: a próxima já está na agenda, então é **Pular**. Numa atrasada aparece também o **Hoje**, que traz essa vez para hoje. Dá para desfazer pelo aviso.

### Feito em parte

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/rotinas-hoje.webp" width="260" alt="As rotinas de hoje"></p>

A faixa **25% · 50% · 75% · Tudo** fica acima das rotinas e começa em **Tudo**. Para uma rotina feita só em parte, escolha a porcentagem e toque em quem fez. O CronologIA pergunta o que fazer com o resto:

- **Concluir com 50%**: a rotina fica feita hoje, só com aquela parte dos pontos (50% de +20 = +10).
- **O resto amanhã**: quem fez ganha aquela parte, e a rotina aparece amanhã com «falta 50%» e os pontos que faltam, para quem terminar. As partes somam; escolher mais do que falta termina a rotina.

O que mais saber:

- A que volta depois de feita só recomeça a contar quando termina. A de dia fixo fica como «ficou de ontem» por até uma semana.
- **Pular** encerra assim mesmo, com os pontos da parte feita. Cada parte se desfaz pelo aviso, no círculo ou na janela.
- Um calendário que não deixa mudar compromissos não aceita a parte da rotina que volta depois de feita.
- Uma parte que ninguém terminou em 30 dias é esquecida.

### Pular feriados

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/feriados.webp" width="260" alt="O cartão Feriados"></p>

A chave **Mais › Configurações › Opções › Feriados** vem ligada. Os feriados nacionais aparecem no **Agora** (o de hoje ou o próximo, em até 7 dias) e no **Calendário**, sem ir para os calendários do Home Assistant.

Na janela da rotina, em **Opções**, a chave **Pular feriados** faz o feriado não contar: nesse dia a rotina não aparece para fazer nem fica atrasada depois. Feita mesmo assim, aparece como feita e ganha os pontos.

Os feriados vêm da internet (a BrasilAPI) uma vez por ano. Sem internet, o CronologIA calcula as datas, também o Carnaval, a Sexta-feira Santa e o Corpus Christi, com a tabela de **Mais › Configurações › Dados › Tabelas**, que se atualiza sozinha todo dia. Com a chave **Feriados** desligada, o CronologIA não busca nada, os feriados somem, e o **Pular feriados** some da rotina; o que estava marcado volta quando você ligar de novo.

### Etiqueta de encostar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/etiqueta.webp" width="260" alt="As opções da rotina"></p>

Uma etiqueta NFC no pote do remédio ou na porta da área de serviço marca **Feito** com um toque do celular. Serve qualquer etiqueta NFC em branco, como a NTAG213.

Sem o Home Assistant, com o aplicativo CorrerIA do Android:

1. Na janela da rotina ou do remédio, abra **Opções** e toque em **Ler agora**.
2. Encoste o celular na etiqueta e segure um instante. A etiqueta em branco já sai gravada. No **Editar**, ela já fica valendo; no **Adicionar**, vale ao salvar.
3. Daí em diante, encoste o celular desbloqueado na etiqueta. O aplicativo pode estar fechado: ele marca e mostra o que foi feito.

- **Etiqueta com outra coisa gravada**: o CronologIA pergunta antes. O **Gravar por cima** apaga o que está nela.
- **NFC desligado no celular**: o **Ligar o NFC** leva ao ajuste do Android. Na volta, é só encostar.
- **Sem internet na hora**: o toque fica guardado e vai sozinho quando a internet voltar, com a hora em que você encostou. Vale também depois de semanas sem internet, e a resposta chega num aviso.
- **O que fica na etiqueta**: só um código sorteado. Quem achar a etiqueta não descobre nada da casa, e o toque só vale no celular de quem entrou no site.
- Num navegador, a opção diz que precisa do aplicativo. A etiqueta já ligada aparece, com o **Tirar**.

No Home Assistant, com o aplicativo dele:

1. Grave a etiqueta no app Home Assistant, em **Configurações > Tags**. É preciso uma vez só por etiqueta.
2. Na janela da rotina ou do remédio, abra **Opções**, toque em **Ler agora** e encoste o celular na etiqueta.
3. Na primeira vez, o celular pergunta se pode abrir a etiqueta. No iPhone, só do XS em diante a leitura funciona sem abrir nada.

Nos dois jeitos:

- **Quem encosta é quem fez**: a rotina, a dose e os pontos vão para a pessoa do celular, e ela vê o que foi marcado.
- **Remédio**: marca a dose mais perto daquela hora, a partir de 1 hora antes. Encostar de novo não marca outra dose.
- **Rotina**: marca a de hoje ou a atrasada. Se não é dia dela, a resposta diz quando é a próxima.
- Cada etiqueta é de um item: lida em outro, ela passa para ele. O **Tirar** desliga.
- A etiqueta que abria um cômodo no InventarIA, lida aqui pelo aplicativo CorrerIA, passa a ser só da rotina ou do remédio.

### O aparelho marca a rotina

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/aparelho.webp" width="260" alt="A janela Aparelho"></p>

O robô passou o aspirador, e a rotina já aparece feita. A lavadora parou, e o celular lembra de estender a roupa. Na janela da rotina, em **Opções**, toque em **Escolher** no campo **Aparelho**:

- **Marcar sozinha**: a rotina de hoje, ou a que ficou de ontem, aparece feita, com o nome do aparelho. Os pontos não vão para ninguém.
- **Lembrar depois**: a rotina só aparece no dia em que o aparelho termina, com um aviso no celular de quem faz (sem ninguém, no de todos). O **Feito** do aviso marca em nome de quem tocou. O dia em que o aparelho não trabalhou não conta como atrasado. Para uma lavadora sem dia certo, deixe a rotina em **Todo dia**.
- **Quando**: a lista traz os aparelhos do Home Assistant que dizem quando terminam (robôs, cortadores de grama, lavadoras e tomadas que medem a energia), quando abrem (portas, portões e fechaduras) e quando desligam (interruptores, luzes, ventiladores, ar-condicionado e TV).

#### A máquina que não aparece na lista

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/outro-aparelho.webp" width="260" alt="O estado que quer dizer que terminou"></p>

Toque em **Outro aparelho**: a lista passa a ser a dos sensores que dizem o estado com uma palavra que o CronologIA não conhece. Escolha a sua e, em **Terminou quando o estado é**, toque na palavra que quer dizer que acabou. São as que o aparelho já teve; se não houver nenhuma, use o aparelho uma vez e volte.

A mesma escolha aparece para a máquina que o CronologIA já conhece: em **Automático**, ele decide; a palavra que você marcar vale mais. As palavras conhecidas vêm da tabela **Estados dos aparelhos**, em **Mais › Configurações › Dados › Tabelas**.

Na tomada que mede, o campo **Ligado a partir de** diz com quantos watts o aparelho está trabalhando, e mostra quanto ele gasta agora. Ele terminou depois de 5 minutos abaixo disso. Se a rotina nunca aparece feita, o aparelho gasta parado: ponha um número maior que o de agora. Menos de 3 minutos trabalhando é só um teste. No **Editar**, a escolha vale na hora; no **Adicionar**, ao salvar. A lixeira tira o aparelho.

### Mais puladas e Esquecidas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/esquecidas.webp" width="260" alt="As Esquecidas"></p>

Dois cartões no fim de **Mais › Rotinas**, quando há alguma:

- **Mais puladas**: as rotinas puladas em 80% ou mais das vezes nos últimos 90 dias, e pelo menos 2 vezes. Só o **Pular** conta; o **Amanhã** não.
- **Esquecidas**: as paradas há pelo menos o dobro da frequência, como uma de 30 dias sem ser feita há 60. A que nunca foi feita conta desde que foi criada.

Os feriados pulados e os dias de férias não contam. Em cada linha, **Fazer hoje** traz a próxima para hoje, e **Mudar a repetição** abre o Editar.

### Manutenção da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/manutencao.webp" width="260" alt="Uma manutenção nova"></p>

Para o que se faz de tempos em tempos e conta **a partir da última vez**: trocar o filtro de água a cada 6 meses, limpar o ar-condicionado a cada 3. No calendário fica só a próxima data. **Feito** leva para hoje mais o intervalo e guarda o dia no histórico do compromisso; **Desfazer** volta.

O item aparece no Agora alguns dias antes de vencer (você escolhe quantos) e fica vermelho quando vence. **Todas as manutenções** mostra a lista inteira, com o anel de cada prazo.

### Cômodos e equipamentos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/comodos.webp" width="260" alt="O Cômodo e o Equipamento de uma manutenção"></p>

Com os cômodos e os equipamentos do InventarIA ligados no ResolvIA, a rotina, a manutenção e a tarefa podem dizer onde é.

- Dá para marcar vários cômodos; **Todos** marca tudo. A etiqueta fica na cor do cômodo; com mais de um, **Vários cômodos** ou **Todos os cômodos**. Abra o item para ver quais são.
- A manutenção e a tarefa podem ter um ou vários equipamentos (**Outro equipamento**). Aí o cômodo é o deles. A lista mostra os 10 primeiros, e o **Ver mais** traz o resto.
- Com a área **Bens** do InventarIA (casa, terreno, carro), a janela pergunta primeiro: **Nenhum**, o de início; **Casa**, com os cômodos e os equipamentos; ou **Bens**, com os bens, sem cômodo. O Bens não aparece como um cômodo nem no **Todos**.

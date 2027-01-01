## <img src="../../../apps/cronologia/docs/icons/users.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Família

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/familia.webp" width="260" alt="A Família"></p>

**Mais › Família** traz as **Pessoas e pets**. O **+** abre a **Nova pessoa ou pet**, e um toque na linha abre a janela da pessoa:

- **Tipo** e **Perfil**: mulher, homem, criança, cachorro, gato ou outro pet.
- **Nascimento**: pode ficar em **Sem data**. Com a data, a IA explica os remédios pela idade da pessoa ou do pet, e as **Vacinas** mostram as doses de cada idade. Na **Conversa**, a IA só vê a data e a idade quando você pergunta das pessoas, dos remédios ou das vacinas.
- **Calendário**: um compromisso dela vai para ele, no **De quem** do Adicionar e pelo CorrerIA («jantar às 21h10 para a Ana»). Sem escolha, vale o calendário com o nome da pessoa, como «Pessoal (Ana)».
- **Avisos no celular**: quem não tem celular avisa **Quem cuida** ou uma pessoa.
- **Cor**: aparece no avatar, nos botões de pessoa e no placar. Sem escolha, vale a cor do calendário da pessoa ou a próxima cor livre. O ResolvIA e o MemorIA usam as mesmas cores.
- **Alergias**: o que a pessoa não pode comer: leite, lactose, glúten, ovo, amendoim, castanhas, soja, peixe, frutos do mar, gergelim ou o que você escrever em **Outra**, separado por vírgula. O EconomIA avisa na lista de compras. Um pet não tem esse campo. As alergias não vão para a internet; a IA da Conversa só as vê quando você pergunta das pessoas.

**Apagar** só aparece para quem foi adicionado aqui. No mesmo lugar ficam os **Dias fora** e, com as opções ligadas, as vacinas, as medidas, os documentos e os carros.

### Modo férias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/ferias.webp" width="260" alt="Os Dias fora"></p>

Em **Mais › Família**, no cartão **Dias fora**, ligue **Ninguém em casa** e escolha de quando até quando. A chave **De férias** só troca o nome que aparece no Agora. Nesses dias:

- As **rotinas**, as **tarefas do ResolvIA**, a **manutenção da casa** e os **deméritos** ficam pausados: saem do Agora, das listas do dia e do calendário. Em **Rotinas**, ficam em **Pausadas (n)**. Os **Pontos avulsos** somem até as férias acabarem.
- Os **remédios** continuam, com os avisos no celular.
- O Agora mostra o cartão das férias: até quando, em que dia estão, o que fica pausado e **Encerrar férias**.
- Na volta, nada aparece como atrasado por causa dos dias fora.

**No Google** e em outros calendários de fora, que avisam sozinhos, as férias mudam os compromissos de verdade. Cada rotina ou manutenção que se repete termina no dia antes e recomeça no primeiro dia dela depois da volta; o que vence nas férias vai para o dia da volta. Ao encerrar, cancelar ou mudar as datas, o CronologIA traz de volta os dias que deixaram de ser de férias. Fica de fora a rotina que se repete um número de vezes («10 vezes»), e o calendário local do Home Assistant não muda. A série nova é outro compromisso: uma mudança feita à mão num dia só da antiga não passa para ela. Nada sai antes de o novo aparecer no calendário: por alguns minutos, os dois podem estar lá. Se o calendário não deixar tirar o de antes, o Agora diz «ficou em dois dias» e qual apagar, e o CronologIA continua tentando. O CronologIA só apaga do calendário o que ele mesmo criou ou mudou de dia. Quando não tem certeza de qual é o dele, ele não mexe em nenhum, e o Agora diz o que ficou e em que dia.

### Voos nas férias

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/cronologia/docs/voos.webp" width="260" alt="O cartão Voos"></p>

No cartão **Dias fora**, cadastre os códigos dos voos (por exemplo, `LA3021` ou `G31234`), com a data e, se quiser, uma observação. Precisa de uma chave grátis da **AirLabs**, em **Mais › Configurações › Integrações › Voos (AirLabs)**. O cartão mostra quantas consultas o seu plano dá por mês e quantas faltam, pelo que a AirLabs diz. Só quem administra põe, troca ou apaga a chave, que fica só no Home Assistant.

Da véspera ao dia seguinte, o cartão das férias no **Agora** mostra a situação, o horário, o atraso, o terminal e o portão. O celular avisa num atraso de 10 minutos ou mais, na mudança de portão e no cancelamento. Dá também para perguntar pelo CorrerIA.

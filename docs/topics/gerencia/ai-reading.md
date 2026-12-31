## <img src="../../../apps/gerencia/docs/icons/scan-text.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Ler com IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/ler-com-ia.webp" width="260" alt="Ler com IA"></p>

Depois que a IA lê o que você mandou (veja **Trazer de mensagem ou foto**), você confere:

- Desmarque o que não quiser. **Marcar todos** deixa de fora o que parece já lançado e os pagamentos da fatura.
- Em cada linha, troque a categoria e a conta. **Lançar todos em** muda todas. Se o banco não está cadastrado, o **+** com o nome dele cadastra ali mesmo.
- **Fixo**: liga a linha a uma despesa fixa que já existe ou cria um **Novo fixo**. **Não é fixo** desfaz.
- **Situação** começa em **Automática**: o que é conta a pagar ou a receber fica pendente; o resto segue a data. Dá para trocar para **Tudo pago** ou **Tudo pendente**.
- Numa fatura com parcelas, o GerencIA lança também as próximas. Para lançar só a deste mês, desligue em **Opções**.
- Os investimentos que já existem têm o valor atualizado. Do **Novo investimento**, a IA só procura investimentos: «1.500 banco lua» é o saldo dele.

Uma fatura muito grande pode passar do limite da resposta da IA. O GerencIA tenta uma resposta curta; se ainda passar, aumente o máximo de tokens na tarefa de IA do Home Assistant, na engrenagem, com as configurações recomendadas desligadas.

### Trazer o extrato

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/extrato.webp" width="260" alt="Trazer o extrato"></p>

Quase todo banco deixa baixar o extrato e a fatura num arquivo **OFX** ou **CSV**. O GerencIA lê esse arquivo sem IA e não guarda.

1. Toque em **Adicionar › Trazer o extrato** e escolha o arquivo.
2. Confira a conta, a categoria e o que fica marcado.
3. Toque em **Adicionar**. Para o arquivo de outro banco, use **Adicionar e abrir outro**.

- O que já está no GerencIA vem desmarcado, como **já lançado**: dá para trazer o mesmo período de novo.
- Uma conta pendente aqui aparece com **Estava a pagar** (ou **Estava a receber**): ao adicionar, ela fica paga no dia e no valor do banco. Se forem duas coisas diferentes, escolha **Lançar separado**.
- O pagamento da fatura vem desmarcado, em **Pagamentos desconsiderados**.

### Faturas com senha

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/senhas.webp" width="260" alt="Uma senha nova"></p>

Em **Mais › Configurações › Integrações › Senhas dos PDFs**, cadastre as senhas de sempre, até 20, com um nome para lembrar. Cada fatura tenta todas sozinha, e a IA recebe o arquivo já aberto.

- Se nenhuma servir, a janela pede a **Senha do PDF**. **Guardar para as próximas faturas** vem ligado.
- Depois de cadastrada, a senha não aparece mais, só o fim. Elas entram no backup do Home Assistant, mas não nas exportações nem na pasta share.
- O GerencIA abre as proteções comuns de PDF (RC4 e AES de 128 e 256 bits). Se mesmo com a senha certa ele não abrir, mande um print da fatura.

### Faturas por e-mail

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/faturas-email.webp" width="260" alt="As Faturas por e-mail"></p>

O GerencIA lê sozinho as faturas que chegam no seu e-mail. Nada é lançado sem você conferir.

**Pelo Home Assistant**:

1. Adicione lá a integração **IMAP** com o seu e-mail. No Gmail, ligue a verificação em duas etapas, crie uma **senha de app** na Conta Google e escreva o seu e-mail e a senha de app, sem espaços. O servidor e a porta aparecem no cartão **Faturas por e-mail** do GerencIA. Na busca, deixe o que já vem: só os e-mails não lidos.
2. Em **Mais › Configurações › Integrações › Faturas por e-mail**, ligue **Ler as faturas do e-mail**.
3. Em **De quem**, ponha os remetentes: o endereço (`fatura@bancoazul.com.br`) ou só o fim dele. Sem nenhum, valem os e-mails com PDF e uma palavra como fatura, boleto, recibo, cobrança, nota fiscal, assinatura ou mensalidade.

**Sem o Home Assistant**, o GerencIA abre a caixa de entrada sozinho:

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/conta-de-email.webp" width="260" alt="A conta de e-mail, com a senha que o provedor aceita"></p>

1. No mesmo cartão, escreva o seu e-mail. O cartão diz qual senha o seu provedor aceita e tem o link **Criar a senha de app**. No Gmail, ligue antes a verificação em duas etapas.
2. Cole a senha e toque em **Salvar e testar**. Se o GerencIA não conhece o seu provedor, ele pede o servidor IMAP.
3. Para usar outro servidor, toque em **Servidor** e escreva o nome dele. O servidor que você escrever é o usado. Com o campo vazio, volta o do provedor.

- Ele confere a cada 5 minutos, em quantas contas você tiver, e só lê: nada é apagado, movido ou marcado como lido. A senha fica só no GerencIA e não vai no Exportar nem nos backups.
- Alguns provedores, como o Outlook e o Hotmail, não deixam o GerencIA entrar com senha. O cartão avisa quando você escreve o e-mail: encaminhe as faturas para um e-mail de outro provedor.
- O servidor de cada provedor e a senha que ele aceita vêm da tabela **Servidores de e-mail**, em **Mais › Configurações › Dados › Tabelas**. Se um provedor muda, a conta já ligada passa para o servidor novo sozinha.

A fatura lida aparece nos **Avisos** do Agora. **Adicionar** grava o que está marcado, e o que ficou desmarcado continua em **Para conferir**. **Ignorar** encerra. Se o PDF tem senha, toque e digite: ela abre também as outras que esperavam. Se a leitura deu erro, tocar lê de novo.

- **Procurar faturas agora** abre os 30 e-mails mais novos de cada conta. O mesmo e-mail não entra duas vezes.
- **Recebidos** mostra os últimos 5 com PDF; o **Ver mais** traz os outros. No **⋯** de cada um, **Abrir o PDF** e **E-mails deste remetente**: **Normal**, **É um fixo** (lido sempre, e a despesa vai para o fixo do mês) ou **Nunca**. Vale para o endereço ou para **Todo o** domínio. As regras ficam em **Remetentes**.
- **Avisar no celular**, em **Mais › Configurações › Opções › Faturas por e-mail** (vem desligado): quando uma fatura fica pronta para conferir.
- O Home Assistant avisa um e-mail por vez. Se chegarem dois juntos, o mais antigo pode não aparecer: leia pelo **Ler com IA**.
- A fatura para conferir fica, com o PDF, até você lançar ou ignorar. Depois, a cópia do PDF é apagada.
- **Quantas resolvidas guardar**, em **Mais › Configurações › Opções › Faturas por e-mail**: quantas das já lançadas e ignoradas ficam na lista, ou **Sem limite**. Nada disso vai no ZIP do Exportar.

### Compras do cartão pelo aviso do banco

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/compras-cartao.webp" width="260" alt="As Compras do cartão"></p>

O banco avisou no celular, e a compra aparece no **Agora** para conferir. Não usa IA. Vem desligado.

1. Em **Mais › Configurações › Integrações › Compras do cartão**, ligue **Trazer as compras do aviso do banco**.
2. No app do Home Assistant do Android, em **Configurações > Aplicativo complementar > Gerenciar sensores**, ligue **Última notificação** e deixe o app ler os avisos.
3. Na lista de permissão desse sensor, marque só os aplicativos dos bancos (e o de mensagens, se o seu avisa por SMS). Sem a lista, o celular contaria os avisos de todos.
4. Depois do próximo aviso, o celular aparece no cartão como **Sugestão**, com o texto do aviso. Ligue a chave dele.

O sensor certo não apareceu? Escolha em **Outro sensor**, que mostra o nome e o valor de agora de cada um. Quando o celular não diz de quem é, o cartão pergunta em **De quem é**.

**Sem o Home Assistant**, use o aplicativo CorrerIA do Android: em **A sua conta › Este celular › Escolher o que os módulos usam**, ligue **Compras do cartão** e, em **Escolher os bancos**, marque só os dos bancos. Depois do próximo aviso, ligue a chave do celular no cartão.

- As compras se juntam num aviso só, cada uma com a loja, o valor, o dia, a categoria de costume e a conta. **Adicionar** lança as marcadas; **Ignorar** tira todas.
- Entram as compras aprovadas no crédito e no débito. Ficam de fora a negada, o estorno, a fatura, a propaganda e a compra em outra moeda.
- Quando o extrato ou a fatura chega depois, a compra não entra duas vezes. O mesmo cartão em dois celulares conta uma vez, quando o aviso traz o final do cartão.
- Da compra, o GerencIA guarda só a loja, o valor, o dia e o banco. O texto do aviso fica no histórico do sensor, pelo tempo que o seu Home Assistant guarda o histórico.
- As frases de cada banco vêm de uma tabela que se atualiza sozinha, em **Mais › Configurações › Dados › Tabelas**. No iPhone, não funciona.

#### O aviso que o GerencIA não entendeu

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/avisos-banco.webp" width="260" alt="Os avisos do banco que o GerencIA não entendeu"></p>

O banco mudou a frase, e o GerencIA não sabe se é compra. O aviso que parece dinheiro que saiu aparece nos **Avisos** do Agora: «2 avisos do banco que não entendi». Toque para ver o banco, a hora, o valor e a frase de cada um.

- **É uma compra**: abre o lançamento já preenchido. Confira e toque em **Adicionar**. Os próximos avisos iguais desse banco vão sozinhos para **Conferir lançamentos**.
- **Não é**: o aviso some, e os iguais não aparecem mais. O Pix que você manda também pergunta uma vez.
- **Dispensar todos**: tira os avisos da lista sem aprender nada.

O gasto que já foi lançado, ou que já veio pela fatura ou pelo extrato, não aparece. Propaganda, boleto, cancelamento, código de segurança e dinheiro que entrou também não.

Em **Mais › Configurações › Integrações › Compras do cartão**, abra **O que aprendi com os avisos** para ver ou apagar o que foi aprendido.

**Quem vê a frase**: só quem abre o GerencIA. Ela fica guardada até você responder, pelo tempo que você escolher em **Guardar o aviso sem resposta por**, no cartão **Compras do cartão**, sem o número do cartão, da conta e o CPF. A frase não vai para a IA, o Exportar, o backup nem os outros módulos. O que foi aprendido não guarda o valor, a loja nem nomes.

### Bancos pelo Open Finance

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/open-finance.webp" width="260" alt="Os Bancos pelo Open Finance"></p>

O extrato das contas e as compras dos cartões chegam sozinhos ao **Agora**, para conferir. Não usa IA. Vem desligado. Quem lê os bancos é a [Pluggy](https://meu.pluggy.ai), uma empresa de fora, com a sua autorização: **o extrato passa por ela**. O Meu Pluggy, para uso pessoal, hoje é de graça.

1. Abra o [Meu Pluggy](https://meu.pluggy.ai), crie a sua conta e ligue os seus bancos.
2. Lá, em **Acesso à API**, crie o acesso e guarde o **Client ID** e o **Client Secret** (ele só aparece uma vez).
3. Copie também o **itemId** de um banco.
4. Em **Mais › Configurações › Integrações › Bancos pelo Open Finance**, ligue **Trazer o extrato sozinho**, cole os três e toque em **Salvar e testar**.
5. Desligue as contas que não devem vir. Para outro banco, cole o itemId em **Outro banco**.

- Vem do começo do mês em diante, de 6 em 6 horas ou no **Atualizar agora**. Cada banco manda no ritmo dele. A conferência é a de **Trazer o extrato**.
- O que já está pago com o mesmo nome e valor não aparece. A compra que espera em **Compras do cartão** só vem pelo extrato se você a ignorar lá. **Ignorar** tira de vez.
- O **Client Secret** e a autorização de cada banco vencem. O cartão diz até quando cada banco está autorizado, e o Agora avisa antes. Quando a chave para de valer, o Agora diz: crie outra lá e cole aqui.
- As chaves ficam só aqui, fora da exportação. O CPF ou CNPJ de quem pagou ou recebeu não fica guardado. Só quem administra mexe nas chaves e nas contas.

### Atualizar saldos

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/gerencia/docs/saldos.webp" width="260" alt="Atualizar investimentos"></p>

Para uma lista com o valor de agora de cada investimento, como a que um terceiro manda no WhatsApp. Em **Adicionar › Atualizar saldos**, no **Novo investimento** ou na Carteira, diga de quem são e cole a lista ou mande o print. A conferência mostra o **aporte** (ou o resgate) de cada um. Dá para trocar o investimento da linha; o que não tiver correspondente vira um novo. **Atualizar** grava tudo de uma vez.

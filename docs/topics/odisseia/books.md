## <img src="../../../apps/odisseia/docs/icons/book-open.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Os livros

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/livro.webp" width="260" alt="Um livro"></p>

Ligue em **Configurações › Opções › O que controlar › Livros**. Os livros vêm do [Google Books](https://books.google.com) (pelo nome e pelo autor, com os em português na frente) e da [BrasilAPI](https://brasilapi.com.br) (pelo código de barras, nas editoras do Brasil), com a [Open Library](https://openlibrary.org) de reserva. Tudo de graça e sem conta.

No **+**, em **Livros**, escreva o nome, o autor ou o ISBN (o número embaixo do código de barras). Ou toque em **Ler código de barras** e aponte a câmera, ou em **Foto do código** e tire ou escolha uma foto dele.

- A câmera ao vivo só abre num endereço seguro (https). Sem ele, o **+** mostra só a **Foto do código** e a busca pelo número.
- Um livro que nenhuma das fontes tem não aparece: use o **Escrever à mão**. Os livros não têm listas prontas nem coleções.
- Em **Lendo**, marque na ficha a página em que parou: ela mostra «página 120 de 240» e quantas faltam. O total se muda, se a sua edição tem outro número de páginas. O que a página anda conta nas **Páginas lidas por mês**: passar a Lido conta o que faltava, e voltar a página desconta.

**A chave do Google Books** é opcional, em **Configurações › Integrações › Livros (Google Books)**. Sem ela, vale a cota grátis dividida com todo mundo, que costuma acabar cedo; aí a busca vai à Open Library. Com a sua chave, a cota é só sua: crie um projeto no [Google Cloud](https://console.cloud.google.com/apis/library/books.googleapis.com), ligue a Books API e crie uma chave de API.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/tabelas.webp" width="260" alt="O cartão Tabelas"></p>

O OdisseIA conta as buscas do dia e para no limite, que aparece no mesmo cartão; aí a Open Library responde. O Google não publica esse número: o da sua chave aparece em [Google Cloud › Cotas](https://console.cloud.google.com/apis/api/books.googleapis.com/quotas). Se for outro, escreva em **Limite de buscas por dia**. Na mesma página dá para baixar a cota, e aí é o Google que trava. A tabela **Limites do Google** fica em **Configurações › Dados › Tabelas**, com o **Atualizar agora**.

### O Kindle

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/kindle.webp" width="260" alt="O cartão Kindle"></p>

Em **Configurações › Integrações › Kindle**: a página dos livros em **Lendo** acompanha o Kindle de cada pessoa.

1. Escolha o país da conta da Amazon e toque em **Entrar na Amazon**. A página abre no site da Amazon: a senha não passa pelo OdisseIA.
2. No fim, copie o endereço da página e cole no **Endereço copiado**. O endereço vale poucos minutos.
3. Toque em **Conectar**.

- De meia em meia hora, o OdisseIA olha o que foi lido no Kindle e procura cada livro nos seus em **Quero ler** e em **Lendo**, pelo nome e pelo autor.
- O Kindle diz a posição em porcentagem, e a página sai do total de páginas da ficha. Sem o total, a página não anda. A página que você marcou à mão só anda para a frente.
- O livro que termina no Kindle fica na última página: quem marca **Lido** é você.
- O OdisseIA só lê: não compra, não baixa livro e não muda nada lá. O código da conta fica só no OdisseIA, não aparece na tela e não vai no Exportar. Na sua conta da Amazon, o OdisseIA aparece na lista de aparelhos, e o **Desconectar** o tira de lá.
- A Amazon não tem um caminho oficial para isso: se ela mudar o site, o cartão avisa, e o resto do OdisseIA continua funcionando.
- Quando a Amazon muda só a versão do aplicativo dela, o conserto chega sozinho, na tabela que o OdisseIA busca todo dia: em **Mais › Configurações › Dados › Tabelas**, toque em **Atualizar agora**.

## <img src="../../../apps/odisseia/docs/icons/film.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O título

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/quem-ve.webp" width="260" alt="O cartão Quem vê"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/titulo.png" width="260" alt="Um título"></p>

Cada campo da ficha fecha pelo título e mostra ao lado o escolhido (**Situação · Quero ver**). O aparelho lembra.

- **Situação**: Quero ver ou Visto. Num jogo, Quero jogar, **Jogando**, **Acompanhando** ou Jogado; num livro, Quero ler, **Lendo** ou Lido. Visto numa série marca até o último episódio que saiu. O aviso tem o **Desfazer**.
- **Visto em** (**Jogado em**, **Lido em**): o dia. Toque na data para mudar, até hoje. Os Gráficos, o Relatório, o sensor do mês e a ordem dos Concluídos usam esse dia.
- **Parou em** (séries): a temporada e o último episódio visto. **Vi o T2 E6** marca o seguinte. No último episódio de uma série que acabou, ela vira **Visto** sozinha.
- **Cada um no seu** (séries, com o **Marcar quem vê** ligado e duas pessoas ou mais em **Quem**; desligado de início): cada pessoa marca onde parou. No começo, todos ficam onde vocês pararam. O **Continuar vendo** é o de quem está na tela. Quem não está em **Quem** vê o episódio de quem está mais à frente. A série vira **Visto** quando todos chegam ao fim. Pela Conversa e pelo CorrerIA, diga de quem é: «o Beto viu o próximo de Mar Alto».
- **Categoria**: uma das categorias, na cor dela. **Nova** cria uma ali mesmo.
- **Quem**: quem quer ver ou viu; **Todos** marca todo mundo. Liga em **Configurações › Opções › Quem vê** (numa instalação nova, começa desligado). Desligado, o CorrerIA também não marca nem diz quem vê. Com o CronologIA, cada pessoa aparece na cor que tem lá.
- **Idade indicada**: a classificação do Brasil, pelo TMDB. Se o cinema e o streaming têm idades diferentes, vale a maior. Sem ela, a ficha diz «Sem idade indicada no Brasil».
- **Trailer**: abre o vídeo no YouTube, em português quando existe. Título antigo pode vir sem trailer ou só em inglês.
- **Terminar até**: num livro em Lendo ou numa série em andamento, escolha o dia. A ficha diz quantas páginas ou quantos episódios por dia. **Tirar** desfaz.
- **No seu ritmo**: com alguns dias marcados, a ficha diz em quantos dias o livro ou a série acaba, pelo último mês. Com o **Cada um no seu** ligado, a frase não aparece.
- **Onde assistir**: no Brasil, por assinatura, grátis, para alugar ou comprar. Num jogo, **Onde jogar**. Toque no serviço ou na plataforma que você usa: o Relatório conta por ela. Sem nenhuma, o título conta em **Sem serviço** ou **Sem plataforma**.
- **Menor preço** (num jogo em Quero jogar, com o Menor preço ligado): o melhor preço de agora, a loja, o desconto e o menor preço de todos.
- **Quanto tempo leva** (num jogo): a média de horas de quem jogou, pelo IGDB: só a história, com extras e com tudo. Se o jogo está na **Biblioteca de jogos**, também quanto já se jogou e quanto falta. Jogo pouco conhecido pode vir sem o tempo.
- **Notas do público e da crítica** (num filme ou numa série, com a OMDb ligada): as notas do IMDb, do Rotten Tomatoes e do Metacritic, com o link de cada um.
- **Notas**: o que vocês acharam, quem indicou. Sem conexão, o que você escreveu fica no aparelho e vai quando ela volta. Se duas pessoas escrevem na mesma nota, ficam os dois textos.
- **Atualizar** busca de novo os dados. O OdisseIA já faz isso sozinho: uma vez por dia nas séries da lista e nos jogos que vão sair; uma vez por semana no resto.
- **Apagar** tira da lista. O **Desfazer** põe de volta, com as notas e o episódio.

### Notas do IMDb, do Rotten Tomatoes e do Metacritic

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/omdb.webp" width="260" alt="O cartão das notas dos filmes e das séries"></p>

Vêm da [OMDb](https://www.omdbapi.com/), com uma chave grátis, para uso não comercial:

1. Em [omdbapi.com › API Key](https://www.omdbapi.com/apikey.aspx), escolha **FREE** e escreva o seu e-mail.
2. Abra o e-mail deles e toque no link que ativa a chave.
3. Em **Mais › Configurações › Integrações › Notas dos filmes e das séries (OMDb)**, cole a chave e toque em **Salvar e testar**.

- As notas aparecem na ficha do filme e da série. Na Conversa, pergunte «qual a nota de…» de um título da lista.
- Cada nota fica guardada por 7 dias. Abrir a mesma ficha de novo não gasta outra consulta.
- O link do IMDb abre o título. Os do Rotten Tomatoes e do Metacritic abrem a busca deles pelo nome original.
- O cartão mostra quantas consultas a sua chave tem por dia e quantas faltam. O número vem da tabela **Limite da OMDb**, em **Dados › Tabelas**; em **Limite de consultas por dia**, você põe o seu.
- Quando as consultas do dia acabam, as notas guardadas continuam, e as novas voltam no outro dia.
- **Apagar**, no mesmo cartão, tira a chave e as notas.

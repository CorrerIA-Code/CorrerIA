<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/icon.png" width="96" alt=""></p>

<h1 align="center">OdisseIA</h1>

<p align="center"><a href="https://correria-code.github.io/CorrerIA/#/correria/odisseia"><b>Ver a demonstração do OdisseIA</b></a></p>

Os filmes, as séries, os jogos e os livros: o que cada pessoa quer ver, jogar ou ler, o que já terminou, onde parou, o que vai sair, onde assistir no Brasil e em que plataformas jogar.

## <img src="../../../apps/odisseia/docs/icons/key.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Primeiro passo: a chave do TMDB

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/tmdb.webp" width="260" alt="O cartão do TMDB"></p>

No começo, o **Agora** mostra **Vamos começar**: conectar as contas, adicionar o primeiro título, ligar os livros ou importar um backup. O cartão some com o primeiro título.

Os filmes, as séries, as capas e onde assistir vêm do [TMDB](https://www.themoviedb.org/), de graça, para uso pessoal:

1. Crie uma conta no [TMDB](https://www.themoviedb.org/signup).
2. Em [Configurações > API](https://www.themoviedb.org/settings/api), peça uma chave de **uso pessoal** (Developer).
3. No OdisseIA, em **Mais › Configurações › Integrações › Filmes e séries (TMDB)**, cole a **Chave da API** ou o **Token de leitura da API** e toque em **Salvar e testar**.

As chaves ficam só no OdisseIA, e a tela mostra só o fim delas. Elas não vão no Exportar nem no backup. Só quem administra põe, troca e apaga as chaves (TMDB, OMDb, IGDB, Google Books, Movie of the Night e IsThereAnyDeal); as outras pessoas veem o que está ligado e usam.

### Os jogos: a conta do IGDB

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/igdb.webp" width="260" alt="O cartão do IGDB"></p>

Os jogos e as capas deles vêm do [IGDB](https://www.igdb.com/), da Twitch, de graça:

1. Entre no [Twitch Developers](https://dev.twitch.tv/console) com uma conta da Twitch (ela precisa da verificação em duas etapas ligada).
2. Em **Aplicativos > Registrar seu aplicativo**: um nome qualquer, o endereço `http://localhost`, a categoria **Application Integration** e o tipo de cliente **Confidencial**.
3. Abra o app criado, copie o **Client ID** e toque em **Novo segredo** para ter o **Client Secret**.
4. No OdisseIA, em **Mais › Configurações › Integrações › Jogos (IGDB)**, cole os dois e toque em **Salvar e testar**.

Os nomes e as sinopses dos jogos vêm em inglês: o IGDB não tem português.

### O que controlar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/controlar.webp" width="260" alt="O que controlar"></p>

Em **Configurações › Opções › O que controlar**, ligue as séries, os filmes, os jogos e os livros: pelo menos um. Os livros começam desligados. O que fica desligado some da tela, das perguntas prontas, do CorrerIA e dos sensores. Nada é apagado, e tudo volta ao ligar de novo.

Sem os filmes e as séries, o OdisseIA também não busca nem avisa o que entra e o que sai dos streamings. Sem os livros, não lê o Kindle: a sua conta continua conectada.

### Guardar o que foi concluído

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/guardar.webp" width="260" alt="O cartão Concluídos"></p>

Em **Configurações › Opções › Concluídos** (ligado de início), o que você já viu, jogou ou leu fica nos **Concluídos**, nos gráficos e no relatório.

Desligado, o OdisseIA serve só para o que está acontecendo agora, sem **Visto**, **Jogado** ou **Lido**. Terminou, a lixeira tira da lista; o último episódio de uma série que acabou também tira, com **Desfazer**. O **Concluídos** sai da barra, e os **Gráficos** ficam no lugar dele. O **Já vi** sai do **+**. O que já estava concluído fica guardado e volta ao ligar de novo.

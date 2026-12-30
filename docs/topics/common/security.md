> Este arquivo monta o manual de vários módulos. O trecho com o nome de um módulo em cima só entra no manual dele.

## <img src="../../icons/shield.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Segurança

###### Menos: CorrerIA
O Home Assistant só deixa o {{nome}} abrir as pastas dele (`/data`, `share/{{id}}` e `media/{{id}}`), a Memória da IA (`share/familia`) e os avisos que os outros módulos deixam em `share`. Nenhum outro programa roda dentro do {{nome}}.
###### Só: CorrerIA
O Home Assistant só deixa o CorrerIA abrir as pastas dele (`/data`, `share/correria` e `media/correria`), a Memória da IA (`share/familia`), o certificado em `ssl`, só para ler, e o que os outros módulos deixam em `share` para ele. O Chrome virtual só abre o perfil dele: não enxerga as outras pastas. O Chrome do Leitor de página roda com um usuário só dele, não enxerga pasta nenhuma da casa e só sai para a internet.

###### Só: CorrerIA, OdisseIA, EconomIA, CronologIA, InventarIA, GerencIA
### Os serviços de fora

O que sai para cada serviço grátis, só com ele ligado:

###### Só: CorrerIA
- **Qualidade do ar** (`air-quality-api.open-meteo.com`): a posição da casa, arredondada para perto de 1 km.
- **Google Safe Browsing** (`safebrowsing.googleapis.com`): a sua chave e os 4 primeiros bytes do código (SHA-256) de cada pedaço do link. O link e a mensagem não vão.
- **Tavily** (`api.tavily.com`): a sua chave e o texto da pesquisa, sem telefone nem número de série. A conversa não vai.
- **Assuntos acompanhados**: o assunto, o que interessa, os sites de preferência e o nome das novidades já contadas vão para quem pesquisa. Nada da casa vai.
- **PacoteVício** (`api.pacotevicio.dev`), com o **Rastreio de encomendas**: a sua chave e o código de cada encomenda. O CPF de quem recebe só vai para a transportadora que o pede. O nome da encomenda não vai.
- **Leitor de página** e **Páginas vigiadas**: o endereço da página vai para o site dela, sem nada da casa. Com o **Crawl4AI** no site deles (`api.crawl4ai.com`), vão a sua chave e o endereço da página.
- **NASA** (`science.nasa.gov` e `assets.science.nasa.gov`), sem chave, com o quadro Foto da NASA do dia: só o pedido da foto. Nada da casa vai.
###### Só: OdisseIA
- **OMDb** (`www.omdbapi.com`): a sua chave e o código do IMDb do título. O nome da casa, as pessoas e a lista não vão.
- **GamerPower** (`www.gamerpower.com`), sem chave, com os Jogos grátis ligados: só as lojas marcadas.
###### Só: EconomIA
- **OpenStreetMap**, sem chave, para achar as lojas e os postos de perto: a distância da busca e a posição da casa, arredondada para uns 100 metros. A lista, as pessoas e o CEP não vão.
- **TomTom** (`api.tomtom.com`): a sua chave, o texto do **Local** de um compromisso com a Hora de sair, onde fica a casa e onde ficam as lojas do Roteiro. O nome do compromisso, as pessoas e a lista não vão.
- **Open Food Facts** e as outras três bases abertas (`world.openfoodfacts.org`, `world.openbeautyfacts.org`, `world.openpetfoodfacts.org` e `world.openproductsfacts.org`), sem chave: só o código de barras.
###### Só: CronologIA
- **football-data.org** (`api.football-data.org`): a sua chave, o campeonato, o número do time e as datas. A agenda e as pessoas não vão.
- **TomTom** (`api.tomtom.com`), pelo EconomIA, com a Hora de sair: o texto do **Local** e onde fica a casa.
###### Só: InventarIA
- **Open Food Facts** e as outras três bases abertas (`world.openfoodfacts.org`, `world.openbeautyfacts.org`, `world.openpetfoodfacts.org` e `world.openproductsfacts.org`), sem chave: só o código de barras.
###### Só: GerencIA
- **CVM** (`dados.cvm.gov.br`), sem chave, com a Cota dos fundos ligada: o GerencIA baixa os arquivos públicos inteiros. Os seus fundos, as cotas e os valores não vão.

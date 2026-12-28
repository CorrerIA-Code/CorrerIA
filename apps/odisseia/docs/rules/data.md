# OdisseIA: os dados

Onde fica cada coisa e o que nunca se perde. As regras de todos estão na skill `data`. Os caminhos são a partir de `apps/odisseia/`. Entre parênteses, a versão em que a regra nasceu.

Os dados ficam no banco `/data/odisseia.db`, lidos e gravados só por `ler()`/`salvar()` e pelo `BANCO` (`BANCO.ler(doc)`, `BANCO.gravar(doc, d)`), nunca por um arquivo à parte: os documentos `dados`, `andamento`, `conversa`, `biblioteca` e `uso_ia`. O principal, `dados` (`{versao, rev, titulos, categorias, ajustes}`; cada gravação soma 1 em `rev`, e a
tela confere `/api/rev` a cada 20 s), as capas em `/data/capas/<id>.jpg`, a chave do TMDB e a conta do IGDB em
`/data/segredos.json` (600; nunca voltam para a tela, só o fim `••••abcd`), as Novidades dos jogos em `/data/novidades.json` (600; 0.52.0), as sessões das lojas e a chave do IsThereAnyDeal em `/data/lojas.json`, os preços em `/data/precos.json` (600; 0.54.0; nenhum vai no Exportar), o log do andamento no documento `andamento` do banco (0.53.0: `{versao, dias: {AAAA-MM-DD: {ep: {id: n}, pg: {id: n}}}}`, 400 dias, gravado pelo `salvar`), as versões em `/data/versoes` (a cada 10 minutos de uso e antes de
importar, restaurar ou apagar tudo) e os backups em `share/odisseia/backups` (os 10 últimos). Um título:
`{id: t + 8 hex, tipo: filme|serie|jogo|livro (o livro: `ol` ou `gb` ou só o `isbn`, `autores`, `paginas`, `editora`, `pagina` (Lendo), `paginas_mes`; sem `tmdb`), tmdb, nome, original, ano, capa, capa_tmdb, sinopse, generos, situacao:
quero|visto, quem: [person.*], categoria (c + 6 hex ou ""), notas, plataforma (onde a casa joga ou assiste; "" nenhuma; sem ela no livro), visto_em, tmdb_em, onde: {assinatura, gratis, alugar,
comprar, link}, idade (0.89.0: L, 6, 10, 12, 14, 16, 18; "" o TMDB não diz a do Brasil; null falta perguntar; só no filme e na série), trailer (0.95.0: o número do vídeo no YouTube; "" a fonte não tem; null falta perguntar; sem ele no livro), terminar}`, no filme `colecao: {id, nome, capa}` e, na série, `temporadas: [{n, episodios}]` (sem a 0, dos especiais), `temp`/`ep` (o último visto; 0/0
nenhum), `proximo` e `ultimo` (`{data, temp, ep, nome}`) e `fim`; no jogo, sem `onde`, `capa_tmdb` e `tmdb_em`, com
`igdb`, `capa_igdb`, `igdb_em`, `data`, `plataformas`, `link` e `colecao`. O laço do servidor (`uma_volta`) atualiza as
séries em Quero ver e os jogos que vão sair uma vez por dia e o resto uma vez por semana.

- Apagar pela conversa tem Desfazer por 30 minutos (`desfazer_apagar`); capas apagadas vão para o lixo por um dia.
- **Guardar o que foi concluído** (`ajustes.historico`) começa ligado; desligado, `R.visiveis` esconde os vistos de tudo (tela, gráficos, IA, CorrerIA, sensores) sem apagar. Desligado, nada oferece Visto, Jogado ou Lido: a ficha sem a Situação (o livro com o Andamento: Quero ler e Lendo), a lixeira diz «Terminou? Sai da lista.», e as ferramentas sem a `situacao` e com os textos do `SEM_HISTORICO_TROCA` e do `SEM_HISTORICO_DESC`. O **Mostrar itens** do Relatório começa desligado (o aparelho lembra, `odisseia-rel-itens`).
- **As chaves da casa**: gravar, trocar ou apagar uma chave é só de quem administra (`SO_ADMIN` e `recusa_dados`, com a ação `chaves`). Serviço novo com chave entra no `SO_ADMIN`; na tela, os campos e os botões dela vão dentro do `soDono`. A conta de cada loja de jogos é de quem a liga.

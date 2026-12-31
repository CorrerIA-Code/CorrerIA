# OdisseIA

Os filmes, as séries, os jogos e os livros da casa: o que cada pessoa quer ver (ou jogar) e já viu (ou jogou), o episódio em que parou, a
categoria, o que vai sair e onde assistir no Brasil. Os filmes e as séries vêm do TMDB (com a chave grátis de cada casa; onde assistir é da JustWatch, pelo
TMDB); os jogos, do IGDB (com o Client ID e o Client Secret de um app grátis da casa no Twitch Developers).

> Os caminhos são a partir de `apps/odisseia/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py odisseia`, na raiz.

## Como é feito

- **O servidor** é Python, só com a biblioteca padrão: `app/server.py` recebe os pedidos, e cada assunto tem o seu arquivo nas pastas do `app/`.
- **As regras dos títulos moram no `app/services/title_rules.py`**: a tela, a Conversa e o CorrerIA usam a mesma. Uma regra nova entra ali.
- **A tela** é em Lit, no DOM comum (`` html`…` `` e `desenhar`; o jeito e as armadilhas: `docs/technical/screens-lit.md`, na raiz), em partes por assunto na `web/`
  (`core`, `api`, `helpers`, `components`, `screens`, `styles`). O `tools/build.py` junta tudo em `app/www/`, a partir do `web/main.js` e, no CSS, do `web/order.json`: não
  edite os gerados. As ações por `data-a` em `ACTIONS`; as janelas por `openSheet` e `closeSheet`.
- **Os dados** ficam no banco `/data/odisseia.db`, com `rev`; as chaves, em arquivos próprios (600).
- **Quem abre**: a casa toda (`panel_admin: false`), porque a lista é de todos. É conferido a cada pedido (`is_released()`, do `shared/python/http_app.py`).

## Rodar no computador

```
python3 dev/run.py          # http://127.0.0.1:8099, com o TMDB de mentira e Ana e Beto
python3 dev/run.py --vazio  # sem títulos
```

À mão: `ODISSEIA_DEV=1 ODISSEIA_DATA=/tmp/o/data ODISSEIA_SHARE=/tmp/o/share python3 app/server.py` (o TMDB de verdade, com a sua chave em
Configurações). `ODISSEIA_TMDB` e `ODISSEIA_TMDB_IMG` trocam o TMDB, `ODISSEIA_PORTA` a porta, `ODISSEIA_URL_INTERNA` o endereço que o CorrerIA usa e
`ODISSEIA_HA_API` o Home Assistant. As capturas do README: `tools/readme_shots.py`. O ícone e a marca: `tools/make_logo.py`.

## O que mais escapa aqui

- **A situação gravada é só `quero` ou `visto`**: não há «Vendo» nem nota. A série em Quero ver com episódio é o **Continuar vendo**.
- **Tipo desligado em Mais › Opções some** da tela, da busca, das listas e das ferramentas, e volta inteiro ao ligar.
- **Os botões de uma janela** vão no `pe` da folha, nunca no fim do `corpo`.
- **O Kindle é de cada pessoa** (`me(user_id)`), nunca da casa: ninguém vê nem mexe no de outra.
- **O arquivo do Importar o que já vi nunca vai para o disco**, e o `already-seen.js` nunca pede nem lê senha, cookie ou chave.
- **As chaves da casa**: gravar, trocar ou apagar é só de quem administra (`ADMIN_ONLY`).
- **Uma fonte que falha fica de fora** se outra deu certo. Na Open Library, um pedido por vez, com 1 s entre eles.
- Gêneros e plataformas sempre em português e sem repetir.
- Os títulos dos testes e das capturas são inventados: nunca a lista da casa.

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, uma janela, o ingresso do Agora, os Gráficos, as Categorias | `docs/rules/ui.md` |
| Filme, série, jogo, livro, streamings, sagas, tempo do jogo, idade, lojas, Kindle, importar | `docs/rules/titles.md` |
| CronologIA, GerencIA, CorrerIA, a Central, os sensores, as ferramentas | `docs/rules/integrations.md` |
| O formato dos dados, o que se guarda, as chaves | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py odisseia [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |

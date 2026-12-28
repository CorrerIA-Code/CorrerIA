# EconomIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py economia`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/economia/`. Entre parênteses, a versão em que a regra nasceu.

- `app/server.py`: o servidor, **só biblioteca padrão do Python** (sem pip, sem dependências). Serve a página
  pelo ingress, faz as buscas, guarda tudo em `/data`. `voz.py`: o Falar (fala para texto do Home Assistant).
  `seguranca.py`: os cabeçalhos de segurança de toda resposta e a CSP da página (só rodam os scripts do próprio app),
  **o mesmo arquivo dos outros apps em Python** (em `shared/python`). `banco.py`: o banco SQLite: os documentos,
  as tabelas e as visões, a primeira abertura (os arquivos de antes), a cópia do dia; igual nos outros apps em Python.
- `app/itens_comuns.txt`: a lista pronta das sugestões ao digitar um item (itens comuns e as marcas mais
  vendidas com o produto delas), **gerada** por `tools/itens_comuns.py` (as linhas de produtos de cada fabricante ficam em
  `tools/itens_marcas.py`): mude lá e rode `python3 tools/itens_comuns.py`.
- `page/selectsheet.js`: as caixas de seleção no visual do app, **o mesmo arquivo dos outros apps** (muda-se em `shared/web`); o `montar_pagina.py` põe dentro da página.
- `web/`: **a fonte da página** (HTML + CSS + JS ES5, sem framework), em partes por assunto; o `web/order.json` diz a ordem, e o que é igual em mais de um app vem de `shared/web/parts` (a cópia em `web/shared` não se edita)
- `page/painel.html`: a página inteira, **montada** com as partes pelo `tools/build.py`. Roda sozinha
  com os dados de exemplo e, dentro do add-on, com `api/estado`.
- `app/www/index.html`: a página do add-on, **gerada**. Nunca edite à mão: edite a fonte e rode
  `python3 tools/montar_pagina.py` (troca o Google Fonts pelas fontes embutidas em `www/fonts`).
- `config.yaml`: o add-on (versão, slug `ofertas_do_bairro`, ingress na porta 8099).
- `CHANGELOG.md`: o que mudou em cada versão, para o usuário. `DOCS.md`: o manual (aba Documentação
  do Home Assistant). `docs/tecnico.md`: **como cada parte funciona por dentro** (leia a seção do que for mexer).
- `tests/`: unitários e integração (`unittest`) e `tests/e2e/` visuais (Playwright). Veja `tests/README.md`.

---
name: data
description: Use antes de guardar uma coisa nova num app CorrerIA, mudar o formato do que já está guardado, criar um arquivo no /data, mexer em banco.py, banco.js, no DOCS ou no VISOES do servidor, no backup, no Exportar, no Importar, nas Versões anteriores ou no Começar do zero. Explica o banco SQLite dos apps - documentos, tabelas, visões para Excel e Power BI, primeira abertura e cópias.
---

# Os dados no banco

Cada app guarda os dados da casa num arquivo SQLite, `/data/<app>.db`, só pelo `banco.py` (os 5 em Python) ou pelo `lib/banco.js`
(os 3 em Node). Eles moram em `shared/python` e `shared/node`, e o começo de cada um explica o combinado inteiro. Um nome antigo
nos textos do projeto (`ofertas.json`) é hoje o documento que tem esse `arquivo` no `DOCS` do servidor (nos apps em Node, no
`lib/tabelas.js`).

## Onde guardar uma coisa nova

| O que é | Onde |
|---|---|
| Dado da casa, que vai no Exportar | dentro do documento principal, na lista ou no mapa certo |
| Dado grande ou que muda muito (uso, histórico, cópia de outro serviço) | um documento próprio no `DOCS` |
| Chave, senha, sessão, login | um arquivo próprio em `/data` com permissão 600, **fora do banco** |
| Foto, PDF | arquivo na pasta do app; no banco, só o nome |
| O que vem da internet e se busca de novo | arquivo de cache em `/data`, fora do Exportar |
| O que outro app lê | `share/<app>/…`, com o formato combinado (a skill `ai-standards`) |

## Regras

1. **Leia e grave o documento pelas funções do app** (as que já existem no `server.py` ou no `store`), nunca com `open()` nem
   com SQL solto. O que não se conseguiu ler nunca é gravado por cima.
2. **Lista de registros vira tabela**: ponha a chave em `listas` ou `mapas` do documento. Cada registro tem um `id` que não muda.
3. **Campo novo**: quem lê aceita o registro sem ele. Um banco de versão antiga abre sempre; o Importar também aceita o
   arquivo antigo. Mudou o formato? Converta ao ler, uma vez, e teste com um exemplo do formato de antes.
4. **Visão** (`v_…`): dado novo que alguém abriria no Excel ganha a coluna no `VISOES`, com nome em português. Nada de chave,
   senha nem coisa privada numa visão.
5. **Exportar, Backup, Importar, Versões e Começar do zero** passam a cuidar do documento novo: confira os cinco.
6. **Antes de apagar ou trocar muito**, o app guarda uma cópia em Versões anteriores.
7. O banco abre e fecha a cada uso, sem WAL: o backup do Home Assistant e o do site copiam o arquivo com o app ligado.

As regras de sempre dos dados, com as falas do dono (**O banco**, **O arquivo dos dados estragado**, **A mesma mudança vale uma
vez só**, a ordem da aba Dados): `reference/rules.md`. O que é só de um app: `apps/<app>/docs/rules/data.md`. Como a aba Dados
fica na tela: o `settings.md` da skill `ui-standards`.

## Provar

- O `test_banco_modulo.py` e o `banco.test.mjs`, em `shared/testing`, já provam o módulo. No app, teste: gravar e ler igual, abrir
  um banco sem o campo novo, exportar e importar de volta, e o que acontece com o arquivo estragado.
- Mudou o `banco.py` ou o `banco.js` em `shared/`? Rode `python3 tools/build.py` e os testes de todos os apps que o usam.

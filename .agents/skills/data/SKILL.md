---
name: data
description: Use antes de guardar uma coisa nova num app CorrerIA, mudar o formato do que já está guardado, criar um arquivo no /data, mexer em database.py, database.js, no DOCS ou no VISOES do servidor, no backup, no Exportar, no Importar, nas Versões anteriores ou no Começar do zero. Explica o banco SQLite dos apps - documentos, tabelas, visões para Excel e Power BI, primeira abertura e cópias.
---

# Os dados no banco

Cada app guarda os dados da casa num arquivo SQLite, `/data/<app>.db`, só pelo `shared/python/database.py` (os 5 em Python) ou pelo
`shared/node/database.js` (os 3 em Node): o começo de cada um explica o combinado inteiro. O código chama alguns documentos por um nome de arquivo,
o `arquivo` deles no `DOCS` (nos apps em Python, em `app/data/`; nos em Node, no `data/tables.js`): esse arquivo não existe no `/data`.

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

1. **Leia e grave o documento pelas funções do app** (as que já existem em `app/data/` ou no `store`), nunca com `open()` nem
   com SQL solto. O que não se conseguiu ler nunca é gravado por cima.
2. **Lista de registros vira tabela**: ponha a chave em `listas` ou `mapas` do documento. Cada registro tem um `id` que não muda.
3. **Campo novo**: quem lê aceita o registro sem ele. Um banco de versão antiga abre sempre; o Importar também aceita o
   arquivo antigo. Mudou o formato? Converta ao ler, uma vez, e teste com um exemplo do formato de antes.
4. **Visão** (`v_…`): dado novo que alguém abriria no Excel ganha a coluna no `VIEW_MODES`, com nome em português. Nada de chave,
   senha nem coisa privada numa visão.
5. **Exportar, Backup, Importar, Versões e Começar do zero** passam a cuidar do documento novo: confira os cinco.
6. **Antes de apagar ou trocar muito**, o app guarda uma cópia em Versões anteriores.
7. **O que a tela pergunta a cada poucos segundos** não lê a casa inteira: guarde o pedaço que ela usa enquanto o `stamp()` do banco for o mesmo (o
   `glance` do EconomIA e do OdisseIA). Só para olhar: quem vai gravar lê de novo. O que não abriu nunca fica guardado.
8. O banco abre e fecha a cada uso, sem WAL: o backup do Home Assistant e o do site copiam o arquivo com o app ligado.

As regras de sempre dos dados (**O banco**, **O arquivo dos dados estragado**, **A mesma mudança vale uma
vez só**, a ordem da aba Dados): `reference/rules.md`. O que é só de um app: `apps/<app>/docs/rules/data.md`. Como a aba Dados
fica na tela: o `settings.md` da skill `ui-standards`.

## Provar

- O `test_database_module.py` e o `database.test.mjs`, em `shared/testing`, já provam o módulo. No app, teste: gravar e ler igual, abrir
  um banco sem o campo novo, exportar e importar de volta, e o que acontece com o arquivo estragado.
- Mudou o `database.py` ou o `database.js` em `shared/`? Rode `python3 tools/build.py` e os testes de todos os apps que o usam.

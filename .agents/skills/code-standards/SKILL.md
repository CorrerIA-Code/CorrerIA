---
name: code-standards
description: Use antes de escrever ou mudar qualquer código (Python, JavaScript, Kotlin, CSS, shell) - criar um arquivo, uma função, uma classe, uma variável, uma constante ou um comentário - e ao revisar ou renomear. Diz como se escolhe um nome em inglês em cada linguagem, o que fica em português, quando um comentário vale e o que nunca se renomeia porque está gravado na casa das pessoas.
---

# O código: nomes e comentários

A tela hoje é só em português, mas deve poder ganhar outros idiomas depois. Por isso o código segue o padrão internacional, e o texto que a pessoa lê nunca
decide nada: compare por um código em inglês (`status === "late"`), não pela frase da tela.

As pastas, o tamanho e onde cada coisa mora: `.agents/rules/code.md`.

## Tudo o que é nome de código é em inglês

Variável, constante, função, parâmetro, classe, método, arquivo, pasta, classe de CSS e `id`. Em todo o repositório, testes também.

| | Convenção | Assim | Assim não |
|---|---|---|---|
| Python: função, variável, arquivo | `snake_case` | `find_item`, `last_use`, `bank_statement.py` | `acha_item`, `ultimoUso` |
| Python: classe | `PascalCase` | `NoticeQueue` | `FilaDeAvisos` |
| JavaScript e Kotlin: função, variável | `camelCase` | `findItem`, `lastUse` | `achaItem`, `ultimo_uso` |
| JavaScript: arquivo | `kebab-case` | `bank-statement.js` | `extrato.js` |
| JavaScript e Kotlin: classe, componente | `PascalCase` | `NoticeQueue` | `filaAvisos` |
| Constante de verdade | `UPPER_SNAKE_CASE` | `MAX_ITEMS` | `LIMITE` |
| CSS e `id` | `kebab-case` | `.card-title` | `.titCartao` |
| Ação do GitHub | `CorrerIA - ` e o nome; trabalhos e etapas em inglês | `CorrerIA - Tests`, `Build and check` | `Testes`, `Montar e conferir` |
| O que explica a pasta | o nome de sempre | `README.md` | `LEIA-ME.md` |

1. **Função começa por verbo** (`find`, `load`, `save`, `render`, `parse`, `format`, `notify`); o que responde sim ou não, por `is`, `has` ou `can`.
2. **O nome inteiro, não a abreviação**: `quantity`, não `qtd`. `i`, `x` e `e` só num laço ou numa função de uma linha.
3. **A mesma coisa, a mesma palavra** em todos os módulos. Antes de inventar, procure: `python3 tools/code_map.py <app> [palavra]`.
4. Nome que não traduz bem fica como a pessoa conhece: `cpf`, `pix`, `boleto`, `nfce`, e os nomes dos módulos.

## O que fica em português

- O texto que a pessoa lê, os comentários, os manuais e as mensagens de commit.
- **O que está gravado ou combinado, porque mudar o nome perde o dado de quem já usa**: os campos do JSON e do banco, os documentos do `DOCS`, os nomes dos arquivos em
  `/data` e em `share/`, os endereços das rotas, as variáveis de ambiente, as ferramentas que as IAs chamam. No código, o campo chega e ganha o nome em
  inglês: `const lastUse = data.ultimo_uso`.

## O que alguém de fora decide não mora no código

A pergunta: **se isto mudar amanhã, 2 mil casas precisariam de uma versão nova?** O que é de cada casa (endereço, domínio, cidade, chave, pessoa) é um campo na tela, nunca código nem tabela. Lei, imposto, prazo, preço, plano grátis, endereço de site, lista de governo, nome de banco ou de
loja, frase de aviso, código de aplicativo: nada disso se escreve no módulo. Na ordem:

1. **Da própria fonte**, na hora: o limite que vem na resposta, a lista que a API dá.
2. **Uma tabela** em `shared/tables/<nome>.json`, que cada casa baixa uma vez por dia do `CorrerIA-Code/.github` (`shared/python/live_tables.py`, `shared/node/live-tables.js`): o
   módulo confere antes de usar e fica com a que tinha quando não confere. O robô (`tools/tables/robot`) lê a fonte e atualiza ou, quando só uma pessoa pode ler, vigia e abre
   uma issue. Toda tabela tem um desses dois caminhos.
3. **Na tela**, quando a pessoa pode querer outro número: o dela por cima do da tabela.

O texto da tela e o manual também: diga onde ver o número, não o número. O passo a passo: a skill `live-tables`; para achar o que ainda está fixo, a `fixed-values`.

## Comentário

O padrão é não ter. Um bom nome dispensa a maioria.

- **Vale**: o porquê que o código não mostra, um limite de fora (o que a Amazon, o Home Assistant ou o navegador faz), uma ordem que não pode mudar, o formato que
  entra e sai quando o nome não basta. E a primeira linha do arquivo, que diz o que ele faz: o mapa do código é feito dela.
- **Não vale**: repetir o que o nome diz, traço de separação, a história da mudança, a versão, quem pediu, «igual nos 8 apps», código comentado.
- Uma linha, de preferência. Mudou o código? O comentário muda ou sai na mesma vez.

## Renomear

Um nome antigo em português se troca inteiro: a definição, quem chama, os testes, o `manifest.json`, o `order.json` e os manuais técnicos. `python3 tools/names.py`
acusa quem ficou chamando o nome velho. O `tools/stored_names.py` barra o nome de um arquivo de dados, de uma tabela ou do navegador que sumiu do código: a casa das
pessoas ainda usa o de antes. Numa troca em massa, compare também todos os textos entre aspas, antes e depois.

---
name: live-tables
description: Use para tirar do código um valor que muda por decisão de fora (preço, limite, prazo, imposto, endereço de serviço, lista de bancos ou lojas, código de aplicativo, frase de aviso) e pôr numa tabela que as casas baixam sozinhas; para mudar ou criar uma tabela em shared/tables; para mexer no robô que as confere; e quando uma issue do robô das tabelas abrir. Diz o caminho inteiro, do módulo ao repositório que as casas leem.
---

# Uma tabela viva

Cada casa baixa as tabelas uma vez por dia do repositório `CorrerIA-Code/.github` e fica com a mais nova. O módulo traz uma cópia: vale no primeiro dia e sem internet.

**Uma tabela é pública e igual para todos.** O que é de uma casa (o endereço dela, o domínio, a chave, a cidade, o que ela respondeu) é um campo na tela e fica na casa. Um serviço que diz o
endereço de cada casa: o endereço **do serviço** vai na tabela; a resposta, nunca.

**Antes de criar uma, veja se precisa.** Alguém usa mesmo este número? Um prazo ou um limite escrito só para explicar sai do texto, e o módulo avisa na hora em que acontecer. Se a própria resposta do serviço diz o número, use o dela e guarde o último. Se a pessoa pode querer outro, é um campo na tela, por cima da
tabela. Se já existe uma do mesmo assunto, entre nela: endereço vai na `service-addresses`; a versão da API no caminho (`/v2/`), na `api-versions`, só o número; limite grátis, na de limites.

## Os seis passos

1. **A tabela**: `shared/tables/<nome>.json` com `name`, `updated` (o dia em que alguém conferiu), `source` (a página oficial), `about` e `data`. Nome do arquivo em inglês; os campos do
   `data`, em português. O valor de hoje, conferido na fonte, nunca de memória.
2. **A conferência**: uma função que recusa o que não serve, no módulo ou em `shared/`: o tipo, o intervalo que faz sentido, a lista vazia, o endereço fora do domínio certo
   (`check_addresses`, `is_page`, `is_day`). Uma tabela ruim nunca derruba nada: vale a de antes. **O domínio fica no código**, em `shared/keys/key-domains.json`: é o que impede uma tabela trocada de mandar dados para outro lugar.
3. **O módulo**: em Python, no `LiveTables` do `app/data/tables.py`, e a que veio junto, no `bundled(nome)`; em Node, no `live-tables.js` do `services/context.js`. Quem usa o valor pede a tabela na hora, sem guardar numa
   constante. Ela aparece no cartão **Tabelas** (Configurações › Dados) com o nome em português, o dia e a fonte. O `shared/manifest.json` diz quem recebe o arquivo.
   No site, é o `site/app/lib/tables.js`: a cópia da tabela entra no `SITE` do `tools/sync_shared.py` e vai para o git, porque o site se monta na máquina de cada casa.
4. **O robô** (`tools/tables/robot/`, o `README.md` dele explica cada caminho). Um destes, sempre:
   - **lê** a página e grava, quando dá para conferir o que leu (`run_…` no `update.py`);
   - **vigia** a página e abre uma issue quando ela muda (`PAGES`, no `watch.py`): lei, e o que só uma pessoa entende. O título de cada uma diz, entre crases, o nome do valor na tabela ou, sem tabela, o caminho do arquivo que lê a página: o passo a passo da issue (`changed_page`, no `by_hand.py`) sai dele;
   - **lembra**, quando a página não deixa robô ler (`BY_HAND`, no `update.py`), por ano ou por trimestre. A issue traz o passo a passo, do `by_hand.py`: o link, onde olhar, o valor de hoje e o que fazer depois.

   **Vale também para o que não é tabela**: a versão que só o nosso código sabe falar (o MCP), a página que o módulo lê direto, um sistema novo (o Android). Tudo o que vem de fora tem o robô de
   olho, e **toda novidade abre uma issue**, não só o que quebrou: uma versão nova, uma data para acabar, um item novo na lista.

   Leia o `robots.txt` antes. Um site que proíbe não é lido, nem de vez em quando. O robô não troca sozinho nada de duas leituras que discordam.
5. **O manual** diz onde ver o número na tela, não o número. A tela nova pede a imagem.
6. **O teste**: a tabela boa entra, cada tipo de ruim é recusado, o valor novo vale sem reiniciar, e o módulo sem a tabela usa a que veio com ele.

## Levar para as casas

```
git -C <pasta do .github> pull --rebase
python3 tools/tables/deliver.py <pasta do .github> --copy
```

Ele copia as tabelas, o robô e a ação, e diz as linhas que faltam no `tables/README.md` de lá. O robô e as tabelas vão **juntos** no mesmo commit, e **antes** dos módulos. Depois, rode a
ação **CorrerIA - Tables** e leia o resumo.

- Uma tabela que o robô deixou mais nova lá volta primeiro para cá.
- **Nunca apague nem mude o formato de uma tabela publicada**: as casas com a versão antiga ainda leem. Campo novo, só somando; formato novo, com outro nome.

## Quando abre uma issue

Ela diz o que mudou e onde olhar. Abra a página oficial, mude o `data` e o `updated`, aqui e lá. Se o site mudou de forma, conserte o leitor com a página de agora no teste. Feche com o que foi feito.

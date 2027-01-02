---
name: release
description: Use ao terminar qualquer mudança num app CorrerIA, antes do commit, e quando pedirem "publica", "sobe", "fecha a versão" ou "não apareceu para atualizar". É o passo a passo do fim - a versão no config.yaml, o CHANGELOG, o DOCS, a revisão do código, o commit com o motivo, o push no ramo release e a conferência de que chegou ao main.
---

# Fechar e publicar uma mudança

O Home Assistant instala do ramo `main`: o que está lá é o que a casa recebe. Ninguém manda direto para ele. O caminho é o ramo
**`release`**, que o GitHub testa e só então leva ao `main`.

## Antes do commit

1. `git pull --rebase`: outras sessões também publicam. Se a versão colidir, suba para a próxima.
2. `python3 tools/build.py <app>` e os testes ligados à mudança (a skill `testing`). Num trabalho grande, uma vez só, no fim.
3. `python3 tools/check.py`: o caso novo se corrige; a base dos antigos só desce.
4. **A revisão do código**: rode o `/code-review` (outra IA: leia o diff inteiro como quem não o escreveu) e conserte o que ele achar.
   Mudou uma rota, um arquivo de dados ou o que depende do Home Assistant? Confira também com as skills `security`, `data` e
   `self-hosted`.
5. **A versão**, num lugar só: `version:` no `apps/<app>/config.yaml`. Correção = patch (1.2.3 → 1.2.4); novidade = minor
   (1.2.x → 1.3.0). No GerencIA, `python3 tools/bump_version.py patch` ou `minor`, em `apps/gerencia`, escreve os três lugares.
   Mudou um arquivo de `shared/`? Sobe a versão de todos os apps que o usam (`python3 tools/sync_shared.py --apps <arquivo>`).
6. **`apps/<app>/CHANGELOG.md`**: começa com `# Mudanças`; a seção nova no topo, em português, do ponto de vista de quem usa (o que mudou
   na tela, não no código). Leia só o topo, umas 40 linhas. O texto: a skill `ui-writing`. Mudou um texto que a pessoa lê, aqui ou na tela? Rode a `text-review` e
   acerte o que ela não entendeu.
7. **O manual e as imagens** (a skill `docs`): o assunto em `docs/topics/`, a imagem da tela e o `python3 tools/build_docs.py`. O `tools/check.py` reprova a tela que
   mudou sem eles, o código sem teste e o app sem versão nova; o que não é o caso leva o motivo no commit («Sem manual: …»).
   No EconomIA, também a seção técnica do que mudou, no `docs/technical.md`.
8. **Regra nova**: que vale só num app, em `apps/<app>/docs/rules/` (ou no `AGENTS.md` dele, se todo mundo precisa saber); que vale para
   todos, na skill do assunto, e é feita nos 8 na mesma vez.
9. **Nenhum dado da casa de verdade** no diff: nome, valor, endereço, e-mail, telefone, número de série, print. Procure antes de cada
   commit (`git diff --cached`).

## A Conferência final

Depois de tudo pronto, com os testes escritos, e antes de publicar. Numa mudança grande (mais de 500 linhas de código), **todas**: o `tools/check.py` e o
GitHub recusam a publicação sem o resultado de cada uma. Numa correção pequena, só as que têm a ver com ela, sem precisar escrever.

Abra cada skill e siga até o fim; nada é dado por bom sem olhar. O que ela achar, conserte na hora, com o teste, e confira o mesmo caso nos outros módulos.

| Conferência | O que se olha |
|---|---|
| `design-critique` | as telas novas e as que mudaram, em foto, no celular e no computador, no claro e no escuro, com a casa cheia e a vazia (é do plugin Design; sem ele, olhe cada foto como quem vê a tela pela primeira vez) |
| `ui-standards` | cada tela, janela e botão no padrão, igual aos outros módulos; com uma opção desligada, nada dela sobra |
| `compare-screens` | nenhuma outra tela mudou sem querer |
| `text-review` | os textos novos, lidos por quem não conhece o código (e a `ui-writing`) |
| `ai-standards` | o que a tela faz, a IA também faz, com a mesma regra |
| `data` | o que a casa já tem guardado continua abrindo, e vai no backup, no Exportar e no Importar |
| `security` | quem pode ver e mudar cada coisa nova, e o que vem de fora |
| `self-hosted` | tudo funciona com e sem o Home Assistant, e nada dele é fixo |
| `fixed-values` | nenhum preço, prazo ou endereço preso no código, e tudo o que vem de fora tem quem vigie (e a `live-tables` e a `watched`) |
| `testing` | cada conserto com o seu teste, e a bateria inteira do módulo |
| `code-review` | o diff inteiro, com a `code-standards`, e o mesmo caso nos outros sete módulos |
| `docs` | o manual inteiro do módulo relido: os textos, as imagens, o README, a documentação técnica e as regras |

O resultado vai no texto do último commit, uma linha para cada, com o que se olhou e o que se achou. Não era o caso? Diga por quê. O repositório é público:
de uma falha de segurança, só que foi consertada.

```
Conferência compare-screens: as telas dos outros sete iguais; no InventarIA, um botão tinha descido, consertado
Conferência self-hosted: não era o caso, nada aqui lê o Home Assistant
```

A última é esta skill: a versão, as novidades, a publicação e a conferência de que chegou (com a `ci-failures`). Conte a quem pediu o que cada uma achou.

## O commit

Em português, com o app e a versão no título. **O motivo vai no texto do commit**, com as suas palavras: o que se pediu,
o que mudou e os nomes das funções e dos arquivos. É ali que a próxima IA vai procurar o porquê. O repositório é público: nenhuma
conversa, nome ou dado de verdade entra ali.

```
ResolvIA 2.94.0: a lista abre no último filtro usado

Antes era preciso escolher o filtro de novo a cada vez. Ele fica no aparelho
(`_guardarFiltro` do `rooms.js`), por lista. Sem lista escolhida, abre como antes.
```

Os gerados e as cópias de `shared/` não vão para o git: o `tools/build.py` os refaz.

## Publicar

1. `python3 tools/publish.py`, em segundo plano: confere o que faria a publicação parar, manda o commit para o `release`, espera e diz numa linha o que saiu ou o que falhou. Com um PR,
   `--pr texto.md` (a 1ª linha é o título). Ele faz os passos 2 e 3; à mão, é o `git push origin HEAD:release`, sem force. O ramo some sozinho no fim.
2. O GitHub (`.github/workflows/release.yml`) testa só os apps que mudaram, monta a imagem dos que têm versão nova para os dois
   processadores, liga cada uma como o Home Assistant liga, guarda no registro e só então leva o `main` até o commit. Assim a versão
   nunca aparece antes de dar para instalar. Mudou o app e não subiu a versão: a imagem não é montada outra vez.
3. Confira: `git fetch` e `git status -sb` (sem «ahead»). Se o `main` não andou, a ação diz por quê: conserte e mande de novo.
   Um commit que muda `.github/workflows/` o GitHub não deixa a ação levar. Depois dos testes, monte as imagens num ramo à parte (`git push origin
   HEAD:images` e `gh workflow run release.yml --ref images`) e só com elas prontas faça `git push origin HEAD:main`. Nunca o contrário: a loja lê o
   `main` e ofereceria uma versão que ainda não existe.
   Ela disse «O pacote … ainda não é público»? Quem administra a organização abre o pacote no GitHub (Packages › o pacote › Package settings › Change
   visibility › Public), e a ação roda de novo.
4. Terminou um app, publique: não segure um pronto à espera dos outros. Dá para publicar antes de os testes do GitHub
   terminarem; depois, confira.
5. O site, a demonstração e os aplicativos saem sozinhos logo depois, por outras ações: a skill `self-hosted`.

O `config.yaml` diz também o Home Assistant mais velho em que o app funciona inteiro (`homeassistant: "2025.8.0"`, o primeiro em que a
IA lê foto e PDF), igual nos 8 e na Instalação do `README.md`: num mais velho, a loja não oferece o app. Nenhum outro arquivo do
repositório pode se chamar `config` com o fim `.yaml`, `.yml` ou `.json`: o Home Assistant acharia que é um app.

## Contar o que mudou

Curto, em português: o que mudou, a versão, se está publicado e o caminho para atualizar: **Configurações › Aplicativos › Loja de
aplicativos › ⋮ › Verificar atualizações › [app] › Atualizar**. Sem o Home Assistant, o **Atualizar** do manual do CorrerIA. O que ficou sem
fazer ou sem testar, diga.

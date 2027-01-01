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

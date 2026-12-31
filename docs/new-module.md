# <img src="../apps/correria/docs/icons/package.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;Criar um app novo

O app novo nasce parecido com os outros: a pessoa que usa um já sabe usar o outro. O modelo é o **OdisseIA** (Python e Lit, o menor
dos 8). Antes de tudo, combine o nome, a cor, o ícone e quem abre (todos ou só quem administra).

`<app>` é o nome da pasta, em minúsculas e sem acento. Ele e o `slug` **nunca mais mudam**: a casa perderia os dados.

## <img src="../apps/correria/docs/icons/folder.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;1. A pasta `apps/<app>/`

| Arquivo | O que pôr |
|---|---|
| `config.yaml` | nome, `slug`, `version: "0.1.0"`, `image`, ícone da barra lateral, `panel_admin: false`, `homeassistant` igual ao dos outros |
| `Dockerfile`, `apparmor.txt` | os do modelo, com as pastas que este app abre |
| `app/server.py` | só liga: as rotas em `routes`, as regras em `services`, o que se guarda em `data` (a regra `code.md`) |
| `web/` | a tela em partes: `core`, `api`, `helpers`, `components`, `screens`, `styles`, o `page.html`, o `opening.html` (a logo animada da abertura), o `main.js` e o `order.json` do CSS, com o que já existe em `shared/web/parts` (o [screens-lit.md](technical/screens-lit.md)) |
| `tests/run.sh`, `tests/e2e/run.sh`, `tests/README.md` | os testes, com uma casa inventada |
| `README.md`, `DOCS.md`, `CHANGELOG.md`, `icon.png`, `logo.png` | o que o app tem, o manual, as mudanças, as imagens |
| `AGENTS.md`, `CLAUDE.md` | até 16 KB, com as partes do modelo; o segundo tem uma linha só, que chama o primeiro |
| `docs/rules/` | `ui.md`, `data.md`, `integrations.md`. As pastas são as do [structure.md](technical/structure.md): nada de lista de arquivos |

## <img src="../apps/correria/docs/icons/package.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;2. O que já vem pronto de `shared/`

Ponha o app no `shared/manifest.json` (`folders` e `files`) e rode `python3 tools/build.py <app>`. Não escreva de novo: quem abre e quem administra
(`access_control`, `admin_only`), o banco (`database`), a Memória da IA, o Uso da IA, a Central das chaves, a fala, o PDF, as fontes, as caixas de seleção, o
teclado, o Voltar, a régua das telas e o pé das janelas.

## <img src="../apps/correria/docs/icons/circle-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;3. O mínimo de todo app

- **Agora**, **Mais**, **Configurações** (com a aba **Dados**), **Sobre**, **Vamos começar**: a skill `ui-standards`.
- **Usar IA**, **Conversa**, **Falar**, **Memória da IA**, **Uso da IA** e as ferramentas: a skill `ai-standards`.
- O `share/<app>/integracao.json` e o `share/<app>/correria.json`: o `contract.md` da mesma skill.
- Exportar, Backup, Importar, Versões e Começar do zero: a skill `data`.
- Funciona sem o Home Assistant: a skill `self-hosted`.

## <img src="../apps/correria/docs/icons/handshake.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;4. Ligar aos outros

- **As ferramentas**: `tools/build.py` (`STEPS`), `tools/ci_plan.py` (`NAMES`, `UNIT`, `VISUAL`), `tools/style.py` (`SCREEN_LIST`).
- **O CorrerIA**, em `apps/correria/app/`: `integrations/apps.py` (a descrição e as palavras), `services/search_apps.py`, `board/` (os quadros),
  `services/round_catalog.py` e `integrations/mcp_client.py` (`RESERVED`). O `apparmor.txt` dele só muda se for ler um arquivo novo da pasta share.
- **O site**: `site/compose.yml`, `site/app/lib/addresses.js`, `site/app/www/icons.js` e a demonstração (`site/demo/`).
- **A lista dos apps**: o `AGENTS.md` da raiz e o `README.md`.
- Procure se faltou algum: `grep -rln odisseia apps/correria/app site shared tools .github`.

## <img src="../apps/correria/docs/icons/check-check.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;5. Antes de publicar

`python3 tools/check.py`, os testes, o `/code-review` e a skill `release`. A imagem nova nasce fechada no GitHub: quem administra a organização abre o pacote uma vez
(Packages › o pacote › Package settings › Change visibility › Public).

## <img src="../apps/correria/docs/icons/package.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Um extra, que não é um módulo

Um programa de terceiro que a casa instala à parte, como o `extras/mcp-brasil`. Ele não entra na lista dos módulos nem nas contas deles.

- A pasta é `extras/<nome>/`, com o `config.yaml`, o `Dockerfile`, o `apparmor.txt`, os testes e o manual (`DOCS.md`), escrito ali mesmo. O código de terceiro vem do pacote dele, com a versão e o
  resumo de cada arquivo, e nunca é copiado para cá.
- O nome entra no `EXTRAS` do `tools/ci_plan.py` (a imagem e os testes), no `EXTRAS` do `apps/correria/app/integrations/mcp_extras.py` (o CorrerIA o acha), no `site/compose.yml`, com um perfil só
  dele, e no `THIRD_PARTY_NOTICES.md`.
- **A primeira imagem sai antes de o `main` ter a pasta**: a loja lê o `main`. Leve o commit a um ramo, rode a ação **CorrerIA - Release** nele, abra o pacote no GitHub e rode de novo.

---
name: watched
description: Use quando perguntarem quem vigia o que vem de fora, se falta pôr algum robô, o que o Dependabot olha, ou o que uma pessoa precisa rever de tempos em tempos; ao pôr um pacote, um Dockerfile, uma cópia de programa ou uma tabela nova; e quando o `tools/check.py` reprovar em «vigia». Mostra tudo numa lista e diz onde ligar o que ficou sem ninguém.
---

# Quem vigia o que vem de fora

```
python3 tools/watched.py --list    tudo, com quem vigia cada um
python3 tools/watched.py           só o que está sem ninguém
```

Ao responder a quem perguntou, mostre a tabela curta: quantos de cada tipo, o que ficou sem ninguém e o que depende de uma pessoa. O programa lê os arquivos de verdade; não responda de memória.

| O que é | Quem vigia | Onde ligar o que falta |
|---|---|---|
| **Pacotes**: Dockerfile, compose, package.json, requirements, Gradle, ações do GitHub | o Dependabot, todo mês, com um pedido de mudança | uma linha no `.github/dependabot.yml`: o tipo e a pasta |
| **Versões nas ações**: o Python, o Node e o Gradle | o `tools/watched.py`: têm de ser os das imagens e do Android, que o Dependabot troca | a versão nova na ação (`.github/`); a base nova do Home Assistant, em `BASE_NODE` (`tools/watched.py`) |
| **Cópias feitas à mão**: o Lit | o Dependabot, pela versão no `package.json` | o pacote no `package.json`, a cópia em `COPIES` (`tools/watched.py`) e um teste que compare as duas versões, como o `shared/tests/test_lit_version.py` |
| **Tabelas** (`shared/tables`) | o robô do repositório `.github`, que confere e abre uma issue | a skill `live-tables`: a leitura da fonte, a página na vigia (`watch.py`) ou o nome em `BY_HAND` (`update.py`), quando nenhum robô consegue ler |
| **O que não cabe numa tabela** | uma issue por ano | `REVIEWS`, no `update.py`: o título, o dia e o que fazer |

- Prefira sempre o robô que lê a fonte. O lembrete é para quando a página não deixa um robô entrar ou não existe.
- Só abrir os endereços de uma tabela não conta: diz que a página existe, não que o escrito nela continua certo.
- Um valor de fora que ainda está no código não aparece aqui. Quem acha é a skill `fixed-values`.

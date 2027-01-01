---
name: small-reads
description: Use antes de procurar ou abrir arquivos para consertar, mudar ou entender qualquer coisa neste repositório, e quando pedirem para economizar tokens, gastar menos limite ou "não ler tudo". Diz como achar o lugar certo com poucas leituras pequenas, quanto se pode ler por item e quando parar de procurar.
---

# Ler pouco e achar certo

São mais de 4 mil arquivos. Uma palavra comum, procurada solta num módulo, traz 100 mil letras; um arquivo de tela inteiro, 26 mil. **E tudo o que se lê é relido a cada passo, até a
conversa acabar.** O `tools/peek.py` responde o mesmo com 1 a 10 mil.

## O caminho, nesta ordem

1. **Pense antes de procurar**: qual módulo, qual tela ou ferramenta, qual palavra só existe ali? O texto que a pessoa vê na tela é a melhor: ele aparece uma vez.
2. **Onde está**: `python3 tools/peek.py apps/<módulo> <palavra>`. Não sabe o módulo? `python3 tools/code_map.py`.
3. **O índice do arquivo**, se ele é grande: `python3 tools/peek.py <arquivo>`.
4. **Só as funções do assunto**: `python3 tools/peek.py <arquivo> <palavra>`, ou as linhas, `<arquivo> 120-180`.
5. **Quem chama**, só se a mudança altera o que a função recebe ou devolve: o passo 2 com o nome dela.
6. **O teste**: `python3 tools/peek.py --tests apps/<módulo> <função>`. Abra um, o mais parecido com o que vai escrever.

Achou? Conserte. Não leia o resto «para entender melhor».

## Quanto se pode ler

| Para | Até |
|---|---|
| Um conserto pequeno | 3 procuras e 5 pedaços |
| Um item que passa pela tela e pelo servidor | 5 procuras e 10 pedaços |
| Uma skill ou uma regra | só a do assunto, uma vez por conversa |

Passou disso e ainda não sabe onde mexer? **Pare e diga o que já sabe**, em três linhas, e pergunte. Procurar mais raramente resolve o que a pessoa responde numa frase.

## Nunca

- Um arquivo inteiro com mais de 300 linhas, o `CHANGELOG.md`, o `DOCS.md`, o que é gerado (`www/`, `preview/`) e a cópia de `shared/` dentro de um módulo.
- A mesma coisa duas vezes: o que você acabou de editar já está na conversa.
- `grep -r` sem pasta e sem `| head -n 30`; `git diff` e `git log` sem `--stat` ou `-n` antes.
- Os oito módulos para conferir «o mesmo caso»: uma procura por módulo, com a palavra que o erro tem, e só abre onde apareceu.
- A bateria de testes inteira: o GitHub roda. Aqui, só o teste do que mudou, com a saída num arquivo e as últimas 20 linhas na conversa.

## Quando o trabalho é ler tudo

Uma revisão linha por linha é outra coisa: um módulo por conversa, em pedaços de 300 linhas, com a lista do que já foi lido num arquivo. Diga antes à pessoa que gasta muito. No fim
do módulo, a skill `handoff`.

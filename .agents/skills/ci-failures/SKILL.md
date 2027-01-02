---
name: ci-failures
description: Use quando uma rodada de testes do GitHub falhou, quando pedirem "olha a bateria", "por que falhou no GitHub" ou "zera os avisos do GitHub", e depois de toda publicação grande. Diz como ler todas as falhas numa saída curta, separar defeito de verdade de teste velho e de máquina lenta, e o que nunca fazer para deixar verde.
context: fork
agent: investigator
---

# Ler uma rodada do GitHub

Quem abre esta skill lê, separa e devolve; quem conserta é a conversa que pediu. Devolva, por causa: o que falhou, de que tipo é (a tabela abaixo), o `arquivo:linha`, o conserto e o que não deu
para saber.

```
python3 tools/ci_failures.py               # a última rodada dos testes no main
python3 tools/ci_failures.py <rodada>      # uma pelo número
python3 tools/ci_failures.py --wait        # espera acabar; rode em segundo plano
```

A saída junta por causa: a mesma linha que derrubou 15 testes aparece uma vez. «PAROU NO MEIO» é uma parte que o GitHub parou (um teste que nunca acaba, por exemplo): as falhas dela só
aparecem depois do conserto. O registro inteiro fica na pasta que ela diz; abra só quando a causa não estiver clara. Não baixe
registro à mão nem procure com `grep` antes disso.

## De que tipo é cada uma

| Sinal | O que é | O que fazer |
|---|---|---|
| A tela ou o servidor fez outra coisa | defeito | consertar o programa; o teste fica |
| O texto, a cor ou a ordem mudou de propósito | teste velho | comparar com a variável ou com a tabela, nunca com o número novo escrito à mão |
| Tempo esgotado, conexão recusada, passou na outra parte | máquina lenta | esperar o que o teste precisa (o elemento, o arquivo), nunca um `sleep` maior |
| «maximum execution time», e a parte sem registro | a máquina do GitHub travou | nada: o `tools/publish.py` manda a parte de novo, uma vez. Se travar outra vez, é o teste |
| Só no Firefox ou no WebKit | defeito daquele navegador | a skill `ui-standards`, `reference/browsers.md` |
| Uma lista ganhou um item | teste que conta tudo | pôr o item; se já é a terceira vez, conferir só o que interessa |
| Muitas partes, a mesma causa | uma mudança em `shared/` | consertar uma vez, na fonte |

Repita aqui só o teste que falhou. Se passa aqui e falha lá, é tempo, fuso, letra maiúscula em nome de arquivo ou permissão: não é «coisa do GitHub».

## Nunca

- Pular um teste, baixar o mínimo de cobertura ou aumentar uma base para passar.
- Rodar de novo até dar certo sem saber por quê. Duas falhas iguais em rodadas diferentes são um defeito.
- Mandar uma rodada inteira para conferir um conserto pequeno. Várias mudanças seguidas pedem uma rodada só, no fim.

## Os outros avisos

Segurança: `gh api "repos/CorrerIA-Code/CorrerIA/code-scanning/alerts?state=open&per_page=100"`. Qualidade: `…/code-quality/findings?state=open&per_page=100`. Os dois ficam em zero: conserte no código e dispense só o
que não é caso, com o motivo. Pedido do Dependabot: suba a versão no nosso lado e deixe o pedido se fechar.

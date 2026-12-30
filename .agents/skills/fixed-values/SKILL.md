---
name: fixed-values
description: Use quando pedirem para procurar coisas fixas no código, saber o que pode mudar por fora e quebrar nas casas, ou fazer a varredura antes de uma versão grande ou na virada do ano; e ao revisar um código novo que traz endereço, preço, limite, prazo, lei, lista de nomes ou frase de outro serviço. Diz como listar tudo com o programa, o que conta e o que não conta, e como entregar.
context: fork
agent: investigator
---

# Varrer o que está fixo

A pergunta de cada linha: **se alguém de fora mudar isto amanhã, 2 mil casas precisam de uma versão nova?** De fora é o governo, um banco, uma loja, o Google, uma IA, o Home
Assistant, um site. Onde o valor deve morar está na skill `code-standards` («O que alguém de fora decide não mora no código»); como pôr numa tabela, na `live-tables`.

## O programa

```
python3 tools/fixed_values.py                      # quantos há em cada módulo
python3 tools/fixed_values.py gerencia             # os suspeitos: endereço, data, preço, limite, frase dos outros
python3 tools/fixed_values.py gerencia --all       # todas as constantes, para a leitura completa
python3 tools/fixed_values.py --since <commit>     # só o que mudou desde uma versão
```

Leva uns 30 segundos e não guarda nada. Além das constantes, ele mostra o que está no meio do código: `corte` (`[:50]`, `slice(0, 50)`, `length > 8`), `prazo` (dias, horas e esperas) e
`nomes` (listas de nomes). A prova dele é o `shared/tests/test_fixed_values.py`, com as linhas já achadas à mão: achou um caso que ele não mostrou, ponha a linha lá e ensine o programa. `manual` são os `docs/topics`; `instalação`, as versões do `config.yaml`, dos Dockerfile, do Android e das ações do GitHub.

## Qual varredura

| Pedido | O que ler |
|---|---|
| Revisar um código novo, uma leva | `--since` com o commit da última publicação |
| «Tem mais alguma coisa fixa?» | os suspeitos de todos os módulos, um módulo por vez |
| Antes de uma versão grande ou na virada do ano | `--all`, sem pular arquivo; o que pesa é ano, imposto, feriado e preço |

Leia a saída inteira de um módulo antes do seguinte. Não procure por palavra no código: o que se acha assim é só o que já se imaginava.

## Como julgar

**É de fora:** endereço e nome de campo de outro serviço · preço, plano grátis, limite, validade · lei, imposto, prazo, feriado, tabela do governo · nome de banco, loja, streaming,
modelo de IA · frase que se procura na resposta, no aviso ou na página de outro · código e versão de aplicativo · passo de menu do site de outro · versão mínima exigida por uma loja.

**É de cada casa**, e não pode estar no código nem em tabela: endereço, domínio, cidade, fuso, chave, nome de pessoa ou de aparelho, banco e loja de alguém. Vira um campo na tela. Também o que supõe o
Brasil: o 55 do telefone, o fuso de São Paulo, o país e o idioma de uma busca.

**Achou um caso, procure o mesmo nos oito módulos, no site e no Android** antes de entregar: o achado diz todos os lugares, não só o primeiro.

**É escolha nossa:** tamanho de fila, espera, quantos cabem na tela, tamanho de letra, nome de arquivo e de campo nosso, limite que protege o servidor. Um limite nosso igual ao de outro
serviço (o tamanho de mensagem do Telegram) é de fora.

**Já está resolvido:** o que está em `shared/tables/*.json`, o que o código só usa de reserva quando a tabela não veio, e o domínio que confere um endereço da tabela (é segurança: fica no código).

Confirme cada «de fora» abrindo o trecho. Na dúvida se mudou, confira na página oficial, nunca de memória.

## O que não aparece no programa

- Os textos dos pedidos para a IA que citam lei, preço, data ou nome de produto.
- O que está escrito igual em mais de um módulo: `git grep` do valor.
- O manual com um número que a tela já mostra: ele diz onde ver, não o número.

## Entregar

Uma tabela, do mais grave ao menos: código (`F01`…), módulo, o que está fixo e o valor de hoje, quem muda e de quanto em quanto tempo, o que acontece nas casas, como resolver e onde
(`arquivo:linha`). Gravidade: **A** fica errado sem ninguém ver, ou mexe com dinheiro, remédio, segurança ou acesso; **B** para de funcionar, mas a pessoa vê; **C** só fica velho.

Como resolver, nesta ordem: **tirar**, se ninguém precisa do valor (o número escrito só para explicar) · **automático**, da própria fonte · **tabela** com robô que lê · **tabela** com robô que vigia · **na tela**. Diga quantas linhas leu em cada módulo e o que ficou sem ver.

**Quem escolhe o que entra é a pessoa**, caso a caso. Não conserte na mesma passada, e não repita um código que ela já recusou.

## Gastar menos

Um ajudante só, com o modelo mais barato que dê conta, lê a saída do programa e abre só os trechos em dúvida. Não mande vários ajudantes reler o repositório: a lista já é o repositório.

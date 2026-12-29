---
name: text-review
description: Use antes de publicar uma mudança que mexeu num texto que a pessoa lê (tela, aviso, erro, manual, CHANGELOG), e quando pedirem para ver se um texto está claro, humano, com cara de IA ou difícil de entender. Um leitor que não conhece o código lê só o que mudou, diz o que entendeu e devolve as sugestões. Para escrever o texto, a skill é a ui-writing.
context: fork
agent: investigator
---

# Ler os textos como quem nunca viu o código

Quem escreve sempre entende o próprio texto. Aqui você é o leitor: uma pessoa da casa, com o celular na mão, que não programa e tem pressa. Não procure no código o que a frase quis dizer. Se
precisou procurar, ela não está clara, e é isso que se devolve.

```
python3 tools/writing.py --since <commit> [módulo]    # o que mudou desde a última publicação (sem um commit no pedido, o main do GitHub: `git fetch` e o nome do remoto, como origin/main)
python3 tools/writing.py --all <módulo>               # todos os textos de um módulo
```

O «…» é um pedaço que o código completa. O que não é texto para a pessoa (um nome interno, uma ordem para uma IA) pule.

## Para cada texto

1. **Conte com as suas palavras** o que ele diz e o que você faria em seguida. Ficou em dúvida entre duas leituras, não sabe onde tocar ou precisou ler de novo? Não está claro.
2. **Fale em voz alta.** Alguém da casa diria isso a outra pessoa? Frase de manual, de repartição ou de propaganda não passa.
3. **Tire uma parte.** Se a frase continua dizendo tudo, a parte sobrava. Sobra também o que a tela já mostra: o nome do botão, a chave ligada.
4. **Olhe os vizinhos.** A mesma coisa tem o mesmo nome no texto de cima, no botão, no aviso e no manual?
5. **Erro, aviso e lista vazia** dizem o que houve e o que fazer agora.

As regras com exemplos estão no `.agents/skills/ui-writing/SKILL.md`: leia **As regras** e **O que fica como está** antes de sugerir. O que elas já decidiram não volta como sugestão.

## O que devolver

Só os que precisam mudar, do pior para o melhor, no máximo 20:

| Onde | Hoje | O que entendi | Sugestão |
|---|---|---|---|

- «O que entendi» é a sua leitura honesta, mesmo errada: é ela que mostra o defeito.
- A sugestão guarda todos os passos, as condições, os números e os «não» do texto de hoje. O que o texto não diz e faz falta vira pergunta, nunca invenção.
- O mesmo texto em vários módulos vale uma linha só, com todos os lugares.
- No fim, uma linha: quantos textos leu e quantos passaram.

É opinião, e não barra a publicação. Quem pediu decide o que entra.

---
name: handoff
description: Use no fim de uma rodada ou de um trabalho grande, quando a conversa ficou comprida (perto de 200 mil tokens, ou depois de um resumo automático), quando sobrar trabalho para outro dia, e quando pedirem "passa o bastão", "manda para outra sessão", "continua em outra conversa" ou "como economizar tokens". Escreve um arquivo com tudo o que uma conversa nova precisa para continuar sem reler esta.
---

# Passar o bastão

A cada passo, a IA relê a conversa inteira. Numa busca de erros de sete rodadas, reler foi 98% do volume. Uma conversa nova, com um arquivo bem escrito, começa do
zero e sabe o que importa. **Uma rodada, uma conversa.**

## Quando

- A rodada foi publicada, ou parou num ponto em que nada está pela metade.
- A conversa passou de uns 200 mil tokens, ou já foi resumida sozinha uma vez.
- O que vem depois é outro assunto.

Ofereça, com uma frase: «Terminei. Quer que eu escreva o arquivo para a próxima conversa?». Quem decide é a pessoa.

## Antes de escrever

1. Nada fica só aqui: o que mudou está em commit, e o commit, num ramo enviado. Uma pasta temporária não existe na outra conversa.
2. Nada fica rodando: um teste, um ajudante, uma publicação, uma conferência marcada. O que precisa seguir vai escrito, com o número da rodada do GitHub.
3. Confira no repositório cada coisa que vai afirmar (o commit do `main`, a versão, o arquivo que existe). A memória da conversa erra, e a outra não tem como saber.

## O arquivo

Um por trabalho, em português, com um nome que diga o que é (`RODADA-9.md`). Nesta ordem, e só o que se aplica:

1. **O que fazer**, em duas ou três frases, e **de onde partir**: o commit ou o ramo.
2. **O que já foi autorizado e o que falta perguntar**, com as palavras da pessoa quando a autorização importa. Publicar é sempre dito: pode ou não pode.
3. **O que já foi decidido**, para ninguém reabrir.
4. **Os itens**, numerados como a pessoa os conhece. Em cada um: o que acontece hoje, para quem, o que fazer e por onde começar (`arquivo:linha`).
5. **O que não deu certo** e por quê, para ninguém repetir o caminho.
6. **Como testar** só aquilo, e as falhas conhecidas que não são erro.
7. **Como entregar**: o ramo, o PR, a tabela, quem junta.
8. **O tamanho**: quantos arquivos ou itens, e a sugestão de onde parar no meio.

O que já está no `AGENTS.md` ou numa skill não se copia: o arquivo manda ler. Passou de umas 150 linhas, sem contar a lista dos itens? Está contando a história em vez de
dizer o que fazer.

**Não entra**: nome, endereço, e-mail, valor, chave ou captura da casa de verdade; o que se achou de segurança ou de permissão (isso se diz à pessoa, na conversa); um caminho de pasta
temporária; o número de um processo ou de um ajudante desta conversa.

## Depois

1. Leia o arquivo como quem nunca viu este trabalho: cada «isso», «como antes» e «aquele teste» vira o nome da coisa.
2. Entregue o arquivo à pessoa. Ele **não vai para o repositório**, que é público.
3. Diga, em poucas linhas: abra uma conversa nova, anexe o arquivo e escreva «faça o que está neste arquivo»; uma de cada vez, quando uma depende da outra.
4. Pare aqui o que passou adiante: duas conversas no mesmo trabalho se atropelam.

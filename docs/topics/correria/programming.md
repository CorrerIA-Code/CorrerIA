## <img src="../../../apps/correria/docs/icons/calendar-clock.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Programar

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/programar.webp" width="260" alt="O Programar"></p>

Os pedidos de programação vão para o Claude Code, o Antigravity ou o Codex do seu computador, com a conta que já está neles. Só quem administra usa. O computador precisa estar ligado.

1. No computador dos projetos, instale o [Python](https://www.python.org/downloads/), versão 3.10 ou mais nova, e o git.
2. Abra o CorrerIA nele, vá em **Configurações › Integrações › Programar** e toque em **Baixar o ajudante**.
3. Dê dois cliques no arquivo baixado e escolha a pasta dos seus projetos. O arquivo vale uma vez, por 15 minutos.
4. Diga se o ajudante abre junto com o Windows.

O **Endereço do CorrerIA para o computador** já vem preenchido. É o ajudante que chama o CorrerIA: não há porta para abrir no computador. Cada programa precisa estar instalado e com a sua conta (`claude auth login`, `agy` ou `codex login`); a tela diz o que falta. O limite de cada um aparece no computador, em **Mais › Programar**. Se a tela disser que não conseguiu ler o limite, atualize o programa: os pedidos continuam funcionando.

**Pedir**: na **Conversa**, «no projeto Loja, corrige o total do carrinho» espera o seu **Sim**. Em **Mais › Programar**, escolha o projeto, quem faz e escreva. **Com mais limite** escolhe o programa com mais folga. Cada projeto faz um pedido por vez.

**O que espera o Sim**:

- No Claude Code: enviar ao GitHub, apagar, publicar, mexer no computador, falar com a internet, ler arquivos de chaves, mudar arquivos fora do projeto e usar outros serviços. A pergunta aparece no pedido e no celular. Sem resposta em 2 horas, vale o Não. Uma ação que o ajudante não conhece é recusada, sem perguntar, e aparece nos passos do pedido.
- No Antigravity e no Codex: eles não perguntam no meio e podem apagar arquivos do projeto. O envio ao GitHub fica fechado até o fim.
- Um programa do próprio projeto, como os testes, roda sem perguntar e pode fazer qualquer coisa no computador. **Ligue só projetos em que você confia.**

No fim, o CorrerIA pergunta se pode enviar ao GitHub. **Ver o que mudou** mostra os arquivos e as linhas. O pedido para sozinho depois de 3 horas.

O ajudante fica na pasta `.correria-ajudante` da sua conta. Para trocar as pastas ou desligar:

```
python %USERPROFILE%\.correria-ajudante\ajudante.py --pastas
python %USERPROFILE%\.correria-ajudante\ajudante.py --desligar
```

A lixeira ao lado do computador, no CorrerIA, tira a autorização dele. O código fica no computador: para o CorrerIA vão os passos, o texto final e as linhas que mudaram. Todos os pedidos ficam até você apagar: **Ver os anteriores** mostra os mais velhos, e **Ver os passos**, tudo o que o programa fez. O que parece senha vai trocado por ••••.

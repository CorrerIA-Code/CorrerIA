## <img src="../../../apps/correria/docs/icons/eye.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Páginas vigiadas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/watched-pages.webp" width="260" alt="As Páginas vigiadas"></p>

O CorrerIA confere uma página da internet e avisa no celular quando ela muda: o preço de um produto, um edital, a volta de um item ao estoque. Não precisa de chave nem de IA.

Para ligar, abra **Mais › Configurações › Integrações › Vigiar páginas**, ligue **Avisar quando uma página mudar** e escolha **Quem recebe**. O **Testar no meu celular** mostra como o aviso chega.

Para pôr uma página:

1. Abra **Mais › Páginas vigiadas** e toque em **Vigiar página**.
2. Cole o link. O **Nome** é opcional: sem ele, vale o título da página.
3. Em **O que olhar**, escreva o que interessa. Vazio, vale todo o texto.
4. Escolha **Uma vez por dia** ou **De 6 em 6 horas** e toque em **Adicionar**. O CorrerIA abre a página na hora e diz o que achou.

Pela Conversa, mande o link: «avisa quando o preço disto mudar», «me avisa quando abrirem as inscrições», «para de vigiar a cafeteira». A Conversa só aceita um link que você mandou ou que apareceu numa resposta. No WhatsApp, a IA não abre páginas.

| O que olhar | Quando avisa |
|---|---|
| «o preço» | o preço do produto mudou, apareceu ou saiu. A parcela, o preço riscado e o dos outros produtos não contam |
| «o preço do plano anual» | mudou o preço que está junto dessas palavras |
| «o estoque» | esgotou ou voltou |
| «inscrições abertas», «gabarito» | mudou, apareceu ou saiu o trecho que tem essas palavras |
| vazio | mudou qualquer texto do meio da página |

- **O que não é mudança**: a data, a hora, o contador de visitas, o menu, o rodapé, o anúncio e o que o site troca a cada visita. Se é uma data que interessa, escreva em **O que olhar**: «inscrições», «prova».
- **O aviso** traz o nome, o que mudou e o link. É no máximo um por dia para cada página, e nunca de madrugada. A mudança que veio depois do aviso fica na lista e avisa no dia seguinte.
- **O que mudou**, em cada página, guarda as últimas 10 mudanças, com o de antes e o de agora. **Conferir agora** confere na hora. A lixeira tira da lista, com o **Desfazer**.
- **A IA** só escreve em uma frase o que mudou, quando **O que olhar** está vazio ou tem outras palavras. Com ela desligada, o aviso mostra o trecho novo.
- **O site que só aparece num navegador** precisa do [Leitor de página](#leitor-de-página). Cada leitura dessas conta no limite por dia dele.
- **O site que não deixa**: o CorrerIA respeita o `robots.txt`, não passa por verificação de robô e não entra em conta. A página que recusa diz isso na lista, e depois de 3 dias ele para de tentar. A que não abre, depois de 15. **Conferir agora** tenta outra vez.
- **Uma IA conectada**, como o Claude, também pode pedir. A página entra em **Para conferir**, sem ser aberta. Veja se o link é o que você quer e toque em **Vigiar**.
- Da página fica guardado só o que serve para comparar. A lista vai no Exportar e no backup, e sai no **Começar do zero**.

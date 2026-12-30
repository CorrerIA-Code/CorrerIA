## <img src="../../../apps/correria/docs/icons/radio.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Rádio

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/radio.webp" width="260" alt="A tela Rádio"> <img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/radio-card.webp" width="260" alt="O cartão Rádio"></p>

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/docs/radio-tela.webp" width="620" alt="A Rádio na Tela cheia"></p>

As estações do mundo todo que tocam na internet, na própria tela ou nas caixas de som da casa. A lista é a do [Radio Browser](https://www.radio-browser.info), aberta e feita por voluntários: sem conta e sem chave.

1. Em **Mais › Configurações › Integrações › Rádio**, ligue **Usar a rádio**.
2. Abra **Mais › Rádio**. Em **Procurar**, escreva o nome, a cidade ou o gênero, como «jazz» ou «Curitiba». As do Brasil vêm primeiro.
3. Em **Onde tocar**, escolha **Nesta tela** ou uma caixa de som. Cada aparelho lembra a escolha.
4. Toque no botão de tocar da estação. O coração guarda nas **Favoritas**, que são da casa toda.

- **O volume e o parar** ficam em **Onde tocar**, com uma linha para cada lugar em que a rádio toca.
- **Nesta tela**, a rádio continua quando você muda de tela. No alto da Conversa, a linha «Tocando …» volta para ela.
- **As caixas de som** são as do Home Assistant que tocam um endereço, as mesmas do **Falar nas caixas da casa**, menos as Alexas. Sem o Home Assistant, a rádio toca só na tela.
- **Na Tela cheia**, o botão **Rádio** no alto do painel abre a rádio no lugar da Conversa. É um som de cada vez: a rádio cala o YouTube e o Spotify desta tela, e eles calam a rádio.
- **Pela IA**: «toca a rádio tal na cozinha», «procura uma rádio de samba», «abaixa a rádio para 20», «para a rádio». Vale na Conversa, no WhatsApp, no Telegram e no conector MCP. Com «na tela», toca na Tela cheia que estiver aberta.

### Se não tocar

| O que aparece | O que fazer |
|---|---|
| Essa rádio está fora do ar agora | A estação não respondeu. Escolha outra ou tente mais tarde. |
| O navegador não abre essa rádio nesta página | A estação transmite sem https, e você abriu o CorrerIA por um endereço com https. Toque numa caixa de som. |
| Recarregue a página para a rádio tocar aqui | A página estava aberta desde antes de você ligar a rádio. |
| Essa rádio não pode ser aberta | O endereço dela aponta para dentro de uma rede de casa. O CorrerIA só abre o que é da internet. |

O som vai direto da estação para o navegador ou para a caixa, sem passar pelo CorrerIA. A estação vê o endereço de internet da sua casa, como em qualquer site. O Radio Browser recebe o que você procura e qual estação você pôs para tocar, sem nada que diga quem é você.

## <img src="../../../apps/inventaria/docs/icons/car.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Bens

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/bens.webp" width="260" alt="Os Bens"></p>

**Mais › Bens** guarda o que tem valor e fica fora de casa: casa, apartamento, terreno, carro, moto. O cadastro não tem cômodo nem categoria, só o **Tipo** (Imóvel, Veículo ou Outro), e o código é BEN. Um item da casa vira bem pelo **Mover**, e o contrário também.

Os bens contam no patrimônio, na busca e na Conversa, mas ficam fora dos cômodos. **Agrupar por** junta pelo **Tipo**, pela **Garantia** ou em **Nenhum**. **Selecionar › Alterar** muda o tipo e a garantia de vários.

### Tabela FIPE

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/fipe.webp" width="260" alt="A Tabela FIPE"></p>

Num **Veículo**, o editor tem o campo **Tabela FIPE**: escreva o código e o ano-modelo, como `001234-5 2020` (o código está no site da FIPE e em muitos documentos do seguro). A ficha mostra o valor do mês. **Usar este valor** troca o valor do bem, com **Desfazer**; sem esse toque, o seu continua. A consulta usa a BrasilAPI, grátis. Se ela não responde, entra uma segunda fonte aberta, a [Fipe API](https://deividfortuna.github.io/fipe/). Se nenhuma responde, aparece o último valor, com o dia em que foi lido. A FIPE é um preço médio, não uma avaliação do seu veículo.

### O carro no CronologIA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/inventaria/docs/carro.webp" width="260" alt="O Carro no CronologIA, na ficha"></p>

Com um carro de mesmo nome no CronologIA, a ficha mostra os quilômetros da última leitura, quanto ele anda por mês e as 5 manutenções que vencem primeiro. É só para ver: **Abrir no CronologIA** leva até lá.

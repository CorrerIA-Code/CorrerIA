## <img src="../../../apps/odisseia/docs/icons/clapperboard.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Streamings da casa

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/streamings.webp" width="260" alt="Os Streamings da casa"></p>

Em **Configurações › Opções › Streamings da casa**, marque os que você assina. A lista é a dos serviços do Brasil no TMDB, lida uma vez por semana: um streaming novo aparece sozinho. Sem a chave do TMDB, vale a tabela **Streamings do Brasil**, em **Mais › Configurações › Dados › Tabelas**. Com pelo menos um marcado:

- **O que ver hoje** sorteia só o que está neles, por assinatura ou de graça. O que é só para alugar ou comprar fica de fora.
- Em **Mídias**, o **Filtros** ganha **Dá para ver agora**. Jogos e livros ficam de fora.
- **Qual streaming vale este mês**, também em Mídias, mostra quantos dos filmes e das séries por ver estão em cada um, os da casa e os outros. Toque num deles para ver quais são. O preço de cada assinatura fica no GerencIA.
- **Avisar no celular** (desligado de início) manda um aviso quando um título do **Quero ver** entra num dos marcados: uma vez por título e streaming, no **Horário** escolhido, no máximo um por dia. O que já estava num streaming quando você o marcou não avisa.
- **O que vai sair** (com a chave abaixo): o título de **Quero ver** que vai sair mostra o dia, como «Netflix: sai em 5 dias». **O que ver hoje** começa pelo que sai nos próximos 7 dias. O que continua em outro streaming seu não ganha o aviso.
- **Avisar antes de sair** (desligado de início; com a chave) manda uma vez por semana o que sai nos próximos 7 dias, no mesmo **Horário** e para as mesmas pessoas.

A ficha de cada título continua mostrando todos os lugares.

**Com o GerencIA**, as assinaturas ativas de lá já vêm marcadas. Ele manda só os nomes, nunca valores, datas nem cartões. O que você marcar ou desmarcar aqui vale mais. Uma assinatura nova entra marcada sozinha, e uma cancelada sai. O OdisseIA confere a cada dez minutos.

### A chave do Movie of the Night

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/odisseia/docs/movie-night.webp" width="260" alt="O que vai sair do streaming"></p>

O TMDB diz onde o título está, e não até quando. O dia de saída vem do [Movie of the Night](https://www.movieofthenight.com), de graça:

1. Crie uma conta em [developers.movieofthenight.com](https://developers.movieofthenight.com). O plano grátis não pede cartão.
2. Copie a chave de API.
3. No OdisseIA, em **Mais › Configurações › Integrações › O que vai sair do streaming**, cole a chave e toque em **Salvar e testar**.

O OdisseIA consulta o serviço a cada 2 dias, o que cabe no plano grátis. A sua lista não vai para lá. O aviso só aparece nos streamings que o serviço acompanha no Brasil e que dizem antes o que vai sair.

# MCP Brasil

Um extra do CorrerIA. Com ele, a **Conversa** e o WhatsApp respondem com dados públicos do Brasil. Ele não tem tela: tudo se pergunta no CorrerIA.

## Ligar

1. Instale o **MCP Brasil** e toque em **Iniciar**. Ele leva até um minuto para ficar pronto.
2. No CorrerIA, abra **Mais › Configurações › MCP**.
3. Em **Outros MCPs**, na linha **MCP Brasil**, toque em **Ligar**.

De início, só quem administra usa. Para abrir aos outros, toque no lápis da linha e ligue **Liberar para a casa toda**. Na mesma janela, dá para desmarcar o que a IA não deve usar.

Sem o Home Assistant, ele se instala junto com o site: veja **O MCP Brasil** no [manual do CorrerIA](https://github.com/CorrerIA-Code/CorrerIA/blob/main/apps/correria/DOCS.md#sem-o-home-assistant).

## O que dá para perguntar

| Assunto | Por exemplo |
|---|---|
| Endereço | «de onde é o CEP 01310-100?», «que escolas e postos há perto dele?», «de que cidades é o DDD 13?» |
| Dinheiro | «quanto está o dólar?», «quanto o euro subiu este mês?», «qual é a Selic?», «quanto a poupança está rendendo?» |
| Saúde | «onde tem UPA em Santos?», «qual é o telefone da Santa Casa?», «como está a dengue na minha cidade?» |
| Datas | «em que dia cai o Carnaval de 2027?», «quais são os feriados do ano que vem?» |
| Praia | «que horas a maré sobe amanhã em Santos?» |
| Empresas e bancos | «de quem é este CNPJ?», «qual é o banco 260?» |
| Notícias e leis | «quais são as últimas notícias?», «saiu algo do salário mínimo no Diário Oficial?» |
| Curiosidades | «quantas pessoas se chamam Ana?», «quantos habitantes tem Santos?», «de quem é o livro com este ISBN?», «há queimadas no meu estado?» |

- Para a IA não ter dúvida, diga o nome: «pergunte ao MCP Brasil».
- Os feriados são os nacionais: os do estado e os da cidade não aparecem.
- Numa emergência, ligue 192. A lista de hospitais não diz se o lugar está aberto agora.

## De onde vêm os dados

Os dados são públicos e vêm de fora. Podem ter erro ou atraso: confira na fonte antes de decidir algo de saúde, de dinheiro ou de prazo.

| O quê | De quem |
|---|---|
| CEP | [Encontra CEP](https://encontracep.com.br/desenvolvedores/), com dados dos Correios, do IBGE, do INEP e do Ministério da Saúde |
| CNPJ, bancos, feriados, cotações, taxas, DDD, livros e CEP | [BrasilAPI](https://brasilapi.com.br) |
| Hospitais, UPAs, postos e farmácias | [Ministério da Saúde (CNES)](https://cnes.datasus.gov.br) |
| Dengue, zika e chikungunya | [InfoDengue](https://info.dengue.mat.br), da Fiocruz e da FGV |
| Nomes, população e PIB | [IBGE](https://servicodados.ibge.gov.br) |
| Dólar, Selic, inflação, poupança e previsões | [Banco Central](https://www.bcb.gov.br) |
| Marés | [Tábua de Marés](https://tabuamare.api.br), com as tábuas da Marinha |
| Diário Oficial da União | [Imprensa Nacional](https://www.in.gov.br) |
| Notícias | [Agência Brasil](https://agenciabrasil.ebc.com.br), [Câmara dos Deputados](https://www.camara.leg.br/noticias) e [Senado Federal](https://www12.senado.leg.br/noticias) |
| Queimadas | [INPE, Programa Queimadas](https://terrabrasilis.dpi.inpe.br) |

## O que sai da casa

- Para o serviço vai o que a consulta pede, como o CEP, o CNPJ, a cidade ou a data. Não há chave nem conta.
- O MCP Brasil só fala com os serviços da lista. Ele não abre porta para fora, não vê os dados dos módulos e não guarda o que foi perguntado.
- Ele só lê. Por isso, a resposta vem sem pedir o **Sim**.

## Quanto ocupa

Uns 150 MB no disco e uns 130 MB de memória. Cada pergunta busca o dado na hora.

## Se algo não funcionar

- **A linha MCP Brasil não aparece no CorrerIA**: confira se ele está ligado, espere um minuto e abra a aba **MCP** de novo.
- **«Não consegui chegar no endereço»**, na linha dele: o MCP Brasil está desligado. Ligue e toque em **Tentar de novo**.
- **A IA diz que o serviço não respondeu**: o site de onde vem aquele dado está fora do ar. Pergunte mais tarde.

## Quem fez

O programa por dentro é o [mcp-brasil](https://github.com/Mcp-Brasil/mcp-brasil), de código aberto, com a licença MIT (© MCP Brasil e contribuidores). Ele não é do governo, e nem
ele nem o CorrerIA falam em nome dos serviços acima. Vale a [política de uso](https://github.com/Mcp-Brasil/mcp-brasil/blob/main/ACCEPTABLE_USE.md) dele, e a origem de cada dado está no
[SOURCES.md](https://github.com/Mcp-Brasil/mcp-brasil/blob/main/SOURCES.md).

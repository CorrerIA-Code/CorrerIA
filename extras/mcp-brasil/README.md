<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/extras/mcp-brasil/icon.png" width="112" alt=""></p>

<h1 align="center">MCP Brasil</h1>

<p align="center">Um extra do CorrerIA: a Conversa e o WhatsApp respondem com dados públicos do Brasil.</p>

<p align="center"><a href="https://github.com/CorrerIA-Code/CorrerIA/blob/main/extras/mcp-brasil/DOCS.md"><b>Manual</b></a> &nbsp;·&nbsp; <a href="https://github.com/CorrerIA-Code/CorrerIA">CorrerIA</a></p>

CEP, dólar, Selic, inflação, feriados, UPA e hospital, dengue, marés, empresas, notícias e o Diário Oficial da União. É um programa à parte: o CorrerIA funciona sem ele e o acha
sozinho quando ele está ligado.

Feito com o [mcp-brasil](https://github.com/Mcp-Brasil/mcp-brasil), de código aberto (licença MIT, © MCP Brasil e contribuidores). Não é um serviço do governo, nem do CorrerIA nem do
mcp-brasil: os dados são públicos, e cada resposta diz de quem são.

---

## <img src="../../apps/correria/docs/icons/code.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Para quem mexe no código

- `run.py` arruma a pasta em `share/`, deixa de ser root e só então carrega o código de terceiro.
- `server.py` é o servidor MCP: as ferramentas, os limites e as frases de erro.
- `catalog.py` diz o que se oferece e por que o resto fica de fora. É a lista que a IA recebe.
- `outbound.py` é a saída para a internet: só os endereços da lista, só `https`, até 10 MB por resposta. Toda quarta, o robô das tabelas pede um exemplo a cada um e abre uma issue quando um muda; o Diário Oficial fica fora, porque às vezes ele pede para provar que não é um robô.
- `card.py` é o arquivo que o CorrerIA lê (`share/mcp_brasil/integracao.json`, sem segredo). O outro lado é o `apps/correria/app/integrations/mcp_extras.py`.
- `tools/make_logo.py` desenha o ícone e o logo.

Testar, sem internet, com o Python 3.13 (o da imagem):

```
python -m venv /tmp/mcpbr && . /tmp/mcpbr/bin/activate
pip install --no-deps --require-hashes --only-binary :all: -r requirements.txt
python -m unittest discover -s tests
```

No Windows, instale também o `tzdata`. O `tests/test_card.py` roda sem instalar nada.

Ligar no computador, só em `127.0.0.1`: `EXTRA_DEV=1 EXTRA_SHARE=<a pasta share do CorrerIA> python run.py`.

### Uma versão nova do mcp-brasil

1. Leia o que mudou no código das partes do `catalog.py`: para onde falam, o que gravam, o que mandam.
2. Troque a versão no `requirements.in` e refaça o `requirements.txt` com o comando que está nele.
3. Rode os testes. Eles acusam a ferramenta nova, a que saiu e o código que passou a gravar ou a rodar um programa.
4. Ligue e chame cada ferramenta de verdade, uma vez. A que falhar ou responder errado vai para a lista do que fica de fora, com o motivo.
5. Suba a versão do `config.yaml` e o `CHANGELOG.md`.

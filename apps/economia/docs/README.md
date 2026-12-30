# <img src="icons/code.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;EconomIA: para quem mexe no código

Comece pelo [AGENTS.md](../AGENTS.md) e pelas [regras de cada assunto](rules/). O mapa dos arquivos: `python3 tools/code_map.py economia`, na raiz. O que o app faz, para quem usa, está no [manual](../DOCS.md), montado a partir de [docs/topics](../../../docs/README.md). As imagens desta pasta são as do [README](../README.md).

## <img src="icons/code.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Desenvolvimento

```bash
OFERTAS_ALLOW_ALL=1 OFERTAS_DATA=/tmp/economia OFERTAS_PORT=8099 \
  python3 app/server.py                       # abre em http://127.0.0.1:8099
python3 tools/build_page.py                         # depois de mexer na web/ (e do tools/build.py)
tests/run.sh                                           # testes unitários e de integração (--cobertura: a cobertura)
tests/e2e/run.sh                                       # testes visuais (Playwright)
python3 tools/readme_shots.py                         # refaz as imagens do README
```

Sem ofertas guardadas, a página mostra um exemplo embutido. `OFERTAS_HA_API` aponta para uma API do Home Assistant de teste e `SUPERVISOR_TOKEN` define a chave. Rotas e formato dos arquivos em [docs/technical.md](technical.md). O `AGENTS.md` explica a estrutura, como testar e como lançar uma versão (vale para qualquer pessoa ou assistente de IA). Os testes rodam no GitHub a cada push.

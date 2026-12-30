# <img src="icons/code.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;GerencIA: para quem mexe no código

Comece pelo [AGENTS.md](../AGENTS.md) e pelas [regras de cada assunto](rules/). O mapa dos arquivos: `python3 tools/code_map.py gerencia`, na raiz. O que o app faz, para quem usa, está no [manual](../DOCS.md), montado a partir de [docs/topics](../../../docs/README.md). As imagens desta pasta são as do [README](../README.md).

## <img src="icons/code.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Desenvolvimento

```bash
cd app
GERENCIA_DEV=1 GERENCIA_DATA=./.data GERENCIA_SHARE=./.share GERENCIA_MEDIA=./.media \
  python3 server.py                                  # abre em http://127.0.0.1:8099
```

Fora do Home Assistant, `GERENCIA_IA_MOCK=1` simula a IA, `GERENCIA_FONTES_MOCK=<pasta>` usa páginas de preço salvas (`<serviço>.html`) e `GERENCIA_DOLAR=5.04` fixa o dólar.

Testes: `tests/run.sh` (servidor e tela) e `tests/e2e/run.sh` (visuais) (ver [tests/README.md](../tests/README.md)). Como trabalhar no projeto (checklist de cada mudança, versão, testes e como os apps conversam): [AGENTS.md](../AGENTS.md).

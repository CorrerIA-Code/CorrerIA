# <img src="icons/code.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;InventarIA: para quem mexe no código

Comece pelo [AGENTS.md](../AGENTS.md) e pelas [regras de cada assunto](rules/). O mapa dos arquivos: `python3 tools/code_map.py inventaria`, na raiz. O que o app faz, para quem usa, está no [manual](../DOCS.md), montado a partir de [docs/topics](../../../docs/README.md). As imagens desta pasta são as do [README](../README.md).

## <img src="icons/code.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Desenvolvimento

```bash
dev/run.sh                    # abre em http://127.0.0.1:8099, com a casa de teste e a IA simulada
dev/run.sh --vazio            # como numa instalação nova
tests/run.sh                  # testes unitários e de integração (só Python)
tests/e2e/run.sh              # testes visuais (Playwright)
```

Os testes rodam a cada mudança, na aba **Actions**. Como trabalhar no projeto (checklist de cada mudança, versão, testes e como os apps conversam): [AGENTS.md](../AGENTS.md).

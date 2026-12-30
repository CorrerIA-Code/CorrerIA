# <img src="icons/code.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;OdisseIA: para quem mexe no código

Comece pelo [AGENTS.md](../AGENTS.md) e pelas [regras de cada assunto](rules/). O mapa dos arquivos: `python3 tools/code_map.py odisseia`, na raiz. O que o app faz, para quem usa, está no [manual](../DOCS.md), montado a partir de [docs/topics](../../../docs/README.md). As imagens desta pasta são as do [README](../README.md).

## <img src="icons/code.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Desenvolvimento

```
python3 dev/run.py            # http://127.0.0.1:8099, com um TMDB e um IGDB de mentira (títulos e jogos inventados)
tests/run.sh                    # os testes (a tela precisa do playwright)
python3 tools/readme_shots.py  # refaz as capturas do README (docs/*.png)
```

As instruções para quem mexe no código (pessoas ou IAs) estão em [AGENTS.md](../AGENTS.md).

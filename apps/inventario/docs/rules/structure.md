# InventarIA: a estrutura

O que há em cada arquivo. O mapa com as funções de cada um é o `python3 tools/code_map.py inventario`, na raiz (`python3 tools/code_map.py`). Os caminhos são a partir de `apps/inventario/`. Entre parênteses, a versão em que a regra nasceu.

- `config.yaml`: versão e opções do app
- `CHANGELOG.md`: o que mudou em cada versão (o HA mostra ao atualizar)
- `DOCS.md`: manual do usuário (aba Documentação no HA)
- `app/server.py`: servidor HTTP (Python, só biblioteca padrão): dados, fotos, IA, backups, integração
- `web/`: a tela (JavaScript puro e CSS), em partes por assunto: `core` (estado, desenhar, cliques), `api`, `helpers`, `components`, `screens` (uma tela por arquivo) e `styles`; o `web/order.json` diz a ordem, e o que é igual em mais de um app vem de `shared/web/parts` (a cópia em `web/shared` não se edita)
- `app/web/`: a tela: index.html, app.js e style.css (montados com as partes), fontes
- `app/ano.py`: 1.229.0: O ano da casa (a ferramenta `indicadores` com o `ano`)
- `app/relatorio.py`: o Relatório em PDF (Baixar PDF): os números, os gráficos e os cômodos; seguro.py, o Para o seguro
- `app/ferramentas.py`: as ferramentas do CorrerIA (WhatsApp, Claude e Gemini): a lista e as regras; grava pelo Store do server.py
- `app/manual.py`: 1.241.0: «Como faço para…?»: os trechos do DOCS.md que respondem e os caminhos da tela, igual nos apps em Python
- `app/pdf.py`: PDF feito à mão (Helvetica, A4, fotos JPG): o mesmo dos outros apps, em `shared/python`
- `app/web/selectsheet.js`: as caixas de seleção no visual do app: igual em todos os apps (em `shared/web`)
- `app/web/textareas.js`: os campos de texto aberto aumentam puxando o canto e guardam o tamanho no aparelho: igual em todos os apps (data-size="off" deixa um campo de fora, como a conversa)
- `seed/`: ponto de partida vazio (LEIA-ME); nunca coloque dados reais aqui
- `tests/`: testes unitários, de integração e visuais (veja tests/README.md)
- `tests/fixtures/home/`: a casa de teste, inventada: usada pelos testes, pela prévia e pelo dev/run.sh
- `dev/run.sh`: sobe o app no computador com a casa de teste e a IA simulada
- `preview/preview.js`: o servidor imitado em memória da prévia (mesma tela, sem servidor)
- `tools/build_preview.py`: monta a prévia numa página só (casa de teste, ou outra pasta)
- `tools/demo.py, shots_readme.py`: casa de exemplo e as capturas do README (docs/)
- `tools/make_logo.py`: desenha icon.png e logo.png
- `.github/workflows/tests.yml`, na raiz: roda os testes dos apps que mudaram (aba Actions)
- `docs/`: capturas de tela do README (de uma casa de exemplo)

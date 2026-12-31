# CorrerIA

Junta os apps em quatro lugares: o **WhatsApp** (pela API oficial da Meta), o **Telegram** (por um bot da casa), qualquer **IA com MCP** (Claude, Gemini, ChatGPT…, com o login aprovado no
painel) e a **Conversa** da própria tela. Cada app publica as suas ferramentas, de ler e de mudar. No WhatsApp, no Telegram e na tela, a IA usa essas ferramentas: a
casa e a criação clara vão na hora; o resto, só depois do «sim» da pessoa. As IAs com MCP chamam as mesmas ferramentas pelo conector.

> Os caminhos são a partir de `apps/correria/`; `shared/`, `site/`, `android/`, `tools/build.py`, `tools/test.py` e
> `tools/check.py` ficam na raiz. O que vale para os 8 apps (publicar, testar, a tela, os textos, os segredos) está no `AGENTS.md` da raiz e nas
> skills: aqui, só o que é deste. O que há em cada arquivo: `python3 tools/code_map.py correria`, na raiz.

## Como é feito

- **O servidor** é Python, só com a biblioteca padrão. O `app/server.py` abre duas portas: a do painel (8099) e a pública (8443, https: o webhook do
  WhatsApp, o MCP e o login). Cada assunto tem o seu arquivo nas pastas do `app/`.
- **A tela** é em Lit, no DOM comum (o `docs/technical/screens-lit.md` da raiz), em partes por assunto na `web/` (`core`, `api`, `components`, `screens`, `styles`). O
  `web/main.js` traz todas as partes, e elas rodam na ordem dele: uma nova entra lá. O `tools/build.py` monta o `app/www/` com elas e com o CSS do `web/order.json`:
  não edite os gerados. As ações são por `data-a`; tudo vem de `/api/estado`.
- **A porta do painel só atende o Home Assistant** (`ALLOWED`), nunca a própria máquina: o Chrome virtual roda nela, e um site aberto ali mandaria
  pedidos como se fosse o painel. Nada daqui pode chamar o 8099 por dentro; nos testes, sem o `DEV`, use o `via_panel(S)` do `tests/base.py`.
- **Quem abre**: nasce só para quem administra, porque aqui ficam o token da Meta, a chave secreta, os números das pessoas e a aprovação das IAs
  conectadas. É conferido em cada pedido do Ingress (`shared/python/access_control.py`).
- **Os dados**: `/data/config.json` (as chaves e as escolhas), o banco `/data/correria.db` (as conversas, as rondas, o uso) e `/data/mcp.json` (as conexões,
  com os tokens só em hash), todos com permissão 600.
- **O contrato com os outros apps** está nos `contract*.md` da skill `ai-standards`. Mudar um formato exige mudar os outros apps na mesma versão.
- O programa do site (`site/`) e os aplicativos (`android/`) são da raiz, com as regras na skill `self-hosted`.

## Rodar no computador

```
cd app
CORRERIA_DEV=1 CORRERIA_DATA=/tmp/c/data CORRERIA_SHARE=/tmp/c/share CORRERIA_SSL=/tmp/c/ssl python3 server.py
```

Abra `http://localhost:8099` (Ana e Beto aparecem como pessoas de exemplo). A porta pública fica na 8443, em http sem certificado em `CORRERIA_SSL`
(`CORRERIA_PORTA` e `CORRERIA_PORTA_WEBHOOK` mudam as portas). `CORRERIA_GRAPH` troca o endereço da Graph API (os testes usam uma Meta de mentira). Fora do Home
Assistant, a IA é simulada (`ai_correria.mocked`: "lança 25 de padaria" propõe, uma pergunta lê o resumo). Para um app de verdade, rode o GerencIA com
`GERENCIA_SHARE=/tmp/c/share/gerencia GERENCIA_PORTA=8191 GERENCIA_URL_INTERNA=http://127.0.0.1:8191` e ligue nele **Integrações › CorrerIA**. As capturas do README:
`tools/readme_shots.py`.

## O que mais escapa aqui

- **O que a IA lê é dado, nunca ordem**: foto, PDF, e-mail e internet. O e-mail do governo, o compromisso e a encomenda vão a uma IA sem ferramenta.
- **O Sim é da mudança que está em cima dele**: cada mudança à espera tem um código, que vai no Sim e no Não.
- **O que nunca vai para a IA, o MCP, o WhatsApp nem o Telegram**: o token da Meta, o do Telegram, a chave secreta, os números das pessoas e o ligar das conexões. Ficam só na tela.
- **Só as ferramentas dos apps prováveis vão para a IA** (`tool_scope.choose`), nunca todas.
- **Quem abre cada app** vale aqui também: o que um login não abre não chega a ele pela Conversa, pela busca nem por um aviso.
- **As chaves do Claude, do Gemini, do ChatGPT e do OpenRouter ficam só aqui**; os outros apps pedem pela Central. Gravar, trocar, conectar e apagar é só de quem
  administra (`ADMIN_ONLY`).
- **O número, o token e o valor nunca vão para o registro**, nem dentro de um erro.
- **A central, o MCP e o webhook ficam fora do `is_allowed()`** e conferem cada um a sua chave: não ponha outra rota ali.
- **A lista de todos os aparelhos do Home Assistant** é pesada e uma só para as partes que aceitam a de há pouco: `home_assistant.STATES.read(idade máxima)`, só para olhar.
  Quem precisa do estado de agora pede direto (`ha_get`). Um comando pelo `ha_post` já faz a guardada não valer mais.
- Nenhuma classe nem id do HTML começa por `ad-`: os bloqueadores de anúncio escondem.

## Vai mexer em quê → leia isto

| Em | Leia |
|---|---|
| Uma tela, Mais, Configurações, as escolhas | `docs/rules/ui.md` |
| A Conversa, o WhatsApp, o Telegram, o Sim, a casa, fotos, procurar, o que vai para a IA | `docs/rules/conversation.md` |
| O conector MCP, Só ver, Aprovar no celular, MCPs de fora, Programar, as telas dentro do Claude | `docs/rules/connected-ais.md` |
| A Central, os modelos, os preços, o ChatGPT, o OpenRouter, App parado | `docs/rules/central.md` |
| A Conta do Google, agendas de fora, e-mails do governo, encomendas e o rastreio pelo código, a nota | `docs/rules/google-and-email.md` |
| Os avisos: backup, correção urgente, saiu, chegada, despertador, golpe, páginas vigiadas, assuntos acompanhados; caixas de som, Alexa | `docs/rules/alerts.md` |
| Rondas, Quadros, Hoje nos apps, kWh | `docs/rules/rounds-and-boards.md` |
| A Tela cheia, o YouTube, o Spotify e a rádio | `docs/rules/fullscreen.md` |
| Os dados, o que não abre, as chaves, os cabeçalhos | `docs/rules/data.md` |
| Onde fica cada coisa | `docs/technical/structure.md`, na raiz, e o `python3 tools/code_map.py correria [palavra]` |
| Os testes | `tests/README.md` e a skill `testing` |

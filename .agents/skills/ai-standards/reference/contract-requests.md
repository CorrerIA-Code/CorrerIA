# O que um app pede ao CorrerIA

Mudar um formato exige mudar os dois lados na mesma versão. Os arquivos `.py` citados são de `apps/correria/app/`.

## O item vendido no InventarIA

O `share/correria/chrome.json` traz `venda: 1` quando o CorrerIA atende estas rotas. Só o InventarIA usa, com a chave do
`share/inventario/correria.json` (`Authorization: Bearer` e `X-App: inventario`), pela porta interna. Não dependem da chave **Os apps
podem usar estas chaves** nem de IA. 400 `{erro}` o pedido, 401 a chave, 403 outro app.

- `POST /api/central/venda/ver` `{"id", "nome", "carro": true|false, "carros": ["o nome do carro no CronologIA"]}` →
  `{"itens": [{"id", "app", "tipo": "evento"|"carro"|"fixo"|"tarefa", "nome", "diz"}], "mudos": ["o app que não respondeu"]}`.
- `POST /api/central/venda/encerrar` o mesmo corpo com `"ids"` → `{"feitos": [{"app", "tipo", "nome", "volta"}], "falhas": [{"app",
  "nome", "erro"}]}`. Procura de novo e só para o que o `ver` mostra para esse item.
- `POST /api/central/venda/voltar` `{"feitos": [os do encerrar]}` → `{"voltaram": 2, "falhas": [...]}`.

O CorrerIA usa as ferramentas dos apps, e **a frase «Para desfazer: <ferramenta>, id <id>.» no fim da resposta é contrato**: dali sai o
`volta`. São `cronologia_apagar_compromisso` e `trazer_de_volta`, `cronologia_anotar_quilometros` (`tirar_carro`, `voltar_carro`),
`gerencia_encerrar_fixo` e `reabrir_fixo`, `resolvia_apagar_tarefa` e `trazer_de_volta`, e a leitura por `cadastros` (os `equipamentos` e o
`carro` do CronologIA, os `fixos` do GerencIA) e por `resolvia_tarefas` com `equipamento`.

## A nota no e-mail

O mesmo jeito do item vendido: só o InventarIA, com a chave dele, pela porta interna. Procura no Gmail ligado aqui, só para quem está em
Quem recebe: o `nota` do `chrome.json` leva os logins deles (`sha256`, as 16 primeiras letras). 400 `{erro}` traz a frase para a pessoa.

- `POST /api/central/nota/procurar` `{"quem": "o login ou person.x", "nome", "loja", "dia": "AAAA-MM-DD"}` → `{"emails": [{"id", "de", "assunto",
  "dia", "arquivos": ["danfe.pdf"]}]}`, o mais provável antes, no máximo 12.
- `POST /api/central/nota/pegar` `{"quem", "email": "um id do procurar"}` → `{"loja", "de", "assunto", "dia", "texto", "arquivos": [{"nome",
  "tipo": "pdf|xml", "b64"}]}`.

## «Como faço para…?»

Cada app responde pelo manual dele, sem IA, na ferramenta `como_usar {pergunta}` (leitura): os trechos do `DOCS.md` que falam da pergunta, a linha
`Telas: Mais › Configurações › Opções › Avisos; Mais › Quadros` (os caminhos que o app sabe abrir, até 8) e `O que está ligado agora: …`. Sem trecho: «O manual
do <app> não fala disso…». O Abrir da Conversa do CorrerIA leva a `/app/<slug>/ir/<nome>/<nome>…` (cada nome do caminho com `encodeURIComponent`,
a começar por `Mais`): o app abre a tela, a aba e o cartão e mostra o lugar por um instante; um caminho que ele não tem não faz nada. O endereço é o
`painel` do `correria.json` (ou o nome da máquina do `url`); sem ele, a resposta vai sem o Abrir. Quem não abre o app não recebe a resposta dele.

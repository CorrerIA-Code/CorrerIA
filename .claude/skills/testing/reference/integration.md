# Os 8 apps ligados uns nos outros

Em `tests/integration/`, na raiz. Tudo roda no computador, com a casa inventada, sem internet e sem tocar no Home Assistant de verdade. O
manual completo é o `LEIA-ME.md` de lá; aqui, o que se usa mais.

## Abrir os 8 (`oito-apps/`)

```
python -X utf8 -B os8.py subir <pasta>     (em segundo plano; pronto quando aparecer <pasta>/casa.json)
python -X utf8 -B os8.py estado <pasta>
python -X utf8 -B os8.py parar <pasta>     (fecha só o que esta pasta abriu)
```

No Python: `c = Casa(pasta)`, `c.usar("gerencia", "resumo", {}, "Ana")` (uma ferramenta, como o CorrerIA chama), `c.pedir(app, "GET", caminho)`,
`c.ws(app, comando, dados)` (só ResolvIA, CronologIA e MemorIA), `c.parar_app(app)` e `c.subir_app(app)`.

## O que rodar

| Mudou | Rode |
|---|---|
| Compras, itens e dinheiro entre EconomIA, InventarIA, GerencIA e MemorIA | `oito-apps/provas/compras/` e `oito-apps/provas/dinheiro/` |
| A agenda, as rotinas e os remédios | `oito-apps/provas/agenda/` (um Home Assistant só e o relógio que anda) |
| Uma ferramenta, a Conversa ou a conta do Google | `oito-apps/provas/correria/` |
| O que acontece com a rede ou o app caindo na hora do toque | `oito-apps/provas/sem-conexao/` |
| Os pontos, a rotina levada para a lista, o prazo ou o cômodo (CronologIA com ResolvIA) | `agenda-e-tarefas/` (`python p1.py novo`; «ok» passou, «XX» falhou) |
| O site sem o Home Assistant | `bash oito-apps/prova.sh <pasta nova>`: cria uma coisa em cada app pela tela, recarrega e confere. Com `aparelhos` ou `integrado` no fim, as outras duas casas |
| Um texto ou cartão que depende do Home Assistant | `python -X utf8 oito-apps/telas_sem_ha.py <pasta> <fotos> <app,app>`: mostra o que ainda fala dele |
| A velocidade | `cheia.py` (a casa com 2 anos de uso) e `mede.py <pasta> [1 ou 4]`: todos abrem em até 1 s, e em até 5 s num aparelho 4 vezes mais lento |

- **Os cenários que já falharam** estão no `oito-apps/cenarios.md`: quem muda uma ligação entre apps repete os do assunto.
- Um pulo de mais de 2 horas no relógio faz um app achar que o outro parou: é da bancada, não do app.
- Feche sempre a casa no fim (`parar`).

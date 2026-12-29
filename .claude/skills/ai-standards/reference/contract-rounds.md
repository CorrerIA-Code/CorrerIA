# As Rondas

Mudar um formato exige mudar os dois lados na mesma versão. O código é de `apps/correria/`: `app/services/rounds.py` (as rondas e as contas),
`app/services/round_steps.py` (os passos), `app/services/notices.py` (os avisos) e `web/screens/rounds*.js` (a tela).

## O que é

Um roteiro fixo pelos apps, na Conversa da tela e, com o `ronda_whatsapp` ligado, no WhatsApp (nada sai sem a pessoa escrever). Outra ronda é
mais uma entrada em `RONDAS`.

- **Cada etapa é uma pergunta só**: um `?`, sem «ou», vírgula nem reticências (o `test_cada_etapa_e_uma_pergunta_so` confere).
- **Só a primeira etapa de cada grupo lê o app** (`pedido`); as outras só perguntam, sem chamar a IA, e sem a IA a pergunta sai do mesmo jeito.
- **Uma etapa só existe se a ferramenta dela existe** (o app ligado e a opção ligada nele, `so_com`). O cômodo só vai no campo `comodo` se a
  ferramenta o declara (`rondas.aceita`).
- **A IA não escreve a pergunta**: o `rondas.arrumar` tira a que ela repetir, põe um item por linha e acrescenta a pergunta no fim, em negrito.
- **As mudanças esperam o Sim**, como em toda a Conversa.

## As rondas prontas

| Ronda | Etapas |
|---|---|
| `casa`, por cômodo | Tarefas (`resolvia_tarefas`), Rotinas (`cronologia_cadastros`, com `comodo`), Itens e Consumíveis (`inventario_buscar_itens`), Compras (`economia_lista`) |
| `compras`, `chegada` e `mes`, sem cômodo (`onde: None`) | começam direto; na `chegada`, o `comprei` leva o `dura_dias` ao `economia_comprei` |

- Os cômodos vêm do `inventario_resumo`; sem ele, a pessoa escreve (`livre`). Os consumíveis só entram com `opcoes.consumiveis` nesse resumo, e
  com o cômodo só com `opcoes.consumiveis_por_comodo`.
- **`se_tem`** marca a etapa que só faz sentido com alguma coisa no app. A que lê pede à IA uma primeira linha `TOTAL: N` (`rondas.total` tira
  da resposta); com 0, o `rondas.sem_o_que_perguntar` tira as `se_tem` seguintes do grupo. Sem o TOTAL, tudo fica. Por isso a primeira etapa de
  cada grupo é uma que vale sempre.

## As rotas

- `GET /api/rondas` → `{ativa, feitos, rondas, aviso: {pessoas: [{id, nome, celular, eu}]}}`.
- `POST /api/ronda {acao: iniciar|proxima|voltar|sair, ronda, onde}` → `{mensagens, conversa, ronda}` (`ronda_passo`). A resposta da pessoa segue
  pelo `/api/conversa`, com o `rondas.contexto` da etapa no histórico que vai para a IA.
- `POST /api/ronda/testar`: o Testar no meu celular.
- O `/api/estado` leva `rondas: {avisar_dias, atrasados, historico}` (as últimas 30).

A ronda em andamento é de cada login, e trocar de conversa encerra. A concluída vai para o documento `rondas` do banco (`anotar_ronda`, as
últimas 500, da casa toda).

## O aviso

- O prazo é de cada ronda (`ronda_prazos`; 0, sem aviso; sem escolha, o `ronda_dias`). Um cômodo que nunca teve ronda só conta depois da
  primeira ronda da casa.
- No sino do Home Assistant: `conferir_rondas`, de hora em hora, ao concluir uma ronda e ao mudar o prazo; só quando a lista muda.
- No celular: `avisar_rondas`, uma vez por dia a partir do `ronda_hora` (09:00 de início), para quem está no `ronda_para` (ninguém de início),
  só com cômodo atrasado. O toque abre `/app/<slug>`.

# As Rondas

Mudar um formato exige mudar os dois lados na mesma versão. O código é de `apps/correria/`: `app/services/round_catalog.py` (as etapas e as
rondas prontas), `app/services/rounds.py` (as contas), `app/services/round_steps.py` (os passos), `app/services/notices.py` (os avisos) e `web/screens/rounds*.js` (a tela).

## O que é

Um roteiro fixo pelos apps, na Conversa da tela e, com o `ronda_whatsapp` ligado, no WhatsApp (nada sai sem a pessoa escrever). Outra ronda é
mais uma entrada no `DEFAULT`; outra etapa, no `MORE`.

- **Cada etapa é uma pergunta só**: um `?`, sem «ou», vírgula nem reticências (o `test_cada_etapa_e_uma_pergunta_so` confere).
- **Só a primeira etapa de cada grupo lê o app** (`pedido`); as outras só perguntam, sem chamar a IA, e sem a IA a pergunta sai do mesmo jeito.
- **Uma etapa só existe se a ferramenta dela existe** (o app ligado e a opção ligada nele, `so_com`), na ronda, no **Adicionar etapa** e no `correria_etapas_prontas`
  (`round_steps.switched_on`). O módulo que não diz a opção no `recursos` vale como ligado. O cômodo só vai no
  campo `comodo` se a ferramenta o declara (`rounds.is_accepted`).
- **A IA não escreve a pergunta**: o `rounds.tidy` tira a que ela repetir, põe um item por linha e acrescenta a pergunta no fim, em negrito.
- **As mudanças esperam o Sim**, como em toda a Conversa.
- **`so_com`** com mais de uma opção (`inventario.areas|inventario.bens`): basta uma ligada. **`todos`**: a etapa lista tudo, sem o limite de 6. **`pedido_sem_onde`**: o pedido de uma etapa de cômodo numa ronda sem cômodo.
- **Etapa nova numa ronda pronta**: só a que some com a função desligada no módulo, com `se_tem`. A ronda que a pessoa mudou fica como ela deixou, e a etapa
  espera no **Adicionar etapa**. Uma ronda pronta tem até 30 (`MAX_STAGES`), senão a pessoa não consegue salvar a dela.

## As rondas prontas

| Ronda | Etapas |
|---|---|
| `casa`, por cômodo | Tarefas (`resolvia_tarefas`), Rotinas (`cronologia_cadastros`, com `comodo`), Itens e Consumíveis (`inventario_buscar_itens`), Compras (`economia_lista`) |
| `compras`, `chegada` | antes e depois do mercado: EconomIA e InventarIA; na `chegada`, o `comprei` leva o `dura_dias` ao `economia_comprei` |
| `dia`, `noite` | o começo e o fim do dia: o tempo e a casa (`casa_*`), a agenda, os remédios e as tarefas |
| `semana`, `mes` | todos os módulos, de 7 em 7 dias e no fechar do mês |
| `revisao` | os números de cada módulo (`indicadores`), com o que dá para fazer |
| `financas`, `patrimonio` | GerencIA; o patrimônio, também o InventarIA |
| `anotacoes`, `lazer` | MemorIA e OdisseIA |
| `aparelhos` | o Home Assistant; sem o `casa_estado`, não aparece |
| `viagem` | Dias fora, documentos e voos do CronologIA, contas e câmbio do GerencIA, remédios e a casa fechada |

Só a `casa` é por cômodo; as outras (`onde: None`) começam direto. As etapas de cada uma, na ordem, estão no código: um teste confere cada grupo e cada opção.

- Os cômodos vêm do `inventario_resumo`; sem ele, a pessoa escreve (`livre`). Os consumíveis só entram com `opcoes.consumiveis` nesse resumo, e
  com o cômodo só com `opcoes.consumiveis_por_comodo`.
- **`se_tem`** marca a etapa que só faz sentido com alguma coisa no app. A que lê pede à IA uma primeira linha `TOTAL: N` (`rounds.total` tira
  da resposta); com 0, o `rounds.nothing_to_ask` tira as `se_tem` seguintes do grupo. Sem o TOTAL, tudo fica. Por isso a primeira etapa de
  cada grupo é uma que vale sempre.

## As rotas

- `GET /api/rondas` → `{ativa, feitos, rondas, aviso: {pessoas: [{id, nome, celular, eu}]}}`.
- `POST /api/ronda {acao: iniciar|proxima|voltar|sair, ronda, onde}` → `{mensagens, conversa, ronda}` (`round_step`). A resposta da pessoa segue
  pelo `/api/conversa`, com o `rounds.context` da etapa no histórico que vai para a IA.
- `POST /api/ronda/testar`: o Testar no meu celular.
- O `/api/estado` leva `rondas: {avisar_dias, atrasados, historico}` (as últimas 30).

A ronda em andamento é de cada login, e trocar de conversa encerra. A concluída vai para o documento `rondas` do banco (`note_round`, as
últimas 500, da casa toda).

## O aviso

- O prazo é de cada ronda (`ronda_prazos`; 0, sem aviso; sem escolha, o `ronda_dias`). Um cômodo que nunca teve ronda só conta depois da
  primeira ronda da casa.
- No sino do Home Assistant: `check_rounds`, de hora em hora, ao concluir uma ronda e ao mudar o prazo; só quando a lista muda.
- No celular: `notify_rounds`, uma vez por dia a partir do `ronda_hora` (09:00 de início), para quem está no `ronda_para` (ninguém de início),
  só com cômodo atrasado. O toque abre `/app/<slug>`.

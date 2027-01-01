## <img src="../../../apps/resolvia/docs/icons/repeat.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Tarefas que voltam sozinhas

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/repetir.webp" width="260" alt="O Repete"></p>

Ligue **Mais › Configurações › Opções › Repetição › Repetir tarefas** (numa instalação nova, começa desligado). Depois, abra uma tarefa e escolha em **Repete**:

- **Depois de concluir**: volta N dias depois de feita (todo dia, 2 ou 3 dias, 1 ou 2 semanas, 1 mês ou outro número de dias).
- **Dias da semana**: volta no próximo dia marcado (D S T Q Q S S), como o lixo reciclável toda segunda.
- **Todo mês**: volta todo mês naquele dia, como uma conta no dia 5. O dia 31 vira o último dia num mês mais curto.
- **Todo ano**: volta no mesmo dia e mês, como o IPTU em 10 de janeiro. O 29 de fevereiro cai no dia 28 nos anos sem ele.
- **De meses em meses**: volta a cada 6 meses (ou outro número, até 120), num dia do mês, como o filtro e a vacina. A conta parte do prazo escolhido.

Sem o dia (nenhum marcado na semana, ou o número vazio), o **Salvar** não fecha a janela e pede o que falta.

Exemplo: «Passar pano» com **3 dias**. Você conclui no domingo, e ele volta como pendente na quarta, logo no começo do dia. Se a lista aceita datas, ele volta com prazo **Hoje**.

**Somente dias úteis**: a volta que cairia num sábado, num domingo ou num feriado nacional vai para o dia útil seguinte. **Todo dia** vira todo dia útil, e a conta do dia 2 que cai em Finados volta no dia 3. Os feriados vêm da internet (a BrasilAPI) uma vez por ano, com **Controlar prazos** ligado. Sem internet, o ResolvIA calcula as datas, também o Carnaval, a Sexta-feira Santa e o Corpus Christi, com a tabela de **Mais › Configurações › Dados › Tabelas**, que se atualiza sozinha todo dia. O prazo que cai num feriado mostra o nome dele ao lado da data.

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/resolvia/docs/tabelas.webp" width="260" alt="O cartão Tabelas"></p>

**Quando ela volta**: menos no **Depois de concluir**, a tarefa volta no dia certo do calendário, não importa quando foi feita.

- Numa lista com prazos, ela volta no dia seguinte ao que foi feita, já com o próximo dia como prazo. Sem prazos, volta no próprio dia.
- O próximo dia conta a partir do prazo: a conta de 10 de novembro, paga no dia 2, volta para 10 de dezembro.
- Feita com semanas de atraso, ela vai para o próximo dia que ainda não passou.
- Numa tarefa sem prazo, o prazo já vem preenchido com o primeiro dia.

**O que mais saber**:

- Funciona também se você concluir pela Alexa, pela tela do Home Assistant ou por automação.
- Se as concluídas forem apagadas antes da hora, a tarefa é criada de novo. Desmarcar a tarefa antes da hora cancela a volta daquela vez. Apagar uma tarefa pendente remove a repetição.
- Todas as repetições aparecem embaixo da chave, com a lista e quando cada uma volta; o **X** para de repetir, com uma pergunta antes. As próximas voltas ficam em **Voltam sozinhas**, no Agora, com Controlar prazos ligado.
- No CronologIA, as tarefas aparecem por frequência: as de todo dia primeiro, e as que não se repetem por último.
- Desligar a chave só pausa: nada volta sozinho até você ligar de novo. Para tirar todas, toque em **Apagar** embaixo da chave. As tarefas continuam nas listas.
- Repetições pausadas que sobraram de antes aparecem no mesmo lugar, com o botão **Apagar**.

Para uma rotina com horário na agenda, use a **Rotina da casa** do CronologIA.

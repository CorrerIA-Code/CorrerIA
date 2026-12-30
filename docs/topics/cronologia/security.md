O CronologIA só faz isto no Home Assistant:

- Lê, cria, edita e apaga compromissos dos calendários. Lê as pessoas, os celulares e as listas de tarefas.
- Marca uma tarefa como feita quando você toca em Concluir. Cria, muda e tira as tarefas do **Levar para o ResolvIA**, só na lista escolhida, e apaga as que você trouxer em **Trazer uma lista**.
- Manda os avisos no celular e escuta os botões deles, os eventos `cronologia_feito` e `cronologia_demerito` e os pontos do ResolvIA.
- Cria os sensores, com **Criar sensores** ligado. Com o **Tempo** ligado, lê a previsão e a lista pública do INMET. Com a **Hora de sair**, manda ao EconomIA o **Local** dos compromissos em que você escolheu o aviso.

Ele não controla nenhuma outra entidade. Só lê outra quando você liga a função que precisa dela: o **Aparelho** de uma rotina, os quilômetros do carro, os sensores que você escolheu para o sono e para as medidas. O CorrerIA entra só pela chave da ligação e faz só o que a tela faz.

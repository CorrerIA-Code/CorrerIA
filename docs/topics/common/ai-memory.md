> Este arquivo monta o manual de vários módulos. O trecho com o nome de um módulo em cima só entra no manual dele.

## <img src="../../icons/sparkles.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Memória da IA

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/{{app}}/docs/memoria-ia.webp" width="260" alt="A Memória da IA"></p>

Em **Mais › Configurações › Integrações › Memória da IA**, com o **Usar IA** ligado, você escreve o que a IA deve lembrar em toda conversa: «o café é sempre o da marca azul», «a feira é no sábado».

- É **uma memória só, para todos os módulos**. O que você escreve aqui vale na Conversa e na leitura por IA dos outros. O que foi escrito neles aparece aqui, com o nome do módulo.
- As frases vão em toda pergunta à IA, e cada uma gasta um pouco. Quando já somam bastante, o cartão diz quanto. Cada uma tem o **Apagar**. Com duas ou mais, o **Procurar na memória** filtra as frases.
###### Só: CorrerIA
- Dá também para pedir na Conversa: «lembra que a feira é no sábado». A IA guarda depois do seu **Sim**.
###### Só: OdisseIA
- Dá também para pedir na Conversa: «a Ana não gosta de terror».
###### Em todos
- Sem conexão, o cartão diz isso no lugar das frases, com o **Tentar de novo**.
- Ela funciona com um módulo só instalado e não precisa do CorrerIA. Fica na pasta share do Home Assistant, em `share/familia/memoria_ia.json`.
- O Exportar e o Começar do zero de um módulo não mexem nela. Para apagar, use o cartão.

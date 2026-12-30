> Este arquivo monta o manual de vários módulos. O trecho com o nome de um módulo em cima só entra no manual dele.

## <img src="../../icons/activity.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;Sensores no Home Assistant

<p align="center"><img src="https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/{{app}}/docs/sensores.webp" width="260" alt="O cartão Sensores no Home Assistant"></p>

Os sensores levam os números do {{nome}} para os painéis e as automações do Home Assistant. Em **Mais › Configurações › Integrações › Sensores no Home Assistant**, ligue **Criar sensores** (desligado de início; não depende da IA). A lista deles fica embaixo da chave. Desligar tira todos do Home Assistant.

###### Só: GerencIA, InventarIA, EconomIA, OdisseIA
Eles mudam pouco depois de cada mudança no {{nome}} e vão de novo a cada 15 minutos.
###### Em todos
Quando o Home Assistant reinicia, ele esquece os sensores: o {{nome}} confere a cada 5 minutos e manda todos de novo.

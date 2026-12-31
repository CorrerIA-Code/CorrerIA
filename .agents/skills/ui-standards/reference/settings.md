# Configurações

As abas das Configurações, a Aparência e a aba Dados. As medidas estão em `measures.md`, nesta pasta.

## Configurações

**Configurações**: 4 abas, nesta ordem, **Integrações › Dados › Aparência › Opções**; abre em Integrações; nenhuma função
do app vira aba (o CorrerIA tem também WhatsApp e MCP).

- **Integrações**, nesta ordem: os outros apps da família › CorrerIA › **IA** › **Memória da IA** › **Falar** › **Uso da
  IA** › as integrações próprias do app › **Sensores**. O que depende de uma integração só aparece com ela ligada; o que
  depende da IA, com o Usar IA ligado.
- **Aparência**: o Tema vale no aparelho (começa em Sistema); a cor do app vale para a casa toda, numa paleta só de 12
  (Vermelho, Coral, Laranja, Ouro, Verde, Menta, Turquesa, Azul, Índigo, Lilás, Rosa, Grafite); a **Cor do dia** é a
  mesma em todos os apps (as 11 sem o Grafite, pelo número do dia). O fundo e os cartões são os do tema do Home Assistant
  (`ha-theme.js`); os cinzas (linhas, campos) saem do cartão misturado com o texto (`color-mix`), nunca uma cor fixa. As
  cores saem sem transparência: num tema «de vidro», o cartão é a cor dele pintada sobre o fundo.
  Na tela, dois cartões: **Tema** («Cada aparelho guarda a sua escolha.»; Sistema, Claro e Escuro lado a lado, os três com
  o ícone ao lado do nome) e **Cor do app** («Vale para todos os aparelhos.»; a chave **Cor do dia**,
  «Muda a cor do app todo dia.», e as 12 etiquetas com o nome embaixo, **4 por linha**, a escolhida com o contorno e o ✓).

## A aba Dados

**A aba Dados** (o modelo é o do ResolvIA): os cartões, nesta
ordem, cada um com o ícone, o título, a seta e uma frase do que faz embaixo do título.

- **Exportar** (`download`): uma linha por formato, com o ícone pequeno, o nome («Planilha (CSV)», «Dados completos
  (JSON)», «Tudo (ZIP)»), uma frase e o botão «Baixar CSV», «Baixar JSON» ou «Baixar ZIP», com contorno. Na linha Tudo, a
  frase termina com «As chaves das Integrações não vão junto.» (no CorrerIA vão).
- **Backup na pasta share** (`archive`): «Cópia completa em share/<app>. Os backups do Home Assistant também incluem o
  <App>.»; lado a lado, o **Criar backup**, o botão principal, e o **Ver backups**, com contorno, que abre a janela **Backups**: uma linha por
  backup (quantos a casa escolheu guardar), a data «às» hora em negrito («28/11/2026 às 15:37»), embaixo o tamanho e o nome do arquivo, e
  o **Restaurar** com contorno; sem nenhum, «Ainda não há backups». Embaixo dos botões, a chave **Criar backup sozinho**
  (`calendar-clock`), com «Um por semana.», ligada de início: o app olha ao abrir e de hora em hora, e
  cria um quando não há nenhum dos últimos dias (`backup_dias`). É o mesmo arquivo do **Criar backup**. De quanto em quanto tempo, quantos ficam e
  quanto espaço deixar livre a casa escolhe, no mesmo cartão (o `kept_copies.py`). Ele nunca enche o disco: com menos que isso livre na pasta
  share, espera, e embaixo dos botões aparece «O backup sozinho está parado: falta espaço livre no Home Assistant. Libere
  espaço.» (o `sem_espaco` da lista dos backups). O botão continua valendo.
- **Tabelas** (`sheet`), só onde algo usa uma: o nome em português, o dia da conferência e a fonte.
- **Apagados** (`rotate-ccw`), nos apps que guardam o que a pessoa apaga: «Os itens apagados ficam aqui por 30 dias.» (os dias, a casa escolhe), com o
  nome das coisas do app; o **Ver apagados**, com contorno, abre a janela com uma linha por item (o nome, de onde saiu e o
  dia) e o **Trazer de volta**, que põe cada um no lugar, com as fotos, os anexos e o que era dele.
- **Importar** (`upload`): o que o arquivo traz e o que acontece; o **Escolher arquivo**, com contorno.
- **Versões anteriores** (`archive-restore`): «O <App> guarda uma cópia sozinho enquanto você usa e antes de importar, restaurar ou
  começar do zero.», e quantas ficam, que a casa escolhe: as automáticas nunca tiram a cópia de antes de
  uma mudança; o **Ver versões**, com contorno, abre a janela
  **Versões anteriores**: uma
  linha por versão, a data «às» hora em negrito, embaixo o que ela tem e o porquê (automática, antes de importar, antes
  de restaurar, antes de começar do zero) e o **Restaurar** com contorno; sem nenhuma, «Ainda não há versões anteriores».
- **Onde ficam os dados** (`database`): só o texto, com os caminhos em código.
- **Começar do zero** (`trash`): apaga tudo, menos as configurações. Também sai o que o app pôs no Home Assistant (as tarefas das listas, os
  compromissos e rotinas dos calendários), só das listas e calendários ligados nele; antes, a cópia em Versões anteriores
  leva isso junto, e restaurar cria de novo. O texto diz isso numa frase; o **Apagar tudo**, com o contorno e o texto em
  vermelho.
- Restaurar, Importar e Apagar tudo pedem a confirmação antes; depois, o aviso curto («Versão restaurada»).
- **Só quem administra** o Home Assistant importa, restaura e apaga tudo. Para os outros, a tela não mostra o Importar, as Versões anteriores, o Começar do zero nem o Ver backups
  (`hass.user.is_admin`; sem saber quem é, aparecem), e o servidor confere antes de tudo (o `shared/python/admin_only.py` e o
  `shared/node/admin-only.js`: a lista dos usuários do Home Assistant). A recusa: «Só quem
  administra importa dados.», «… restaura uma cópia.», «… apaga tudo.»; sem a resposta dele, «Não consegui
  conferir quem administra. Espere um pouco e tente de novo.». Exportar e Criar backup são de todos.

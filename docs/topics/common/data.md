## Dados

Tudo fica em **Mais › Configurações › Dados**. Exportar e criar backup são de todos. **Baixar banco**, **Importar**, **Ver backups**, **Versões anteriores** e **Começar do zero** aparecem só para quem administra o Home Assistant.

### Exportar

<!-- only: correria -->
Baixa um `.zip` com o que o CorrerIA guarda: as configurações, as suas chaves (as do WhatsApp, do Gemini, do Claude e do YouTube), as IAs conectadas, as conversas, as rondas (as feitas, as que você pulou e as que você criou) e o Uso da IA. **Quem tem esse arquivo usa as suas contas: guarde como uma senha.**

Não vão a Memória da IA, que é de todos os apps, nem a ronda que está no meio, nem o login do Gemini Notebook, da Conta do Google e da Conta do Outlook: entre de novo.
<!-- end -->
<!-- only: resolvia -->
- **Planilha (CSV)**: uma linha por item, com lista, situação, prazo, notas, repetição e pontos. Abre direto no Excel.
- **Dados completos (JSON)**: o mesmo conteúdo do `resolvia.json` do ZIP.
- **Tudo (ZIP)**: `resolvia.json`, com todas as listas e itens (prazo, notas, concluídos), os ajustes, desde quando cada item está na lista e o histórico dos **Gráficos**; `resolvia.csv`; uma pasta `listas`, com um arquivo de texto por lista (marcado `[x]` quando concluído); e um `LEIA-ME.txt`.
<!-- end -->
<!-- only: cronologia -->
- **Tudo (ZIP)**: os dados do app (`cronologia.json`), os eventos de cada calendário em .ics (do último ano aos próximos 13 meses) e, para o Excel, `eventos.csv` e `pontos.csv`.
- **Eventos (CSV)** e **Dados completos (JSON)**.
- **Agenda (.ics)**: escolha os calendários e o período. Em **Outro**, o **De** e o **Até**, até 2 anos por vez.

O ZIP e o JSON levam também os remédios, as rotinas, as contas e as manutenções dos calendários, para voltarem num Restaurar ou num Importar. No .ics, o que se repete vai uma vez só, com a repetição, os dias apagados e os dias mudados.
<!-- end -->
<!-- only: memoria -->
- **Tudo (ZIP)**: o `memoria.json`, uma planilha e um arquivo de texto (Markdown) por bloco.
- **Planilha (CSV)**: abre no Excel, com a categoria, de quem é e quando foi arquivado cada bloco.
- **Dados completos (JSON)**.
<!-- end -->
<!-- only: gerencia -->
- **Lançamentos (CSV)**: um por linha, com os fixos e os descontos do salário.
- **Investimentos (CSV)**: um por linha.
- **Dados completos (JSON)**.
- **Tudo (ZIP)**: os dados, as duas planilhas e as imagens. É o que o Importar traz de volta.

Os CSV abrem no Excel e no Google Planilhas. As senhas dos PDFs não vão.
<!-- end -->
<!-- only: inventario -->
- **CSV**: abre no Excel. Traz o código, o cômodo, a zona, o item, a marca e o modelo, os detalhes, a categoria, a quantidade, o valor, as fotos, as datas e, nos consumíveis, a validade e o lote.
- **JSON**.
- **ZIP** com fotos.

As chaves das Integrações não vão junto: em outro Home Assistant, cole cada uma de novo.
<!-- end -->
<!-- only: economia -->
- **Planilha (Excel)**: a lista e o preço em cada loja.
- **Lista e perfil (JSON)**: leva também as listas prontas, a Reposição, os cupons e o Histórico.
- **Ofertas da última busca (JSON)**.

As chaves das Integrações não vão junto.
<!-- end -->
<!-- only: odisseia -->
- **Planilha (Excel)**: o nome, o tipo, a situação, quem, a categoria e o dia em que foi concluído.
- **Baixar ZIP**: a lista, as categorias e as capas. É o que serve para o Importar.

As chaves do TMDB e do IGDB, as sessões das lojas, a Biblioteca e os preços não vão junto.
<!-- end -->

**Baixar banco**: uma cópia do banco de dados (SQLite), para consultar. O Importar não lê esse arquivo. Veja **O banco de dados**, abaixo.

### Backup na pasta share

<!-- except: correria, odisseia -->
**Criar backup** grava um `.zip` em `share/{{app}}`, que você acessa pela rede (por exemplo `\\homeassistant.local\share\{{app}}`, com o app Samba) ou pelo File editor. **Ver backups** abre a lista dos últimos, cada um com **Restaurar**.
<!-- end -->
<!-- only: correria, odisseia -->
**Criar backup** grava o mesmo arquivo do Exportar em `share/{{app}}/backups`, que você acessa pela rede, com o app Samba. **Ver backups** abre a lista dos últimos, cada um com **Restaurar**.
<!-- end -->

**Criar backup sozinho**, ligado de início, cria um por semana. O que você criou no botão conta como o da semana. Ficam os 10 últimos. Com menos de 2 GB livres no Home Assistant, ele espera, e a tela avisa; o **Criar backup** continua valendo.
<!-- only: cronologia -->

- Se um calendário não responder, o backup pelo botão é criado sem ele, e o aviso diz qual. O automático espera por ele até um dia.
- Se o calendário não mostrar as manutenções para daqui a mais de um ano, o aviso também diz.
<!-- end -->
<!-- only: gerencia -->

- Um arquivo que você renomeou não é apagado.
- Se o app não consegue gravar na pasta share, o **Criar backup** fica desligado, com o motivo embaixo.
<!-- end -->
<!-- only: inventario -->

As cópias de antes de importar ou restaurar e os `.zip` que você pôs na pasta não são apagados.
<!-- end -->
<!-- only: economia -->

O backup leva a lista, o perfil, os ajustes e a última busca. As chaves das integrações ficam de fora.
<!-- end -->
<!-- only: correria, odisseia, memoria, economia -->

Uma casa sem nada preenchido não ganha backup sozinho.
<!-- end -->
<!-- only: odisseia -->
Se o app não consegue gravar na pasta, o erro pede para conferir o espaço livre e reiniciar o OdisseIA em **Configurações > Aplicativos** do Home Assistant.
<!-- end -->
<!-- only: correria -->
Dá também para pedir na Conversa: «faz um backup do CorrerIA».
<!-- end -->

<!-- only: resolvia, cronologia, memoria, inventario -->
### Apagados

<!-- end -->
<!-- only: resolvia -->
Os itens apagados pelo app ficam guardados por 30 dias (os 300 mais novos). **Ver apagados** mostra cada um, com a lista e o dia. **Trazer de volta** põe o item na lista dele com tudo o que tinha: o prazo, as observações, os anexos, a repetição, os pontos, os cômodos, os equipamentos e quem faz. O que foi apagado fora do app e os concluídos que o **Limpar** tira não entram.
<!-- end -->
<!-- only: cronologia -->
Em **Mais › Configurações › Dados › Apagados**: o que você apagou pelo app nos últimos 30 dias, na tela, no **Selecionar** ou pelo CorrerIA, com o nome, o que era e o dia. **Trazer de volta** cria de novo no mesmo calendário, com a repetição, a hora, quem faz, os pontos, as observações, os dias que tinham saído, os anexos e o que já estava marcado.

- Uma série volta com o último ano e com o que vem pela frente. O dia que você apagou de uma série volta como um evento só daquele dia.
- Se o calendário não existe mais, escolha outro.
- O que foi apagado fora do app (no Google, no próprio Home Assistant) não aparece.
- A lista não vai no Exportar nem no backup.

**Limpeza do Google** só aparece quando há cópias antigas de rotinas: as que ficaram no Google quando uma rotina **Depois de feita** mudou de dia, e que o app já esconde. **Ver as cópias** mostra o nome e o dia de cada uma, e **Tirar do Google** apaga todas, depois de confirmar. Antes, o app lê o calendário de novo, e só sai o que continua sendo cópia. As rotinas de verdade, as marcações e os pontos ficam. As cópias não vão para os **Apagados**.
<!-- end -->
<!-- only: memoria -->
As folhas e os blocos apagados nos últimos 30 dias. **Trazer de volta** põe cada um no lugar, com os horários e o que estava marcado no Agora. A folha de um bloco também apagado volta depois do bloco. O **Começar do zero** esvazia a lista.
<!-- end -->
<!-- only: inventario -->
Em **Mais › Configurações › Dados › Apagados**: os itens, os bens, os consumíveis, os vendidos e os cômodos apagados nos últimos 30 dias, na tela ou pelo CorrerIA. **Trazer de volta** devolve cada um como era, com as fotos, os anexos, a garantia e o gosto. Se o cômodo não existe mais, o item volta para o cômodo **Sem cômodo**. Passados os 30 dias, as fotos e os anexos saem do disco. A lista não vai no Exportar nem no backup, e o **Começar do zero** esvazia.
<!-- end -->

### Importar

<!-- only: correria -->
**Escolher arquivo** troca tudo o que há agora pelo arquivo escolhido.
<!-- end -->
<!-- only: resolvia -->
Escolha um `.zip` ou `.json` exportado pelo ResolvIA, até 500 MB. O arquivo de outro programa é recusado, sem mudar nada.

- Os ajustes do app (nomes, cores, ícones, listas ocultas, repetições, pontos, cômodos, equipamentos e quem faz) passam a ser os do arquivo. O histórico dos **Gráficos** também, até o dia do arquivo; dali em diante, vale o que já estava aqui.
- Os itens **pendentes** que não estiverem nas listas voltam, com prazo, observações e o tempo que já estavam na lista. O app compara o nome e o prazo e conta quantos há de cada, para não duplicar. Os concluídos ficam só no arquivo.
- As listas são encontradas pelo nome. A que não existir aparece no aviso («Lista não encontrada»): crie a lista e importe de novo.
- A lista que não aceita itens novos, ou só aceita prazo sem horário, recebe o que for possível.
<!-- end -->
<!-- only: cronologia -->
**Escolher arquivo** traz os dados do app de um `.zip` ou `.json` do CronologIA: nome e cor das agendas, preferências, pessoas e avisos, placar e marcações. Ele cria de novo, nos calendários, os remédios, as rotinas, as contas e as manutenções que faltarem. Um arquivo quebrado ou de outro app é recusado antes de mexer nos dados.

- O que já está no calendário não se repete, e os outros eventos não mudam.
- O que mudou de dia ou de horário depois do backup fica como está. A tela mostra os dois horários, e o **Adicionar** põe também o do backup.
- Num calendário do Google, o que mudou de nome há mais de 30 dias pode voltar também com o nome de antes.
- Se algum não voltar, a tela diz qual e por quê. São até 2.000 de cada vez em cada calendário: fazer de novo traz o resto.
- Um backup muito antigo pode trazer só os dados do app, sem esses eventos.

**Escolher .ics** traz os eventos de um .ics (um convite, outra agenda). O que já está no calendário vem desmarcado.
<!-- end -->
<!-- only: memoria -->
- Um `.zip` ou `.json` do MemorIA, até 500 MB, troca tudo o que existe hoje: os blocos (com de quem é cada um e os arquivados), as categorias, as folhas e os períodos do dia. A IA escolhida e o CorrerIA continuam os daqui. Um arquivo maior: copie o `.zip` para `share/memoria` e use **Ver backups**.
- Arquivos `.txt` e `.md`, um ou vários de uma vez, entram ao lado do que já existe. Cada arquivo vira um bloco novo, com o nome do título `#` ou do arquivo, e cada título `##`, uma folha. A janela mostra os blocos e as folhas antes. O arquivo de texto que o app exporta volta com a categoria, de quem é, os horários e a data de cada folha.
<!-- end -->
<!-- only: gerencia -->
Traz de volta um `.zip` ou `.json` exportado pelo GerencIA.
<!-- end -->
<!-- only: inventario -->
Traz de volta um `.zip` de backup ou um `.json`, do computador ou do celular. O que veio no arquivo e estava desligado aqui, como os consumíveis ou os anexos, o app liga e avisa.
<!-- end -->
<!-- only: economia -->
Escolha o `.json` ou a planilha (Excel) do Exportar. O `.json` traz tudo de volta: itens repetidos não duplicam, as datas de compra novas entram, e o perfil só entra numa casa que ainda não tem um. Para levar também os ajustes e os preços, use o **Backup**.
<!-- end -->
<!-- only: odisseia -->
Escolha o arquivo de um Exportar ou de um backup, até 90 MB. Ele troca tudo o que há agora. Se o arquivo não serve, o erro diz o porquê e o próximo passo.

Para trazer o que a casa viu nos streamings, use **Importar o que já vi**.
<!-- end -->

### Versões anteriores

O app guarda sozinho uma cópia a cada 10 minutos de uso e outra antes de importar, restaurar ou começar do zero. Ficam as 3 automáticas e as 3 de antes mais recentes: uma automática nunca tira a de antes de uma mudança. **Ver versões** abre a lista, cada uma com **Restaurar**.
<!-- only: economia -->
Antes de limpar a lista, o app também guarda uma cópia.
<!-- end -->
<!-- only: resolvia -->

Restaurar volta os ajustes e as repetições; os itens das listas não mudam.
<!-- end -->
<!-- only: cronologia -->

A cópia de antes guarda também os anexos. Sem espaço no disco para ela, o app avisa e não muda nada.
<!-- end -->
<!-- only: correria -->

**As IAs conectadas** não mudam ao restaurar ou importar: a que você desconectou não volta com um backup antigo. Só numa instalação nova, que nunca teve uma, vêm as do backup.

**Para voltar a uma versão antiga do CorrerIA**, toque antes em **Baixar ZIP**. Na versão antiga, use o **Importar** com esse arquivo.
<!-- end -->

### Se os dados não abrirem

Se faltar luz no meio de uma gravação ou o cartão de memória der defeito, o arquivo dos dados pode estragar. O app guarda uma cópia dele ao lado, que nunca apaga, e volta sozinho ao que há de mais novo que abre: uma versão anterior ou a cópia do dia.

Um cartão onde o app começa diz **Os dados não abriram** e de quando é a cópia; o que mudou depois dela se perdeu. O cartão tem o **Ver versões** e o **Entendi**, que tira o aviso para a casa toda. Se nada abre, o app não grava nada por cima até você restaurar um backup, importar um arquivo ou começar do zero. Até lá, o Exportar e o Criar backup ficam desligados.
<!-- only: resolvia -->
O Baixar PDF também fica desligado, e o Relatório e os Gráficos mostram o aviso no lugar dos números.
<!-- end -->
<!-- only: memoria -->
**Blocos**, **Folhas**, **Gráficos** e **Relatório** mostram o aviso, sem o PDF. Para quem não administra o Home Assistant, ele diz quem pode restaurar.
<!-- end -->
<!-- only: inventario -->
Os outros apps ficam com o que já tinham lido.
<!-- end -->
<!-- only: gerencia -->
O Começar do zero funciona também com o arquivo estragado: o antigo fica numa cópia ao lado.
<!-- end -->

<!-- only: resolvia, cronologia, memoria -->
**Com o disco cheio**, uma faixa no alto de toda tela avisa que o que você mudar não fica guardado. O app tenta guardar de novo sozinho, a cada 30 segundos.
<!-- end -->
<!-- only: gerencia, inventario -->
**Com o disco cheio**, o app avisa na hora de salvar: «O disco do Home Assistant está cheio. Nada foi salvo.» O que já estava guardado continua inteiro. Libere espaço e salve de novo.
<!-- end -->

### O banco de dados

<!-- only: correria -->
As conversas, as rondas e o Uso da IA ficam num banco SQLite, o `/data/correria.db`. As configurações ficam em `/data/config.json`. Tudo entra no backup do Home Assistant.
<!-- end -->
<!-- only: resolvia -->
As tarefas continuam nas listas do Home Assistant. O que o app guarda fica num banco SQLite, o `/data/resolvia.db`, que entra no backup do Home Assistant: o nome, a cor e o ícone de cada lista, os ajustes, as repetições, o que o app guarda de cada tarefa (os pontos, os cômodos, os equipamentos, quem faz e desde quando ela está na lista), os Apagados, o histórico dos Gráficos e o Uso da IA. Os anexos (`/data/fotos`), as versões anteriores (`/data/versoes`) e as chaves ficam em arquivos à parte, que também entram.
<!-- end -->
<!-- only: cronologia -->
Os eventos ficam nos próprios calendários (no Home Assistant, no Google, no Outlook…). O que o app guarda fica num banco SQLite, o `/data/cronologia.db`, que entra no backup do Home Assistant:

- o nome, a cor e a visibilidade de cada calendário, e as preferências, com as pessoas e pets e quem recebe os avisos de cada um;
- as marcações de **Tomei, Paguei e Feito** dos últimos 120 dias, os avisos já enviados, quanto resta de cada remédio e de quem é a vez nas rotinas de revezar;
- o placar (os pontos do último ano, os prêmios e o histórico), os **Apagados**, o histórico dos **Gráficos**, os voos e o Uso da IA.

O histórico das manutenções fica no próprio evento. O modo do calendário (mês, semana…) é de cada aparelho. Os anexos (`/data/anexos` e, os dos Apagados, `/data/apagados`), as versões anteriores (`/data/versoes`) e as chaves ficam em arquivos à parte, que também entram no backup.
<!-- end -->
<!-- only: memoria -->
Os blocos, as folhas, os ajustes, os apagados, as versões de cada folha, o histórico dos Gráficos e o Uso da IA ficam num banco SQLite, o `/data/memoria.db`, que entra no backup do Home Assistant. As fotos (`/data/fotos`), as versões anteriores (`/data/versoes`) e as chaves ficam em arquivos à parte, que também entram.

- **Limites**: até 200 blocos (contando os arquivados), 50 categorias e 20 mil folhas. No limite, o aviso diz o que apagar para criar outro.
- **Vários aparelhos**: tudo aparece na hora em todos. Duas pessoas podem escrever na mesma folha: o que cada uma mudou em linhas diferentes se junta. Na mesma linha, ficam as duas versões: a sua vira uma folha nova. Se alguém apagar a folha em que você está escrevendo, o que você escreveu vira uma folha nova.
- **Sem conexão**: o que você escreve fica guardado no aparelho e vai sozinho quando a conexão volta, mesmo se você fechar o app. As outras mudanças, como criar um bloco ou apagar uma folha, precisam da conexão: sem ela, o aviso aparece em até 5 segundos.
<!-- end -->
<!-- only: gerencia -->
Tudo fica num banco SQLite, o `/data/gerencia.db`, que entra no backup do Home Assistant. As imagens dos investimentos ficam em `/data/fotos`, e as senhas dos PDFs, em `/data/senhas_pdf.json`, fora das exportações e dos backups da pasta share.
<!-- end -->
<!-- only: inventario -->
Tudo fica na pasta de dados do app, que entra no backup do Home Assistant:

- `inventaria.db`, um banco SQLite: os cômodos, os itens, as opções, as novidades, os apagados e o Uso da IA;
- `photos/` e `thumbs/`: as fotos em JPG, no tamanho cheio e em miniatura. A foto que nada usa sai sozinha depois de 30 dias;
- `anexos/`: os anexos dos itens, cada um com um nome sorteado; o nome que você vê fica no banco;
- `history/`: as versões anteriores.

**O IMEI, o número de série e o telefone não ficam guardados.** O app tira esses números do nome, dos detalhes, da zona e da observação ao salvar e avisa: «Tirei o IMEI do nome.» Vale para o que você digita, para a nota fiscal, para a IA e para o CorrerIA. O que já estava gravado fica como está até você mexer naquele campo, mas não vai para os outros apps.
<!-- end -->
<!-- only: economia -->
Tudo fica num banco SQLite, o `/data/economia.db`, que entra no backup do Home Assistant. As chaves, as fotos e o que o app guarda por uns dias para não buscar de novo ficam em arquivos à parte.
<!-- end -->
<!-- only: odisseia -->
Tudo fica num banco SQLite, o `/data/odisseia.db`, que entra no backup do Home Assistant. As chaves, as contas das lojas e as capas ficam em arquivos à parte.
<!-- end -->

- **A cópia do dia**: uma vez por dia, o app guarda uma cópia do banco ao lado (`/data/{{banco}}-copia.db`). Se o banco estragar, o que não abrir volta dela.
- **Baixar banco**, em **Exportar**: uma cópia para abrir num programa como o DB Browser for SQLite, que é grátis. O Excel e o Power BI abrem com o driver ODBC do SQLite. Use as visões, que já têm as colunas com nome. Mudar esse arquivo não muda nada no app.
<!-- only: correria -->
  - As visões: `v_conversas`, `v_mensagens`, `v_mensagens_do_whatsapp`, `v_registro`, `v_rondas`, `v_uso_ia` e `v_custo_ia`. O arquivo leva as conversas de todos da casa; as configurações e as chaves não vão.
<!-- end -->
<!-- only: resolvia -->
  - As visões: `v_listas`, `v_tarefas` (o que o app guarda de cada uma: prazo, pontos, cômodos, equipamentos, quem faz, observações e passos), `v_repeticoes`, `v_consertos`, `v_anexos`, `v_apagados`, `v_pendentes_desde`, `v_concluidas`, `v_dias`, `v_dias_das_pessoas`, `v_uso_ia` e `v_uso_ia_pedidos`. O prazo e as observações que a própria lista guarda ficam no Home Assistant: a **Planilha (CSV)** traz esses também.
<!-- end -->
<!-- only: cronologia -->
  - Os calendários e o que foi feito: `v_calendarios`, `v_marcacoes` (Tomei, Paguei e Feito), `v_feitas_em_parte`, `v_revezam`, `v_levadas_ao_resolvia`, `v_apagados`, `v_dias`, `v_dias_das_pessoas` e `v_meses` (o histórico dos Gráficos).
  - O placar: `v_pontos`, `v_extrato` e `v_placares`.
  - A família e a saúde: `v_pessoas`, `v_vacinas`, `v_documentos`, `v_medidas`, `v_remedios_em_casa`, `v_sobre_os_remedios` e `v_malas`.
  - O resto: `v_carros`, `v_carros_km`, `v_contagens`, `v_preparativos`, `v_voos`, `v_uso_ia` e `v_uso_ia_pedidos`.
  - Os eventos ficam nos calendários: para uma planilha deles, use **Eventos (CSV)**. Na `v_marcacoes`, o nome aparece quando o app o guarda junto (o que valeu pontos, o que mudou de dia e o remédio com a conta de quantos restam).
<!-- end -->
<!-- only: memoria -->
  - As visões: `v_blocos`, `v_folhas`, `v_categorias`, `v_marcas_do_agora`, `v_apagados`, `v_folhas_apagadas`, `v_folhas_antes`, `v_escritas`, `v_usados_no_agora`, `v_itens_de_marcar`, `v_uso_ia` e `v_uso_ia_pedidos`. Os blocos **Só eu vejo** das outras pessoas e a senha do **Wi-Fi da visita** não vão.
<!-- end -->
<!-- only: gerencia -->
  - As visões: `v_lancamentos`, `v_fixos`, `v_contas`, `v_categorias`, `v_investimentos`, `v_patrimonio`, `v_horas`, `v_beneficios`, `v_cofrinhos`, `v_financiamentos` e `v_uso_ia`.
<!-- end -->
<!-- only: inventario -->
  - As visões: `v_itens`, `v_bens`, `v_consumiveis`, `v_vendidos`, `v_comodos`, `v_novidades`, `v_precos_de_usados` e `v_uso_ia`.
<!-- end -->
<!-- only: economia -->
  - As visões: `v_lista`, `v_compras`, `v_historico`, `v_reposicao`, `v_cupons`, `v_precos_das_lojas`, `v_ofertas`, `v_precos_por_dia`, `v_pagos`, `v_gastos` e `v_uso_ia`.
<!-- end -->
<!-- only: odisseia -->
  - As visões: `v_titulos`, `v_categorias`, `v_andamento`, `v_biblioteca` e `v_uso_ia`.
<!-- end -->
- **Os arquivos de antes do banco**: numa casa que já usava o app sem o banco de dados, a primeira abertura passa tudo para ele. Os arquivos de antes ficam em `/data/antes-do-sqlite`, e o app nunca os apaga. Se algo não bater (falta de espaço, por exemplo), o app continua com os arquivos de antes, avisa na aba **Dados** e tenta de novo quando reiniciar.
<!-- only: resolvia, cronologia, memoria, economia -->
- **Voltar a uma versão do app sem o banco**: antes, toque em **Criar backup**. Na versão antiga, abra **Ver backups** e toque em **Restaurar**. Ao atualizar de novo, vale o que foi usado por último, e o outro fica em **Versões anteriores**.
<!-- end -->
<!-- only: resolvia, cronologia, memoria -->
  O **Baixar ZIP** com o **Importar** também serve.
<!-- end -->
<!-- only: memoria -->
  Por ele, os blocos **Só eu vejo** das outras pessoas não vão.
<!-- end -->
<!-- only: gerencia, inventario, odisseia -->
- **Voltar a uma versão do app sem o banco**: antes, toque em **Baixar ZIP**. Na versão antiga, use o **Importar** com esse arquivo. Ao atualizar de novo, vale o que foi usado por último, e o outro fica em **Versões anteriores**.
<!-- end -->

### Começar do zero

**Apagar tudo**, depois de confirmar, apaga tudo, menos as configurações. Antes, uma cópia vai para **Versões anteriores**.

<!-- only: correria -->
- **Saem** as conversas, as rondas (as feitas, as que você pulou e as que você criou) e o Uso da IA. A Conta do Google sai, com as listas escolhidas; as planilhas continuam no seu Drive. Os E-mails do governo desligam. No site, as agendas e as listas do Google e do Outlook saem daqui e continuam lá.
- **Ficam** as configurações (o WhatsApp, os números, a aparência), as IAs conectadas e a Memória da IA.
<!-- end -->
<!-- only: resolvia -->
- **Saem** os itens das listas ligadas aqui, no Home Assistant, e o que o app guarda deles (repetições, pontos, cômodos, equipamentos e quem faz), os **Apagados** e o histórico dos **Gráficos**.
- **Ficam** os nomes, as cores, os ícones e as opções, as listas deixadas de fora, as rotinas que o CronologIA põe nas listas e os itens das listas que não deixam o app apagar e devolver (a janela diz quais são).
- Restaurar a cópia põe de volta os pendentes.
<!-- end -->
<!-- only: cronologia -->
- Precisa do Home Assistant no ar.
- **Saem** o que o app pôs nos calendários ligados aqui (as rotinas, os remédios, as contas e as manutenções, a série toda), as marcações de **Tomei, Paguei e Feito**, o placar (pontos, prêmios, histórico e extrato) e os **Apagados**.
- **Ficam** os compromissos que você criou fora do app, mesmo nesses calendários, os calendários escondidos e os que não deixam o app apagar, as pessoas, os deméritos e as preferências.
- Restaurar a cópia cria esses eventos de novo; os que já estão lá não se repetem. Se um calendário não deixar apagar algum, a tela diz qual ficou.
<!-- end -->
<!-- only: memoria -->
- **Saem** os blocos e as folhas. **Ficam** as categorias, os horários e os ajustes.
<!-- end -->
<!-- only: gerencia -->
- **Saem** os lançamentos, os fixos, os investimentos, os bancos, os benefícios (com as oportunidades deles), a conversa com a IA e as faturas do e-mail que esperavam conferência.
- **Ficam** os índices, as categorias e as preferências.
<!-- end -->
<!-- only: inventario -->
- **Saem** os cômodos, os itens, os bens, os consumíveis, os vendidos e os **Apagados**.
- **Ficam** as categorias e as opções.
<!-- end -->
<!-- only: economia -->
- **Saem** a lista, a reposição, o histórico, o perfil, as lojas, os cupons e as ofertas da última busca. Com a **Lista do Home Assistant** ligada, o que o app pôs nela sai de lá também.
- **Ficam** a IA, as integrações, as opções, a cor e a **Ordem dos cartões** dos Gráficos e do Relatório.
- Restaurar a cópia põe a lista de volta, também na do Home Assistant.
<!-- end -->
<!-- only: odisseia -->
- **Saem** os títulos, as capas e a Conversa. **Ficam** as categorias, as chaves e as opções.
- Restaurar a cópia põe os títulos de volta, e as capas são baixadas de novo.
<!-- end -->

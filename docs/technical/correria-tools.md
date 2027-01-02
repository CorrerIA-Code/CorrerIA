# <img src="../../apps/correria/docs/icons/layout-grid.svg" width="28" height="28" align="absmiddle" alt="">&nbsp;O que cada app entrega ao CorrerIA

Para quem mexe no código. O contrato inteiro está na skill `ai-standards` (o `contract.md`); aqui ficam as listas de cada app: o que está ligado (`recursos`), os indicadores e as ferramentas com regra própria. O que a pessoa vê e pede fica no manual, em [docs/topics](../README.md).

## <img src="../../apps/correria/docs/icons/link.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;O arquivo da ligação

Com **Usar com o CorrerIA** ligado, o app grava `share/<app>/correria.json`: o endereço dele na rede interna, uma chave só dessa ligação, os `recursos`, a `tela` (o endereço no navegador, `/api/hassio_ingress/<token>`, do cabeçalho `X-Ingress-Path`; sem saber ainda, sem ela) e os `novos` (o que dá para criar: `[{tipo, nome, ic}]`). O arquivo é gravado de novo quando uma opção dos `recursos` muda. Desligado, o arquivo some e a chave não vale mais.

O CorrerIA usa, com `Authorization: Bearer <chave>`:

| Método | Rota | O que faz |
|---|---|---|
| GET | `/api/integracao/ferramentas` | `{instrucoes, ferramentas: [{nome, titulo, descricao, entrada (JSON Schema), grava, apaga}]}` |
| POST | `/api/integracao/ferramentas` | `{nome, argumentos, pessoa: {id, nome}, cliente}` → `{texto}`; argumento inválido: 400 `{erro}`, que diz o que vale |
| POST | `/api/integracao/conversa` | GerencIA, só com a IA ligada: `{texto, historico, pessoa, canal, anexo?: {tipo, nome, b64}, anexos?}` → `{resposta}`. O `correria.json` diz os tipos (`anexos`: PDF, JPG, PNG e WebP) e quantos de uma vez (`anexos_max`: na prática, todos os que couberem no pedido) |

`<tela>/?novo=<tipo>&janela=1` abre só a janela daquele tipo, sem entradas no histórico, e avisa a página em volta (`window.parent`, da mesma origem) com `{novo: "pronto"|"salvo"|"fechou", tipo, nome?}`; um tipo que não há dá `fechou` com `erro: "tipo"`. A página em volta fecha com `{novo: "fechar"}`, como o X. Entre o ResolvIA, o CronologIA e o MemorIA, `link: true` no fechar diz que um link espera: a janela fecha inteira, ou responde `{novo: "continua"}` quando a pessoa fica nela, e o link é esquecido. `/app/<slug>/novo/<tipo>` abre o app com a janela já aberta.

## <img src="../../apps/correria/docs/icons/toggle-right.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;`recursos`: o que está ligado

`{id: true|false}`, com os mesmos nomes em todos os apps. A ferramenta do que está desligado sai da lista e das descrições; chamada assim mesmo, diz por quê e onde ligar.

| App | `recursos` | A chave no app |
|---|---|---|
| ResolvIA | `prazos` | **Controlar prazos** (Opções › Prazos) |
| | `pontos` | **Usar recompensas** (Integrações › CronologIA) |
| | `responsaveis` | **De quem é** (Opções › Exibição) |
| | `externos` | **Serviços externos** (Opções › Quem faz) |
| | `ia` | **Usar IA** |
| | `anexos` | sempre ligado |
| CronologIA | `recompensas` | **Usar recompensas** (Opções › Placar), com quem participa |
| | `remedios`, `manutencao`, `anexos` | sempre ligados |
| | `contas` | sempre ligado (as contas daqui; as do GerencIA seguem a integração) |
| | `feriados` | **Feriados** (Opções) |
| | `resolvia` | **Tarefas do ResolvIA** (Integrações) |
| | `local`, `observacoes` | **Local e observações** (Opções › Adicionar); o `local` liga também com a **Hora de sair** |
| | `futebol` | **Futebol** (Integrações), com a chave e o time |
| | `ia` | **Usar IA** |
| MemorIA | `receita` | **Receita da internet** (Opções › Nova folha; `receita_on`) |
| | `categorias` | **Usar categorias** (Opções; `cats_off` desligado) |
| | `comodos`, `equipamentos` | **Cômodos do InventarIA** (`rooms_on`) e **Equipamentos do InventarIA** (`equips_on`) |
| | `bens` | **Bens do InventarIA** (`bens_on`), que só vale com os cômodos ou os equipamentos |
| | `ia` | **Usar IA** (`ai_off` desligado) |
| | `notebook` | **Usar com o CorrerIA** e o CorrerIA conectado ao Gemini Notebook |
| | `compras` | o EconomIA aceitando os pedidos daqui |
| | `cardapio` | um bloco com o **Cardápio da semana** ligado |
| | `responsaveis` | **Controle por pessoa** (Opções; `owners_off` desligado) |
| GerencIA | `horas` | **Salário por hora** (`hora_on`) |
| | `beneficios` | sempre `true` |
| | `oportunidades` | **Buscar as oportunidades** (Opções › Oportunidades) |
| | `promocoes` | as Oportunidades e a IA ligadas |
| | `email` | **Faturas por e-mail** |
| | `openfinance` | **Bancos pelo Open Finance** |
| | `compras` | **Compras do cartão** |
| | `fundos` | **Cota dos fundos** |
| | `dicas` | **Dicas de economia**, com o **Usar IA**: a ferramenta só conta os planos anuais |
| | `integracao` | **Integrações com outros módulos** |
| | `financiamentos` | **Financiamentos** (Opções › Investimentos; `financia`) |
| | `reembolsos` | **Reembolsos** (Opções › Fluxo de caixa) |
| | `dividir` | **Dividir gastos** (Opções › Fluxo de caixa); sem ele, saem `gerencia_acerto` e `gerencia_acertar` |
| | `contas_do_ano` | não tem chave: ligado com o **Onde o dinheiro fica guardado** escolhido nas Contas do ano (a casa já guarda) |
| | `ia` | **Usar IA** |
| InventarIA | `consumiveis`, `bens`, `areas` | **Usar consumíveis**, **Usar bens** e **Usar itens da casa** (Opções › Inventário) |
| | `novidades` | **Novidades** (Opções), com o **Usar IA** |
| | `valor_hoje` | **Valor de hoje** (Integrações › GerencIA), com o GerencIA compartilhando a depreciação |
| | `compras_economia` | **Usar consumíveis**, com o EconomIA compartilhando |
| | `ia` | **Usar IA** |
| | `zonas` | **Usar zonas**, com os itens da casa |
| | `garantia`, `anexos` | **Controlar garantia** e **Usar anexos**, com os itens da casa ou os bens |
| | `aparelhos` | **Usar aparelhos do Home Assistant**: a ferramenta `pilhas` |
| | `luz` | **Gasto de luz**: a ferramenta `gasto_de_luz` |
| | `pecas` | **O que ele usa** (Opções) |
| EconomIA | `online` | **Online** (Configurações › Casa) |
| | `shopee` | a Shopee em Mais › Lojas › Online, com as chaves |
| | `postos` | **Postos de combustível**; sem ele, saem `economia_combustivel`, as três dos abastecimentos e a `gasolina` dos indicadores |
| | `repor` | **Remédios e limpeza do CronologIA** ou **Consumíveis do InventarIA** (Opções › Reposição) |
| | `folhetos` | **Folhetos** (Opções) |
| | `listas` | **Listas prontas** (Opções › Listas); sem elas, saem `economia_nova_lista` e `economia_editar_lista` |
| | `preco_bom` | o **Esse preço está bom?**, com o **Usar IA** |
| | `reclame_aqui` | a chave do SerpApi; sem ela, sai `economia_reclame_aqui` |
| | `ia` | **Usar IA**; sem ela, saem `economia_ler_arquivo` e `economia_avaliar_produto` |
| OdisseIA | `filmes`, `series`, `jogos`, `livros` | **Opções › O que controlar** |
| | `historico` | **Guardar o que foi concluído** (a chave guardada não muda de nome) |
| | `ia` | **Usar IA** |
| | `novidades` | **Novidades dos jogos**, com o Usar IA e os jogos |
| | `biblioteca` | uma loja ligada em Integrações, com os jogos |
| | `precos` | o Menor preço, o Grátis na Epic ou os Jogos grátis, com os jogos |

## <img src="../../apps/correria/docs/icons/chart-column.svg" width="24" height="24" align="absmiddle" alt="">&nbsp;`indicadores`: os números para as análises

A ferramenta só lê e não usa a IA do app. É a fonte do CorrerIA para «análise», «como estamos» e «o que piorou». Devolve `{app, em, itens, mensal, pessoas?}`. Cada item: `{id, titulo, valor, unidade, sinal: "ruim"|"bom"|"neutro", detalhe}`, só os que têm dados e estão ligados. `mensal`: até 12 meses, o de agora com `parcial: true`. Com `graficos: true`, também `graficos: [{id, titulo, pergunta, sinal, nota?, serie}]`, com até 24 pontos cada; só números e nomes que já estão no app.

Com `ano: 2026`, devolve só o resumo daquele ano para a página **O ano da casa**: `{app, ano, desde, ate, feito: {n, um, muitos}, pessoas, meses, mais}`. GerencIA, InventarIA (as vendas) e EconomIA aceitam também `dinheiro: true`, com os valores em reais. O ResolvIA e o EconomIA guardam para sempre, ou pelo prazo que a casa escolher.

### ResolvIA

| `id` | O que é |
|---|---|
| `pendentes` | pendentes agora |
| `atrasados`, `vencem_hoje` | atrasadas (com as de 7 dias atrás no detalhe) e que vencem hoje; só com **Controlar prazos** |
| `paradas_30d` | pendentes há mais de 30 dias |
| `criadas_semana`, `concluidas_semana` | nos últimos 7 dias (as repetidas que voltaram contam) |

`pessoas`: `feitas_30_dias`, `concluidas_semana` e, para quem tem uma lista, `abertas` e `atrasadas` (as chaves da **Carga por pessoa**). `mensal`: `atrasados` e `pendentes` (do último retrato do mês), `criadas_semana` e `concluidas_semana` (a média por semana). `graficos`: `atrasadas_tempo`, `criadas_concluidas`, `idade_pendencias`, `concluidas_pessoa`, `repetidas`, `por_lista`, `por_prazo`, `por_comodo`, `por_equipamento` e `quem_faz`; nos por lista, cômodo e equipamento, cada linha traz `atrasadas` e `d7` (quanto mudou em 7 dias).

### CronologIA

`feito_esperado` (rotinas e manutenções feitas de quantas esperadas nos 30 dias até ontem, em %), `rotinas_atrasadas`, `manutencoes_vencidas`, `doses_esquecidas` e `doses_atrasadas` (30 dias), `contas_atrasadas`, `contas_14_dias`, `manutencoes_14_dias` (sem as vencidas) e `compromissos_7_dias` (os eventos sem modelo dos calendários à vista). Os dois últimos têm sinal neutro e, no detalhe, as 3 primeiras pelo nome e quando. Os ids em `_7_dias` e `_14_dias` entram no «O que acaba / vence logo» do CorrerIA. `mensal`: `feito_esperado`, `doses_esquecidas`, `doses_atrasadas` e `doses_no_horario`. `pessoas`: `feitas_30_dias` e, com o placar, `pontos_30_dias`. `graficos`: `quem_faz`, `doses`, `feito_esperado` e, com o placar, `pontos`.

A ferramenta `cronologia_anexos` só lista: o item, o nome, o rótulo, o formato, o tamanho e a data de cada arquivo, nunca o que está escrito neles.

### MemorIA

| `id` | O que é | Ruim quando |
|---|---|---|
| `blocos_parados_60d` | blocos sem escrita há mais de 60 dias | algum |
| `dias_sem_escrever` | dias desde a última folha escrita ou mudada | 14 ou mais (diário parado; vai também no `agora`) |
| `checklists_abertos_30d` | itens com caixa sem marcar há 30 dias ou mais | algum |
| `abrem_sem_escrita` | blocos que abrem sozinhos sem escrita nas últimas 7 vezes (só aqui, fora dos Gráficos) | algum |
| `edicoes_semana` | folhas escritas ou mudadas em 7 dias | menos da metade da média das 4 semanas |
| `lembretes_7_dias` | quantas vezes algo abre sozinho no resto de hoje e nos 6 dias seguintes; o de hoje, um a um, é a ferramenta `lembretes_hoje` | nunca (neutro) |

`mensal`: `{mes, edicoes, folhas_novas, checks_feitos}`. `pessoas` (com o Controle por pessoa): `{edicoes_semana, edicoes_4_semanas}`. `graficos`: `parados`, `habito` (dias com escrita por semana, 16 semanas), `abrem`, `checklists`, `ritmo` e `pessoas`. Nunca vai o texto das folhas nem os blocos **Só eu vejo**.

As outras ferramentas com regra própria:

- `por_na_lista(folha, itens?)` põe os ingredientes na lista do EconomIA; `por_na_lista(semana: true)`, os da semana. Só com o recurso `compras`.
- `cardapio(bloco?)` diz os próximos 7 dias e traz `usar_antes_de_vencer`; `mudar_cardapio(dia, folha? ou texto?, tirar?, bloco?)` muda um dia; `editar_bloco(cardapio: true ou false)` liga e desliga. Só com um bloco com a opção ligada.
- `mandar_ao_notebook(bloco)` só com o recurso `notebook`. O bloco vira `share/memoria/notebook/entrada/<id do bloco>-<aaaammdd>.md`, com um `.json` ao lado (`{"titulo", "app": "memoria", "pedido_em"}`). Até 1 MB por fonte; maior, em partes (`-parte-2`). O CorrerIA manda e apaga; o MemorIA guarda em `/data/notebook.json` o último envio (os nomes, o sha256 do texto e quando). O estado vem do `share/correria/notebook/estado.json`, olhado a cada 15 segundos. As chaves do bloco: `nb` e `nb_auto` (uma vez por semana, no máximo, e só se o sha256 mudou).
- As chaves guardadas: **Usar com o CorrerIA** é `correria`; **Criar sensores** é `sensor` (nos outros apps, `sensors_on`); **Controle por pessoa** é `owners_off`.

### GerencIA

| `id` | O que é | Sinal |
|---|---|---|
| `renda_comprometida_pct` | % da renda do mês (menos os descontos na fonte) em fixos, parcelas e assinaturas | ruim acima do limite da casa (70% de início) ou subindo 3 meses seguidos |
| `saldo_previsto_mes` | R$ que sobram (ou faltam, negativo) no fim do mês do caixa | ruim se negativo, senão bom |
| `poupanca_pct` | % da renda que sobrou no último mês fechado | ruim se negativo, bom com 3 meses seguidos sobrando |
| `cartao_uso_pct` | % do limite usado no cartão mais usado | ruim acima do limite da casa (70% de início) |
| `categorias_subindo` | quantas categorias subiram (R$ 20 e 10% de início; a casa escolhe) contra o mês anterior, até o mesmo dia | ruim se alguma |
| `contas_14_dias` | R$ a pagar até daqui a 14 dias, com as atrasadas; o detalhe diz quantas atrasaram, o dia em que o caixa fica negativo e as 3 próximas | ruim com alguma atrasada ou se o caixa não cobre |
| `assinaturas_mes` | R$ dos fixos da categoria Assinaturas, pela data da cobrança | neutro |

`mensal`: `{mes, renda_comprometida_pct, poupanca_pct, mercado, farmacia, combustivel, gasto_total, receita_total, cartao_uso_pct}`; `gasto_total` não conta os aportes e os ajustes. `saldo_previsto`: `{atrasado, dias: [{dia, saldo}]}`, hoje e os próximos 14 dias (tudo o que venceu e não foi pago conta hoje). `graficos`: `renda_comprometida`, `o_que_mais_subiu`, `quanto_sobrou`, `horas`, `cartoes`, `fluxo`, `saldo_caixa`, `patrimonio` e `uso_limite`; o `saldo_caixa` traz, no último ponto, `previsto: true` e, se for o caso, `negativo_em`. Pedir com os gráficos conta como uso do CorrerIA.

De que categoria vem o mercado, a farmácia e o combustível, quem decide é o **No CorrerIA** da categoria (na ferramenta `editar_categoria`, o argumento `indicador`). Os sinais vermelhos da renda, do mês e do cartão vão também no `agora` e no `resumo`.

Saem da lista com o recurso desligado: `horas`, `lancar_horas`, `apagar_horas` e `nao_trabalhei` (horas); `dicas` e `dispensar_dica` (dicas); `financiamentos` e `mudar_financiamento`; `reembolsos` e `mudar_reembolso`; `acerto` e `acertar` (dividir); `oportunidades`; `regra_remetente` (email); `ler_arquivo`, `identificar_beneficios` e `procurar_beneficios` (ia). As de conferir (`faturas_do_email`, `lancar_fatura_do_email` e `ignorar_fatura_do_email`) só saem com `ia`, `openfinance` e `compras` desligados: o extrato e as compras do cartão chegam sem a IA. O `conferir_agora` só oferece o que está ligado. Os `novos`: `despesa`, `receita`, `aporte`, `investimento`, `fixo`, `banco`, `beneficio` e `oportunidade`.

### InventarIA

| `id` | O que é | Com |
|---|---|---|
| `consumiveis_acabaram` | passaram do Dura até ou da Validade | Usar consumíveis |
| `acabam_14_dias` | acabam ou vencem nos próximos 14 dias | Usar consumíveis |
| `consumo_mes` | consumíveis comprados este mês, novos ou repostos, em quantidade; ruim quando passa 10% da média dos 3 meses de antes | Usar consumíveis |
| `garantias_30_dias`, `garantias_90_dias` | garantias que acabam nesse prazo | Controlar garantia |
| `odiados_em_uso` | consumíveis odiados ainda em uso | Usar consumíveis |
| `amados`, `odiados` | quantos (consumíveis, marcas e produtos) | Usar consumíveis |
| `bens_valor_hoje`, `bens_12_meses` | o valor dos bens hoje e quanto ganham ou perdem em 12 meses (R$) | Valor de hoje e Usar bens |
| `valiosos_sem_foto` | itens da casa de R$ 1 mil ou mais (de início; a casa escolhe) sem foto; ruim com algum, bom sem nenhum | Usar itens da casa |
| `recalls` | itens com recall aberto; ruim com algum, bom sem nenhum | Conferir recalls sozinho |

No `mensal`, as garantias e os bens saem das datas dos itens, no último dia de cada mês, mesmo de antes de instalar; o resto vem do registro mensal, o documento `indicadores` do banco (todos os meses). `graficos`: `o_que_acaba`, `garantias_vencendo`, `valiosos_sem_foto` e `depreciacao` (24 meses, com `previsao` nos 12 depois de hoje). A ferramenta `anexos` dá só os nomes.

### EconomIA

| `id` | O que é |
|---|---|
| `gasto_mes` | o gasto do mês até agora (o sinal compara o último mês fechado com a média dos 3 antes) |
| `pago_acima`, `economia` | quanto você pagou acima do menor preço e a economia contra a média das lojas, nos últimos 3 meses |
| `repor_antes`, `hora_de_repor` | os itens da Reposição que acabam antes do previsto e os na hora de repor fora da lista |
| `inflacao_casa_pct` | quanto a lista de sempre mudou no período |
| `gasolina` | a média da gasolina no mês, pela ANP; só com os Postos |
| `mercado`, `farmacia`, `petshop` | só no `mensal`: o gasto do mês em cada tipo de loja |

O tipo da loja vem da loja no **Onde** ou, de uma que o app não conhece, das palavras do nome. A loja online, o marketplace e o posto ficam só no `gasto_mes`. Só ler os números não conta como uso no CorrerIA; com os gráficos, conta.

As outras ferramentas:

- `economia_lista`, `economia_preco` e `economia_ofertas` dizem o tamanho, o preço por medida e o dia da busca; o preço de um site com menos de 6 meses vem marcado e fora do mais barato (em `economia_promocoes` e no `binary_sensor.economia_oferta`, não vem). Uma oferta só conta quando é o produto mesmo, pela regra do Buscar item; a de outro tamanho vem à parte. Com mais de um item parecido, a IA traz cada um e pergunta qual. As perguntas de teste ficam em `tests/llm/questions.json`.
- Os mesmos, com `economia_reposicao`, dizem o que está na lista da Farmácia Popular. `economia_lista` e `economia_preco` dizem também os genéricos, com a chave `remedio_mais_barato` do `economia_mudar_opcoes` (e o `icms_do_remedio`, no lugar do da tabela); a das fotos é a `foto_do_que_compram`.
- `economia_preciso_hoje` diz a loja mais perto que tem o produto, com o horário e o telefone. `economia_mudar_loja` guarda também o telefone, o horário e os vales que passam na loja; o `so_vale` do `economia_roteiro` fica só nas que aceitam um. O número da carteirinha do clube não sai por ferramenta nenhuma.
- `economia_lojas` diz desde quando uma loja não responde; `economia_reclame_aqui`, a nota, a reputação e as reclamações; `economia_site_da_loja`, desde quando o site existe; `economia_avaliar_produto`, com `comparar_com`, o Avaliar da tela.

### OdisseIA

| `id` | O que é | Sinal |
|---|---|---|
| `fila` | o que espera em Quero, por tipo (sem o que está em andamento) | neutro |
| `fila_mes` | os que entraram menos os concluídos no mês | ruim se cresceu, bom se diminuiu |
| `em_andamento` | as séries e os livros em andamento | neutro |
| `parados` | em andamento e parados há mais de um mês | ruim com algum, bom sem nenhum |
| `quero_velhos` | em Quero há mais de 6 meses | o do gráfico Há quanto tempo esperam |
| `episodios_mes` | episódios vistos no mês | neutro |
| `sem_plataforma` | jogos com mais de uma plataforma e nenhuma escolhida | ruim com algum, bom sem nenhum |

`mensal`: `entraram` e `concluidos` (com o Guardar o que foi concluído), `episodios` e `paginas`. `pessoas` (com o Marcar quem vê e mais de uma pessoa): `fila`, `em_andamento`, `parados` e `feitas_30_dias`. `graficos`: `fila`, `parado`, `idade`, `tipos`, `episodios`, `paginas` e `quem_<tipo>`; tudo em menos de 6 KB.

- `novidades` só lê: o que a IA achou, de quanto em quanto tempo confere, o horário e quem recebe; com um jogo e `buscar`, procura as dele na hora (o que foi conferido há menos de 3 dias vale).
- `biblioteca` (`busca`, `loja`) mostra os jogos das lojas, com as horas; `precos` (`jogo`), o menor preço e os grátis de agora na Epic. As duas só leem o que já foi lido.
- `marcar` com `jogando: true` põe um jogo em Jogando.

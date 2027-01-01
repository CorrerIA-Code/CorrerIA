// A lista das ferramentas do ResolvIA para o CorrerIA: o nome, o que cada uma faz e o que ela pede, conforme o que está ligado no app.
import { MANUAL } from "./manual.js";
import { MIMES } from "../shared/ai-attachments.js";
import { warrantyDays } from "../services/repairs.js";
import { STALE_DAYS, STALE_RANGE, TIME_MAX } from "../services/per-task.js";
import { taskProps } from "./task-fields.js";
import { BY } from "../services/split-tasks.js";
import { toolFields } from "../shared/house-numbers.js";
import { WITH_PHOTOS as COPY_NUMBERS } from "../shared/kept-copies.js";

export const MAX_LIMIT = 500;
export const NO_NOTES = "A opção Observações está desligada no ResolvIA (Mais › Configurações › Opções › Exibição).";
export const NO_REPAIRS = "Quem consertou está desligado no ResolvIA (Mais › Configurações › Opções › Quem faz).";

export const INSTRUCTIONS =
  "ResolvIA: as listas de tarefas da casa no Home Assistant (afazeres, compras, manutenção), com prazos, repetição e pontos. " +
  "Datas AAAA-MM-DD (ou hoje, amanhã) e horários HH:MM. Comece por resolvia_resumo: os ids das listas (todo.…) e das tarefas " +
  "(todo.…:…) servem nas outras ferramentas. Antes de gravar, diga à pessoa o que vai ser feito.";

export const obj = (props, required = []) => ({ type: "object", properties: props, required, additionalProperties: false });
const ID = { type: "string", description: "O id da tarefa (todo.lista:…, de resolvia_resumo ou resolvia_tarefas) ou o nome dela." };
const ITEM_LIST = { type: "string", description: "O id da lista (todo.…) ou o nome dela." };
export const COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite"];

export const ALL_ENABLED = { due: true, notes: true, repeat: true, points: true, rooms: true, equips: true, ext: true, consertos: true, tempo: true, dividir: true, folha: true, owners: true, ia: true };

/** The tools, by what is on in the app now. */
export function toolList(on) {
  const tools = [
    {
      nome: "resumo",
      titulo: "Resumo das listas",
      descricao:
        "Visão geral de hoje: cada lista (id, pendentes, o que ela aceita), o que está atrasado, vence hoje e nos próximos 7 dias (com os ids das tarefas)" +
        `${on.points ? ", o placar" : ""}${on.rooms ? ", os cômodos" : ""} e o que está ligado no ResolvIA. Comece por aqui.`,
      entrada: obj({}),
      grava: false,
    },
    {
      nome: "tarefas",
      titulo: "Buscar tarefas",
      descricao:
        "As tarefas de uma lista ou de todas (as listas ocultas só pelo nome ou id), com prazo, notas" +
        `${on.repeat ? ", repetição" : ""}${on.points ? ", pontos" : ""}${on.rooms ? ", cômodos" : ""}${on.equips ? ", equipamentos" : ""} e o id. Sem nada, as pendentes de todas as listas. Diga as que vierem em listas_sem_resposta.`,
      entrada: obj({
        lista: ITEM_LIST,
        busca: { type: "string", description: "Parte do nome ou das notas." },
        ...(on.due ? { quando: { type: "string", enum: ["atrasadas", "hoje", "proximos_7_dias", "sem_prazo", "com_prazo"], description: "Pelo prazo." } } : {}),
        situacao: { type: "string", enum: ["pendentes", "concluidas", "todas"], description: "Padrão: pendentes." },
        ...(on.rooms ? { comodo: { type: "string", description: "Só as de um cômodo (nome ou id)." } } : {}),
        ...(on.equips ? { equipamento: { type: "string", description: "Só as de um equipamento ou bem: o nome ou o id dele no InventarIA (o de um vendido também)." } } : {}),
        // As paradas (a etapa Tarefas paradas das rondas do CorrerIA 1.41.0)
        na_lista_ha_dias: { type: "integer", minimum: 1, maximum: 3650, description: "Só as pendentes que estão na lista há pelo menos tantos dias (a mais antiga primeiro); cada uma vem com na_lista_ha_dias. O ResolvIA conta desde que viu a tarefa." },
        limite: { type: "integer", minimum: 1, maximum: MAX_LIMIT, description: "Padrão: 200." },
        a_partir_de: { type: "integer", minimum: 1, description: "Para ver o resto de uma lista: o proximo da resposta anterior." },
      }),
      grava: false,
    },
  ];
  if (on.repeat)
    tools.push({
      nome: "repeticoes",
      titulo: "Tarefas que se repetem",
      descricao: "As tarefas que voltam sozinhas depois de concluídas: de quanto em quanto tempo (ou em que dia da semana ou do mês) e quando voltam. Com busca, só as que têm o trecho no nome ou na lista.",
      entrada: obj({ busca: { type: "string", description: "Um trecho do nome da tarefa ou da lista (sem diferenciar acento e maiúscula)." } }),
      grava: false,
    });
  if (on.points) tools.push({ nome: "pontos", titulo: "Pontos e placar", descricao: "Quem está no placar do CronologIA, quando ele fecha e quanto vale cada tarefa.", entrada: obj({}), grava: false });
  tools.push(
    {
      nome: "criar_tarefa",
      titulo: "Criar tarefa",
      descricao:
        "Cria uma tarefa (ou várias, uma por linha em texto) numa lista. Um item de compra também é uma tarefa (na lista de compras). As fotos que a pessoa mandou na conversa vão junto para a tarefa (até 6; com várias tarefas, para a primeira).",
      entrada: obj({ lista: ITEM_LIST, ...taskProps(on, false) }, ["lista", "texto"]),
      grava: true,
      // O CorrerIA manda as fotos da conversa junto, se houver; sem elas, a tarefa é criada do mesmo jeito
      anexo: ["image/jpeg"],
      anexo_opcional: true,
    },
    {
      nome: "editar_tarefa",
      titulo: "Editar tarefa",
      descricao: "Muda uma tarefa (só o que vier) ou a move para outra lista (mover_para). As fotos que a pessoa mandou na conversa vão junto para a tarefa.",
      entrada: obj({ id: ID, lista: { ...ITEM_LIST, description: "A lista da tarefa, se o id for o nome." }, ...taskProps(on, true), mover_para: { ...ITEM_LIST, description: "Move para esta lista (id ou nome)." } }, ["id"]),
      grava: true,
      anexo: ["image/jpeg"],
      anexo_opcional: true,
    },
    {
      nome: "concluir_tarefa",
      titulo: "Concluir tarefa",
      descricao:
        `Marca uma tarefa como feita${on.points ? " (os pontos vão para quem fez)" : ""}${on.repeat ? "; uma tarefa que se repete volta sozinha depois" : ""}. Com concluida false, desfaz (volta para pendente${on.points ? " e os pontos de hoje saem" : ""}).`,
      entrada: obj(
        {
          id: ID,
          lista: { ...ITEM_LIST, description: "A lista da tarefa, se o id for o nome." },
          ...(on.points ? { quem: { type: "string", description: "Quem fez, se não foi quem está falando (um nome do placar; ninguém: sem pontos)." } } : {}),
          passo: { type: "string", description: "Só este passo da tarefa (o texto dele): a tarefa continua pendente. Com concluida false, o passo volta a ficar por fazer." },
          concluida: { type: "boolean", description: "Padrão: true." },
        },
        ["id"],
      ),
      grava: true,
    },
    {
      // Lembrar alguém: o aviso no celular, com Concluir e Mais tarde
      nome: "lembrar_alguem",
      titulo: "Lembrar alguém",
      descricao: "Manda uma tarefa pendente ao celular de uma pessoa da casa, com um botão para concluir. No máximo um lembrete por tarefa a cada hora.",
      entrada: obj({ id: ID, lista: { ...ITEM_LIST, description: "A lista da tarefa, se o id for o nome." }, pessoa: { type: "string", description: "O nome de quem recebe, como no Home Assistant." } }, ["id", "pessoa"]),
      grava: true,
    },
    {
      nome: "apagar_tarefa",
      titulo: "Apagar tarefa",
      descricao: "Apaga uma tarefa da lista (e a repetição dela, se tiver). A resposta diz como desfazer. Para marcar como feita, use resolvia_concluir_tarefa.",
      entrada: obj({ id: ID, lista: { ...ITEM_LIST, description: "A lista da tarefa, se o id for o nome." } }, ["id"]),
      grava: true,
      apaga: true,
    },
    // 2.195.0 (Mais › Configurações › Dados › Apagados)
    {
      nome: "apagados",
      titulo: "Apagados",
      descricao: "As tarefas apagadas que a casa ainda guarda, a mais nova primeiro, com o id para resolvia_trazer_de_volta.",
      entrada: obj({}),
      grava: false,
    },
    {
      nome: "trazer_de_volta",
      titulo: "Trazer de volta",
      descricao: "Põe de volta na lista uma tarefa apagada que a casa ainda guarda (o id de resolvia_apagados, ou o da resposta de resolvia_apagar_tarefa, para desfazer): com o prazo, as notas, a repetição e o resto.",
      entrada: obj({ id: { type: "string", description: "O id de resolvia_apagados." } }, ["id"]),
      grava: true,
    },
    {
      // A foto que a pessoa mandou na conversa (WhatsApp ou a tela do CorrerIA) vai para uma tarefa. `anexo` diz ao CorrerIA que esta ferramenta
      // recebe o arquivo junto (ele manda em `anexo`, fora dos argumentos)
      nome: "anexar_foto",
      titulo: "Pôr a foto na tarefa",
      descricao: "Guarda numa tarefa as fotos que a pessoa acabou de mandar na conversa (até 6 fotos por tarefa). Ache a tarefa antes, com resolvia_tarefas. Só serve logo depois de a pessoa mandar uma foto.",
      entrada: obj({ id: ID, lista: { ...ITEM_LIST, description: "A lista da tarefa, se o id for o nome." } }, ["id"]),
      grava: true,
      anexo: ["image/jpeg"],
    },
    {
      // O Ler com a IA da tela (Fotos e mensagens), pelo CorrerIA: a IA daqui lê o arquivo e devolve as tarefas; nada é criado
      nome: "ler_arquivo",
      titulo: "Ler foto ou PDF",
      descricao:
        "Lê com a IA do ResolvIA a foto, a imagem ou o PDF que a pessoa acabou de mandar na conversa (uma lista escrita à mão, um bilhete, um print, um orçamento) e devolve as tarefas ou os itens que há nele, com a lista sugerida para cada um. Não cria nada: depois, crie com resolvia_criar_tarefa os que a pessoa quiser. Só serve logo depois de a pessoa mandar o arquivo.",
      entrada: obj({ dica: { type: "string", description: "O que a pessoa disse sobre o arquivo, se disse (ajuda a IA a ler)." } }),
      grava: false,
      anexo: Object.keys(MIMES),
    },
  );
  // O Comece por aqui do Agora e as listas (nova e Personalizar)
  tools.push({
    nome: "comece_por_aqui",
    titulo: "Comece por aqui",
    descricao: `${on.ia === false
      ? "As tarefas por onde começar agora (o Comece por aqui do Agora), com o porquê de cada uma. Use para \"o que eu faço agora?\"."
      : "As tarefas que a IA do ResolvIA escolheu para começar agora (o Comece por aqui do Agora), com o porquê de cada uma e quando escolheu. Use para \"o que eu faço agora?\". Com de_novo true, pede à IA para escolher de novo agora, com as pendentes de hoje (gasta uma chamada da IA)."}${on.tempo ? " Com minutos, o que cabe nesse tempo: «tenho 20 minutos, o que dá para fazer?»." : ""}`,
    entrada: obj({ ...(on.ia === false ? {} : { de_novo: { type: "boolean" } }), ...(on.tempo ? { minutos: { type: "integer", minimum: 1, maximum: TIME_MAX } } : {}) }),
    grava: false,
  });
  tools.push(
    {
      nome: "nova_lista",
      titulo: "Nova lista",
      descricao: "Cria uma lista de tarefas no Home Assistant (uma Lista de tarefas local), com a cor no ResolvIA. Só para quem administra.",
      entrada: obj({ nome: { type: "string" }, cor: { type: "string", enum: COLORS } }, ["nome"]),
      grava: true,
    },
    {
      nome: "editar_lista",
      titulo: "Personalizar lista",
      descricao: `Muda o nome que a lista tem no ResolvIA, a cor${on.owners ? ", de quem é" : ""} e se fica ativa (desmarcada, sai do Agora e vai para o fim, recolhida), como o Personalizar da tela.`,
      entrada: obj(
        {
          lista: ITEM_LIST,
          nome: { type: "string", description: "O nome novo (só no ResolvIA)." },
          cor: { type: "string", enum: COLORS },
          ...(on.owners ? { de_quem: { type: "string", description: "O nome de uma pessoa da casa; vazio ou todos: de todos." } } : {}),
          ativa: { type: "boolean" },
        },
        ["lista"],
      ),
      grava: true,
    },
  );
  // O Alterar do Selecionar
  const batch = taskProps(on, true);
  delete batch.texto;
  delete batch.notas;
  tools.push({
    nome: "alterar_tarefas",
    titulo: "Alterar várias tarefas",
    descricao: "Muda de uma vez várias tarefas (só o que vier), como o Alterar do Selecionar: o prazo, os cômodos, os equipamentos, quem faz, ou leva todas para outra lista (mover_para).",
    entrada: obj({ ids: { type: "array", minItems: 1, items: { type: "string" }, description: "Os ids das tarefas (todo.lista:…)." }, ...batch, mover_para: { ...ITEM_LIST, description: "Move para esta lista (id ou nome)." } }, ["ids"]),
    grava: true,
  });
  // O Apagar do Selecionar
  tools.push({
    nome: "apagar_tarefas",
    titulo: "Apagar várias tarefas",
    descricao: "Apaga de uma vez várias tarefas (e a repetição de cada uma), como o Apagar do Selecionar. Para marcar como feitas, use resolvia_concluir_tarefa.",
    entrada: obj({ ids: { type: "array", minItems: 1, items: { type: "string" }, description: "Os ids das tarefas (todo.lista:…)." } }, ["ids"]),
    grava: true,
    apaga: true,
  });
  // Tarefas › Selecionar › Dividir
  if (on.dividir)
    tools.push({
      nome: "dividir_tarefas",
      titulo: "Dividir as tarefas",
      descricao:
        "Reparte tarefas entre as pessoas da casa (um mutirão, a faxina de sábado). Primeiro chame sem valer: devolve a proposta, sem gravar nada. Mostre à pessoa e, com o sim dela, chame de novo com valer true, as mesmas tarefas e as trocas que ela pediu. Quem já disse que não faz uma tarefa não a recebe. Para uma tarefa só, use de_quem em resolvia_editar_tarefa.",
      entrada: obj(
        {
          ids: { type: "array", minItems: 2, items: { type: "string" }, description: "Os ids das tarefas (todo.lista:…)." },
          pessoas: { type: "array", items: { type: "string" }, description: "Os nomes de quem entra. Sem isso, quem está em casa agora." },
          por: { type: "string", enum: BY.filter((p) => p === "quantidade" || on[p === "pontos" ? "points" : "tempo"]), description: "O que fica igual para todos (quantidade, se não vier)." },
          trocas: { type: "array", items: obj({ id: { type: "string" }, pessoa: { type: "string" } }, ["id", "pessoa"]), description: "As tarefas que a pessoa quis em outra mão." },
          valer: { type: "boolean", description: "true: grava a divisão." },
          avisar: { type: "boolean", description: "Com valer: manda a parte de cada um no celular (true, se não vier)." },
        },
        ["ids"],
      ),
      grava: true,
    });
  // Os números do Relatório (Mais › Relatório), sem a lista das tarefas
  tools.push({
    nome: "relatorio",
    titulo: "Relatório",
    descricao: `Os números do Relatório do ResolvIA: quantas pendentes${on.due ? ", atrasadas e para hoje" : ""}, por lista${on.due ? ", por prazo" : ""}${on.rooms ? ", por cômodo" : ""}${on.equips ? ", por equipamento" : ""}${on.ext ? " e quem faz" : ""}. De uma lista ou de todas as que aparecem. As tarefas em si vêm de resolvia_tarefas.`,
    entrada: obj({ lista: ITEM_LIST }),
    grava: false,
  });
  // Quem consertou. O telefone não sai daqui: a ferramenta só diz se a casa o tem
  if (on.consertos) {
    tools.push(
      {
        nome: "consertos",
        titulo: "Quem consertou",
        descricao: "Os consertos e serviços de fora da casa (Mais › Consertos): quem fez, o quê, em que dia, quanto cobrou e até quando vai a garantia do serviço, do mais novo para o mais antigo. Mostra até 60: mais_antigos_fora_daqui diz quantos faltaram, e com texto você acha o resto. O telefone fica só no ResolvIA (tem_telefone diz se há um). Use quando algo quebrar de novo ou para saber quem chamar.",
        entrada: obj({ texto: { type: "string", description: "Só os que têm isto no nome, no serviço ou no equipamento." }, so_na_garantia: { type: "boolean" } }),
        grava: false,
      },
      {
        nome: "guardar_conserto",
        titulo: "Guardar um conserto",
        descricao: "Guarda quem fez um conserto ou serviço, o quê, o valor e a garantia. O telefone a pessoa põe no ResolvIA, em Mais › Consertos. Não lança o gasto no GerencIA.",
        entrada: obj(
          {
            nome: { type: "string", description: "Quem fez: a pessoa ou a empresa." },
            oque: { type: "string", description: "O que foi feito." },
            data: { type: "string", description: "AAAA-MM-DD; sem ela, hoje." },
            valor: { type: "number", description: "Em reais." },
            garantia_ate: { type: "string", description: `AAAA-MM-DD; sem ela, ${warrantyDays()} dias (o prazo da lei).` },
            ...(on.equips ? { equipamentos: { type: "array", items: { type: "string" }, description: "Os equipamentos (nome, do InventarIA)." } } : {}),
          },
          ["nome"],
        ),
        grava: true,
      },
    );
  }
  // O que só a tela fazia
  tools.push(
    {
      nome: "opcoes",
      titulo: "Opções do ResolvIA",
      descricao: "As opções de agora do ResolvIA (Mais › Configurações): controlar prazos, pontos, repetição, cômodos, equipamentos, bens, de quem é, serviços externos, notas, a exibição, os sensores e o aviso do que vence hoje (com quem recebe). Mude com resolvia_mudar_opcoes.",
      entrada: obj({}),
      grava: false,
    },
    {
      nome: "mudar_opcoes",
      titulo: "Mudar opções",
      descricao:
        "Muda opções de Mais › Configurações (só o que for mandado): controlar_prazos, pontos (o placar do CronologIA), repeticao (Repetir tarefas), comodos e equipamentos (do InventarIA), bens, de_quem_e, servicos_externos, quem_consertou (ao concluir um serviço externo, pergunta quem fez, o valor e a garantia), tenho_um_tempinho (quanto tempo cada tarefa leva, e o que cabe no tempo que há), rever_as_paradas (uma vez por mês o Agora oferece rever o que está parado), parada_depois_de (depois de quantos dias na lista uma tarefa conta como parada), dividir_as_tarefas (reparte tarefas entre quem está em casa), como_se_faz (a folha do MemorIA que explica uma tarefa), notas, concluidos_abertos, agrupar_por_dispositivo, sensores, e o aviso do que vence hoje: avisar_vencimentos, horario_aviso (HH:MM, de meia em meia hora) aviso_dias_antes (0: só no dia; 1: também na véspera), backup_sozinho (um por semana na pasta share; ligado de início) e aviso_para (as pessoas; vazia: todas).",
      entrada: obj({
        controlar_prazos: { type: "boolean" },
        pontos: { type: "boolean" },
        repeticao: { type: "boolean" },
        comodos: { type: "boolean" },
        equipamentos: { type: "boolean" },
        bens: { type: "boolean" },
        de_quem_e: { type: "boolean" },
        servicos_externos: { type: "boolean" },
        quem_consertou: { type: "boolean" },
        tenho_um_tempinho: { type: "boolean" },
        rever_as_paradas: { type: "boolean" },
        parada_depois_de: { type: "integer", description: `Quantos dias na lista até a tarefa contar como parada, de ${STALE_RANGE[0]} a ${STALE_RANGE[1]} (${STALE_DAYS} de início).` },
        dividir_as_tarefas: { type: "boolean" },
        como_se_faz: { type: "boolean" },
        notas: { type: "boolean" },
        concluidos_abertos: { type: "boolean" },
        agrupar_por_dispositivo: { type: "boolean" },
        sensores: { type: "boolean" },
        avisar_vencimentos: { type: "boolean" },
        horario_aviso: { type: "string", description: "HH:MM" },
        aviso_dias_antes: { type: "integer", minimum: 0, maximum: 30, description: "O aviso também fala do que vence daqui a N dias; 0: só no dia." },
        backup_sozinho: { type: "boolean", description: "Um backup por semana na pasta share, sem ninguém tocar. Ligado de início." },
        ...toolFields(COPY_NUMBERS),
        aviso_para: { type: "array", items: { type: "string" }, description: "Os nomes das pessoas da casa; vazia: todas." },
      }),
      grava: true,
    },
    {
      nome: "tirar_fotos",
      titulo: "Tirar fotos de uma tarefa",
      descricao: "Tira fotos de uma tarefa: as de número tal (1 é a primeira, como em resolvia_tarefas conta) ou todas. Uma foto que nenhuma tarefa usa mais é apagada.",
      entrada: obj({ id: ID, lista: ITEM_LIST, quais: { type: "array", items: { type: "integer", minimum: 1 }, description: "Os números das fotos." }, todas: { type: "boolean" } }, ["id"]),
      grava: true,
      apaga: true,
    },
    {
      // Só os nomes, nunca o conteúdo
      nome: "anexos",
      titulo: "Anexos de uma tarefa",
      descricao: "Os anexos guardados numa tarefa (fotos e PDFs, como um boleto, um orçamento ou uma nota fiscal): o nome, o tipo, o tamanho e a data de cada um, na ordem da tela. Não lê o que está dentro.",
      entrada: obj({ id: ID, lista: { ...ITEM_LIST, description: "A lista da tarefa, se o id for o nome." } }, ["id"]),
      grava: false,
    },
    ...(on.repeat
      ? [
          {
            nome: "apagar_repeticoes",
            titulo: "Apagar todas as repetições",
            descricao: "Apaga todas as tarefas que se repetem (como o Apagar todas de Mais › Configurações › Opções). As tarefas ficam; só não voltam mais sozinhas. Para uma só, use resolvia_editar_tarefa com repetir_dias 0 (ou repetir_semana [] ou repetir_dia_mes 0).",
            entrada: obj({}),
            grava: true,
            apaga: true,
          },
        ]
      : []),
    {
      nome: "fazer_backup",
      titulo: "Fazer backup",
      descricao: "Salva um backup do ResolvIA (as listas, as tarefas, as fotos e as regras) na pasta share do Home Assistant (o Backup de Mais › Configurações › Dados). Restaurar, importar e começar do zero, só pela tela.",
      entrada: obj({}),
      grava: true,
    },
    {
      nome: "agora",
      titulo: "O que vale agora",
      descricao: on.due
        ? "Em poucas linhas, as tarefas atrasadas e as que vencem hoje, as atrasadas primeiro. Para os ids e os detalhes, use resolvia_resumo."
        : "Em poucas linhas, quantas tarefas cada lista tem pendentes. Para os ids e os detalhes, use resolvia_resumo.",
      entrada: obj({}),
      grava: false,
    },
    // Os números com o sinal e, com graficos, as séries de Mais › Gráficos
    {
      nome: "indicadores",
      titulo: "Indicadores e gráficos",
      descricao:
        `A fonte para análise, "como estamos" e "o que piorou": os números de agora com o sinal (bom, ruim, neutro)${on.due ? ": atrasadas (e há 7 dias), vencem hoje" : ":"} pendentes, paradas, criadas e concluídas na semana (e na anterior), de cada pessoa as concluídas na semana e em 30 dias e as abertas${on.due ? " e atrasadas" : ""} das listas de que é dona (pessoas), e os meses do histórico (mensal). ` +
        "Com graficos: true, também a série curta de cada gráfico de Mais › Gráficos (as atrasadas ao longo do tempo, criadas × concluídas por semana, a idade das pendências, quem concluiu, as repetidas em dia × atrasadas e onde estão as pendências, com quanto cada lista e cada lugar mudou em 7 dias), para escrever a análise.",
      entrada: obj({
        graficos: { type: "boolean", description: "true: inclui as séries de cada gráfico (para uma análise)." },
        ano: { type: "integer", description: "Só o resumo daquele ano: quantas tarefas foram feitas, por pessoa e por mês." },
      }),
      grava: false,
    },
    // As tarefas abertas de cada pessoa, em números
    {
      nome: "por_pessoa",
      titulo: "Tarefas por pessoa",
      descricao:
        "Quantas tarefas abertas cada pessoa tem, pelo De quem é das listas (as listas de todos vão em da_casa), contadas como no Agora: só as listas visíveis, sem as concluídas" +
        `${on.due ? ", com as atrasadas e as de hoje" : ""}. Use para "quem tem mais coisa para fazer?".`,
      entrada: obj({}),
      grava: false,
    },
  );
  // O que o manual do app diz (manual.js), sem IA
  tools.push({ nome: "como_usar", titulo: "Como usar o ResolvIA", descricao: MANUAL.descricao(), entrada: obj({ pergunta: { type: "string", description: "A pergunta, com as palavras da pessoa." } }, ["pergunta"]), grava: false });
  return tools.filter((t) => on.ia !== false || t.nome !== "ler_arquivo").map((t) => ({ ...t, apaga: !!t.apaga }));
}

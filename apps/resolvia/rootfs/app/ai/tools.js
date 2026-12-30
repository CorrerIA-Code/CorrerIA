// The tools of the ResolvIA for the CorrerIA (the WhatsApp, the Claude and the Gemini): read the lists and change
// them. The CorrerIA lists them (GET /api/integracao/ferramentas) and calls one (POST {nome, argumentos, pessoa,
// cliente}); the answer is a text for the AI. No AI here: who thinks is the AI of the CorrerIA, the Claude or the Gemini.
// The writes do what the screen does (frontend/src/core/resolvia-panel.js: _saveItem, _toggle, _deleteItem) with the same
// functions of the server: the to-do actions of Home Assistant, the rules of Recurring and what the Store keeps by
// the name of the task (points, rooms, equipment, Serviço externo). The tools follow what is on in the app: without
// points, no points; without rooms, no rooms (the same as the screens).
import { Manual } from "../shared/manual.js";
import { MIMES, correriaFiles, inArchive } from "../shared/ai-attachments.js";
import { taskKey, externalValue, stepsList, MAX_PHOTOS } from "../data/store.js";
import { dueText, pendingIssues, charts } from "../reports/report.js";
import { label, pinned, first, following, interval, firstMonth } from "../services/repeat-types.js";
import { holiday } from "../shared/holidays.js";
import { repairOk, warrantyDays } from "../services/repairs.js";
import { TIME_MAX } from "../services/per-task.js";
import { loads, divide, sameName, BY } from "../services/split-tasks.js";
import { unknownArgument } from "../shared/correria.js";
import { readNow } from "../shared/retry.js";

const F = { CREATE: 1, DELETE: 2, UPDATE: 4, DUE_DATE: 16, DUE_DATETIME: 32, DESCRIPTION: 64 };
const has = (features, flag) => ((features || 0) & flag) === flag;
const MAX_LIMIT = 500;
const MAX_SHOW = 50; // in each part of the resumo
const WEEKDAY = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const NO_REPAIRS = "Quem consertou está desligado no ResolvIA (Mais › Configurações › Opções › Quem faz).";
const moreDays = (day, n) => {
  const d = new Date(`${day}T12:00:00Z`);
  return Number.isNaN(d.getTime()) ? "" : new Date(d.getTime() + n * 86400000).toISOString().slice(0, 10);
};
const fold = (s) =>
  String(s ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
const line = (v, max = 255) => String(v ?? "").replace(/\s+/g, " ").trim().slice(0, max);
const json = (v) => JSON.stringify(v);
const NOW_MAX = 40; // The lines of the tool agora. Com 8, as de hoje e o resto das atrasadas ficavam de fora
// the CronologIA marks the tasks it keeps here with "[cr:<tag>]" in the notes (points.js on the screen)
const MARK = /\s*\[cr:[0-9a-f]{8}\]/g;
const stripMark = (s) => String(s || "").replace(MARK, "").trim();
const markOf = (s) => (/\[cr:[0-9a-f]{8}\]/.exec(String(s || "")) || [""])[0];
const keyOf = (item) => item.uid || item.summary;
// The repetition of a rule as the tools take it ({days} or the fixed {tipo, dias | dia}), and if two are the same
const specOf = (rule) => {
  const s = !rule ? { days: 0 } : rule.tipo === "semana" ? { tipo: "semana", dias: rule.dias } : rule.tipo === "mes" ? { tipo: "mes", dia: rule.dia }
    : rule.tipo === "ano" ? { tipo: "ano", dia: rule.dia, mes: rule.mes } : rule.tipo === "meses" ? { tipo: "meses", cada: rule.cada, dia: rule.dia, desde: rule.desde } : { days: rule.days };
  return rule && rule.uteis ? { ...s, uteis: true } : s; // Somente dias úteis
};
const sameSpec = (a, rule) => JSON.stringify(a) === JSON.stringify(specOf(rule));
const repeats = (spec) => !!(spec && (spec.tipo || spec.days));
const WEEK = ["domingo", "segunda", "terca", "quarta", "quinta", "sexta", "sabado"];
const NOBODY = new Set(["ninguem", "ninguem do placar", "nenhum", "sem pontos"]);
const empty = (v) => v === undefined || v === null || v === "" || v === 0 || v === false || (Array.isArray(v) && !v.length);
// what editar_tarefa can change
const EDITS = ["texto", "prazo", "horario", "notas", "passos", "minutos", "de_quem", "como_se_faz", "chegar_em", "repetir_dias", "repetir_semana", "repetir_dia_mes", "repetir_ano", "repetir_meses", "repetir_dias_uteis", "pontos", "comodos", "equipamentos", "externo", "mover_para"];

export const INSTRUCTIONS =
  "ResolvIA: as listas de tarefas da casa no Home Assistant (afazeres, compras, manutenção), com prazos, repetição e pontos. " +
  "Datas AAAA-MM-DD (ou hoje, amanhã) e horários HH:MM. Comece por resolvia_resumo: os ids das listas (todo.…) e das tarefas " +
  "(todo.…:…) servem nas outras ferramentas. Antes de gravar, diga à pessoa o que vai ser feito.";

/** A wrong argument (400): the message says what is accepted, so the AI can try again. */
/** As fotos que o CorrerIA mandou (anexos, todas; ou só o anexo): [{jpg}] ou [{erro}] de cada uma, até 6. */
export function photosOf(attachment, attachments) {
  const has = (x) => !!x && typeof x === "object" && typeof x.b64 === "string" && !!x.b64;
  const itemList = (Array.isArray(attachments) && attachments.length ? attachments : [attachment]).filter(has).slice(0, 6);
  return itemList.map((x) => {
    const b64 = x.b64.replace(/^data:[^,]*,/, "");
    const jpg = Buffer.from(b64, "base64");
    if (jpg.length < 100 || jpg[0] !== 0xff || jpg[1] !== 0xd8) return { erro: "A foto precisa ser JPEG. Peça para a pessoa mandar como foto, não como arquivo." };
    if (jpg.length > 4 * 1024 * 1024) return { erro: "A foto é grande demais (até 4 MB). Peça uma foto menor." };
    return { jpg };
  });
}

export class ToolError extends Error {
  constructor(message) {
    super(message);
    this.status = 400;
  }
}

/** A tool that does not exist (404). */
export class UnknownTool extends Error {
  constructor(name) {
    super(`Ferramenta desconhecida: ${line(name, 60)}.`);
    this.status = 404;
  }
}

const err = (m) => new ToolError(m);

// ------------------------------------------------------------------ the list

const obj = (props, required = []) => ({ type: "object", properties: props, required, additionalProperties: false });
const DATA = { type: "string", description: "AAAA-MM-DD, hoje ou amanhã." };
const ID = { type: "string", description: "O id da tarefa (todo.lista:…, de resolvia_resumo ou resolvia_tarefas) ou o nome dela." };
const ITEM_LIST = { type: "string", description: "O id da lista (todo.…) ou o nome dela." };
export const MANUAL = new Manual("ResolvIA"); // o DOCS.md, lido na primeira pergunta
const COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite"];

/** What can be set on a task, by what is on in the app (on: {due, repeat, points, rooms, equips, ext}). */
function taskProps(on, edit) {
  const p = {
    texto: { type: "string", description: edit ? "O nome novo." : "O nome da tarefa, curto, como a pessoa escreveria. Várias de uma vez: uma por linha." },
  };
  if (on.due) {
    p.prazo = edit ? { type: "string", description: "AAAA-MM-DD, hoje ou amanhã; vazio tira o prazo." } : DATA;
    p.horario = { type: "string", description: edit ? "HH:MM; vazio deixa o dia todo." : "HH:MM (sem horário: o dia todo)." };
  }
  p.notas = { type: "string", description: edit ? "Detalhes; vazio apaga." : "Detalhes, links." };
  // Os passos de uma tarefa (ficam no ResolvIA; o Home Assistant e a Alexa mostram só a tarefa)
  p.passos = { type: "array", items: { type: "string" }, description: edit ? "Os passos da tarefa, na ordem, no lugar dos de antes (o que continua igual fica como estava, feito ou por fazer); [] tira todos." : "Os passos da tarefa, na ordem, para riscar um por um." };
  if (on.tempo) p.minutos = { type: "integer", minimum: edit ? 0 : 1, maximum: TIME_MAX, description: `Quanto tempo a tarefa leva, em minutos${edit ? "; 0 tira" : ""}.` };
  if (on.dividir) p.de_quem = { type: "string", description: `De quem é a tarefa: o nome da pessoa da casa${edit ? "; vazio tira" : ""}.` };
  if (on.folha) p.como_se_faz = { type: "string", description: `A folha do MemorIA que explica a tarefa passo a passo: o título ou o id dela${edit ? "; vazio tira" : ""}.` };
  // Os lugares do mapa do Home Assistant: quem chega recebe a tarefa no celular
  p.chegar_em = { type: "array", items: { type: "string" }, description: `Lembrar no celular de quem chegar a estes lugares do mapa do Home Assistant (["Mercado"], ["Casa"]).${edit ? " [] tira todos." : ""}` };
  if (on.repeat) {
    p.repetir_dias = { type: "integer", minimum: edit ? 0 : 1, maximum: 365, description: `Volta sozinha N dias depois de concluída (1 todo dia, 7 toda semana, 30 todo mês)${edit ? "; 0 para de repetir" : ""}.` };
    // The fixed ones, on the calendar
    p.repetir_semana = { type: "array", items: { type: "string", enum: WEEK }, description: `Repetição fixa: depois de concluída, volta no próximo dia marcado da semana (["segunda"]: toda segunda, como o lixo reciclável). No lugar de repetir_dias${edit ? "; [] para de repetir" : ""}.` };
    p.repetir_dia_mes = { type: "integer", minimum: edit ? 0 : 1, maximum: 31, description: `Repetição fixa: depois de concluída, volta todo mês nesse dia (5: todo dia 5, como uma conta; 31: o último dia do mês). No lugar de repetir_dias${edit ? "; 0 para de repetir" : ""}.` };
    p.repetir_ano = { type: "string", description: `Repetição fixa: volta todo ano nesse dia, DD/MM (10/01: todo 10 de janeiro, como o IPTU). No lugar de repetir_dias${edit ? '; "" para de repetir' : ""}.` };
    p.repetir_meses = { type: "integer", minimum: edit ? 0 : 2, maximum: 120, description: `Repetição fixa: volta de N em N meses, no dia do prazo da tarefa (sem prazo, no dia de hoje); 6 com o prazo em 10/01 volta em 10/07. No lugar de repetir_dias${edit ? "; 0 para de repetir" : ""}.` };
    p.repetir_dias_uteis = { type: "boolean", description: `Somente dias úteis: a volta que cai num fim de semana ou feriado nacional vai para o dia útil seguinte (com repetir_dias 1: todo dia útil). Junto de uma repetição${edit ? " ou sozinho, na repetição que a tarefa já tem; false desliga" : ""}.` };
  }
  if (on.points) p.pontos = { type: "integer", minimum: 0, maximum: 1000, description: `Pontos no placar do CronologIA para quem concluir${edit ? "; 0 tira" : ""}.` };
  if (on.rooms) p.comodos = { type: "array", items: { type: "string" }, description: `Os cômodos (nome ou id, do InventarIA)${edit ? "; [] tira" : ""}.` };
  if (on.equips) p.equipamentos = { type: "array", items: { type: "string" }, description: `Os equipamentos ou móveis (nome, do InventarIA); o cômodo vem deles${edit ? "; [] tira" : ""}.` };
  if (on.ext) p.externo = { type: "string", description: `Serviço externo: quem faz, de fora da casa (ex.: Eletricista); "sim" sem dizer quem${edit ? '; vazio tira' : ""}.` };
  return p;
}

const ALL_ENABLED = { due: true, repeat: true, points: true, rooms: true, equips: true, ext: true, consertos: true, tempo: true, dividir: true, folha: true, owners: true };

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
      descricao: "As tarefas apagadas nos últimos 30 dias, a mais nova primeiro, com o id para resolvia_trazer_de_volta.",
      entrada: obj({}),
      grava: false,
    },
    {
      nome: "trazer_de_volta",
      titulo: "Trazer de volta",
      descricao: "Põe de volta na lista uma tarefa apagada nos últimos 30 dias (o id de resolvia_apagados, ou o da resposta de resolvia_apagar_tarefa, para desfazer): com o prazo, as notas, a repetição e o resto.",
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
    descricao: `As tarefas que a IA do ResolvIA escolheu para começar agora (o Comece por aqui do Agora), com o porquê de cada uma e quando escolheu. Use para "o que eu faço agora?". Com de_novo true, pede à IA para escolher de novo agora, com as pendentes de hoje (gasta uma chamada da IA).${on.tempo ? " Com minutos, o que cabe nesse tempo: «tenho 20 minutos, o que dá para fazer?»." : ""}`,
    entrada: obj({ de_novo: { type: "boolean" }, ...(on.tempo ? { minutos: { type: "integer", minimum: 1, maximum: TIME_MAX } } : {}) }),
    grava: false,
  });
  tools.push(
    {
      nome: "nova_lista",
      titulo: "Nova lista",
      descricao: "Cria uma lista de tarefas no Home Assistant (uma Lista de tarefas local), com a cor no ResolvIA.",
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
    entrada: obj({ ids: { type: "array", minItems: 1, maxItems: 100, items: { type: "string" }, description: "Os ids das tarefas (todo.lista:…)." }, ...batch, mover_para: { ...ITEM_LIST, description: "Move para esta lista (id ou nome)." } }, ["ids"]),
    grava: true,
  });
  // O Apagar do Selecionar
  tools.push({
    nome: "apagar_tarefas",
    titulo: "Apagar várias tarefas",
    descricao: "Apaga de uma vez várias tarefas (e a repetição de cada uma), como o Apagar do Selecionar. Para marcar como feitas, use resolvia_concluir_tarefa.",
    entrada: obj({ ids: { type: "array", minItems: 1, maxItems: 100, items: { type: "string" }, description: "Os ids das tarefas (todo.lista:…)." } }, ["ids"]),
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
          ids: { type: "array", minItems: 2, maxItems: 100, items: { type: "string" }, description: "Os ids das tarefas (todo.lista:…)." },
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
        descricao: "Os consertos e serviços de fora da casa (Mais › Consertos): quem fez, o quê, em que dia, quanto cobrou e até quando vai a garantia do serviço, do mais novo para o mais antigo. O telefone fica só no ResolvIA (tem_telefone diz se há um). Use quando algo quebrar de novo ou para saber quem chamar.",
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
        "Muda opções de Mais › Configurações (só o que for mandado): controlar_prazos, pontos (o placar do CronologIA), repeticao (Repetir tarefas), comodos e equipamentos (do InventarIA), bens, de_quem_e, servicos_externos, quem_consertou (ao concluir um serviço externo, pergunta quem fez, o valor e a garantia), tenho_um_tempinho (quanto tempo cada tarefa leva, e o que cabe no tempo que há), rever_as_paradas (uma vez por mês o Agora oferece rever o que está parado há mais de 30 dias), dividir_as_tarefas (reparte tarefas entre quem está em casa), como_se_faz (a folha do MemorIA que explica uma tarefa), notas, concluidos_abertos, agrupar_por_dispositivo, sensores, e o aviso do que vence hoje: avisar_vencimentos, horario_aviso (HH:MM, de meia em meia hora) aviso_dias_antes (0: só no dia; 1: também na véspera), backup_sozinho (um por semana na pasta share; ligado de início) e aviso_para (as pessoas; vazia: todas).",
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
        `A fonte para análise, "como estamos" e "o que piorou": os números de agora com o sinal (bom, ruim, neutro)${on.due ? ": atrasadas (e há 7 dias), vencem hoje" : ":"} pendentes, paradas há mais de 30 dias, criadas e concluídas na semana (e na anterior), de cada pessoa as concluídas na semana e em 30 dias e as abertas${on.due ? " e atrasadas" : ""} das listas de que é dona (pessoas), e os meses do histórico (mensal). ` +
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
  // O que o manual do app diz (shared/manual.js), sem IA
  tools.push({ nome: "como_usar", titulo: "Como usar o ResolvIA", descricao: MANUAL.descricao(), entrada: obj({ pergunta: { type: "string", description: "A pergunta, com as palavras da pessoa." } }, ["pergunta"]), grava: false });
  return tools.map((t) => ({ ...t, apaga: !!t.apaga }));
}

// ------------------------------------------------------------------ dates

/** A real day of the calendar? */
function realDay(y, m, d) {
  const t = new Date(y, m - 1, d);
  return t.getFullYear() === y && t.getMonth() === m - 1 && t.getDate() === d;
}

/** "AAAA-MM-DD" from what the AI wrote: 2026-11-09, 09/11/2026, 09/11, hoje, amanhã, ontem. */
export function parseDate(v, now = new Date()) {
  const s = fold(v);
  const base = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const rel = { hoje: 0, amanha: 1, ontem: -1, "depois de amanha": 2 }[s];
  if (rel !== undefined) return ymd(new Date(base.getFullYear(), base.getMonth(), base.getDate() + rel));
  let m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
  let y, mo, d;
  if (m) [y, mo, d] = [+m[1], +m[2], +m[3]];
  else if ((m = /^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/.exec(s))) [y, mo, d] = [m[3] ? +m[3] : base.getFullYear(), +m[2], +m[1]];
  if (!y || !realDay(y, mo, d)) throw err(`Data inválida: ${line(v, 40)}. Use AAAA-MM-DD (ou hoje, amanhã).`);
  return `${y}-${pad(mo)}-${pad(d)}`;
}

/** "HH:MM" from 14:30, 9:00, 9h, 14h30. */
export function parseTime(v) {
  const m = /^(\d{1,2})(?:[:h](\d{2})?)?$/.exec(fold(v).replace(/\s/g, ""));
  if (!m || +m[1] > 23 || (m[2] && +m[2] > 59)) throw err(`Horário inválido: ${line(v, 20)}. Use HH:MM.`);
  return `${pad(+m[1])}:${m[2] || "00"}`;
}

/** The due of an item in local parts: {date, time} (time null for a whole day), or null. */
function dueParts(due) {
  if (!due) return null;
  if (/^\d{4}-\d{2}-\d{2}$/.test(due)) return { date: due, time: null };
  const at = new Date(due);
  if (Number.isNaN(at.getTime())) return null;
  return { date: ymd(at), time: `${pad(at.getHours())}:${pad(at.getMinutes())}` };
}

/** The fields of a to-do action for a deadline (the same as _dueFields on the screen). */
function dueFields(features, date, time, clearing) {
  if (!date) {
    if (!clearing) return {};
    if (has(features, F.DUE_DATE)) return { due_date: null };
    if (has(features, F.DUE_DATETIME)) return { due_datetime: null };
    return {};
  }
  if (time && has(features, F.DUE_DATETIME)) return { due_datetime: `${date} ${time}:00` };
  if (has(features, F.DUE_DATE)) return { due_date: date };
  if (has(features, F.DUE_DATETIME)) return { due_datetime: `${date} ${time || "09:00"}:00` };
  return {};
}

// ------------------------------------------------------------------ the tools

export class Tools {
  /**
   * ctx: {lists() → [{id, name, features, hidden, owner, unavailable, due}] in the order of the app, items(id) → the
   * items of a list (fresh), call(service, data, entityId) → a to-do action of Home Assistant, store, recurring,
   * placar, inventaria, on() → {due, repeat, points, rooms, equips, ext}, userOf(pessoa) → the user id of Home Assistant
   * of that person, pointsPlan(msg) and pointsDone(msg) (the same as resolvia/points/done), roomsFromEquips(list,
   * summary), changed() (tells the CronologIA), now() → ms}.
   */
  constructor(ctx) {
    this.c = ctx;
    this.mudas = new Set(); // the lists whose last reading failed
  }

  lista() {
    return toolList(this.c.on());
  }

  /** Runs a tool and returns the text for the AI. Throws ToolError (400) or UnknownTool (404). */
  async callFn(name, arguments_, { pessoa: person = null, anexo: attachment = null, anexos: attachments = null } = {}) {
    const a = arguments_ && typeof arguments_ === "object" && !Array.isArray(arguments_) ? arguments_ : {};
    const on = this.c.on();
    const run = {
      resumo: () => this.resumo(on, person),
      tarefas: () => this.tarefas(a, on),
      relatorio: () => this.relatorio(a, on),
      repeticoes: () => this.repeticoes(on, a),
      consertos: () => this.consertos(on, a),
      guardar_conserto: () => this.storeFix(on, a),
      pontos: () => this.pontos(on, person),
      criar_tarefa: () => this.criar(a, on, photosOf(attachment, attachments)),
      editar_tarefa: () => this.editar(a, on, photosOf(attachment, attachments)),
      concluir_tarefa: () => this.concluir(a, on, person),
      lembrar_alguem: () => this.remindSomeone(a, person),
      apagar_tarefa: () => this.apagar(a),
      apagados: () => this.apagados(),
      trazer_de_volta: () => this.bringBack(a),
      anexar_foto: () => this.attachPhoto(a, attachment, attachments),
      comece_por_aqui: () => this.begin(a, on),
      opcoes: () => this.opcoes(on),
      como_usar: () => this.howUse(a, on),
      mudar_opcoes: () => this.changeOptions(a),
      tirar_fotos: () => this.removePhotos(a),
      anexos: () => this.anexos(a),
      apagar_repeticoes: () => this.deleteRepeats(on),
      fazer_backup: () => this.makeBackup(),
      nova_lista: () => this.newList(a),
      editar_lista: () => this.editList(a, on),
      ler_arquivo: () => this.readFile(a, attachment, attachments),
      alterar_tarefas: () => this.updateSeveral(a, on),
      apagar_tarefas: () => this.deleteSeveral(a),
      dividir_tarefas: () => this.dividir(a),
      agora: () => this.agora(on),
      por_pessoa: () => this.byPerson(on),
      indicadores: () => this.indicadores(a),
    }[String(name || "")];
    if (!run) throw new UnknownTool(name);
    const fields = (isEnabled) => Object.keys((toolList(isEnabled).find((f) => f.nome === String(name)) || { entrada: obj({}) }).entrada.properties);
    const leftover = unknownArgument(a, fields(ALL_ENABLED), fields(on));
    if (leftover) throw err(leftover);
    await this.getToKnow(a, on);
    return run();
  }

  /** O cômodo ou o item cadastrado agora no InventarIA não está na última leitura: lê de novo, antes de dizer que não existe. */
  async getToKnow(a, on) {
    try {
      if (on.rooms && a.comodo) this.roomIds(a.comodo);
      if (on.rooms && a.comodos) this.roomIds(a.comodos);
      if (on.equips && a.equipamentos) this.equipIds(a.equipamentos);
    } catch {
      await readNow(this.c.inventaria);
    }
  }

  /** O Alterar do Selecionar: a mesma mudança em várias tarefas, uma por uma, pelo editar (as mesmas regras). */
  async updateSeveral(a, on) {
    const ids = Array.isArray(a.ids) ? [...new Set(a.ids.filter((x) => typeof x === "string" && x.trim()))].slice(0, 100) : [];
    if (!ids.length) throw err("ids: a lista dos ids das tarefas (de resolvia_tarefas).");
    const fields = {};
    for (const k of EDITS) if (k !== "texto" && k !== "notas" && a[k] !== undefined && a[k] !== null) fields[k] = a[k];
    if (!Object.keys(fields).length) throw err(`Diga o que muda: ${EDITS.filter((k) => k !== "texto" && k !== "notas").join(", ")}.`);
    const failures = [];
    let doneList = 0;
    for (const id of ids) {
      try {
        await this.editar({ id, ...fields }, on);
        doneList += 1;
      } catch (e) {
        if (!(e instanceof ToolError)) throw e;
        failures.push(`${id}: ${e.message}`);
      }
    }
    if (!doneList) throw err(`Nenhuma mudou. ${failures.join(" ")}`);
    return `${doneList} ${doneList === 1 ? "tarefa alterada" : "tarefas alteradas"}.${failures.length ? ` Não deu em ${failures.length}: ${failures.join(" ")}` : ""}`;
  }

  /** A mesma conta da tela (services/split-tasks.js): sem valer, só a proposta. */
  async dividir(a) {
    const st = this.c.store;
    const ids = [...new Set((Array.isArray(a.ids) ? a.ids : []).filter((x) => typeof x === "string" && x.trim()))].slice(0, 100);
    if (ids.length < 2) throw err("ids: duas tarefas ou mais (os ids de resolvia_tarefas).");
    const home = await this.c.divisao.pessoas();
    const finds = (n) => {
      const p = home.find((x) => sameName(x.name) === sameName(n));
      if (!p) throw err(`Não achei ${line(n, 40)} na casa. As pessoas: ${home.map((x) => x.name).join(", ") || "nenhuma"}.`);
      return p.name;
    };
    const requested = Array.isArray(a.pessoas) && a.pessoas.length ? [...new Set(a.pessoas.map(finds))] : home.filter((p) => p.home !== false).map((p) => p.name);
    if (requested.length < 2) throw err(`Para dividir, diga pelo menos duas pessoas. As da casa: ${home.map((x) => x.name).join(", ") || "nenhuma"}.`);
    const lists = await this.lists();
    const by = BY.includes(a.por) ? a.por : "quantidade";
    const tasks = new Map(); // dois itens com o mesmo nome na lista dividem o que o app guarda
    const doId = new Map();
    for (const id of ids) {
      const { list, item } = await this.findTask(lists, { id });
      const k = `${list.id}|${taskKey(item.summary)}`;
      doId.set(id, k);
      tasks.set(k, { k, id, list: list.id, nome: item.summary, pontos: st.pointsFor(list.id, item.summary) || 0, m: (st.ofTask("tempos", list.id, item.summary) || {}).m || 0, nao: st.ofTask("nao_faz", list.id, item.summary) || [] });
    }
    const itemList = [...tasks.values()];
    const src = divide(itemList, requested, by);
    for (const t of Array.isArray(a.trocas) ? a.trocas : []) {
      if (!doId.has(t && t.id)) throw err("trocas: use os ids de ids.");
      src[doId.get(t.id)] = finds(t.pessoa);
    }
    const who = [...new Set([...requested, ...Object.values(src).filter(Boolean)])];
    const account = loads(itemList, who, by, src);
    const parts = who.map((p) => {
      const c = account.get(p);
      const total = [`${c.n} ${c.n === 1 ? "tarefa" : "tarefas"}`, by === "tempo" && c.m ? `${c.m} min` : "", by === "pontos" && c.pontos ? `${c.pontos} pontos` : ""].filter(Boolean).join(", ");
      return [`${p} (${total}):`, ...itemList.filter((t) => src[t.k] === p).map((t) => `- ${stripMark(t.nome)} (id ${t.id})`)].join("\n");
    });
    const leftover = itemList.filter((t) => !src[t.k]);
    if (leftover.length) parts.push(["Ninguém faz:", ...leftover.map((t) => `- ${stripMark(t.nome)} (id ${t.id})`)].join("\n"));
    if (a.valer !== true) return `Proposta (nada gravado):\n${parts.join("\n")}`;
    if (leftover.length === itemList.length) throw err("Ninguém faz essas tarefas. Diga outras pessoas ou use trocas.");
    const failed = await this.c.divisao.grava(itemList.filter((t) => src[t.k]).map((t) => ({ entity_id: t.list, summary: t.nome, quem: src[t.k] })), a.avisar !== false);
    return `Dividido:\n${parts.join("\n")}${failed.length ? `\nO aviso não chegou a ${failed.join(", ")}.` : ""}`;
  }

  /** O Apagar do Selecionar: cada tarefa pelo apagar (as mesmas regras); o que não dá vem dito. */
  async deleteSeveral(a) {
    const ids = Array.isArray(a.ids) ? [...new Set(a.ids.filter((x) => typeof x === "string" && x.trim()))].slice(0, 100) : [];
    if (!ids.length) throw err("ids: a lista dos ids das tarefas (de resolvia_tarefas).");
    const failures = [];
    let doneList = 0;
    for (const id of ids) {
      try {
        await this.apagar({ id });
        doneList += 1;
      } catch (e) {
        if (!(e instanceof ToolError)) throw e;
        failures.push(`${id}: ${e.message}`);
      }
    }
    if (!doneList) throw err(`Nenhuma foi apagada. ${failures.join(" ")}`);
    return `${doneList} ${doneList === 1 ? "tarefa apagada" : "tarefas apagadas"}.${failures.length ? ` Não deu em ${failures.length}: ${failures.join(" ")}` : ""}`;
  }

  // ---------------------------------------------------------------- Comece por aqui e as listas

  async begin(a = {}, on = {}) {
    if (on.tempo && a.minutos) return this.fitsIn(Number(a.minutos), on);
    // De_novo pede à IA de novo, com as pendentes como a tela manda (o _askAi do suggest.js)
    if (a.de_novo === true) {
      if (!this.c.runSuggest) throw err("O Comece por aqui não está disponível agora.");
      const items = await this.itemsToSuggest(on);
      if (!items.length) return "Nenhuma tarefa pendente nas listas ativas: nada para escolher.";
      try {
        await this.c.runSuggest(items);
      } catch (e) {
        throw err(`A IA do ResolvIA não escolheu agora: ${line(e.message, 200)}`);
      }
    }
    const s = this.c.suggest ? this.c.suggest() : null;
    if (!s || !s.picks || !s.picks.length) return "A IA ainda não escolheu por onde começar: abra o Agora no ResolvIA (o Comece por aqui pede à IA).";
    const lists = await this.lists();
    const out = [];
    for (const p of s.picks) {
      const [lid, uid] = String(p.key || "").split("|");
      const list = lists.find((l) => l.id === lid);
      if (!list) continue;
      const item = (await this.items(list)).find((i) => i.uid === uid && i.status !== "completed");
      if (item) out.push(`- ${stripMark(item.summary)} (${list.name}; id ${list.id}:${item.uid})${p.motivo ? `: ${line(p.motivo, 200)}` : ""}`);
    }
    const when = new Date(s.at);
    const day = ymd(when) === ymd(this.now()) ? `hoje às ${pad(when.getHours())}:${pad(when.getMinutes())}` : `em ${pad(when.getDate())}/${pad(when.getMonth() + 1)}`;
    if (!out.length) return `As tarefas que a IA escolheu (${day}) já foram feitas. Abra o Agora no ResolvIA para ela escolher de novo.`;
    return [`Comece por aqui (escolhidas pela IA ${day}):`, ...out].join("\n");
  }

  /** O que cabe no tempo que a pessoa tem: o atrasado, o de hoje e, depois, o que espera há mais tempo. */
  async fitsIn(min, on) {
    const st = this.c.store;
    const items = (await this.itemsToSuggest(on)).filter((i) => !i.externo); // o serviço de fora não é da casa fazer
    const with_ = items.map((i) => ({ ...i, t: st.ofTask("tempos", i.key.slice(0, i.key.indexOf("|")), i.texto) }));
    const theyFit = with_.filter((i) => i.t && i.t.m <= min).sort((a, b) => (a.prazo ?? 999) - (b.prazo ?? 999) || (b.dias || 0) - (a.dias || 0));
    const without = with_.filter((i) => !i.t).length;
    const missing = without ? `\n${without === 1 ? "1 tarefa não tem" : `${without} tarefas não têm`} o tempo dito: diga com resolvia_editar_tarefa (minutos).` : "";
    if (!theyFit.length) return `Nada cabe em ${min} minutos.${missing}`;
    return `Cabe em ${min} minutos:\n${theyFit.slice(0, 5).map((i) => `- ${i.texto} (${i.lista}; ${i.t.ia ? "cerca de " : ""}${i.t.m} min; id ${i.key.replace(/^([^|]*)\|/, "$1:")})${i.prazo == null ? "" : i.prazo < 0 ? ": atrasada" : i.prazo === 0 ? ": vence hoje" : ""}`).join("\n")}${missing}`;
  }

  /** As pendentes das listas ativas, com o que a IA do Comece por aqui leva (o _askAi do suggest.js). */
  async itemsToSuggest(on) {
    const now = this.now();
    const ages = this.c.ages ? this.c.ages() : {};
    const st = this.c.store;
    const out = [];
    const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    for (const l of (await this.lists()).filter((x) => !x.hidden && !x.unavailable && x.features & F.UPDATE)) {
      const isAccepted = has(l.features, F.DUE_DATE) || has(l.features, F.DUE_DATETIME);
      for (const i of await this.items(l)) {
        if (i.status === "completed" || !i.uid || !String(i.summary || "").trim()) continue;
        const due = dueParts(i.due);
        const dueDay = due ? new Date(`${due.date}T00:00:00`) : null;
        // numa lista que não aceita prazo, a data é "desde quando"; com o Controlar prazos desligado (no app ou na lista), a de uma que aceita não
        // diz nada, como na tela (o _sinceDate do suggest.js)
        const since = !isAccepted && dueDay;
        const seen = Number((ages[l.id] || {})[i.uid]) || 0;
        const days = since ? Math.max(0, Math.round((day(now) - dueDay.getTime()) / 86400000)) : seen ? Math.max(0, Math.floor((now.getTime() - seen) / 86400000)) : null;
        const rule = on.repeat ? this.ruleOf(l.id, i) : null;
        const ext = on.ext ? st.externalFor(l.id, i.summary) : null;
        out.push({
          key: `${l.id}|${i.uid}`,
          lista: l.name,
          texto: stripMark(i.summary),
          dias: days,
          pontos: on.points ? st.pointsFor(l.id, i.summary) || 0 : 0,
          repete: rule ? interval(rule) : 0,
          comodo: on.rooms ? st.roomsFor(l.id, i.summary).map((id) => this.c.inventaria.nameOf(id)).filter(Boolean).join(", ") : "",
          equipamento: on.equips ? st.equipsFor(l.id, i.summary).map((id) => (this.c.inventaria.state.itens.find((x) => x.id === id) || {}).nome).filter(Boolean).join(", ") : "",
          externo: ext === true ? "sim" : ext || "",
          prazo: l.due && dueDay ? Math.round((dueDay.getTime() - day(now)) / 86400000) : null,
        });
        if (out.length >= 150) return out;
      }
    }
    return out;
  }

  // ---------------------------------------------------------------- As opções, as fotos, as repetições e o backup

  async homePeople() {
    return this.c.recipients ? await this.c.recipients() : [];
  }

  async howUse(a, on) {
    const question = String(a.pergunta || "").trim().slice(0, 300);
    if (!question) throw err("pergunta: o que a pessoa quer saber fazer no ResolvIA.");
    return MANUAL.resposta(question, await this.opcoes(on));
  }

  async opcoes(on = {}) {
    const app = this.c.prefs ? this.c.prefs() : {};
    const peopleList = await this.homePeople();
    const to = Array.isArray(app.due_alert_people) ? app.due_alert_people.map((id) => (peopleList.find((p) => p.id === id) || { name: id }).name) : "todas";
    return json({
      controlar_prazos: app.due_off !== true,
      pontos: !!app.points_on,
      repeticao: !!on.repeat,
      comodos: !!app.rooms_on,
      equipamentos: !!app.equips_on,
      bens: app.bens_on === true,
      de_quem_e: !!app.owners_on,
      servicos_externos: app.ext_off !== true,
      quem_consertou: app.consertos_on === true,
      tenho_um_tempinho: app.tempo_on === true,
      rever_as_paradas: app.rever_on === true,
      dividir_as_tarefas: app.dividir_on === true,
      como_se_faz: app.folhas_on === true,
      notas: app.notes_off !== true,
      concluidos_abertos: !!app.show_done,
      agrupar_por_dispositivo: app.group_by_device !== false,
      sensores: app.sensors_on === true,
      usar_ia: !app.ai_off,
      aviso_do_que_vence_hoje: { ligado: app.due_alert === true, horario: app.due_alert_time || "08:00", dias_antes: app.due_alert_days || 0, para: to },
      backup_sozinho: app.backup_auto !== false,
      pessoas: peopleList.map((p) => p.name),
    });
  }

  async changeOptions(a) {
    const CH = [
      ["controlar_prazos", "due_off", (v) => (v ? null : true), "controlar prazos"],
      ["pontos", "points_on", (v) => v, "pontos"],
      ["repeticao", "repeat_on", (v) => v, "Repetir tarefas"],
      ["comodos", "rooms_on", (v) => v, "cômodos"],
      ["equipamentos", "equips_on", (v) => v, "equipamentos"],
      ["bens", "bens_on", (v) => v, "bens"],
      ["de_quem_e", "owners_on", (v) => v, "De quem é"],
      ["servicos_externos", "ext_off", (v) => (v ? null : true), "serviços externos"],
      ["quem_consertou", "consertos_on", (v) => (v ? true : null), "Quem consertou"],
      ["tenho_um_tempinho", "tempo_on", (v) => (v ? true : null), "Tenho um tempinho"],
      ["rever_as_paradas", "rever_on", (v) => (v ? true : null), "Rever as paradas"],
      ["dividir_as_tarefas", "dividir_on", (v) => (v ? true : null), "Dividir as tarefas"],
      ["como_se_faz", "folhas_on", (v) => (v ? true : null), "Como se faz"],
      ["notas", "notes_off", (v) => (v ? null : true), "notas"],
      ["concluidos_abertos", "show_done", (v) => v, "concluídos abertos"],
      ["agrupar_por_dispositivo", "group_by_device", (v) => v, "agrupar por dispositivo"],
      ["sensores", "sensors_on", (v) => v, "sensores no Home Assistant"],
      ["avisar_vencimentos", "due_alert", (v) => v, "aviso do que vence hoje"],
      ["backup_sozinho", "backup_auto", (v) => (v ? null : false), "backup sozinho"],
    ];
    const p = {};
    const mud = [];
    for (const [k, key, val, labelText] of CH) {
      if (a[k] === undefined) continue;
      if (typeof a[k] !== "boolean") throw err(`${k}: true ou false.`);
      p[key] = val(a[k]);
      mud.push(`${labelText} ${a[k] ? "ligado" : "desligado"}`);
    }
    if ((a.comodos === false || a.equipamentos === false) && a.bens === true) throw err("bens vale com os cômodos ou os equipamentos ligados.");
    if (a.horario_aviso !== undefined) {
      const h = line(a.horario_aviso, 5);
      if (!/^([01]\d|2[0-3]):(00|30)$/.test(h)) throw err("horario_aviso: HH:MM, de meia em meia hora (como 07:30).");
      p.due_alert_time = h;
      mud.push(`aviso às ${h}`);
    }
    if (a.aviso_dias_antes !== undefined) {
      const n = a.aviso_dias_antes;
      if (!Number.isInteger(n) || n < 0 || n > 30) throw err("aviso_dias_antes: de 0 a 30.");
      p.due_alert_days = n || null;
      mud.push(n ? `aviso também ${n === 1 ? "na véspera" : `${n} dias antes`}` : "aviso só no dia");
    }
    if (a.aviso_para !== undefined) {
      if (!Array.isArray(a.aviso_para)) throw err("aviso_para: a lista das pessoas (vazia: todas).");
      const peopleList = await this.homePeople();
      const ids = [];
      for (const v of a.aviso_para) {
        const n = fold(v);
        const foot = peopleList.find((x) => fold(x.name) === n) || peopleList.find((x) => n && fold(x.name).split(" ")[0] === n);
        if (!foot) throw err(`aviso_para: ${line(v, 40) || "(vazio)"} não é uma pessoa da casa. As pessoas: ${peopleList.map((x) => x.name).join(", ") || "nenhuma"}.`);
        if (!ids.includes(foot.id)) ids.push(foot.id);
      }
      p.due_alert_people = ids.length ? ids : null;
      mud.push(ids.length ? `o aviso vai para ${ids.map((id) => peopleList.find((x) => x.id === id).name).join(", ")}` : "o aviso vai para todas as pessoas");
    }
    if (!mud.length) throw err("Nada a mudar: mande ao menos uma opção. As de agora estão em resolvia_opcoes.");
    this.c.setApp(p);
    return `Opções mudadas: ${mud.join("; ")}.`;
  }

  /** Os nomes dos anexos de uma tarefa (o tipo, o tamanho e a data); o conteúdo, nunca. */
  async anexos(a) {
    const ymdLocal = (ms) => {
      const d = new Date(ms);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    };
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const files = this.c.store.photosFor(list.id, item.summary);
    const info = (f) => (this.c.anexoInfo ? this.c.anexoInfo(f) : {});
    const kb = (n) => (n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
    return {
      tarefa: item.summary,
      lista: list.name,
      anexos: files.map((f, k) => {
        const x = info(f);
        const kind = x.tipo || f.split(".").pop().toUpperCase();
        return { numero: k + 1, nome: x.nome || (kind === "PDF" ? `PDF ${k + 1}` : `Foto ${k + 1}`), tipo: kind, tamanho: x.tam ? kb(x.tam) : "", em: x.em ? ymdLocal(x.em) : "" };
      }),
    };
  }

  async removePhotos(a) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const cur = this.c.store.photosFor(list.id, item.summary);
    if (!cur.length) throw err(`${item.summary} não tem fotos.`);
    let stays;
    if (a.todas === true) stays = [];
    else {
      const whichOnes = Array.isArray(a.quais) ? [...new Set(a.quais.map((n) => Math.round(Number(n))))] : [];
      if (!whichOnes.length) throw err(`Diga quais (os números, de 1 a ${cur.length}) ou todas true.`);
      const outside = whichOnes.find((n) => !(n >= 1 && n <= cur.length));
      if (outside !== undefined) throw err(`${item.summary} tem ${cur.length === 1 ? "1 foto" : `${cur.length} fotos`}: a ${outside} não existe.`);
      stays = cur.filter((_, k) => !whichOnes.includes(k + 1));
    }
    this.c.setPhotos(list.id, item.summary, stays);
    this.c.changed();
    const removed = cur.length - stays.length;
    return `${removed === 1 ? "1 foto tirada" : `${removed} fotos tiradas`} de ${item.summary} (${list.name})${stays.length ? `; ${stays.length === 1 ? "fica 1" : `ficam ${stays.length}`}` : ""}.`;
  }

  async deleteRepeats(on) {
    if (!on.repeat) throw err("Repetir tarefas está desligado no ResolvIA.");
    const n = this.c.clearRules();
    return n ? `${n === 1 ? "1 repetição apagada" : `${n} repetições apagadas`}: as tarefas ficam, só não voltam mais sozinhas.` : "Não havia repetições.";
  }

  async makeBackup() {
    if (!this.c.backup) throw err("O backup não está disponível agora.");
    const out = await this.c.backup();
    return `Backup salvo em ${out.folder}/${out.name}.`;
  }

  async newList(a) {
    const name = line(a.nome, 60);
    if (!name) throw err("Falta o nome da lista.");
    if (a.cor !== undefined && !COLORS.includes(a.cor)) throw err(`cor: ${COLORS.join(", ")}.`);
    const lists = await this.lists();
    const isEqual = lists.find((l) => fold(l.name) === fold(name));
    if (isEqual) throw err(`Já existe a lista ${isEqual.name}.`);
    if (!this.c.createList) throw err("Não dá para criar a lista daqui: crie no Home Assistant, em Configurações › Dispositivos e serviços › Adicionar integração › Lista de tarefas local.");
    let id;
    try {
      id = await this.c.createList(name);
    } catch {
      throw err(`O Home Assistant não criou a lista. Crie em Configurações › Dispositivos e serviços › Adicionar integração › Lista de tarefas local.`);
    }
    if (id && a.cor) this.c.store.setListPrefs(id, { color: a.cor });
    if (this.c.changed) this.c.changed();
    return `Lista criada: ${name}${a.cor ? `, ${a.cor}` : ""}.${id ? ` id: ${id}` : ""}`;
  }

  async editList(a, on) {
    const lists = await this.lists();
    const list = this.findList(lists, a.lista);
    const ch = {};
    const mud = [];
    if (a.nome !== undefined) {
      const name = line(a.nome, 80);
      if (!name) throw err("O nome ficou vazio.");
      if (lists.some((l) => l.id !== list.id && fold(l.name) === fold(name))) throw err(`Já existe a lista ${name}.`);
      ch.name = name;
      mud.push(`nome ${name}`);
    }
    if (a.cor !== undefined) {
      if (!COLORS.includes(a.cor)) throw err(`cor: ${COLORS.join(", ")}.`);
      ch.color = a.cor;
      mud.push(`cor ${a.cor}`);
    }
    if (a.de_quem !== undefined) {
      if (!on.owners) throw err("O De quem é está desligado no ResolvIA (Mais › Configurações › Opções › Exibição).");
      const q = line(a.de_quem, 80);
      ch.owner = !q || fold(q) === "todos" ? "" : q;
      mud.push(ch.owner ? `de ${ch.owner}` : "de todos");
    }
    if (a.ativa !== undefined) {
      if (typeof a.ativa !== "boolean") throw err("ativa: true ou false.");
      ch.hidden = !a.ativa;
      mud.push(a.ativa ? "ativa" : "desmarcada (no fim, recolhida)");
    }
    if (!mud.length) throw err(`Diga o que muda: nome, cor${on.owners ? ", de_quem" : ""} ou ativa.`);
    this.c.store.setListPrefs(list.id, ch);
    if (this.c.changed) this.c.changed();
    return `Lista ${list.name}: ${mud.join(", ")}.`;
  }

  // ---------------------------------------------------------------- helpers

  now() {
    return new Date(this.c.now());
  }

  async lists() {
    return this.c.lists();
  }

  /** A list by its id or its name (accents and case ignored; the start of the name when only one starts so). */
  findList(lists, v, what = "Lista") {
    const s = line(v, 120);
    const n = fold(s);
    const found = lists.find((l) => l.id === s) || lists.find((l) => fold(l.name) === n) || (n ? lists.filter((l) => fold(l.name).includes(n)) : []);
    if (found && !Array.isArray(found)) return found;
    if (found.length === 1) return found[0];
    throw err(`${what} não encontrada: ${s || "(vazio)"}. As listas: ${lists.map((l) => `${l.name} (${l.id})`).join(", ") || "nenhuma"}.`);
  }

  /** The items of a list ([] when it does not answer: semResposta says which ones). */
  async items(list) {
    if (list.unavailable) return [];
    try {
      const items = await this.c.items(list.id);
      this.mudas.delete(list.id);
      return items;
    } catch {
      this.mudas.add(list.id);
      return [];
    }
  }

  /**
   * The names of the lists that did not answer (out in Home Assistant, or the reading failed): without them, an answer with tasks missing looked
   * complete. The hidden ones only when asked by name.
   */
  noResponse(lists, requested = false) {
    return lists.filter((l) => (requested || !l.hidden) && (l.unavailable || this.mudas.has(l.id))).map((l) => l.name);
  }

  /** The repeat rule of an item (by its uid, or by the name of a pending one not yet bound), or null. */
  ruleOf(listId, item) {
    return Object.values(this.c.store.rules).find((r) => r.entity_id === listId && (r.uid ? r.uid === item.uid : item.status !== "completed" && r.match === item.summary)) || null;
  }

  /**
   * A task by its id ("todo.casa:u3") or its name (in the list given, or in all of them; the pending one first).
   * Returns {list, item}.
   */
  async findTask(lists, a) {
    const id = line(a.id, 600);
    if (!id) throw err("Falta o id da tarefa.");
    const m = /^(todo\.[a-z0-9_]+):(.+)$/.exec(id);
    if (m) {
      const list = lists.find((l) => l.id === m[1]);
      const item = list && (await this.items(list)).find((i) => keyOf(i) === m[2]);
      if (!item) throw err(`Tarefa não encontrada: ${id}. Busque com resolvia_tarefas.`);
      return { list, item };
    }
    const where = a.lista ? [this.findList(lists, a.lista)] : lists.filter((l) => !l.unavailable);
    const n = taskKey(id);
    const all = [];
    for (const list of where) for (const item of await this.items(list)) all.push({ list, item });
    const same = all.filter((x) => taskKey(x.item.summary) === n);
    let hit = same.length ? same : all.filter((x) => taskKey(x.item.summary).includes(n));
    if (hit.length > 1) {
      const pending = hit.filter((x) => x.item.status !== "completed");
      if (pending.length) hit = pending;
    }
    if (hit.length === 1) return hit[0];
    if (!hit.length) throw err(`Tarefa não encontrada: ${id}. Busque com resolvia_tarefas.`);
    throw err(`Mais de uma tarefa com esse nome: ${hit.slice(0, 10).map((x) => `${x.item.summary} (${x.list.name}, id ${x.list.id}:${keyOf(x.item)})`).join("; ")}. Use o id.`);
  }

  /** A task as the AI reads it: id, list, name, situation, deadline and what is on in the app. */
  view(list, item, on, now = this.now()) {
    const out = { id: `${list.id}:${keyOf(item)}`, lista: list.name, texto: line(item.summary, 255), situacao: item.status === "completed" ? "concluída" : "pendente" };
    const due = dueParts(item.due);
    if (due) {
      const when = due.time ? `${due.date} ${due.time}` : due.date;
      if (list.due) {
        out.prazo = when;
        if (holiday(due.date)) out.prazo_feriado = holiday(due.date);
        if (item.status !== "completed" && dueText(item.due, now.getTime()).late) out.atrasada = true;
      } else out.data = when; // the dates of this list are information, not deadlines
    }
    const notes = stripMark(item.description);
    if (notes) out.notas = notes.slice(0, 300);
    const st = this.c.store;
    const mirrored = this.c.placar.mirrored(list.id, item.uid);
    if (mirrored) out.cronologia = mirrored.tipo === "rotina" ? "rotina (vem do CronologIA)" : "manutenção (vem do CronologIA)";
    const rule = on.repeat ? this.ruleOf(list.id, item) : null;
    if (rule) {
      out.repete = label(rule);
      if (rule.reopen_at) out.volta_em = ymd(new Date(rule.reopen_at));
      if (rule.reopen_at && rule.next_due) out.proximo_prazo = rule.next_due;
    }
    const pts = on.points ? (mirrored ? mirrored.pontos : st.pointsFor(list.id, item.summary)) : 0;
    if (pts) out.pontos = pts;
    if (on.rooms) {
      const rooms = st.roomsFor(list.id, item.summary).map((id) => this.c.inventaria.nameOf(id)).filter(Boolean);
      if (rooms.length) out.comodos = rooms;
    }
    if (on.equips) {
      const eq = st.equipsFor(list.id, item.summary).map((id) => (this.c.inventaria.state.itens.find((i) => i.id === id) || {}).nome).filter(Boolean);
      if (eq.length) out.equipamentos = eq;
    }
    const ext = on.ext ? st.externalFor(list.id, item.summary) : null;
    if (ext) out.externo = ext === true ? "sim" : ext;
    // The photos of the task (taken or chosen on the screen): how many
    const photos = st.photosFor ? st.photosFor(list.id, item.summary).length : 0;
    if (photos) out.fotos = photos;
    const steps = st.stepsFor(list.id, item.summary);
    if (steps.length) out.passos = steps.map((p) => ({ passo: p.t, feito: p.f }));
    const duration = on.tempo ? st.ofTask("tempos", list.id, item.summary) : null;
    if (duration) Object.assign(out, { minutos: duration.m, ...(duration.ia ? { minutos_palpite: true } : {}) });
    const owner = on.dividir ? st.ofTask("quem", list.id, item.summary) : null;
    if (owner) out.de_quem = owner;
    const sheet = on.folha ? st.ofTask("folhas", list.id, item.summary) : null;
    if (sheet) out.como_se_faz = sheet.titulo;
    const arrive = this.placeNames(st.arriveFor(list.id, item.summary));
    if (arrive.length) out.chegar_em = arrive;
    return out;
  }

  /** Os nomes dos lugares do mapa; o que saiu de lá não aparece. */
  placeNames(ids) {
    if (!ids.length) return [];
    const allItems = this.c.lugares();
    return ids.map((id) => (allItems.find((z) => z.id === id) || {}).nome).filter(Boolean);
  }

  /** Os lugares do mapa pelos nomes (ou pelos ids). */
  placeIds(v) {
    const allItems = this.c.lugares();
    return this.asList(v).map((s) => {
      const n = fold(s);
      const similars = allItems.filter((z) => n && fold(z.nome).includes(n));
      const z = allItems.find((x) => x.id === s || fold(x.nome) === n) || (similars.length === 1 ? similars[0] : null);
      if (!z) throw err(`Lugar não encontrado: ${line(s, 60)}. Os lugares do mapa: ${allItems.map((x) => x.nome).join(", ") || "nenhum"}. Um novo se marca no Home Assistant, em Configurações › Áreas, etiquetas e zonas.`);
      return z.id;
    });
  }

  /** The rooms of the InventarIA from names or ids ("todos": every room). */
  roomIds(v) {
    const all = this.c.inventaria.state.comodos;
    const names = this.asList(v);
    if (names.length === 1 && fold(names[0]) === "todos") return all.map((c) => c.id);
    return names.map((s) => {
      const n = fold(s);
      const c = all.find((x) => x.id === s) || all.find((x) => fold(x.nome) === n) || all.filter((x) => fold(x.nome).includes(n));
      if (c && !Array.isArray(c)) return c.id;
      if (n && c.length === 1) return c[0].id;
      if (!c.length && this.c.inventaria.state.erro) throw err(this.c.inventaria.state.erro); // Fechado, o que falta aqui pode existir lá
      throw err(`Cômodo não encontrado: ${line(s, 60)}. Os cômodos: ${all.map((x) => x.nome).join(", ") || "nenhum (veja o InventarIA)"}.`);
    });
  }

  /** The items of the InventarIA from names ("Geladeira" or "Geladeira (Cozinha)") or ids. */
  equipIds(v) {
    const inv = this.c.inventaria;
    const all = inv.state.itens;
    return this.asList(v).map((s) => {
      const n = fold(s);
      const exact = all.filter((x) => x.id === s || fold(inv.itemLabel(x)) === n);
      const same = exact.length ? exact : all.filter((x) => fold(x.nome) === n);
      const hit = same.length ? same : all.filter((x) => n && fold(inv.itemLabel(x)).includes(n));
      if (hit.length === 1) return hit[0].id;
      if (hit.length > 1) throw err(`Mais de um equipamento com esse nome: ${hit.slice(0, 15).map((x) => inv.itemLabel(x)).join("; ")}. Diga qual, com o cômodo entre parênteses.`);
      if (inv.state.erro) throw err(inv.state.erro);
      throw err(`Equipamento não encontrado: ${line(s, 60)}. Use o nome como está no InventarIA (ex.: Geladeira (Cozinha)).`);
    });
  }

  /** Com um item, o cômodo da tarefa é o dele, como na tela: outro, dito aqui, voltava sozinho na leitura seguinte do InventarIA. */
  itemRoom(rooms, equips) {
    const inv = this.c.inventaria;
    const items = equips.map((id) => inv.state.itens.find((i) => i.id === id)).filter((i) => i && inv.nameOf(i.comodo));
    const theirs = new Set(items.map((i) => i.comodo));
    if (!rooms || !items.length || (rooms.length === theirs.size && rooms.every((r) => theirs.has(r)))) return;
    throw err(`O cômodo desta tarefa é o do item dela: ${items.map((i) => inv.itemLabel(i)).join("; ")}. Para mudar, mande também equipamentos: o item certo, ou [] para tirar.`);
  }

  /** A list of names from an array or a text with commas. */
  asList(v) {
    const arr = Array.isArray(v) ? v : String(v).split(",");
    return [...new Set(arr.map((x) => line(x, 120)).filter(Boolean))].slice(0, 10);
  }

  /** What the person said about a task, checked against the list and what is on (before anything is done). */
  fields(a, on, list, { edit = false, item = null } = {}) {
    const f = {};
    // something for what is off in the app: refused (an empty value is as if nothing came)
    const off = (k, why) => {
      if (!empty(a[k])) throw err(`${why} desligado no ResolvIA.`);
    };
    if (on.due) {
      if (a.prazo !== undefined && a.prazo !== null) {
        const clear = edit && ["", "sem", "sem prazo", "nenhum"].includes(fold(a.prazo));
        if (!clear && !has(list.features, F.DUE_DATE) && !has(list.features, F.DUE_DATETIME)) throw err(`A lista ${list.name} não aceita prazo.`);
        f.date = clear ? null : parseDate(a.prazo, this.now());
      }
      if (a.horario !== undefined && a.horario !== null) {
        f.time = fold(a.horario) === "" || fold(a.horario) === "dia todo" ? null : parseTime(a.horario);
        if (f.time && !has(list.features, F.DUE_DATETIME)) throw err(`A lista ${list.name} não aceita horário, só a data.`);
        const date = "date" in f ? f.date : (dueParts(item && item.due) || {}).date;
        if (f.time && !date) throw err("Diga também o prazo (o horário é do dia do prazo).");
      }
    } else off("prazo", "Controlar prazos está"), off("horario", "Controlar prazos está");
    if (a.notas !== undefined && a.notas !== null) {
      if (!has(list.features, F.DESCRIPTION)) throw err(`A lista ${list.name} não aceita notas.`);
      f.notes = String(a.notas).replace(/\r/g, "").trim().slice(0, 4000);
    }
    if (a.passos !== undefined && a.passos !== null) f.passos = stepsList(Array.isArray(a.passos) ? a.passos : String(a.passos).split(/\r?\n/));
    if (on.tempo) {
      if (a.minutos !== undefined && a.minutos !== null) {
        const n = Number(a.minutos);
        if (!Number.isInteger(n) || n < (edit ? 0 : 1) || n > TIME_MAX) throw err(`minutos: de ${edit ? 0 : 1} a ${TIME_MAX}.`);
        f.tempo = n ? { m: n } : null;
      }
    } else off("minutos", "Tenho um tempinho está");
    if (on.dividir) {
      if (a.de_quem !== undefined && a.de_quem !== null) f.dono = String(a.de_quem).trim() || null;
    } else off("de_quem", "Dividir as tarefas está");
    if (!on.folha) off("como_se_faz", "Como se faz está");
    if (a.chegar_em !== undefined && a.chegar_em !== null) f.chegar = this.placeIds(a.chegar_em);
    if (on.repeat) {
      const given = ["repetir_dias", "repetir_semana", "repetir_dia_mes", "repetir_ano", "repetir_meses"].filter((k) => a[k] !== undefined && a[k] !== null);
      if (given.length > 1) throw err("Use um só: repetir_dias, repetir_semana, repetir_dia_mes, repetir_ano ou repetir_meses.");
      if (given[0] === "repetir_dias") {
        const n = Number(a.repetir_dias);
        if (!Number.isInteger(n) || n < (edit ? 0 : 1) || n > 365) throw err(`repetir_dias: de ${edit ? 0 : 1} a 365.`);
        f.repeat = { days: n };
      } else if (given[0] === "repetir_semana") {
        const days = (Array.isArray(a.repetir_semana) ? a.repetir_semana : String(a.repetir_semana).split(",")).map((x) => String(x).trim()).filter(Boolean);
        if (!days.length && !edit) throw err('repetir_semana: os dias da semana, como ["segunda"].');
        try {
          f.repeat = days.length ? pinned("semana", days) : { days: 0 };
        } catch {
          throw err(`repetir_semana: os dias da semana (${WEEK.join(", ")}).`);
        }
      } else if (given[0] === "repetir_dia_mes") {
        const n = Number(a.repetir_dia_mes);
        if (!Number.isInteger(n) || n < (edit ? 0 : 1) || n > 31) throw err(`repetir_dia_mes: de ${edit ? 0 : 1} a 31.`);
        f.repeat = n ? { tipo: "mes", dia: n } : { days: 0 };
      } else if (given[0] === "repetir_ano") {
        const v = String(a.repetir_ano).trim();
        const [, day, month] = /^(\d{1,2})\/(\d{1,2})$/.exec(v) || [];
        if (!v && !edit) throw err("repetir_ano: o dia e o mês, DD/MM (10/01).");
        try {
          f.repeat = v ? pinned("ano", null, day, { mes: month }) : { days: 0 };
        } catch {
          throw err("repetir_ano: o dia e o mês, DD/MM (10/01).");
        }
      } else if (given[0] === "repetir_meses") {
        const n = Number(a.repetir_meses);
        if (!Number.isInteger(n) || n > 120 || (n < 2 && !(edit && n === 0))) throw err(`repetir_meses: ${edit ? "0 ou " : ""}de 2 a 120.`);
        const today = ymd(this.now());
        const dueDate = ("date" in f ? f.date : ((item && dueParts(item.due)) || {}).date) || null;
        const day = Number((dueDate || today).slice(8));
        f.repeat = n ? { tipo: "meses", cada: n, dia: day, desde: dueDate ? dueDate.slice(0, 7) : firstMonth(day, today) } : { days: 0 };
      }
      if (a.repetir_dias_uteis !== undefined && a.repetir_dias_uteis !== null) {
        const base = f.repeat || (edit && item ? specOf(this.ruleOf(list.id, item)) : null);
        if (!repeats(base)) throw err("repetir_dias_uteis vale com uma repetição (repetir_dias, repetir_semana, repetir_dia_mes, repetir_ano ou repetir_meses).");
        const { uteis: workdays, ...rest } = base;
        f.repeat = { ...rest, uteis: a.repetir_dias_uteis === true };
      }
      if (repeats(f.repeat) && !has(list.features, F.UPDATE) && !has(list.features, F.CREATE)) throw err(`A lista ${list.name} não deixa repetir.`);
      // a fixed one on a task without a deadline starts on its first day (as on the screen)
      const canDue = has(list.features, F.DUE_DATE) || has(list.features, F.DUE_DATETIME);
      if (f.repeat && f.repeat.tipo && on.due && canDue && !("date" in f) && !(item && item.due)) f.date = first(f.repeat, ymd(this.now()));
    } else for (const k of ["repetir_dias", "repetir_semana", "repetir_dia_mes", "repetir_ano", "repetir_meses", "repetir_dias_uteis"]) off(k, "Repetir tarefas está");
    if (on.points) {
      if (a.pontos !== undefined && a.pontos !== null) {
        const n = Number(a.pontos);
        if (!Number.isInteger(n) || n < 0 || n > 1000) throw err("pontos: de 0 a 1000.");
        f.points = n;
      }
    } else off("pontos", "Usar recompensas está");
    if (on.rooms) {
      if (a.comodos !== undefined && a.comodos !== null) f.rooms = this.roomIds(a.comodos);
    } else off("comodos", "Usar cômodos está");
    if (on.equips) {
      if (a.equipamentos !== undefined && a.equipamentos !== null) f.equips = this.equipIds(a.equipamentos);
    } else off("equipamentos", "Usar equipamentos está");
    if (on.ext) {
      if (a.externo !== undefined && a.externo !== null) f.ext = ["sim", "true"].includes(fold(a.externo)) ? true : externalValue(String(a.externo));
    } else off("externo", "Serviços externos está");
    return f;
  }

  /** A folha dita em como_se_faz, para os extras ({} sem dizer; null tira). */
  async spokenSheet(a, on) {
    if (!on.folha || a.como_se_faz === undefined || a.como_se_faz === null) return {};
    try {
      return { folha: await this.c.folha(String(a.como_se_faz)) };
    } catch (e) {
      throw err(`como_se_faz: ${e.message}`);
    }
  }

  /** The new items of a list after an add (by uid, in order), matched to the names added. */
  async newItems(list, before, names) {
    const fresh = (await this.items(list)).filter((i) => !before.has(keyOf(i)));
    return names.map((name) => {
      const k = fresh.findIndex((i) => i.summary === name);
      return k >= 0 ? fresh.splice(k, 1)[0] : null;
    });
  }

  /** What the app keeps for a task (repeat, points, rooms, equipment, Serviço externo), as the screen saves it. */
  saveExtras(list, summary, uid, f, previous = null) {
    const st = this.c.store;
    if (repeats(f.repeat)) this.c.recurring.setRule({ entity_id: list.id, uid, summary, ...f.repeat });
    if (f.points !== undefined) st.setPoints(list.id, summary, f.points, previous);
    if (f.rooms !== undefined) st.setRoom(list.id, summary, f.rooms, previous);
    if (f.equips !== undefined) {
      st.setEquip(list.id, summary, f.equips, previous);
      this.c.roomsFromEquips(list.id, summary);
    }
    if (f.ext !== undefined) st.setExternal(list.id, summary, f.ext, previous);
    if (f.passos !== undefined) st.setSteps(list.id, summary, f.passos, previous);
    if (f.tempo !== undefined) st.putInTasks("tempos", [{ entity_id: list.id, summary, valor: f.tempo, previous_summary: previous }]);
    if (f.dono !== undefined) st.putInTasks("quem", [{ entity_id: list.id, summary, valor: f.dono, previous_summary: previous }]);
    if (f.folha !== undefined) st.putInTasks("folhas", [{ entity_id: list.id, summary, valor: f.folha, previous_summary: previous }]);
    if (f.chegar !== undefined) st.setArrive(list.id, summary, f.chegar, previous);
    // The photos go along with a rename or a move (the tools don't add or take photos: that is on the screen)
    if (f.photos !== undefined && st.setPhotos) st.setPhotos(list.id, summary, f.photos, previous);
  }

  /** The extras as words, for the confirmation ("prazo 2026-11-09 · repete toda semana · 10 pontos"). */
  extrasText(list, item, on) {
    const v = this.view(list, item, on);
    return [
      v.prazo || v.data ? `prazo ${v.prazo || v.data}` : "",
      v.repete ? `repete ${v.repete}` : "",
      v.pontos ? `${v.pontos} pontos` : "",
      ...(v.comodos || []),
      ...(v.equipamentos || []),
      v.externo ? (v.externo === "sim" ? "serviço externo" : `serviço externo: ${v.externo}`) : "",
      v.passos ? `passos: ${v.passos.filter((p) => p.feito).length} de ${v.passos.length} feitos` : "",
      v.minutos ? `${v.minutos} min` : "",
      v.chegar_em ? `lembrar ao chegar em ${v.chegar_em.join(" ou ")}` : "",
      v.como_se_faz ? `como se faz: ${v.como_se_faz}` : "",
    ].filter(Boolean);
  }

  writable(list, flag, what) {
    if (list.unavailable) throw err(`A lista ${list.name} está indisponível no Home Assistant agora.`);
    if (!has(list.features, flag)) throw err(`A lista ${list.name} não deixa ${what}.`);
  }

  // ---------------------------------------------------------------- reading

  /**
   * O que vale agora, em linhas curtas, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?: atrasado|hoje}], total}. Com os prazos, as
   * atrasadas e as de hoje (o horário primeiro); sem eles, quantas cada lista tem pendentes. As que vêm do CronologIA ficam de fora (ele diz as
   * dele).
   */
  async agora(on) {
    const now = this.now();
    // Os sinais ruins do histórico (Atrasadas crescendo, Paradas há mais de 30 dias) no alto, em vermelho
    const items = (this.c.sinais ? this.c.sinais() : []).map((s) => ({ o: -1, at: 0, l: { texto: s.texto, detalhe: s.detalhe, tom: "atrasado", tipo: "aviso" } }));
    for (const l of (await this.lists()).filter((x) => !x.hidden && !x.unavailable)) {
      const pending = (await this.items(l)).filter((i) => i.status !== "completed" && String(i.summary).trim() && !this.c.placar.mirrored(l.id, i.uid));
      if (!on.due || !l.due) {
        if (!on.due && pending.length) items.push({ o: 2, at: 0, l: { texto: line(l.name, 90), detalhe: pending.length === 1 ? "1 pendente" : `${pending.length} pendentes`, tipo: "lista" } });
        continue;
      }
      for (const i of pending) {
        const d = i.due ? dueText(i.due, now.getTime(), true) : null;
        if (!d || !(d.late || d.days === 0)) continue;
        const when = d.text.charAt(0).toLowerCase() + d.text.slice(1);
        items.push({ o: d.late ? 0 : 1, at: Date.parse(i.due.length > 10 ? i.due : `${i.due}T00:00:00`), l: { texto: line(i.summary, 90), detalhe: `${when} · ${line(l.name, 40)}`, tom: d.late ? "atrasado" : "hoje", tipo: "tarefa" } });
      }
    }
    items.sort((a, b) => a.o - b.o || a.at - b.at);
    return json({ linhas: items.slice(0, NOW_MAX).map((x) => x.l), total: items.length });
  }

  /**
   * As tarefas abertas pelo dono da lista (o De quem é; as listas de todos, e todas com o De quem é desligado, vão em da_casa), contadas como no
   * Agora da tela (o _renderHero e o Agrupar por De quem é): só as listas visíveis, sem as concluídas e sem as de nome vazio; atrasadas e hoje como
   * no resumo, só com o Controlar prazos ligado e nas listas em que a data é prazo (senão 0). As que vêm do CronologIA contam (estão na lista).
   * {pessoas: [{nome, pendentes, atrasadas, hoje}], da_casa: {pendentes, atrasadas, hoje}}, as pessoas de A a Z.
   */
  async byPerson(on) {
    const now = this.now();
    const peopleList = new Map();
    const ofHome = { pendentes: 0, atrasadas: 0, hoje: 0 };
    for (const l of (await this.lists()).filter((x) => !x.hidden)) {
      const src = (name) => {
        const k = fold(name);
        if (k && !peopleList.has(k)) peopleList.set(k, { nome: line(name, 60), pendentes: 0, atrasadas: 0, hoje: 0 });
        return k ? peopleList.get(k) : ofHome;
      };
      src(l.owner);
      for (const i of await this.items(l)) {
        if (i.status === "completed" || !String(i.summary).trim()) continue;
        const g = src((on.dividir && this.c.store.ofTask("quem", l.id, i.summary)) || l.owner); // A tarefa dividida é da pessoa dela
        g.pendentes++;
        const d = on.due && l.due && i.due ? dueText(i.due, now.getTime()) : null;
        if (d && d.late) g.atrasadas++;
        else if (d && d.days === 0) g.hoje++;
      }
    }
    return json({ pessoas: [...peopleList.values()].sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR")), da_casa: ofHome });
  }

  async resumo(on, person) {
    const now = this.now();
    const lists = await this.lists();
    const parts = { atrasadas: [], vencem_hoje: [], proximos_7_dias: [] };
    let undated = 0;
    const rows = [];
    for (const l of lists) {
      const items = await this.items(l);
      const pending = items.filter((i) => i.status !== "completed" && String(i.summary).trim());
      const accepts = [has(l.features, F.CREATE) && "adicionar", has(l.features, F.UPDATE) && "concluir e editar", has(l.features, F.DELETE) && "apagar", on.due && (has(l.features, F.DUE_DATE) || has(l.features, F.DUE_DATETIME)) && "prazo", on.due && has(l.features, F.DUE_DATETIME) && "horário", has(l.features, F.DESCRIPTION) && "notas"].filter(Boolean);
      const row = { id: l.id, nome: l.name, pendentes: pending.length };
      if (l.unavailable || this.mudas.has(l.id)) row.indisponivel = true;
      if (l.hidden) row.oculta = true;
      if (l.owner) row.de = l.owner;
      if (on.due && !l.due && l.features & (F.DUE_DATE | F.DUE_DATETIME)) row.datas = "informação, não prazo";
      row.aceita = accepts.join(", ") || "só leitura";
      if (!l.hidden && !l.unavailable) {
        let late = 0;
        let today = 0;
        for (const i of pending) {
          const d = on.due && l.due && i.due ? dueText(i.due, now.getTime()) : null;
          if (!d) {
            undated++;
            continue;
          }
          const part = d.late ? "atrasadas" : d.days === 0 ? "vencem_hoje" : d.days < 7 ? "proximos_7_dias" : null;
          if (d.late) late++;
          else if (d.days === 0) today++;
          if (part) parts[part].push({ at: Date.parse(i.due.length > 10 ? i.due : `${i.due}T00:00:00`), v: this.view(l, i, on, now) });
        }
        if (late) row.atrasadas = late;
        if (today) row.vencem_hoje = today;
      }
      rows.push(row);
    }
    const out = { hoje: ymd(now), dia_da_semana: WEEKDAY[now.getDay()], listas: rows };
    if (on.due) {
      for (const [k, list] of Object.entries(parts)) {
        list.sort((a, b) => a.at - b.at);
        out[k] = list.slice(0, MAX_SHOW).map((x) => x.v);
        if (list.length > MAX_SHOW) out[`${k}_total`] = list.length;
      }
      out.sem_prazo = undated;
    } else out.pendentes_sem_prazo = undated;
    out.ligado = [on.due && "prazos", on.repeat && "repetição", on.points && "pontos", on.rooms && "cômodos", on.equips && "equipamentos", on.ext && "serviços externos"].filter(Boolean).join(", ") || "nada além das listas";
    if (on.points) {
      const p = this.c.placar.read();
      out.placar = p && p.ativo ? { participantes: p.participantes, voce: await this.whoIs(person) } : "desligado ou sem CronologIA: as tarefas não dão pontos agora";
    }
    if (on.rooms) out.comodos = this.c.inventaria.state.comodos.map((c) => c.nome);
    const s = this.signalsText();
    if (s.length) out.sinais = s;
    return json(out);
  }

  /** Os números do Relatório (o pendencias e o graficos do reports/report.js, os mesmos da página). */
  async relatorio(a, on) {
    const lists = await this.lists();
    const pick = a.lista ? this.findList(lists, a.lista) : null;
    const shown = pick ? [{ ...pick, hidden: false }] : lists.filter((l) => !l.hidden && !l.unavailable);
    const items = new Map();
    for (const l of shown) items.set(l.id, await this.items(l));
    const st = this.c.store;
    const inv = this.c.inventaria;
    const itemName = (id) => (inv.state.itens.find((i) => i.id === id) || {}).nome || "";
    const extra = (listId, i) => ({
      rooms: on.rooms ? st.roomsFor(listId, i.summary).map((id) => inv.nameOf(id)).filter(Boolean) : [],
      equips: on.equips ? st.equipsFor(listId, i.summary).map(itemName).filter(Boolean) : [],
      external: on.ext ? st.externalFor(listId, i.summary) : null,
    });
    const rep = pendingIssues({ lists: shown, items, pick: pick ? pick.id : "", now: this.now().getTime(), extra });
    const g = charts(rep);
    const rows = (c, who = false) => (c ? c.rows.map((r) => ({ nome: r.name, pendentes: r.n, ...(who && r.sub ? { quem: r.sub } : {}), ...(r.late ? { atrasadas: r.late } : {}) })) : undefined);
    const out = { pendentes: rep.total };
    if (on.due) Object.assign(out, { atrasadas: rep.late, para_hoje: rep.today, sem_prazo: rep.undated });
    out.por_lista = rep.sections.map((s) => ({ lista: s.name, pendentes: s.rows.length, ...(on.due ? { atrasadas: s.late } : {}) }));
    if (on.due && g.due) out.por_prazo = rows(g.due);
    if (g.rooms) out.por_comodo = rows(g.rooms);
    if (g.equips) out.por_equipamento = rows(g.equips);
    if (g.who) out.quem_faz = rows(g.who, true);
    return json(out);
  }

  /** Os sinais ruins de agora, em frases (o resumo e as tarefas: as rondas do CorrerIA leem). */
  signalsText() {
    return (this.c.sinais ? this.c.sinais() : []).map((s) => `${s.texto}: ${s.detalhe}.`);
  }

  /** A ferramenta indicadores (services/trends.js › indicadores, montada pelo servidor). */
  async indicadores(a) {
    if (!this.c.indicadores) throw err("Os indicadores não estão disponíveis agora.");
    const year = a.ano === undefined || a.ano === null ? null : Number(a.ano);
    if (year !== null && !(Number.isInteger(year) && year >= 2000 && year <= 2100)) throw err("ano: use 4 números, como 2026.");
    return json(await this.c.indicadores({ graficos: a.graficos === true || a.graficos === "true", ...(year ? { ano: year } : {}) }));
  }

  /** O equipamento do filtro. O id de um que saiu do InventarIA (vendido) não está nos itens lidos, mas continua na tarefa. */
  spokenEquip(v) {
    const id = String(v).trim();
    const usedItems = this.c.store.data.equips || {};
    if (Object.values(usedItems).some((m) => Object.values(m).some((l) => l.includes(id)))) return id;
    return this.equipIds(v)[0];
  }

  async tarefas(a, on) {
    const now = this.now();
    const lists = await this.lists();
    const pick = a.lista ? [this.findList(lists, a.lista)] : lists.filter((l) => !l.hidden && !l.unavailable);
    const status = a.situacao === "concluidas" || a.situacao === "todas" ? a.situacao : "pendentes";
    if (a.quando && !on.due) throw err("Controlar prazos está desligado no ResolvIA.");
    const when = a.quando ? String(a.quando) : "";
    if (when && !["atrasadas", "hoje", "proximos_7_dias", "sem_prazo", "com_prazo"].includes(when)) throw err("quando: atrasadas, hoje, proximos_7_dias, sem_prazo ou com_prazo.");
    if (a.comodo && !on.rooms) throw err("Usar cômodos está desligado no ResolvIA.");
    const room = a.comodo ? this.roomIds(a.comodo)[0] : null;
    if (a.equipamento && !on.equips) throw err("Usar equipamentos está desligado no ResolvIA.");
    const equip = a.equipamento ? this.spokenEquip(a.equipamento) : null;
    const search = fold(a.busca);
    const limit = Math.max(1, Math.min(MAX_LIMIT, Math.round(Number(a.limite)) || 200));
    let stopPoint = 0;
    if (a.na_lista_ha_dias != null) {
      stopPoint = Math.round(Number(a.na_lista_ha_dias));
      if (!(stopPoint >= 1 && stopPoint <= 3650)) throw err("na_lista_ha_dias: um número de 1 a 3650.");
      if (status !== "pendentes") throw err("na_lista_ha_dias vale só para as pendentes.");
    }
    const ages = stopPoint && this.c.ages ? this.c.ages() : {};
    const found = [];
    for (const l of pick) {
      for (const i of await this.items(l)) {
        if (!String(i.summary).trim()) continue;
        const done = i.status === "completed";
        if ((status === "pendentes" && done) || (status === "concluidas" && !done)) continue;
        if (search && !fold(i.summary).includes(search) && !fold(stripMark(i.description)).includes(search)) continue;
        if (room && !this.c.store.roomsFor(l.id, i.summary).includes(room)) continue;
        if (equip && !this.c.store.equipsFor(l.id, i.summary).includes(equip)) continue;
        const d = l.due && i.due ? dueText(i.due, now.getTime()) : null;
        if (when) {
          const ok = { atrasadas: d && d.late && !done, hoje: d && !d.late && d.days === 0, proximos_7_dias: d && !d.late && d.days >= 0 && d.days < 7, sem_prazo: !d, com_prazo: !!d }[when];
          if (!ok) continue;
        }
        let seen = 0;
        if (stopPoint) {
          seen = Number((ages[l.id] || {})[i.uid]) || 0;
          const days = seen ? Math.floor((now.getTime() - seen) / 86400000) : 0;
          if (days < stopPoint) continue;
          found.push({ done, at: seen, v: { ...this.view(l, i, on, now), na_lista_ha_dias: days } });
          continue;
        }
        found.push({ done, at: d ? Date.parse(i.due.length > 10 ? i.due : `${i.due}T00:00:00`) : Infinity, v: this.view(l, i, on, now) });
      }
    }
    // the pending ones first (late first, then by deadline; the ones without a deadline in the order of their list)
    found.sort((x, y) => Number(x.done) - Number(y.done) || x.at - y.at);
    // Os sinais ruins da casa (as rondas do CorrerIA leem as tarefas), sem lista escolhida
    const s = a.lista ? [] : this.signalsText();
    const silentList = this.noResponse(a.lista ? pick : lists, !!a.lista);
    return json({ encontradas: found.length, mostrando: Math.min(limit, found.length), ...(silentList.length ? { listas_sem_resposta: silentList } : {}), ...(s.length ? { sinais: s } : {}), tarefas: found.slice(0, limit).map((x) => x.v) });
  }

  /** Quem consertou, sem o telefone. */
  consertos(on, a) {
    if (!on.consertos) throw err(NO_REPAIRS);
    const today = ymd(this.now());
    const q = fold(line(a.texto, 80));
    const names = (c) => c.itens.map((id) => (this.c.inventaria.state.itens.find((i) => i.id === id) || {}).nome).filter(Boolean);
    const itemList = this.c.store.consertos
      .map((c) => ({ nome: c.nome, oque: c.oque, equipamentos: names(c), data: c.data, valor: c.valor, garantia_ate: c.garantia, na_garantia: !!c.garantia && c.garantia >= today, tem_telefone: !!c.fone }))
      .filter((c) => (!q || fold([c.nome, c.oque, ...c.equipamentos].join(" ")).includes(q)) && (a.so_na_garantia !== true || c.na_garantia));
    return json({ hoje: today, total: itemList.length, consertos: itemList.slice(0, 60) });
  }

  async storeFix(on, a) {
    if (!on.consertos) throw err(NO_REPAIRS);
    const today = ymd(this.now());
    const data = a.data === undefined ? today : line(a.data, 10);
    const warranty = a.garantia_ate === undefined ? moreDays(data, warrantyDays()) : line(a.garantia_ate, 10) || null;
    const c = repairOk({ nome: a.nome, oque: a.oque, data, valor: a.valor, garantia: warranty });
    if (!c) throw err("Diga o nome de quem fez e a data (AAAA-MM-DD).");
    if (data > today) throw err("A data do conserto não pode ser depois de hoje.");
    if (c.garantia !== warranty) throw err("garantia_ate: AAAA-MM-DD, do dia do conserto em diante.");
    if (on.equips && Array.isArray(a.equipamentos) && a.equipamentos.length) c.itens = this.equipIds(a.equipamentos);
    await this.c.storeRepair(c);
    return `Conserto guardado: ${c.nome}${c.oque ? `, ${c.oque}` : ""}, em ${c.data}${c.garantia ? `, na garantia até ${c.garantia}` : ""}. O telefone, a pessoa põe em Mais › Consertos.`;
  }

  async repeticoes(on, a = {}) {
    if (!on.repeat) throw err("Repetir tarefas está desligado no ResolvIA.");
    // A mesma busca para a IA
    const q = fold(a.busca);
    const lists = await this.lists();
    const out = [];
    for (const l of lists) {
      const rules = Object.values(this.c.store.rules).filter((r) => r.entity_id === l.id);
      if (!rules.length) continue;
      const items = await this.items(l);
      for (const r of rules) {
        const item = items.find((i) => (r.uid ? i.uid === r.uid : i.status !== "completed" && i.summary === r.match));
        if (q && !fold(`${r.summary || r.match || ""} ${l.name}`).includes(q)) continue;
        const row = { lista: l.name, texto: r.summary, repete: label(r), ...(r.tipo ? {} : { dias: r.days }) };
        if (item) row.id = `${l.id}:${keyOf(item)}`;
        row.situacao = r.reopen_at ? `concluída, volta em ${ymd(new Date(r.reopen_at))}${r.next_due ? ` com o prazo ${r.next_due}` : ""}` : "pendente";
        out.push(row);
      }
    }
    return json({ repeticoes: out, total: out.length });
  }

  async pontos(on, person) {
    if (!on.points) throw err("Usar recompensas está desligado no ResolvIA.");
    const p = this.c.placar.read();
    const period = { semana: "toda semana", quinzena: "a cada 15 dias", mes: "todo mês" };
    const scoreboard = !p
      ? "CronologIA não encontrado: as tarefas não dão pontos agora."
      : !p.ativo
        ? `Placar desligado no CronologIA${p.desligado ? " (a integração com o ResolvIA está desligada lá)" : ""}: as tarefas não dão pontos agora.`
        : { participantes: p.participantes, fecha: period[p.periodo] || (p.cada ? `a cada ${p.cada}` : "toda semana"), voce: await this.whoIs(person) };
    const lists = await this.lists();
    const tasks = [];
    for (const l of lists) {
      const map = this.c.store.points[l.id] || {};
      const items = Object.keys(map).length || (p && p.espelho[l.id]) ? await this.items(l) : [];
      const seen = new Set();
      for (const i of items) {
        const mirrored = this.c.placar.mirrored(l.id, i.uid);
        const n = mirrored ? mirrored.pontos : map[taskKey(i.summary)];
        if (!n) continue;
        seen.add(taskKey(i.summary));
        tasks.push({ id: `${l.id}:${keyOf(i)}`, lista: l.name, texto: i.summary, pontos: n, situacao: i.status === "completed" ? "concluída" : "pendente", ...(mirrored ? { cronologia: true } : {}) });
      }
      // worth points but not in the list now (the name is kept: it gives them when it comes back)
      for (const [k, n] of Object.entries(map)) if (!seen.has(k)) tasks.push({ lista: l.name, texto: k, pontos: n, situacao: "fora da lista agora" });
    }
    return json({ placar: scoreboard, tarefas: tasks });
  }

  /** The name of a person in the scoreboard (by their user of Home Assistant, or by the name), or null. */
  async whoIs(person) {
    const p = this.c.placar.read();
    if (!p || !person || typeof person !== "object") return null;
    const user = await this.c.userOf(person);
    return (user && p.usuarios[user]) || this.c.placar.participant(line(person.nome, 40)) || null;
  }

  // ---------------------------------------------------------------- writing

  async criar(a, on, photos = []) {
    const lists = await this.lists();
    if (!line(a.lista)) throw err(`Falta a lista. As listas: ${lists.map((l) => `${l.name} (${l.id})`).join(", ") || "nenhuma"}.`);
    const list = this.findList(lists, a.lista);
    this.writable(list, F.CREATE, "criar tarefas");
    const names = [...new Set(String(a.texto ?? "").split(/\r?\n/).map((s) => line(s)).filter(Boolean))].slice(0, 50);
    if (!names.length) throw err("Falta o texto da tarefa.");
    const f = { ...this.fields(a, on, list), ...(await this.spokenSheet(a, on)) };
    const items = await this.items(list);
    const before = new Set(items.map(keyOf));
    const twins = names.map((n) => items.find((i) => i.status !== "completed" && taskKey(i.summary) === taskKey(n))).filter(Boolean);
    const data = dueFields(list.features, f.date, f.time, false);
    if (f.notes) data.description = f.notes;
    for (const name of names) await this.c.call("add_item", { item: name, ...data }, list.id);
    const made = await this.newItems(list, before, names);
    names.forEach((name, k) => this.saveExtras(list, name, made[k] && made[k].uid, f));
    this.c.changed();
    const shown = names.map((name, k) => made[k] || { summary: name, status: "needs_action" });
    let txt;
    if (names.length === 1) {
      const extras = this.extrasText(list, shown[0], on);
      txt = `Criada em ${list.name}: ${names[0]}${extras.length ? ` · ${extras.join(" · ")}` : ""}.${made[0] ? ` id: ${list.id}:${keyOf(made[0])}` : ""}`;
    } else {
      const extras = this.extrasText(list, shown[0], on);
      txt = `Criadas ${names.length} tarefas em ${list.name}${extras.length ? ` (${extras.join(" · ")})` : ""}: ${names.map((n, k) => (made[k] ? `${n} (id ${list.id}:${keyOf(made[k])})` : n)).join(", ")}.`;
    }
    if (twins.length) txt += `\nAtenção: já havia ${twins.length === 1 ? "uma tarefa pendente igual" : "tarefas pendentes iguais"} (${twins.map((t) => `${t.summary}, id ${list.id}:${keyOf(t)}`).join("; ")}). Se foi engano, apague uma delas.`;
    if (photos.length) txt += `\n${this.storePhotos(list, names[0], photos)}`;
    return txt;
  }

  async editar(a, on, photos = []) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    if (this.c.placar.mirrored(list.id, item.uid)) throw err(`${item.summary} vem do CronologIA: para editar, use o CronologIA. Aqui dá para concluir ou apagar.`);
    // Só as fotos (a tarefa não muda): guarda e pronto
    if (photos.length && !EDITS.some((k) => a[k] !== undefined && a[k] !== null)) return this.storePhotos(list, item.summary, photos);
    if (!EDITS.some((k) => a[k] !== undefined && a[k] !== null)) {
      const can = Object.keys(toolList(on).find((t) => t.nome === "editar_tarefa").entrada.properties).filter((k) => k !== "id" && k !== "lista");
      throw err(`Diga o que muda: ${can.join(", ")}.`);
    }
    const target = a.mover_para ? this.findList(lists, a.mover_para, "Lista de destino") : list;
    const f = { ...this.fields(a, on, target, { edit: true, item }), ...(await this.spokenSheet(a, on)) };
    if (on.equips && f.equips === undefined) this.itemRoom(f.rooms, this.c.store.equipsFor(list.id, item.summary));
    const summary = line(a.texto) || item.summary;
    const due = dueParts(item.due) || {};
    const date = "date" in f ? f.date : due.date;
    const time = date ? ("time" in f ? f.time : due.time) : null;
    const notes = f.notes !== undefined ? f.notes : stripMark(item.description);
    const st = this.c.store;
    const rule = this.ruleOf(list.id, item);
    // what the app keeps by the name of the task: it goes along with a rename or a move, with its option on or off (as on
    // the screen)
    const had = {
      points: st.pointsFor(list.id, item.summary),
      rooms: st.roomsFor(list.id, item.summary),
      equips: st.equipsFor(list.id, item.summary),
      ext: st.externalFor(list.id, item.summary),
      photos: st.photosFor ? st.photosFor(list.id, item.summary) : undefined,
      passos: st.stepsFor(list.id, item.summary),
      tempo: st.ofTask("tempos", list.id, item.summary),
      dono: st.ofTask("quem", list.id, item.summary),
      folha: st.ofTask("folhas", list.id, item.summary),
      chegar: st.arriveFor(list.id, item.summary),
    };
    if (f.passos) f.passos = f.passos.map((p) => had.passos.find((x) => taskKey(x.t) === taskKey(p.t)) || p); // o que já estava feito continua feito
    const was = this.extrasText(list, item, on);
    if (target.id !== list.id) {
      this.writable(list, F.DELETE, "tirar tarefas (para mover)");
      this.writable(target, F.CREATE, "receber tarefas");
      const dropped = [];
      if (date && !has(target.features, F.DUE_DATE) && !has(target.features, F.DUE_DATETIME)) dropped.push("o prazo");
      if (notes && !has(target.features, F.DESCRIPTION)) dropped.push("as notas");
      const beforeIds = new Set((await this.items(target)).map(keyOf));
      const data = { item: summary, ...dueFields(target.features, date, time, false) };
      if (notes && has(target.features, F.DESCRIPTION)) data.description = notes;
      await this.c.call("add_item", data, target.id);
      const [made] = await this.newItems(target, beforeIds, [summary]);
      this.saveExtras(target, summary, made && made.uid, {
        repeat: f.repeat !== undefined ? f.repeat : rule ? specOf(rule) : undefined,
        points: f.points ?? had.points,
        rooms: f.rooms ?? had.rooms,
        equips: f.equips ?? had.equips,
        ext: f.ext !== undefined ? f.ext : had.ext,
        photos: had.photos && had.photos.length ? had.photos : undefined,
        passos: f.passos ?? had.passos,
        tempo: f.tempo !== undefined ? f.tempo : had.tempo,
        dono: f.dono !== undefined ? f.dono : had.dono,
        folha: f.folha !== undefined ? f.folha : had.folha,
        chegar: f.chegar ?? had.chegar,
      });
      // what the task had here goes away with it
      if (rule) this.c.recurring.setRule({ entity_id: list.id, uid: rule.uid, summary: rule.match || rule.summary, days: 0 });
      this.saveExtras(list, item.summary, null, { points: 0, rooms: [], equips: [], ext: null, photos: had.photos && had.photos.length ? [] : undefined, passos: [], tempo: null, dono: null, folha: null, chegar: [] });
      await this.c.call("remove_item", { item: [keyOf(item)] }, list.id, { fica: true });
      this.c.changed();
      const now = this.extrasText(target, made || { summary, status: "needs_action" }, on);
      return `Movida de ${list.name} para ${target.name}: ${summary}${now.length ? ` · ${now.join(" · ")}` : ""}.${made ? ` id: ${target.id}:${keyOf(made)}` : ""}${dropped.length ? `\nA lista ${target.name} não aceita ${dropped.join(" nem ")}: ficou de fora.` : ""}${photos.length ? `\n${this.storePhotos(target, summary, photos)}` : ""}`;
    }
    const data = { item: keyOf(item) };
    if (summary !== item.summary) data.rename = summary;
    if (notes !== stripMark(item.description)) data.description = [notes, markOf(item.description)].filter(Boolean).join(" ") || null;
    if ((due.date || null) !== (date || null) || (due.time || null) !== (time || null)) Object.assign(data, dueFields(list.features, date, time, true));
    if (Object.keys(data).length > 1) {
      this.writable(list, F.UPDATE, "editar tarefas");
      await this.c.call("update_item", data, list.id);
    }
    const prev = data.rename ? item.summary : null;
    this.saveExtras(list, summary, item.uid, { ...(prev ? had : {}), ...f, repeat: undefined }, prev);
    if (f.repeat !== undefined && !sameSpec(f.repeat, rule)) this.c.recurring.setRule({ entity_id: list.id, uid: item.uid, summary, ...f.repeat });
    this.c.changed();
    const now = this.extrasText(list, { ...item, summary, due: date ? (time ? `${date}T${time}:00` : date) : undefined }, on);
    return `Alterada em ${list.name}: ${summary}${now.length ? ` · ${now.join(" · ")}` : ""}. Antes: ${[item.summary, ...was].join(" · ")}. id: ${list.id}:${keyOf(item)}${photos.length ? `\n${this.storePhotos(list, summary, photos)}` : ""}`;
  }

  /** Lembrar alguém: quem recebe, pelo nome; quem pediu vai no aviso. */
  async remindSomeone(a, person) {
    const { list, item } = await this.findTask(await this.lists(), a);
    const name = fold(line(a.pessoa, 40));
    const allItems = await this.c.recipients();
    const to = allItems.find((r) => fold(r.name) === name) || allItems.find((r) => name && fold(r.name).split(/\s+/)[0] === name);
    if (!to) throw err(`Não achei essa pessoa no Home Assistant: ${line(a.pessoa, 40) || "(sem nome)"}. Há: ${allItems.map((r) => r.name).join(", ")}.`);
    try {
      const r = await this.c.lembrar(`${list.id}:${keyOf(item)}`, to.id, line(person && person.nome, 40));
      return `Lembrete enviado para o celular de ${r.para}: ${r.nome}.`;
    } catch (e) {
      throw e.code ? err(e.message) : e;
    }
  }

  /** O Concluir do lembrete no celular: por quem recebeu; fora do placar, conclui sem os pontos. */
  async completeViaPhone(id, person) {
    const on = this.c.on();
    try {
      return await this.concluir({ id }, on, person);
    } catch (e) {
      if (!on.points || !(e instanceof ToolError)) throw e;
      return this.concluir({ id, quem: "ninguém" }, on, person);
    }
  }

  /** Um passo da tarefa, pelo texto dele (inteiro, ou um trecho que só um deles tem). */
  setStepMark(list, item, text, done) {
    const steps = this.c.store.stepsFor(list.id, item.summary);
    if (!steps.length) throw err(`${item.summary} não tem passos.`);
    const n = fold(text);
    const similars = steps.filter((x) => fold(x.t).includes(n));
    const p = steps.find((x) => fold(x.t) === n) || (similars.length === 1 ? similars[0] : null);
    if (!p) throw err(`Não achei esse passo em ${item.summary}: ${text}. Os passos: ${steps.map((x) => x.t).join("; ")}.`);
    const now = this.c.store.markStep(list.id, item.summary, p.t, done);
    this.c.changed();
    return `${done ? "Passo feito" : "Passo por fazer"} em ${item.summary}: ${p.t}. ${now.filter((x) => x.f).length} de ${now.length} feitos.`;
  }

  async concluir(a, on, person) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const done = a.concluida !== false && fold(a.concluida) !== "false";
    if (line(a.passo, 200)) return this.setStepMark(list, item, line(a.passo, 200), done);
    this.writable(list, F.UPDATE, "concluir tarefas");
    const isDone = item.status === "completed";
    const msg = { entity_id: list.id, uid: String(keyOf(item)), summary: item.summary };
    const mirrored = this.c.placar.mirrored(list.id, item.uid);
    if (done === isDone) {
      const already = `${done ? "Já estava concluída" : "Já estava pendente"}: ${item.summary} (${list.name}).`;
      if (done || !mirrored) return already;
      // Segundos depois de concluída, a do CronologIA já está de volta na lista, com a data nova: é ele que desfaz, como no Desfazer da tela
      await this.c.pointsDone({ ...msg, done: false });
      return `${already} Vem do CronologIA: se foi concluída há menos de 30 minutos, foi desfeita${on.points ? ", com os pontos" : ""}.`;
    }
    let plan = { points: 0 };
    if (done && on.points) {
      const who = line(a.quem, 40);
      if (who && !NOBODY.has(fold(who))) {
        try {
          plan = this.c.pointsPlan({ ...msg, done: true, quem: who });
        } catch {
          const p = this.c.placar.read();
          throw err(`Essa pessoa não está no placar: ${who}. No placar: ${p.participantes.join(", ")}.`);
        }
      } else if (!who) {
        plan = this.c.pointsPlan({ ...msg, done: true, userId: person ? await this.c.userOf(person) : null });
        const byName = plan.ask && person && this.c.placar.participant(line(person.nome, 40));
        if (byName) plan = this.c.pointsPlan({ ...msg, done: true, quem: byName });
        if (plan.ask) throw err(`${item.summary} vale ${plan.points} pontos no placar: diga quem fez em quem (${plan.participantes.join(", ")}), ou quem "ninguém" para concluir sem pontos.`);
      }
    }
    await this.c.call("update_item", { item: keyOf(item), status: done ? "completed" : "needs_action" }, list.id);
    const tail = [];
    if (done && this.c.quemFez) {
      // Quem concluiu, para o Concluídas por pessoa: o do placar, o quem dito ou quem pediu
      const spoken = line(a.quem, 40);
      const name = plan.who || (spoken && !NOBODY.has(fold(spoken)) ? spoken : "");
      if (name) await this.c.quemFez(list.id, String(item.uid), name);
      else if (person && line(person.nome, 40)) await this.c.quemFez(list.id, String(item.uid), line(person.nome, 40), person);
    }
    if (done) {
      if (plan.who) {
        const r = await this.c.pointsDone({ ...msg, done: true, quem: plan.who });
        if (r.points) tail.push(`+${r.points} pontos para ${r.who}.`);
      }
      const rule = on.repeat ? this.ruleOf(list.id, item) : null;
      if (rule && !rule.tipo) tail.push(`Repete ${label(rule)}: volta sozinha em ${ymd(new Date(this.c.recurring.reopenTime(this.c.now(), rule.days)))}.`);
      // a fixed one: the next day of it after the deadline (or after today), as the Recurring does
      if (rule && rule.tipo) tail.push(`Repete ${label(rule)}: volta sozinha para ${following(rule, (dueParts(item.due) || {}).date || null, ymd(new Date(this.c.now())))}.`);
      if (mirrored) tail.push("Vem do CronologIA: fica feita lá também.");
      return `Concluída: ${item.summary} (${list.name}).${tail.length ? ` ${tail.join(" ")}` : ""}`;
    }
    if (mirrored || (on.points && this.c.store.pointsFor(list.id, item.summary))) {
      await this.c.pointsDone({ ...msg, done: false });
      if (on.points) tail.push("Os pontos de hoje saíram.");
    }
    return `Voltou para pendente: ${item.summary} (${list.name}).${tail.length ? ` ${tail.join(" ")}` : ""}`;
  }

  /** The photo the person sent in the conversation goes to a task: {tipo, nome, b64 (a data URL or plain)}. */
  /** What the AI of this app reads in the file the person sent (the same reading of Fotos e mensagens). */
  async readFile(a, attachment, attachments = null) {
    // All the photos and PDFs of the message (anexos), read together
    const { files, total } = correriaFiles(attachment, attachments);
    if (!total) throw new ToolError("Falta o arquivo: peça para a pessoa mandar a foto ou o PDF na conversa e tente de novo.");
    if (!files.length) throw new ToolError("O ResolvIA lê foto (JPG, PNG ou WebP) ou PDF. Diga isso à pessoa.");
    if (!this.c.ler) throw new ToolError("A leitura por IA não está disponível no ResolvIA.");
    const lists = (await this.lists()).filter((l) => !l.hidden && !l.unavailable);
    let out;
    try {
      out = await this.c.ler({ text: typeof a.dica === "string" ? a.dica.slice(0, 500) : "", images: files, lists: lists.map((l) => ({ id: l.id, name: l.name })) });
    } catch (err) {
      throw new ToolError(`O ResolvIA não conseguiu ler o arquivo: ${err.message} Diga isso à pessoa, sem inventar o que há nele.`);
    }
    const items = (out && out.items) || [];
    if (!items.length) return "A IA do ResolvIA leu o arquivo e não achou nenhuma tarefa nem item nele. Diga isso à pessoa e pergunte o que ela quer fazer.";
    const nameOf = (id) => (lists.find((l) => l.id === id) || {}).name;
    const lines = items.map((t, i) => {
      const itemList = nameOf(out.lists && out.lists[i]);
      return `- ${t}${itemList ? ` (lista sugerida: ${itemList})` : ""}`;
    });
    return `${inArchive(files.length)} (lido pela IA do ResolvIA${out.provider ? `, ${out.provider}` : ""}) ${items.length === 1 ? "há 1 item" : `há ${items.length} itens`}:\n${lines.join("\n")}\nNada foi criado. Mostre à pessoa e crie com resolvia_criar_tarefa os que ela quiser.`;
  }

  async attachPhoto(a, attachment, attachments = null) {
    const photos = photosOf(attachment, attachments);
    if (!photos.length) throw new ToolError("Falta a foto: peça para a pessoa mandar a foto na conversa e tente de novo.");
    const good = photos.filter((f) => !f.erro);
    if (!good.length) throw new ToolError(photos[0].erro);
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const cur = this.c.store.photosFor(list.id, item.summary);
    if (cur.length >= MAX_PHOTOS) throw new ToolError(`A tarefa já tem ${MAX_PHOTOS} fotos, o máximo. Tire uma pela tela do ResolvIA antes.`);
    return this.storePhotos(list, item.summary, photos);
  }

  /** As fotos da conversa numa tarefa (até MAX_PHOTOS por tarefa); devolve a frase do que ficou. */
  storePhotos(list, summary, photos) {
    const st = this.c.store;
    const cur = st.photosFor(list.id, summary);
    const good = photos.filter((f) => !f.erro);
    const theyFit = good.slice(0, Math.max(0, MAX_PHOTOS - cur.length));
    const files = theyFit.map((f) => this.c.addPhoto(f.jpg));
    if (files.length) {
      st.setPhotos(list.id, summary, [...cur, ...files]);
      this.c.changed();
    }
    const n = cur.length + files.length;
    const parts = [];
    if (files.length) parts.push(`${files.length === 1 ? "Foto guardada" : `${files.length} fotos guardadas`} em ${summary} (${list.name}): agora ${n === 1 ? "tem 1 foto" : `tem ${n} fotos`}.`);
    else if (good.length) parts.push(`Nenhuma foto coube em ${summary}: a tarefa já tem ${MAX_PHOTOS}, o máximo.`);
    if (good.length > theyFit.length && files.length) parts.push(`${good.length - theyFit.length} não ${good.length - theyFit.length === 1 ? "coube" : "couberam"} (até ${MAX_PHOTOS} por tarefa).`);
    const bad = photos.filter((f) => f.erro);
    if (bad.length) parts.push(`${bad.length === 1 ? "Uma foto ficou de fora" : `${bad.length} fotos ficaram de fora`}: ${bad[0].erro}`);
    return parts.join(" ");
  }

  async apagar(a) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    this.writable(list, F.DELETE, "apagar tarefas");
    const rule = this.ruleOf(list.id, item);
    await this.c.call("remove_item", { item: [keyOf(item)] }, list.id);
    if (rule) this.c.recurring.setRule({ entity_id: list.id, uid: rule.uid, summary: rule.match || rule.summary, days: 0 });
    this.c.changed();
    const g = this.c.guardado ? this.c.guardado(list.id, item.summary) : null;
    return `Apagada: ${item.summary} (${list.name}).${rule ? " Não se repete mais." : ""}${g ? ` Para desfazer: resolvia_trazer_de_volta, id ${g.id}.` : ""}`;
  }

  // ---------------------------------------------------------------- Dados › Apagados

  apagados() {
    const l = this.c.apagados();
    if (!l.length) return "Nenhuma tarefa apagada nos últimos 30 dias.";
    return json({ apagados: l.map((x) => ({ id: x.id, tarefa: x.item.summary, lista: x.nome, apagada_em: ymd(new Date(x.em)), ...(x.item.due ? { prazo: x.item.due.slice(0, 10) } : {}) })) });
  }

  /** Como o Trazer de volta da tela: a tarefa, a repetição e tudo o que o app guardava dela. */
  async bringBack(a) {
    const x = this.c.apagados().find((i) => i.id === String(a.id || "").trim());
    if (!x) throw err("Não está nos Apagados: já voltou, ou passou dos 30 dias. Veja resolvia_apagados.");
    const list = (await this.lists()).find((l) => l.id === x.lista);
    if (!list) throw err(`A lista ${x.nome} não existe mais. Crie a tarefa de novo em outra lista (resolvia_criar_tarefa).`);
    this.writable(list, F.CREATE, "criar tarefas");
    const { item, tinha: had } = x;
    const due = dueParts(item.due) || {};
    const before = new Set((await this.items(list)).map(keyOf));
    const data = { item: item.summary, ...dueFields(list.features, due.date, due.time, false) };
    if (item.description && has(list.features, F.DESCRIPTION)) data.description = item.description;
    await this.c.call("add_item", data, list.id);
    const [made] = await this.newItems(list, before, [item.summary]);
    const { regra: ruleDef, ext, ...rest } = had;
    if (ruleDef) this.c.recurring.setRule({ entity_id: list.id, uid: made && made.uid, summary: item.summary, ...ruleDef });
    this.saveExtras(list, item.summary, made && made.uid, { ...rest, ext: ext || undefined, tempo: rest.tempo || undefined, dono: rest.dono || undefined, folha: rest.folha || undefined });
    if (item.status === "completed" && made && has(list.features, F.UPDATE)) await this.c.call("update_item", { item: keyOf(made), status: "completed" }, list.id);
    this.c.changed();
    return `De volta em ${list.name}: ${item.summary}.${made ? ` id: ${list.id}:${keyOf(made)}` : ""}`;
  }
}

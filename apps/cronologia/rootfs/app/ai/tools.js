// Ferramentas do CronologIA para o CorrerIA (o WhatsApp, e o Claude e o Gemini como servidor MCP da casa):
// ler a agenda e gravar nela. O CorrerIA lista as ferramentas (GET /api/integracao/ferramentas) e chama uma
// (POST {nome, argumentos, pessoa, cliente}); aqui ficam a lista e as regras. As gravações usam as mesmas
// funções da tela e do servidor (criar, mudar e apagar eventos pelo Home Assistant; Feito, Pular, Desfazer,
// manutenção feita e pontos pelo Home), e a tela se atualiza como quando outra pessoa muda algo.
// Each tool: {nome, titulo, descricao, entrada (JSON Schema), grava, apaga}. callFn() -> {texto, grava}.
import { parseKind, buildDescription, occurrenceKey, KINDS, foldText, namesOf, everyLabel, eachLabel, parseEvery, parseMoney, formatMoney, addEvery, isoWithOffset, ymdOf, periodInfo, cleanAway, PERIODS, personCalendar, eachValid, ruleEach, rruleOf, nextTurn, EVERY_LIMIT, MAX_TAKE_TURNS } from "../services/kinds.js";
import { saysWho } from "../services/take-turns.js";
import { onRightDay, endDay, monthEnd, withMonthEnd, atMonthEnd, monthEndText } from "../helpers/recurrence.js";
import { scoreSettings, scoreEvery } from "../services/score.js";
import { asActor } from "../helpers/actor.js";
import { requestedBefore, beforeText, jaAvisa } from "../services/notify-before.js";
import { arriveOrder, arriveText, canLeave } from "../services/leave-time.js";
import { DO_NOT_LEAVE } from "../services/leave-notice.js";
import { DIA_MAX, prettyPhone, cleanPhone, guideNumbers, guideRule, cleanCleaner, zapLink, WORD } from "../services/cleaner-rules.js";
import { findCar, EVERY_KM_MAX, EVERY_KM_MIN, withReading, kmOnDay, kmText, readKm } from "../services/car-rules.js";
import { SENSOR_FIELD, chooseSensor, measureTools } from "./health-tools.js";
import { deviceTools, routineDevice } from "./device-tools.js";
import { WHICH_ONES as QUAIS_MED, KINDS as TIPOS_MED, ofPeriod, when as quandoMediu, text as textoMedida } from "../services/measure-rules.js";
import { finds, calendarVersion, brDate, dosesOf, ageText, brand, repeats } from "../services/vaccine-rules.js";
import { DAYS_LIMIT, MAX_TASKS as MAX_PREPAROS, daysBefore, modelsOf } from "../services/preparation-rules.js";
import { FIGURES, keyOf as chaveDaContagem, missingText, figure as figuraDe } from "../services/countdown.js";
import { homeText, missingTextList, takeText, buildPacking, RESERVE, BOOKING_MAX } from "../services/travel-medicine.js";
import { findDoc, withName, ofTrip, validDay, inOrder, cleanDocs, MAX_DOCS, docName, newIdFor, situation as situacaoDoc, saidKind, KINDS as TIPOS_DOC, kindsOf } from "../services/document-rules.js";
import { dangerRows, dangerSummary, weatherOptions } from "./weather-options.js";
import { NOW_TOOL, lateFamilyRows } from "./now-tool.js";
import { DUR_MAX as LIVRE_MAX, schedules, MAX_DAYS as LIVRE_DIAS, PARTS } from "../services/free-time.js";
import { message as mensagemDoEvento } from "../services/send-invite.js";
import { timeText } from "../helpers/event-weather.js";
import { MIMES, correriaFiles, inArchive } from "../shared/ai-attachments.js";
import { COLORS, LATE_MAX } from "../data/store.js";
import { between as feriadosEntre, upcoming as proximosFeriados } from "../shared/holidays.js";
import { doneText, DIALOG, MIN_SKIPS, MIN_RATE, RATIO } from "../services/forgotten.js";
import { LABELS } from "../data/attached-files.js";
import { medKey, PROFILES } from "./medicine-info.js";
import { runsOutText, howMuchText, numberOf, HAS_MAX, LEAVE_MAX } from "../services/medicine-stock.js";
import { payWith } from "../integrations/gerencia.js";
import { MANUAL } from "./manual.js";
import { unknownArgument } from "../shared/correria.js";
import { notesOfModels, withoutDetailsOff } from "./event-details.js";
import { FOOTBALL_TOOL, QUOTAS_TOOL, footballText, quotasText } from "./outside-tools.js";
import { IDS as ALLERGY_IDS, cleanAllergies, listNamesOf } from "../services/allergies.js";
import { fromIsoDay } from "../shared/dates.js";

const DAY = 86400000;
const MAX_DAYS = 400; // a busca da agenda: até 400 dias
const MAX_LIST = 500;
const WEEKDAY = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const KIND_LIST = ["compromisso", "remedio", "rotina", "conta", "manutencao"];
const REPEATS = { nao: "", diario: "FREQ=DAILY", semanal: "FREQ=WEEKLY", mensal: "FREQ=MONTHLY", anual: "FREQ=YEARLY" };
// Onde a repetição de todo mês cai (o monthEnd do helpers/recurrence.js; dia: o dia da data, como sempre foi)
const IN_MONTH = { dia: "dia", ultimo_dia: "ultimo", ultimo_dia_util: "util" };
const inRequestedMonth = (v) => {
  if (v == null || v === "") return "";
  if (!Object.hasOwn(IN_MONTH, v)) throw error(`no_mes: ${Object.keys(IN_MONTH).join(", ")}.`);
  return IN_MONTH[v];
};
const MONTHLY_ONLY = "no_mes vale só na repetição de todo mês (repete mensal, ou a_cada em meses).";
// O a_cada, no lugar do repete
const EVERY = "de quanto em quanto tempo se repete, no lugar de repete (ex.: 10 dias, 2 semanas, 3 meses, 2 anos)";
const MAXIMUMS = `até ${EVERY_LIMIT.dias} dias, ${EVERY_LIMIT.semanas} semanas, ${EVERY_LIMIT.meses} meses ou ${EVERY_LIMIT.anos} anos`;
const F = { CREATE: 1, DELETE: 2, UPDATE: 4 };

export const INSTRUCTIONS =
  "CronologIA: a agenda da família no Home Assistant (compromissos dos calendários, rotinas da casa, remédios, contas, manutenção e o placar de pontos). " +
  "Datas AAAA-MM-DD (aceita hoje e amanhã) e horários HH:MM. Comece por cronologia_resumo: os ids que ele mostra servem nas outras ferramentas. " +
  "Cada compromisso diz de quem é (de: a pessoa do calendário, ou casa); o de outra pessoa não é de quem pergunta: diga de quem é. " +
  "Antes de gravar, diga à pessoa o que vai ser feito.";

/** A wrong argument: the AI reads the message (it says what is valid) and tries again (400). */
export class ToolError extends Error {
  constructor(message) {
    super(message);
    this.status = 400;
  }
}
const error = (m) => new ToolError(m);
const lowercase = (t) => t.charAt(0).toLowerCase() + t.slice(1);
// errors of home.js, gerencia.js and the calendar commands of Home Assistant that mean "not like this"
const RULE_ERRORS = new Set(["invalid_format", "not_found", "not_supported", "away", "gerencia_off", "no_gerencia", "gerencia_error"]);

// ------------------------------------------------------------------ the list

const obj = (props, required = []) => ({ type: "object", properties: props, required, additionalProperties: false });
const DATA = { type: "string", description: "AAAA-MM-DD (ou hoje, amanhã)." };
const HOUR = { type: "string", description: "HH:MM" };
const ID = { type: "string", description: "O id (de cronologia_resumo ou cronologia_agenda)." };
const SCOPE = (allItems) => ({ type: "string", enum: allItems ? ["este", "este_e_proximos", "todos"] : ["este", "este_e_proximos"], description: `Num compromisso que se repete: só este dia (padrão), este e os próximos${allItems ? " ou a série toda" : ""}.` });

export const TOOLS = [
  {
    nome: "resumo",
    titulo: "Hoje na agenda",
    grava: false,
    descricao:
      "Visão geral de agora: os compromissos de hoje e de amanhã, os remédios de hoje (tomados ou não), as rotinas da casa de hoje (feitas, puladas, atrasadas), as contas perto do vencimento, a manutenção da casa, o placar, as férias, a rotina mais esquecida (as outras em cronologia_rotinas_esquecidas) e, com os avisos de tempo ligados, os avisos de perigo do INMET e da Defesa Civil (avisos_de_perigo): diga-os primeiro. Comece por aqui: os ids servem nas outras ferramentas.",
    entrada: obj({}),
  },
  {
    nome: "agenda",
    titulo: "Agenda",
    grava: false,
    descricao:
      "Os compromissos (eventos) dos calendários num período (cada repetição no seu dia), com o calendário, o local, as observações e o modelo (remédio, rotina, conta, manutenção). Sem período, de hoje a 7 dias. O id serve para editar ou apagar.",
    entrada: obj({
      de: DATA,
      ate: DATA,
      busca: { type: "string", description: "Parte do título, do local ou das observações." },
      calendario: { type: "string", description: "Id ou nome do calendário (de cronologia_cadastros)." },
      limite: { type: "integer", minimum: 1, maximum: MAX_LIST, description: "Padrão: 200." },
    }),
  },
  {
    nome: "cadastros",
    titulo: "Calendários e cadastros",
    grava: false,
    descricao:
      "Os calendários (o que cada um deixa fazer e qual é o padrão para criar), o que está cadastrado (remédios, rotinas, contas e manutenções, com a repetição, a próxima vez e, nas rotinas e manutenções, os cômodos, os equipamentos e o carro), as pessoas da casa e os deméritos do placar.",
    entrada: obj({
      // For the Ronda da casa of the CorrerIA (the routines of one room)
      comodo: { type: "string", description: "Só as rotinas e as manutenções deste cômodo (o nome, como no InventarIA)." },
    }),
  },
  {
    nome: "placar",
    titulo: "Placar",
    grava: false,
    descricao:
      "O placar de pontos do período (quem lidera, os prêmios), o extrato do que deu ou tirou pontos e os períodos anteriores. antes: um período que já fechou (1 o anterior, 2 o de antes…), com os pontos, quem venceu, o prêmio e o extrato dele. anteriores: quantos períodos fechados listar (padrão 5).",
    entrada: obj({
      limite: { type: "integer", minimum: 1, maximum: 100, description: "Linhas do extrato. Padrão: 30." },
      antes: { type: "integer", minimum: 0, maximum: 104, description: "0 (padrão): o período de agora. 1: o anterior; 2: o de antes; e assim por diante." },
      anteriores: { type: "integer", minimum: 1, maximum: 104, description: "Quantos períodos fechados listar. Padrão: 5." },
    }),
  },
  {
    nome: "criar_compromisso",
    titulo: "Criar compromisso",
    grava: true,
    descricao:
      "Cria um compromisso (evento) num calendário: um compromisso ou lembrete (padrão) ou um modelo: remedio (precisa do horário; um horário por chamada), rotina da casa, conta a pagar (dia todo, com valor) ou manutencao (a cada X; a próxima vem da última vez). Sem inicio, fica no dia todo. O compromisso de uma pessoa: quem (vai para o calendário dela). Sem quem nem calendario, o padrão (ou um com o nome do modelo, como Remédios ou Casa).",
    entrada: obj(
      {
        titulo: { type: "string" },
        tipo: { type: "string", enum: KIND_LIST, description: "Padrão: compromisso." },
        data: { type: "string", description: "AAAA-MM-DD (ou hoje, amanhã); sem data, hoje. manutencao: a próxima vez; sem data, a ultima_vez mais o a_cada." },
        inicio: HOUR,
        fim: { type: "string", description: "HH:MM; sem fim, 1 hora depois (remédio 15 min, rotina 30 min)." },
        data_fim: { type: "string", description: "Último dia de um compromisso de dia todo com vários dias (AAAA-MM-DD)." },
        repete: { type: "string", enum: Object.keys(REPEATS), description: "Padrão: nao; remédio e rotina: diario; conta: mensal." },
        no_mes: { type: "string", enum: Object.keys(IN_MONTH), description: "Na repetição de todo mês, onde cai: no dia da data (padrão), no último dia do mês ou no último dia útil (de segunda a sexta). A data vai para esse dia, no mês dela." },
        repete_ate: { type: "string", description: "Último dia da repetição (AAAA-MM-DD); sem, para sempre." },
        calendario: { type: "string", description: "Id ou nome do calendário." },
        local: { type: "string" },
        notas: { type: "string" },
        quem: { type: "string", description: "compromisso: de quem é (vai para o calendário da pessoa); remedio: quem toma; rotina e manutencao: quem faz." },
        revezam: { type: "array", items: { type: "string" }, maxItems: MAX_TAKE_TURNS, description: "rotina: quem se reveza, na ordem da vez (2 pessoas ou mais), no lugar do quem. A vez passa quando a rotina fica feita." },
        dose: { type: "string", description: "remedio: a dose (ex.: 1 comprimido)." },
        pontos: { type: "integer", minimum: 0, maximum: 1000, description: "rotina e manutencao: pontos no placar." },
        como_se_faz: { type: "string", description: "rotina, manutencao e remedio: a folha do MemorIA que explica o passo a passo (o título ou o id dela); a pessoa abre na hora de fazer." },
        periodo: { type: "string", enum: PERIODS.map((p) => p.id), description: "rotina sem horário: a parte do dia." },
        volta_dias: { type: "integer", minimum: 1, maximum: 365, description: "rotina que volta N dias depois de feita (em vez de repete)." },
        pular_feriados: { type: "boolean", description: "rotina: no feriado nacional não fica pendente nem atrasada (o Pular feriados da tela)." },
        tocar_no_silencioso: { type: "boolean", description: "remedio: se ninguém marcar Tomei, o segundo aviso toca como um despertador, também com o celular no silencioso (o Tocar no silencioso da tela)." },
        avisar_antes: { type: "string", description: "compromisso: quanto antes o celular da pessoa do calendário avisa (o Avisar antes da tela): 10 minutos, 1 hora, 2 dias; no dia (às 9h, só no de dia todo); nao tira. Não vale num calendário do Google nem do Outlook, que já avisam." },
        chegar: { type: "string", description: "compromisso com hora e local: o celular avisa a hora de sair de casa, com o trânsito, para chegar na hora, 10 minutos antes, 2 horas antes (o Avisar a hora de sair da tela); nao tira." },
        valor: { type: "number", exclusiveMinimum: 0, description: "conta: o valor em reais." },
        a_cada: { type: "string", description: `manutencao: de quanto em quanto tempo (ex.: 15 dias, 6 meses, 1 ano). Padrão: 6 meses. Nos outros: ${EVERY}.` },
        ultima_vez: { type: "string", description: "manutencao: quando foi feita pela última vez (AAAA-MM-DD); padrão: hoje." },
        a_cada_km: { type: "integer", minimum: EVERY_KM_MIN, maximum: EVERY_KM_MAX, description: "manutencao de um carro: vence também a cada tantos quilômetros, o que vier primeiro (com o carro)." },
        carro: { type: "string", description: "manutencao com a_cada_km: o nome do carro (cronologia_carros)." },
        km_ultima_vez: { type: "integer", minimum: 0, description: "manutencao com a_cada_km: os quilômetros do painel na ultima_vez; sem ele, a conta do CronologIA." },
      },
      ["titulo"],
    ),
  },
  {
    nome: "editar_compromisso",
    titulo: "Editar compromisso",
    grava: true,
    descricao: "Muda um compromisso (evento), só o que vier. Num modelo, muda também quem, dose, tocar_no_silencioso (remédio), pontos, comodos, pular_feriados (rotina) ou valor. Mudar a data ou o início mantém a duração. repete muda a repetição deste dia em diante (uma rotina, um remédio, uma conta que se repete; nao: este é o último).",
    entrada: obj(
      {
        id: ID,
        titulo: { type: "string" },
        data: DATA,
        inicio: HOUR,
        fim: HOUR,
        dia_todo: { type: "boolean" },
        local: { type: "string", description: "Vazio tira o local." },
        notas: { type: "string", description: "As observações. Vazio tira." },
        quem: { type: "string" },
        revezam: { type: "array", items: { type: "string" }, maxItems: MAX_TAKE_TURNS, description: "rotina: quem se reveza, na ordem da vez (2 pessoas ou mais); vazio: ninguém mais se reveza." },
        dose: { type: "string" },
        pontos: { type: "integer", minimum: 0, maximum: 1000 },
        comodos: { type: "array", items: { type: "string" }, description: "Os cômodos de uma rotina ou manutenção, pelo nome (os de cronologia_cadastros); vazio tira." },
        como_se_faz: { type: "string", description: "rotina, manutencao e remedio: a folha do MemorIA que explica o passo a passo (o título ou o id dela), de todos os dias; vazio tira." },
        pular_feriados: { type: "boolean", description: "rotina: no feriado nacional não fica pendente nem atrasada (o Pular feriados da tela)." },
        tocar_no_silencioso: { type: "boolean", description: "remedio: se ninguém marcar Tomei, o segundo aviso toca como um despertador, também com o celular no silencioso (o Tocar no silencioso da tela)." },
        avisar_antes: { type: "string", description: "compromisso: quanto antes o celular da pessoa do calendário avisa (o Avisar antes da tela): 10 minutos, 1 hora, 2 dias; no dia (às 9h, só no de dia todo); nao tira. Não vale num calendário do Google nem do Outlook, que já avisam." },
        chegar: { type: "string", description: "compromisso com hora e local: o celular avisa a hora de sair de casa, com o trânsito, para chegar na hora, 10 minutos antes, 2 horas antes (o Avisar a hora de sair da tela); nao tira." },
        valor: { type: "number", exclusiveMinimum: 0 },
        repete: { type: "string", enum: Object.keys(REPEATS), description: "A repetição nova, deste dia em diante (nao: para de repetir depois deste)." },
        no_mes: { type: "string", enum: Object.keys(IN_MONTH), description: "Na repetição de todo mês, deste dia em diante: no dia da data, no último dia do mês ou no último dia útil (de segunda a sexta)." },
        a_cada: { type: "string", description: `manutencao: de quanto em quanto tempo (ex.: 15 dias, 6 meses, 1 ano). Nos outros, a repetição nova, deste dia em diante: ${EVERY}.` },
        a_cada_km: { type: "integer", minimum: 0, maximum: EVERY_KM_MAX, description: "manutencao de um carro: vence também a cada tantos quilômetros; 0 tira." },
        carro: { type: "string", description: "manutencao com a_cada_km: o nome do carro (cronologia_carros)." },
        km_ultima_vez: { type: "integer", minimum: 0, description: "manutencao com a_cada_km: os quilômetros do painel na última vez." },
        repete_ate: { type: "string", description: "Último dia da repetição (AAAA-MM-DD); vazio: para sempre." },
        escopo: SCOPE(false),
      },
      ["id"],
    ),
  },
  {
    nome: "apagar_compromisso",
    titulo: "Apagar compromisso",
    grava: true,
    apaga: true,
    descricao:
      "Apaga um compromisso (evento) do calendário (num que se repete: só este dia, este e os próximos ou a série toda). A pessoa parou um remédio, uma rotina ou outro que se repete (não toma mais, não faz mais, acabou): escopo este_e_proximos, que tira de hoje em diante e guarda o que passou; nunca só este dia.",
    entrada: obj({ id: ID, escopo: SCOPE(true) }, ["id"]),
  },
  // 1.231.0 (Mais › Configurações › Dados › Apagados)
  {
    nome: "apagados",
    titulo: "Apagados",
    grava: false,
    descricao:
      "O que saiu pelo CronologIA nos últimos 30 dias (na tela ou por aqui): compromissos, rotinas, remédios, contas e manutenções, o mais novo primeiro, com o id para cronologia_trazer_de_volta. saiu: a série toda, só um dia dela ou deste em diante.",
    entrada: obj({}),
  },
  {
    nome: "trazer_de_volta",
    titulo: "Trazer de volta",
    grava: true,
    descricao:
      "Põe de volta no calendário o que foi apagado nos últimos 30 dias (o id de cronologia_apagados, ou o da resposta de cronologia_apagar_compromisso, para desfazer): com a repetição, a hora, quem faz, os pontos, as observações, os anexos e o que já estava marcado.",
    entrada: obj(
      {
        id: { type: "string", description: "O id de cronologia_apagados." },
        calendario: { type: "string", description: "Só quando o calendário de antes não existe mais: o nome ou o id de outro." },
      },
      ["id"],
    ),
  },
  {
    nome: "copias_antigas",
    titulo: "Cópias antigas de rotinas",
    grava: true,
    apaga: true,
    descricao:
      "As cópias de rotinas que ficaram no calendário (o do Google) quando a rotina mudou de dia, com o nome e o dia: o CronologIA já não as mostra. Com tirar true, elas saem do calendário, sem volta: diga antes à pessoa quantas são. A rotina de verdade e o que já foi feito não mudam.",
    entrada: obj({ tirar: { type: "boolean", description: "true: tira todas do calendário. Padrão: false, só a lista." } }),
  },
  {
    nome: "marcar_feito",
    titulo: "Marcar como feito",
    grava: true,
    descricao:
      "Marca um remédio como tomado, uma rotina ou manutenção como feita ou uma conta como paga (o id de cronologia_resumo; contas do GerencIA também). Com feito false, desfaz. quem: quem fez (ganha os pontos do placar); todos: cada pessoa do placar ganha os pontos inteiros; sem quem, a pessoa que está usando. parte (só rotina): feita em parte, 25, 50 ou 75% (ganha essa parte dos pontos; o resto vai para o dia seguinte); o que falta ou menos: o resto, feita. data (só conta do GerencIA): o dia em que foi paga.",
    entrada: obj({ id: ID, feito: { type: "boolean", description: "Padrão: true." }, km: { type: "integer", minimum: 0, description: "manutenção de um carro: os quilômetros do painel agora; sem ele, a conta do CronologIA." }, quem: { type: "string", description: "Quem fez (uma pessoa do placar) ou todos." }, parte: { type: "integer", enum: [25, 50, 75], description: "Feita em parte (só rotina): a porcentagem." }, data: { type: "string", description: "AAAA-MM-DD, de 60 dias atrás até hoje. Padrão: hoje." } }, ["id"]),
  },
  {
    // Lembrar alguém, o da ficha
    nome: "lembrar_alguem",
    titulo: "Lembrar alguém",
    grava: true,
    descricao: "Manda uma rotina ou manutenção que falta ao celular de uma pessoa da casa, com um botão para concluir. No máximo um lembrete por tarefa a cada hora.",
    entrada: obj({ id: ID, pessoa: { type: "string", description: "O nome de quem recebe, como no Home Assistant." } }, ["id", "pessoa"]),
  },
  {
    nome: "pular",
    titulo: "Pular esta vez",
    grava: true,
    descricao:
      "Pula esta vez de uma rotina (não feita, sem pontos; a que volta N dias depois de feita vai para a próxima data), de uma manutenção (vai para a próxima vez, um intervalo depois da data dela, sem pontos nem histórico) ou de um remédio (não tomado de propósito: sem aviso, fora das atrasadas). Desfaz com cronologia_marcar_feito e feito false.",
    entrada: obj({ id: ID }, ["id"]),
  },
  {
    // O Hoje e o Amanhã da ficha de uma rotina ou manutenção; E o Pagar hoje, Pagar amanhã e Outro dia da conta
    nome: "mudar_dia",
    titulo: "Deixar para hoje ou para amanhã",
    grava: true,
    descricao:
      "Muda o dia desta vez de uma rotina ou de uma manutenção, sem marcar como feita e sem pontos: para amanha (a de hoje ou a atrasada fica para amanhã; não vale para a que se repete na agenda, que já tem a próxima lá: use cronologia_pular) ou para hoje (a atrasada ou a de outro dia vem para hoje, para ser feita hoje; na que se repete na agenda, só esta vez). Numa conta do GerencIA, o dia em que a pessoa vai pagar (o vencimento não muda): hoje, amanha, AAAA-MM-DD ou nenhum (tira).",
    entrada: obj({ id: ID, para: { type: "string", description: "hoje ou amanha; numa conta do GerencIA, também AAAA-MM-DD ou nenhum." } }, ["id", "para"]),
  },
  {
    nome: "dar_pontos",
    titulo: "Dar ou tirar pontos",
    grava: true,
    descricao: "No placar: pontos avulsos para alguém (algo fora da agenda, como lavar o carro; negativos tiram) ou um demérito da lista (desconta os pontos dele). Um dos dois. Pausado nas férias.",
    entrada: obj(
      {
        quem: { type: "string", description: "Quem; «todos»: cada pessoa do placar ganha os pontos (ou perde, num demérito)." },
        pontos: { type: "integer", minimum: -1000, maximum: 1000 },
        motivo: { type: "string", description: "O que foi feito (com pontos)." },
        demerito: { type: "string", description: "O nome do demérito (de cronologia_cadastros)." },
      },
      ["quem"],
    ),
  },
  {
    // A Leitura por IA da tela (foto, print, PDF), pelo CorrerIA. `anexo` diz ao CorrerIA que esta ferramenta recebe o arquivo (ele manda em
    // `anexo`, fora dos argumentos). Nada é criado: a IA de lá propõe com criar_compromisso.
    nome: "ler_arquivo",
    titulo: "Ler foto ou PDF",
    grava: false,
    anexo: Object.keys(MIMES),
    descricao:
      "Lê com a IA do CronologIA a foto, a imagem ou o PDF que a pessoa acabou de mandar na conversa (um convite, um bilhete da escola, uma receita médica, um boleto, um print com datas) e devolve os compromissos que há nele (título, data, horário, local, repetição). Não cria nada: depois, crie com cronologia_criar_compromisso os que a pessoa quiser. Só serve logo depois de a pessoa mandar o arquivo.",
    entrada: obj({ dica: { type: "string", description: "O que a pessoa disse sobre o arquivo, se disse (ajuda a IA a ler)." } }),
  },
  {
    // O Modo férias de Mais › Férias
    nome: "ferias",
    titulo: "Férias",
    grava: true,
    descricao: "Liga o Modo férias de um dia a outro (as rotinas, as tarefas e a manutenção pausam; os remédios continuam), como em Mais › Família, ou cancela as férias marcadas.",
    entrada: obj({ de: DATA, ate: DATA, cancelar: { type: "boolean" } }),
  },
  {
    // O Prêmio de Recompensas
    nome: "definir_premio",
    titulo: "Prêmio do placar",
    grava: true,
    descricao:
      "O prêmio de um período do placar, como em Mais › Recompensas: o mesmo para quem vencer (premio) ou um para cada pessoa (por_pessoa: quem vencer ganha o seu). periodo: este (o de agora, padrão) ou proximo. tirar: true tira o prêmio. Empate: ninguém leva.",
    entrada: obj({
      periodo: { type: "string", enum: ["este", "proximo"] },
      premio: { type: "string", description: "O prêmio de quem vencer (ex.: escolher o filme de sábado)." },
      por_pessoa: { type: "array", maxItems: 10, items: obj({ pessoa: { type: "string" }, premio: { type: "string" } }, ["pessoa", "premio"]) },
      tirar: { type: "boolean" },
    }),
  },
  {
    nome: "premio_entregue",
    titulo: "Prêmio entregue",
    grava: true,
    descricao:
      "Marca o prêmio de um período que já fechou como entregue (o Entregue do Histórico de Recompensas), ou desmarca com entregue false. Sem periodo, o mais recente com vencedor e prêmio ainda não entregue. periodo: o começo do período (o de de cronologia_placar, em anteriores).",
    entrada: obj({ periodo: DATA, entregue: { type: "boolean" } }),
  },
  {
    // o Alterar do Selecionar de Mais › Rotinas, pelo CorrerIA
    nome: "alterar_rotinas",
    titulo: "Alterar vários cadastros",
    grava: true,
    descricao:
      "Muda de uma vez quem faz, os pontos ou os cômodos de várias rotinas, manutenções ou remédios (os ids de cronologia_cadastros), deste em diante, como o Alterar do Selecionar de Mais › Rotinas. Só o que vier muda.",
    entrada: obj(
      {
        ids: { type: "array", minItems: 1, maxItems: 200, items: { type: "string" } },
        quem: { type: "string", description: "Quem faz (vazio: ninguém em especial)." },
        revezam: { type: "array", items: { type: "string" }, maxItems: MAX_TAKE_TURNS, description: "Só rotinas: quem se reveza, na ordem da vez (2 pessoas ou mais); vazio: ninguém mais se reveza." },
        pontos: { type: "integer", minimum: 0, maximum: 1000 },
        comodos: { type: "array", items: { type: "string" }, description: "Os cômodos, pelo nome; vazio tira." },
      },
      ["ids"],
    ),
  },
  {
    // O Extrato e os Deméritos de Recompensas
    nome: "mudar_extrato",
    titulo: "Mudar o Extrato",
    grava: true,
    apaga: true,
    descricao:
      "Numa linha do Extrato do placar (o id dela, de cronologia_placar): tira os pontos (acao tirar: saem do placar), devolve os que acabaram de ser tirados (acao devolver, até 10 minutos depois) ou passa para outra pessoa (acao trocar, com quem), como na tela de Recompensas.",
    entrada: obj({ id: { type: "string", description: "O id da linha do extrato (de cronologia_placar)." }, acao: { type: "string", enum: ["tirar", "devolver", "trocar"] }, quem: { type: "string", description: "Com trocar: quem fica com os pontos." } }, ["id", "acao"]),
  },
  {
    nome: "demeritos",
    titulo: "Deméritos",
    grava: true,
    apaga: true,
    descricao:
      "A lista dos deméritos de Recompensas (o que tira pontos, como Toalha molhada na cama): novo (nome e pontos), mudar (o nome com novo_nome e/ou os pontos) ou apagar. Para descontar um demérito de alguém, use cronologia_dar_pontos.",
    entrada: obj(
      { acao: { type: "string", enum: ["novo", "mudar", "apagar"] }, nome: { type: "string" }, pontos: { type: "integer", minimum: 1, maximum: 1000 }, novo_nome: { type: "string" } },
      ["acao", "nome"],
    ),
  },
  // Os calendários de Mais › Calendários e o de cada pessoa
  {
    nome: "calendarios",
    titulo: "Calendários",
    grava: false,
    descricao: "Os calendários do Home Assistant como o CronologIA os vê: o nome, a cor, se está oculto, se aceita compromissos novos e de quem é (o calendário de cada pessoa).",
    entrada: obj({}),
  },
  {
    nome: "mudar_calendario",
    titulo: "Mudar calendário",
    grava: true,
    descricao:
      "Muda como um calendário aparece no CronologIA (Mais › Calendários): oculto (some do Agora e do Calendário) ou à vista, o nome e a cor. Com de_quem, passa a ser o calendário dessa pessoa (onde entram os compromissos dela); de_quem «ninguém» tira de quem o tinha.",
    entrada: obj(
      {
        calendario: { type: "string", description: "O id (calendar.…) ou o nome." },
        oculto: { type: "boolean" },
        nome: { type: "string", description: "O nome novo no CronologIA (vazio: o do Home Assistant)." },
        cor: { type: "string", enum: COLORS },
        de_quem: { type: "string", description: "O nome da pessoa, ou «ninguém»." },
        ja_avisa_no_celular: { type: "boolean", description: "Este calendário já avisa por outro aplicativo (o do Google, o do Outlook): o Avisar antes some dele." },
      },
      ["calendario"],
    ),
  },
  // O que só a tela fazia
  {
    nome: "opcoes",
    titulo: "Opções do CronologIA",
    grava: false,
    descricao:
      "As opções de agora do CronologIA: as de Configurações › Opções, o placar (Recompensas), os avisos dos remédios, as pessoas e os pets, o Levar para o ResolvIA e as integrações. Mude com cronologia_mudar_opcoes, cronologia_recompensas, cronologia_avisos, cronologia_pessoas e cronologia_levar_para_resolvia.",
    entrada: obj({}),
  },
  {
    nome: "mudar_opcoes",
    titulo: "Mudar opções",
    grava: true,
    descricao:
      "Muda opções de Mais › Configurações (só o que for mandado): a semana começa no domingo ou na segunda, o Local e observações nos compromissos, esconder o que já passou, as tarefas sem prazo no Agora, as tarefas do ResolvIA fora do Calendário, as listas do ResolvIA deixadas de fora, as contas do GerencIA escondidas, o Marcar por outras pessoas, o placar na Tela cheia, o calendário padrão, os Sensores no Home Assistant, os Feriados, o Criar backup sozinho, o Dia da diarista, as Vacinas e as integrações com o ResolvIA, o GerencIA e o MemorIA.",
    entrada: obj({
      semana_comeca: { type: "string", enum: ["domingo", "segunda"] },
      local_e_notas: { type: "boolean" },
      achar_horario_livre: { type: "boolean", description: "O Achar um horário livre, ao adicionar um compromisso." },
      mandar_para_fora: { type: "boolean", description: "O Mandar do compromisso: a mensagem do WhatsApp para quem não usa o CronologIA." },
      contar_os_dias: { type: "boolean", description: "O Contar os dias do compromisso: «Faltam 12 dias» no Agora e na Tela cheia." },
      remedios_da_viagem: { type: "boolean", description: "Os Remédios da viagem: quantos levar de cada um, num compromisso de dois dias ou mais e nos Dias fora." },
      como_se_faz: { type: "boolean", description: "O Como se faz da rotina, da manutenção e do remédio: a folha do MemorIA com o passo a passo, a um toque." },
      carro_pelos_quilometros: { type: "boolean", description: "A manutenção do carro vence pelo tempo ou pelos quilômetros, o que vier primeiro." },
      esconder_o_que_passou: { type: "boolean" },
      tarefas_sem_prazo: { type: "boolean" },
      tarefas_fora_do_calendario: { type: "boolean" },
      preparar_compromissos: { type: "boolean", description: "O Preparar dos compromissos: as tarefas de uma festa ou viagem no ResolvIA, com o prazo contado para trás." },
      listas_de_fora: { type: "array", items: { type: "string" }, description: "As listas do ResolvIA que não entram na agenda (o nome ou o id; a lista inteira de agora; vazia: todas entram)." },
      esconder_contas: { type: "boolean" },
      marcar_por_outros: { type: "boolean" },
      placar_na_tela_cheia: { type: "boolean" },
      calendario_padrao: { type: "string", description: "O nome ou o id; nenhum tira." },
      sensores: { type: "boolean" },
      feriados: { type: "boolean", description: "Os feriados nacionais na tela e o Pular feriados das rotinas (Opções › Feriados)." },
      backup_sozinho: { type: "boolean", description: "Um backup por semana na pasta share, sem ninguém tocar. Ligado de início." },
      resolvia: { type: "boolean" },
      gerencia: { type: "boolean" },
      memoria: { type: "boolean" },
      odisseia: { type: "boolean", description: "O que sai no OdisseIA (episódios, filmes e jogos), na agenda." },
      futebol: { type: "boolean", description: "Os jogos do time na agenda. O time e a chave se escolhem só na tela." },
      google_health: { type: "boolean", description: "A opção Sono: quanto cada pessoa dormiu, no Agora, pelos sensores escolhidos (sensor_de_saude)." },
      tempo: { type: "boolean", description: "A chuva e a temperatura na hora de cada compromisso, pela previsão do Home Assistant." },
      hora_de_sair: { type: "boolean", description: "O celular pode avisar a hora de sair para os compromissos com local, com o trânsito que o EconomIA pergunta ao TomTom ou ao Google." },
      // Opções › Dia da diarista
      dia_da_diarista: { type: "boolean", description: "Na véspera do compromisso da diarista, a mensagem para o WhatsApp já sai pronta: por onde começar e o que falta comprar." },
      diarista_nome: { type: "string", description: `O nome que o compromisso dela tem na agenda. De início, ${WORD}.` },
      diarista_whatsapp: { type: "string", description: "O telefone com o DDD; vazio tira." },
      diarista_avisar: { type: "boolean", description: "Avisa no celular às 18h da véspera." },
      diarista_valor: { type: "number", description: "O valor do dia, em reais: no dia, entra em Contas a pagar no GerencIA. 0 desliga." },
      diarista_dia_da_guia: { type: "integer", description: `O dia do mês em que a guia do eSocial vence, de 1 a ${DIA_MAX}; 0 volta ao da lei.` },
      diarista_guia_paga: { type: "boolean", description: "A guia do eSocial que aparece no Agora foi paga." },
      // Opções › Família
      vacinas: { type: "boolean", description: "A lista de vacinas de cada pessoa e pet, em Mais › Família, com as que faltam no Agora." },
      vacinas_avisar: { type: "boolean", description: "Avisa no celular uma semana antes de cada dose." },
      medidas: { type: "boolean", description: "Peso, pressão e febre: anotar a medida de cada pessoa e pet, com o gráfico." },
      medidas_do_celular: { type: "boolean", description: "O peso, a pressão e a temperatura entram sozinhos, dos sensores escolhidos (sensor_de_saude): o celular, a balança." },
      sensor_de_saude: SENSOR_FIELD,
      documentos: { type: "boolean", description: "Documentos que vencem: a habilitação, o passaporte e o seguro de cada pessoa e pet, com a validade." },
      documentos_avisar: { type: "boolean", description: "Avisa no celular 90 e 30 dias antes de cada documento vencer, e no dia." },
    }),
  },
  {
    nome: "recompensas",
    titulo: "Ajustes do placar",
    grava: true,
    descricao:
      "Os ajustes de Mais › Recompensas (só o que for mandado): ligar o placar, quem participa (a lista inteira), o período (semana, quinzena, mes ou outro, a cada N dias, semanas, meses ou anos), avisar o resultado no celular, pontuar à mão, o lembrete do placar (o horário HH:MM, ou nao; e quem recebe) e a mesada pelos pontos (um valor fixo e quanto vale cada ponto, por pessoa). Mudar quem participa ou o período recomeça a contagem do período de agora.",
    entrada: obj({
      ligado: { type: "boolean" },
      participantes: { type: "array", items: { type: "string" }, maxItems: 10 },
      periodo: { type: "string", enum: ["semana", "quinzena", "mes", "outro"], description: "outro: a cada N dias, semanas, meses ou anos (mande cada e unidade)." },
      cada: { type: "integer", minimum: 1, maximum: 365, description: "periodo outro: de quantos em quantos dias (ou a unidade) o placar fecha." },
      unidade: { type: "string", enum: ["dias", "semanas", "meses", "anos"], description: "A unidade de cada. Padrão: dias." },
      avisar_resultado: { type: "boolean" },
      pontuar_a_mao: { type: "boolean" },
      lembrete: { type: "string", description: "HH:MM, ou nao." },
      lembrete_para: { type: "array", items: { type: "string" }, description: "Quem recebe o lembrete; vazia: todos os que participam." },
      mesada: { type: "boolean", description: "Mesada pelos pontos: quando o placar fecha, o valor de cada pessoa vai para o cofrinho dela no GerencIA." },
      valores: { type: "array", maxItems: 10, description: "Os valores da mesada, só de quem mudar.", items: obj({ pessoa: { type: "string" }, por_periodo: { type: "number", minimum: 0, description: "O valor fixo, em reais, cada vez que o placar fecha." }, por_ponto: { type: "number", minimum: 0, description: "Quanto vale cada ponto, em reais." } }, ["pessoa"]) },
    }),
  },
  {
    nome: "avisos",
    titulo: "Avisos dos remédios",
    grava: true,
    descricao: "Configurações › Opções › Avisos de remédio e Avisos da agenda no celular (só o que for mandado): avisar os remédios no celular, depois de quantos minutos de atraso avisar quem cuida (de 0 a 720; 0 não avisa) e quem cuida (a lista inteira das pessoas).",
    entrada: obj({ remedios: { type: "boolean" }, atraso_minutos: { type: "integer", minimum: 0, maximum: LATE_MAX }, quem_cuida: { type: "array", items: { type: "string" }, maxItems: 10 }, agenda: { type: "boolean", description: "O Avisar quando outra pessoa mudar: cada pessoa recebe no celular o que os outros adicionam, mudam ou apagam no calendário dela." }, chuva: { type: "boolean", description: "Às 18h, a chuva prevista para os compromissos de amanhã." }, tempestade: { type: "string", description: "Os avisos de Perigo e Grande Perigo do INMET: a região (Norte Goiano, Vale do Paraíba Paulista…), ou nao." }, defesa_civil: { type: "string", description: "Os alertas altos e extremos da Defesa Civil: a cidade, dentro da região escolhida em tempestade, ou nao." } }),
  },
  {
    nome: "pessoas",
    titulo: "Pessoas e pets",
    grava: true,
    apaga: true,
    descricao:
      "Mais › Família › Pessoas e pets: nova (uma pessoa sem login ou um pet, com pet true), mudar (pet, quem recebe os avisos dela em cuida, vazio tira, e o que ela não pode comer em alergias, a lista inteira, vazia tira) ou apagar (só quem foi adicionado aqui; as pessoas do Home Assistant ficam). Um pet só aparece nos remédios. O calendário de cada pessoa é pelo cronologia_mudar_calendario.",
    entrada: obj({ acao: { type: "string", enum: ["nova", "mudar", "apagar"] }, nome: { type: "string" }, pet: { type: "boolean" }, cuida: { type: "string", description: "Quem recebe os avisos (uma pessoa)." }, alergias: { type: "array", items: { type: "string", enum: ALLERGY_IDS }, description: "O que a pessoa não pode comer. O EconomIA avisa na lista de compras." }, alergia_outra: { type: "string", description: "Outro alimento, separado por vírgula (kiwi, corante)." } }, ["acao", "nome"]),
  },
  {
    nome: "levar_para_resolvia",
    titulo: "Levar para o ResolvIA",
    grava: true,
    descricao: "Em qual lista do ResolvIA as manutenções e as rotinas viram tarefas (o Levar para o ResolvIA): o nome ou o id da lista de cada uma, ou nenhuma para parar de levar. Só com a integração com o ResolvIA ligada.",
    entrada: obj({ manutencoes: { type: "string", description: "A lista, ou nenhuma." }, rotinas: { type: "string", description: "A lista, ou nenhuma." } }),
  },
  // O horário livre para todos e a mensagem do compromisso para quem é de fora
  {
    nome: "horario_livre",
    titulo: "Horário livre",
    grava: false,
    descricao:
      "Os horários em que ninguém tem nada na agenda («quando dá para jantar todo mundo?»), em dias diferentes, já calculados. Só conta o que está na agenda: quem não anota parece livre. Para marcar o escolhido, cronologia_criar_compromisso.",
    entrada: obj({
      pessoas: { type: "array", items: { type: "string" }, description: "Quem vai (os nomes). Sem elas, todas as que têm calendário." },
      minutos: { type: "integer", minimum: 15, maximum: LIVRE_MAX.minutos, description: "Quanto dura. Padrão: 60." },
      parte: { type: "string", enum: PARTS.map((p) => p.id).filter(Boolean), description: "Sem ela, das 8h às 22h." },
      de: DATA,
      ate: DATA,
      quantos: { type: "integer", minimum: 1, maximum: 10, description: "Padrão: 3." },
    }),
  },
  {
    nome: "mandar_compromisso",
    titulo: "Mandar compromisso",
    grava: false,
    descricao:
      "A mensagem pronta de um compromisso para quem não usa o CronologIA: o dia, a hora, o endereço, o mapa e um link que põe na agenda de quem recebe, mais o link que abre o WhatsApp com ela. Não envia nada: a pessoa escolhe a conversa e manda.",
    entrada: obj({ id: ID, com_observacoes: { type: "boolean", description: "Leva também as observações do compromisso. Pergunte antes. Padrão: não." } }, ["id"]),
  },
  // Os dias que faltam para um compromisso (services/countdown.js)
  {
    nome: "contar_os_dias",
    titulo: "Contar os dias",
    grava: true,
    descricao:
      "Liga (ou para) a contagem de um compromisso: «Faltam 12 dias», com uma figura, no Agora e na Tela cheia. Até três ao mesmo tempo. As que já contam estão em cronologia_resumo (contagens). Para «quanto falta para a praia?», veja cronologia_agenda e responda, sem ligar nada.",
    entrada: obj({ id: ID, figura: { type: "string", enum: FIGURES.map((x) => x.id), description: "Sem ela, a que combina com o nome." }, parar: { type: "boolean", description: "true: para de contar." } }, ["id"]),
  },
  // Quantos remédios levar numa viagem (services/travel-medicine.js)
  {
    nome: "remedios_da_viagem",
    titulo: "Remédios da viagem",
    grava: false,
    descricao:
      "Quantos remédios levar numa viagem, de cada pessoa e pet: as doses entre a saída e a volta, as de reserva e quantos faltam em casa. A viagem é o id do compromisso, de e ate (o dia da saída e o da volta) ou, sem nada disso, os Dias fora de Mais › Família. de_vez_em_quando: os que não têm conta, só lembre de levar. Para pôr o que falta na lista de compras, cronologia_remedio_em_casa com na_lista true, ou economia_por_na_lista.",
    entrada: obj({
      id: ID, de: DATA, ate: DATA,
      pessoas: { type: "array", items: { type: "string" }, description: "Quem vai, pessoas e pets. Sem elas, as marcadas no CronologIA; sem marca, a do calendário do compromisso ou todas." },
      reserva: { type: "integer", description: `Dias de reserva, se a volta atrasar (0 a ${BOOKING_MAX}). Sem ela, a do CronologIA (de início, ${RESERVE}).` },
    }),
  },
  // Os preparativos de um compromisso (services/preparations.js)
  {
    nome: "preparativos",
    titulo: "Preparativos",
    grava: false,
    descricao:
      "Os preparativos dos compromissos: os modelos (Festa, Viagem, Volta às aulas e os da casa), com as tarefas e quantos dias antes cada uma, e os compromissos já preparados, com o que falta e o prazo de cada tarefa no ResolvIA.",
    entrada: obj({}),
  },
  {
    nome: "preparar_compromisso",
    titulo: "Preparar compromisso",
    grava: true,
    descricao:
      "Põe numa lista do ResolvIA as tarefas dos preparativos de um compromisso, com o prazo contado para trás; se o compromisso muda de dia, os prazos mudam juntos. Veja os modelos em cronologia_preparativos e mostre as tarefas à pessoa antes. Num já preparado, soma as tarefas ditas.",
    entrada: obj(
      {
        id: ID,
        modelo: { type: "string", description: "O nome do modelo. Sem tarefas, entram todas as dele." },
        tarefas: { type: "array", maxItems: MAX_PREPAROS, items: obj({ nome: { type: "string" }, dias_antes: { type: "integer", minimum: 0, maximum: DAYS_LIMIT } }, ["nome", "dias_antes"]), description: "As tarefas, no lugar das do modelo (dias_antes 0: no dia). O modelo guardado não muda." },
        lista: { type: "string", description: "O nome ou o id da lista do ResolvIA. Só precisa quando há mais de uma." },
      },
      ["id"],
    ),
  },
  {
    nome: "apagar_preparativos",
    titulo: "Apagar preparativos",
    grava: true,
    apaga: true,
    descricao: "Tira do ResolvIA as tarefas abertas dos preparativos de um compromisso; as feitas ficam. O compromisso não muda. id: o de cronologia_preparativos.",
    entrada: obj({ id: { type: "string", description: "O id do preparo, de cronologia_preparativos." } }, ["id"]),
  },
  {
    nome: "trazer_tarefas",
    titulo: "Trazer tarefas do ResolvIA",
    grava: true,
    descricao:
      "Transforma tarefas de uma lista do ResolvIA em Rotinas da casa (o Trazer do ResolvIA): a que se repete lá vira Depois de feita, de tantos em tantos dias; as outras, Só uma vez. De início tira as tarefas da lista. Os anexos não vão junto: com todas, a que tem anexo fica na lista. Sem tarefas, o erro diz as que dá para trazer.",
    entrada: obj(
      {
        lista: { type: "string", description: "O nome ou o id da lista do ResolvIA." },
        tarefas: { type: "array", items: { type: "string" }, description: "Os nomes das tarefas, ou [\"todas\"]." },
        calendario: { type: "string", description: "Onde criar as rotinas; sem ele, o calendário padrão." },
        tirar_da_lista: { type: "boolean" },
      },
      ["lista"],
    ),
  },
  {
    nome: "fazer_backup",
    titulo: "Fazer backup",
    grava: true,
    descricao: "Salva um backup do CronologIA na pasta share do Home Assistant (o Backup de Mais › Configurações › Dados). Restaurar, importar e começar do zero, só pela tela.",
    entrada: obj({}),
  },
  // Só os nomes e quantos, nunca o conteúdo
  {
    nome: "anexos",
    titulo: "Anexos",
    grava: false,
    descricao:
      "Os arquivos anexados no CronologIA às contas (boleto, fatura, comprovante), às manutenções (nota, laudo, garantia, manual) e aos remédios (receita, bula): só o nome, o rótulo, o formato, o tamanho e a data, nunca o que está escrito neles. Sem item, os itens que têm anexos e quantos cada um.",
    entrada: obj({ item: { type: "string", description: "O id (de cronologia_cadastros) ou parte do nome do item." } }),
  },
  // Os números com o sinal e, com graficos, as séries de Mais › Gráficos
  {
    nome: "indicadores",
    titulo: "Indicadores e gráficos",
    grava: false,
    descricao:
      'A fonte para análise, "como estamos" e "o que piorou" na agenda da casa: os números de agora com o sinal (bom, ruim, neutro): rotinas e manutenções feitas de quantas esperadas nos últimos 30 dias, rotinas atrasadas, manutenções vencidas e as dos próximos 14 dias, doses de remédio esquecidas e tomadas com atraso, contas atrasadas e as dos próximos 14 dias, os compromissos dos próximos 7 dias (com os próximos pelo nome); o de cada mês (até 12) e o de cada pessoa (com o placar, os pontos). ' +
      "Com graficos: true, também a série curta de cada gráfico de Mais › Gráficos (quem faz o quê, as doses de cada dia, feito × esperado por mês e, com o placar, os pontos por pessoa), com a frase que diz se vai bem ou mal.",
    entrada: obj({
      graficos: { type: "boolean", description: "true: inclui as séries de cada gráfico (para uma análise)." },
      ano: { type: "integer", description: "Só o resumo daquele ano: as rotinas feitas, por pessoa e por mês, e as doses no horário." },
    }),
  },
  {
    nome: "feriados",
    titulo: "Feriados nacionais",
    grava: false,
    descricao:
      "Os próximos feriados nacionais (a lista da BrasilAPI; sem internet, pela conta: as datas fixas e, pela Páscoa, o Carnaval, a Sexta-feira Santa e o Corpus Christi), ou os de um período. Aparecem no Agora e no Calendário, sem ir para os calendários do Home Assistant. Uma rotina com pular_feriados não fica pendente no feriado.",
    entrada: obj({ de: DATA, ate: DATA, quantos: { type: "integer", minimum: 1, maximum: 50, description: "Sem período: quantos dos próximos (padrão 5)." } }),
  },
  NOW_TOOL,
  {
    nome: "rotinas_esquecidas",
    titulo: "Rotinas esquecidas",
    grava: false,
    descricao:
      `As rotinas da casa que estão ficando para trás, como no fim de Mais › Rotinas: as mais puladas (nos últimos ${DIALOG} dias, puladas em ${MIN_RATE}% ou mais das vezes em que eram para ser feitas e pelo menos ${MIN_SKIPS} vezes; a taxa é puladas ÷ (puladas + feitas); a de maior taxa primeiro) e as esquecidas (o tempo desde a última vez feita é ${RATIO} vezes a frequência ou mais, a pior primeiro; a que nunca foi feita conta da criação), com quando foi feita pela última vez e quantas vezes foi feita das que eram para ser nos últimos ${DIALOG} dias. O feriado (na rotina que pula feriados) e os dias de férias não contam. Para fazer hoje, cronologia_mudar_dia; para mudar a frequência, cronologia_editar_compromisso, com o id.`,
    entrada: obj({}),
  },
  {
    nome: "diarista",
    titulo: "Dia da diarista",
    grava: false,
    descricao:
      "O dia da diarista, na véspera e no dia do compromisso dela: quando ela vem, os cômodos por onde começar (os que têm limpeza atrasada), os produtos que faltam comprar, a mensagem pronta e o link que abre o WhatsApp com ela. Nada é mandado: quem manda é a pessoa. Também a guia do eSocial perto de vencer, para quem vem mais dias por semana do que a lei deixa.",
    entrada: obj({}),
  },
  {
    nome: "voos",
    titulo: "Voos das férias",
    grava: false,
    descricao:
      "Os voos acompanhados no modo férias (pela AirLabs: situação, rota, horário previsto e estimado, atraso em minutos, terminal e portão de embarque). Com codigo, consulta um voo específico na hora (ex.: LA3021); com atualizar: true, atualiza os voos acompanhados agora.",
    entrada: obj({
      codigo: { type: "string", description: "Código IATA do voo (ex.: LA3021, G31234) para consultar na hora." },
      atualizar: { type: "boolean", description: "true: atualiza agora o status dos voos acompanhados na AirLabs." },
    }),
  },
  {
    nome: "gerenciar_voo",
    titulo: "Acompanhar ou tirar voo",
    grava: true,
    apaga: true,
    descricao:
      "Adiciona (acao adicionar: codigo IATA, data AAAA-MM-DD e nota opcional como Ida ou Volta) ou tira (acao remover: codigo ou id) um voo acompanhado nas Férias. Quando a chave da AirLabs está configurada, o CronologIA avisa no celular atraso, portão e cancelamento.",
    entrada: obj(
      {
        acao: { type: "string", enum: ["adicionar", "remover"] },
        codigo: { type: "string", description: "Código IATA do voo (ex.: LA3021)." },
        data: DATA,
        nota: { type: "string", description: "Nota curta opcional (ex.: Ida, Volta)." },
        id: { type: "string", description: "Id do voo (para remover)." },
      },
      ["acao"],
    ),
  },
  FOOTBALL_TOOL,
  QUOTAS_TOOL,
  {
    nome: "vacinas",
    titulo: "Vacinas da família",
    grava: false,
    descricao:
      `As vacinas de cada pessoa e pet no CronologIA: as que passaram da idade e não estão marcadas (falta_marcar), as próximas, com a data, e as tomadas. A conta segue o calendário do SUS, pela data de nascimento; não vale para gestante nem para quem tem doença crônica. Quem decide a dose é o posto ou o médico: diga isso ao responder.`,
    entrada: obj({ pessoa: { type: "string", description: "O nome da pessoa ou do pet. Sem ele, todos." } }),
  },
  {
    nome: "marcar_vacina",
    titulo: "Marcar uma vacina",
    grava: true,
    descricao:
      "Marca uma dose como tomada (ou que não precisa, ou desmarca) para uma pessoa ou um pet, e grava a data de nascimento, que é de onde saem as vacinas da idade. Veja antes os nomes com cronologia_vacinas. Uma vacina que não está na lista entra com nova: true (a V10 do cachorro, por exemplo).",
    entrada: obj(
      {
        pessoa: { type: "string", description: "O nome da pessoa ou do pet." },
        vacina: { type: "string", description: "O nome da vacina, com a dose quando há mais de uma («Penta, 2ª dose»), ou o id de cronologia_vacinas." },
        data: { type: "string", description: "O dia da dose, AAAA-MM-DD. Sem ele, hoje; nao_sei para uma dose antiga sem o dia." },
        situacao: { type: "string", enum: ["tomou", "nao_precisa", "desmarcar"], description: "De início, tomou." },
        nova: { type: "boolean", description: "Uma vacina fora da lista." },
        cada_meses: { type: "integer", description: "Com nova: de quantos em quantos meses se repete (12 é todo ano). Sem ele, não se repete." },
        nascimento: { type: "string", description: "A data de nascimento, AAAA-MM-DD." },
      },
      ["pessoa"],
    ),
  },
  {
    nome: "documentos",
    titulo: "Documentos que vencem",
    grava: false,
    descricao:
      "Os documentos de cada pessoa e pet no CronologIA (habilitação, passaporte, identidade, visto, seguro), com a validade, e o que não vale até o fim de uma viagem com voo marcado (na_viagem). O CronologIA não guarda o número do documento, e a foto não sai por aqui.",
    entrada: obj({ pessoa: { type: "string", description: "O nome da pessoa ou do pet. Sem ele, todos." } }),
  },
  {
    nome: "guardar_documento",
    titulo: "Guardar um documento",
    grava: true,
    apaga: true,
    descricao: "Guarda um documento de uma pessoa ou de um pet com a validade, muda a validade de um que já está lá ou apaga. Não peça nem guarde o número do documento.",
    entrada: obj(
      {
        pessoa: { type: "string", description: "O nome da pessoa ou do pet." },
        documento: { type: "string", description: `O tipo (${Object.keys(TIPOS_DOC).join(", ")}) ou, para mudar e apagar, o nome ou o id de cronologia_documentos.` },
        nome: { type: "string", description: "No visto, no seguro e no outro: um nome para reconhecer («Seguro do carro»)." },
        vence: { type: "string", description: "A validade, AAAA-MM-DD, ou nao_vence." },
        novo: { type: "boolean", description: "Entra mais um, mesmo já havendo um do mesmo tipo." },
        apagar: { type: "boolean", description: "Apaga o documento." },
      },
      ["pessoa", "documento"],
    ),
  },
  {
    nome: "carros",
    titulo: "Carros",
    grava: false,
    descricao:
      "Os carros da casa: os quilômetros do painel na última leitura (e o dia dela), quanto cada um anda por mês e as manutenções dele, com o dia da próxima e quantos quilômetros faltam. Diga de quando é a leitura: o número de hoje é uma conta do CronologIA.",
    entrada: obj({ carro: { type: "string", description: "O nome do carro. Sem ele, todos." } }),
  },
  {
    nome: "anotar_quilometros",
    titulo: "Anotar os quilômetros do carro",
    grava: true,
    descricao: "Anota os quilômetros do painel de um carro («abasteci, está com 45.230»). As manutenções que contam os quilômetros mudam de dia, se precisar. Um carro que não está na lista entra com novo true. Com apagar true, tira a leitura do dia. O carro vendido sai da lista com tirar_carro true, e volta com voltar_carro true.",
    entrada: obj(
      {
        carro: { type: "string", description: "O nome do carro (cronologia_carros); com um só na casa, pode faltar." },
        km: { type: "integer", minimum: 0, description: "O número do painel." },
        dia: { type: "string", description: "AAAA-MM-DD (ou hoje, ontem); sem ele, hoje." },
        novo: { type: "boolean", description: "Cadastra o carro com esse nome." },
        apagar: { type: "boolean" },
        tirar_carro: { type: "boolean", description: "Tira o carro da lista; as manutenções dele ficam na agenda, só pelo tempo." },
        voltar_carro: { type: "boolean", description: "Desfaz o tirar_carro, por 30 dias: o carro volta com as leituras (em carro, o da resposta do tirar_carro, ou o nome)." },
      },
      [],
    ),
  },
  ...measureTools(obj),
  ...deviceTools(obj),
  {
    nome: "informacoes_medicas",
    titulo: "Informações médicas dos remédios",
    grava: false,
    descricao:
      "As informações médicas salvas nos remédios cadastrados no CronologIA (para que serve, como tomar, efeitos colaterais, cuidados, interações e aviso quando a dose foge do comum). Sem filtro, lista todos os remédios com informações salvas. Use remedio e/ou quem para filtrar.",
    entrada: obj({
      remedio: { type: "string", description: "Nome (ou parte do nome) do remédio." },
      quem: { type: "string", description: "Quem toma (nome da pessoa ou do pet)." },
    }),
  },
  // Quanto resta do remédio
  {
    nome: "remedio_em_casa",
    titulo: "Quanto resta do remédio",
    grava: true,
    descricao:
      "Quanto há em casa de um remédio cadastrado e em quantos dias acaba. tem: grava quantos há agora (daí em diante cada dose tomada desconta). comprei: soma uma compra. parar: true deixa de contar. na_lista: true põe na lista de compras do EconomIA e false tira. Sem nenhum deles, só diz quanto resta. O que resta também vem em cronologia_resumo e cronologia_cadastros (em_casa).",
    entrada: obj(
      {
        remedio: { type: "string", description: "Nome (ou parte do nome) do remédio." },
        quem: { type: "string", description: "Quem toma, quando mais de uma pessoa toma o mesmo remédio." },
        tem: { type: "number", description: "Quantos há em casa agora: comprimidos, cápsulas, gotas, ml… (0 a 99999)." },
        sai: { type: "number", description: "Quantos saem a cada dose. Só quando a dose não diz a quantidade (50 mg, por exemplo)." },
        comprei: { type: "number", description: "Quantos foram comprados agora: soma ao que há." },
        parar: { type: "boolean", description: "true: deixa de contar este remédio." },
        na_lista: { type: "boolean", description: "true: põe na lista de compras do EconomIA; false: tira." },
      },
      ["remedio"],
    ),
  },
];
// The lines of the tool agora (the Agora of the CorrerIA shows them). Com 8, os remédios e as rotinas deixavam a manutenção vencida de fora, e o
// quadro de lá dizia que não havia nenhuma. São 40 de cada tipo
const NOW_MAX = 40;
// O que o manual do app diz (manual.js), sem IA
TOOLS.push({ nome: "como_usar", titulo: "Como usar o CronologIA", grava: false, descricao: MANUAL.descricao(), entrada: obj({ pergunta: { type: "string", description: "A pergunta, com as palavras da pessoa." } }, ["pergunta"]) });
const BY_NAME_MAP = new Map(TOOLS.map((f) => [f.nome, f]));

/**
 * A lista segue o que está ligado no app, como o toolList(on) do ResolvIA (a recusa na hora continua). on: {placar, resolvia, feriados, ia}; sem on,
 * todas. Placar desligado: sem as ferramentas dele e sem os pontos nas outras; o recompensas fica só com o que liga (ligado e participantes).
 * ResolvIA desligado: sem o levar e o trazer, nem as opções das listas. Feriados desligado: sem a ferramenta e sem o pular_feriados. Usar IA
 * desligado: sem o ler_arquivo (quem lê é a IA daqui). Local e observações desligado: as notas só nos modelos, e o local só com a Hora de sair.
 */
const ONLY_WITH = { placar: ["placar", "dar_pontos", "definir_premio", "premio_entregue", "mudar_extrato", "demeritos"], resolvia: ["levar_para_resolvia", "trazer_tarefas"], feriados: ["feriados"], ia: ["ler_arquivo"], diarista: ["diarista"], vacinas: ["vacinas", "marcar_vacina"], medidas: ["medidas", "anotar_medida"], documentos: ["documentos", "guardar_documento"], preparos: ["preparativos", "preparar_compromisso", "apagar_preparativos"], livre: ["horario_livre"], mandar: ["mandar_compromisso"], contagem: ["contar_os_dias"], mala: ["remedios_da_viagem"], carros: ["carros", "anotar_quilometros"], copias: ["copias_antigas"], futebol: ["jogos_do_time"] };
const FIELDS_WITH = { placar: ["pontos", "placar_na_tela_cheia", "marcar_por_outros"], resolvia: ["listas_de_fora", "tarefas_sem_prazo", "tarefas_fora_do_calendario", "preparar_compromissos"], feriados: ["pular_feriados"], diarista: ["diarista_guia_paga"], vacinas: ["vacinas_avisar"], medidas: ["medidas_do_celular"], documentos: ["documentos_avisar"], carros: ["a_cada_km", "carro", "km_ultima_vez", "km"], folhas: ["como_se_faz"], local: ["local"], sair: ["chegar"], familia: ["familia"] };
export function itemList(on = {}) {
  const off = Object.keys({ ...ONLY_WITH, ...FIELDS_WITH }).filter((k) => on[k] === false);
  const outside = new Set(off.flatMap((k) => ONLY_WITH[k] || []));
  const noField = new Set(off.flatMap((k) => FIELDS_WITH[k] || []));
  return TOOLS.filter((f) => !outside.has(f.nome)).map((f) => {
    const t = { ...f, apaga: !!f.apaga };
    const leaves = (k) => noField.has(k) && !(f.nome === "mudar_opcoes" && k === "como_se_faz"); // ali ele é a opção que liga
    if (f.nome === "recompensas" && on.placar === false) {
      t.descricao = "O placar está desligado no CronologIA: ligue com ligado true e quem participa (participantes). Os outros ajustes, depois de ligado.";
      t.entrada = obj({ ligado: f.entrada.properties.ligado, participantes: f.entrada.properties.participantes });
    } else if (Object.keys(f.entrada.properties).some(leaves)) {
      t.entrada = { ...f.entrada, properties: Object.fromEntries(Object.entries(f.entrada.properties).filter(([k]) => !leaves(k))) };
    }
    if (on.notas === false) t.entrada = notesOfModels(t);
    return t;
  });
}

// ------------------------------------------------------------------ helpers

const pad = (n) => String(n).padStart(2, "0");
const ymd = ymdOf;
const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const isDay = (s) => /^\d{4}-\d{2}-\d{2}$/.test(String(s || ""));
const msOf = (s) => (isDay(s) ? fromIsoDay(s).getTime() : Date.parse(s));
const hm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
const dm = (s) => (isDay(String(s).slice(0, 10)) ? `${String(s).slice(8, 10)}/${String(s).slice(5, 7)}/${String(s).slice(0, 4)}` : String(s || ""));
const json = (v) => JSON.stringify(v);
// O atraso de uma esquecida, «4,2 vezes a frequência»
const timesText = (x) => `${String(x.razao).replace(".", ",")} vezes a frequência`;
const leftOf = (ix) => ix.esquecidas || { puladas: [], esquecidas: [] };
const row = (v, n = 200) => String(v == null ? "" : v).replace(/\s+/g, " ").trim().slice(0, n);
const text = (v, n = 2000) => String(v == null ? "" : v).replace(/\r/g, "").trim().slice(0, n);
const money = (v) => (v == null ? "" : `R$ ${Number(v).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`);
const plural = (n, one, several) => `${n} ${n === 1 ? one : several}`;
const utcStamp = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");

/**
 * The year of a DD/MM: the day nearest to today (in December «05/01» is next month; in January «30/12» was last week), the first one from `desde` on
 * (the end of a period, a new event) or the last one up to `limite` (when something was done).
 */
function yearOfDay(m, d, today, { desde: since, limite: limit } = {}) {
  const days = [0, 1, -1, 2].map((k) => new Date(today.getFullYear() + k, m - 1, d)).filter((t) => t.getMonth() === m - 1);
  const areValid = days.filter((t) => (!since || t >= since) && (!limit || t <= limit)).sort((a, b) => Math.abs(a - (since || today)) - Math.abs(b - (since || today)));
  return (areValid[0] || today).getFullYear();
}

/** A day the AI wrote: AAAA-MM-DD, DD/MM/AAAA, DD/MM, hoje, amanhã, ontem (a real day of the calendar). */
export function parseDay(v, today, field = "data", noYear = {}) {
  const s = foldText(v);
  if (!s || s === "hoje") return startOfDay(today);
  if (s === "amanha") return addDays(today, 1);
  if (s === "depois de amanha") return addDays(today, 2);
  if (s === "ontem") return addDays(today, -1);
  let y;
  let m;
  let d;
  let r = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
  if (r) [y, m, d] = [r[1], r[2], r[3]].map(Number);
  else if ((r = /^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/.exec(s))) [d, m, y] = [Number(r[1]), Number(r[2]), r[3] ? Number(r[3]) : yearOfDay(Number(r[2]), Number(r[1]), today, noYear)];
  const t = r ? new Date(y, m - 1, d) : null;
  if (!t || t.getFullYear() !== y || t.getMonth() !== m - 1 || t.getDate() !== d) throw error(`${field}: data inválida (${v}). Use AAAA-MM-DD.`);
  return t;
}

/** A time: HH:MM, H:MM, 9h, 9h30, 14:00:00 -> "HH:MM". */
export function parseTime(v, field = "inicio") {
  const r = /^(\d{1,2})(?:[:h](\d{2})?)?(?::\d{2})?$/.exec(row(v).toLowerCase().replace(/\s/g, ""));
  const h = r ? Number(r[1]) : NaN;
  const m = r && r[2] ? Number(r[2]) : 0;
  if (!(h >= 0 && h <= 23 && m >= 0 && m <= 59)) throw error(`${field}: horário inválido (${v}). Use HH:MM.`);
  return `${pad(h)}:${pad(m)}`;
}

const at = (day, t) => {
  const [h, m] = t.split(":").map(Number);
  return new Date(day.getFullYear(), day.getMonth(), day.getDate(), h, m);
};

/** O tempo de um pedido ("2 semanas", "a cada 10 dias") em {n, unit}; o que não é um número inteiro de dias, semanas, meses ou
 *  anos ("1,5 dias", "0 dias"): null, e não outro tempo parecido (o parseEvery lê o texto livre da agenda). */
const askedInterval = (v) => (/^(?:a cada\s+)?[1-9]\d{0,2}\s*[a-z]+$/.test(foldText(v)) ? parseEvery(v) : null);

/** "FREQ=WEEKLY;BYDAY=MO,WE" -> "toda semana (seg, qua)"; no fim do mês, "todo mês (no último dia útil)". */
export function repeatText(rrule) {
  if (!rrule) return "";
  const p = Object.fromEntries(String(rrule).replace(/^RRULE:/, "").split(";").map((x) => x.split("=")));
  const n = Number(p.INTERVAL || 1);
  const u = { DAILY: ["todo dia", "dias"], WEEKLY: ["toda semana", "semanas"], MONTHLY: ["todo mês", "meses"], YEARLY: ["todo ano", "anos"] }[p.FREQ];
  if (!u) return "repete";
  let s = n > 1 ? `a cada ${n} ${u[1]}` : u[0];
  if (p.BYDAY && p.FREQ === "WEEKLY") {
    const map = { SU: "dom", MO: "seg", TU: "ter", WE: "qua", TH: "qui", FR: "sex", SA: "sáb" };
    s += ` (${p.BYDAY.split(",").map((d) => map[d] || d).join(", ")})`;
  }
  // Do dia 29 em diante, o último dia nos meses sem ele: a vez de 28/02 também é da conta do dia 31
  const day = endDay(rrule);
  if (day) s += p.FREQ === "YEARLY" ? " (29/02; nos anos sem ele, 28/02)" : ` (dia ${day}; nos meses curtos, o último)`;
  else if (monthEndText(rrule)) s += ` (${monthEndText(rrule)})`;
  if (p.COUNT) s += `, ${plural(Number(p.COUNT), "vez", "vezes")}`;
  else if (p.UNTIL && Number.isFinite(whenMs(p.UNTIL))) s += ` até ${dm(ymd(new Date(whenMs(p.UNTIL))))}`; // 23:59 here is already tomorrow in UTC
  return s;
}

/** The parts of an occurrence id ("calendar.casa|uid|2026-11-08" or "...|20261108T190000"): {cal, uid, quando}. */
export function partsId(id) {
  const s = String(id || "").trim();
  const i = s.indexOf("|");
  const j = s.lastIndexOf("|");
  if (i < 1 || j <= i + 1 || j === s.length - 1) return null;
  return { cal: s.slice(0, i), uid: s.slice(i + 1, j), quando: s.slice(j + 1) };
}

/**
 * When an id points to: a start (ISO or AAAA-MM-DD) or a recurrence id (20261108, 20261108T190000,...Z). The Google calendar gives the recurrence id
 * of a repeating event as <event id>_<the date> (abc123_20261108T110000Z).
 */
export function whenMs(q) {
  const r = /^(?:[^|]*_)?(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})(\d{2})(Z?))?$/.exec(String(q || ""));
  if (r) {
    const [y, m, d, h = 0, mi = 0, s = 0] = r.slice(1, 7).map((x) => Number(x || 0));
    return r[7] ? Date.UTC(y, m - 1, d, h, mi, s) : new Date(y, m - 1, d, h, mi, s).getTime();
  }
  return msOf(q);
}

const model = (k) => (k ? KINDS[k.kind].label : null);
const maintStatus = (m) => (m.state === "vencida" ? `vencida há ${plural(-m.days, "dia", "dias")}` : m.days === 0 ? "vence hoje" : m.state === "perto" ? `vence em ${plural(m.days, "dia", "dias")}` : "em dia");

// ------------------------------------------------------------------ the tools

export class Tools {
  /**
   * store, home, gerencia (contas do GerencIA) and gerenciaOn(); calStates() (id -> state of Home Assistant);
   * fetchEvents(cal, startIso, endIso) -> events; createEvent(cal, ev), updateEvent(cal, uid, ev, {recurrence_id,
   * recurrence_range}), deleteEvent(cal, uid, opts): the same as the screen's commands.
   */
  constructor({ lembrar: remember = null, indicadores: indicators = null, arquivos: files = null, voos: flights = null, store, home, gerencia, gerenciaOn = () => false, calStates, fetchEvents, createEvent, updateEvent, deleteEvent, apagados: deleted = () => [], trazerDeVolta: bringBack = null, copias: backups = () => [], tirarCopias: removeCopies = null, acharFolha: findSheet = null, log, ler: read = null, awaySync = () => {}, prefsChanged = () => {}, setApp = null, backup = null }) {
    Object.assign(this, { lembrar: remember, indicadores: indicators, arquivos: files, voos: flights, store, home, gerencia, gerenciaOn, calStates, fetchEvents, createEvent, updateEvent, deleteEvent, apagados: deleted, trazerDeVolta: bringBack, copias: backups, tirarCopias: removeCopies, acharFolha: findSheet, log, ler: read, awaySync, prefsChanged, backup });
    // As opções pela IA gravam pelo mesmo caminho da tela (o applyApp do server.js); sem ele (testes), só o store a revisão: as férias e os
    // deméritos também passam por aqui (o applyApp do server.js: a tela aberta vê na hora); sem ele (nos testes), o store e, nas férias, o awaySync
    this.setApp =
      setApp ||
      ((p) => {
        const r = this.store.setApp(p);
        if (p && "away" in p) this.awaySync();
        return r;
      });
  }

  // ---------------------------------------------------------------- As opções, pela IA

  /** As pessoas da casa: as do Home Assistant e as adicionadas aqui (sem os pets, salvo com `pets`). */
  _pessoas(pets = false) {
    const people = this.store.data.app.people || {};
    const ha = [...(this.home.persons ? this.home.persons.values() : [])].map((p) => p.name).filter(Boolean);
    return [...new Set([...ha, ...Object.keys(people).filter((n) => pets || !people[n].pet)])];
  }

  _pessoa(v, field) {
    const n = foldText(row(v, 40));
    const all = this._pessoas();
    const p = all.find((x) => foldText(x) === n) || all.find((x) => n && foldText(x).split(" ")[0] === n);
    if (!p) throw error(`${field}: ${row(v, 40) || "(vazio)"} não é uma pessoa da casa. As pessoas: ${all.join(", ") || "nenhuma"}.`);
    return p;
  }

  /** Quem se reveza numa rotina, na ordem da vez, pessoas da casa; vazio: ninguém. */
  _revezam(v) {
    if (!Array.isArray(v)) throw error("revezam: a lista das pessoas, na ordem da vez.");
    const names = [...new Set(v.map((n) => this._pessoa(n, "revezam")))].slice(0, MAX_TAKE_TURNS);
    if (names.length === 1) throw error("revezam: duas pessoas ou mais.");
    return names;
  }

  /** Quem faz a rotina, nas respostas: quem, ou de quem é a vez e quem se reveza. */
  _whoDoes(who, takesTurns) {
    return takesTurns ? { ...(who ? { vez_de: who } : {}), revezam: takesTurns } : who ? { quem: who } : {};
  }

  /** As listas de tarefas do Home Assistant (as do ResolvIA): [{id, nome}]. */
  _listas() {
    const st = this.home.todos && this.home.todos.states ? [...this.home.todos.states] : [];
    return st.filter(([, s]) => s).map(([id, s]) => ({ id, nome: (s.attributes && s.attributes.friendly_name) || id }));
  }

  _lista(v, field = "lista") {
    const all = this._listas();
    const t = row(v, 120);
    const n = foldText(t);
    const l = all.find((x) => x.id === t) || all.find((x) => foldText(x.nome) === n) || all.find((x) => n && foldText(x.nome).includes(n));
    if (!l) throw error(`${field}: lista não encontrada: ${t || "(vazio)"}. As listas do ResolvIA: ${all.map((x) => `${x.nome} (${x.id})`).join(", ") || "nenhuma"}.`);
    return l;
  }

  /** O que está ligado agora (a lista de ferramentas e o recursos do correria.json). */
  enabled() {
    const app = this.store.data.app || {};
    const details = app.event_details === true;
    return { placar: !!this.placarOn(), notas: details, local: details || app.sair_on === true, sair: app.sair_on === true, carros: app.carros_on === true, resolvia: app.resolvia_on === true, feriados: app.feriados !== false, ia: !app.ai_off, diarista: !!(app.diarista && app.diarista.on), vacinas: !!(app.vacinas && app.vacinas.on), medidas: !!(app.medidas && app.medidas.on), documentos: !!(app.documentos && app.documentos.on), preparos: app.resolvia_on === true && app.preparar_on === true, livre: app.horario_livre === true, mandar: app.mandar_on === true, contagem: app.contagem_on === true, mala: app.mala_on === true, folhas: app.folhas_on === true, copias: this.copias().length > 0, futebol: !!this.football && this.football.index().on, familia: !!((app.vacinas && app.vacinas.on) || (app.documentos && app.documentos.on)) };
  }

  /** A lista do GET de /api/integracao/ferramentas, só com o que está ligado. */
  listItems() {
    return itemList(this.enabled());
  }

  _resolviaEnabled() {
    if (this.store.data.app.resolvia_on !== true) throw error("A integração com o ResolvIA está desligada no CronologIA (ligue com cronologia_mudar_opcoes, resolvia true).");
  }

  async _como_usar(a) {
    const question = String(a.pergunta || "").trim().slice(0, 300);
    if (!question) throw error("pergunta: o que a pessoa quer saber fazer no CronologIA.");
    return MANUAL.resposta(question, await this._opcoes(), guideNumbers);
  }

  async _opcoes() {
    const di = this.store.data.app.diarista || {};
    const app = this.store.data.app || {};
    const sc = scoreSettings(app);
    const al = app.alerts || {};
    const people = app.people || {};
    const listName = (id) => (id ? (this._listas().find((l) => l.id === id) || { nome: id }).nome : null);
    const m = app.mirror || {};
    const cal = app.default_calendar ? this.calendarios().find((c) => c.id === app.default_calendar) : null;
    return json({
      opcoes: {
        semana_comeca: app.week_start === 0 ? "domingo" : "segunda",
        local_e_notas: !!app.event_details,
        achar_horario_livre: app.horario_livre === true,
        mandar_para_fora: app.mandar_on === true,
        contar_os_dias: app.contagem_on === true,
        remedios_da_viagem: app.mala_on === true,
        como_se_faz: app.folhas_on === true,
        carro_pelos_quilometros: app.carros_on === true,
        esconder_o_que_passou: !!app.hide_past,
        tarefas_sem_prazo: !!app.todo_undated,
        tarefas_fora_do_calendario: !!app.todo_off_calendar,
        preparar_compromissos: app.preparar_on === true,
        listas_de_fora: (app.todo_hidden || []).map(listName),
        esconder_contas: !!app.gerencia_hidden,
        marcar_por_outros: !!app.who_pick,
        placar_na_tela_cheia: app.placar_cheia !== false,
        calendario_padrao: cal ? cal.nome : null,
        sensores: app.sensors_on === true,
        feriados: app.feriados !== false,
        backup_sozinho: app.backup_auto !== false,
        dia_da_diarista: di.on === true,
        vacinas: !!(app.vacinas && app.vacinas.on),
        ...(app.vacinas && app.vacinas.on ? { vacinas_avisar: !!app.vacinas.avisar } : {}),
        medidas: !!(app.medidas && app.medidas.on),
        ...(app.medidas && app.medidas.on ? { medidas_do_celular: !!app.medidas.celular } : {}),
        sensores_de_saude: { ...((app.medidas || {}).sensores ? { medidas: app.medidas.sensores } : {}), ...(app.sono_sensores ? { sono: app.sono_sensores } : {}) },
        documentos: !!(app.documentos && app.documentos.on),
        ...(app.documentos && app.documentos.on ? { documentos_avisar: !!app.documentos.avisar } : {}),
        ...(di.on ? { diarista: { nome: di.palavra, whatsapp: prettyPhone(di.fone) || "nao", avisar: di.avisar, valor: di.conta ? di.valor : 0, dia_da_guia: di.dia || guideRule(ymdOf(new Date()).slice(0, 7)).dia } } : {}),
      },
      integracoes: { resolvia: app.resolvia_on === true, gerencia: app.gerencia_on === true, memoria: app.memoria_on === true, odisseia: app.odisseia_on === true, google_health: app.sono_on === true, tempo: app.tempo_on === true, hora_de_sair: app.sair_on === true, futebol: app.football_on === true, usar_ia: !app.ai_off },
      recompensas: { ligado: sc.enabled, participantes: sc.participants, periodo: sc.period, ...(sc.every ? { cada: everyLabel(sc.every) } : {}), avisar_resultado: sc.notify !== false, pontuar_a_mao: !!sc.manual, lembrete: sc.remind || "nao", lembrete_para: sc.remind_to || "todos", mesada: !!(sc.mesada && sc.mesada.on), ...(sc.mesada && sc.mesada.on ? { valores: Object.entries(sc.mesada.pessoas).map(([person, v]) => ({ pessoa: person, por_periodo: v.fixo, por_ponto: v.ponto })) } : {}) },
      avisos: { remedios: al.meds !== false, atraso_minutos: Number.isFinite(al.late) ? al.late : 30, quem_cuida: al.caregivers || [], agenda: app.agenda_mudou === true, chuva: app.chuva_vespera === true, tempestade: app.inmet || "nao", defesa_civil: (app.defesa || {}).nome || "nao" },
      pessoas: this._pessoas(true).map((n) => ({ nome: n, ...(people[n] && people[n].pet ? { pet: true } : {}), ...(people[n] && people[n].care ? { cuida: people[n].care } : {}), ...(people[n] && listNamesOf(people[n]).length ? { nao_pode_comer: listNamesOf(people[n]) } : {}), ...(people[n] ? { adicionada_aqui: true } : {}) })),
      levar_para_resolvia: { manutencoes: listName(m.maint_list), rotinas: listName(m.routine_list) },
      ferias: app.away ? { de: app.away.from, ate: app.away.to } : null,
    });
  }

  async _mudar_opcoes(a) {
    const p = {};
    const changed = [];
    const key = (field, key, yes, no, value = (v) => (v ? true : null)) => {
      if (a[field] === undefined) return;
      if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
      p[key] = value(a[field]);
      changed.push(a[field] ? yes : no);
    };
    if (a.semana_comeca !== undefined) {
      if (!["domingo", "segunda"].includes(a.semana_comeca)) throw error("semana_comeca: domingo ou segunda.");
      p.week_start = a.semana_comeca === "segunda" ? 1 : 0;
      changed.push(`a semana começa ${a.semana_comeca === "segunda" ? "na segunda" : "no domingo"}`);
    }
    key("local_e_notas", "event_details", "Local e observações nos compromissos", "sem Local e observações nos compromissos");
    key("achar_horario_livre", "horario_livre", "Achar um horário livre ligado", "Achar um horário livre desligado");
    key("mandar_para_fora", "mandar_on", "Mandar para quem é de fora ligado", "Mandar para quem é de fora desligado");
    key("contar_os_dias", "contagem_on", "Contar os dias ligado", "Contar os dias desligado");
    key("remedios_da_viagem", "mala_on", "Remédios da viagem ligados", "Remédios da viagem desligados");
    key("como_se_faz", "folhas_on", "Como se faz ligado", "Como se faz desligado");
    key("carro_pelos_quilometros", "carros_on", "o carro pelos quilômetros ligado", "o carro pelos quilômetros desligado");
    key("esconder_o_que_passou", "hide_past", "o que já passou fica escondido", "o que já passou aparece");
    key("tarefas_sem_prazo", "todo_undated", "as tarefas sem prazo aparecem no Agora", "as tarefas sem prazo saem do Agora");
    key("tarefas_fora_do_calendario", "todo_off_calendar", "as tarefas ficam fora do Calendário", "as tarefas aparecem no Calendário");
    key("preparar_compromissos", "preparar_on", "Preparar festas e viagens ligado", "Preparar festas e viagens desligado");
    key("esconder_contas", "gerencia_hidden", "as contas do GerencIA ficam escondidas", "as contas do GerencIA aparecem");
    key("marcar_por_outros", "who_pick", "o Feito pergunta quem fez", "o Feito não pergunta quem fez");
    key("placar_na_tela_cheia", "placar_cheia", "o placar aparece na Tela cheia", "o placar sai da Tela cheia", (v) => (v ? null : false));
    key("sensores", "sensors_on", "Sensores no Home Assistant ligados", "Sensores no Home Assistant desligados");
    key("feriados", "feriados", "os feriados aparecem (e as rotinas podem pular)", "sem os feriados (nem o Pular feriados das rotinas)", (v) => (v ? null : false));
    key("backup_sozinho", "backup_auto", "backup sozinho ligado (um por semana)", "backup sozinho desligado", (v) => (v ? null : false));
    key("resolvia", "resolvia_on", "integração com o ResolvIA ligada", "integração com o ResolvIA desligada");
    key("gerencia", "gerencia_on", "integração com o GerencIA ligada", "integração com o GerencIA desligada");
    key("memoria", "memoria_on", "trechos do MemorIA no Agora", "sem os trechos do MemorIA no Agora");
    key("odisseia", "odisseia_on", "o que sai no OdisseIA aparece na agenda", "a agenda fica sem o que sai no OdisseIA");
    key("futebol", "football_on", "os jogos do time aparecem na agenda", "a agenda fica sem os jogos do time");
    key("google_health", "sono_on", "a noite de cada pessoa aparece no Agora", "sem a noite de cada pessoa no Agora");
    key("tempo", "tempo_on", "o tempo aparece nos compromissos", "sem o tempo nos compromissos");
    key("hora_de_sair", "sair_on", "a hora de sair ligada", "a hora de sair desligada");
    this._changeCleaner(a, p, changed);
    // a opção e a chave de dentro dela (Opções › Família)
    for (const [key, blank, fields] of [
      ["vacinas", { on: false, avisar: false }, [["vacinas", "on", "vacinas"], ["vacinas_avisar", "avisar", "aviso das vacinas"]]],
      ["medidas", { on: false, celular: false }, [["medidas", "on", "peso, pressão e febre"], ["medidas_do_celular", "celular", "medidas do celular"]]],
      ["documentos", { on: false, avisar: false }, [["documentos", "on", "documentos que vencem"], ["documentos_avisar", "avisar", "aviso dos documentos"]]],
    ]) {
      for (const [field, keyName, name] of fields) {
        if (a[field] === undefined) continue;
        if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
        p[key] = { ...blank, ...(p[key] || this.store.data.app[key] || {}), [keyName]: a[field] };
        changed.push(`${name}: ${a[field] ? "sim" : "não"}`);
      }
    }
    if (a.sensor_de_saude !== undefined) {
      changed.push(await chooseSensor(a.sensor_de_saude || {}, p, { home: this.home, app: this.store.data.app, person: (v) => this._pessoa(v, "sensor_de_saude.pessoa"), fail: error }));
    }
    if (a.listas_de_fora !== undefined) {
      if (!Array.isArray(a.listas_de_fora)) throw error("listas_de_fora: a lista dos nomes (vazia: todas entram).");
      const ids = [...new Set(a.listas_de_fora.map((v) => this._lista(v, "listas_de_fora").id))];
      p.todo_hidden = ids;
      changed.push(ids.length ? `de fora da agenda: ${ids.map((id) => this._listas().find((l) => l.id === id).nome).join(", ")}` : "todas as listas do ResolvIA entram na agenda");
    }
    if (a.calendario_padrao !== undefined) {
      if (foldText(a.calendario_padrao) === "nenhum" || !row(a.calendario_padrao)) {
        p.default_calendar = null;
        changed.push("sem calendário padrão");
      } else {
        const c = this.calendario(a.calendario_padrao, true);
        p.default_calendar = c.id;
        changed.push(`calendário padrão: ${c.nome}`);
      }
    }
    if (!changed.length) throw error("Nada a mudar: mande ao menos uma opção. As de agora estão em cronologia_opcoes.");
    this.setApp(p);
    return `Opções mudadas: ${changed.join("; ")}.`;
  }

  async _recompensas(a) {
    const app = this.store.data.app || {};
    const sc = { ...scoreSettings(app), ...(app.score || {}) };
    const newItem = { enabled: !!sc.enabled, participants: [...(sc.participants || [])], period: sc.period || "semana", ...(sc.every ? { every: sc.every } : {}), anchor: sc.anchor || null, notify: sc.notify !== false, manual: !!sc.manual, remind: sc.remind || null, remind_to: sc.remind_to || null, mesada: sc.mesada || null };
    const changed = [];
    const key = (field, key, yes, no) => {
      if (a[field] === undefined) return;
      if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
      newItem[key] = a[field];
      changed.push(a[field] ? yes : no);
    };
    if (a.participantes !== undefined) {
      if (!Array.isArray(a.participantes)) throw error("participantes: a lista das pessoas.");
      const people = app.people || {};
      const names = [...new Set(a.participantes.map((v) => this._pessoa(v, "participantes")))];
      const pet = names.find((n) => people[n] && people[n].pet);
      if (pet) throw error(`${pet} é um pet: não entra no placar.`);
      if (names.length > 10) throw error("participantes: até 10 pessoas.");
      newItem.participants = names;
      changed.push(names.length ? `participam ${names.join(", ")}` : "ninguém participa");
    }
    key("ligado", "enabled", "placar ligado", "placar desligado");
    if (a.periodo !== undefined || a.cada !== undefined || a.unidade !== undefined) {
      // Cada (e unidade) sem o periodo é o Outro
      const kind = a.periodo === undefined ? "outro" : a.periodo;
      if (!["semana", "quinzena", "mes", "outro"].includes(kind)) throw error("periodo: semana, quinzena, mes ou outro.");
      if (kind !== "outro" && (a.cada !== undefined || a.unidade !== undefined)) throw error("cada e unidade são do periodo outro.");
      newItem.period = kind;
      delete newItem.every;
      if (kind === "outro") {
        const every = scoreEvery({ n: a.cada === undefined ? (sc.every || {}).n : a.cada, unit: a.unidade || (a.cada === undefined && sc.every ? sc.every.unit : "dias") });
        if (!every) throw error("periodo outro: mande cada (1 a 365 dias, 1 a 52 semanas, 1 a 24 meses ou 1 a 2 anos) e a unidade (dias, semanas, meses ou anos).");
        newItem.every = every;
        // conta do começo do período de agora: os pontos dele ficam
        newItem.anchor = ((this.store.data.score || {}).current || {}).start || newItem.anchor;
        changed.push(`período: a cada ${everyLabel(every)}`);
      } else changed.push(`período: ${{ semana: "a semana", quinzena: "a quinzena", mes: "o mês" }[kind]}`);
    }
    key("avisar_resultado", "notify", "o resultado vai para os celulares", "o resultado não vai para os celulares");
    key("pontuar_a_mao", "manual", "dá para pontuar à mão em Recompensas", "sem pontuar à mão");
    if (a.lembrete !== undefined) {
      const h = row(a.lembrete, 8);
      if (["nao", ""].includes(foldText(h))) {
        newItem.remind = null;
        changed.push("sem lembrete do placar");
      } else if (/^([01]\d|2[0-3]):[0-5]\d$/.test(h)) {
        newItem.remind = h;
        changed.push(`lembrete do placar às ${h}`);
      } else throw error("lembrete: HH:MM, ou nao.");
    }
    if (a.lembrete_para !== undefined) {
      if (!Array.isArray(a.lembrete_para)) throw error("lembrete_para: a lista de quem recebe (vazia: todos).");
      const names = [...new Set(a.lembrete_para.map((v) => this._pessoa(v, "lembrete_para")))];
      const outside = names.find((n) => !newItem.participants.includes(n));
      if (outside) throw error(`${outside} não participa do placar. Participam: ${newItem.participants.join(", ") || "ninguém"}.`);
      newItem.remind_to = names.length ? names : null;
      changed.push(names.length ? `o lembrete vai para ${names.join(", ")}` : "o lembrete vai para todos");
    }
    if (a.mesada !== undefined || a.valores !== undefined) {
      // A mesada pelos pontos (services/allowance.js): só com o GerencIA que tem os cofrinhos; os valores ligam
      if (a.mesada !== undefined && typeof a.mesada !== "boolean") throw error("mesada: true ou false.");
      const on = a.mesada === undefined ? true : a.mesada;
      if (on && !this.gerenciaOn()) throw error("A mesada precisa do GerencIA: ligue a integração em Mais › Configurações › Integrações.");
      if (on && !this.home.mesada.cofrinhos()) throw error("A mesada precisa do GerencIA 1.209.0 ou mais novo, aberto.");
      const peopleList = { ...((newItem.mesada || {}).pessoas || {}) };
      for (const v of Array.isArray(a.valores) ? a.valores : []) {
        const name = this._pessoa(v && v.pessoa, "valores");
        if (!newItem.participants.includes(name)) throw error(`${name} não participa do placar. Participam: ${newItem.participants.join(", ") || "ninguém"}.`);
        const src = peopleList[name] || { fixo: 0, ponto: 0 };
        for (const [k, field] of [["por_periodo", "fixo"], ["por_ponto", "ponto"]]) {
          if (v[k] === undefined) continue;
          if (!Number.isFinite(v[k]) || v[k] < 0) throw error(`${k}: um valor em reais, de zero para cima.`);
          src[field] = v[k];
        }
        peopleList[name] = src;
        changed.push(`a mesada de ${name}: ${formatMoney(src.fixo)} por período e ${formatMoney(src.ponto)} por ponto`);
      }
      if (a.mesada !== undefined) changed.push(on ? "mesada pelos pontos ligada" : "mesada pelos pontos desligada");
      newItem.mesada = { on, pessoas: peopleList };
    }
    if (!changed.length) throw error("Nada a mudar: mande ligado, participantes, periodo, cada, avisar_resultado, pontuar_a_mao, lembrete, lembrete_para, mesada ou valores.");
    if (newItem.enabled && !newItem.participants.length) throw error("Para ligar o placar, diga quem participa (participantes).");
    if (newItem.remind_to) newItem.remind_to = newItem.remind_to.filter((n) => newItem.participants.includes(n));
    this.setApp({ score: newItem });
    return `Recompensas: ${changed.join("; ")}.`;
  }

  async _avisos(a) {
    const al = { meds: true, late: 30, caregivers: [], ...(this.store.data.app.alerts || {}) };
    const changed = [];
    if (a.remedios !== undefined) {
      if (typeof a.remedios !== "boolean") throw error("remedios: true ou false.");
      al.meds = a.remedios;
      changed.push(a.remedios ? "os remédios avisam no celular" : "os remédios não avisam no celular");
    }
    if (a.atraso_minutos !== undefined) {
      const n = Number(a.atraso_minutos);
      if (!Number.isInteger(n) || n < 0 || n > LATE_MAX) throw error(`atraso_minutos: de 0 (não avisa) a ${LATE_MAX} (12 horas).`);
      al.late = n;
      changed.push(n ? `quem cuida é avisado com ${n} minutos de atraso` : "quem cuida não é avisado do atraso");
    }
    if (a.quem_cuida !== undefined) {
      if (!Array.isArray(a.quem_cuida)) throw error("quem_cuida: a lista das pessoas.");
      al.caregivers = [...new Set(a.quem_cuida.map((v) => this._pessoa(v, "quem_cuida")))].slice(0, 10);
      changed.push(al.caregivers.length ? `quem cuida: ${al.caregivers.join(", ")}` : "ninguém cuida");
    }
    const about = {};
    if (a.agenda !== undefined) {
      if (typeof a.agenda !== "boolean") throw error("agenda: true ou false.");
      about.agenda_mudou = a.agenda;
      changed.push(a.agenda ? "cada pessoa sabe quando outra muda a agenda dela" : "ninguém é avisado quando outra pessoa muda a agenda");
    }
    const duration = await weatherOptions(a, { app: this.store.data.app, cities: (region) => this.home.tempo.cities(region), fail: error });
    Object.assign(about, duration.change);
    changed.push(...duration.said);
    if (!changed.length) throw error("Nada a mudar: mande remedios, atraso_minutos, quem_cuida, agenda, chuva, tempestade ou defesa_civil.");
    if (["remedios", "atraso_minutos", "quem_cuida"].some((k) => a[k] !== undefined)) this.setApp({ alerts: al });
    if (Object.keys(about).length) this.setApp(about);
    return `Avisos: ${changed.join("; ")}.`;
  }

  async _toolPeople(a) {
    const people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
    const name = row(a.nome, 40);
    if (!name) throw error("Falta o nome.");
    const n = foldText(name);
    const everyOne = this._pessoas(true);
    const exists = everyOne.find((x) => foldText(x) === n);
    // A cor ou quem cuida de uma pessoa do Home Assistant também ficam em people: por ele não se sabe de onde ela é
    const ofHA = !!exists && [...(this.home.persons ? this.home.persons.values() : [])].some((p) => p.name === exists);
    if (a.pet !== undefined && typeof a.pet !== "boolean") throw error("pet: true ou false.");
    const takesCare = a.cuida === undefined ? undefined : row(a.cuida, 40) ? this._pessoa(a.cuida, "cuida") : "";
    if (takesCare && people[takesCare] && people[takesCare].pet) throw error(`${takesCare} é um pet: quem cuida é uma pessoa.`);
    if (a.alergias !== undefined && !Array.isArray(a.alergias)) throw error("alergias: uma lista.");
    const allergy = a.alergias === undefined && a.alergia_outra === undefined ? null : { ...(a.alergias !== undefined ? { alergias: a.alergias } : {}), ...(a.alergia_outra !== undefined ? { alergia_outra: row(a.alergia_outra, 160) } : {}) };
    if (allergy && (a.pet === true || (a.pet === undefined && exists && people[exists] && people[exists].pet))) throw error("As alergias são só das pessoas.");
    if (a.acao === "nova") {
      if (exists) throw error(`Já existe ${exists}. Para mudar, acao mudar.`);
      if (Object.keys(people).length >= 40) throw error("Já são 40 pessoas e pets adicionados.");
      people[name] = { ...(a.pet ? { pet: true } : {}), ...(takesCare ? { care: takesCare } : {}), ...cleanAllergies(allergy) };
      this.setApp({ people });
      return `${a.pet ? "Pet adicionado" : "Pessoa adicionada"}: ${name}${takesCare ? ` (os avisos vão para ${takesCare})` : ""}.`;
    }
    if (!exists) throw error(`${name} não está na lista. Pessoas e pets: ${everyOne.join(", ") || "ninguém"}.`);
    if (a.acao === "apagar") {
      if (ofHA || !people[exists]) throw error(`${exists} é uma pessoa do Home Assistant: só sai por lá.`);
      delete people[exists];
      for (const v of Object.values(people)) if (v.care === exists) delete v.care;
      this.setApp({ people });
      return `Tirado de Pessoas e pets: ${exists}. O que já foi marcado continua.`;
    }
    if (a.acao !== "mudar") throw error("acao: nova, mudar ou apagar.");
    if (a.pet === undefined && takesCare === undefined && !allergy) throw error("Diga o que muda: pet, cuida ou alergias.");
    const v = { ...(people[exists] || {}) };
    const changed = [];
    if (allergy) {
      const stays = cleanAllergies({ ...v, ...allergy });
      delete v.alergias;
      delete v.alergia_outra;
      Object.assign(v, stays);
      changed.push(listNamesOf(v).length ? `não pode comer: ${listNamesOf(v).join(", ")}` : "sem alergia marcada");
    }
    if (a.pet !== undefined) {
      if (a.pet && (ofHA || !people[exists])) throw error(`${exists} é uma pessoa do Home Assistant: não vira pet.`);
      if (a.pet) v.pet = true;
      else delete v.pet;
      changed.push(a.pet ? "é um pet" : "não é um pet");
    }
    if (takesCare !== undefined) {
      if (takesCare === exists) throw error("Quem cuida é outra pessoa.");
      if (takesCare) v.care = takesCare;
      else delete v.care;
      changed.push(takesCare ? `os avisos vão para ${takesCare}` : "sem alguém escolhido para os avisos");
    }
    people[exists] = v;
    this.setApp({ people });
    return `${exists}: ${changed.join("; ")}.`;
  }

  /** Os horários em que ninguém tem nada (services/free-time.js), como o Achar um horário livre da tela. */
  async _horario_livre(a, ctx, now) {
    if (this.store.data.app.horario_livre !== true) throw error("O Achar um horário livre está desligado no CronologIA (ligue com cronologia_mudar_opcoes, achar_horario_livre true).");
    const owners = this.donos(now);
    const allItems = [...owners.values()];
    if (!allItems.length) throw error("Nenhuma pessoa tem calendário. Diga de quem é cada um em Mais › Família, no CronologIA.");
    const who = Array.isArray(a.pessoas) && a.pessoas.length ? a.pessoas.map((n) => {
      const p = allItems.find((x) => foldText(x) === foldText(n));
      if (!p) throw error(`${row(n, 40)} não tem calendário no CronologIA. Têm: ${allItems.join(", ")}.`);
      return p;
    }) : allItems;
    const minutesCount = a.minutos === undefined ? 60 : Number(a.minutos);
    if (!(Number.isInteger(minutesCount) && minutesCount >= 15 && minutesCount <= LIVRE_MAX.minutos)) throw error(`minutos: de 15 a ${LIVRE_MAX.minutos}.`);
    if (a.parte !== undefined && !PARTS.some((p) => p.id && p.id === a.parte)) throw error("parte: manha, tarde ou noite.");
    const today = startOfDay(now);
    const request = a.de ? parseDay(a.de, today, "de") : today;
    const src = request < today ? today : request;
    const until = a.ate ? parseDay(a.ate, today, "ate", { desde: src }) : addDays(src, 6);
    if (until < src) throw error("O fim do período (ate) vem antes do começo (de).");
    if ((until - src) / DAY > LIVRE_DIAS) throw error(`Período grande demais (até ${LIVRE_DIAS} dias).`);
    const { lista: itemList, falhas: failures } = await this.eventos(src, until);
    const account = (c) => (owners.has(c.id) ? who.includes(owners.get(c.id)) : c.cria);
    const events = itemList.filter((x) => account(x.cal) && !parseKind(x.e.description)).map((x) => ({ inicio: new Date(x.s), fim: new Date(x.f), diaTodo: isDay(x.e.start), titulo: x.e.summary || "" }));
    const away = cleanAway(this.store.data.app.away);
    const outside = (d) => !!away && ymd(d) >= away.from && ymd(d) <= away.to;
    const l = schedules({ eventos: events, de: src, ate: addDays(until, 1), minutos: minutesCount, parte: a.parte || "", agora: now, fora: outside }).slice(0, Math.max(1, Math.min(10, Number(a.quantos) || 3)));
    return json({
      pessoas: who, minutos: minutesCount,
      horarios: l.map((x) => ({ data: ymd(x.inicio), dia: WEEKDAY[x.inicio.getDay()], inicio: hm(x.inicio), fim: hm(x.fim), ...(x.junto.length ? { no_dia: x.junto } : {}) })),
      ...(l.length ? {} : { aviso: "Nenhum horário livre desse tamanho no período. Tente outro período, outra parte do dia ou menos tempo." }),
      ...(failures.length ? { calendarios_sem_resposta: failures } : {}),
    });
  }

  /** A mensagem do Mandar (services/send-invite.js). */
  async _mandar_compromisso(a, ctx, now) {
    if (this.store.data.app.mandar_on !== true) throw error("O Mandar para quem é de fora está desligado no CronologIA (ligue com cronologia_mudar_opcoes, mandar_para_fora true).");
    const { raw } = await this.findEvent(a.id);
    if (parseKind(raw.description)) throw error("Só um compromisso vai para quem é de fora: este é um remédio, uma rotina, uma conta ou uma manutenção.");
    const [s, f] = [msOf(raw.start), msOf(raw.end)];
    const text = mensagemDoEvento({ titulo: raw.summary, inicio: new Date(s), fim: new Date(f || s), diaTodo: isDay(raw.start), local: raw.location, notas: a.com_observacoes === true ? raw.description : "" }, now);
    return json({ mensagem: text, abrir_whatsapp: zapLink("", text), ...(raw.description && a.com_observacoes !== true ? { aviso: "O compromisso tem observações, que não estão na mensagem." } : {}) });
  }

  /** Os dias que faltam (services/countdown.js). */
  async _contar_os_dias(a) {
    if (this.store.data.app.contagem_on !== true) throw error("O Contar os dias está desligado no CronologIA (ligue com cronologia_mudar_opcoes, contar_os_dias true).");
    const { cal, raw } = await this.findEvent(a.id);
    const c = this.home.contagem;
    if (a.parar === true) {
      const k = chaveDaContagem(cal.id, raw.uid, raw.recurrence_id);
      if (!c.todas[k]) return `${raw.summary} já não estava contando os dias.`;
      c.tira(k);
      return `Parou de contar os dias para ${raw.summary}.`;
    }
    const { data, figura: figure } = c.todas[c.put(raw, { cal: cal.id, fig: a.figura || "" })];
    return `Contando os dias para ${raw.summary} (${data}, ${figuraDe(figure).nome}): ${missingText(data, c.hoje())}`;
  }

  /** O que a janela Remédios da viagem mostra (services/travel-medicine.js). Só lê: quem vai e a reserva guardados não mudam. */
  async _remedios_da_viagem(a, ctx, now) {
    const { malas: packings } = this.home;
    if (!packings.ligado()) throw error("Os Remédios da viagem estão desligados no CronologIA (ligue com cronologia_mudar_opcoes, remedios_da_viagem true).");
    let journey = packings.fora();
    let owner = "";
    if (a.id) {
      const { cal, raw } = await this.findEvent(a.id);
      journey = packings.ofEvent(cal.id, raw);
      owner = this.donos(now).get(cal.id) || "";
    } else if (a.de || a.ate) {
      if (!a.de || !a.ate) throw error("Diga de e ate: o dia da saída e o da volta.");
      const today = startOfDay(now);
      const src = parseDay(a.de, today, "de");
      const until = parseDay(a.ate, today, "ate", { desde: src });
      if (until < src) throw error("A volta (ate) vem antes da saída (de).");
      journey = { nome: "Viagem", start: ymd(src), end: ymd(addDays(until, 1)) };
    } else if (!journey) throw error("Diga a viagem: o id do compromisso, ou de e ate. Não há Dias fora marcados.");
    if (a.reserva !== undefined && !(Number.isInteger(a.reserva) && a.reserva >= 0 && a.reserva <= BOOKING_MAX)) throw error(`reserva: de 0 a ${BOOKING_MAX} dias.`);
    let v;
    try {
      v = packings.ver(journey);
    } catch (err) {
      throw err.code ? error(err.message) : err;
    }
    if (a.reserva !== undefined) v.mala.reserva = a.reserva;
    if (a.pessoas !== undefined) {
      if (!Array.isArray(a.pessoas) || !a.pessoas.length) throw error("pessoas: os nomes de quem vai.");
      v.mala.quem = a.pessoas.map((n) => {
        const name = [...v.pessoas.map((x) => x.nome), ...this._pessoas(true)].find((x) => foldText(x) === foldText(row(n, 40)));
        return name || this._pessoa(n, "pessoas");
      });
    }
    const m = buildPacking(v, owner);
    // com uma pessoa só tomando remédio, a tela não pergunta quem vai (buildPacking a leva sempre); aqui vale quem foi pedido
    const requested = (n) => a.pessoas === undefined || v.mala.quem.includes(n);
    const peopleList = m.pessoas.filter((p) => requested(p.nome) && p.itens.length);
    const spoken = a.pessoas === undefined ? [] : v.mala.quem.filter((n) => !peopleList.some((p) => p.nome === n));
    const looseItems = m.avulsos.filter((x) => requested((v.pessoas.find((p) => foldText(p.nome) === foldText(x.quem)) || {}).nome));
    const inPacking = (x) => (x.na ? { na_mala: true } : {});
    return json({
      viagem: v.nome, saida: isDay(journey.start) ? journey.start : `${ymd(new Date(v.de))} ${hm(new Date(v.de))}`, volta: isDay(journey.start) ? v.ultimo : `${ymd(new Date(v.ate))} ${hm(new Date(v.ate))}`,
      dias: v.dias, dias_de_reserva: v.mala.reserva,
      pessoas: peopleList.map((p) => ({
        nome: p.nome || "Sem pessoa",
        remedios: p.itens.map((x) => ({ remedio: x.nome, leve: takeText(x.conta), doses: x.conta.doses, doses_de_reserva: x.conta.dosesReserva, ...(x.conta.naSaida == null ? {} : { em_casa: homeText(x.conta), faltam: x.conta.falta, ...(x.conta.falta ? { aviso: missingTextList(x.conta) } : {}) }), ...inPacking(x) })),
      })),
      ...(spoken.length ? { sem_dose_na_viagem: spoken } : {}),
      ...(looseItems.length ? { de_vez_em_quando: looseItems.map((x) => ({ remedio: x.nome, ...(x.quem ? { quem: x.quem } : {}), ...inPacking(x) })) } : {}),
      ...(v.sem_resposta.length ? { calendarios_sem_resposta: v.sem_resposta } : {}),
    });
  }

  /** A folha do MemorIA pedida em como_se_faz: {id, titulo}; null tira; undefined: não veio. */
  async _requestedSheet(a) {
    if (a.como_se_faz == null) return undefined;
    if (!this.home.como.ligado()) throw error("O Como se faz está desligado no CronologIA (ligue com cronologia_mudar_opcoes, como_se_faz true).");
    try {
      return await this.acharFolha(String(a.como_se_faz));
    } catch (err) {
      throw error(`como_se_faz: ${err.message}`);
    }
  }

  /** O como_se_faz de um item, para as leituras: {} sem nenhuma folha. */
  _como(x) {
    const f = this.home.como && x.uid ? this.home.como.ofEvent(x.cal, x.uid) : null;
    return f ? { como_se_faz: f.titulo } : {};
  }

  _prepsEnabled() {
    this._resolviaEnabled();
    if (this.store.data.app.preparar_on !== true) throw error("O Preparar festas e viagens está desligado no CronologIA (ligue com cronologia_mudar_opcoes, preparar_compromissos true).");
  }

  /** Os modelos e o que está andando. */
  async _preparativos() {
    this._prepsEnabled();
    const { casa: home, feitos: done } = this.home.preparos.indice();
    const missing = (e) => e.tarefas.filter((t) => !t.saiu).map((t) => ({ tarefa: t.nome, prazo: t.prazo || "sem prazo", ...(t.feita ? { feita: true } : {}) }));
    return json({
      modelos: modelsOf(home).map((m) => ({ nome: m.nome, tarefas: m.tarefas.map((t) => `${t.nome} (${daysBefore(t.dias)})`) })),
      preparados: Object.entries(done).map(([id, e]) => ({
        id, compromisso: e.nome, dia: e.data, ...(e.sumiu ? { aviso: "O compromisso saiu da agenda. Pergunte à pessoa se as tarefas saem também." } : {}), lista: this._listName(e.lista), tarefas: missing(e),
      })),
    });
  }

  _listName(id) {
    return (this.home.todos.index(Date.now(), []).lists.find((l) => l.id === id) || {}).name || id;
  }

  async _preparar_compromisso(a, ctx) {
    this._prepsEnabled();
    const { cal, raw } = await this.findEvent(a.id);
    const { casa: home, feitos: done } = this.home.preparos.indice();
    const name = foldText(row(a.modelo, 40));
    const m = name ? modelsOf(home).find((x) => foldText(x.nome) === name || x.id === name) : null;
    if (name && !m && !a.tarefas) throw error(`Não achei o modelo ${row(a.modelo, 40)}. Os modelos: ${modelsOf(home).map((x) => x.nome).join(", ")}.`);
    const tasks = Array.isArray(a.tarefas) && a.tarefas.length ? a.tarefas.map((t) => ({ nome: t && t.nome, dias: t && t.dias_antes })) : m && m.tarefas.filter((t) => !t.fora);
    if (!tasks) throw error("Diga o modelo ou as tarefas, cada uma com dias_antes.");
    const already = done[`${cal.id}|${raw.uid}${raw.recurrence_id ? `|${raw.recurrence_id}` : ""}`];
    const theyUse = this.home.todos.index(Date.now(), this.store.data.app.todo_hidden || []).lists.filter((l) => l.features & 1 && l.features & 48 && !l.hidden && !l.unavailable);
    if (!already && !a.lista && theyUse.length !== 1) throw error(theyUse.length ? `Diga a lista: ${theyUse.map((l) => l.name).join(", ")}.` : "Nenhuma lista do ResolvIA aceita tarefa com prazo.");
    const l = already ? null : a.lista ? this._lista(a.lista, "lista") : { id: theyUse[0].id, nome: theyUse[0].name };
    const r = await this.home.preparos.criar(raw, { cal: cal.id, modelo: "", nome: "", tarefas: tasks, lista: l && l.id, mais: !!already });
    const e = this.home.preparos.feitos[r.chave];
    if (m && !already) e.modelo = m.nome;
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} preparou ${raw.summary}`);
    const newList = e.tarefas.slice(-(r.criadas + r.faltam));
    return `Preparativos de ${raw.summary}, em ${this._listName(e.lista)}: ${newList.map((t) => `${t.nome} (${t.prazo})`).join("; ")}.${r.faltam ? ` ${r.faltam} entram daqui a pouco.` : ""} Id: ${r.chave}.`;
  }

  async _apagar_preparativos(a) {
    this._prepsEnabled();
    const id = this.home.trocas.chave(String(a.id || "").trim());
    const e = this.home.preparos.feitos[id];
    if (!e || e.tiradas) throw error("Não achei esses preparativos. Veja o id em cronologia_preparativos.");
    const n = await this.home.preparos.apagar(id);
    return `Preparativos de ${e.nome}: ${n === 1 ? "1 tarefa saiu" : `${n} tarefas saíram`} da lista.`;
  }

  async _levar_para_resolvia(a) {
    this._resolviaEnabled();
    const m = { maint_list: null, routine_list: null, ...(this.store.data.app.mirror || {}) };
    const changed = [];
    for (const [field, key, labelText] of [["manutencoes", "maint_list", "as manutenções"], ["rotinas", "routine_list", "as rotinas"]]) {
      if (a[field] === undefined) continue;
      if (["nenhuma", "nenhum", ""].includes(foldText(row(a[field])))) {
        m[key] = null;
        changed.push(`${labelText} não vão mais para o ResolvIA`);
      } else {
        const l = this._lista(a[field], field);
        m[key] = l.id;
        changed.push(`${labelText} vão para ${l.nome}`);
      }
    }
    if (!changed.length) throw error("Mande manutencoes e/ou rotinas: o nome da lista, ou nenhuma.");
    this.setApp({ mirror: { maint_list: m.maint_list || null, routine_list: m.routine_list || null } });
    return `Levar para o ResolvIA: ${changed.join("; ")}.`;
  }

  async _trazer_tarefas(a) {
    this._resolviaEnabled();
    const l = this._lista(a.lista);
    const prev = this.home.bringPreview(l.id);
    const say = () => prev.items.map((i) => `${i.summary}${i.every ? ` (a cada ${plural(i.every, "dia", "dias")})` : ""}`).join("; ");
    if (!prev.items.length) throw error(`A lista ${l.nome} não tem tarefa para trazer.`);
    const wants = Array.isArray(a.tarefas) ? a.tarefas.map((t) => foldText(row(t, 200))).filter(Boolean) : [];
    if (!wants.length) throw error(`Diga as tarefas (ou ["todas"]). Em ${l.nome}: ${say()}.`);
    // A rotina não tem anexos: com todas, a que tem um fica na lista; pelo nome, vem, e a resposta diz que ele não veio
    const withAttachment = prev.items.filter((i) => i.anexos).map((i) => i.summary);
    let stayedList = withAttachment;
    let items = prev.items.filter((i) => !i.anexos);
    if (!items.length && wants.length === 1 && wants[0] === "todas") throw error(`Nenhuma trazida: o anexo não vai junto, e todas têm um. Para trazer mesmo assim, diga os nomes: ${withAttachment.join("; ")}.`);
    if (!(wants.length === 1 && wants[0] === "todas")) {
      stayedList = [];
      items = [];
      for (const q of wants) {
        const i = prev.items.find((x) => foldText(x.summary) === q) || prev.items.find((x) => foldText(x.summary).includes(q));
        if (!i) throw error(`Tarefa não encontrada em ${l.nome}: ${q}. As que dá para trazer: ${say()}.`);
        if (!items.includes(i)) items.push(i);
      }
    }
    const defaultValue = this.store.data.app.default_calendar;
    if (!row(a.calendario) && !defaultValue) throw error(`Diga o calendario onde criar as rotinas. Os que aceitam compromissos novos: ${this.calendarios().filter((c) => c.cria && !c.fora).map((c) => c.nome).join(", ") || "nenhum"}.`);
    const cal = this.calendario(row(a.calendario) || defaultValue, true);
    const remove = a.tirar_da_lista !== false && prev.canDelete;
    const r = await this.home.bring({ entity_id: l.id, calendar: cal.id, uids: items.map((i) => i.uid), remove: remove });
    return `${plural(r.created, "rotina criada", "rotinas criadas")} em ${cal.nome}, de ${l.nome}${r.removed ? " (tiradas da lista)" : " (as tarefas continuam na lista)"}: ${items.map((i) => i.summary).join("; ")}.${stayedList.length ? ` Ficaram na lista, porque o anexo não vai junto: ${stayedList.join("; ")}. Para trazer mesmo assim, diga o nome.` : ""}${items.some((i) => i.anexos) ? ` Sem o anexo: ${items.filter((i) => i.anexos).map((i) => i.summary).join("; ")}.` : ""}`;
  }

  /**
   * What needs attention now, in short lines for the Agora of the CorrerIA:
   * {linhas: [{texto, detalhe?, tom?: atrasado|hoje, tipo}], total, placar?}. The danger notices of the weather first, then the late, what is due
   * now and the rest of today in time order. The bills of the GerencIA stay out (the GerencIA tells its own). tipo is what the line is (aviso,
   * remedio, rotina, conta, manutencao, evento), for the icon there. With familia, also vacina and documento, that the visitor of the house does
   * not see: an old CorrerIA would show them with the Visita on, and it does not ask for them.
   */
  async _agora(a, ctx, now) {
    const ix = this.index(now);
    const today = startOfDay(now);
    const todayYmd = ymd(today);
    const items = dangerRows(ix.tempo, now.getTime());
    const src = (w) => (w ? ` · ${w}` : "");
    const delay = (min) => (min >= 60 ? `${Math.floor(min / 60)} h` : `${Math.max(1, min)} min`);
    let kind = "";
    const by = (o, text, detail, hue, k = "") => items.push({ o, k, l: { texto: row(text, 90) || "(sem título)", ...(detail ? { detalhe: detail } : {}), ...(hue ? { tom: hue } : {}), tipo: kind } });
    kind = "remedio";
    for (const m of ix.meds || []) {
      if (m.state === "tomado" || m.state === "pulado") continue;
      if (m.state === "atrasado") by(0, m.summary, `atrasado ${delay(m.late_min)}${src(m.who)}`, "atrasado");
      else if (m.state === "agora") by(1, m.summary, `agora${src(m.who)}`, "hoje");
      else by(3, m.summary, `${m.time ? `às ${m.time}` : "hoje"}${src(m.who)}`, "", m.time || "99");
    }
    // O remédio que acaba em 5 dias ou menos; na lista de compras, não falta fazer nada
    for (const e of ix.estoque || []) if (e.acaba && !e.na_lista) by(e.dias === 0 ? 0 : 1, e.nome, `${lowercase(runsOutText(e))}${src(e.quem)}`, e.dias === 0 ? "atrasado" : "hoje");
    kind = "rotina";
    for (const x of ix.routines || []) {
      if (x.done) continue;
      const when = x.time || (periodInfo(x.period) ? periodInfo(x.period).when : "");
      if (x.yesterday) by(0, x.summary, `de ontem${src(saysWho(x))}`, "atrasado");
      else if (x.late > 0) by(0, x.summary, `atrasada ${plural(x.late, "dia", "dias")}${src(saysWho(x))}`, "atrasado");
      else by(3, x.summary, `${when ? `rotina · ${when}` : "rotina"}${src(saysWho(x))}`, "", x.time || "99");
    }
    // A rotina mais esquecida, no fim (a que já está aí como atrasada, não de novo); nas férias, nada
    const worst = ix.away ? null : leftOf(ix).esquecidas[0];
    if (worst && !items.some((i) => i.l.tipo === "rotina" && i.l.texto === row(worst.nome, 90))) by(4, worst.nome, `esquecida · ${worst.freq.charAt(0).toLowerCase()}${worst.freq.slice(1)} · ${doneText(worst)}`, "atrasado");
    kind = "conta";
    for (const b of ix.bills || []) {
      if (b.paid) continue;
      const value = b.value != null ? ` · ${money(b.value)}` : "";
      if (b.overdue) by(0, b.summary, `atrasada${value}`, "atrasado");
      else if (b.due === todayYmd) by(1, b.summary, `vence hoje${value}`, "hoje");
    }
    kind = "manutencao";
    if (!ix.away)
      for (const m of ix.maint || []) {
        if (m.state === "vencida") by(0, m.summary, maintStatus(m), "atrasado");
        else if (m.days === 0) by(1, m.summary, "vence hoje", "hoje");
      }
    const { lista: evs } = await this.eventos(today, addDays(today, 1));
    kind = "evento";
    for (const x of evs) {
      if (parseKind(x.e.description) || x.s >= addDays(today, 1).getTime() || Math.max(x.f, x.s + 1) <= now.getTime()) continue;
      const day = isDay(x.e.start);
      by(2, x.e.summary, day ? "o dia todo" : x.s <= now.getTime() ? `agora, até ${hm(new Date(x.f))}` : `às ${hm(new Date(x.s))}`, "", day ? "" : hm(new Date(x.s)));
    }
    if (a.familia === true) items.push(...lateFamilyRows(this.store.data.app, todayYmd).map((l) => ({ o: 0, k: "", l })));
    items.sort((p, q) => p.o - q.o || String(p.k).localeCompare(String(q.k)));
    const occasion = {};
    const out = { linhas: items.map((i) => i.l).filter((l) => (occasion[l.tipo] = (occasion[l.tipo] || 0) + 1) <= NOW_MAX), total: items.length };
    if (this.placarOn()) {
      const s = this.home.scoreIndex(now.getTime());
      out.placar = { periodo: { nome: s.current.label }, pontos: Object.fromEntries(s.rows.map((r) => [r.name, r.points])), lider: s.leader || (s.rows.some((r) => r.points) ? "empate" : "ninguém pontuou") };
      const prize = s.current.reward || Object.entries(s.current.prizes || {}).map(([n, t]) => `${n}: ${t}`).join(" · ");
      if (prize) out.placar.premio = prize;
    }
    return json(out);
  }

  _vaccinesEnabled() {
    const v = this.store.data.app.vacinas;
    if (!v || !v.on) throw error("As Vacinas estão desligadas no CronologIA (ligue com cronologia_mudar_opcoes, vacinas true).");
  }

  /** As vacinas de cada um, pela conta do services/vaccine-rules.js. */
  async _vacinas(a, ctx, now) {
    this._vaccinesEnabled();
    const people = this.store.data.app.people || {};
    const today = ymdOf(now);
    const names = row(a.pessoa, 40) ? [this._fromHome(a.pessoa)] : this._pessoas(true);
    const text = (d) => ({ id: d.id, vacina: d.nome, ...(d.dose ? { dose: d.dose } : {}) });
    return json({
      calendario: `SUS, ${calendarVersion()}`,
      pessoas: names.map((name) => {
        const p = people[name] || {};
        const l = dosesOf(p, today);
        const src = (group) => l.filter((d) => d.grupo === group);
        return {
          nome: name,
          ...(p.pet ? { pet: true } : p.nasc ? { nascimento: p.nasc } : { falta: "a data de nascimento" }),
          falta_marcar: src("conferir").map((d) => ({ ...text(d), ...(d.idade == null ? { desde: d.quando } : { idade: ageText(d.idade) }) })),
          proximas: src("proximas").slice(0, 12).map((d) => ({ ...text(d), data: d.quando })),
          tomadas: src("feitas").map((d) => ({ ...text(d), ...(d.feita === "nao" ? { nao_precisa: true } : d.feita === "sim" ? {} : { data: d.feita }) })),
        };
      }),
    });
  }

  /** O nome como está na lista de Pessoas e pets. */
  _fromHome(spoken) {
    const n = foldText(row(spoken, 40));
    const everyOne = this._pessoas(true);
    const name = everyOne.find((x) => foldText(x) === n) || everyOne.find((x) => foldText(x).split(" ")[0] === n);
    if (!name) throw error(`${row(spoken, 40) || "Sem nome"} não está na lista. Pessoas e pets: ${everyOne.join(", ") || "ninguém"}.`);
    return name;
  }

  async _marcar_vacina(a, ctx, now) {
    this._vaccinesEnabled();
    const name = this._fromHome(a.pessoa);
    const people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
    const today = ymdOf(now);
    const p = people[name] || {};
    const did = [];
    const dayOf = (v, field) => {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(v) || Number.isNaN(Date.parse(v)) || v > today) throw error(`${field}: AAAA-MM-DD, até hoje.`);
      return v;
    };
    if (a.nascimento !== undefined) {
      if (p.pet) throw error("Num pet, a data de nascimento não muda as vacinas.");
      p.nasc = dayOf(row(a.nascimento), "nascimento");
      did.push(`nascimento em ${brDate(p.nasc)}`);
    }
    if (a.vacina !== undefined) {
      const situation = a.situacao || "tomou";
      if (!["tomou", "nao_precisa", "desmarcar"].includes(situation)) throw error("situacao: tomou, nao_precisa ou desmarcar.");
      const value = situation === "desmarcar" ? "" : situation === "nao_precisa" ? "nao" : a.data === "nao_sei" ? "sim" : a.data ? dayOf(row(a.data), "data") : today;
      if (a.nova === true) {
        const n = a.cada_meses === undefined ? 0 : a.cada_meses;
        if (!Number.isInteger(n) || n < 0 || n > 240) throw error("cada_meses: de 1 a 240.");
        const vacx = p.vacx || [];
        const id = `x${1 + Math.max(0, ...vacx.map((x) => Number(x.id.slice(1))))}`;
        const newOne = row(a.vacina, 60);
        if (!newOne) throw error("Falta o nome da vacina.");
        if (situation !== "tomou") throw error("Com nova, a situacao é tomou.");
        p.vacx = [...vacx, { id, nome: newOne, datas: [value], ...(n ? { cada: { n, unit: "meses" } } : {}) }];
        did.push(`${newOne}: ${value === "sim" ? "tomada" : `tomada em ${brDate(value)}`}`);
      } else {
        const l = dosesOf(p, today);
        // o que falta vem antes; para desmarcar, só as tomadas
        const d = finds(l.filter((x) => (situation === "desmarcar" ? x.grupo === "feitas" : x.grupo !== "feitas")), a.vacina);
        if (!d) throw error(`Não achei ${row(a.vacina, 60) || "a vacina"} entre as ${situation === "desmarcar" ? "tomadas" : "que faltam"} de ${name}. Veja os nomes com cronologia_vacinas${!p.pet && !p.nasc ? "; falta a data de nascimento" : ""}.`);
        Object.assign(p, brand(p, d.id, value));
        did.push(`${d.nome}${d.dose && !repeats(d.id) ? ` (${d.dose})` : ""}: ${value === "" ? "desmarcada" : value === "nao" ? "não precisa" : value === "sim" ? "tomada, sem o dia" : `tomada em ${brDate(value)}`}`);
      }
    }
    if (!did.length) throw error("Diga a vacina ou o nascimento.");
    people[name] = p;
    this.setApp({ people });
    return `${name}: ${did.join("; ")}.`;
  }

  _linkedDocuments() {
    const d = this.store.data.app.documentos;
    if (!d || !d.on) throw error("Os Documentos que vencem estão desligados no CronologIA (ligue com cronologia_mudar_opcoes, documentos true).");
  }

  /** Os documentos de cada um e a validade; a foto só dizemos na tela. */
  async _documentos(a, ctx, now) {
    this._linkedDocuments();
    const app = this.store.data.app;
    const people = app.people || {};
    const today = ymdOf(now);
    const names = row(a.pessoa, 40) ? [this._fromHome(a.pessoa)] : this._pessoas(true);
    const journey = ofTrip(Object.fromEntries(names.map((n) => [n, people[n]])), this.voos ? this.voos.estado(now).voos : [], app.away && app.away.to, today);
    return json({
      pessoas: names.map((name) => ({
        nome: name,
        documentos: inOrder((people[name] || {}).docs).map((d) => ({ id: d.id, documento: docName(d), ...(d.vence ? { vence: d.vence } : {}), situacao: situacaoDoc(d, today).texto })),
      })),
      ...(journey.length ? { na_viagem: journey.map((x) => `${docName(x.d)} de ${x.quem} ${x.texto}`) } : {}),
    });
  }

  async _guardar_documento(a) {
    this._linkedDocuments();
    const name = this._fromHome(a.pessoa);
    const people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
    const p = people[name] || {};
    const docs = p.docs || [];
    const t = saidKind(a.documento);
    const was = a.novo === true ? null : findDoc(docs, t && t !== "outro" ? t : row(a.documento, 60));
    const writes = (l) => {
      people[name] = { ...p, docs: l };
      this.setApp({ people });
    };
    if (a.apagar === true) {
      if (!was) throw error(`Não achei ${row(a.documento, 60) || "o documento"} entre os de ${name}. Veja com cronologia_documentos.`);
      writes(docs.filter((d) => d.id !== was.id));
      return `${name}: ${docName(was)} apagado.`;
    }
    const due = a.vence === undefined ? was && was.vence : a.vence === "nao_vence" ? "" : row(a.vence);
    if (due !== "" && !validDay(due)) throw error("vence: a validade em AAAA-MM-DD, ou nao_vence.");
    // sem um tipo conhecido, é um «outro» com esse nome
    const kind = was ? was.t : t || "outro";
    if (!kindsOf(!!p.pet).includes(kind)) throw error(`Num pet: ${kindsOf(true).join(", ")}.`);
    if (!was && docs.length >= MAX_DOCS) throw error(`Até ${MAX_DOCS} documentos por pessoa.`);
    const called = row(a.nome, 60) || (was ? was.nome : !t ? row(a.documento, 60) : "");
    const [d] = cleanDocs([{ id: was ? was.id : newIdFor(), t: kind, ...(withName(kind) && called ? { nome: called } : {}), vence: due }]);
    if (!d) throw error("Num outro documento, diga o nome.");
    writes(was ? docs.map((x) => (x.id === was.id ? d : x)) : [...docs, d]);
    return `${name}: ${docName(d)}, ${d.vence ? `vence em ${brDate(d.vence)}` : "não vence"}.`;
  }

  _enabledCars() {
    const c = this.home.carros;
    if (!c.ligado()) throw error("O carro pelos quilômetros está desligado no CronologIA (ligue com cronologia_mudar_opcoes, carro_pelos_quilometros true).");
    return c;
  }

  _carSaid(name) {
    const { todos: allItems } = this._enabledCars();
    const spoken = row(name, 40);
    const c = spoken ? allItems.find((x) => x.id === spoken) || findCar(allItems, spoken) : allItems.length === 1 ? allItems[0] : null;
    if (!c) throw error(allItems.length ? `Qual carro? Os da casa: ${allItems.map((x) => x.nome).join(", ")}.` : "Nenhum carro cadastrado: anote os quilômetros com novo true e o nome dele.");
    return c;
  }

  /** O a_cada_km, o carro e o km_ultima_vez de uma manutenção: {km, carro, kmFeita}, ou {} sem eles. dia: o da última vez. */
  _kmRequest(a, was, day) {
    const km = "a_cada_km" in a ? Number(a.a_cada_km) : was.km || 0;
    if (!km) {
      if ("carro" in a || "km_ultima_vez" in a) throw error("carro e km_ultima_vez vão com o a_cada_km.");
      return {};
    }
    if (!Number.isInteger(km) || km < EVERY_KM_MIN || km > EVERY_KM_MAX) throw error(`a_cada_km: de ${EVERY_KM_MIN} a ${EVERY_KM_MAX}.`);
    const c = this._carSaid("carro" in a ? a.carro : was.carro);
    const kmDone = "km_ultima_vez" in a ? readKm(a.km_ultima_vez) : was.kmFeita ?? kmOnDay(c, day);
    if (kmDone === null) throw error(`Quantos quilômetros o ${c.nome} tinha na última vez? Mande km_ultima_vez.`);
    return { km, carro: c.nome, kmFeita: kmDone };
  }

  /** Os carros, as leituras e as manutenções de cada um (services/cars.js). */
  async _carros(a, ctx, now) {
    const { todos: allItems } = this._enabledCars();
    const l = row(a.carro, 40) ? [this._carSaid(a.carro)] : allItems;
    const ix = this.home.carros.publicItem((this.home.index && this.home.index.maint) || []);
    const today = ymd(now);
    return json({
      carros: l.map((c) => {
        const p = ix.find((x) => x.nome === c.nome);
        const now = kmOnDay(c, today);
        return {
          nome: c.nome,
          ...(p.km === null ? { quilometros: null } : { quilometros: p.km, lidos_em: p.em, hoje_cerca_de: now }),
          anda_por_mes: p.por_mes,
          ...(c.sensor ? { le_sozinho: true } : {}),
          manutencoes: p.manutencoes.map((m) => ({ nome: m.nome, proxima: m.data, a_cada: m.cada.replace("\u00a0", " "), ...(m.limite_km === null ? {} : { ate_km: m.limite_km, faltam_km: m.limite_km - now }), vence_pelos: m.por === "km" ? "quilômetros" : "dias" })),
        };
      }),
    });
  }

  async _anotar_quilometros(a, ctx, now) {
    const cars = this._enabledCars();
    const today = startOfDay(now);
    const at = ymd(a.dia ? parseDay(a.dia, today, "dia", { limite: today, desde: addDays(today, -3650) }) : today);
    const dm2 = (s) => s.split("-").reverse().join("/");
    try {
      if (a.novo === true) {
        if (!row(a.carro, 40)) throw new Error("Diga o nome do carro novo.");
        if (a.km == null) throw new Error("Diga os quilômetros do painel do carro novo.");
        withReading({ leituras: [] }, { em: ymd(today), km: a.km }, ymd(today));
        const c = await cars.salva({ nome: row(a.carro, 40), km: a.km }, +now);
        return `${c.nome}: carro novo, com ${kmText(a.km)}.`;
      }
      // O carro vendido (o Vendeu? do InventarIA) sai da lista com as leituras, e volta por 30 dias
      if (a.voltar_carro === true) {
        const gone = cars.gone(+now);
        const spoken = row(a.carro, 40);
        const l = [(s) => !spoken || s.id === spoken, (s) => foldText(s.nome) === foldText(spoken), (s) => findCar([s], spoken)].map((ok) => gone.filter(ok)).find((x) => x.length) || [];
        if (!l.length) throw new Error(`${spoken ? `Não achei ${spoken} entre os carros` : "Nenhum carro"} que ${spoken ? "saíram" : "saiu"} da lista nos últimos 30 dias. Cadastre de novo com novo true.`);
        if (l.length > 1) throw new Error(`Qual deles volta? ${l.map((s) => `${s.nome}, que saiu em ${dm2(ymd(new Date(s.saiu)))} (id ${s.id})`).join("; ")}. Mande o id em carro.`);
        return `${cars.volta(l[0].id, +now).nome}: de volta na lista, com as leituras.`;
      }
      if (a.tirar_carro === true) {
        if (!row(a.carro, 40)) throw new Error(`Diga qual carro sai${cars.todos.length ? `: ${cars.todos.map((x) => x.nome).join(", ")}` : ""}.`);
        const c = cars.apaga(this._carSaid(a.carro).id, +now);
        const dele = ((this.home.index && this.home.index.maint) || []).filter((m) => m.km && findCar([c], m.carro)).map((m) => m.summary);
        return `${c.nome}: fora da lista.${dele.length ? ` ${dele.length === 1 ? "A manutenção dele continua" : "As manutenções dele continuam"} na agenda, só pelo tempo: ${dele.join(", ")}.` : ""} Para desfazer: cronologia_anotar_quilometros, carro ${c.id}, voltar_carro true.`;
      }
      const c = this._carSaid(a.carro);
      if (a.apagar === true) return `${c.nome}: apagada a leitura de ${dm2(at)}, ${kmText((await cars.tira(c.id, at, +now)).km)}.`;
      const r = await cars.notesDown(c.id, { km: a.km, em: at }, +now);
      const m = r.mudaram.map((x) => `${x.nome} agora é em ${dm2(x.dia)}`).join("; ");
      return `${c.nome}: ${kmText(r.leitura.km)} em ${dm2(at)}.${m ? ` ${m}.` : ""}`;
    } catch (err) {
      throw error(err.message);
    }
  }

  _enabledMeasurements() {
    const m = this.home.medidas;
    if (!m.opcoes().on) throw error("Peso, pressão e febre está desligado no CronologIA (ligue com cronologia_mudar_opcoes, medidas true).");
    return m;
  }

  /** As medidas de cada um (services/measures.js). */
  async _medidas(a, ctx, now) {
    const m = this._enabledMeasurements();
    const days = a.dias === undefined ? 90 : a.dias;
    if (!Number.isInteger(days) || days < 1 || days > 3650) throw error("dias: de 1 a 3650.");
    if (a.tipo !== undefined && !TIPOS_MED[a.tipo]) throw error(`tipo: ${QUAIS_MED.join(", ")}.`);
    const names = row(a.pessoa, 40) ? [this._fromHome(a.pessoa)] : this._pessoas(true);
    const src = (name) => {
      const l = (a.tipo ? [a.tipo] : QUAIS_MED).flatMap((t) => ofPeriod(m.de(name), t, days, +now)).sort((x, y) => y.em.localeCompare(x.em));
      return { nome: name, medidas: l.slice(0, 60).map((x) => ({ id: x.id, tipo: x.t, medida: textoMedida(x), quando: quandoMediu(x.em, +now, true) })), ...(l.length > 60 ? { ha_mais: l.length - 60 } : {}) };
    };
    return json({ dias: days, pessoas: names.map(src) });
  }

  async _anotar_medida(a, ctx, now) {
    const m = this._enabledMeasurements();
    const name = this._fromHome(a.pessoa);
    try {
      if (a.apagar !== undefined) return `${name}: apagada a medida ${textoMedida(m.apaga(name, row(a.apagar, 20)))}.`;
      if (a.quando !== undefined && !/^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}$/.test(row(a.quando))) throw new Error("quando: AAAA-MM-DD HH:MM.");
      const x = m.notesDown(name, { t: a.tipo, v: a.valor, w: a.minima, em: a.quando === undefined ? "" : row(a.quando).replace(" ", "T") }, +now);
      return `${name}: ${TIPOS_MED[x.t].nome.toLowerCase()} ${textoMedida(x)}, ${quandoMediu(x.em, +now, true)}.`;
    } catch (err) {
      throw error(err.message);
    }
  }

  /** As opções do Dia da diarista, no mudar_opcoes. */
  _changeCleaner(a, p, changed) {
    const di = { on: false, palavra: WORD, fone: "", avisar: false, conta: false, valor: 0, ...(this.store.data.app.diarista || {}) };
    const was = changed.length;
    const yes = (field) => {
      if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
      return a[field];
    };
    if (a.dia_da_diarista !== undefined) di.on = yes("dia_da_diarista"), changed.push(di.on ? "o dia da diarista ligado" : "o dia da diarista desligado");
    if (a.diarista_nome !== undefined) changed.push(`na agenda, a diarista é «${(di.palavra = row(a.diarista_nome, 40) || WORD)}»`);
    if (a.diarista_whatsapp !== undefined) {
      di.fone = cleanPhone(a.diarista_whatsapp);
      if (!di.fone && row(a.diarista_whatsapp)) throw error("diarista_whatsapp: o telefone com o DDD.");
      changed.push(di.fone ? `WhatsApp da diarista: ${prettyPhone(di.fone)}` : "sem o WhatsApp da diarista");
    }
    if (a.diarista_avisar !== undefined) di.avisar = yes("diarista_avisar"), changed.push(di.avisar ? "aviso na véspera da diarista" : "sem o aviso na véspera da diarista");
    if (a.diarista_valor !== undefined) {
      if (!(Number.isFinite(a.diarista_valor) && a.diarista_valor >= 0 && a.diarista_valor <= 10000)) throw error("diarista_valor: de 0 a 10000.");
      if (a.diarista_valor && this.store.data.app.gerencia_on !== true && p.gerencia_on !== true) throw error("O pagamento precisa da integração com o GerencIA ligada (gerencia true).");
      Object.assign(di, { valor: a.diarista_valor, conta: a.diarista_valor > 0 });
      changed.push(di.conta ? `o pagamento da diarista entra em Contas a pagar: ${formatMoney(di.valor)}` : "o pagamento da diarista não vai para o GerencIA");
    }
    if (a.diarista_dia_da_guia !== undefined) {
      if (!(Number.isInteger(a.diarista_dia_da_guia) && a.diarista_dia_da_guia >= 0 && a.diarista_dia_da_guia <= DIA_MAX)) throw error(`diarista_dia_da_guia: de 1 a ${DIA_MAX}, ou 0.`);
      di.dia = a.diarista_dia_da_guia;
      changed.push(di.dia ? `a guia do eSocial vence no dia ${di.dia}` : "a guia do eSocial vence no dia da lei");
    }
    if (changed.length > was) p.diarista = cleanCleaner(di);
    if (a.diarista_guia_paga !== undefined) {
      const pays = yes("diarista_guia_paga");
      const { mes: month } = pays ? ((this.home.index || {}).diarista || {}).guia || {} : { mes: this.store.data.faxina.guia };
      if (!month) throw error(pays ? "Nenhuma guia do eSocial perto de vencer." : "Nenhuma guia do eSocial marcada como paga.");
      this.home.diarista.guidePaid(month, pays);
      changed.push(`guia do eSocial de ${month.slice(5)}/${month.slice(0, 4)} ${pays ? "paga" : "em aberto"}`);
    }
  }

  /** O cartão do Agora, com a mensagem e o link. */
  async _diarista() {
    const di = this.store.data.app.diarista;
    if (!di || !di.on) throw error("O Dia da diarista está desligado no CronologIA (ligue com cronologia_mudar_opcoes, dia_da_diarista true).");
    const { visita: v, guia: guide } = (this.home.index || {}).diarista || {};
    if (!v && !guide) return `Nenhum compromisso «${di.palavra}» hoje nem amanhã.`;
    return json({
      ...(v ? { compromisso: v.titulo, quando: v.quando, comecar_por: v.comodos.map((c) => ({ comodo: c.nome, atrasado: c.itens })), falta_comprar: v.falta, mensagem: v.texto, abrir_no_whatsapp: v.link } : {}),
      ...(guide ? { guia_do_esocial: { mes: guide.mes, vence: guide.vence } } : {}),
    });
  }

  /** As Mais puladas e as Esquecidas do fim de Mais › Rotinas (o mesmo cálculo, o services/forgotten.js). */
  async _rotinas_esquecidas(a, ctx, now) {
    const ix = this.index(now);
    const { puladas: skipped, esquecidas: forgotten } = leftOf(ix);
    if (!skipped.length && !forgotten.length) return `Nenhuma rotina esquecida, nem pulada em ${MIN_RATE}% ou mais das vezes nos últimos ${DIALOG} dias.`;
    return json({
      janela_dias: DIALOG,
      // Com a taxa, como na tela («pulada 18 de 20 vezes (90%)»)
      mais_puladas: skipped.map((x) => ({ ...this.forgottenItem(ix, x), puladas: x.puladas, vezes: x.vezes, taxa: `${x.taxa}%` })),
      esquecidas: forgotten.map((x) => ({ ...this.forgottenItem(ix, x), atraso: timesText(x), [`feitas_nos_ultimos_${DIALOG}_dias`]: `${x.feitas} de ${x.esperadas}` })),
    });
  }

  async _fazer_backup() {
    if (!this.backup) throw error("O backup não está disponível agora.");
    const out = await this.backup();
    const outside = out.fora || []; // O calendário que não respondeu fica de fora do backup, e a resposta diz qual
    return `Backup salvo em ${out.folder}/${out.name}.${outside.length ? ` Sem os compromissos de ${outside.join(", ")}, que ${outside.length === 1 ? "não respondeu" : "não responderam"}: tente de novo mais tarde.` : ""}`;
  }

  /** What the AI of this app reads in the file the person sent (the same reading of the screen). */
  async _ler_arquivo(a, ctx) {
    // All the photos and PDFs of the message (anexos), read together
    const { files, total } = correriaFiles(ctx.anexo, ctx.anexos);
    if (!total) throw error("Falta o arquivo: peça para a pessoa mandar a foto ou o PDF na conversa e tente de novo.");
    if (!files.length) throw error("O CronologIA lê foto (JPG, PNG ou WebP) ou PDF. Diga isso à pessoa.");
    if (!this.ler) throw error("A leitura por IA não está disponível no CronologIA.");
    let out;
    try {
      out = await this.ler({ text: typeof a.dica === "string" ? a.dica.slice(0, 500) : "", images: files });
    } catch (err) {
      throw error(`O CronologIA não conseguiu ler o arquivo: ${err.message} Diga isso à pessoa, sem inventar o que há nele.`);
    }
    const evs = (out && out.events) || [];
    if (!evs.length) return "A IA do CronologIA leu o arquivo e não achou nenhum compromisso com data nele. Diga isso à pessoa e pergunte o que ela quer fazer.";
    const REP = { daily: "todo dia", weekly: "toda semana", monthly: "todo mês", yearly: "todo ano" };
    const lines = evs.map((e) => {
      const when = `${e.date}${e.start ? ` ${e.start}` : ""}${e.end ? `–${e.end}` : ""}${e.end_date ? ` até ${e.end_date}` : ""}`;
      return `- ${e.title} · ${when}${e.location ? ` · ${e.location}` : ""}${e.repeat ? ` · repete ${REP[e.repeat] || e.repeat}` : ""}${e.notes ? ` · observações: ${e.notes.replace(/\s+/g, " ").slice(0, 200)}` : ""}`;
    });
    return `${inArchive(files.length)} (lido pela IA do CronologIA${out.provider ? `, ${out.provider}` : ""}) ${evs.length === 1 ? "há 1 compromisso" : `há ${evs.length} compromissos`}:\n${lines.join("\n")}\nNada foi criado. Mostre à pessoa e crie com cronologia_criar_compromisso os que ela quiser.`;
  }

  /** Runs a tool: {texto, grava}. A wrong argument throws ToolError (400); an unknown name, status 404. */
  /**
   * O Selecionar de Mais › Rotinas: muda (quem, pontos, comodos) ou apaga vários cadastros de uma vez, deste em diante, com as mesmas regras do
   * editar_compromisso e do apagar_compromisso. itens: [{id, campos}] para alterar (cada um com os seus campos: o Desfazer manda os de antes) ou
   * [id] para apagar. -> {feitos, falhas: [{nome, erro}], desfazer: [{id, campos}], apagados: [os ids nos Apagados]}
   */
  async lote(action, items, { nome: name = "", cliente: client = "CronologIA" } = {}, now = new Date()) {
    if (!["alterar", "apagar"].includes(action)) throw error("acao: alterar ou apagar.");
    if (!Array.isArray(items) || !items.length) throw error("Nada selecionado.");
    const ctx = { cliente: row(client, 20) || "CronologIA", nome: row(name, 40), apagados: [] };
    const cat = new Map((this.index(now).catalog || []).map((c) => [c.key, c]));
    const out = { feitos: 0, falhas: [], desfazer: [], apagados: ctx.apagados };
    for (const it of items.slice(0, 200)) {
      const id = action === "apagar" ? it : it && it.id;
      if (typeof id !== "string" || !id) {
        out.falhas.push({ nome: "?", erro: "Item inválido." });
        continue;
      }
      const row = cat.get(id);
      try {
        if (action === "apagar") await this._apagar_compromisso({ id, escopo: "este_e_proximos" }, ctx, now);
        else {
          const c = it.campos && typeof it.campos === "object" ? it.campos : {};
          const fields = {};
          for (const k of ["quem", "revezam", "pontos", "comodos"]) if (k in c) fields[k] = c[k];
          if (!Object.keys(fields).length) throw error("Nada para mudar.");
          const t = await this._editar_compromisso({ id, ...fields, escopo: "este_e_proximos" }, ctx, now);
          const newItem = / id: (\S+)$/.exec(t);
          if (row) {
            const before = {};
            if ("quem" in fields || "revezam" in fields) Object.assign(before, row.reveza ? { revezam: row.reveza } : { quem: row.who || "" });
            if ("pontos" in fields) before.pontos = row.points || 0;
            if ("comodos" in fields) before.comodos = namesOf(row.rooms, row.room);
            out.desfazer.push({ id: newItem ? newItem[1] : id, campos: before });
          }
        }
        out.feitos += 1;
      } catch (err) {
        out.falhas.push({ nome: row ? row.summary : id, erro: err.message });
      }
    }
    return out;
  }

  async callFn(name, arguments_, { pessoa: person, cliente: client, anexo: attachment = null, anexos: attachments = null } = {}, now = new Date()) {
    const f = BY_NAME_MAP.get(String(name || ""));
    if (!f) throw Object.assign(new Error(`Ferramenta desconhecida: ${name}.`), { status: 404 });
    const a = arguments_ && typeof arguments_ === "object" && !Array.isArray(arguments_) ? arguments_ : {};
    const fields = (x) => Object.keys((x || f).entrada.properties);
    const leftover = unknownArgument(a, fields(f), fields(this.listItems().find((x) => x.nome === f.nome)));
    if (leftover) throw error(leftover);
    const p = person && typeof person === "object" ? person : {};
    // who connected (approved in the panel): the person of Home Assistant by the id, else the name sent
    const known = typeof p.id === "string" && this.home.persons ? this.home.persons.get(p.id) : null;
    const ctx = { nome: row(known ? known.name : p.nome, 40), cliente: row(client, 20) || "CorrerIA", anexo: attachment, anexos: attachments };
    // the Extrato of the placar says who did it and where from ("pelo Claude")
    return asActor({ by: this.home.participant(ctx.nome) || ctx.nome, via: ctx.cliente }, async () => {
      try {
        const text = await this[f.nome === "pessoas" ? "_toolPeople" : `_${f.nome}`](a, ctx, now);
        return { texto: text, grava: f.grava };
      } catch (err) {
        // what the rules of the app (or the calendar) refuse is said to the AI as a wrong argument
        if (!err.status && RULE_ERRORS.has(err.code)) throw error(err.message);
        throw err;
      }
    });
  }

  // ---------------------------------------------------------------- calendars

  /** Every calendar of Home Assistant: name (as renamed here), what it allows, hidden or out. */
  calendarios() {
    const prefs = this.store.data.calendars || {};
    return [...this.calStates()]
      .filter(([, st]) => st)
      .map(([id, st]) => {
        const p = prefs[id] || {};
        const f = Number((st.attributes && st.attributes.supported_features) || 0);
        return { id, nome: p.name || (st.attributes && st.attributes.friendly_name) || id, cria: !!(f & F.CREATE), apaga: !!(f & F.DELETE), edita: !!(f & F.UPDATE), oculto: !!p.hidden, fora: st.state === "unavailable" };
      })
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
  }

  /** The calendar of Novo: the one chosen in Opções, else one that lets edit and delete later (the same rule as the screen). */
  padrao() {
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const pref = this.store.data.app.default_calendar;
    const vis = w.filter((c) => !c.oculto);
    return w.find((c) => c.id === pref) || vis.find((c) => c.edita && c.apaga) || vis.find((c) => c.apaga) || vis[0] || w[0] || null;
  }

  /** The calendar of a person (chosen in Mais › Avisos › Pessoas e pets, or the one with the name). */
  ofPerson(name) {
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const pc = personCalendar(name, this.store.data.app.people || {}, w.map((c) => ({ id: c.id, name: c.nome })));
    if (!pc) throw error(`${name} não tem calendário (escolha em Mais › Família › Pessoas e pets) ou mande calendario. Os que aceitam compromissos novos: ${w.map((c) => `${c.nome} (${c.id})`).join(", ") || "nenhum"}.`);
    return w.find((c) => c.id === pc.id);
  }

  /** A calendar for a model: one named like it (Remédios, Casa…), else the default one. */
  ofModel(kind) {
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const re = { remedio: /rem[eé]dio|medica|sa[uú]de/i, conta: /conta|finan|pagar|boleto/i, rotina: /casa|lar|rotina|tarefa/i, manutencao: /manuten|casa|lar/i }[kind];
    return w.find((c) => re.test(c.nome) && c.edita) || this.padrao();
  }

  /** A calendar by id or name; `cria`: it must take new events. */
  calendario(v, creates = false) {
    const all = this.calendarios().filter((c) => !c.fora);
    const n = foldText(v);
    const c = all.find((x) => x.id === String(v).trim()) || all.find((x) => foldText(x.nome) === n) || all.find((x) => n && foldText(x.nome).includes(n));
    const ok = all.filter((x) => x.cria);
    const names = (creates ? ok : all).map((x) => `${x.nome} (${x.id})`).join(", ") || "nenhum";
    if (!c) throw error(`Calendário não encontrado: ${v}. ${creates ? "Os que aceitam compromissos novos" : "Os calendários"}: ${names}.`);
    if (creates && !c.cria) throw error(`O calendário ${c.nome} não aceita compromissos novos. Os que aceitam: ${ok.map((x) => `${x.nome} (${x.id})`).join(", ") || "nenhum"}.`);
    return c;
  }

  /** The events of the calendars (the visible ones, or one) overlapping [de, ate], sorted. */
  async eventos(src, until, cal = null) {
    const seenItems = cal ? [cal] : this.calendarios().filter((c) => !c.oculto);
    const cals = cal ? seenItems : seenItems.filter((c) => !c.fora);
    const t0 = startOfDay(src).getTime();
    const t1 = addDays(until, 1).getTime();
    const start = isoWithOffset(new Date(t0));
    const end = isoWithOffset(new Date(t1));
    // O calendário fora do ar no Home Assistant também é dito: sem os eventos dele, a resposta parecia completa
    const failures = seenItems.filter((c) => !cals.includes(c)).map((c) => c.nome);
    const out = [];
    await Promise.all(
      cals.map(async (c) => {
        try {
          for (const e of await this.fetchEvents(c.id, start, end)) {
            const s = msOf(e.start);
            const f = msOf(e.end) || s;
            if (Number.isFinite(s) && s < t1 && Math.max(f, s + 1) > t0) out.push({ cal: c, e, s, f });
          }
        } catch {
          failures.push(c.nome);
        }
      }),
    );
    out.sort((a, b) => a.s - b.s || String(a.e.summary).localeCompare(String(b.e.summary), "pt-BR"));
    return { lista: out, falhas: failures.sort() };
  }

  /** One event as the AI reads it. */
  /** De quem é cada calendário (a pessoa dele, como no De quem do Adicionar): {calendar.x → nome}. */
  donos(now = new Date()) {
    const prefs = this.store.data.app.people || {};
    const w = this.calendarios().filter((c) => c.cria && !c.fora).map((c) => ({ id: c.id, name: c.nome }));
    const m = new Map();
    for (const p of this.index(now).people || []) {
      if (p.pet) continue;
      const pc = personCalendar(p.name, prefs, w);
      if (pc && !m.has(pc.id)) m.set(pc.id, p.name);
    }
    return m;
  }

  evento({ cal, e, s, f }, withCalendar = true, owners = null) {
    const k = parseKind(e.description);
    const out = { id: occurrenceKey(cal.id, e), titulo: e.summary || "(sem título)", data: ymd(new Date(s)) };
    // De quem é (a pessoa do calendário); sem pessoa, da casa
    if (owners) out.de = owners.get(cal.id) || "casa";
    if (isDay(e.start)) {
      out.dia_todo = true;
      const last = ymd(addDays(new Date(f), -1));
      if (last > out.data) out.ate = last;
    } else {
      out.inicio = hm(new Date(s));
      out.fim = hm(new Date(f));
      if (ymd(new Date(f - 1)) > out.data) out.termina = ymd(new Date(f - 1));
    }
    if (withCalendar) out.calendario = cal.nome;
    if (e.location) out.local = row(e.location, 200);
    if (k) {
      out.modelo = model(k);
      Object.assign(out, this._whoDoes(k.reveza ? this.home.quemFaz(cal.id, e, k) : k.who, k.reveza));
      if (k.dose) out.dose = k.dose;
      if (k.alto) out.tocar_no_silencioso = true;
      if (k.value != null) out.valor = k.value;
      if (k.points) out.pontos = k.points;
      if (k.kind === "manutencao") out.a_cada = eachLabel(k).replace("\u00a0", " ");
      if (k.after) out.volta = `${everyLabel(k.after)} depois de feita`;
      Object.assign(out, this._como({ cal: cal.id, uid: e.uid }));
      if (k.notes) out.notas = row(k.notes, 300);
    } else {
      if (e.description) out.notas = row(e.description, 300);
      const a = this.home.agenda && e.uid ? this.home.agenda.ofEvent(cal.id, e) : null;
      if (a) out.avisa = beforeText(a.min);
      const leaves = this.home.sair && e.uid && this.home.sair.isEnabled() ? this.home.sair.ofEvent(cal.id, e) : null;
      if (leaves) out.avisa_hora_de_sair = `para chegar ${arriveText(leaves.min)}`;
      const duration = this.home.tempo && this.home.tempo.opcoes().mostrar ? timeText(this.home.tempo.ofEvent(e)) : ""; // o aviso de chuva também lê a previsão, e a tela não a mostra
      if (duration) out.tempo = duration;
    }
    if (e.rrule) out.repete = repeatText(e.rrule);
    return out;
  }

  /** "Dentista · 13/11/2026 (sexta) 15:00–16:00 · Pessoal · toda semana". */
  eventRow(cal, ev) {
    const s = new Date(msOf(ev.start));
    const f = new Date(msOf(ev.end));
    const when = isDay(ev.start)
      ? `${dm(ev.start)} (${WEEKDAY[s.getDay()]})${f - s > DAY ? ` a ${dm(ymd(addDays(f, -1)))}` : ""}, dia todo`
      : `${dm(ymd(s))} (${WEEKDAY[s.getDay()]}) ${hm(s)}–${hm(f)}`;
    const k = parseKind(ev.description);
    const extra = k ? [k.dose, k.value != null ? money(k.value) : "", k.reveza ? `${k.reveza.join(", ")} se revezam` : k.who, k.kind === "manutencao" ? `a cada ${everyLabel(k.every)}` : "", k.points ? plural(k.points, "ponto", "pontos") : ""].filter(Boolean).join(", ") : "";
    const kind = k ? `${KINDS[k.kind].label.toLowerCase()}${extra ? ` (${extra})` : ""}` : "";
    return [ev.summary, when, cal.nome, kind, repeatText(ev.rrule)].filter(Boolean).join(" · ");
  }

  /**
   * The event of an id, read again from Home Assistant: {cal, raw}. O id é o de quando ele foi criado, e o dia, a hora ou o calendário podem ter
   * mudado depois (o Tirar de um e-mail do CorrerIA dizia que o compromisso já não estava lá).
   */
  async findEvent(id) {
    const p = partsId(this.home.trocas.chave(String(id || "").trim()));
    if (!p) throw error(`Id inválido: ${id || "(vazio)"}. Use o id de cronologia_agenda ou de cronologia_resumo.`);
    if (p.cal === "gerencia") throw error("Essa é uma conta do GerencIA: mude pelo GerencIA.");
    const cal = this.calendarios().find((c) => c.id === p.cal);
    if (!cal) throw error(`Calendário não encontrado: ${p.cal}. Busque o compromisso de novo com cronologia_agenda.`);
    const t = whenMs(p.quando);
    if (!Number.isFinite(t)) throw error(`Id inválido: ${id}. Use o id de cronologia_agenda.`);
    const d0 = startOfDay(new Date(t));
    const evs = await this.fetchEvents(cal.id, isoWithOffset(addDays(d0, -1)), isoWithOffset(addDays(d0, 2)));
    const same = (e) => (e.uid || e.summary) === p.uid;
    let raw = evs.find((e) => same(e) && (e.recurrence_id || e.start) === p.quando) || evs.find((e) => same(e) && msOf(e.start) === t);
    if (!raw) {
      // o mesmo uid noutro dia, quando é um só e não se repete: de uma série não dá para saber qual das vezes é
      const dele = (await this.fetchEvents(cal.id, isoWithOffset(addDays(d0, -60)), isoWithOffset(addDays(d0, 400)))).filter((e) => e.uid && e.uid === p.uid);
      if (dele.length === 1 && !dele[0].recurrence_id && !dele[0].rrule) raw = dele[0];
    }
    if (!raw) throw error(`Compromisso não encontrado: ${id}. Busque de novo com cronologia_agenda.`);
    return { cal, raw };
  }

  /** Os ids dos eventos com o mesmo título (ou o uid) e o mesmo começo; null quando o calendário não responde. */
  async iguais(cal, ev, uid = "") {
    try {
      const s = msOf(ev.start);
      const d0 = startOfDay(new Date(s));
      const evs = await this.fetchEvents(cal.id, isoWithOffset(d0), isoWithOffset(addDays(d0, 2)));
      return evs.filter((x) => (uid ? x.uid === uid : x.summary === ev.summary) && msOf(x.start) === s).map((x) => occurrenceKey(cal.id, x));
    } catch {
      return null;
    }
  }

  /**
   * The id of an event just created (Home Assistant doesn't say it): read that day again. uid: the one it has, when known. antes: os iguais de antes
   * de criar (o que outra pessoa já tinha com o mesmo título e hora); o novo é o que não estava. null quando não deu para ler antes: só vale se há
   * um só.
   */
  async createdId(cal, ev, uid = "", before = []) {
    const now = (await this.iguais(cal, ev, uid)) || [];
    if (!before) return now.length === 1 ? now[0] : null;
    return now.find((k) => !before.includes(k)) || null;
  }

  /** A model occurrence followed by the app (dose, routine, bill, maintenance) by its id. */
  instance(id) {
    const o = this.home.findOccurrence(id);
    if (o) return o;
    const p = partsId(id);
    if (!p) return null;
    const t = whenMs(p.quando);
    for (const x of this.home.occurrences()) if (x.cal === p.cal && (x.raw.uid || x.raw.summary) === p.uid && (x.raw.recurrence_id === p.quando || x.start === t)) return x;
    return null;
  }

  index(now) {
    this.home.rebuild();
    return this.home.index || { meds: [], routines: [], bills: [], maint: [], catalog: [], people: [], checks: {}, esquecidas: { puladas: [], esquecidas: [] } };
  }

  /**
   * Uma rotina das Mais puladas ou das Esquecidas (services/forgotten.js), com o id da próxima vez dela (o de Mais › Rotinas, para mudar_dia e
   * editar_compromisso) e quando foi feita pela última vez.
   */
  forgottenItem(ix, x) {
    const c = ix.catalog.find((r) => r.kind === "rotina" && r.cal === x.cal && foldText(r.summary) === foldText(x.nome));
    const r = { ...(c ? { id: c.key } : {}), nome: x.nome };
    if (x.quem) r.quem = x.quem;
    r.frequencia = x.freq;
    r.ultima_vez = doneText(x);
    if (x.feita) r.feita_em = x.feita;
    return r;
  }

  placarOn() {
    const st = scoreSettings(this.store.data.app);
    return st.enabled && st.participants.length > 0 ? st : null;
  }

  // ---------------------------------------------------------------- reading

  async _resumo(a, ctx, now) {
    const ix = this.index(now);
    const today = startOfDay(now);
    const st = this.placarOn();
    const out = { agora: `${ymd(now)} ${hm(now)} (${WEEKDAY[now.getDay()]})`, ...dangerSummary(ix.tempo, now.getTime()) };
    const away = cleanAway(this.store.data.app.away);
    if (away && away.to >= ymd(today)) out.ferias = { de: away.from, ate: away.to, agora: ymd(today) >= away.from, regra: "rotinas, tarefas e manutenção pausadas; remédios continuam" };
    const { lista: evs, falhas: failures } = await this.eventos(today, addDays(today, 1));
    const comp = evs.filter((x) => !parseKind(x.e.description));
    const owners = this.donos(now);
    const onDay = (d) => comp.filter((x) => x.s < addDays(d, 1).getTime() && Math.max(x.f, x.s + 1) > d.getTime()).map((x) => this.evento(x, true, owners));
    out.compromissos = { hoje: onDay(today), amanha: onDay(addDays(today, 1)) };
    if (ix.contagens && ix.contagens.length) out.contagens = ix.contagens.map((c) => ({ id: c.chave, nome: c.nome, data: c.data, falta: missingText(c.data, ymd(now)) }));
    if (failures.length) out.calendarios_sem_resposta = failures;
    out.remedios_hoje = ix.meds.map((m) => {
      const r = { id: m.key, nome: m.summary, hora: m.time || "dia todo" };
      if (m.dose) r.dose = m.dose;
      if (m.who) r.quem = m.who;
      r.situacao = m.state === "tomado" ? "tomado" : m.state === "pulado" ? "pulado" : m.state === "atrasado" ? `atrasado (${m.late_min} min)` : m.state === "agora" ? "na hora" : "mais tarde";
      if (m.taken && m.taken.by) r.marcado_por = m.taken.by;
      const mi = this._medInfoFrom(m.summary, m.who);
      if (mi) {
        r.tem_info_medica = true;
        if (mi.confere === false && mi.aviso_dose) r.aviso_dose = mi.aviso_dose;
      }
      const home = this.atHome(ix, m.summary, m.who);
      if (home) r.em_casa = home;
      return Object.assign(r, this._como(m));
    });
    out.rotinas_hoje = ix.routines.map((x) => {
      const r = { id: x.key, nome: x.summary, quando: x.time || (periodInfo(x.period) ? periodInfo(x.period).when : "dia todo") };
      Object.assign(r, this._whoDoes(x.who, x.reveza));
      if (st && x.points) r.pontos = x.points;
      if (x.after) r.volta = `${everyLabel(x.after)} depois de feita`;
      r.situacao = x.done ? (x.done.skipped ? "pulada" : x.done.part ? `feita em parte hoje (${Math.round(((x.part && x.part.done) || x.done.part.frac) * 100)}%), o resto amanhã` : "feita") : x.yesterday ? "de ontem, não feita" : x.late > 0 ? `atrasada ${plural(x.late, "dia", "dias")}` : "a fazer";
      // Feito em parte: what is left to do (and its points)
      if (!x.done && x.part) r.falta = `${Math.round((1 - x.part.done) * 100)}%${st && x.points ? ` (+${Math.max(0, x.points - x.part.points)})` : ""}`;
      if (x.done && x.done.by && !x.done.skipped) r.feita_por = x.done.by;
      return Object.assign(r, this._como(x));
    });
    const accounts = ix.bills.map((b) => ({ id: b.key, nome: b.summary, valor: b.value, vence: b.due, situacao: b.paid ? "paga" : b.overdue ? "atrasada" : "a pagar", origem: "calendário" }));
    const g = this.gerenciaOn() && this.gerencia && this.gerencia.state && this.gerencia.state.ligado ? this.gerencia.state : null;
    if (g) {
      const lim = ymd(addDays(today, 9));
      for (const c of g.contas || []) {
        if (c.pago || !(String(c.vencimento) <= lim)) continue;
        const pay = (this.store.data.app.pagar_em || {})[c.id]; // o dia em que a pessoa disse que vai pagar
        accounts.push({ id: `gerencia|${c.id}`, nome: c.descricao, valor: c.valor, vence: c.vencimento, situacao: String(c.vencimento) < ymd(today) ? "atrasada" : "a pagar", origem: "GerencIA", ...(pay >= ymd(today) ? { vai_pagar_em: pay } : {}) });
      }
      accounts.sort((x, y) => String(x.vence).localeCompare(String(y.vence)));
    }
    out.contas = accounts;
    // A rotina mais esquecida (as outras em rotinas_esquecidas)
    const { esquecidas: forgotten } = leftOf(ix);
    if (forgotten.length) out.rotina_mais_esquecida = { ...this.forgottenItem(ix, forgotten[0]), atraso: timesText(forgotten[0]), outras_esquecidas: forgotten.length - 1 };
    out.manutencao = ix.maint.map((m) => {
      const r = { id: m.key, nome: m.summary, proxima: m.due, situacao: ix.away ? "pausada nas férias" : maintStatus(m), a_cada: eachLabel(m).replace("\u00a0", " ") };
      if (m.falta != null) Object.assign(r, { carro: m.carro, faltam_km: m.falta, vence_pelos: m.por === "km" ? "quilômetros" : "dias" });
      if (m.who) r.quem = m.who;
      if (m.history && m.history[0]) r.ultima_vez = m.history[0];
      if (st && m.points) r.pontos = m.points;
      return Object.assign(r, this._como(m));
    });
    if (st) {
      const s = this.home.scoreIndex(now.getTime());
      out.placar = { periodo: s.current.label, ate: ymd(addDays(fromIsoDay(s.current.end), -1)), pontos: Object.fromEntries(s.rows.map((r) => [r.name, r.points])), lider: s.leader || (s.rows.some((r) => r.points) ? "empate" : "ninguém pontuou") };
      const prize = s.current.reward || Object.entries(s.current.prizes || {}).map(([n, t]) => `${n}: ${t}`).join(" · ");
      if (prize) out.placar.premio = prize;
    }
    const p = this.padrao();
    out.calendario_padrao = p ? `${p.nome} (${p.id})` : null;
    return json(out);
  }

  async _agenda(a, ctx, now) {
    const today = startOfDay(now);
    const src = a.de ? parseDay(a.de, today, "de") : today;
    const until = a.ate ? parseDay(a.ate, today, "ate", { desde: src }) : addDays(src, 7);
    if (until < src) throw error("O fim do período (ate) vem antes do começo (de).");
    if ((until - src) / DAY > MAX_DAYS) throw error(`Período grande demais (até ${MAX_DAYS} dias).`);
    const cal = a.calendario ? this.calendario(a.calendario) : null;
    const limit = Math.max(1, Math.min(MAX_LIST, Math.round(Number(a.limite) || 200)));
    const search = foldText(a.busca);
    const { lista: itemList, falhas: failures } = await this.eventos(src, until, cal);
    // Como no Calendário, sem a cópia antiga de uma rotina que já está na próxima data
    const backups = new Set((this.home.index || {}).copias || []);
    const evs = itemList.filter((x) => !backups.has(occurrenceKey(x.cal.id, x.e)));
    const findings = search ? evs.filter((x) => [x.e.summary, x.e.location, x.e.description].some((t) => foldText(t).includes(search))) : evs;
    const owners = this.donos(now);
    const out = { periodo: { de: ymd(src), ate: ymd(until) }, encontrados: findings.length, mostrando: Math.min(limit, findings.length), eventos: findings.slice(0, limit).map((x) => this.evento(x, true, owners)) };
    if (failures.length) out.calendarios_sem_resposta = failures;
    return json(out);
  }

  /** Os feriados nacionais, os próximos ou os de um período (até 400 dias). */
  /** Os indicadores e, com graficos, as séries dos gráficos (montados pelo servidor, do histórico e do índice). */
  async _indicadores(a, ctx, now) {
    if (!this.indicadores) throw error("Os indicadores não estão disponíveis agora.");
    // O ano da casa do CorrerIA
    if (a.ano !== undefined && a.ano !== null) {
      const year = Number(a.ano);
      if (!(Number.isInteger(year) && year >= 2000 && year <= 2100)) throw error("ano: use 4 números, como 2026.");
      return json(await this.indicadores({ ano: year }));
    }
    // Os compromissos de hoje até daqui a 7 dias (os eventos sem modelo dos calendários à vista, o que ainda não acabou), lidos na hora como na
    // agenda
    const today = startOfDay(now);
    const { lista: itemList, falhas: failures } = await this.eventos(today, addDays(today, 7));
    const appointments = itemList
      .filter((x) => !parseKind(x.e.description) && Math.max(x.f, x.s + 1) > now.getTime())
      .map((x) => ({ titulo: row(x.e.summary, 40), dia: ymd(new Date(x.s)), hora: isDay(x.e.start) ? "" : hm(new Date(x.s)) }));
    return json(await this.indicadores({ graficos: a.graficos === true || a.graficos === "true", compromissos: appointments, semResposta: failures }));
  }

  /** Os anexos (os nomes e quantos; o conteúdo nunca sai por aqui). */
  async _anexos(a, ctx, now) {
    const items = Object.values(this.arquivos ? this.arquivos.ler().itens : {}).filter((it) => it.tipo !== "documento"); // A foto de um documento não aparece aqui
    if (!items.length) return "Nenhum anexo no CronologIA.";
    const ix = this.index(now);
    const cad = new Map((ix.catalog || []).map((c) => [`${c.cal}|${c.uid || c.summary}`, c]));
    const nameOf = (it) => (cad.get(it.chave) ? cad.get(it.chave).summary : it.titulo || "(fora da agenda)");
    const base = (it) => ({ item: nameOf(it), tipo: KINDS[it.tipo].label, ...(cad.get(it.chave) ? { id: cad.get(it.chave).key } : {}) });
    const q = row(a.item, 300);
    if (!q) return json(items.map((it) => ({ ...base(it), anexos: it.arquivos.length })));
    const n = foldText(q);
    const findings = items.filter((it) => q === it.chave || q.startsWith(`${it.chave}|`) || (n && foldText(nameOf(it)).includes(n)));
    if (!findings.length) return `Nenhum item com anexos parecido com «${q}».`;
    const fmtKind = (m) => (m === "application/pdf" ? "PDF" : m.split("/")[1].replace("jpeg", "jpg").toUpperCase());
    return json(
      findings.map((it) => ({
        ...base(it),
        anexos: it.arquivos.map((f) => ({ nome: f.nome, ...(f.rotulo ? { rotulo: LABELS[it.tipo][f.rotulo] } : {}), formato: fmtKind(f.mime), tamanho_kb: Math.max(1, Math.round(f.tamanho / 1024)), em: ymd(new Date(f.em)) })),
      })),
    );
  }

  async _feriados(a, ctx, now) {
    if (this.store.data.app.feriados === false) throw error("Os feriados estão desligados no CronologIA (ligue com cronologia_mudar_opcoes, feriados true).");
    const today = startOfDay(now);
    let itemList;
    if (a.de || a.ate) {
      const src = a.de ? parseDay(a.de, today, "de") : today;
      const until = a.ate ? parseDay(a.ate, today, "ate", { desde: src }) : addDays(src, 365);
      if (until < src) throw error("ate antes de de.");
      if ((until - src) / DAY > MAX_DAYS) throw error(`Período grande demais: até ${MAX_DAYS} dias.`);
      itemList = feriadosEntre(ymd(src), ymd(until));
    } else itemList = proximosFeriados(today, Math.max(1, Math.min(50, Math.round(Number(a.quantos) || 5))));
    if (!itemList.length) return "Nenhum feriado nacional nesse período.";
    return itemList.map((f) => `${f.data} (${WEEKDAY[fromIsoDay(f.data).getDay()]}): ${f.nome}`).join("\n");
  }

  async _cadastros(a, ctx, now) {
    const ix = this.index(now);
    const p = this.padrao();
    const st = this.placarOn();
    const calName = new Map(this.calendarios().map((c) => [c.id, c.nome]));
    const calendarList = this.calendarios().map((c) => {
      const r = { id: c.id, nome: c.nome, pode: c.cria ? ["criar", ...(c.edita || c.apaga ? ["editar"] : []), ...(c.apaga ? ["apagar"] : [])].join(", ") : "só ler" };
      if (p && p.id === c.id) r.padrao = true;
      if (c.oculto) r.oculto = true;
      if (c.fora) r.fora_do_ar = true;
      return r;
    });
    // Only what is of one room (the routines and the maintenances have rooms; the rest has none)
    const room = foldText(String(a.comodo || "")).trim();
    const ofRoom = (c) => !room || (c.rooms || []).some((r) => foldText(r).trim() === room);
    const registeredItems = (ix.catalog || []).filter(ofRoom).slice(0, 300).map((c) => {
      const r = { id: c.key, tipo: KINDS[c.kind].label, nome: c.summary, quando: c.time || (periodInfo(c.period) ? periodInfo(c.period).when : "dia todo") };
      r.repete = c.kind === "manutencao" ? `a cada ${eachLabel(c).replace("\u00a0", " ")}` : c.after ? `volta ${everyLabel(c.after)} depois de feita` : c.rrule ? repeatText(c.rrule) : "uma vez";
      r.proxima = c.next;
      if (c.late) r.atrasada = true;
      Object.assign(r, this._whoDoes(c.who, c.reveza));
      if (c.dose) r.dose = c.dose;
      if (c.alto) r.tocar_no_silencioso = true;
      if (c.kind === "remedio") {
        const mi = this._medInfoFrom(c.summary, c.who);
        if (mi) {
          r.info_medica = mi.resumo;
          if (mi.confere === false && mi.aviso_dose) r.aviso_dose = mi.aviso_dose;
        }
        const home = this.atHome(ix, c.summary, c.who);
        if (home) r.em_casa = home;
      }
      if (c.value != null) r.valor = c.value;
      if (st && c.points) r.pontos = c.points;
      if (c.rooms && c.rooms.length) r.comodos = c.rooms;
      if (c.equips && c.equips.length) r.equipamentos = c.equips;
      if (c.carro) r.carro = c.carro; // A manutenção pelos quilômetros
      Object.assign(r, this._como(c));
      r.calendario = calName.get(c.cal) || c.cal;
      return r;
    });
    // Each person with their calendar (where an appointment of theirs goes)
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const calOf = (n) => {
      const pc = personCalendar(n, this.store.data.app.people || {}, w.map((c) => ({ id: c.id, name: c.nome })));
      const c = pc && w.find((x) => x.id === pc.id);
      return c ? ` (calendário ${c.nome})` : "";
    };
    const out = { calendarios: calendarList, cadastrados: registeredItems, pessoas: (ix.people || []).map((x) => (x.pet ? `${x.name} (pet)` : `${x.name}${calOf(x.name)}`)) };
    out.placar = st ? { participantes: st.participants, demeritos: (this.store.data.app.demerits || []).map((d) => ({ nome: d.title, pontos: d.points })) } : "desligado";
    return json(out);
  }

  async _placar(a, ctx, now) {
    const st = this.placarOn();
    if (!st) return "O placar está desligado no CronologIA (Mais › Configurações › Placar).";
    const s = this.home.scoreIndex(now.getTime());
    const limit = Math.max(1, Math.min(100, Math.round(Number(a.limite) || 30)));
    const last = (end) => ymd(addDays(fromIsoDay(end), -1));
    const when = (iso) => {
      const d = new Date(iso);
      return `${dm(ymd(d))} ${hm(d)}`;
    };
    const integer = (v, name, min, max, defaultValue) => {
      if (v == null || v === "") return defaultValue;
      const n = Number(v);
      if (!Number.isInteger(n) || n < min || n > max) throw error(`${name}: um número inteiro de ${min} a ${max}.`);
      return n;
    };
    const before = integer(a.antes, "antes", 0, 104, 0);
    const nPrevious = integer(a.anteriores, "anteriores", 1, 104, 5);
    const hist = this.store.data.score.history || [];
    const rowDo = (l) => {
      const r = { quando: when(l.at), tipo: l.type, pessoa: l.who, pontos: l.points, o_que: l.title || "" };
      if (l.from) r.de = l.from;
      if (l.by) r.por = l.by;
      if (l.via) r.via = l.via;
      // O id da linha que ainda vale no placar (para cronologia_mudar_extrato)
      if (l.key && this.store.pointsByKey(l.key)) r.id = l.key;
      return r;
    };
    const prize = (p) => p.reward || Object.entries(p.prizes || {}).map(([n, t]) => `${n}: ${t}`).join(" · ") || null;
    // Um período que já fechou, com o extrato dele
    if (before > 0) {
      const h = hist[before - 1];
      if (!h) throw error(hist.length ? `Há ${plural(hist.length, "período anterior", "períodos anteriores")}: antes vai de 1 a ${hist.length}.` : "Ainda não há período anterior: o placar começou neste.");
      const ms = (d) => new Date(`${d}T00:00:00`).getTime();
      const pointList = h.totals || {};
      const r = { periodo: { de: h.start, ate: last(h.end), antes: before }, pontos: pointList, vencedor: h.winner || (Object.values(pointList).some((p) => p) ? "empate" : "ninguém pontuou") };
      if (h.reward) r.premio = h.reward;
      if (h.winner) r.entregue = !!h.delivered;
      r.extrato = this.home.scoreLog(0, limit, h.start, h.end).map(rowDo);
      r.extrato_total = this.store.logCount(ms(h.start), ms(h.end));
      return json(r);
    }
    const bankStatement = this.home.scoreLog(0, limit, s.current.start, s.current.end).map(rowDo);
    const out = {
      periodo: { nome: s.current.label, de: s.current.start, ate: last(s.current.end) },
      pontos: Object.fromEntries(s.rows.map((r) => [r.name, r.points])),
      lider: s.leader || (s.rows.some((r) => r.points) ? "empate" : "ninguém pontuou"),
    };
    if (prize(s.current)) out.premio = prize(s.current);
    if (prize(s.next)) out.premio_do_proximo = prize(s.next);
    out.extrato = bankStatement;
    out.extrato_total = s.log_count;
    if (s.mesada_agora && s.mesada_agora.length) out.mesada = s.mesada_agora.map((m) => ({ pessoa: m.nome, ate_agora: m.valor, ...(m.saldo === undefined ? {} : { no_cofrinho: m.saldo }), ...(m.quer ? { quer_comprar: m.quer, custa: m.custa, falta: m.falta } : {}) }));
    out.anteriores = hist.slice(0, nPrevious).map((h, i) => ({ antes: i + 1, de: h.start, ate: last(h.end), vencedor: h.winner || "empate", pontos: h.totals, ...(h.mesada ? { mesada: h.mesada } : {}), ...(h.reward ? { premio: h.reward } : {}), ...(h.winner ? { entregue: !!h.delivered } : {}) }));
    if (hist.length > nPrevious) out.anteriores_total = hist.length;
    out.demeritos = (this.store.data.app.demerits || []).map((d) => ({ nome: d.title, pontos: d.points }));
    return json(out);
  }

  // ---------------------------------------------------------------- writing

  async _criar_compromisso(asked, ctx, now) {
    const kind = asked.tipo == null || asked.tipo === "" ? "compromisso" : String(asked.tipo);
    if (!KIND_LIST.includes(kind)) throw error(`tipo inválido: ${asked.tipo}. Use: ${KIND_LIST.join(", ")}.`);
    const a = withoutDetailsOff(asked, kind, this.enabled(), error);
    const title = row(a.titulo, 200);
    if (!title) throw error("Falta o titulo.");
    // fields of other models: a wrong call says so instead of losing them
    const so = { dose: ["remedio"], quem: ["compromisso", "remedio", "rotina", "manutencao"], pontos: ["rotina", "manutencao"], periodo: ["rotina"], volta_dias: ["rotina"], pular_feriados: ["rotina"], tocar_no_silencioso: ["remedio"], como_se_faz: ["remedio", "rotina", "manutencao"], avisar_antes: ["compromisso"], chegar: ["compromisso"], valor: ["conta"], ultima_vez: ["manutencao"], a_cada_km: ["manutencao"], carro: ["manutencao"], km_ultima_vez: ["manutencao"] };
    for (const [field, kinds] of Object.entries(so)) if (a[field] != null && a[field] !== "" && !kinds.includes(kind)) throw error(`${field} só vale para tipo ${kinds.join(" ou ")}.`);
    const today = startOfDay(now);
    const inMonth = inRequestedMonth(a.no_mes);
    const day = fromIsoDay(atMonthEnd(ymd(parseDay(a.data, today, "data", { desde: addDays(today, -60) })), inMonth, ymd(today)));
    const start = a.inicio ? parseTime(a.inicio, "inicio") : null;
    const end = a.fim ? parseTime(a.fim, "fim") : null;
    if (end && !start) throw error("fim sem inicio: mande o inicio também (ou nenhum dos dois, para o dia todo).");
    if (a.data_fim && start) throw error("data_fim é só para o dia todo; com horário, use fim (passando da meia-noite, termina no dia seguinte).");
    // The appointment of a person goes to the calendar of the person
    const cal = a.calendario ? this.calendario(a.calendario, true) : kind === "compromisso" ? (row(a.quem) ? this.ofPerson(row(a.quem, 40)) : this.padrao()) : this.ofModel(kind);
    if (!cal) throw error("Nenhum calendário do Home Assistant aceita compromissos novos.");
    let k = null;
    if (a.revezam != null && kind !== "rotina") throw error("revezam só vale para rotina.");
    if (kind !== "compromisso") {
      k = { kind: kind, notes: text(a.notas) };
      const who = row(a.quem, 40);
      const pointList = Math.max(0, Math.min(1000, Math.round(Number(a.pontos) || 0)));
      if (kind === "remedio") {
        if (!start) throw error("Remédio precisa do horário (inicio). Em mais de um horário, chame uma vez para cada um.");
        Object.assign(k, { dose: row(a.dose, 80), who, alert: true, ...(a.tocar_no_silencioso === true ? { alto: true } : {}) });
      } else if (kind === "rotina") {
        Object.assign(k, { who, points: pointList, period: "", rooms: [], equips: [] });
        if (a.periodo) {
          if (start) throw error("periodo é para a rotina sem horário (sem inicio).");
          if (!periodInfo(a.periodo)) throw error(`periodo inválido: ${a.periodo}. Use: ${PERIODS.map((p) => p.id).join(", ")}.`);
          k.period = a.periodo;
        }
        if (a.volta_dias != null && a.volta_dias !== "") {
          const n = Math.round(Number(a.volta_dias));
          if (!(n >= 1 && n <= 365)) throw error("volta_dias: de 1 a 365.");
          Object.assign(k, { after: { n, unit: "dias" }, history: [] });
        }
        if (a.pular_feriados === true) k.skipHolidays = true;
        const order = a.revezam == null ? [] : this._revezam(a.revezam);
        if (order.length) {
          if (who) throw error("Mande quem ou revezam, um dos dois.");
          if (a.repete === "nao" && !k.after) throw error("Só reveza a rotina que se repete.");
          k.reveza = order;
        }
      } else if (kind === "conta") {
        if (start) throw error("Conta fica no dia todo do vencimento (sem inicio).");
        k.value = typeof a.valor === "number" ? Math.round(a.valor * 100) / 100 : parseMoney(a.valor);
        if (!(k.value > 0)) throw error("Conta precisa do valor (em reais).");
      } else {
        if (start || a.data_fim) throw error("Manutenção fica no dia todo (sem inicio nem data_fim).");
        const every = a.a_cada ? this.eachMaintenance(a.a_cada) : { n: 6, unit: "meses" };
        const last = a.ultima_vez ? parseDay(a.ultima_vez, today, "ultima_vez", { limite: today }) : today;
        if (last > today) throw error("ultima_vez não pode ser depois de hoje.");
        Object.assign(k, { who, every, warn: 7, history: a.data && !a.ultima_vez ? [] : [ymd(last)], points: pointList, rooms: [], equips: [] });
        Object.assign(k, this._kmRequest(a, {}, ymd(last)));
      }
    }
    // the repetition: the defaults of the screen's forms
    const moves = kind === "manutencao" || !!(k && k.after);
    const defaultValue = moves ? "nao" : kind === "remedio" || kind === "rotina" ? "diario" : kind === "conta" ? "mensal" : "nao";
    const repeats = a.repete == null || a.repete === "" ? (inMonth ? "mensal" : defaultValue) : String(a.repete);
    if (!(repeats in REPEATS)) throw error(`repete inválido: ${a.repete}. Use: ${Object.keys(REPEATS).join(", ")}.`);
    if (moves && repeats !== "nao") throw error(kind === "manutencao" ? "Manutenção se repete pelo a_cada (sem repete)." : "Rotina com volta_dias não usa repete.");
    if (moves && kind === "rotina" && a.a_cada) throw error("Rotina com volta_dias não usa a_cada.");
    if (kind === "conta" && !["nao", "mensal", "anual"].includes(repeats)) throw error("Conta: repete nao, mensal ou anual (ou a_cada).");
    // A regra da agenda: a do a_cada ou a do repete (o repete de início não conta contra o a_cada)
    const each = moves ? null : this.eachRequest(a) || ruleEach(REPEATS[repeats]);
    if (a.repete_ate && !each) throw error("repete_ate sem repete.");
    if (inMonth && !(each && each.unit === "meses")) throw error(MONTHLY_ONLY);

    const ev = { summary: title };
    const description = k ? buildDescription(k) : text(a.notas, 8000);
    if (description) ev.description = description;
    if (row(a.local)) ev.location = row(a.local, 500);
    let allDay = !start;
    let first = day;
    if (kind === "manutencao") {
      // the next one: the date asked or the last time plus the interval (as Nova manutenção does)
      first = a.data ? day : addEvery(fromIsoDay(k.history[0]), k.every);
      if (k.km) first = fromIsoDay(this.home.carros.proxima(k, ymd(first), +now));
      ev.start = ymd(first);
      ev.end = ymd(addDays(first, 1));
      allDay = true;
    } else if (allDay) {
      const last = a.data_fim ? parseDay(a.data_fim, today, "data_fim", { desde: day }) : day;
      if (last < day) throw error("data_fim vem antes da data.");
      ev.start = ymd(day);
      ev.end = ymd(addDays(last, 1));
    } else {
      let s = at(day, start);
      // a dose or chore starting today at a time already gone starts at the next one (no late dose this morning)
      if ((kind === "remedio" || kind === "rotina") && each && s < now && ymd(day) === ymd(today)) {
        s = at(fromIsoDay(atMonthEnd(ymd(nextTurn(s, each)), inMonth)), start);
        first = startOfDay(s);
      }
      let e = end ? at(startOfDay(s), end) : new Date(s.getTime() + (kind === "remedio" ? 15 : kind === "rotina" ? 30 : 60) * 60000);
      if (e <= s) e = new Date(e.getFullYear(), e.getMonth(), e.getDate() + 1, e.getHours(), e.getMinutes()); // ends after midnight
      ev.start = isoWithOffset(s);
      ev.end = isoWithOffset(e);
    }
    if (each) {
      let r = withMonthEnd(rruleOf(each), inMonth);
      if (a.repete_ate) {
        const end = parseDay(a.repete_ate, today, "repete_ate", { desde: startOfDay(first) });
        if (end < first) throw error("repete_ate vem antes do começo.");
        r += allDay ? `;UNTIL=${ymd(end).replace(/-/g, "")}` : `;UNTIL=${utcStamp(new Date(end.getFullYear(), end.getMonth(), end.getDate(), 23, 59, 59))}`;
      }
      ev.rrule = onRightDay(r, ymd(day)); // a data pedida: a dose do dia 31 pode começar no último do mês seguinte
    }
    const notify = this._notifyBefore(a, cal, allDay);
    const leave = this._chegar(a, ev.location, allDay);
    const sheet = await this._requestedSheet(a);
    const before = await this.iguais(cal, ev);
    await this.createEvent(cal.id, ev, { ...(notify == null ? {} : { avisar: notify }), ...(leave == null ? {} : { sair: leave }), ...(sheet ? { folha: sheet } : {}) });
    const id = await this.createdId(cal, ev, "", before);
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} criou ${title} em ${cal.id}`);
    return `Criado: ${this.eventRow(cal, ev)}.${sheet ? ` Como se faz: ${sheet.titulo}.` : ""} ${id ? `id: ${id}` : "O id aparece em cronologia_agenda."}`;
  }

  /** O avisar_antes pedido, em minutos; null tira; undefined: não veio. */
  _notifyBefore(a, cal, allDay) {
    if (a.avisar_antes == null || a.avisar_antes === "") return undefined;
    const min = requestedBefore(a.avisar_antes);
    if (min === undefined) throw error(`avisar_antes inválido: ${a.avisar_antes}. Exemplos: 10 minutos, 1 hora, 2 dias, no dia, nao.`);
    if (min == null) return null;
    if (jaAvisa(this.store.data.calendars, cal.id) === true) throw error(`O calendário ${cal.nome} já avisa no celular por outro aplicativo: mande sem avisar_antes (muda em cronologia_mudar_calendario).`);
    if (allDay ? min % 1440 : !min) throw error(allDay ? "Num compromisso de dia todo, avisar_antes é em dias, ou no dia." : "avisar_antes no dia só vale num compromisso de dia todo.");
    return min;
  }

  /** O chegar pedido, em minutos antes do começo; null tira; undefined: não veio. */
  _chegar(a, location, allDay) {
    if (a.chegar == null || a.chegar === "") return undefined;
    const min = arriveOrder(a.chegar);
    if (min === undefined) throw error(`chegar inválido: ${a.chegar}. Exemplos: na hora, 10 minutos antes, 2 horas antes, nao.`);
    if (min == null) return null;
    if (!canLeave({ location, allDay })) throw error("chegar só vale num compromisso com horário e com o local de verdade (não pela internet).");
    if (!this.home.sair.tem()) throw error(DO_NOT_LEAVE);
    if (this.store.data.app.sair_on !== true) throw error("A Hora de sair está desligada: ligue com cronologia_mudar_opcoes, hora_de_sair.");
    return min;
  }

  /** O a_cada de uma manutenção ("6 meses") em {n, unit}. */
  eachMaintenance(v) {
    const every = askedInterval(v);
    if (!every) throw error(`a_cada inválido: ${v}. Exemplos: 15 dias, 2 semanas, 6 meses, 1 ano.`);
    return every;
  }

  /** O a_cada pedido ("2 semanas") em {n, unit}; sem ele, null. Com o repete junto, os dois têm de dizer o mesmo (semanal com 2 semanas). */
  eachRequest(a) {
    if (a.a_cada == null || a.a_cada === "") return null;
    const e = eachValid(askedInterval(a.a_cada));
    if (!e) throw error(`a_cada inválido: ${a.a_cada}. Exemplos: 10 dias, 2 semanas, 3 meses, 1 ano (${MAXIMUMS}).`);
    const r = a.repete ? ruleEach(REPEATS[a.repete]) : null;
    if (a.repete && (!r || r.unit !== e.unit)) throw error("Mande a_cada ou repete, não os dois.");
    return e;
  }

  async _editar_compromisso(asked, ctx, now) {
    const fields = ["titulo", "data", "inicio", "fim", "dia_todo", "local", "notas", "quem", "revezam", "dose", "pontos", "comodos", "pular_feriados", "tocar_no_silencioso", "avisar_antes", "chegar", "valor", "repete", "no_mes", "a_cada", "repete_ate", ...(this.home.carros.ligado() ? ["a_cada_km", "carro", "km_ultima_vez"] : []), ...(this.home.como.ligado() || asked.como_se_faz != null ? ["como_se_faz"] : [])];
    if (!fields.some((c) => c in asked)) throw error(`Diga o que muda: ${fields.join(", ")}.`);
    const scope = asked.escopo || "este";
    if (!["este", "este_e_proximos"].includes(scope)) throw error("escopo: este ou este_e_proximos.");
    const { cal, raw } = await this.findEvent(asked.id);
    if (!raw.uid) throw error("Esse compromisso não muda por aqui: o calendário não dá um identificador para ele.");
    if (!(cal.edita || (cal.cria && cal.apaga))) throw error(`O calendário ${cal.nome} não deixa mudar compromissos.`);
    const k = parseKind(raw.description);
    const kind = k ? k.kind : "compromisso";
    const a = withoutDetailsOff(asked, kind, this.enabled(), error, fields);
    const so = { quem: ["remedio", "rotina", "manutencao"], dose: ["remedio"], pontos: ["rotina", "manutencao"], comodos: ["rotina", "manutencao"], como_se_faz: ["remedio", "rotina", "manutencao"], valor: ["conta"], revezam: ["rotina"] };
    for (const [field, kinds] of Object.entries(so)) if (field in a && !kinds.includes(kind)) throw error(`${field} só vale em ${kinds.map((t) => KINDS[t].label.toLowerCase()).join(" ou ")}${k ? `; este é ${KINDS[kind].label.toLowerCase()}` : ""}.`);
    // Estas duas não têm regra na agenda: a manutenção se repete pelo a_cada (o A cada da janela), e a rotina que volta depois de feita, pelo
    // volta_dias (com uma regra junto, ela aparecia duas vezes)
    const maintenance = kind === "manutencao";
    if (maintenance && ("repete" in a || "repete_ate" in a || "no_mes" in a)) throw error("Manutenção se repete pelo a_cada (sem repete).");
    if (k && k.after) for (const field of ["repete", "no_mes", "a_cada", "repete_ate"]) if (field in a) throw error(`Rotina com volta_dias não usa ${field}.`);
    const sheet = await this._requestedSheet(a);
    const how = sheet === undefined ? "" : sheet ? ` Como se faz: ${sheet.titulo}.` : " Sem o Como se faz.";
    if (sheet !== undefined && fields.every((c) => c === "como_se_faz" || !(c in a))) {
      // Só a folha, que é da rotina inteira: a agenda fica como está
      this.home.como.guarda(cal.id, raw.uid, sheet);
      this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} mudou o Como se faz de ${raw.summary} em ${cal.id}`);
      return `Alterado: ${this.eventRow(cal, raw)}.${how} id: ${occurrenceKey(cal.id, raw)}`;
    }
    const today = startOfDay(now);
    const wasAllDay = isDay(raw.start);
    const s0 = new Date(msOf(raw.start));
    const e0 = new Date(msOf(raw.end));
    // Numa série no fim do mês (a de agora ou a pedida), a data nova vai para o dia certo do mês dela; num dia só, não
    const inMonth = inRequestedMonth(a.no_mes);
    const ofSeries = "repete_ate" in a || scope === "este_e_proximos" || !raw.recurrence_id;
    const atEnd = inMonth || (a.repete === undefined && !a.a_cada && ofSeries ? monthEnd(raw.rrule) : "");
    const day = fromIsoDay(atMonthEnd(ymd("data" in a ? parseDay(a.data, today, "data", { desde: addDays(today, -60) }) : s0), atEnd));
    if (a.dia_todo === true && (a.inicio || a.fim)) throw error("dia_todo com inicio ou fim: escolha um.");
    const allDay = a.dia_todo === true || (!a.inicio && wasAllDay);
    if (allDay && a.dia_todo === false) throw error("Para tirar do dia todo, mande o inicio.");
    if (allDay && a.fim) throw error("Para pôr horário num compromisso de dia todo, mande o inicio.");
    const ev = { summary: "titulo" in a ? row(a.titulo, 200) || raw.summary : raw.summary };
    if (allDay) {
      const len = wasAllDay ? Math.max(1, Math.round((startOfDay(e0) - startOfDay(s0)) / DAY)) : 1;
      ev.start = ymd(day);
      ev.end = ymd(addDays(day, len));
    } else {
      const s = at(day, a.inicio ? parseTime(a.inicio, "inicio") : hm(s0));
      let e;
      if (a.fim) e = at(day, parseTime(a.fim, "fim"));
      else if (!wasAllDay) e = new Date(s.getTime() + (e0 - s0)); // the same length
      else e = new Date(s.getTime() + (kind === "remedio" ? 15 : kind === "rotina" ? 30 : 60) * 60000);
      if (e <= s) e = new Date(e.getFullYear(), e.getMonth(), e.getDate() + 1, e.getHours(), e.getMinutes());
      ev.start = isoWithOffset(s);
      ev.end = isoWithOffset(e);
    }
    let description;
    if (k) {
      const nk = { ...k };
      if ("notas" in a) nk.notes = text(a.notas);
      if ("quem" in a) [nk.who, nk.reveza] = [row(a.quem, 40), null];
      if ("revezam" in a) {
        const order = this._revezam(a.revezam);
        if (order.length && row(a.quem)) throw error("Mande quem ou revezam, um dos dois.");
        if (order.length && !raw.rrule && !nk.after) throw error("Só reveza a rotina que se repete.");
        nk.reveza = order;
        if (order.length) nk.who = "";
      }
      if ("dose" in a) nk.dose = row(a.dose, 80);
      if ("pontos" in a) nk.points = Math.max(0, Math.min(1000, Math.round(Number(a.pontos) || 0)));
      if ("pular_feriados" in a) {
        if (nk.kind !== "rotina") throw error("pular_feriados só vale para rotina.");
        nk.skipHolidays = a.pular_feriados === true;
      }
      if ("tocar_no_silencioso" in a) {
        if (nk.kind !== "remedio") throw error("tocar_no_silencioso só vale para remédio.");
        nk.alto = a.tocar_no_silencioso === true;
      }
      // Os cômodos (o Selecionar de Mais › Rotinas e a IA), pelo nome; uma lista ou "A; B"
      if ("comodos" in a) {
        const itemList = (Array.isArray(a.comodos) ? a.comodos : String(a.comodos || "").split(";")).map((s) => row(String(s || "").replace(/;/g, ","), 60)).filter(Boolean);
        const ones = itemList.filter((s, i) => itemList.findIndex((x) => foldText(x) === foldText(s)) === i).slice(0, 40);
        nk.rooms = ones;
        nk.room = ones[0] || "";
      }
      if ("valor" in a) {
        nk.value = typeof a.valor === "number" ? Math.round(a.valor * 100) / 100 : parseMoney(a.valor);
        if (!(nk.value > 0)) throw error(`valor inválido: ${a.valor}.`);
      }
      if (maintenance && a.a_cada) nk.every = this.eachMaintenance(a.a_cada);
      if (["a_cada_km", "carro", "km_ultima_vez"].some((c) => c in a)) {
        if (!maintenance) throw error("a_cada_km, carro e km_ultima_vez só valem para manutenção.");
        const was = [nk.km, nk.carro, nk.kmFeita].join("|");
        if (a.a_cada_km === 0) Object.assign(nk, { km: 0, carro: "", kmFeita: null });
        else Object.assign(nk, this._kmRequest(a, nk, (nk.history || [])[0] || ymd(today)));
        // sem uma data pedida, a próxima vai para o dia da conta nova
        if (!("data" in a) && was !== [nk.km, nk.carro, nk.kmFeita].join("|")) {
          const day = fromIsoDay(this.home.carros.proxima(nk, nk.history && nk.history[0] ? ymd(addEvery(fromIsoDay(nk.history[0]), nk.every)) : ev.start.slice(0, 10), +now));
          Object.assign(ev, allDay ? { start: ymd(day), end: ymd(addDays(day, 1)) } : {});
        }
      }
      description = buildDescription(nk);
    } else description = "notas" in a ? text(a.notas, 8000) : raw.description || "";
    if (description) ev.description = description;
    const loc = "local" in a ? row(a.local, 500) : raw.location || "";
    if (loc) ev.location = loc;
    const before = this.eventRow(cal, raw);
    for (const field of ["avisar_antes", "chegar"]) if (k && field in a) throw error(`${field} só vale num compromisso; este é ${KINDS[kind].label.toLowerCase()}.`);
    const notify = this._notifyBefore(a, cal, allDay);
    const leave = this._chegar(a, ev.location, allDay);
    const notices = { ...(notify === undefined ? {} : { avisar: notify }), ...(leave === undefined ? {} : { sair: leave }), ...(sheet === undefined ? {} : { folha: sheet }) };
    // A repetição nova, deste dia em diante (nao: a série acaba neste dia)
    let ruleDef = null;
    // A conta do dia 31, aberta em 28 de fevereiro, continua do dia 31; em outra data, é do dia dela
    const dayChanged = ymd(day) !== ymd(s0);
    const right = (r) => onRightDay(r, ymd(day), dayChanged ? 0 : endDay(raw.rrule));
    const each = maintenance ? null : this.eachRequest(a);
    if ("repete" in a || "repete_ate" in a || each || inMonth) {
      // Só com o repete_ate, a regra de agora inteira (os dias da semana e o «a cada 2»), sem o fim dela
      const now = String(raw.rrule || "").replace(/^RRULE:/, "").split(";").filter((x) => x && !/^(UNTIL|COUNT)=/.test(x)).join(";");
      const freq = now.split(";").find((x) => x.startsWith("FREQ=")) || "";
      const r = a.repete !== undefined ? a.repete : each ? Object.keys(REPEATS).find((k) => REPEATS[k] && ruleEach(REPEATS[k]).unit === each.unit) : inMonth && inMonth !== "dia" && freq !== REPEATS.mensal ? "mensal" : freq ? "igual" : null;
      if (r === null) throw error("Diga a repetição: repete.");
      if (r !== "igual" && !(r in REPEATS)) throw error(`repete: ${Object.keys(REPEATS).join(", ")}.`);
      const end = r === "nao" ? (raw.rrule ? day : null) : a.repete_ate ? parseDay(a.repete_ate, today, "repete_ate", { desde: startOfDay(day) }) : null;
      if (r === "nao" && !raw.rrule) throw error("Esse compromisso não se repete.");
      if (end && end < day) throw error("repete_ate vem antes deste dia.");
      let base = r === "nao" ? freq : each ? rruleOf(each) : r === "igual" ? now : REPEATS[r];
      if (!base) throw error("Diga a repetição: repete.");
      if (inMonth && (r === "nao" || (ruleEach(base) || {}).unit !== "meses")) throw error(MONTHLY_ONLY);
      if (inMonth) base = withMonthEnd(base, inMonth);
      ruleDef = right(base + (!end ? "" : allDay ? `;UNTIL=${ymd(end).replace(/-/g, "")}` : `;UNTIL=${utcStamp(new Date(end.getFullYear(), end.getMonth(), end.getDate(), 23, 59, 59))}`));
    }
    // one day of a series (as the screen asks Só este / Este e os próximos)
    const repeats = !!raw.recurrence_id;
    let note = "";
    let newIdFor = null;
    if (cal.edita) {
      const opts = { ...notices };
      if (repeats) {
        opts.recurrence_id = raw.recurrence_id;
        if (scope === "este_e_proximos") {
          opts.recurrence_range = "THISANDFUTURE";
          ev.rrule = right(raw.rrule);
          note = " (este e os próximos)";
        } else note = " (só este dia)";
      } else if (raw.rrule) ev.rrule = dayChanged ? right(raw.rrule) : raw.rrule; // a série toda: no mesmo dia, as vezes que já foram ficam
      if (ruleDef !== null) {
        ev.rrule = ruleDef;
        if (repeats) {
          opts.recurrence_id = raw.recurrence_id;
          opts.recurrence_range = "THISANDFUTURE";
          note = " (este e os próximos)";
        }
      }
      // «este e os próximos» pode virar uma série nova: outra que já havia com o mesmo título e hora não é ela
      const existed = opts.recurrence_range ? await this.iguais(cal, ev) : [];
      await this.updateEvent(cal.id, raw.uid, ev, opts);
      // Read again (a calendar may give "este e os próximos" another uid): the Desfazer of the Selecionar uses it
      newIdFor = (await this.createdId(cal, ev, raw.uid)) || (await this.createdId(cal, ev, "", existed)) || (repeats ? occurrenceKey(cal.id, raw) : occurrenceKey(cal.id, { uid: raw.uid, start: ev.start }));
    } else {
      // a calendar that can't change events (the Google one in Home Assistant): a new one and the old one out, like
      // the screen does (data/swap-event.js); a repeating one is the whole series, starting on the day that was edited
      if (raw.rrule || ruleDef !== null) {
        ev.rrule = ruleDef !== null ? ruleDef : right(raw.rrule);
        note = " (a série recomeça neste dia)";
      }
      const newItem = await this.updateEvent(cal.id, raw.uid, ev, { antes: raw, ...notices });
      newIdFor = await this.createdId(cal, ev, newItem && newItem.uid);
    }
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} mudou ${raw.summary} em ${cal.id}`);
    return `Alterado${note}: ${this.eventRow(cal, ev)}. Antes: ${before}.${how}${newIdFor ? ` id: ${newIdFor}` : ""}`;
  }

  async _ferias(a, ctx, now) {
    const current = cleanAway(this.store.data.app.away);
    if (a.cancelar === true) {
      if (!current) throw error("Não há férias marcadas.");
      this.setApp({ away: null });
      return `Férias canceladas (eram de ${dm(current.from)} a ${dm(current.to)}): as rotinas, as tarefas e a manutenção voltam.`;
    }
    if (!a.de || !a.ate) throw error("Diga de e ate (as datas das férias), ou cancelar.");
    const today = startOfDay(now);
    const src = parseDay(a.de, today, "de");
    const v = cleanAway({ from: ymd(src), to: ymd(parseDay(a.ate, today, "ate", { desde: src })) });
    if (!v) throw error("As datas das férias não valem: ate vem depois de de, em até um ano.");
    if (v.to < ymd(today)) throw error("Essas férias já passaram.");
    this.setApp({ away: v });
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} marcou as férias de ${v.from} a ${v.to}`);
    return `Férias de ${dm(v.from)} a ${dm(v.to)}: as rotinas, as tarefas e a manutenção pausam; os remédios continuam.${current ? ` Antes: de ${dm(current.from)} a ${dm(current.to)}.` : ""}`;
  }

  async _apagar_compromisso(a, ctx) {
    const scope = a.escopo || "este";
    if (!["este", "este_e_proximos", "todos"].includes(scope)) throw error("escopo: este, este_e_proximos ou todos.");
    const { cal, raw } = await this.findEvent(a.id);
    if (!raw.uid) throw error("Esse compromisso não sai por aqui: o calendário não dá um identificador para ele.");
    if (!cal.apaga) throw error(`O calendário ${cal.nome} não deixa apagar compromissos.`);
    const repeats = !!raw.recurrence_id;
    const opts = {};
    if (repeats && scope !== "todos") {
      opts.recurrence_id = raw.recurrence_id;
      if (scope === "este_e_proximos") opts.recurrence_range = "THISANDFUTURE";
    }
    const { apagado: deleted = "" } = (await this.deleteEvent(cal.id, raw.uid, { ...opts, antes: raw })) || {};
    if (ctx.apagados && deleted) ctx.apagados.push(deleted); // O Desfazer do Selecionar
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} apagou ${raw.summary} de ${cal.id}`);
    const note = !repeats ? "" : scope === "todos" ? " (a série toda)" : scope === "este_e_proximos" ? " (este e os próximos)" : " (só este dia)";
    const orphans = Object.entries(this.home.preparos ? this.home.preparos.indice().feitos || {} : {}).find(([k, x]) => x.sumiu && `${k}|`.startsWith(`${cal.id}|${raw.uid}|`));
    const leftover = orphans ? orphans[1].tarefas.filter((t) => !t.feita && !t.saiu).length : 0;
    return `Apagado${note}: ${this.eventRow(cal, raw)}.${deleted ? ` Para desfazer: cronologia_trazer_de_volta, id ${deleted}.` : ""}${leftover ? ` ${leftover === 1 ? "1 tarefa dos preparativos continua" : `${leftover} tarefas dos preparativos continuam`} no ResolvIA: pergunte se saem também (cronologia_apagar_preparativos, id ${orphans[0]}).` : ""}`;
  }

  /** Dados › Apagados. */
  async _apagados() {
    const LEFT = { vez: "só este dia", proximos: "este e os próximos" };
    const itemList = this.apagados();
    if (!itemList.length) return "Nada apagado nos últimos 30 dias.";
    return json({
      apagados: itemList.map((x) => ({
        id: x.id,
        evento: this.eventRow({ nome: x.calendario }, x),
        tipo: x.tipo === "evento" ? "compromisso" : x.tipo,
        ...(x.rrule || x.escopo ? { saiu: LEFT[x.escopo] || "a série toda" } : {}),
        apagado_em: `${ymd(new Date(x.em))} ${hm(new Date(x.em))}`,
        ...(x.sem ? { sem_calendario: "O calendário não existe mais: diga outro em calendario." } : {}),
      })),
    });
  }

  async _trazer_de_volta(a, ctx) {
    const x = this.apagados().find((i) => i.id === row(a.id, 40));
    if (!x) throw error("Não está nos Apagados: já voltou, ou passou dos 30 dias. Veja cronologia_apagados.");
    if (x.sem && !row(a.calendario)) throw error(`O calendário ${x.calendario} não existe mais. Diga outro em calendario: ${this.calendarios().filter((c) => c.cria && !c.fora).map((c) => c.nome).join(", ")}.`);
    const cal = row(a.calendario) ? this.calendario(a.calendario, true) : null;
    const r = await this.trazerDeVolta([x.id], cal ? cal.id : "");
    if (r.falhas.length) throw error(r.falhas[0].erro);
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} trouxe ${x.summary} de volta em ${cal ? cal.id : x.cal}`);
    const days = (reason) => r.faltou.filter((f) => f.motivo === reason).flatMap((f) => f.quais).join(", ");
    const [isEqual, extra] = [days("dia_igual"), days("dia_a_mais")];
    return `${r.haviam ? "Já estava lá" : "De volta"}: ${this.eventRow({ nome: r.calendario }, x)}.${isEqual ? ` Ficou como nos outros dias: ${isEqual}.` : ""}${extra ? ` Ficou a mais, e pode ser apagado: ${extra}.` : ""}`;
  }

  /** As cópias que ficaram no Google (data/old-copies.js). */
  async _copias_antigas(a, ctx) {
    const itemList = this.copias();
    if (!itemList.length) return "Nenhuma cópia antiga de rotina no calendário.";
    if (a.tirar !== true) return json({ copias: itemList.map((x) => ({ rotina: x.summary, dia: x.dia, calendario: this.calendario(x.cal).nome })) });
    const r = await this.tirarCopias(itemList.map((x) => x.key));
    if (!r.sairam && r.erro) throw error(r.erro);
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} tirou ${r.sairam} cópias antigas`);
    return `${plural(r.sairam, "cópia saiu", "cópias saíram")} do calendário${r.faltam ? ` e ${plural(r.faltam, "falta", "faltam")}. ${r.erro}` : "."}`;
  }

  /** "+10 pontos para Ana" when the action gave points (a key of the placar). */
  pointsOfPerson(key) {
    const e = key && this.store.pointsByKey(key);
    if (!e) return "";
    // Feito por Todos, cada um com os pontos (as outras entradas: key|+N)
    const otherItems = this.store.data.score.entries.filter((x) => x.key.startsWith(`${key}|+`)).map((x) => x.who);
    return `; ${e.points > 0 ? "+" : ""}${plural(e.points, "ponto", "pontos")} para ${otherItems.length ? `cada um: ${[e.who, ...otherItems].join(", ")}` : e.who}`;
  }

  /** A conta do GerencIA com este id (gerencia|…). */
  gerenciaAccount(id) {
    if (!this.gerenciaOn()) throw error("As contas do GerencIA estão desligadas no CronologIA (Mais › Configurações › Integrações).");
    const cid = id.slice(9);
    const c = ((this.gerencia.state && this.gerencia.state.contas) || []).find((x) => x.id === cid);
    if (!c) throw error(`Conta do GerencIA não encontrada: ${cid}. Veja as contas em cronologia_resumo.`);
    return c;
  }

  /** Lembrar alguém: quem recebe, pelo nome (o inteiro ou o primeiro); quem pediu vai no aviso. */
  async _lembrar_alguem(a, ctx) {
    const o = this.instance(row(a.id, 600));
    if (!o || !["rotina", "manutencao"].includes(o.k.kind)) throw error(`Não achei essa rotina ou manutenção: ${row(a.id, 600)}. Os ids estão em cronologia_resumo.`);
    const name = foldText(row(a.pessoa, 40));
    const allItems = [...this.home.persons.values()];
    const to = allItems.find((p) => foldText(p.name) === name) || allItems.find((p) => name && foldText(p.name).split(" ")[0] === name);
    if (!to) throw error(`Não achei essa pessoa no Home Assistant: ${row(a.pessoa, 40) || "(sem nome)"}. Há: ${allItems.map((p) => p.name).join(", ")}.`);
    try {
      const r = await this.lembrar(o.key, to.id, ctx.nome);
      return `Lembrete enviado para o celular de ${r.para}: ${r.nome}.`;
    } catch (e) {
      throw e.code ? error(e.message) : e;
    }
  }

  async _marcar_feito(a, ctx, now) {
    const id = row(a.id, 600);
    if (!id) throw error("Falta o id.");
    const done = a.feito !== false;
    const by = ctx.nome || ctx.cliente;
    const who = row(a.quem, 40) || ctx.nome;
    const withDate = a.data != null && a.data !== "";
    if (withDate && !id.startsWith("gerencia|")) throw error("data: só numa conta do GerencIA.");
    if (id.startsWith("gerencia|")) {
      const c = this.gerenciaAccount(id);
      if (withDate && !done) throw error("Para desfazer, use feito false sem data.");
      const day = withDate ? ymd(parseDay(a.data, startOfDay(now))) : "";
      await this.gerencia.act(done ? "pagar" : "desfazer", done ? payWith(this.gerencia.state, { id: c.id, data: day }, now) : { id: c.id });
      return `${done ? "Paga no GerencIA" : "Voltou para a pagar no GerencIA"}: ${c.descricao} · ${money(c.valor)} · vence ${dm(c.vencimento)}${day ? ` · paga em ${dm(day)}` : ""}.`;
    }
    const o = this.instance(id);
    const c = o ? this.home.marcaDe(o) : this.store.data.checks[id];
    if (!o) {
      const p = partsId(id);
      if (!done && p && this.home.undo.has(`${p.cal}|${p.uid}`)) {
        await this.home.maintUndo(p.cal, p.uid);
        return "Desfeito: a manutenção voltou para a data de antes.";
      }
      // a routine that already moved to its next date (done today): Desfazer brings it back
      if (c && c.moved) {
        if (done) return `Já estava ${c.skipped ? "pulada" : "feita"}: ${c.moved.summary || ""}.`;
        await this.home.check(id, false, by, c.kind);
        return `Desfeito: ${c.moved.summary || "a rotina"} volta para ${dm(String(c.moved.start).slice(0, 10))}.`;
      }
      throw error(`Não achei: ${id}. Os ids de remédios, rotinas, contas e manutenção estão em cronologia_resumo.`);
    }
    const kind = o.k.kind;
    const name = o.raw.summary || "";
    const doneTxt = { remedio: "tomado", conta: "paga", rotina: "feita", manutencao: "feita" }[kind];
    // who did it gets the points: someone out of the placar is a mistake worth saying
    const st = this.placarOn();
    if (done && row(a.quem) && st && (kind === "rotina" || kind === "manutencao") && o.k.points > 0 && !this.home.whoWins(who).length) throw error(`${a.quem} não está no placar. No placar: ${st.participants.join(", ")} (ou todos).`);
    if (kind === "manutencao" && !o.raw.rrule) {
      if (done) {
        if (a.km != null && (!o.k.km || !this.home.carros.ligado())) throw error(`${name} não conta os quilômetros: marque sem o km.`);
        const r = await this.home.maintDone(o.cal, o.raw.uid, by, who, 0, a.km ?? null).catch((err) => {
          throw a.km != null ? error(err.message) : err;
        });
        return `Feita: ${name} (manutenção); a próxima ficou para ${dm(r.next)}${this.pointsOfPerson(r.key)}.`;
      }
      if (this.home.undo.has(`${o.cal}|${o.raw.uid}`)) {
        await this.home.maintUndo(o.cal, o.raw.uid);
        return `Desfeito: ${name} voltou para a data de antes.`;
      }
      throw error(`${name} não foi feita agora há pouco: só dá para desfazer até 30 minutos depois. Para mudar a data, use cronologia_editar_compromisso.`);
    }
    // Feito em parte: 25, 50 or 75% of a routine; the rest goes to the next day
    if (a.parte != null) {
      if (![25, 50, 75].includes(a.parte)) throw error("parte: 25, 50 ou 75.");
      if (kind !== "rotina") throw error(`Só rotina se faz em parte; este é ${KINDS[kind].label.toLowerCase()}.`);
      if (!done) throw error("Para desfazer, use feito false sem parte.");
      if (c && !c.skipped && !c.part) return `Já estava feita: ${name}.`;
      const r = await this.home.part(o.key, a.parte / 100, by, who);
      if (r && r.ja) return `Já estava feita hoje: ${name}.`;
      // what was left or less: the rest, done
      if (!r || r.moved !== undefined) return `Feita por ${(this.store.data.checks[o.key] || {}).by || who || by}: ${name} (era o que faltava)${r && r.next ? `; volta em ${dm(r.next)}` : ""}${this.pointsOfPerson(o.key)}.`;
      return `Feita em parte (${a.parte}%) por ${who || by}: ${name}${r.points > 0 ? ` · +${r.points}` : ""}; o resto (${Math.round((1 - r.done) * 100)}%) fica para amanhã.`;
    }
    if (done && c && !c.skipped && !c.part) return `Já estava ${doneTxt}: ${name}.`;
    if (!done && !c) return `${name} já estava ${kind === "remedio" ? "por tomar" : kind === "conta" ? "a pagar" : "a fazer"}.`;
    const r = await this.home.check(o.key, done, by, kind, who);
    if (r && r.ja) return `Já estava feita hoje: ${name}.`;
    if (!done) return `Desfeito: ${name} voltou para ${kind === "remedio" ? "por tomar" : kind === "conta" ? "a pagar" : "a fazer"}.`;
    // a dose: whose it is; a chore: who did it
    const whoTxt = kind === "remedio" ? "" : kind === "conta" ? "" : ` por ${(this.store.data.checks[o.key] || {}).by || who || by}`;
    const src = kind === "remedio" && o.k.who ? ` (${o.k.who})` : "";
    return `${doneTxt[0].toUpperCase()}${doneTxt.slice(1)}${whoTxt}: ${name}${src}${r && r.next ? `; volta em ${dm(r.next)}` : ""}${this.pointsOfPerson(o.key)}.`;
  }

  async _pular(a, ctx) {
    const id = row(a.id, 600);
    if (!id) throw error("Falta o id.");
    const o = this.instance(id);
    if (!o) throw error(`Não achei: ${id}. Os ids das rotinas e dos remédios de hoje estão em cronologia_resumo.`);
    if (!["remedio", "rotina", "manutencao"].includes(o.k.kind)) throw error(`Só rotina, manutenção ou remédio se pula; este é ${KINDS[o.k.kind].label.toLowerCase()}.`);
    const c = this.home.marcaDe(o);
    if (c) throw error(`Já está ${c.skipped ? (o.k.kind === "remedio" ? "pulado" : "pulada") : o.k.kind === "remedio" ? "tomado" : "feita"}: ${o.raw.summary}. Para desfazer, use cronologia_marcar_feito com feito false.`);
    const r = await this.home.skip(o.key, ctx.nome || ctx.cliente);
    return `Pulado: ${o.raw.summary}${r && r.next ? `; volta em ${dm(r.next)}` : ""}.`;
  }

  /** O Hoje (num atrasado; O Fazer hoje, numa futura) e o Amanhã da ficha, pelo home.toTomorrow da tela. */
  async _mudar_dia(a, ctx, now) {
    const id = row(a.id, 600);
    if (!id) throw error("Falta o id.");
    if (id.startsWith("gerencia|")) return this.payIn(this.gerenciaAccount(id), a.para, now);
    if (!["hoje", "amanha"].includes(a.para)) throw error("para: hoje ou amanha.");
    const o = this.instance(id);
    if (!o) throw error(`Não achei: ${id}. Os ids das rotinas de hoje e das atrasadas estão em cronologia_resumo.`);
    if (!["rotina", "manutencao"].includes(o.k.kind)) throw error(`Só uma rotina ou uma manutenção muda de dia assim; este é ${KINDS[o.k.kind].label.toLowerCase()}.`);
    if (this.home.marcaDe(o)) throw error(`Já está feita ou pulada: ${o.raw.summary}.`);
    let r;
    try {
      r = await this.home.toTomorrow(o.cal, o.raw.uid, a.para === "hoje", (a.para === "hoje" || !o.raw.rrule) && o.raw.recurrence_id ? o.raw.recurrence_id : null);
    } catch (e) {
      if (e && ["not_supported", "invalid_format", "not_found"].includes(e.code)) throw error(`${e.message}.`);
      throw e;
    }
    return `${o.raw.summary}: fica para ${a.para === "hoje" ? "hoje" : "amanhã"} (${dm(r.next)}).`;
  }

  /** O Pagar hoje, o Pagar amanhã e o Outro dia da conta do GerencIA (o pagar_em da tela); os que já passaram saem junto. */
  payIn(c, to, now) {
    if (c.pago) throw error(`Já está paga: ${c.descricao}.`);
    const today = ymd(now);
    const strip = foldText(to) === "nenhum";
    const day = strip ? "" : ymd(parseDay(to || "?", startOfDay(now), "para"));
    if (day && day < today) throw error("para: de hoje em diante. Uma conta que já foi paga: cronologia_marcar_feito, com data.");
    if (day > ymd(addDays(now, 364))) throw error("para: até um ano na frente.");
    const mapData = Object.fromEntries(Object.entries(this.store.data.app.pagar_em || {}).filter(([k, d]) => d >= today && k !== c.id));
    if (day) mapData[c.id] = day;
    this.setApp({ pagar_em: Object.keys(mapData).length ? mapData : null });
    return `${c.descricao}: ${day ? `a pagar em ${dm(day)}` : "sem dia para pagar"} (vence ${dm(c.vencimento)}).`;
  }

  /** O Prêmio de Recompensas (o mesmo para todos, ou um para cada pessoa), pelo store.setPrizes da tela. */
  async _definir_premio(a, ctx, now) {
    const st = this.placarOn();
    if (!st) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    const which = a.periodo == null || a.periodo === "" ? "este" : String(a.periodo);
    if (!["este", "proximo"].includes(which)) throw error("periodo: este ou proximo.");
    const s = this.home.scoreIndex(now.getTime());
    const p = which === "proximo" ? s.next : s.current;
    const shared = row(a.premio, 200);
    const itemList = Array.isArray(a.por_pessoa) ? a.por_pessoa : a.por_pessoa == null ? [] : null;
    if (!itemList) throw error("por_pessoa: uma lista de {pessoa, premio}.");
    const per = {};
    for (const x of itemList) {
      const who = this.home.participant(row(x && x.pessoa, 40));
      if (!who) throw error(`${(x && x.pessoa) || "(vazio)"} não está no placar. No placar: ${st.participants.join(", ")}.`);
      const t = row(x.premio, 200);
      if (t) per[who] = t;
    }
    if (a.tirar === true) {
      if (shared || Object.keys(per).length) throw error("Com tirar, sem premio nem por_pessoa.");
      this.store.setPrizes(p.key, "", {});
    } else {
      if (!shared && !Object.keys(per).length) throw error("Mande o premio (o mesmo para quem vencer) ou por_pessoa (um para cada), ou tirar: true.");
      if (shared && Object.keys(per).length) throw error("Um dos dois: premio (o mesmo para todos) ou por_pessoa (um para cada).");
      this.store.setPrizes(p.key, shared, per);
    }
    this.home.changed();
    const name = which === "proximo" ? "do próximo período" : "deste período";
    if (a.tirar === true) return `Prêmio ${name} (${p.label}) tirado.`;
    return shared ? `Prêmio ${name} (${p.label}): ${shared}. Quem vencer ganha; empate, ninguém leva.` : `Prêmios ${name} (${p.label}): ${Object.entries(per).map(([n, t]) => `${n}: ${t}`).join("; ")}. Quem vencer ganha o seu; empate, ninguém leva.`;
  }

  async _premio_entregue(a, ctx, now) {
    if (!this.placarOn()) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    const hist = this.store.data.score.history || [];
    let h;
    if (a.periodo) {
      const day = ymd(parseDay(a.periodo, startOfDay(now), "periodo"));
      h = hist.find((x) => x.key === day || x.start === day) || hist.find((x) => x.start <= day && day < x.end);
      if (!h) throw error(`Nenhum período fechado em ${dm(day)}. Os de cronologia_placar, em anteriores (de).`);
    } else {
      h = hist.find((x) => x.winner && x.reward && !x.delivered);
      if (!h) throw error("Nenhum prêmio esperando a entrega.");
    }
    if (!h.winner) throw error(`O período de ${dm(h.start)} acabou empatado: ninguém leva o prêmio.`);
    const isDelivered = a.entregue !== false;
    this.store.setDelivered(h.key, isDelivered);
    this.home.changed();
    return `${isDelivered ? "Entregue" : "Ainda não entregue"}: o prêmio de ${h.winner}${h.reward ? ` (${h.reward})` : ""}, do período de ${dm(h.start)} a ${dm(ymd(addDays(fromIsoDay(h.end), -1)))}.`;
  }

  /** O Tirar e o trocar de pessoa de uma linha do Extrato (home.removePoints e home.reassign, os da tela). */
  async _mudar_extrato(a, ctx, now) {
    const st = this.placarOn();
    if (!st) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    if (a.acao === "devolver") {
      this.home.restorePoints(String(a.id || "")); // o Desfazer da tela: só o que saiu há pouco
      const v = this.store.pointsByKey(String(a.id || ""));
      return v ? `De volta no placar: ${v.title} (${v.who}, ${v.points > 0 ? "+" : ""}${v.points}).` : "De volta no placar.";
    }
    const e = this.store.pointsByKey(String(a.id || ""));
    if (!e) throw error("Essa linha não está mais no placar. Veja os ids em cronologia_placar (extrato).");
    const pts = `${e.points > 0 ? "+" : ""}${e.points}`;
    if (a.acao === "tirar") {
      this.home.removePoints(e.key);
      return `Tirado do placar: ${e.title} (${e.who}, ${pts}).`;
    }
    if (a.acao !== "trocar") throw error("acao: tirar, devolver ou trocar.");
    const who = this.home.participant(row(a.quem, 40));
    if (!who) throw error(`${a.quem || "(vazio)"} não está no placar. No placar: ${st.participants.join(", ")}.`);
    if (who === e.who) return `${e.title} já é de ${who}.`;
    this.home.reassign(e.key, who);
    return `${e.title} (${pts}) passou de ${e.who} para ${who}.`;
  }

  /** A lista dos deméritos (Mais › Recompensas › Deméritos), pelo store.setApp da tela. */
  /** Os calendários, com o de cada pessoa. */
  _donos() {
    const cals = this.calendarios();
    const w = cals.filter((c) => c.cria && !c.fora).map((c) => ({ id: c.id, name: c.nome }));
    const people = this.store.data.app.people || {};
    const names = [...new Set([...Object.keys(people).filter((n) => !people[n].pet), ...[...(this.home.persons ? this.home.persons.values() : [])].map((p) => p.name).filter(Boolean)])];
    const owner = new Map();
    for (const n of names) {
      const pc = personCalendar(n, people, w);
      if (pc && !owner.has(pc.id)) owner.set(pc.id, n);
    }
    return { cals, dono: owner, nomes: names };
  }

  async _calendarios() {
    const { cals, dono: owner } = this._donos();
    const prefs = this.store.data.calendars || {};
    if (!cals.length) return "Nenhum calendário no Home Assistant.";
    return JSON.stringify({
      calendarios: cals.map((c) => ({
        id: c.id, nome: c.nome, ...((prefs[c.id] || {}).color ? { cor: prefs[c.id].color } : {}), ...(c.oculto ? { oculto: true } : {}), ...(typeof jaAvisa(prefs, c.id) === "boolean" ? { ja_avisa_no_celular: jaAvisa(prefs, c.id) } : {}),
        ...(c.fora ? { fora_do_ar: true } : {}), aceita_novos: c.cria, ...(owner.has(c.id) ? { de_quem: owner.get(c.id) } : {}),
      })),
      padrao: (this.padrao() || {}).id || null,
    });
  }

  async _mudar_calendario(a) {
    const { cals, nomes: names } = this._donos();
    const v = row(a.calendario, 120);
    const n = foldText(v);
    const findings = cals.filter((c) => c.id === v);
    const byThe = findings.length ? findings : cals.filter((c) => foldText(c.nome) === n);
    const cal = byThe.length ? byThe : cals.filter((c) => n && foldText(c.nome).includes(n));
    if (!cal.length) throw error(`Calendário não encontrado: ${v || "(vazio)"}. Os calendários: ${cals.map((c) => `${c.nome} (${c.id})`).join(", ") || "nenhum"}.`);
    if (cal.length > 1) throw error(`Mais de um calendário com esse nome: ${cal.map((c) => `${c.nome} (${c.id})`).join(", ")}. Mande o id.`);
    const c = cal[0];
    const changed = [];
    const prefs = {};
    if (typeof a.oculto === "boolean") {
      prefs.hidden = a.oculto;
      changed.push(a.oculto ? "oculto" : "à vista");
    }
    if (a.nome != null) {
      prefs.name = row(a.nome, 80) || null;
      changed.push(prefs.name ? `nome ${prefs.name}` : "o nome do Home Assistant");
    }
    if (a.cor != null) {
      if (!COLORS.includes(a.cor)) throw error(`cor: ${COLORS.join(", ")}.`);
      prefs.color = a.cor;
      changed.push(`cor ${a.cor}`);
    }
    if (typeof a.ja_avisa_no_celular === "boolean") {
      prefs.avisa = a.ja_avisa_no_celular;
      changed.push(`${prefs.avisa ? "já" : "não"} avisa no celular por outro aplicativo`);
    }
    let people = null;
    if (a.de_quem != null) {
      const q = foldText(row(a.de_quem, 40));
      people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
      if (["ninguem", "nenhum", "nenhuma", ""].includes(q)) {
        const w = cals.filter((x) => x.cria && !x.fora).map((x) => ({ id: x.id, name: x.nome }));
        const were = names.filter((p) => (personCalendar(p, people, w) || {}).id === c.id);
        if (!were.length) throw error(`${c.nome} já não é o calendário de ninguém.`);
        for (const p of were) people[Object.keys(people).find((k) => foldText(k) === foldText(p)) || p] = { ...(people[p] || {}), cal: false };
        changed.push(`não é mais o calendário de ${were.join(" e ")}`);
      } else {
        const person = names.find((p) => foldText(p) === q) || names.find((p) => foldText(p).split(" ")[0] === q);
        if (!person) throw error(`Pessoa não encontrada: ${a.de_quem}. As pessoas: ${names.join(", ") || "nenhuma"}.`);
        if (!c.cria) throw error(`${c.nome} não aceita compromissos novos: não serve de calendário de uma pessoa.`);
        const k = Object.keys(people).find((x) => foldText(x) === foldText(person)) || person;
        people[k] = { ...(people[k] || {}), cal: c.id };
        changed.push(`é o calendário de ${person}`);
      }
    }
    if (!changed.length) throw error("Diga o que muda: oculto, nome, cor ou de_quem.");
    if (Object.keys(prefs).length) this.store.setCalendar(c.id, prefs);
    if (people) this.store.setApp({ people });
    this.prefsChanged();
    this.home.changed();
    return `${prefs.name || c.nome}: ${changed.join(", ")}.`;
  }

  async _demeritos(a, ctx, now) {
    if (!this.placarOn()) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    const list = (this.store.data.app.demerits || []).map((d) => ({ ...d }));
    const name = row(a.nome, 80);
    if (!name) throw error("Falta o nome.");
    const n = foldText(name);
    const d = list.find((x) => x.id === a.nome || foldText(x.title) === n);
    const pointList = a.pontos == null || a.pontos === "" ? null : Math.round(Number(a.pontos));
    if (pointList !== null && !(pointList >= 1 && pointList <= 1000)) throw error("pontos: de 1 a 1000 (quantos o demérito tira).");
    const writes = (l) => {
      this.setApp({ demerits: l });
      this.home.changed();
    };
    if (a.acao === "novo") {
      if (d) throw error(`Já existe o demérito ${d.title} (${plural(d.points, "ponto", "pontos")}). Para mudar, acao mudar.`);
      if (pointList === null) throw error("Faltam os pontos que o demérito tira.");
      if (list.length >= 40) throw error("Já são 40 deméritos: apague um antes.");
      writes([...list, { title: name, points: pointList }]);
      return `Demérito criado: ${name} (${plural(pointList, "ponto", "pontos")}).`;
    }
    if (!d) throw error(list.length ? `Demérito não encontrado: ${name}. Os deméritos: ${list.map((x) => x.title).join(", ")}.` : "Nenhum demérito cadastrado.");
    if (a.acao === "apagar") {
      writes(list.filter((x) => x.id !== d.id));
      return `Demérito apagado: ${d.title}. O que já foi descontado continua no placar.`;
    }
    if (a.acao !== "mudar") throw error("acao: novo, mudar ou apagar.");
    const newItem = row(a.novo_nome, 80);
    if (!newItem && pointList === null) throw error("Diga o que muda: novo_nome ou pontos.");
    if (newItem && list.some((x) => x.id !== d.id && foldText(x.title) === foldText(newItem))) throw error(`Já existe o demérito ${newItem}.`);
    writes(list.map((x) => (x.id === d.id ? { ...x, title: newItem || x.title, points: pointList === null ? x.points : pointList } : x)));
    return `Demérito mudado: ${newItem || d.title} (${plural(pointList === null ? d.points : pointList, "ponto", "pontos")}).`;
  }

  async _alterar_rotinas(a, ctx, now) {
    const ids = Array.isArray(a.ids) ? a.ids.filter((x) => typeof x === "string" && x) : [];
    if (!ids.length) throw error("ids: a lista dos ids (de cronologia_cadastros).");
    const fields = {};
    for (const k of ["quem", "revezam", "pontos", "comodos"]) if (a[k] !== undefined) fields[k] = a[k];
    if (!Object.keys(fields).length) throw error("Mande o que mudar: quem, revezam, pontos ou comodos.");
    const r = await this.lote("alterar", ids.map((id) => ({ id, campos: fields })), { nome: ctx.nome, cliente: ctx.cliente }, now);
    const out = [`${plural(r.feitos, "cadastro mudado", "cadastros mudados")}.`];
    if (r.falhas.length) out.push(`Não deu em ${r.falhas.length}: ${r.falhas.map((f) => `${f.nome}: ${f.erro}`).join("; ")}`);
    return out.join(" ");
  }

  _aparelho_da_rotina(a) {
    return routineDevice(a, { devices: this.home.aparelhos, find: (id) => this.findEvent(id), fail: error });
  }

  async _dar_pontos(a, ctx, now) {
    const st = this.placarOn();
    if (!st) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    // O demérito também para todos («todos»: cada pessoa do placar perde os pontos) 1.166.0: e os pontos avulsos (cada pessoa do placar ganha os
    // pontos inteiros)
    const allItems = foldText(row(a.quem, 40)) === "todos";
    const who = allItems ? "todos" : this.home.participant(row(a.quem, 40));
    if (!who) throw error(`${a.quem || "(vazio)"} não está no placar. No placar: ${st.participants.join(", ")}.`);
    const hasPoints = a.pontos != null && a.pontos !== "";
    if (hasPoints === !!row(a.demerito)) throw error("Mande pontos (com o motivo) ou um demerito, um dos dois.");
    if (a.demerito) {
      const list = this.store.data.app.demerits || [];
      const n = foldText(a.demerito);
      const d = list.find((x) => x.id === a.demerito || foldText(x.title) === n) || list.find((x) => n && foldText(x.title).includes(n));
      if (!d) throw error(list.length ? `Demérito não encontrado: ${a.demerito}. Os deméritos: ${list.map((x) => `${x.title} (${plural(x.points, "ponto", "pontos")})`).join(", ")}.` : "Nenhum demérito cadastrado (Recompensas › Deméritos).");
      this.home.demerit(d.id, who);
      if (allItems) return `Demérito para todos (${st.participants.join(", ")}): ${d.title} (−${plural(d.points, "ponto", "pontos")} cada).`;
      return `Demérito para ${who}: ${d.title} (−${plural(d.points, "ponto", "pontos")}).`;
    }
    const n = Math.round(Number(a.pontos));
    if (!n || Math.abs(n) > 1000) throw error("pontos: um número inteiro de -1000 a 1000, sem ser zero.");
    const reason = row(a.motivo, 120);
    if (!reason) throw error("Diga o motivo (o que foi feito).");
    this.home.extraPoints(who, n, reason);
    if (allItems) return `${n > 0 ? "+" : "−"}${plural(Math.abs(n), "ponto", "pontos")} para cada um (${st.participants.join(", ")}): ${reason}.`;
    return `${n > 0 ? "+" : "−"}${plural(Math.abs(n), "ponto", "pontos")} para ${who}: ${reason}.`;
  }

  async _voos(a, _ctx, now) {
    if (!this.voos) return json({ tem_chave: false, voos: [] });
    if (a.codigo) {
      try {
        const st = await this.voos.queryCode(a.codigo, { agora: now });
        return json({ codigo: String(a.codigo).toUpperCase().replace(/[\s-]+/g, ""), encontrado: Boolean(st), status: st });
      } catch (e) {
        throw error(e.message);
      }
    }
    if (a.atualizar === true) await this.voos.refreshAll({ forcar: true, agora: now });
    return json(this.voos.estado(now));
  }

  async _gerenciar_voo(a, _ctx, now) {
    if (!this.voos) throw error("O acompanhamento de voos não está disponível neste servidor.");
    if (a.acao === "adicionar") {
      try {
        const v = this.voos.adicionar({ codigo: a.codigo, data: a.data, nota: a.nota });
        if (this.voos.chave() && this.voos._activeInDialog(v, now)) await this.voos.refreshFlight(v.id, { forcar: true, agora: now }).catch(() => {});
        return `Voo ${v.codigo} em ${v.data}${v.nota ? ` (${v.nota})` : ""} adicionado aos voos das férias.`;
      } catch (e) {
        throw error(e.message);
      }
    }
    if (a.acao === "remover") {
      const ok = this.voos.remover(a.id || a.codigo);
      if (!ok) throw error("Voo não encontrado na lista das férias.");
      return `Voo ${a.codigo || a.id} apagado das férias.`;
    }
    throw error("acao: adicionar ou remover.");
  }

  _medInfoFrom(name, who = "") {
    if (!this.store || typeof this.store.allMedInfo !== "function" || !name) return null;
    const map = this.store.allMedInfo();
    return map[medKey(name, who)] || (who ? map[medKey(name, "")] : null) || null;
  }

  async _informacoes_medicas(a) {
    const map = this.store && typeof this.store.allMedInfo === "function" ? this.store.allMedInfo() : {};
    const inputs = Object.entries(map).map(([key, v]) => {
      const [cn, cq] = key.split("|");
      const item = {
        remedio: v.nome || cn,
        ...(v.quem || cq ? { quem: v.quem || cq } : {}),
        ...(v.perfil && PROFILES[v.perfil] ? { perfil: PROFILES[v.perfil] } : {}),
        resumo: v.resumo,
        ...(v.como_tomar && v.como_tomar.length ? { como_tomar: v.como_tomar } : {}),
        ...(v.efeitos_colaterais && v.efeitos_colaterais.length ? { efeitos_colaterais: v.efeitos_colaterais } : {}),
        ...(v.cuidados && v.cuidados.length ? { cuidados: v.cuidados } : {}),
        ...(v.interacoes && v.interacoes.length ? { interacoes: v.interacoes } : {}),
        confere: v.confere !== false,
        ...(v.confere === false && v.aviso_dose ? { aviso_dose: v.aviso_dose } : {}),
        ...(v.em ? { atualizado_em: String(v.em).slice(0, 10) } : {}),
      };
      return { chave: key, cn, cq, item };
    });
    if (!inputs.length) {
      return "Nenhuma informação médica salva nos remédios ainda (busque ao cadastrar ou editar o remédio no CronologIA).";
    }
    const qRem = foldText(row(a.remedio, 120));
    const qWho = foldText(row(a.quem, 40));
    const findings = inputs.filter((e) => {
      if (qRem && !foldText(e.item.remedio).includes(qRem) && !e.cn.includes(qRem)) return false;
      if (qWho && !foldText(e.item.quem || "").includes(qWho) && !e.cq.includes(qWho)) return false;
      return true;
    });
    if (!findings.length) {
      const disp = inputs.map((e) => `${e.item.remedio}${e.item.quem ? ` (${e.item.quem})` : ""}`).join(", ");
      const filterSel = [a.remedio ? `remédio «${row(a.remedio, 80)}»` : "", a.quem ? `quem «${row(a.quem, 40)}»` : ""].filter(Boolean).join(" e ");
      return `Nenhuma informação médica encontrada para ${filterSel}. Com informações salvas: ${disp}.`;
    }
    return json({
      remedios: findings.map((e) => e.item),
      nota: "Informações de apoio; não substituem médico ou veterinário.",
    });
  }

  /** «12 comprimidos, acaba em 12 dias»; "" quando a pessoa não conta este remédio. */
  atHome(ix, name, who = "") {
    const key = medKey(name, who);
    const e = (ix.estoque || []).find((x) => x.chave === key);
    return e ? [howMuchText(e.tem, e), lowercase(runsOutText(e)) || "dá para todas as doses", e.na_lista ? "na lista de compras" : ""].filter(Boolean).join(", ") : "";
  }

  async _remedio_em_casa(a, ctx, now) {
    const [qRem, qWho] = [foldText(row(a.remedio, 120)), foldText(row(a.quem, 40))];
    if (!qRem) throw error("Falta o nome do remédio.");
    const allItems = new Map();
    for (const c of this.index(now).catalog || []) if (c.kind === "remedio") allItems.set(medKey(c.summary, c.who), { nome: c.summary, quem: c.who || "" });
    const dele = [...allItems].filter(([, r]) => foldText(r.nome).includes(qRem) && (!qWho || foldText(r.quem).includes(qWho)));
    const exact = dele.filter(([, r]) => foldText(r.nome) === qRem);
    const findings = exact.length ? exact : dele;
    const spoken = (r) => `${r.nome}${r.quem ? ` (${r.quem})` : ""}`;
    if (!findings.length) throw error(`Não achei o remédio ${row(a.remedio, 80)}. Os remédios estão em cronologia_cadastros.`);
    if (findings.length > 1) throw error(`Mais de um remédio com esse nome: ${findings.map(([, r]) => spoken(r)).join(", ")}. Diga o nome inteiro e quem toma.`);
    const [key, r] = findings[0];
    const done = [];
    if (a.parar === true) {
      this.store.setStock(key, null);
      this.home.changed();
      return `${spoken(r)}: o CronologIA não conta mais quanto resta.`;
    }
    const before = this.store.allStock()[key];
    if (a.tem != null || (a.sai != null && before)) {
      if (a.tem != null && numberOf(a.tem) == null) throw error("tem: de 0 a 99999.");
      if (a.sai != null && !numberOf(a.sai, LEAVE_MAX, 0.01)) throw error("sai: mais que 0, até 999.");
      this.store.setStock(key, { ...r, tem: a.tem != null ? a.tem : before.tem, sai: a.sai != null ? a.sai : before && before.sai });
      done.push("Gravado");
    }
    if (a.comprei != null) {
      const n = numberOf(a.comprei, HAS_MAX, 0.01);
      if (n == null) throw error("comprei: mais que 0, até 99999.");
      if (!this.store.sumStock(key, n)) throw error(`O CronologIA não conta quanto há em casa de ${spoken(r)}. Mande tem com quantos há agora, já com a compra.`);
      done.push("Somado");
    }
    if (a.na_lista != null) {
      const purchases = this.home.compras;
      try {
        if (!purchases) throw error("A lista de compras do EconomIA não está disponível.");
        const out = await purchases.muda(r.nome, a.na_lista === true);
        done.push(out.texto || (out.na_lista ? "Na lista de compras do EconomIA." : "Tirado da lista de compras."));
      } catch (err) {
        // O que já foi gravado é dito: com o erro sozinho, a IA pede tudo de novo e a compra é somada duas vezes
        if (!done.length) throw err;
        done.push(`A lista de compras não mudou: ${err.message}`);
      }
    }
    const home = this.atHome(this.index(now), r.nome, r.quem);
    return `${done.length ? `${done.join(". ").replace(/\.$/, "")}. ` : ""}${spoken(r)}: ${home || "o CronologIA não conta quanto há em casa. Mande tem com o número"}.`;
  }

  _jogos_do_time(a) {
    return footballText(this.football && this.football.index(), a);
  }

  async _cotas(_a, _ctx, now) {
    return quotasText(this.voos, now);
  }
}

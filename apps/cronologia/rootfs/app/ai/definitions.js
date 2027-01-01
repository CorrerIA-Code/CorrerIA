// A lista das ferramentas do CronologIA para o CorrerIA: o nome, o que cada uma faz, o que ela pede e quais saem com cada opção desligada.
// Each tool: {nome, titulo, descricao, entrada (JSON Schema), grava, apaga}.
import { PERIODS, EVERY_LIMIT, MAX_TAKE_TURNS } from "../services/kinds.js";
import { DIA_MAX, WORD } from "../services/cleaner-rules.js";
import { EVERY_KM_MAX, EVERY_KM_MIN } from "../services/car-rules.js";
import { SENSOR_FIELD, measureTools } from "./health-tools.js";
import { deviceTools } from "./device-tools.js";
import { DAYS_LIMIT, MAX_TASKS as MAX_PREPAROS } from "../services/preparation-rules.js";
import { FIGURES } from "../services/countdown.js";
import { RESERVE, BOOKING_MAX } from "../services/travel-medicine.js";
import { KINDS as TIPOS_DOC } from "../services/document-rules.js";
import { NOW_TOOL } from "./now-tool.js";
import { DUR_MAX as LIVRE_MAX, PARTS } from "../services/free-time.js";
import { MIMES } from "../shared/ai-attachments.js";
import { COLORS, LATE_MAX } from "../data/store.js";
import { DIALOG, MIN_SKIPS, MIN_RATE, RATIO } from "../services/forgotten.js";
import { MANUAL } from "./manual.js";
import { notesOfModels } from "./event-details.js";
import { FOOTBALL_TOOL, QUOTAS_TOOL } from "./outside-tools.js";
import { IDS as ALLERGY_IDS } from "../services/allergies.js";
import { toolFields } from "../shared/house-numbers.js";
import { COPY_NUMBERS } from "../shared/kept-copies.js";
import { HOUR_FIELDS } from "./hour-options.js";
import { READ_EVERY, SNOOZE } from "../services/house-hours.js";
import { POINTS_MAX } from "../helpers/plenty.js";

export const MAX_DAYS = 3_660; // a busca da agenda: até dez anos por vez
export const MAX_LIST = 500;
export const KIND_LIST = ["compromisso", "remedio", "rotina", "conta", "manutencao"];
export const REPEATS = { nao: "", diario: "FREQ=DAILY", semanal: "FREQ=WEEKLY", mensal: "FREQ=MONTHLY", anual: "FREQ=YEARLY" };
// Onde a repetição de todo mês cai (o monthEnd do helpers/recurrence.js; dia: o dia da data, como sempre foi)
export const IN_MONTH = { dia: "dia", ultimo_dia: "ultimo", ultimo_dia_util: "util" };
// O a_cada, no lugar do repete
const EVERY = "de quanto em quanto tempo se repete, no lugar de repete (ex.: 10 dias, 2 semanas, 3 meses, 2 anos)";
export const MAXIMUMS = `até ${EVERY_LIMIT.dias} dias, ${EVERY_LIMIT.semanas} semanas, ${EVERY_LIMIT.meses} meses ou ${EVERY_LIMIT.anos} anos`;

export const INSTRUCTIONS =
  "CronologIA: a agenda da família no Home Assistant (compromissos dos calendários, rotinas da casa, remédios, contas, manutenção e o placar de pontos). " +
  "Datas AAAA-MM-DD (aceita hoje e amanhã) e horários HH:MM. Comece por cronologia_resumo: os ids que ele mostra servem nas outras ferramentas. " +
  "Cada compromisso diz de quem é (de: a pessoa do calendário, ou casa); o de outra pessoa não é de quem pergunta: diga de quem é. " +
  "Antes de gravar, diga à pessoa o que vai ser feito.";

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
      a_partir_de: { type: "integer", minimum: 1, description: "Para ver o resto de uma lista: o proximo da resposta anterior." },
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
      a_partir_de: { type: "integer", minimum: 1, description: "Para ver o resto dos cadastros: o proximo da resposta anterior." },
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
        pontos: { type: "integer", minimum: 0, maximum: POINTS_MAX, description: "rotina e manutencao: pontos no placar." },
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
        pontos: { type: "integer", minimum: 0, maximum: POINTS_MAX },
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
      "O que saiu pelo CronologIA e a casa ainda guarda (na tela ou por aqui): compromissos, rotinas, remédios, contas e manutenções, o mais novo primeiro, com o id para cronologia_trazer_de_volta. saiu: a série toda, só um dia dela ou deste em diante.",
    entrada: obj({}),
  },
  {
    nome: "trazer_de_volta",
    titulo: "Trazer de volta",
    grava: true,
    descricao:
      "Põe de volta no calendário o que foi apagado e a casa ainda guarda (o id de cronologia_apagados, ou o da resposta de cronologia_apagar_compromisso, para desfazer): com a repetição, a hora, quem faz, os pontos, as observações, os anexos e o que já estava marcado.",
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
    entrada: obj({ id: ID, feito: { type: "boolean", description: "Padrão: true." }, km: { type: "integer", minimum: 0, description: "manutenção de um carro: os quilômetros do painel agora; sem ele, a conta do CronologIA." }, quem: { type: "string", description: "Quem fez (uma pessoa do placar) ou todos." }, parte: { type: "integer", enum: [25, 50, 75], description: "Feita em parte (só rotina): a porcentagem." }, data: { type: "string", description: "AAAA-MM-DD, hoje ou um dia que já passou. Padrão: hoje." } }, ["id"]),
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
        pontos: { type: "integer", minimum: -POINTS_MAX, maximum: POINTS_MAX },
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
      por_pessoa: { type: "array", items: obj({ pessoa: { type: "string" }, premio: { type: "string" } }, ["pessoa", "premio"]) },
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
        pontos: { type: "integer", minimum: 0, maximum: POINTS_MAX },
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
      { acao: { type: "string", enum: ["novo", "mudar", "apagar"] }, nome: { type: "string" }, pontos: { type: "integer", minimum: 1, maximum: POINTS_MAX }, novo_nome: { type: "string" } },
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
      ...toolFields(COPY_NUMBERS),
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
      diarista_avisar: { type: "boolean", description: "Avisa no celular na véspera." },
      diarista_hora: { type: "string", description: "A que horas o aviso da diarista sai na véspera, HH:MM." },
      diarista_valor: { type: "number", description: "O valor do dia, em reais: no dia, entra em Contas a pagar no GerencIA. 0 desliga." },
      diarista_dia_da_guia: { type: "integer", description: `O dia do mês em que a guia do eSocial vence, de 1 a ${DIA_MAX}; 0 volta ao da lei.` },
      diarista_guia_paga: { type: "boolean", description: "A guia do eSocial que aparece no Agora foi paga." },
      // Opções › Família
      vacinas: { type: "boolean", description: "A lista de vacinas de cada pessoa e pet, em Mais › Família, com as que faltam no Agora." },
      vacinas_avisar: { type: "boolean", description: "Avisa no celular antes de cada dose." },
      medidas: { type: "boolean", description: "Peso, pressão e febre: anotar a medida de cada pessoa e pet, com o gráfico." },
      medidas_do_celular: { type: "boolean", description: "O peso, a pressão e a temperatura entram sozinhos, dos sensores escolhidos (sensor_de_saude): o celular, a balança." },
      sensor_de_saude: SENSOR_FIELD,
      documentos: { type: "boolean", description: "Documentos que vencem: a habilitação, o passaporte e o seguro de cada pessoa e pet, com a validade." },
      documentos_avisar: { type: "boolean", description: "Avisa no celular antes de cada documento vencer." },
      ...HOUR_FIELDS,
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
      participantes: { type: "array", items: { type: "string" } },
      periodo: { type: "string", enum: ["semana", "quinzena", "mes", "outro"], description: "outro: a cada N dias, semanas, meses ou anos (mande cada e unidade)." },
      cada: { type: "integer", minimum: 1, maximum: 365, description: "periodo outro: de quantos em quantos dias (ou a unidade) o placar fecha." },
      unidade: { type: "string", enum: ["dias", "semanas", "meses", "anos"], description: "A unidade de cada. Padrão: dias." },
      avisar_resultado: { type: "boolean" },
      pontuar_a_mao: { type: "boolean" },
      lembrete: { type: "string", description: "HH:MM, ou nao." },
      lembrete_para: { type: "array", items: { type: "string" }, description: "Quem recebe o lembrete; vazia: todos os que participam." },
      mesada: { type: "boolean", description: "Mesada pelos pontos: quando o placar fecha, o valor de cada pessoa vai para o cofrinho dela no GerencIA." },
      valores: { type: "array", description: "Os valores da mesada, só de quem mudar.", items: obj({ pessoa: { type: "string" }, por_periodo: { type: "number", minimum: 0, description: "O valor fixo, em reais, cada vez que o placar fecha." }, por_ponto: { type: "number", minimum: 0, description: "Quanto vale cada ponto, em reais." } }, ["pessoa"]) },
    }),
  },
  {
    nome: "avisos",
    titulo: "Avisos dos remédios",
    grava: true,
    descricao: `Configurações › Opções › Avisos de remédio e Avisos da agenda no celular (só o que for mandado): avisar os remédios no celular, depois de quantos minutos de atraso avisar quem cuida (de 0 a ${LATE_MAX}; 0 não avisa) e quem cuida (a lista inteira das pessoas).`,
    entrada: obj({ remedios: { type: "boolean" }, atraso_minutos: { type: "integer", minimum: 0, maximum: LATE_MAX }, adiar_minutos: { type: "integer", minimum: SNOOZE.min, maximum: SNOOZE.max, description: "O botão Adiar do aviso do remédio: em quantos minutos ele avisa de novo." }, quem_cuida: { type: "array", items: { type: "string" } }, agenda: { type: "boolean", description: "O Avisar quando outra pessoa mudar: cada pessoa recebe no celular o que os outros adicionam, mudam ou apagam no calendário dela." }, chuva: { type: "boolean", description: "Na véspera, a chuva prevista para os compromissos de amanhã." }, chuva_hora: { type: "string", description: "A que horas o aviso da chuva sai, HH:MM." }, leitura_minutos: { type: "integer", minimum: READ_EVERY.min, maximum: READ_EVERY.max, description: "De quantos em quantos minutos ler os avisos do INMET e da Defesa Civil: um número maior gasta menos internet, e o aviso pode demorar isso." }, tempestade: { type: "string", description: "Os avisos de Perigo e Grande Perigo do INMET: a região (Norte Goiano, Vale do Paraíba Paulista…), ou nao." }, defesa_civil: { type: "string", description: "Os alertas altos e extremos da Defesa Civil: a cidade, dentro da região escolhida em tempestade, ou nao." } }),
  },
  {
    nome: "pessoas",
    titulo: "Pessoas e pets",
    grava: true,
    apaga: true,
    descricao:
      "Mais › Família › Pessoas e pets: nova (uma pessoa sem login ou um pet, com pet true), mudar (pet, o nascimento, vazio tira, quem recebe os avisos dela em cuida, vazio tira, e o que ela não pode comer em alergias, a lista inteira, vazia tira) ou apagar (só quem foi adicionado aqui; as pessoas do Home Assistant ficam). Um pet só aparece nos remédios. O calendário de cada pessoa é pelo cronologia_mudar_calendario.",
    entrada: obj({ acao: { type: "string", enum: ["nova", "mudar", "apagar"] }, nome: { type: "string" }, pet: { type: "boolean" }, nascimento: { type: "string", description: "A data de nascimento, AAAA-MM-DD, até hoje. Dela saem a idade, que entra nas informações médicas dos remédios, e as vacinas." }, cuida: { type: "string", description: "Quem recebe os avisos (uma pessoa)." }, alergias: { type: "array", items: { type: "string", enum: ALLERGY_IDS }, description: "O que a pessoa não pode comer. O EconomIA avisa na lista de compras." }, alergia_outra: { type: "string", description: "Outro alimento, separado por vírgula (kiwi, corante)." } }, ["acao", "nome"]),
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
      parte: { type: "string", enum: PARTS.map((p) => p.id).filter(Boolean), description: "Sem ela, o dia todo." },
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
      "Liga (ou para) a contagem de um compromisso: «Faltam 12 dias», com uma figura, no Agora e na Tela cheia. As que já contam estão em cronologia_resumo (contagens). Para «quanto falta para a praia?», veja cronologia_agenda e responda, sem ligar nada.",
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
      "As informações médicas salvas nos remédios cadastrados no CronologIA (para que serve, como tomar, efeitos colaterais, cuidados, interações e aviso quando a dose foge do comum) e, com o nascimento em Mais › Família, a idade de hoje de quem toma. Sem filtro, lista todos os remédios com informações salvas. Use remedio e/ou quem para filtrar. As com sem_dono não dizem para quem foram feitas: avise a pessoa, e nunca as use para um pet.",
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
        tem: { type: "number", description: "Quantos há em casa agora: comprimidos, cápsulas, gotas, ml…" },
        sai: { type: "number", description: "Quantos saem a cada dose. Só quando a dose não diz a quantidade (50 mg, por exemplo)." },
        comprei: { type: "number", description: "Quantos foram comprados agora: soma ao que há." },
        parar: { type: "boolean", description: "true: deixa de contar este remédio." },
        na_lista: { type: "boolean", description: "true: põe na lista de compras do EconomIA; false: tira." },
      },
      ["remedio"],
    ),
  },
];
// O que o manual do app diz (manual.js), sem IA
TOOLS.push({ nome: "como_usar", titulo: "Como usar o CronologIA", grava: false, descricao: MANUAL.descricao(), entrada: obj({ pergunta: { type: "string", description: "A pergunta, com as palavras da pessoa." } }, ["pergunta"]) });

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

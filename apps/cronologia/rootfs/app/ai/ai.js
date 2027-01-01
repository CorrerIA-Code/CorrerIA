// Finds events (appointments, meetings, birthdays…) in a pasted message or in photos of an invitation, a poster or an appointment card. Like the
// other apps (InventarIA, GerencIA, EconomIA), it only uses the AI configured in Home Assistant (ai_task.generate_data) and keeps no API key: the
// person picks which AI in Mais › Configurações › Integrações › Leitura por IA. Or the Claude, the Gemini or the ChatGPT of the CorrerIA (the keys
// stay there; shared/correria.js), in the same selects.
import { CHAT_STRUCTURE, cleanChat, chatInstructions, parseChatActions } from "./chat.js";
import { MIMES } from "../shared/ai-attachments.js";
import { AiBase, coded, withMemories, MATERIAL_ONLY, materialOnly } from "../shared/ai-base.js";
import { isCentral, hubLeft } from "../shared/correria.js";
import { cleanMedCtx, medInfoInstructions, cleanMedInfo } from "./medicine-info.js";
import { known, toRead } from "../services/vaccine-rules.js";
import { foldText, parseMoney } from "../services/kinds.js";
import { replyOf } from "../shared/chat-text.js";
import { NAME } from "../shared/text-sizes.js";
import { readInParts } from "../shared/reading-parts.js";

export { withMemories, MATERIAL_ONLY, materialOnly };

// O task_name que vai ao Home Assistant e ao CorrerIA é «CronologIA: » e o nome do tipo no Uso da IA, o mesmo do frontend/src/helpers/usage-names.js
// (o teste confere). O CorrerIA agrupa o custo por ele e corta depois de 40 letras.
export const TASKS = {
  mensagem: "Ler mensagem colada",
  fotos: "Ler fotos e PDF",
  anexo: "Ler anexo de conta, remédio ou manutenção",
  arquivo: "Ler arquivo pelo CorrerIA",
  caderneta: "Ler caderneta de vacinas",
  sugestao: "Informações médicas",
  voz: "Passar a fala para texto",
  conversa: "Conversa por chat",
};
export const task = (kind) => `CronologIA: ${TASKS[kind] || TASKS.mensagem}`;

const MAX_EVENTS = 1_000;
const NOTES = 50_000; // as observações de um compromisso, inteiras
export const MESSAGE_LETTERS = 200_000; // um texto maior que um livro não é uma mensagem
const WEEKDAYS = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const REPEATS = ["daily", "weekly", "monthly", "yearly"];

const pad = (n) => String(n).padStart(2, "0");

export function instructions({ text, images, now = new Date(), tz = "" }) {
  const source = images ? (images > 1 ? "estas fotos" : "esta foto") : "a mensagem abaixo";
  const today = `${WEEKDAYS[now.getDay()]}, ${pad(now.getDate())}/${pad(now.getMonth() + 1)}/${now.getFullYear()}, ${pad(now.getHours())}:${pad(now.getMinutes())}`;
  return [
    `Leia ${source} (convite, cartaz, cartão de consulta, print de conversa, e-mail ou anotação) e encontre os compromissos com data para colocar numa agenda: consulta, reunião, aula, aniversário, viagem, prazo, show…`,
    `Hoje é ${today}${tz ? ` (fuso ${tz})` : ""}. Use isso para entender "amanhã", "quinta", "dia 5", "semana que vem". Se o ano não estiver escrito, use a próxima ocorrência a partir de hoje.`,
    "Para cada evento, devolva:",
    '- "title": nome curto em português do Brasil (ex.: "Dentista", "Reunião com o João", "Aniversário da Ana").',
    '- "date": data de início, AAAA-MM-DD.',
    '- "start": horário de início HH:MM (24 h), ou "" se for o dia todo ou não tiver horário.',
    '- "end": horário de fim HH:MM, ou "" se não estiver escrito.',
    '- "end_date": data de fim AAAA-MM-DD só se durar mais de um dia; senão "".',
    '- "location": local ou endereço, ou "".',
    '- "notes": detalhes úteis (o que levar, telefone, link), curto, ou "".',
    '- "repeat": "daily", "weekly", "monthly" ou "yearly" se estiver escrito que se repete; senão "".',
    "Regras: não invente nada; ignore o que não tiver data. Junte informações do mesmo evento num item só.",
    'Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:',
    '{"events":[{"title":"","date":"","start":"","end":"","end_date":"","location":"","notes":"","repeat":""}]}',
    text ? `\nMensagem:\n"""\n${text.slice(0, MESSAGE_LETTERS)}\n"""` : "",
  ]
    .filter(Boolean)
    .join("\n");
}

/** Pulls the JSON out of the AI answer (it may come with ``` fences or text around it). */
export function extractJson(raw) {
  if (raw && typeof raw === "object") return raw;
  if (typeof raw !== "string") return null;
  const s = raw.replace(/```(?:json)?/gi, "").trim();
  try {
    return JSON.parse(s);
  } catch {
    /* look for the outermost {...} or [...] */
  }
  const pairs = [["{", "}"], ["[", "]"]];
  // Whichever starts first is the outer one.
  if (s.indexOf("[") >= 0 && (s.indexOf("{") < 0 || s.indexOf("[") < s.indexOf("{"))) pairs.reverse();
  for (const [open, close] of pairs) {
    const a = s.indexOf(open);
    const b = s.lastIndexOf(close);
    if (a >= 0 && b > a) {
      try {
        return JSON.parse(s.slice(a, b + 1));
      } catch {
        /* next */
      }
    }
  }
  return null;
}

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const TIME_RE = /^([01]?\d|2[0-3])[:h]([0-5]\d)$/;
const normDate = (v) => {
  const m = DATE_RE.exec(String(v || "").trim());
  if (!m) return "";
  const d = new Date(+m[1], +m[2] - 1, +m[3]);
  return d.getMonth() === +m[2] - 1 ? `${m[1]}-${m[2]}-${m[3]}` : "";
};
const normTime = (v) => {
  const m = TIME_RE.exec(String(v || "").trim());
  return m ? `${pad(+m[1])}:${m[2]}` : "";
};
const str = (v, max) => (typeof v === "string" ? v.trim().slice(0, max) : "");

export function cleanEvents(raw) {
  const parsed = extractJson(raw);
  const list = Array.isArray(parsed) ? parsed : parsed && Array.isArray(parsed.events) ? parsed.events : [];
  const out = [];
  for (const e of list) {
    if (!e || typeof e !== "object") continue;
    const title = str(e.title || e.summary || e.name, 200);
    const date = normDate(e.date || e.start_date);
    if (!title || !date) continue;
    const endDate = normDate(e.end_date);
    out.push({
      title,
      date,
      start: normTime(e.start || e.start_time),
      end: normTime(e.end || e.end_time),
      end_date: endDate && endDate > date ? endDate : "",
      location: str(e.location, 300),
      notes: str(e.notes || e.description, NOTES),
      repeat: REPEATS.includes(e.repeat) ? e.repeat : "",
    });
    if (out.length >= MAX_EVENTS) break;
  }
  return out;
}

/**
 * O Novo › Tarefa, Remédio, Conta, Rotina e Manutenção também leem uma mensagem ou uma foto. A IA devolve um item só, com os campos da janela
 * daquele tipo, e a tela preenche a janela.
 */
export const KINDS = {
  tarefa: {
    nome: "uma tarefa (algo a fazer, com ou sem prazo)",
    campos: [
      '- "title": o que fazer, curto (ex.: "Levar o carro na revisão").',
      '- "date": o prazo, AAAA-MM-DD, ou "" se não houver.',
      '- "time": o horário do prazo HH:MM (24 h), ou "".',
      '- "notes": detalhes úteis, curto, ou "".',
    ],
    modelo: '{"item":{"title":"","date":"","time":"","notes":""}}',
  },
  remedio: {
    nome: "um remédio a tomar (receita, bula, caixa do remédio ou mensagem do médico)",
    campos: [
      '- "title": o nome do remédio com a concentração (ex.: "Amoxicilina 500 mg").',
      '- "dose": quanto tomar de cada vez (ex.: "1 comprimido", "10 gotas"), ou "".',
      '- "times": os horários HH:MM (24 h); "de 8 em 8 horas" vira ["06:00","14:00","22:00"], "2 vezes ao dia" vira ["08:00","20:00"]; [] se não estiver escrito.',
      '- "date": quando começa, AAAA-MM-DD, ou "" (hoje).',
      '- "days": por quantos dias tomar (ex.: 7), ou 0 se for de uso contínuo ou não estiver escrito.',
      '- "valid_until": até quando a receita vale, AAAA-MM-DD, ou "" se não estiver escrito.',
      '- "notes": como tomar (em jejum, depois do almoço), curto, ou "".',
    ],
    modelo: '{"item":{"title":"","dose":"","times":[],"date":"","days":0,"valid_until":"","notes":""}}',
  },
  conta: {
    nome: "uma conta a pagar (boleto, fatura, cobrança ou mensagem de cobrança)",
    campos: [
      '- "title": de que é a conta, curto (ex.: "Conta de luz", "Internet").',
      '- "value": o valor em reais, número com ponto (ex.: 123.45), ou 0 se não estiver escrito.',
      '- "date": o vencimento, AAAA-MM-DD, ou "".',
      '- "repeat": "monthly" se for mensal (luz, água, internet, aluguel), "yearly" se for anual, senão "".',
      '- "notes": detalhes úteis (código, referência), curto, ou "".',
    ],
    modelo: '{"item":{"title":"","value":0,"date":"","repeat":"","notes":""}}',
  },
  rotina: {
    nome: "uma rotina da casa (algo que se repete: regar as plantas, tirar o lixo)",
    campos: [
      '- "title": o que fazer, curto (ex.: "Regar as plantas").',
      '- "time": o horário HH:MM (24 h), ou "" se for a qualquer hora.',
      '- "period": "manha", "tarde" ou "noite" se estiver escrito a parte do dia e não o horário, senão "".',
      '- "repeat": "daily" (todo dia), "weekly" (em dias da semana), "monthly" (todo mês) ou "" se não estiver escrito.',
      '- "weekdays": com "weekly", os dias da semana, de 0 (domingo) a 6 (sábado); senão [].',
      '- "date": quando começa, AAAA-MM-DD, ou "" (hoje).',
      '- "notes": detalhes úteis, curto, ou "".',
    ],
    modelo: '{"item":{"title":"","time":"","period":"","repeat":"","weekdays":[],"date":"","notes":""}}',
  },
  manutencao: {
    nome: "uma manutenção da casa (trocar o filtro, revisar o ar-condicionado, dedetizar)",
    campos: [
      '- "title": o que fazer, curto (ex.: "Trocar o filtro de água").',
      '- "every_n" e "every_unit": de quanto em quanto tempo ("dias", "semanas", "meses" ou "anos"), ex.: 6 e "meses"; 0 e "" se não estiver escrito.',
      '- "last": quando foi feita pela última vez, AAAA-MM-DD, ou "".',
      '- "warranty_until": até quando vale a garantia, AAAA-MM-DD, ou "" se não estiver escrito.',
      // O modelo da peça, nunca o número de série nem o IMEI
      '- "notes": detalhes úteis (o modelo da peça, sem número de série nem IMEI; quem faz), curto, ou "".',
    ],
    modelo: '{"item":{"title":"","every_n":0,"every_unit":"","last":"","warranty_until":"","notes":""}}',
  },
  // A caderneta (Mais › Família › Vacinas): o id de cada dose é o do services/vaccine-rules.js
  caderneta: {
    nome: "as doses já aplicadas numa caderneta de vacinação (de uma pessoa ou de um pet)",
    inicio: "Devolva todas as doses que têm a data da aplicação escrita ou carimbada:",
    campos: [
      `- "doses": as que estão nesta lista, com o "id" dela e a "data" AAAA-MM-DD: ${toRead().map(([id, name]) => `${id} = ${name}`).join("; ")}.`,
      '- Nomes antigos: "Tetravalente", "Pentavalente" ou "DTP/Hib" nas 3 primeiras doses são a Penta; "Sabin", "VOP" ou "Pólio" são a Poliomielite; "Tetraviral" conta como a 2ª dose da Tríplice viral e a 1ª da Varicela; "dTpa" ou "Dupla adulto" são a dt. A que se repete (dt, gripe, covid60, raiva) entra uma vez para cada data.',
      '- "outras": as que não estão na lista, com "nome" e "data" (nos pets, V8, V10, V4, gripe canina…).',
      "- A data marcada a lápis ou como próxima dose não é uma dose aplicada: deixe de fora. O que não der para ler com certeza, também.",
      "- Não devolva o nome da pessoa, o número do cartão, o lote nem o nome de quem aplicou.",
    ],
    modelo: '{"item":{"doses":[{"id":"","data":""}],"outras":[{"nome":"","data":""}]}}',
  },
};

export function itemInstructions({ tipo: kind, text, images, now = new Date(), tz = "" }) {
  const t = KINDS[kind];
  const source = images ? (images > 1 ? "estas fotos" : "esta foto") : "a mensagem abaixo";
  const today = `${WEEKDAYS[now.getDay()]}, ${pad(now.getDate())}/${pad(now.getMonth() + 1)}/${now.getFullYear()}, ${pad(now.getHours())}:${pad(now.getMinutes())}`;
  return [
    `Leia ${source} e encontre ${t.nome} para colocar no CronologIA.`,
    `Hoje é ${today}${tz ? ` (fuso ${tz})` : ""}. Use isso para entender "amanhã", "quinta", "dia 5". Se o ano não estiver escrito, use a próxima ocorrência a partir de hoje.`,
    t.inicio || "Devolva um item só, o principal, em português do Brasil:",
    ...t.campos,
    'Regras: não invente nada; o que não estiver escrito fica vazio. Sem nada assim, devolva {"item":null}.',
    PRIVACY,
    "Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:",
    t.modelo,
    text ? `\nMensagem:\n"""\n${text.slice(0, MESSAGE_LETTERS)}\n"""` : "",
  ]
    .filter(Boolean)
    .join("\n");
}

// O que a IA nunca devolve, e o que sai da resposta
export const PRIVACY =
  "Nunca extraia nem devolva número de série, IMEI, telefone, CPF, número de cartão ou de conta bancária, nem a linha digitável inteira de um boleto (uma referência curta pode).";
/** Tira da resposta o número de série ou IMEI dito como tal (com um algarismo: «a série Friends» é um nome) e as sequências de 8 dígitos ou mais
    (CPF, cartão, telefone, a linha do boleto). */
// uma data fica, e um período também («01/12/2026 - 31/12/2026», «2026/2027»)
const DATA_NUM = /^(\d{4}-\d{2}-\d{2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|(19|20)\d{2}([/-](19|20)\d{2})?)$/;
const onlyDates = (s) => s.trim().split(/\s+(?:-\s+)?/).every((x) => DATA_NUM.test(x));
export function stripNumbers(s) {
  return String(s || "")
    .replace(/\b(?:n[úu]mero de s[ée]rie|n[º°o]\.?\s*de\s+s[ée]rie|s[ée]rie|serial|s\/n|sn|imei)\s*(?:n[ºo°.]*\s*)?[:#-]?\s*(?=[A-Z./-]*\d)[A-Z0-9][A-Z0-9./-]{3,}/gi, "")
    .replace(/[+(]?\d[\d\s.()/-]{6,}\d/g, (m) => (onlyDates(m) || (m.match(/\d/g) || []).length < 8 ? m : ""))
    .replace(/\s{2,}/g, " ")
    .replace(/\s+([,.;])/g, "$1")
    .replace(/[\s,;:-]+$/, "")
    .trim();
}
const PARTS = ["manha", "tarde", "noite"];
const UNITS = ["dias", "semanas", "meses", "anos"];
const integer = (v, max) => {
  const n = Math.round(Number(v));
  return Number.isFinite(n) && n > 0 ? Math.min(n, max) : 0;
};

/** {doses: [{id, data}], outras: [{nome, data}]} da caderneta lida; só as da lista e as datas que já passaram; null sem nenhuma. */
function cleanBooklet(e) {
  const today = new Date();
  const until = `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`;
  const itemList = (l) => (Array.isArray(l) ? l : []).filter((x) => x && typeof x === "object").map((x) => ({ ...x, data: normDate(x.data) })).filter((x) => x.data && x.data <= until);
  const single = (l, key) => l.filter((x, i) => l.findIndex((y) => key(y) === key(x)) === i);
  const doses = single(itemList(e.doses).filter((x) => known(x.id)).map(({ id, data }) => ({ id, data })), (x) => `${x.id} ${x.data}`).slice(0, MAX_EVENTS);
  const otherOnes = single(itemList(e.outras).map(({ nome: name, data }) => ({ nome: stripNumbers(str(name, NAME)), data })).filter((x) => x.nome), (x) => `${x.nome} ${x.data}`).slice(0, MAX_EVENTS);
  return doses.length || otherOnes.length ? { doses, outras: otherOnes } : null;
}

/** The events of every part, once each: the same one can be in two photos. */
export function joinEvents(parts) {
  const seen = new Set();
  return parts.flat().filter((e) => {
    const key = `${foldText(e.title)}|${e.date}|${e.start}`;
    return !seen.has(key) && seen.add(key);
  });
}
/** One item read in parts: the first part that says each field wins, and the lists add up. */
export function joinItems(parts) {
  const items = parts.filter(Boolean);
  if (!items.length) return null;
  const all = { ...items[0] };
  for (const item of items.slice(1))
    for (const [k, v] of Object.entries(item)) {
      if (Array.isArray(v)) all[k] = [...new Map([...(all[k] || []), ...v].map((x) => [JSON.stringify(x), x])).values()];
      else if (!all[k] && v) all[k] = v;
    }
  return all;
}

/** The item the AI read, only with the fields of that kind, each one checked; null without a title. */
export function cleanItem(raw, kind) {
  const parsed = extractJson(raw);
  let e = parsed && typeof parsed === "object" && !Array.isArray(parsed) && "item" in parsed ? parsed.item : parsed;
  if (Array.isArray(e)) e = e[0];
  if (!e || typeof e !== "object" || !KINDS[kind]) return null;
  if (kind === "caderneta") return cleanBooklet(e);
  const title = stripNumbers(str(e.title || e.name, 200));
  if (!title) return null;
  const notes = stripNumbers(str(e.notes || e.description, 2000));
  if (kind === "tarefa") return { title, date: normDate(e.date), time: normTime(e.time), notes };
  if (kind === "remedio") {
    const times = [...new Set((Array.isArray(e.times) ? e.times : []).map(normTime).filter(Boolean))].sort();
    return { title, dose: stripNumbers(str(e.dose, 120)), times, date: normDate(e.date), days: integer(e.days, 3_650), valid_until: normDate(e.valid_until), notes };
  }
  if (kind === "conta") {
    // o número, ou o texto como está na conta: «R$ 1.250,00»
    const value = typeof e.value === "string" ? parseMoney(e.value) : Math.round((Number(e.value) || 0) * 100) / 100;
    return { title, value: value > 0 ? value : 0, date: normDate(e.date), repeat: ["monthly", "yearly"].includes(e.repeat) ? e.repeat : "", notes };
  }
  if (kind === "rotina") {
    const repeat = ["daily", "weekly", "monthly"].includes(e.repeat) ? e.repeat : "";
    const weekdays = repeat === "weekly" ? [...new Set((Array.isArray(e.weekdays) ? e.weekdays : []).map(Number).filter((d) => Number.isInteger(d) && d >= 0 && d <= 6))].sort() : [];
    const time = normTime(e.time);
    return { title, time, period: !time && PARTS.includes(e.period) ? e.period : "", repeat, weekdays, date: normDate(e.date), notes };
  }
  const n = integer(e.every_n, 999);
  const unit = UNITS.includes(e.every_unit) ? e.every_unit : "";
  return { title, every_n: n && unit ? n : 0, every_unit: n && unit ? unit : "", last: normDate(e.last), warranty_until: normDate(e.warranty_until), notes };
}

export class AI extends AiBase {
  /** selectedSearch: a IA de pesquisar na internet (a bula dos remédios). */
  constructor({ selectedSearch, ...more }) {
    // Resposta fora do formato que é código não aparece na Conversa
    const noCode = (out) => replyOf(out).replace(/^\s*(?:[{[]|```)[\s\S]*$/, "");
    super({ ...more, app: { nome: "CronologIA", chave: "cronologia" }, tarefa: task, conversa: { CHAT_STRUCTURE, cleanChat, chatInstructions, parseChatActions, replyOf: noCode } });
    this.selectedSearch = selectedSearch || (() => "");
  }

  _entity({ central, pesquisar: doResearch, ...e }) {
    return { ...super._entity(e), ...(central ? { central: true } : {}), ...(doResearch ? { pesquisar: true } : {}) };
  }
  _statusBase() {
    return { selected_search: this.selectedSearch(), agents: [] };
  }
  async _statusBefore(states) {
    return { agents: await this.agents(states) };
  }
  async _statusAfter(out, text, ents) {
    try {
      const web = await this.resolveSearch(ents, out.agents);
      if (web.id !== text.id) out.search = { id: web.id, name: web.name };
    } catch (err) {
      if (out.selected_search && !out.reason) out.reason = err.message;
    }
  }

  /** Assistentes de conversa do Home Assistant (conversation.*, para "Para pesquisar na internet"). */
  async agents(statesList) {
    const states = statesList || (await this.ha.send({ type: "get_states" }, 15000));
    return states
      .filter((s) => s.entity_id.startsWith("conversation.") && s.entity_id !== "conversation.home_assistant")
      .map((s) => ({
        id: s.entity_id,
        name: s.attributes.friendly_name || s.entity_id,
        available: s.state !== "unavailable",
      }))
      .sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  }

  /** IA Para pesquisar na internet (bula / informações médicas). Vazia: a de conversar. */
  async resolveSearch(list, agentsList) {
    const chosen = this.selectedSearch();
    const sel = chosen || this.selected();
    if (isCentral(sel)) {
      const c = this.centrais().find((x) => x.id === sel);
      if (!c) throw coded("gone", hubLeft(sel));
      if (!c.pesquisar) {
        if (chosen) throw coded("gone", hubLeft(sel));
        throw coded("no_web", `Para o ${c.name} pesquisar na internet, atualize o CorrerIA. Ou escolha a IA Para pesquisar na internet em Mais › Configurações › Integrações.`);
      }
      return c;
    }
    if (sel && sel.startsWith("conversation.")) {
      const ags = agentsList || (await this.agents());
      const a = ags.find((x) => x.id === sel);
      if (!a) throw coded("gone", "A IA escolhida para pesquisar não está mais no Home Assistant. Escolha outra em Mais › Configurações › Integrações.");
      if (!a.available) throw coded("unavailable", `${a.name} está indisponível no Home Assistant.`);
      return a;
    }
    return this.resolve(false, list);
  }

  /**
   * `tipo`: one item of that kind ({item}) instead of the events ({events}). `kind`: what it is in Uso da IA when it is not the Colar mensagem nor
   * the photos of the screen: "anexo" (Ler com a IA of an attachment) or "arquivo" (the cronologia_ler_arquivo of the CorrerIA).
   */
  async extract({ text, images, tipo: category, kind }) {
    images = Array.isArray(images) ? images : [];
    text = typeof text === "string" ? text.trim() : "";
    if (category != null && !KINDS[category]) throw coded("bad_kind", "Tipo inválido: use tarefa, remedio, conta, rotina, manutencao ou caderneta.");
    if (!text && !images.length) return category ? { item: null, provider: null } : { events: [], provider: null };
    const entity = await this._para(images.length);
    kind = kind || (category === "caderneta" ? "caderneta" : images.length ? "fotos" : "mensagem");
    const readPart = ({ texto: part, fotos: photos }) => {
      const asks = { text: part, images: photos.length, now: new Date(), tz: process.env.TZ || "" };
      const prompt = materialOnly(category ? itemInstructions({ ...asks, tipo: category }) : instructions(asks));
      // No "structure": the answer comes as JSON text, like in the other apps (the PDF too)
      const files = photos.map((img) => ({ data: img.data, mime: MIMES[img.mime] ? img.mime : "image/jpeg" }));
      return this._request({ entity, kind, prompt, files }, (raw) => (category ? cleanItem(raw, category) : cleanEvents(raw)));
    };
    const { partes: parts, resto: rest, fotosResto: photosLeft } = await readInParts({ texto: text, fotos: images }, readPart);
    return {
      ...(category ? { item: joinItems(parts) } : { events: joinEvents(parts) }), provider: entity.name, entity: entity.id,
      ...(rest ? { resto: rest } : {}), ...(photosLeft ? { fotos_resto: photosLeft } : {}), // the AI stopped halfway: the screen offers the rest
    };
  }

  /**
   * Informações médicas de um remédio, levando em conta quem toma (perfil e idade), a dose e os horários do dia. O nome e o nascimento nunca vão à IA
   * (medicine-info.js). Contado em Uso da IA como "sugestao".
   */
  async medInfo(raw) {
    const ctx = cleanMedCtx(raw);
    if (!this.ha.ready) throw coded("no_ai", "Sem conexão com o Home Assistant.");
    const entity = await this.resolveSearch();
    return this._request({ entity, kind: "sugestao", prompt: materialOnly(medInfoInstructions(ctx)), pesquisar: true }, (out) => {
      const info = cleanMedInfo(out);
      if (!info) throw coded("formato", "Não reconheci esse remédio. Confira o nome e tente de novo.");
      return { info, provider: entity.name, entity: entity.id };
    });
  }
}

// A agenda do Outlook (Microsoft Graph), com as regras da calendar.js: ler e gravar lá. Quem guarda a cópia é a external.js.
//   https://learn.microsoft.com/graph/api/resources/event e …/graph/api/calendar-list-calendarview (as vezes já contadas, até 1000 por página)
//   https://learn.microsoft.com/graph/outlook-schedule-recurring-events (as repetições que o Outlook aceita)
// Só a agenda principal tem o «o que mudou desde a última vez» (event-delta): aqui, de 5 em 5 minutos vão só as marcas dos dias perto de hoje,
// e a leitura inteira quando uma delas mudou ou passou uma hora. As horas vêm em UTC, que é como o Graph responde sem pedir outra coisa.
import crypto from "node:crypto";
import { Agenda, INVALIDO, NAO_ACHEI, chaveDe, ehDia, escrever, limpo, parede, recusa } from "./calendar.js";
import { SEM_NOME, diferenca, fuso, instante, nada, vezDe } from "./google.js";
import { lerRegra, vezes } from "./recurrence.js";

const DIA = 86400000, HORA = 3600000, ANTES = 730 * DIA, DEPOIS = 800 * DIA;
const SO_LA = "Este compromisso repete de um jeito que só o Outlook muda: mude a hora e a repetição lá.";
const CAMPOS = "id,type,seriesMasterId,originalStart,subject,body,location,start,end,isAllDay,isCancelled,responseStatus";
const TEXTO = { prefer: 'outlook.body-content-type="text"' }; // sem isto, a descrição vem com as marcas de página
const DIAS = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"], NOS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"];
const QUAL = { 1: "first", 2: "second", 3: "third", 4: "fourth", "-1": "last" };
// os nomes do Windows, que o Exchange sempre conhece (a lista dele da IANA só tem São Paulo); um fuso de fora do Brasil vai com o nome da IANA
const WINDOWS = {
  "America/Sao_Paulo": "E. South America Standard Time", "America/Bahia": "Bahia Standard Time", "America/Araguaina": "Tocantins Standard Time",
  "America/Fortaleza": "SA Eastern Standard Time", "America/Recife": "SA Eastern Standard Time", "America/Maceio": "SA Eastern Standard Time", "America/Belem": "SA Eastern Standard Time",
  "America/Santarem": "SA Eastern Standard Time", "America/Manaus": "SA Western Standard Time", "America/Porto_Velho": "SA Western Standard Time", "America/Boa_Vista": "SA Western Standard Time",
  "America/Cuiaba": "Central Brazilian Standard Time", "America/Campo_Grande": "Central Brazilian Standard Time", "America/Rio_Branco": "SA Pacific Standard Time",
  "America/Noronha": "UTC-02",
};

// ---- a repetição: a regra daqui (RRULE) e a de lá (patternedRecurrence)
const naoAceita = () => recusa(INVALIDO, "O Outlook não aceita esta repetição. Escolha outra.");

/** O dia do mês que a regra diz: o 31 do Outlook é o último dia nos meses curtos, como o «28, 29, 30 ou 31, o último que houver» do CronologIA. */
function diaDoMes(r, doInicio) {
  const l = r.doMes.slice().sort((a, b) => a - b), ultimo = r.pos.length === 1 && r.pos[0] === -1;
  if (!l.length && !r.pos.length) return doInicio;
  if (l.length === 1 && l[0] === -1 && (ultimo || !r.pos.length)) return 31;
  if (l.length === 1 && l[0] > 0 && !r.pos.length) return l[0];
  if (ultimo && l.length > 1 && l.every((d, i) => d === 28 + i)) return l.at(-1);
  throw naoAceita();
}

export function paraLa(regra, inicio) {
  const r = lerRegra(regra), dia = parede(inicio), p = { interval: r.cada }, semana = r.dias.map((d) => DIAS[d.d]);
  if (r.freq === "DAILY" || r.freq === "WEEKLY") {
    if (r.doMes.length || r.meses.length || r.pos.length || (r.freq === "DAILY" && semana.length && r.cada > 1)) throw naoAceita();
    if (r.freq === "DAILY" && !semana.length) p.type = "daily";
    else Object.assign(p, { type: "weekly", daysOfWeek: semana.length ? semana : [DIAS[dia.getUTCDay()]], firstDayOfWeek: DIAS[r.semana] });
  } else {
    if (r.meses.length > (r.freq === "YEARLY" ? 1 : 0)) throw naoAceita();
    if (r.dias.length) { // «a segunda terça», «o último dia útil»
      const n = r.dias.every((d) => d.n) ? (r.dias.length === 1 && !r.pos.length ? r.dias[0].n : 0) : r.dias.some((d) => d.n) || r.pos.length !== 1 ? 0 : r.pos[0];
      if (!QUAL[n] || r.doMes.length || (r.freq === "YEARLY" && !r.meses.length)) throw naoAceita();
      Object.assign(p, { type: "relativeMonthly", daysOfWeek: semana, index: QUAL[n] });
    } else Object.assign(p, { type: "absoluteMonthly", dayOfMonth: diaDoMes(r, dia.getUTCDate()) });
    if (r.freq === "YEARLY") Object.assign(p, { type: p.type.replace("Monthly", "Yearly"), month: r.meses[0] || dia.getUTCMonth() + 1 });
  }
  // o fim daqui tem hora («até as 18:59 do dia 25»); o de lá é o último dia que ainda tem
  const range = { startDate: inicio.slice(0, 10), recurrenceTimeZone: fusoLa(), type: "noEnd" };
  if (r.vezes) Object.assign(range, { type: "numbered", numberOfOccurrences: r.vezes });
  else if (r.ate) Object.assign(range, { type: "endDate", endDate: escrever(new Date(r.ate - (dia % DIA)), true) });
  return { pattern: p, range };
}

export function paraCa({ pattern: p, range: r }, inicio) {
  const dia = parede(inicio), semana = (p.daysOfWeek || []).map((d) => NOS[DIAS.indexOf(d.toLowerCase())]), tipo = p.type.toLowerCase(), l = [];
  const freq = tipo === "daily" ? "DAILY" : tipo === "weekly" ? "WEEKLY" : tipo.endsWith("yearly") ? "YEARLY" : "MONTHLY", d = p.dayOfMonth;
  l.push(`FREQ=${freq}`);
  if (p.interval > 1) l.push(`INTERVAL=${p.interval}`);
  if (freq === "WEEKLY") {
    l.push(`BYDAY=${semana.join(",")}`);
    if (p.interval > 1) l.push(`WKST=${NOS[Math.max(0, DIAS.indexOf(String(p.firstDayOfWeek).toLowerCase()))]}`);
  }
  if (tipo.startsWith("relative")) {
    const n = Object.keys(QUAL).find((k) => QUAL[k] === String(p.index || "first").toLowerCase());
    if (freq === "YEARLY") l.push(`BYMONTH=${p.month}`);
    l.push(...(semana.length === 1 ? [`BYDAY=${n}${semana[0]}`] : [`BYDAY=${semana.join(",")}`, `BYSETPOS=${n}`]));
  } else if (tipo.startsWith("absolute") && (d > 28 || d !== dia.getUTCDate() || (p.month && p.month !== dia.getUTCMonth() + 1))) {
    if (freq === "YEARLY") l.push(`BYMONTH=${p.month}`);
    l.push(...(d > 28 ? [`BYMONTHDAY=${[28, 29, 30, 31].filter((x) => x <= d)}`, "BYSETPOS=-1"] : [`BYMONTHDAY=${d}`]));
  }
  if (r.type === "numbered") l.push(`COUNT=${r.numberOfOccurrences}`);
  if (r.type === "endDate") l.push(`UNTIL=${chaveDe(ehDia(inicio) ? r.endDate : `${r.endDate}T23:59:59`)}`);
  return l.join(";");
}

// ---- um compromisso
const fusoLa = () => WINDOWS[fuso()] || fuso();
const semSegundos = (p) => p.dateTime.slice(0, 19);
/** A hora que veio (UTC) na da casa. O dia todo vem à meia-noite, sem fuso; com hora, é a meia-noite de quem criou. */
const ponto = (p, dia) => (dia && semSegundos(p).endsWith("T00:00:00") ? p.dateTime.slice(0, 10) : escrever(parede(`${semSegundos(p)}Z`), dia));
const guardado = (e) => ({
  inicio: ponto(e.start, e.isAllDay), fim: ponto(e.end, e.isAllDay), summary: e.subject || SEM_NOME,
  description: String((e.body || {}).content || "").replace(/\r\n?/g, "\n").trim(), location: (e.location || {}).displayName || "",
});
const naoMostra = (e) => e.isCancelled || (e.responseStatus || {}).response === "declined";
/** De que vez da série é: a mudada diz a hora que tinha (originalStart, em UTC). */
const chaveDaVez = (x, dia) => chaveDe(ponto(x.type === "exception" && x.originalStart ? { dateTime: x.originalStart } : x.start, dia));

const horario = (e) => {
  const dia = ehDia(e.inicio), p = (t) => ({ dateTime: dia ? `${t}T00:00:00` : t, timeZone: fusoLa() });
  return { isAllDay: dia, start: p(e.inicio), end: p(e.fim) };
};
const textosLa = (t) => ({
  ...(t.summary === undefined ? {} : { subject: t.summary }),
  ...(t.description === undefined ? {} : { body: { contentType: "text", content: t.description } }),
  ...(t.location === undefined ? {} : { location: { displayName: t.location } }),
});
const corpo = (m, e) => ({ ...textosLa(m.textos), ...(m.hora ? horario(e) : {}) });
const inteiro = (e) => ({ ...textosLa({ summary: e.summary, description: e.description || "", location: e.location || "" }), ...horario(e), ...(e.rrule ? { recurrence: paraLa(e.rrule, e.inicio) } : {}) });

const daAgenda = (c) => `${c.base}/me/calendars/${encodeURIComponent(c.la)}`;
const doEvento = (c, uid) => `${c.base}/me/events/${encodeURIComponent(uid)}`;
const janela = (de, ate) => ({ startDateTime: new Date(de).toISOString(), endDateTime: new Date(ate).toISOString() });
const copiaDe = (uid, e) => new Agenda({ [uid]: structuredClone(e) });
const jaSaiu = (e) => {
  if (e.codigo !== NAO_ACHEI) throw e;
};

async function todas(c, url, q) {
  const l = [];
  for (let u = `${url}?${new URLSearchParams(q)}`; u; ) {
    const d = await c.pedir("GET", u, undefined, { cab: TEXTO });
    l.push(...(d.value || []));
    u = d["@odata.nextLink"];
    if (u && !u.startsWith(`${c.base}/`)) throw recusa(INVALIDO, "O Outlook respondeu de um jeito que não entendi."); // o acesso só vai para o Graph
  }
  return l;
}
const instancias = (c, uid, de, ate) => todas(c, `${doEvento(c, uid)}/instances`, { ...janela(de, ate), $top: 250, $select: CAMPOS });

/** A vez de uma série, lá: o id dela. */
async function acha(c, uid, e, k) {
  if (e.mudadas && e.mudadas[k] && e.mudadas[k].la) return e.mudadas[k].la;
  const d = +instante(c.dentro.desta(e, k).inicio), dia = ehDia(e.inicio);
  const x = (await instancias(c, uid, d - DIA, d + 2 * DIA)).find((y) => chaveDaVez(y, dia) === k);
  if (!x) throw recusa(NAO_ACHEI, "Esta vez do compromisso não existe mais.");
  return x.id;
}

/** Os dias tirados e os mudados à mão: quando a repetição ou a hora da série muda, o Outlook pode trazer de volta como eram. Deixa como na cópia. */
async function refaz(c, uid, e) {
  const fora = new Set(e.fora || []), mudadas = e.mudadas || {}, dia = ehDia(e.inicio);
  if (!e.rrule || !(fora.size + Object.keys(mudadas).length)) return;
  for (const x of await instancias(c, uid, c.agora - ANTES, c.agora + DEPOIS)) {
    const k = chaveDaVez(x, dia), m = Object.hasOwn(mudadas, k) ? mudadas[k] : null;
    if (fora.has(k)) await c.pedir("DELETE", doEvento(c, x.id)).catch(jaSaiu);
    if (!m || fora.has(k)) continue;
    m.la = x.id;
    const dif = { ...diferenca(m, guardado(x)), regra: false };
    if (!nada(dif)) await c.pedir("PATCH", doEvento(c, x.id), corpo(dif, m)).catch((erro) => c.log(`Outlook: um dia mudado voltou para a hora da série: ${erro.message}`));
  }
}

/** Cria e devolve o id. O transactionId faz o Outlook não criar dois quando o pedido se repete. */
async function por(c, o, mais = {}) {
  const transactionId = crypto.randomUUID();
  try {
    return (await c.pedir("POST", `${daAgenda(c)}/events`, { ...inteiro(o), ...mais, transactionId }, { repete: true })).id;
  } catch (e) {
    if (e.mudo) e.message = "O Outlook não respondeu. Veja se o compromisso entrou na agenda antes de criar de novo.";
    if (e.status !== 409) throw e;
    const d = +instante(o.inicio), x = (await todas(c, `${daAgenda(c)}/calendarView`, { ...janela(d - DIA, d + 40 * DIA), $top: 250, $select: "id,seriesMasterId,transactionId" })).find((y) => y.transactionId === transactionId);
    if (!x) throw e;
    return x.seriesMasterId || x.id; // o primeiro pedido tinha chegado
  }
}

// o que a parte nova de uma série leva da antiga, além do que os apps mostram
const LEVA = ["attendees", "categories", "importance", "isReminderOn", "reminderMinutesBeforeStart", "sensitivity", "showAs"];

export const agendaOutlook = {
  /** null: nada mudou perto de hoje, e a leitura inteira é de menos de uma hora. */
  async ler(c) {
    const hoje = Math.floor(c.agora / DIA) * DIA, perto = await todas(c, `${daAgenda(c)}/calendarView`, { ...janela(hoje - 7 * DIA, hoje + 60 * DIA), $top: 500, $select: "id,changeKey,subject,start,end" });
    const marca = crypto.createHash("sha256").update(JSON.stringify(perto.map((e) => [e.id, e.changeKey, e.subject, e.start, e.end]))).digest("base64");
    if (!c.duvida && c.d.marca === marca && c.agora - c.d.inteira < HORA) return null;
    const de = c.agora - ANTES, ate = c.agora + DEPOIS, eventos = {}, series = new Map();
    for (const x of await todas(c, `${daAgenda(c)}/calendarView`, { ...janela(de, ate), $top: 250, $select: CAMPOS })) {
      if (!x.seriesMasterId) {
        if (!naoMostra(x)) eventos[x.id] = guardado(x);
      } else series.set(x.seriesMasterId, [...(series.get(x.seriesMasterId) || []), x]);
    }
    await Promise.all([...series].map(async ([uid, l]) => {
      const m = await c.pedir("GET", `${doEvento(c, uid)}?${new URLSearchParams({ $select: `${CAMPOS},recurrence` })}`, undefined, { cab: TEXTO }).catch(jaSaiu);
      if (m && m.recurrence && !naoMostra(m)) eventos[uid] = this._serie(m, l, de, ate);
    }));
    return { eventos, marca, inteira: c.agora, tudo: true };
  },

  /** A série como a calendar.js guarda: a regra, o que foi tirado e o que mudou. so: quando a regra, aqui, daria outros dias, valem os que vieram. */
  _serie(m, l, de, ate) {
    const e = guardado(m), dia = ehDia(e.inicio), vieram = new Set(), porRegra = new Set();
    Object.assign(e, { rrule: paraCa(m.recurrence, e.inicio), fora: [], mudadas: {} });
    for (const x of l) {
      if (naoMostra(x)) continue;
      const k = chaveDaVez(x, dia);
      if (x.type === "exception") e.mudadas[k] = { ...guardado(x), la: x.id };
      else vieram.add(k);
    }
    const a = parede(new Date(de).toISOString()), b = parede(new Date(ate).toISOString());
    for (const v of vezes(parede(e.inicio), e.rrule, +b)) if (+v >= +a) porRegra.add(chaveDe(escrever(v, dia)));
    if ([...vieram].every((k) => porRegra.has(k))) e.fora = [...porRegra].filter((k) => !vieram.has(k) && !Object.hasOwn(e.mudadas, k));
    else e.so = [...vieram].sort();
    return e;
  },

  async criar(c, ev) {
    const o = limpo(ev, true), id = await por(c, o);
    c.reler = !!o.rrule;
    return c.dentro.criar(ev, id);
  },

  async mudar(c, uid, ev, chave, dali) {
    const novo = limpo(ev, false), ag = c.dentro, e = ag._um(uid);
    if (chave) {
      const { chave: k, quando } = ag._vez(uid, chave);
      if (!dali) {
        const m = { ...diferenca(novo, vezDe(ag, e, k)), regra: false };
        if (nada(m)) return uid;
        const la = await acha(c, uid, e, k);
        await c.pedir("PATCH", doEvento(c, la), corpo(m, novo));
        ag.mudar(uid, ev, k);
        e.mudadas[k].la = la;
        return uid;
      }
      if (+quando > +parede(e.inicio)) return this._dali(c, uid, ev, k);
    }
    const m = diferenca(novo, e);
    if (nada(m)) return uid;
    if (e.so && (m.hora || m.regra)) throw recusa("not_supported", SO_LA);
    const cl = copiaDe(uid, e);
    cl.mudar(uid, ev);
    const depois = cl.eventos[uid], serie = !!(e.rrule || depois.rrule), outra = serie && (m.hora || m.regra);
    await c.pedir("PATCH", doEvento(c, uid), { ...corpo(m, depois), ...(outra ? { recurrence: depois.rrule ? paraLa(depois.rrule, depois.inicio) : null } : {}) });
    ag.eventos[uid] = depois;
    c.reler = serie;
    if (outra) await refaz(c, uid, depois);
    return uid;
  },

  /** Esta vez e as seguintes: uma série nova, e a de antes acaba na véspera. Se a de antes não aceitar o fim, a nova sai. */
  async _dali(c, uid, ev, k) {
    const ag = c.dentro, e = ag._um(uid);
    if (e.so) throw recusa("not_supported", SO_LA);
    const cl = copiaDe(uid, e), feito = cl.mudar(uid, ev, k, true), nova = cl.eventos[feito], velha = cl.eventos[uid];
    const la = await c.pedir("GET", doEvento(c, uid)), leva = Object.fromEntries(LEVA.filter((x) => la[x] !== undefined).map((x) => [x, la[x]]));
    if (nova.description === e.description && la.body) leva.body = la.body; // a que tem figura ou link continua com eles
    const id = await por(c, nova, leva);
    try {
      await c.pedir("PATCH", doEvento(c, uid), { recurrence: paraLa(velha.rrule, velha.inicio) });
    } catch (x) {
      await c.pedir("DELETE", doEvento(c, id)).catch(() => {});
      throw x;
    }
    Object.assign(ag.eventos, { [uid]: velha, [id]: nova });
    c.reler = true;
    await refaz(c, uid, velha);
    for (const m of Object.values(nova.mudadas || {})) delete m.la; // o id era da série de antes
    await refaz(c, id, nova);
    return id;
  },

  async apagar(c, uid, chave, dali) {
    const ag = c.dentro, e = ag._um(uid);
    const tudo = () => c.pedir("DELETE", doEvento(c, uid)).catch(jaSaiu);
    if (!chave) return await tudo(), ag.apagar(uid);
    const { chave: k, quando } = ag._vez(uid, chave);
    if (dali) {
      if (+quando <= +parede(e.inicio)) return await tudo(), ag.apagar(uid);
      const cl = copiaDe(uid, e);
      cl.apagar(uid, k, true);
      const fica = cl.eventos[uid];
      await c.pedir("PATCH", doEvento(c, uid), { recurrence: paraLa(fica.rrule, fica.inicio) });
      ag.eventos[uid] = fica;
      c.reler = true;
      return void (await refaz(c, uid, fica));
    }
    await c.pedir("DELETE", doEvento(c, await acha(c, uid, e, k)));
    ag.apagar(uid, k);
    if (!Object.hasOwn(ag.eventos, uid)) await tudo(); // era a última
  },
};

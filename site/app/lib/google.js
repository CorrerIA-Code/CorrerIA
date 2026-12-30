// O Google Agenda e o Google Tasks, com as regras da calendar.js e da todo-list.js: ler o que mudou e gravar lá. Quem guarda a cópia é a external.js.
//   Agenda: https://developers.google.com/workspace/calendar/api/v3/reference e …/calendar/api/guides/sync, …/guides/recurringevents
//   Tasks:  https://developers.google.com/workspace/tasks/reference/rest (o prazo é só o dia: «the time portion of the timestamp is discarded»)
import crypto from "node:crypto";
import { Agenda, INVALIDO, NAO_ACHEI, chaveDe, comFuso, ehDia, escrever, limpo, parede, partes, recusa } from "./calendar.js";
import { lerRegra } from "./recurrence.js";

const DIA = 86400000;
export const SEM_NOME = "Sem título";
export const fuso = () => process.env.TZ || Intl.DateTimeFormat().resolvedOptions().timeZone;
export const instante = (texto) => new Date(comFuso(texto.length === 10 ? `${texto}T00:00:00` : texto));

// ---- o que é de qualquer agenda
/** Sem as etiquetas, também as que só aparecem depois de tirar outra («<<b>script>»). */
const semMarcas = (t, re = /<[^>]*>/g) => {
  for (let antes; antes !== t; ) [antes, t] = [t, t.replace(re, "")];
  return t;
};
/** O texto com as marcas de página que o Google põe na descrição → só o texto. */
export function semHTML(t) {
  if (!/<\/?(br|p|b|i|u|a|ul|ol|li|span|div|strong|em|html-blob)\b[^>]*>|&(nbsp|amp|lt|gt|quot|#39);/i.test(t)) return t;
  const letras = { nbsp: " ", amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'" };
  const s = t
    .replace(/<a\b[^>]*href="([^"]*)"[^>]*>([\s\S]*?)<\/a>/gi, (_, u, x) => (semMarcas(x).trim() === u ? u : `${x} (${u})`))
    .replace(/<br\s*\/?>|<\/(p|div|li|ul|ol)>/gi, "\n")
    .replace(/<li\b[^>]*>/gi, "• ");
  return semMarcas(s, /<\/?[a-z][^>]*>/gi)
    .replace(/&(nbsp|amp|lt|gt|quot|#39);/gi, (_, x) => letras[x.toLowerCase()])
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

const casas = new Map();
/** Um horário de outro lugar que anda junto com o da casa (nos últimos dois anos e nos próximos três). */
export function mesmoFuso(tz) {
  if (!tz || tz === fuso()) return true;
  if (!casas.has(tz)) {
    let igual = true;
    try {
      const f = new Intl.DateTimeFormat("en-US", { timeZone: tz, timeZoneName: "longOffset" }), ja = new Date();
      for (let m = -24; igual && m <= 36; m++) {
        const d = new Date(ja.getFullYear(), ja.getMonth() + m, 1, 12), x = /GMT(?:([+-])(\d\d):(\d\d))?/.exec(f.formatToParts(d).find((p) => p.type === "timeZoneName").value);
        igual = -d.getTimezoneOffset() === (x[1] ? (x[1] === "-" ? -1 : 1) * (Number(x[2]) * 60 + Number(x[3])) : 0);
      }
    } catch {
      igual = false;
    }
    casas.set(tz, igual);
  }
  return casas.get(tz);
}

/** Uma vez da série como está agora: a mudada, ou a da regra. */
export const vezDe = (ag, e, c) => ({ summary: e.summary, description: e.description, location: e.location, ...ag.desta(e, c), ...(e.mudadas || {})[c] });
/** A mesma repetição escrita de outro jeito (o fim em Greenwich, a ordem das partes) é a mesma. */
const semJeito = (regra) => {
  const r = lerRegra(regra);
  return r ? JSON.stringify([{ ...r, ate: r.ate && Math.floor(r.ate / DIA), semana: r.freq === "WEEKLY" && r.cada > 1 ? r.semana : 1 }, partes(regra).filter((p) => /^BY(WEEKNO|YEARDAY|HOUR|MINUTE|SECOND)=/.test(p))]) : regra || "";
};
const mesmaRegra = (a, b) => semJeito(a) === semJeito(b);
/** O que os apps mandaram e é diferente do que há: {textos: {campo: texto}, hora, regra}. */
export function diferenca(novo, era) {
  const textos = {};
  for (const k of ["summary", "description", "location"]) if (novo[k] !== undefined && novo[k] !== (era[k] || "")) textos[k] = novo[k];
  return { textos, hora: !!novo.inicio && (novo.inicio !== era.inicio || novo.fim !== era.fim), regra: novo.rrule !== undefined && !mesmaRegra(novo.rrule, era.rrule) };
}
export const nada = (m) => !m.hora && !m.regra && !Object.keys(m.textos).length;

// ---- Google Agenda
const CAMPOS = "nextPageToken,nextSyncToken,items(id,status,summary,description,location,start,end,recurrence,recurringEventId,originalStartTime,eventType,attendees(self,responseStatus))";
const SO_LA = "Este compromisso repete de um jeito que só o Google Agenda muda: mude a hora e a repetição lá.";
const ponto = (p) => p.date || escrever(parede(p.dateTime));
/** limpa: numa mudança, o dia todo que ganha hora (e o contrário) precisa tirar o que havia. */
const pontoLa = (t, limpa) => (ehDia(t) ? { date: t, ...(limpa ? { dateTime: null, timeZone: null } : {}) } : { dateTime: comFuso(t), timeZone: fuso(), ...(limpa ? { date: null } : {}) });
const recusado = (e) => (e.attendees || []).some((a) => a.self && a.responseStatus === "declined");
const naoMostra = (e) => e.eventType === "workingLocation" || recusado(e); // onde a pessoa trabalha no dia não é compromisso

/** As datas de uma linha EXDATE → as chaves das vezes. */
const chaves = (linha) => linha.slice(linha.indexOf(":") + 1).split(",").filter(Boolean)
  .map((d) => (d.endsWith("Z") ? chaveDe(escrever(parede(d.replace(/^(....)(..)(..)T(..)(..)(..)Z$/, "$1-$2-$3T$4:$5:$6Z")))) : d));

/** Um evento do Google → como a calendar.js guarda. */
function guardado(e) {
  const o = { inicio: ponto(e.start), fim: ponto(e.end), summary: e.summary || SEM_NOME, description: semHTML(e.description || ""), location: e.location || "" };
  if (!e.recurrence) return o;
  const regras = e.recurrence.filter((l) => /^RRULE/i.test(l)).map((l) => l.replace(/^RRULE:/i, "").toUpperCase()), rdate = e.recurrence.filter((l) => /^RDATE/i.test(l));
  o.rrule = regras[0] || "FREQ=DAILY;COUNT=1";
  o.fora = e.recurrence.filter((l) => /^EXDATE/i.test(l)).flatMap(chaves);
  o.mudadas = {};
  if (rdate.length) o.rdate = rdate;
  // o que a recurrence.js não segue: o Google conta as vezes, e valem as que ele disser
  if (regras.length !== 1 || /BY(WEEKNO|YEARDAY|HOUR|MINUTE|SECOND)=/.test(o.rrule) || !lerRegra(o.rrule) || rdate.length || (e.start.dateTime && !mesmoFuso(e.start.timeZone))) o.so = [];
  return o;
}

/** A regra como o Google quer: o fim (UNTIL) na hora de Greenwich, ou só a data no dia todo. */
function regraLa(regra, dia) {
  const r = lerRegra(regra);
  if (!r.ate) return `RRULE:${regra}`;
  const fim = escrever(new Date(r.ate), dia);
  return `RRULE:${partes(regra).map((p) => (/^UNTIL=/.test(p) ? `UNTIL=${chaveDe(dia ? fim : instante(fim).toISOString().slice(0, 19))}${dia ? "" : "Z"}` : p)).join(";")}`;
}
const foraLa = (fora, dia) => (fora && fora.length ? [`EXDATE;${dia ? "VALUE=DATE" : `TZID=${fuso()}`}:${fora.join(",")}`] : []);
const repeticao = (e) => (e.rrule ? [regraLa(e.rrule, ehDia(e.inicio)), ...foraLa(e.fora, ehDia(e.inicio)), ...(e.rdate || [])] : null);

const daAgenda = (c) => `${c.base}/calendar/${c.version("google_calendar")}/calendars/${encodeURIComponent(c.la)}/events`;
const doEvento = (c, uid) => `${daAgenda(c)}/${encodeURIComponent(uid)}`;

async function paginas(c, url, q) {
  const l = [];
  for (let pagina = ""; ; ) {
    const d = await c.pedir("GET", `${url}?${new URLSearchParams({ ...q, ...(pagina ? { pageToken: pagina } : {}) })}`);
    l.push(...(d.items || []));
    pagina = d.nextPageToken;
    if (!pagina) return { itens: l, marca: d.nextSyncToken || "" };
  }
}

/** Junta o que veio na cópia. Devolve false quando só uma leitura inteira resolve: uma série mudou, e as vezes dela podem ter mudado junto. */
function juntar(eventos, itens, inteira) {
  for (const e of itens.filter((x) => !x.recurringEventId)) {
    const havia = Object.hasOwn(eventos, e.id) ? eventos[e.id] : null;
    if (!inteira && (e.recurrence || (havia && havia.rrule && e.status !== "cancelled"))) return false;
    if (e.status === "cancelled" || naoMostra(e)) delete eventos[e.id];
    else eventos[e.id] = guardado(e);
  }
  for (const e of itens.filter((x) => x.recurringEventId)) {
    const dela = Object.hasOwn(eventos, e.recurringEventId) ? eventos[e.recurringEventId] : null, saiu = e.status === "cancelled" || naoMostra(e);
    if (!dela) { // chamaram só para esta vez: a série não está nesta agenda
      if (saiu) delete eventos[e.id];
      else eventos[e.id] = guardado(e);
      continue;
    }
    if (dela.so && !inteira) return false;
    const k = chaveDe(ponto(e.originalStartTime));
    dela.fora = (dela.fora || []).filter((x) => x !== k);
    dela.mudadas ||= {};
    delete dela.mudadas[k];
    if (saiu) dela.fora.push(k);
    else dela.mudadas[k] = { ...guardado(e), la: e.id };
  }
  return true;
}

/** As vezes que o Google conta de uma série, de um ano atrás a dois à frente. */
async function contadas(c, uid, e) {
  const { itens } = await paginas(c, `${doEvento(c, uid)}/instances`, { maxResults: 2500, maxAttendees: 1, timeMin: new Date(c.agora - 400 * DIA).toISOString(), timeMax: new Date(c.agora + 800 * DIA).toISOString() });
  const ag = new Agenda({ [uid]: e });
  Object.assign(e, { so: [], fora: [], mudadas: {} });
  for (const x of itens) {
    if (x.status === "cancelled" || naoMostra(x)) continue;
    const k = chaveDe(ponto(x.originalStartTime || x.start)), v = guardado(x);
    if (k.length === chaveDe(e.inicio).length && nada(diferenca(v, { ...e, ...ag.desta(e, k) }))) e.so.push(k);
    else e.mudadas[k] = { ...v, la: x.id };
  }
}

/** A vez de uma série, no Google: o id dela. Procura entre as vezes de perto, pela hora que ela tinha na regra. */
async function acha(c, uid, e, k) {
  if (e.mudadas && e.mudadas[k] && e.mudadas[k].la) return e.mudadas[k].la;
  const d = +instante(c.dentro.desta(e, k).inicio);
  const { itens } = await paginas(c, `${doEvento(c, uid)}/instances`, { maxResults: 250, maxAttendees: 1, timeMin: new Date(d - DIA).toISOString(), timeMax: new Date(d + 2 * DIA).toISOString() });
  const x = itens.find((y) => y.status !== "cancelled" && chaveDe(ponto(y.originalStartTime || y.start)) === k);
  if (!x) throw recusa(NAO_ACHEI, "Esta vez do compromisso não existe mais.");
  return x.id;
}

const copiaDe = (uid, e) => new Agenda({ [uid]: structuredClone(e) });
const corpo = (m, e, limpa) => ({ ...m.textos, ...(m.hora ? { start: pontoLa(e.inicio, limpa), end: pontoLa(e.fim, limpa) } : {}) });
const jaSaiu = (e) => {
  if (e.codigo !== NAO_ACHEI) throw e;
};
// o que a parte nova de uma série leva da antiga, além do que os apps mostram
const LEVA = ["colorId", "reminders", "visibility", "transparency", "attendees", "guestsCanInviteOthers", "guestsCanModify", "guestsCanSeeOtherGuests"];

export const agendaGoogle = {
  /** Só o que mudou desde a marca; inteira na primeira vez, uma vez por dia e quando o Google esquece a marca (410). null: nada mudou. */
  async ler(c) {
    const q = { maxResults: 2500, maxAttendees: 1, fields: CAMPOS };
    if (c.d.marca && c.agora - c.d.inteira < DIA) {
      try {
        const { itens, marca } = await paginas(c, daAgenda(c), { ...q, syncToken: c.d.marca });
        if (!itens.length) return void (c.d.marca = marca || c.d.marca);
        const eventos = structuredClone(c.d.eventos);
        if (juntar(eventos, itens, false)) return { eventos, marca, inteira: c.d.inteira };
      } catch (e) {
        if (e.status !== 410) throw e;
      }
    }
    const { itens, marca } = await paginas(c, daAgenda(c), { ...q, timeMin: new Date(c.agora - 730 * DIA).toISOString() }), eventos = {};
    juntar(eventos, itens, true);
    for (const [uid, e] of Object.entries(eventos)) if (e.so) await contadas(c, uid, e);
    return { eventos, marca, inteira: c.agora, tudo: true };
  },

  async criar(c, ev) {
    const o = limpo(ev, true), uid = crypto.randomUUID().replaceAll("-", ""); // o id é daqui: repetir o pedido não cria outro
    await c.pedir("POST", daAgenda(c), { id: uid, summary: o.summary, description: o.description, location: o.location, start: pontoLa(o.inicio), end: pontoLa(o.fim), ...(o.rrule ? { recurrence: repeticao(o) } : {}) }, { repete: true }).catch((e) => {
      if (e.status !== 409) throw e; // o primeiro pedido tinha chegado
    });
    return c.dentro.criar(ev, uid);
  },

  async mudar(c, uid, ev, chave, dali) {
    const novo = limpo(ev, false), ag = c.dentro, e = ag._um(uid);
    if (chave) {
      const { chave: k, quando } = ag._vez(uid, chave);
      if (!dali) {
        const m = { ...diferenca(novo, vezDe(ag, e, k)), regra: false };
        if (nada(m)) return uid;
        const la = await acha(c, uid, e, k);
        await c.pedir("PATCH", doEvento(c, la), corpo(m, novo, true));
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
    const depois = cl.eventos[uid];
    await c.pedir("PATCH", doEvento(c, uid), { ...corpo(m, depois, true), ...((e.rrule || depois.rrule) && (m.hora || m.regra) ? { recurrence: repeticao(depois) } : {}) });
    ag.eventos[uid] = depois;
    c.reler = !!(e.rrule || depois.rrule); // as vezes mudadas de uma série que mudou de hora: vale o que o Google fizer com elas
    return uid;
  },

  /** Esta vez e as seguintes: uma série nova, e a de antes acaba na véspera. Se a de antes não aceitar o fim, a nova sai. */
  async _dali(c, uid, ev, k) {
    const ag = c.dentro, e = ag._um(uid);
    if (e.so) throw recusa("not_supported", SO_LA);
    const cl = copiaDe(uid, e), feito = cl.mudar(uid, ev, k, true), nova = cl.eventos[feito], velha = cl.eventos[uid], id = crypto.randomUUID().replaceAll("-", "");
    const la = await c.pedir("GET", doEvento(c, uid)), leva = Object.fromEntries(LEVA.filter((x) => la[x] !== undefined).map((x) => [x, la[x]]));
    const texto = nova.description === e.description ? la.description || "" : nova.description;
    await c.pedir("POST", daAgenda(c), { ...leva, id, summary: nova.summary, description: texto, location: nova.location, start: pontoLa(nova.inicio), end: pontoLa(nova.fim), ...(nova.rrule ? { recurrence: repeticao(nova) } : {}) }, { repete: true }).catch((x) => {
      if (x.status !== 409) throw x;
    });
    try {
      await c.pedir("PATCH", doEvento(c, uid), { recurrence: repeticao(velha) });
    } catch (x) {
      await c.pedir("DELETE", doEvento(c, id)).catch(() => {});
      throw x;
    }
    await this._sobras(c, e, k);
    ag.eventos[uid] = velha;
    ag.eventos[id] = nova;
    c.reler = true;
    for (const [x, m] of Object.entries(nova.mudadas || {})) { // os dias mudados à mão, dali em diante, continuam mudados na nova
      try {
        const onde = await acha(c, id, { ...nova, mudadas: {} }, x), dif = diferenca(m, { ...nova, ...cl.desta(nova, x) });
        if (!nada({ ...dif, regra: false })) await c.pedir("PATCH", doEvento(c, onde), corpo(dif, m, true));
        m.la = onde;
      } catch (erro) {
        c.log(`Google Agenda: um dia mudado não acompanhou a série nova: ${erro.message}`);
        delete nova.mudadas[x];
      }
    }
    return id;
  },

  /** Os dias mudados à mão de `k` em diante, que a série cortada poderia deixar soltos. */
  async _sobras(c, e, k) {
    for (const [x, m] of Object.entries(e.mudadas || {})) if (x >= k && m.la) await c.pedir("PATCH", doEvento(c, m.la), { status: "cancelled" }).catch(() => {});
  },

  async apagar(c, uid, chave, dali) {
    const ag = c.dentro, e = ag._um(uid);
    const inteiro = () => c.pedir("DELETE", doEvento(c, uid)).catch(jaSaiu);
    if (!chave) return await inteiro(), ag.apagar(uid);
    const { chave: k, quando } = ag._vez(uid, chave);
    if (dali) {
      if (+quando <= +parede(e.inicio)) return await inteiro(), ag.apagar(uid);
      const cl = copiaDe(uid, e);
      cl.apagar(uid, k, true);
      await c.pedir("PATCH", doEvento(c, uid), { recurrence: repeticao(cl.eventos[uid]) });
      await this._sobras(c, e, k);
      ag.eventos[uid] = cl.eventos[uid];
      c.reler = true;
      return;
    }
    await c.pedir("PATCH", doEvento(c, await acha(c, uid, e, k)), { status: "cancelled" });
    ag.apagar(uid, k);
    if (!Object.hasOwn(ag.eventos, uid)) await inteiro(); // era a última
  },
};

// ---- Google Tasks
const FEITAS_DE = 60 * DIA; // das concluídas, só as dos últimos dois meses: uma lista antiga tem milhares
const daLista = (c) => `${c.tarefas}/tasks/${c.version("google_tasks")}/lists/${encodeURIComponent(c.la)}/tasks`;
const daTarefa = (c, uid) => `${daLista(c)}/${encodeURIComponent(uid)}`;
const prazoLa = (due) => (due ? `${due.slice(0, 10)}T00:00:00.000Z` : null);
const item = (t) => ({ uid: t.id, summary: t.title, status: t.status === "completed" ? "completed" : "needs_action", due: t.due ? t.due.slice(0, 10) : "", description: t.notes || "", ...(t.parent ? { mae: t.parent } : {}) });

/** Na ordem do Google: pela posição, com as de dentro logo depois da tarefa delas. */
function naOrdem(l) {
  const porOnde = l.slice().sort((a, b) => (a.position < b.position ? -1 : a.position > b.position ? 1 : 0)), ids = new Set(l.map((t) => t.id));
  const com = (t) => [t, ...porOnde.filter((x) => x.parent === t.id).flatMap(com)];
  return porOnde.filter((t) => !ids.has(t.parent)).flatMap(com);
}

export const tarefasGoogle = {
  async ler(c) {
    const q = { maxResults: 100, fields: "nextPageToken,items(id,title,notes,status,due,parent,position,deleted)" };
    const [abertas, feitas] = await Promise.all([
      paginas(c, daLista(c), { ...q, showCompleted: false }),
      paginas(c, daLista(c), { ...q, showCompleted: true, showHidden: true, completedMin: new Date(c.agora - FEITAS_DE).toISOString() }),
    ]);
    const l = new Map([...abertas.itens.filter((t) => t.status !== "completed"), ...feitas.itens.filter((t) => t.status === "completed")].map((t) => [t.id, t]));
    return { itens: naOrdem([...l.values()].filter((t) => !t.deleted && (t.title || "").trim())).map(item), tudo: true };
  },

  async por(c, d) {
    const l = c.dentro, uid = l.por(d), novo = l.itens.pop();
    if (uid !== novo.uid) throw recusa(INVALIDO, "O item não vale.");
    const antes = l.itens.findLast((x) => !x.mae && x.status !== "completed");
    const corpoLa = { title: novo.summary, ...(novo.description ? { notes: novo.description } : {}), ...(novo.due ? { due: prazoLa(novo.due) } : {}), ...(novo.status === "completed" ? { status: "completed" } : {}) };
    const t = await c.pedir("POST", `${daLista(c)}${antes ? `?previous=${encodeURIComponent(antes.uid)}` : ""}`, corpoLa).catch((e) => {
      if (e.mudo) e.message = "O Google não respondeu. Veja se o item entrou na lista antes de pôr de novo.";
      throw e;
    });
    l.itens.push({ ...item(t), summary: t.title || novo.summary });
    return t.id;
  },

  async mudar(c, d) {
    const l = c.dentro, i = l._qual(d.item), era = l.itens[i];
    l.mudar(d);
    const x = l.itens[i], m = {};
    x.due = (x.due || "").slice(0, 10);
    if (x.summary !== era.summary) m.title = x.summary;
    if ((x.description || "") !== (era.description || "")) m.notes = x.description || null;
    if (x.due !== (era.due || "")) m.due = prazoLa(x.due);
    if (x.status !== era.status) Object.assign(m, x.status === "completed" ? { status: "completed" } : { status: "needsAction", completed: null });
    if (Object.keys(m).length) await c.pedir("PATCH", daTarefa(c, x.uid), m);
  },

  async tirar(c, itens) {
    const uids = [...new Set([].concat(itens).map((x) => c.dentro.itens[c.dentro._qual(x)].uid))];
    for (const uid of uids) {
      await c.pedir("DELETE", daTarefa(c, uid)).catch(jaSaiu);
      c.dentro.tirar([uid]);
      if (c.dentro.itens.some((x) => x.mae === uid)) c.reler = true; // o Google decide o que é das de dentro
    }
  },

  async tirarFeitos(c) {
    await this.tirar(c, c.dentro.itens.filter((x) => x.status === "completed").map((x) => x.uid));
  },

  async mover(c, uid, antes) {
    const l = c.dentro, x = l.itens[l._qual(uid)], a = antes ? l.itens[l._qual(antes)] : null;
    if (a === x) return;
    // depois de uma que está dentro de outra, entra na mesma; uma que tem outras dentro fica sempre fora
    const dentro = a && a.mae && !l.itens.some((y) => y.mae === x.uid) ? a.mae : "", anterior = a && (dentro ? a.uid : a.mae || a.uid);
    if (anterior === x.uid) return;
    await c.pedir("POST", `${daTarefa(c, x.uid)}/move?${new URLSearchParams({ ...(dentro ? { parent: dentro } : {}), ...(anterior ? { previous: anterior } : {}) })}`, undefined, { repete: true });
    l.mover(x.uid, antes);
    if (dentro) x.mae = dentro;
    else delete x.mae;
    c.reler = l.itens.some((y) => y.mae);
  },
};

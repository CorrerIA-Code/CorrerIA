// A paleta de 12 da família (o mesmo id em todos os apps) e a cor de cada pessoa e pet. A cor escolhida em Mais › Família (`app.people[nome].cor`)
// vale; sem ela, a do calendário da pessoa (o `personCalendar`); sem calendário, a próxima livre. O servidor põe a cor no índice (as pessoas da
// tela) e no `pessoas` do share/cronologia/integracao.json, que os outros apps leem; a tela usa as mesmas regras para ordenar os calendários.
import { foldText, personCalendar } from "../services/kinds.js";
import { colorOfPerson } from "../shared/people-colors.js";

export const COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite"];
// os calendários sem cor escolhida, nesta ordem (o autoColor do frontend/src/helpers/util.js)
export const CAL_AUTO = ["turquesa", "lilas", "laranja", "verde", "rosa", "azul", "ouro", "coral", "menta", "indigo", "vermelho", "grafite"];
// as pessoas sem cor e sem calendário, nesta ordem (as do placar antes da 1.213.0); depois, as que faltam da paleta
export const PERSON_AUTO = ["turquesa", "rosa", "laranja", "lilas", "verde", "azul", "ouro", "coral", "menta", "indigo"];
const ORDER = [...PERSON_AUTO, ...COLORS.filter((c) => !PERSON_AUTO.includes(c))];

// o nome do grupo de cada integração de calendário (Mais › Calendários); a tela põe o ícone
export const PLATFORMS = {
  local_calendar: "Calendário local",
  google: "Google Agenda",
  caldav: "CalDAV",
  ms365_calendar: "Outlook (Microsoft 365)",
  o365: "Outlook (Office 365)",
  remote_calendar: "Calendário remoto (.ics)",
  ics_calendar: "Calendário .ics",
  holiday: "Feriados",
  workday: "Dias úteis",
  todo: "Tarefas",
};
export function platform(pl) {
  if (PLATFORMS[pl]) return PLATFORMS[pl];
  const s = String(pl || "").replace(/_/g, " ");
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : "Outros";
}

/** Os calendários na ordem de Mais › Calendários (o grupo, depois o nome do Home Assistant): rows [{id, grupo, orig}]. */
export const calendarOrder = (rows) => [...rows].sort((a, b) => a.grupo.localeCompare(b.grupo, "pt-BR") || a.orig.localeCompare(b.orig, "pt-BR"));

/**
 * Os calendários com a cor de cada um, como a tela os mostra: states (Map ou objeto id → estado do HA), entities (o
 * registro: id → {platform}), prefs (`calendars` do store: id → {name, color, hidden}) → [{id, name, cor, hidden}].
 */
export function calendarsWithColor(states, entities = {}, prefs = {}) {
  const itemList = states instanceof Map ? [...states] : Object.entries(states || {});
  const rows = itemList.map(([id, st]) => ({ id, grupo: platform(((entities || {})[id] || {}).platform), orig: (st && st.attributes && st.attributes.friendly_name) || id }));
  return calendarOrder(rows).map((r, i) => {
    const p = (prefs || {})[r.id] || {};
    return { id: r.id, name: p.name || r.orig, cor: COLORS.includes(p.color) ? p.color : CAL_AUTO[i % CAL_AUTO.length], hidden: !!p.hidden };
  });
}

/** A chave da pessoa em `app.people` (sem acento nem maiúscula), ou "". */
const key = (people, name) => Object.keys(people || {}).find((n) => foldText(n) === foldText(name)) || "";

/**
 * A cor de cada pessoa e pet: Map nome dobrado → id da paleta, sempre preenchida. nomes: as pessoas de Mais › Família
 * (na ordem da lista); people: `app.people`; cals: os calendários visíveis com a cor ([{id, name, cor}]); primeiro: quem
 * joga o placar, que escolhe a cor livre antes (as cores do placar continuam as de antes).
 */
export function peopleColors({ nomes: names = [], people = {}, cals = [], primeiro: first = [] } = {}) {
  const order = [];
  for (const n of [...first, ...names]) if (n && !order.some((x) => foldText(x) === foldText(n))) order.push(n);
  const mapData = new Map();
  const used = new Set();
  const give = (n, c) => (mapData.set(foldText(n), c), used.add(c));
  for (const n of order) {
    const p = (people || {})[key(people, n)] || {};
    if (COLORS.includes(p.cor)) give(n, p.cor);
  }
  for (const n of order) {
    if (mapData.has(foldText(n)) || ((people || {})[key(people, n)] || {}).pet) continue;
    const pc = personCalendar(n, people, cals);
    const c = pc && cals.find((x) => x.id === pc.id);
    if (c) give(n, c.cor);
  }
  let i = 0;
  for (const n of order) {
    if (mapData.has(foldText(n))) continue;
    const free = ORDER.find((c) => !used.has(c));
    give(n, free || ORDER[i++ % ORDER.length]);
  }
  return mapData;
}

/**
 * A cor de cada nome de um gráfico (Quem faz o quê, Pontos por pessoa), a mesma da pessoa em Mais › Família (pessoas: [{nome ou name, cor}]). Quem
 * não está lá («Todos», quem saiu da casa) fica com a primeira livre, que ninguém da casa usa. Map nome → id da paleta.
 */
export function nameColors(names, peopleList = []) {
  const mapData = new Map();
  for (const n of names) if (colorOfPerson(peopleList, n)) mapData.set(n, colorOfPerson(peopleList, n));
  const used = new Set([...(peopleList || []).map((p) => p && p.cor), ...mapData.values()]);
  let i = 0;
  for (const n of names) {
    if (mapData.has(n)) continue;
    mapData.set(n, ORDER.find((c) => !used.has(c)) || ORDER[i++ % ORDER.length]);
    used.add(mapData.get(n));
  }
  return mapData;
}

/** A cor de uma pessoa nova (a janela Nova pessoa ou pet): a menos usada, na ordem da paleta das pessoas. */
export function leastUsedColor(colors = []) {
  const account = new Map(ORDER.map((c) => [c, 0]));
  for (const c of colors) if (account.has(c)) account.set(c, account.get(c) + 1);
  const min = Math.min(...account.values());
  return ORDER.find((c) => account.get(c) === min);
}

// a pessoa de um nome, como os outros apps acham a cor (shared/people-colors.js, igual no ResolvIA e no MemorIA)
export { personByName } from "../shared/people-colors.js";

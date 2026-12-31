// Os documentos de cada pessoa e pet que vencem. Puro: a tela, o aviso, o cartão das Férias e as ferramentas usam as mesmas contas. O app guarda o
// nome e a validade, nunca o número; a foto fica nos Anexos (data/attached-files.js) e não sai da casa.
import { brDate, daysUntil } from "./vaccine-rules.js";
import { foldTrim } from "../shared/text.js";
import { DAYS_BEFORE } from "./house-hours.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

export const KINDS = {
  habilitacao: { nome: "Habilitação", icone: "car" },
  passaporte: { nome: "Passaporte", icone: "book-open" },
  identidade: { nome: "Identidade", icone: "id-card" },
  visto: { nome: "Visto", icone: "plane" },
  seguro: { nome: "Seguro", icone: "shield" },
  outro: { nome: "Outro", icone: "file-text" },
};
const OF_PET = ["passaporte", "seguro", "outro"];
export const kindsOf = (pet) => (pet ? OF_PET : Object.keys(KINDS));
/** Os que ganham um nome («Seguro do carro»); no Outro, ele é obrigatório. */
export const withName = (t) => ["visto", "seguro", "outro"].includes(t);
/** A tela pede para renovar com tantos dias. */
export const BEFORE = 30;
export const MAX_DOCS = PLENTY;
export const KEY = "documento"; // a dos Anexos: «documento|<id>»
const SLACK = 2; // o app desligado no dia do aviso: ele vale por mais dois (a marca de enviado dura 3 dias: store.js, prune)

/** AAAA-MM-DD de um dia que existe (30/02 não). */
export const validDay = (s) => typeof s === "string" && /^(19|20|21)\d{2}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(`${s}T12:00:00Z`)) && new Date(`${s}T12:00:00Z`).toISOString().slice(0, 10) === s;
const row = (s) => String(s || "").replace(/\s+/g, " ").trim().slice(0, NAME);

/** O que a tela manda, conferido: [{id, t, nome?, vence}]; vence "": não vence. */
export function cleanDocs(l) {
  const out = [];
  for (const d of Array.isArray(l) ? l : []) {
    if (!d || !/^d[a-z0-9]{4,12}$/.test(d.id) || !(d.t in KINDS) || out.some((x) => x.id === d.id) || (d.vence !== "" && !validDay(d.vence))) continue;
    const name = withName(d.t) ? row(d.nome) : "";
    if (d.t === "outro" && !name) continue;
    out.push({ id: d.id, t: d.t, ...(name ? { nome: name } : {}), vence: d.vence });
    if (out.length === MAX_DOCS) break;
  }
  return out;
}

export const docName = (d) => d.nome || KINDS[d.t].nome;
/** {texto, cor}: «venceu em 05/01/2026», «vence em 12 dias», «vence em 10/03/2031»; a cor só no que pede uma ação. */
export function situation(d, today) {
  if (!d.vence) return { texto: "não vence", cor: "" };
  const n = daysUntil(d.vence, today);
  const text = n < 0 ? `venceu em ${brDate(d.vence)}` : n === 0 ? "vence hoje" : n === 1 ? "vence amanhã" : n <= 90 ? `vence em ${n}\u00a0dias` : `vence em ${brDate(d.vence)}`;
  return { texto: text, cor: n < 0 ? "late" : n <= BEFORE ? "perto" : "" };
}
/** Na ordem em que vencem; os que não vencem, no fim. */
export const inOrder = (docs) => [...(docs || [])].sort((a, b) => (a.vence || "9").localeCompare(b.vence || "9") || docName(a).localeCompare(docName(b)));

/** A linha da pessoa em Mais › Família. */
export function docsSummary(docs, today) {
  const l = inOrder(docs);
  if (!l.length) return "Nenhum documento";
  const near = l.filter((d) => situation(d, today).cor);
  if (near.length) return near.length === 1 ? `${docName(near[0])} ${situation(near[0], today).texto}` : `${docName(near[0])} ${situation(near[0], today).texto} e mais ${near.length - 1}`;
  return l.length === 1 ? `${docName(l[0])} ${situation(l[0], today).texto}` : `${l.length} documentos`;
}

const folks = (people) => Object.entries(people || {}).filter(([, p]) => p && Array.isArray(p.docs) && p.docs.length);

/** O que venceu ou vence em até 30 dias, por pessoa: [{quem, pet, docs}], do mais urgente para o menos. */
export function pendingItems(people, today, before = BEFORE) {
  return folks(people)
    .map(([who, p]) => ({ quem: who, pet: !!p.pet, docs: inOrder(p.docs).filter((d) => d.vence && daysUntil(d.vence, today) <= before) }))
    .filter((x) => x.docs.length)
    .sort((a, b) => a.docs[0].vence.localeCompare(b.docs[0].vence));
}

/** Os avisos do dia: [{quem, d, marco}]. milestones: quantos dias antes, do maior para o menor. */
export function noticesOf(people, today, milestones = DAYS_BEFORE.documentos) {
  const out = [];
  for (const [who, p] of folks(people)) {
    for (const d of p.docs) {
      if (!d.vence) continue;
      const n = daysUntil(d.vence, today);
      const milestone = milestones.find((m) => n <= m && n >= m - SLACK);
      if (milestone !== undefined) out.push({ quem: who, d, marco: milestone });
    }
  }
  return out;
}

/**
 * O cartão das Férias: o passaporte e o visto que não valem até o fim da viagem. Só com um voo marcado: [{quem, d, texto}].
 * voos: [{data}]; volta: o último dia fora (ou "").
 */
export function ofTrip(people, flights, back, today) {
  const dates = (flights || []).map((v) => v.data).filter((x) => validDay(x) && x >= today).sort();
  if (!dates.length) return [];
  const end = [dates[dates.length - 1], back || ""].sort().pop();
  const out = [];
  for (const [who, p] of folks(people)) {
    for (const d of inOrder(p.docs)) {
      if (!["passaporte", "visto"].includes(d.t) || !d.vence || d.vence > end) continue;
      const flight = dates.find((x) => x > d.vence);
      out.push({ quem: who, d, texto: d.vence < today ? situation(d, today).texto : `vence em ${brDate(d.vence)}, ${flight ? `antes do voo de ${brDate(flight).slice(0, 5)}` : "antes da volta"}` });
    }
  }
  return out;
}

/** O documento pelo id, pelo tipo ou pelo nome, para a Conversa. */
export function findDoc(docs, spoken) {
  const x = foldTrim(spoken);
  const l = docs || [];
  if (!x) return null;
  const equal = l.filter((d) => foldTrim(docName(d)) === x || foldTrim(KINDS[d.t].nome) === x || d.t === x);
  const parts = l.filter((d) => foldTrim(docName(d)).includes(x));
  return l.find((d) => d.id === spoken) || (equal.length === 1 ? equal[0] : parts.length === 1 ? parts[0] : null);
}

/** O CNH de quem fala vira o tipo daqui. */
export function saidKind(s) {
  const x = foldTrim(s);
  if (x in KINDS) return x;
  if (/^(cnh|carteira de motorista|carteira de habilitacao)$/.test(x)) return "habilitacao";
  if (/^(rg|cin|carteira de identidade)$/.test(x)) return "identidade";
  return "";
}

/** O id de um documento novo. */
export const newIdFor = () => `d${Math.random().toString(36).slice(2, 10).padEnd(4, "0")}`;

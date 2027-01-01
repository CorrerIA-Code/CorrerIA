// O pedido à IA, a resposta conferida e a chave de cada remédio (o nome e quem toma). O nome e a data de nascimento de quem toma nunca vão à IA: só o
// perfil (mulher, homem, criança, cachorro, gato, outro pet) e a idade, que o servidor conta pelo nascimento guardado em Mais › Família.
import { extractJson, stripNumbers, PRIVACY } from "./ai.js";
import { fold } from "../shared/text.js";
import { NAME } from "../shared/text-sizes.js";
import { PLENTY } from "../helpers/plenty.js";
import { ageMonths, ageWords } from "../services/vaccine-rules.js";

/** Os perfis de quem toma (Família): os da pessoa e os do pet. */
export const PROFILES = {
  mulher: "mulher adulta",
  homem: "homem adulto",
  crianca: "criança",
  cachorro: "cachorro",
  gato: "gato",
  outro: "outro animal de estimação",
};
export const PET_PROFILES = ["cachorro", "gato", "outro"];

/** A chave de um remédio: o nome e quem toma, sem acento nem maiúscula ("dipirona 500 mg|ana"). */
export const medKey = (name, who = "") => `${fold(name).slice(0, 120)}|${fold(who).slice(0, 40)}`;
export const KEY_RE = /^[^|]{1,120}\|[^|]{0,40}$/;
export const MAX_MED_INFO = PLENTY;

const str = (v, max) => (typeof v === "string" ? v.replace(/\s+/g, " ").trim().slice(0, max) : "");
const itemList = (v, n, max) =>
  [...new Set((Array.isArray(v) ? v : typeof v === "string" && v ? [v] : []).map((x) => stripNumbers(str(x, max))).filter(Boolean))].slice(0, n);

/** O que entra no pedido: o nome, a dose, os horários, a frequência, o perfil, se é pet, as observações e a idade (`idade_meses`). */
export function cleanMedCtx(raw = {}) {
  const r = raw && typeof raw === "object" ? raw : {};
  const name = str(r.nome, 120);
  if (!name) throw Object.assign(new Error("Escreva o nome do remédio."), { code: "invalid_format" });
  const schedules = [...new Set((Array.isArray(r.horarios) ? r.horarios : []).filter((t) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t)))].sort();
  const profile = PROFILES[r.perfil] ? r.perfil : "";
  return {
    nome: name,
    quem: str(r.quem, NAME),
    dose: stripNumbers(str(r.dose, 120)),
    horarios: schedules,
    frequencia: str(r.frequencia, 80),
    perfil: profile,
    pet: profile ? PET_PROFILES.includes(profile) : r.pet === true,
    idade_meses: Number.isInteger(r.idade_meses) && r.idade_meses >= 0 ? r.idade_meses : null,
    observacoes: stripNumbers(str(r.observacoes, 400)),
  };
}

/** O pedido da tela com o que a Família sabe de quem toma: o perfil e a idade, contada aqui. A idade que vier da tela não vale. */
export function askedMedicine(msg, people, today) {
  const who = typeof msg.quem === "string" ? msg.quem.trim() : "";
  const p = (who && people[Object.keys(people).find((n) => fold(n) === fold(who))]) || {};
  return cleanMedCtx({ ...msg, quem: who, perfil: msg.perfil || p.perfil || "", pet: msg.pet !== undefined ? !!msg.pet : !!p.pet, idade_meses: ageMonths(p.nasc, today) });
}

const ADULT = 18 * 12;
/** O perfil com a idade: o «adulta» de uma menina e o «criança» de quem já cresceu não contradizem a idade. */
function profileAtAge(c) {
  const adult = c.idade_meses >= ADULT;
  if (!adult && (c.perfil === "mulher" || c.perfil === "homem")) return `pessoa do sexo ${c.perfil === "mulher" ? "feminino" : "masculino"}`;
  if (c.perfil && !(adult && c.perfil === "crianca")) return PROFILES[c.perfil];
  return c.pet ? "um animal de estimação (espécie não informada)" : "uma pessoa (sexo não informado)";
}

/** Quem toma, em palavras, para a IA: o perfil e a idade, sem o nome nem a data de nascimento. */
export function whoTakes(c) {
  if (c.idade_meses != null) return `${profileAtAge(c)}, ${ageWords(c.idade_meses)}`;
  if (c.perfil) return PROFILES[c.perfil];
  return c.pet ? "um animal de estimação (espécie não informada)" : "uma pessoa (sexo e idade não informados)";
}

export function medInfoInstructions(c) {
  const times = c.horarios.length;
  const aged = c.idade_meses != null;
  return [
    `Explique o remédio "${c.nome}" para quem cuida dele em casa, em português do Brasil, com linguagem simples.`,
    `Quem toma: ${whoTakes(c)}.`,
    c.dose ? `Dose cadastrada: ${c.dose}.` : "",
    times ? `${times === 1 ? "1 vez" : `${times} vezes`} por dia (${c.horarios.join(", ")}).` : "",
    c.frequencia ? `Repete: ${c.frequencia}.` : "",
    c.observacoes ? `Observações de quem cadastrou: ${c.observacoes}.` : "",
    c.pet
      ? "É um remédio de uso veterinário para esse animal: fale do uso nele (e diga se o remédio é de uso humano e pede cuidado no animal)."
      : "Leve em conta o perfil (sexo, criança ou adulto) quando mudar alguma coisa, como gravidez e amamentação para mulher ou a dose para criança.",
    aged ? `Leve em conta também a idade: a dose, os cuidados e os riscos mudam ${c.pet ? "para um filhote e para um animal idoso" : "para uma criança e para um idoso"}.` : "",
    "Devolva:",
    "- resumo: para que serve, em 1 ou 2 frases;",
    "- como_tomar: como tomar ou dar (com comida, em jejum, horário, o que fazer se esquecer), até 5 itens curtos;",
    "- efeitos_colaterais: os mais comuns, até 6 itens curtos;",
    "- cuidados: atenção e quando procurar o médico ou o veterinário, até 5 itens curtos;",
    "- interacoes: o que não misturar (outros remédios, álcool, alimentos), até 4 itens curtos;",
    `- confere: true se a dose e as vezes por dia cadastradas parecem de acordo com o uso comum para esse perfil${aged ? " e essa idade" : ""}; false se parecem diferentes;`,
    "- aviso_dose: uma frase curta quando confere for false (senão vazio).",
    "Se tiver busca na web disponível, consulte a bula oficial (Anvisa ou fabricante) para confirmar as informações.",
    "Regras: não invente; o que não souber fica vazio. Sem saber que remédio é, devolva resumo vazio. Não substitui o médico ou o veterinário.",
    PRIVACY,
    "Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:",
    '{"resumo":"","como_tomar":[],"efeitos_colaterais":[],"cuidados":[],"interacoes":[],"confere":true,"aviso_dose":""}',
  ]
    .filter(Boolean)
    .join("\n");
}

/** A resposta da IA, campo a campo; null sem o resumo (a IA não reconheceu o remédio). */
export function cleanMedInfo(raw) {
  const p = extractJson(raw);
  const o = p && typeof p === "object" && !Array.isArray(p) ? p.info && typeof p.info === "object" ? p.info : p : null;
  if (!o) return null;
  const summary = stripNumbers(str(o.resumo, 400));
  if (!summary) return null;
  const checks = o.confere === false ? false : true;
  return {
    resumo: summary,
    como_tomar: itemList(o.como_tomar, 5, 200),
    efeitos_colaterais: itemList(o.efeitos_colaterais, 6, 160),
    cuidados: itemList(o.cuidados, 5, 200),
    interacoes: itemList(o.interacoes, 4, 160),
    confere: checks,
    aviso_dose: checks ? "" : stripNumbers(str(o.aviso_dose, 200)),
  };
}

/** O que fica gravado (no banco, med_info): a resposta, o remédio, quem e quando; null se não confere. */
export function cleanSaved(v) {
  if (!v || typeof v !== "object") return null;
  const info = cleanMedInfo(v);
  if (!info) return null;
  const at = Number.isFinite(Date.parse(v.em)) ? v.em : new Date().toISOString();
  return { ...info, nome: str(v.nome, 120), quem: str(v.quem, NAME), perfil: PROFILES[v.perfil] ? v.perfil : "", em: at };
}

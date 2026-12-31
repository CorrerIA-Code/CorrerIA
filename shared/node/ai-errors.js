// Por que uma IA recusou um pedido: o limite, o crédito, o gasto da conta, o tamanho do pedido ou da resposta, ou ela fora do ar. Primeiro o que ela diz em código (o status
// do HTTP, o error.code, o error.type e o status), que não muda com a frase; as palavras só valem sem ele. Os códigos e as palavras são os da tabela ai-errors. O que ninguém reconhece aparece com a frase da
// IA. O mesmo que o shared/python/ai_errors.py.
import fs from "node:fs";

export const TABLE = "ai-errors";
export const [LIMIT, CREDIT, SPEND, SIZE, ANSWER, DOWN] = ["limite", "credito", "gasto", "tamanho", "resposta", "fora"];
const KINDS = [CREDIT, SPEND, ANSWER, SIZE, LIMIT, DOWN]; // nesta ordem: o crédito que acabou também vem com um 429
const IN_TEXT = /["'](?:code|type|status|reason)["']\s*:\s*["']?([A-Za-z][A-Za-z0-9_.-]{2,60}|\d{3})\b/gi;
const BARE = /\b(?:RESOURCE_EXHAUSTED|UNAVAILABLE|DEADLINE_EXCEEDED)\b|^\s*[45]\d\d(?=\s+[A-Z][A-Z_]{3,}\b)/g;
const SPOKEN = /\b(?:(?<!http )error(?: code)?:?|http(?: status)?|status code:?)\s*([45]\d\d)\b/gi;
const SAID = /["']message["']\s*:\s*(?:"((?:[^"\\]|\\.){1,600})"|'((?:[^'\\]|\\.){1,600})')/;
const SECRET = /\b(?:sk|pk|rk|gsk|xai|key)[-_][A-Za-z0-9_-]{6,}|\bAIza[A-Za-z0-9_-]{10,}|\bBearer\s+\S+|(?<=[?&]key=)[^\s&]+/gi;
// O que o programa ou o Home Assistant diz quando a IA não disse nada: não é frase para a pessoa
const TECHNICAL = /^(?:error|erro)[^\p{L}]*$|^[^\p{L}\p{N}<[]*(?:http error|<urlopen|\[(?:errno|winerror|ssl)|timed out|(?:\d{3}[^\p{L}\p{N}]+)?internal server error|o home assistant (?:não )?respondeu|request failed$|\d{3}[^\p{L}\p{N}]+(?:bad request|unauthorized|forbidden|not found|method not allowed)[^\p{L}\p{N}]*$)|got itself in trouble|\w+(?:Error|Exception)\(|fetch failed/iu;
const MAX_SAID = 160;

const PHRASES = {
  [LIMIT]: "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.",
  [CREDIT]: "Acabou o crédito da IA. Ponha mais na conta dela e tente de novo.",
  [SPEND]: "O limite de gasto da conta da IA acabou. Mude no site dela e tente de novo.",
  [SIZE]: "O pedido ficou grande demais para a IA. Tente com menos coisa.",
  [ANSWER]: "A resposta passou do tamanho que a IA aceita. Peça menos de uma vez.",
  [DOWN]: "A IA está fora do ar ou sobrecarregada agora. Tente de novo daqui a pouco.",
};
const NO_ANSWER = "A IA não respondeu. Tente de novo.";

const compile = (words) => Object.fromEntries(KINDS.map((k) => [k, new RegExp(words[k].map((w) => `(?<![\\p{L}\\p{N}_])${w.replace(/[.*+?^${}()|[\]\\-]/g, "\\$&")}(?![\\p{L}\\p{N}_])`).join("|").replace(/\\-/g, "-"), "u")]));

const pattern = (code) => new RegExp(`^${code.replace(/[.+?^${}()|[\]\\-]/g, "\\$&").replaceAll("*", ".*")}$`); // o * vale por qualquer pedaço
const compileCodes = (codes) => Object.fromEntries(Object.entries(codes).map(([k, list]) => [k, list.map(pattern)]));

function codeKind(list, known) {
  const codes = list.map((c) => String(c ?? "").trim().toLowerCase()).filter(Boolean);
  return [SPEND, ...KINDS].find((k) => (known[k] || []).some((p) => codes.some((c) => p.test(c)))) || (codes.some((c) => /^5\d\d$/.test(c)) ? DOWN : "");
}
const codesIn = (text) => [...[...text.matchAll(IN_TEXT), ...text.matchAll(SPOKEN)].map((m) => m[1]), ...(text.match(BARE) || [])];
function kindOf(text, codes, { words, known }) {
  const byCode = codeKind([...codes, ...codesIn(text)], known);
  if (byCode) return byCode;
  const low = text.toLowerCase().replace(/\s+/g, " ").trim();
  return KINDS.find((k) => words[k].test(low)) || "";
}
const textOf = (error) => (error == null ? "" : typeof error === "object" ? String(error.message || "") : String(error));

/** Confere a tabela ({palavras: {tipo: [palavras]}, codigos: {tipo: [códigos]}, exemplos: [{erro, tipo}]}); lança um erro. Ela precisa acertar todos os exemplos dela. */
export function checkTable(data) {
  const { palavras: words, exemplos: examples } = data || {};
  for (const k of KINDS) {
    const row = words && words[k];
    if (!Array.isArray(row) || !row.length || row.length > 60 || !row.every((w) => typeof w === "string" && w.length >= 3 && w.length <= 60 && w === w.trim().toLowerCase() && !/\p{Cc}/u.test(w))) throw new Error(`as palavras de ${k}`);
  }
  const list = data.codigos && typeof data.codigos === "object" ? Object.entries(data.codigos) : [];
  const good = (row) => Array.isArray(row) && row.length > 0 && row.length <= 60 && row.every((c) => typeof c === "string" && /^[a-z0-9_.*-]{3,60}$/.test(c));
  if (![CREDIT, SPEND, SIZE, LIMIT, DOWN].every((k) => k in Object(data.codigos)) || !list.every(([k, row]) => KINDS.includes(k) && good(row))) throw new Error("os códigos dos erros da IA");
  if (!Array.isArray(examples) || examples.length < 8 || examples.length > 200 || !examples.every((x) => x && typeof x.erro === "string" && ["", ...KINDS].includes(x.tipo))) throw new Error("os exemplos dos erros da IA");
  if (new Set(examples.map((x) => x.tipo)).size !== KINDS.length + 1) throw new Error("falta um exemplo de cada tipo de erro da IA");
  const compiled = ofTable(data);
  for (const x of examples) {
    const found = kindOf(x.erro, [], compiled);
    if (found !== x.tipo) throw new Error(`o exemplo «${x.erro.slice(0, 60)}» deu ${found || "nada"}`);
  }
}

const ofTable = (data) => ({ words: compile(data.palavras), known: compileCodes(data.codigos) });
let now = ofTable(JSON.parse(fs.readFileSync(new URL(`../tables/${TABLE}.json`, import.meta.url), "utf8")).data);
/** Passa a valer esta tabela; quem a baixa é o módulo (shared/live-tables.js). */
export const useTable = (data) => {
  now = ofTable(data);
};

/** Por que a IA recusou: um dos tipos, ou "" quando não dá para saber. error: o texto ou o erro; codes: o status do HTTP e os códigos que quem chamou já leu. */
export const kind = (error, ...codes) => kindOf(textOf(error), codes, now);
/** O limite, o crédito ou o gasto acabou: chamar de novo agora não adianta. */
export const isQuota = (error, ...codes) => [LIMIT, CREDIT, SPEND].includes(kind(error, ...codes));

/** O que a IA disse, numa linha curta e sem chave nenhuma; "" quando ela não disse nada que se leia. */
export function said(error) {
  const text = textOf(error);
  const m = SAID.exec(text);
  let line = m ? (m[1] || m[2]).replace(/\\(.)/g, (_, c) => (c === "n" || c === "t" ? " " : c)) : /[{<]/.test(text) ? "" : text;
  if (TECHNICAL.test(line)) return "";
  line = line.replace(SECRET, "•••").replace(/\s+/g, " ").trim();
  if (!/\p{L}{3}/u.test(line)) return "";
  return line.length > MAX_SAID ? `${line.slice(0, MAX_SAID).replace(/ [^ ]*$/, "")}…` : line;
}

/**
 * O que quem recusou disse, entre aspas, para o fim de uma frase nossa: « Resposta dela: «Unsupported file type.»». Costuma vir em inglês, e as aspas dizem de quem é. Vazio
 * quando não disse nada que se leia.
 */
export function reply(error, whose = "dela") {
  const text = said(error);
  return text ? ` Resposta ${whose}: «${text}»${/[.!?…]$/.test(text) ? "" : "."}` : "";
}

/** A frase para a pessoa: a do motivo ou, sem um conhecido, a nossa com a resposta da IA. */
export function phrase(error, ...codes) {
  const found = kind(error, ...codes);
  if (found) return PHRASES[found];
  const text = reply(error);
  return text ? `A IA recusou o pedido.${text}` : NO_ANSWER;
}

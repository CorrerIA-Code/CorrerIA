// Os telefones escritos num texto: os do Brasil, quando a casa é daqui, e os de qualquer país escritos com o +. No Brasil,
// o número com DDD (com ou sem +55, com ou sem parênteses, espaço, ponto e traço), o 0800 e o 0300. Só o que é mesmo telefone: na dúvida (um CPF, um código,
// um número maior, um ano), nada. O texto não muda: quem desenha põe os botões ao lado.
import { areaCodes, dialCodes, houseDial } from "../shared/phone-codes.js";

const E = "[ \\u00a0]"; // o espaço (o do WhatsApp, ao copiar, não quebra a linha)
const DASH = "-\\u2010\\u2011\\u2013";
const SEP = `[${DASH}. \\u00a0]?`;
const NUM = `(?:9${E}?\\d{4}|[2-5]\\d{3})${SEP}\\d{4}`; // o celular (nove números, começando com 9) ou o fixo (oito, de 2 a 5)
/** Os telefones procurados: os do Brasil, quando a casa é daqui, e os escritos com o + e o código do país. As listas vêm da tabela (shared/phone-codes.js). */
let ready = "", RE = null;
function phones() {
  const brazil = houseDial() === "55", key = `${brazil}|${areaCodes().join()}|${dialCodes().length}`;
  if (key === ready) return RE;
  const ddd = areaCodes().length ? `(?:${areaCodes().join("|")})` : "[1-9][1-9]";
  const others = dialCodes().filter((c) => !brazil || c !== "55").sort((a, b) => b.length - a.length);
  const outside = `(?<fora>\\+(?:${others.length ? others.join("|") : "(?!55)\\d{1,3}"})(?:[ .()${DASH}\\u00a0]{0,2}\\d){6,12})`;
  const withDdd = `(?<ddd>\\(0?${ddd}\\)${E}?|0?${ddd}${SEP})(?<num>${NUM})`;
  const here = `(?<pais>\\+55${E}?|55${E})?${withDdd}|0(?<gratis>[83]00)${SEP}(?:\\d{3}${SEP}\\d{4}|\\d{4}${SEP}\\d{3})`;
  [ready, RE] = [key, new RegExp(brazil ? `${here}|${outside}` : outside, "g")];
  return RE;
}
const WITH_DASH = new RegExp(`[${DASH}]\\d{4}$`);

// o que, logo antes do número, diz que ele não é um telefone
const IS_NOT =
  /(?:^|[^\p{L}])(?:cpf|cnpj|rg|cnh|pis|nis|pasep|sus|cns|cep|renavam|chassi|contas?|ag[êe]ncia|c[óo]d(?:igo)?s?|protocolo|pedido|nota fiscal|nf-?e?|matr[íi]cula|boleto|barras|cart[ãa]o|contrato|processo|s[ée]rie|registro|inscri[çc][ãa]o|ap[óo]lice|rastreio|lote|pix copia e cola)(?: (?:d[aeo]s?|n[ºo°]?\.?|n[úu]mero) ?[\p{L}]{0,20}){0,2}[ :.#nº°-]*$/iu;

const so = (s) => s.replace(/\D/g, "");

/** Onze números que fecham a conta do CPF? */
function cpf(n) {
  if (/^(\d)\1+$/.test(n)) return false;
  const digit = (until) => {
    let total = 0;
    for (let i = 0; i < until; i++) total += n[i] * (until + 1 - i);
    return ((total * 10) % 11) % 10;
  };
  return digit(9) === +n[9] && digit(10) === +n[10];
}

/** O que está em volta deixa ser um telefone? (o meio de um número maior, de um endereço ou de uma conta não deixa) */
function loose(text, i, end, m) {
  const before = text.slice(Math.max(0, i - 60), i);
  const after = text.slice(end, end + 12);
  // depois de uma barra, só o segundo telefone de «3333-1234/3333-1234»
  if (/[\p{L}\d=@_+]$/u.test(before) || /(?:^|\D)\d{0,3}\/$/.test(before) || /\d[.,:-]$/.test(before) || /\+\d{1,3}[ -]$/.test(before)) return false;
  if (/^(?:[\p{L}\d@_]|[-.]\d|,\d{2}(?!\d))/u.test(after)) return false;
  const { ddd, pais: country, gratis: freeOfCharge, fora: outside } = m.groups;
  if (outside) return true;
  // escrito como se escreve telefone: com o +55, os parênteses ou o traço antes dos quatro últimos
  if (freeOfCharge || country || ddd[0] === "(" || WITH_DASH.test(m[0])) return true;
  if (/^\/\d/.test(after) || IS_NOT.test(before.slice(before.lastIndexOf("\n") + 1))) return false;
  if (/^\d{11}$/.test(m[0]) && cpf(m[0])) return false;
  // ao lado de outros números, é um pedaço de um código de barras ou de uma linha digitável
  return !/\d{3}[ .]$/.test(before) && !/^ \d{3}/.test(after);
}

/** Dois anos seguidos (51 2025-2026) têm a cara de um fixo. */
const years = (num) => /^(?:19|20)\d\d[-. ](?:19|20)\d\d$/.test(num);

/**
 * Os telefones do texto: [{start, end, botao, texto, tel, zap}]: o endereço de ligar e, só no celular, o do WhatsApp. botao: onde
 * os botões entram, depois da vírgula ou do ponto que segue o número.
 */
export function phonesOf(text) {
  const t = String(text || "");
  const out = [];
  if (!hasNumbers(t)) return out;
  for (const m of t.matchAll(phones())) {
    const end = m.index + m[0].length;
    if (!loose(t, m.index, end, m)) continue;
    const { ddd, num, gratis: freeOfCharge, fora: outside } = m.groups;
    if (num && years(num)) continue;
    const n = freeOfCharge || outside ? so(m[0]) : `55${so(ddd).slice(-2)}${so(num)}`;
    const button = end + /^[)\].,;:!?]*/.exec(t.slice(end, end + 4))[0].length;
    out.push({ start: m.index, end: end, botao: button, texto: m[0], tel: `tel:${freeOfCharge ? "" : "+"}${n}`, zap: outside || n.length === 13 ? `https://wa.me/${n}` : "" });
  }
  return out;
}

const hasNumbers = (t) => /\d{4}|\+\d/.test(t);

export const hasPhone = (text) => phonesOf(text).length > 0;

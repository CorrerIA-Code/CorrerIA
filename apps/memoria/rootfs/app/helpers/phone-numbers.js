// Os telefones do Brasil escritos num texto. O número com DDD (com ou sem +55, com ou sem parênteses, espaço, ponto e traço), o 0800 e o 0300. Só o
// que é mesmo telefone: na dúvida (um CPF, um código, um número maior, um ano), nada. O texto não muda: quem desenha põe os botões ao lado.

const DDD = "(?:1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])";
const E = "[ \\u00a0]"; // o espaço (o do WhatsApp, ao copiar, não quebra a linha)
const TRACO = "-\\u2010\\u2011\\u2013";
const SEP = `[${TRACO}. \\u00a0]?`;
const NUM = `(?:9${E}?\\d{4}|[2-5]\\d{3})${SEP}\\d{4}`; // o celular (nove números, começando com 9) ou o fixo (oito, de 2 a 5)
const COM_DDD = `(?<ddd>\\(0?${DDD}\\)${E}?|0?${DDD}${SEP})(?<num>${NUM})`;
const RE = new RegExp(`(?<pais>\\+55${E}?|55${E})?${COM_DDD}|0(?<gratis>[83]00)${SEP}(?:\\d{3}${SEP}\\d{4}|\\d{4}${SEP}\\d{3})`, "g");
const COM_TRACO = new RegExp(`[${TRACO}]\\d{4}$`);

// o que, logo antes do número, diz que ele não é um telefone
const NAO_E =
  /(?:^|[^\p{L}])(?:cpf|cnpj|rg|cnh|pis|nis|pasep|sus|cns|cep|renavam|chassi|contas?|ag[êe]ncia|c[óo]d(?:igo)?s?|protocolo|pedido|nota fiscal|nf-?e?|matr[íi]cula|boleto|barras|cart[ãa]o|contrato|processo|s[ée]rie|registro|inscri[çc][ãa]o|ap[óo]lice|rastreio|lote|pix copia e cola)(?: (?:d[aeo]s?|n[ºo°]?\.?|n[úu]mero) ?[\p{L}]{0,20}){0,2}[ :.#nº°-]*$/iu;

const so = (s) => s.replace(/\D/g, "");

/** Onze números que fecham a conta do CPF? */
function cpf(n) {
  if (/^(\d)\1+$/.test(n)) return false;
  const digito = (ate) => {
    let soma = 0;
    for (let i = 0; i < ate; i++) soma += n[i] * (ate + 1 - i);
    return ((soma * 10) % 11) % 10;
  };
  return digito(9) === +n[9] && digito(10) === +n[10];
}

/** O que está em volta deixa ser um telefone? (o meio de um número maior, de um endereço ou de uma conta não deixa) */
function solto(text, i, fim, m) {
  const antes = text.slice(Math.max(0, i - 60), i);
  const depois = text.slice(fim, fim + 12);
  // depois de uma barra, só o segundo telefone de «3333-1234/3333-1234»
  if (/[\p{L}\d=@_+]$/u.test(antes) || /(?:^|\D)\d{0,3}\/$/.test(antes) || /\d[.,:-]$/.test(antes) || /\+\d{1,3}[ -]$/.test(antes)) return false;
  if (/^(?:[\p{L}\d@_]|[-.]\d|,\d{2}(?!\d))/u.test(depois)) return false;
  const { ddd, pais, gratis } = m.groups;
  // escrito como se escreve telefone: com o +55, os parênteses ou o traço antes dos quatro últimos
  if (gratis || pais || ddd[0] === "(" || COM_TRACO.test(m[0])) return true;
  if (/^\/\d/.test(depois) || NAO_E.test(antes.slice(antes.lastIndexOf("\n") + 1))) return false;
  if (/^\d{11}$/.test(m[0]) && cpf(m[0])) return false;
  // ao lado de outros números, é um pedaço de um código de barras ou de uma linha digitável
  return !/\d{3}[ .]$/.test(antes) && !/^ \d{3}/.test(depois);
}

/** Dois anos seguidos (51 2025-2026) têm a cara de um fixo. */
const anos = (num) => /^(?:19|20)\d\d[-. ](?:19|20)\d\d$/.test(num);

/**
 * Os telefones do texto: [{start, end, botao, texto, tel, zap}]: o endereço de ligar e, só no celular, o do WhatsApp. botao: onde
 * os botões entram, depois da vírgula ou do ponto que segue o número.
 */
export function telefonesDe(text) {
  const t = String(text || "");
  const out = [];
  if (!temNumeros(t)) return out;
  for (const m of t.matchAll(RE)) {
    const fim = m.index + m[0].length;
    if (!solto(t, m.index, fim, m)) continue;
    const { ddd, num, gratis } = m.groups;
    if (num && anos(num)) continue;
    const n = gratis ? so(m[0]) : `55${so(ddd).slice(-2)}${so(num)}`;
    const botao = fim + /^[)\].,;:!?]*/.exec(t.slice(fim, fim + 4))[0].length;
    out.push({ start: m.index, end: fim, botao, texto: m[0], tel: `tel:${gratis ? "" : "+"}${n}`, zap: n.length === 13 ? `https://wa.me/${n}` : "" });
  }
  return out;
}

const temNumeros = (t) => /\d{4}/.test(t);

export const temTelefone = (text) => telefonesDe(text).length > 0;

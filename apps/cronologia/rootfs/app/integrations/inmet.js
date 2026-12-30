// Os avisos de tempo do INMET (a lista pública, que pode ser reproduzida citando a fonte). Cada aviso diz as regiões (as mesorregiões do IBGE, com
// os mesmos nomes) e a gravidade; a casa escolhe a dela. Puro: a tela importa as regiões e as frases.

/** {sigla: [estado, ...regiões]}: https://servicodados.ibge.gov.br/api/v1/localidades/mesorregioes */
export const REGIONS = {
  AC: ["Acre", "Vale do Acre", "Vale do Juruá"],
  AL: ["Alagoas", "Agreste Alagoano", "Leste Alagoano", "Sertão Alagoano"],
  AP: ["Amapá", "Norte do Amapá", "Sul do Amapá"],
  AM: ["Amazonas", "Centro Amazonense", "Norte Amazonense", "Sudoeste Amazonense", "Sul Amazonense"],
  BA: ["Bahia", "Centro Norte Baiano", "Centro Sul Baiano", "Extremo Oeste Baiano", "Metropolitana de Salvador", "Nordeste Baiano", "Sul Baiano", "Vale São-Franciscano da Bahia"],
  CE: ["Ceará", "Centro-Sul Cearense", "Jaguaribe", "Metropolitana de Fortaleza", "Noroeste Cearense", "Norte Cearense", "Sertões Cearenses", "Sul Cearense"],
  DF: ["Distrito Federal", "Distrito Federal"],
  ES: ["Espírito Santo", "Central Espírito-santense", "Litoral Norte Espírito-santense", "Noroeste Espírito-santense", "Sul Espírito-santense"],
  GO: ["Goiás", "Centro Goiano", "Leste Goiano", "Noroeste Goiano", "Norte Goiano", "Sul Goiano"],
  MA: ["Maranhão", "Centro Maranhense", "Leste Maranhense", "Norte Maranhense", "Oeste Maranhense", "Sul Maranhense"],
  MT: ["Mato Grosso", "Centro-Sul Mato-grossense", "Nordeste Mato-grossense", "Norte Mato-grossense", "Sudeste Mato-grossense", "Sudoeste Mato-grossense"],
  MS: ["Mato Grosso do Sul", "Centro Norte de Mato Grosso do Sul", "Leste de Mato Grosso do Sul", "Pantanais Sul Mato-grossense", "Sudoeste de Mato Grosso do Sul"],
  MG: ["Minas Gerais", "Campo das Vertentes", "Central Mineira", "Jequitinhonha", "Metropolitana de Belo Horizonte", "Noroeste de Minas", "Norte de Minas", "Oeste de Minas", "Sul/Sudoeste de Minas", "Triângulo Mineiro/Alto Paranaíba", "Vale do Mucuri", "Vale do Rio Doce", "Zona da Mata"],
  PA: ["Pará", "Baixo Amazonas", "Marajó", "Metropolitana de Belém", "Nordeste Paraense", "Sudeste Paraense", "Sudoeste Paraense"],
  PB: ["Paraíba", "Agreste Paraibano", "Borborema", "Mata Paraibana", "Sertão Paraibano"],
  PR: ["Paraná", "Centro Ocidental Paranaense", "Centro Oriental Paranaense", "Centro-Sul Paranaense", "Metropolitana de Curitiba", "Noroeste Paranaense", "Norte Central Paranaense", "Norte Pioneiro Paranaense", "Oeste Paranaense", "Sudeste Paranaense", "Sudoeste Paranaense"],
  PE: ["Pernambuco", "Agreste Pernambucano", "Mata Pernambucana", "Metropolitana de Recife", "São Francisco Pernambucano", "Sertão Pernambucano"],
  PI: ["Piauí", "Centro-Norte Piauiense", "Norte Piauiense", "Sudeste Piauiense", "Sudoeste Piauiense"],
  RJ: ["Rio de Janeiro", "Baixadas", "Centro Fluminense", "Metropolitana do Rio de Janeiro", "Noroeste Fluminense", "Norte Fluminense", "Sul Fluminense"],
  RN: ["Rio Grande do Norte", "Agreste Potiguar", "Central Potiguar", "Leste Potiguar", "Oeste Potiguar"],
  RS: ["Rio Grande do Sul", "Centro Ocidental Rio-grandense", "Centro Oriental Rio-grandense", "Metropolitana de Porto Alegre", "Nordeste Rio-grandense", "Noroeste Rio-grandense", "Sudeste Rio-grandense", "Sudoeste Rio-grandense"],
  RO: ["Rondônia", "Leste Rondoniense", "Madeira-Guaporé"],
  RR: ["Roraima", "Norte de Roraima", "Sul de Roraima"],
  SC: ["Santa Catarina", "Grande Florianópolis", "Norte Catarinense", "Oeste Catarinense", "Serrana", "Sul Catarinense", "Vale do Itajaí"],
  SP: ["São Paulo", "Araçatuba", "Araraquara", "Assis", "Bauru", "Campinas", "Itapetininga", "Litoral Sul Paulista", "Macro Metropolitana Paulista", "Marília", "Metropolitana de São Paulo", "Piracicaba", "Presidente Prudente", "Ribeirão Preto", "São José do Rio Preto", "Vale do Paraíba Paulista"],
  SE: ["Sergipe", "Agreste Sergipano", "Leste Sergipano", "Sertão Sergipano"],
  TO: ["Tocantins", "Ocidental do Tocantins", "Oriental do Tocantins"],
};

/** O estado de uma região: a sigla, ou "". */
export const stateCodeOf = (region) => Object.keys(REGIONS).find((uf) => region && REGIONS[uf].lastIndexOf(region) > 0) || "";

/** A cidade dos alertas da Defesa Civil, como fica guardada: {ibge, nome}, ou null. */
export function cleanTown(raw) {
  const { ibge, nome: name } = raw || {};
  return /^\d{7}$/.test(ibge) && typeof name === "string" && name.trim() ? { ibge: String(ibge), nome: name.trim().slice(0, 60) } : null;
}

const DEGREE = { "Perigo Potencial": 1, Perigo: 2, "Grande Perigo": 3 };
export const DEGREE_NAME = ["", "Perigo potencial", "Perigo", "Grande perigo"];
const WEEK = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const pad = (n) => String(n).padStart(2, "0");
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const noBrands = (s) => {
  for (let before; before !== s; ) [before, s] = [s, s.replace(/<[^>]*>/g, "")]; // também as que só aparecem depois de tirar outra
  return s;
};
export const stripHtml = (s) => noBrands(String(s || "")).replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&").replace(/\s+/g, " ").trim();
/** «2026-12-30 14:00:00.0», no horário de Brasília. */
const instant = (s) => {
  const m = /^(\d{4}-\d\d-\d\d) (\d\d:\d\d)/.exec(s || "");
  return m ? Date.parse(`${m[1]}T${m[2]}:00-03:00`) : NaN;
};

/** A lista do INMET: [{id, evento, grau, inicio, fim, texto, regioes}]; o que veio sem gravidade, sem hora ou sem região fica de fora. */
export function readNotices(xml) {
  const out = [];
  for (const [, item] of String(xml || "").matchAll(/<item>([\s\S]*?)<\/item>/g)) {
    const c = {};
    for (const [, name, value] of item.matchAll(/<th[^>]*>([^<]*)<\/th>\s*<td[^>]*>([\s\S]*?)<\/td>/g)) c[name.trim()] = stripHtml(value);
    const id = (/avisos\/rss\/(\d+)/.exec(item) || [])[1];
    const [start, end, degree] = [instant(c["Início"]), instant(c.Fim), DEGREE[c.Severidade]];
    const regions = String(c["Área"] || "").replace(/^[^:]*:/, "").split(",").map((r) => r.trim()).filter(Boolean);
    if (!id || !c.Evento || !degree || !(end > start) || !regions.length || /^cancel/i.test(c.Status || "")) continue;
    // «INMET publica aviso iniciando em: 30/12/2026 00:00.»: a hora já vem à parte
    const text = (c["Descrição"] || "").replace(/^INMET publica aviso[^.]*\.\s*/i, "").slice(0, 400);
    out.push({ id, evento: c.Evento.slice(0, 60), grau: degree, inicio: start, fim: end, texto: text, regioes: regions });
  }
  return out;
}

/** A lista tem a forma de sempre? Sem isto, um INMET que mudasse o formato viraria «nenhum aviso», calado. Vazia, vale: é um dia sem avisos. */
/** A lista respondeu, mas não tem mais o formato que se sabe ler. */
export class UnknownFormat extends Error {}

export function checkFeed(xml) {
  const text = String(xml || "");
  if (!/<(?:rss|channel)\b/.test(text)) throw new Error("a lista de avisos não veio");
  const items = text.match(/<item>/g);
  if (!items) return;
  const known = new Set(Object.values(REGIONS).flatMap((names) => names.slice(1)));
  if (!/<th[^>]*>\s*Evento\s*<\/th>/.test(text) || !/<th[^>]*>\s*Severidade\s*<\/th>/.test(text)) throw new UnknownFormat("a lista de avisos mudou de formato");
  const areas = readNotices(text).flatMap((a) => a.regioes);
  if (areas.length && !areas.some((name) => known.has(name))) throw new UnknownFormat("os nomes das regiões mudaram");
}

/** O aviso na página do INMET (page: a inmet_page da tabela); "" quando ela saiu do ar. */
export const noticeLink = (a, page) => (page ? `${page}/${a.id}` : "");
/** «Tempestade: perigo»; o da Defesa Civil, «Vendaval: alerta da Defesa Civil». */
export const noticeName = (a) => `${a.evento}: ${a.fonte === "defesa" ? "alerta da Defesa Civil" : DEGREE_NAME[a.grau].toLowerCase()}`;

/** «Até hoje às 23:59», «Hoje, das 14:00 às 23:59», «Amanhã, o dia todo», «De hoje às 14:00 até amanhã às 10:00». */
export function whenNotice(a, now = Date.now()) {
  const [src, until, today] = [new Date(a.inicio), new Date(a.fim), new Date(now)];
  const zero = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const day = (d) => {
    const n = Math.round((zero(d) - zero(today)) / 86400000);
    return { 0: "hoje", 1: "amanhã" }[n] || `${WEEK[d.getDay()]}, ${pad(d.getDate())}/${pad(d.getMonth() + 1)}`;
  };
  const h = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  if (a.inicio <= now) return `Até ${day(until)} às ${h(until)}`;
  if (+zero(src) !== +zero(until)) return `De ${day(src)} às ${h(src)} até ${day(until)} às ${h(until)}`;
  return h(src) === "00:00" && h(until) >= "23:00" ? `${capitalize(day(src))}, o dia todo` : `${capitalize(day(src))}, das ${h(src)} às ${h(until)}`;
}

// A Tela cheia, o que o CorrerIA manda para ela (os cartões, a foto, o tempo, os voos, os blocos), conferido antes de aparecer.
import { PALETTE } from "../../helpers/util.js";

/** The icon of each part of a line of the Quadro (the CorrerIA says the kind, never the icon). */
export const PARTE_IC = { temperatura: "thermometer", umidade: "droplet" };
/**
 * The icon of each kind of card (the CorrerIA 1.73.0 says the kind: of the line, cartao.ic, or of the quadro, ic). The same list of the CARTAO_IC of
 * the CorrerIA.
 */
export const CARTAO_IC = {
  frio: "snowflake", calor: "sun", seco: "droplet", vento: "wind", auto: "repeat", ligado: "wind", temperatura: "thermometer", umidade: "droplet",
  luz: "lightbulb", porta: "door-open", trava: "lock", bateria: "battery", tocando: "tv", sem_sinal: "wifi-off", atualizar: "repeat",
  combustivel: "fuel", dinheiro: "wallet", entrada: "trending-up", saida: "trending-down", energia: "zap", sensor: "activity",
  remedio: "pill", rotina: "spray-can", conta: "receipt", manutencao: "wrench", evento: "calendar", tarefa: "list-checks", lista: "list-checks",
  compras: "shopping-cart", repor: "repeat", consumivel: "package", garantia: "shield", fatura: "mail", aviso: "triangle-alert", beneficio: "gift",
  oportunidade: "trending-up", saldo: "wallet", bloco: "notebook-pen", serie: "tv", filme: "clapperboard", jogo: "gamepad-2", livro: "book-open",
  horas: "clock-3", // O Horas do mês do CorrerIA 1.117.0
  voo: "plane", // O Próximo voo do CorrerIA 1.144.0
  nota: "receipt", novidade: "sparkles", recall: "triangle-alert", // O que é novo no InventarIA 1.215.0, pelo CorrerIA 1.159.1
};

/**
 * The own design of each ready quadro (estilo proprio, vis): numeros (each value big in a box), barras (how much each one), estado (a dot per
 * device), agenda (the hour on the left and the line of the day), lista (what to do, with the stripe of the deadline), capas (the films, the series,
 * the games and the books) and cartoes (the cards of 1.143.0). The same drawing as the Gráficos of the CorrerIA.
 */
export const VIS_TIPOS = ["numeros", "barras", "estado", "agenda", "lista", "capas", "cartoes", "voo"];
export const VIS_ALERTA = /destrancad|abert[ao]|desarmad|vazamento|fumaça|monóxido|sem resposta|regar|fraca|atrasad/i;
/** 1.197.0 (o CorrerIA 1.135.0): o que está seguro ou em paz fica verde; destrancado e desarmado não entram (a letra antes). */
export const VIS_OK = /(^|[^\p{L}])(trancad|fechad|armad|em casa|tudo certo|nenhum)/iu;
export const visSegs = (v) => String(v || "").split(" · ").map((x) => x.trim()).filter(Boolean);
export const VIS_CORES = ["ouro", "turquesa", "coral", "indigo", "verde", "rosa", "azul", "laranja", "lilas", "menta", "vermelho"];
/** The color of a cover by the name (the same in the CorrerIA): always the same color for the same title. */
export function visCor(nome) {
  let h = 0;
  for (const ch of String(nome)) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return PALETTE.find((c) => c.id === VIS_CORES[h % VIS_CORES.length]).fill;
}
/** The initials of a cover: the first letters of the first two words, without the article. */
export const visIniciais = (nome) =>
  String(nome)
    .replace(/^(o|a|os|as)\s+/i, "")
    .split(/\s+/)
    .filter((w) => /^[\p{L}\p{N}]/u.test(w))
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
/** The big text of a line of numeros: the big of the card, the first part, or the first piece of the value. */
export const visGrande = (l) => String((l.cartao && l.cartao.grande) || (l.partes && l.partes[0] && l.partes[0].texto) || visSegs(l.valor)[0] || "");

/**
 * The photo of now of the quadro Fotos of the CorrerIA 1.196.0: a copy in its server (…/api/fotos/<code>), in this same address; anything else is
 * not a photo. The CorrerIA draws the order and changes it; here it is only shown.
 */
export const cleanFoto = (v) => (typeof v === "string" && v.length < 400 && /^\/(?:[\w-]+\/)*api\/fotos\/[0-9a-f]{16}$/.test(v) ? v : "");

/** What the CorrerIA sends for the Quadro de sensores, cleaned (only text, a few lines): null when there is nothing to show. */
const TONS = ["atrasado", "hoje", "tocando"];
export function cleanQuadro(q) {
  if (!q || typeof q !== "object") return null;
  const txt = (v, max) => String(v == null ? "" : v).replace(/\s+/g, " ").trim().slice(0, max);
  const num = (v) => typeof v === "number" && Number.isFinite(v) && v >= 0;
  const titulo = txt(q.titulo, 40);
  const de = Number.isInteger(q.de) && q.de > 0 && q.de <= 20 ? q.de : 1;
  const n = Number.isInteger(q.n) && q.n > 0 && q.n <= de ? q.n : 1;
  // The Placar is a page too (the CorrerIA 1.50.0 sends {placar: true}): this app draws its own
  if (q.placar === true) return { placar: true, titulo: titulo || "Placar", n, de, ...(q.tamanho === "compacto" ? { compacto: true } : {}) };
  // What was fixed in this panel is a list of the CorrerIA 1.76.0 too ({fixo}): this app draws it, where the CorrerIA says
  if (FIXOS.includes(q.fixo)) return { fixo: q.fixo, titulo: titulo || q.fixo, n, de };
  if (cleanFoto(q.foto)) {
    const c = q.legenda && typeof q.legenda === "object" ? { titulo: txt(q.legenda.titulo, 120), texto: txt(q.legenda.texto, 600), credito: txt(q.legenda.credito, 160) } : null; // a Foto da NASA do dia
    return { foto: q.foto, titulo: titulo || "Fotos", n, de, ...(c && c.titulo ? { legenda: c } : {}) };
  }
  if (!Array.isArray(q.linhas)) return null;
  const tempo = cleanTempo(q.tempo);
  const linhas = q.linhas
    .filter((l) => l && typeof l === "object")
    .slice(0, 8)
    .map((l) => ({
      nome: txt(l.nome, 60),
      // Até 80 (a promoção do CorrerIA 1.135.0, «R$ 15,99 · Mercado Exemplo · era R$ 19,90 (−20%)», passa de 40)
      valor: txt(l.valor, 80),
      destaque: l.destaque === true,
      // The parts of the line (the Clima da casa
      // of the CorrerIA 1.71.0), each with its icon (PARTE_IC); none, or none known, the valor as text
      ...((ps) => (ps.length ? { partes: ps } : {}))(
        (Array.isArray(l.partes) ? l.partes : [])
          .filter((p) => p && typeof p === "object" && PARTE_IC[p.ic] && txt(p.texto, 20))
          .slice(0, 3)
          .map((p) => ({ ic: p.ic, texto: txt(p.texto, 20) })),
      ),
      // The number of the bar (W of the energy, or the same unit in a list of the person); 1.197.0 (o CorrerIA 1.135.0): de, a escala da linha (a
      // bateria, a umidade: de 0 a 100), e ref, a marca de outro dia (o de ontem dos medidores)
      ...(num(l.n) && l.destaque !== true ? { n: l.n, ...(num(l.de) && l.de > 0 ? { de: l.de } : {}), ...(num(l.ref) ? { ref: l.ref } : {}) } : {}),
      // The late one in red; the card of the line (cartao: its icon, the big text, the mode, the small text); Tocando, o do Tocando agora (o nome da
      // música não vira alerta)
      ...(TONS.includes(l.tom) ? { tom: l.tom } : {}),
      ...((c) => (c ? { cartao: c } : {}))(cleanCartao(l.cartao, txt)),
      ...((v) => (v ? { voo: v } : {}))(cleanVoo(l.voo, txt)),
    }))
    .filter((l) => l.nome || l.valor);
  if (!titulo || !linhas.length) return null;
  // How to show (estilo: cartoes; nothing, the lines of always), the columns (1 to 3) and the icon of the quadro
  const forma = {
    ...(q.estilo === "cartoes" ? { estilo: "cartoes", ...(CARTAO_IC[q.ic] ? { ic: q.ic } : {}) } : {}),
    // The own design (estilo proprio with a known vis); an unknown vis, the lines of always
    ...(q.estilo === "proprio" && VIS_TIPOS.includes(q.vis) ? { estilo: "proprio", vis: q.vis, ...(CARTAO_IC[q.ic] ? { ic: q.ic } : {}) } : {}),
    ...(Number.isInteger(q.colunas) && q.colunas >= 1 && q.colunas <= 3 ? { colunas: q.colunas } : {}),
  };
  return { titulo, linhas, n, de, ...(tempo ? { tempo } : {}), ...forma };
}

/** The card of a line, cleaned: only the known icon and short texts; null without anything. */
function cleanCartao(c, txt) {
  if (!c || typeof c !== "object") return null;
  const out = {
    ...(CARTAO_IC[c.ic] ? { ic: c.ic } : {}),
    ...(txt(c.titulo, 24) ? { titulo: txt(c.titulo, 24) } : {}),
    ...(txt(c.grande, 16) ? { grande: txt(c.grande, 16) } : {}),
    ...(txt(c.pequeno, 30) ? { pequeno: txt(c.pequeno, 30) } : {}),
  };
  return Object.keys(out).length ? out : null;
}

/** O cartão de embarque do quadro Próximo voo (CorrerIA 1.144.0), limpo; null sem código. */
function cleanVoo(v, txt) {
  if (!v || typeof v !== "object") return null;
  const codigo = txt(v.codigo, 12);
  if (!codigo) return null;
  return {
    codigo,
    nota: txt(v.nota, 30),
    origem: txt(v.origem, 8),
    origem_nome: txt(v.origem_nome, 30),
    destino: txt(v.destino, 8),
    destino_nome: txt(v.destino_nome, 30),
    falta: txt(v.falta, 32),
    data: txt(v.data, 12),
    hora: txt(v.hora, 8),
    chegada: txt(v.chegada, 8),
    terminal: txt(v.terminal, 12),
    portao: txt(v.portao, 12),
    situacao: txt(v.situacao, 30),
    atraso: Number.isFinite(Number(v.atraso)) ? Math.max(0, Math.round(Number(v.atraso))) : 0,
  };
}

/**
 * The weather of the CorrerIA 1.53.0
 * ({un, agora: {cond, texto, temp?}, dias: [{curto, cond, texto, max?, min?, chuva?}], ar?: {indice, nivel, palavra, evitar}}), only text and whole numbers;
 * cond is the condition of the Home Assistant (sunny, rainy…), the icon here. null when it is not that.
 */
export const TEMPO_IC = { sunny: "sun", "clear-night": "moon", partlycloudy: "cloud-sun", cloudy: "cloud", fog: "cloud-fog", rainy: "cloud-rain", pouring: "cloud-rain", "lightning-rainy": "cloud-lightning", lightning: "cloud-lightning", snowy: "cloud-snow", "snowy-rainy": "cloud-snow", hail: "cloud-snow", windy: "wind", "windy-variant": "wind", exceptional: "triangle-alert" };
export function cleanTempo(t) {
  if (!t || typeof t !== "object" || !t.agora || typeof t.agora !== "object") return null;
  const txt = (v, max) => String(v == null ? "" : v).replace(/\s+/g, " ").trim().slice(0, max);
  const num = (v) => (typeof v === "number" && Number.isFinite(v) && Math.abs(v) < 1000 ? Math.round(v) : null);
  const cond = (c) => (typeof c === "string" && Object.prototype.hasOwnProperty.call(TEMPO_IC, c) ? c : "");
  const agora = { cond: cond(t.agora.cond), texto: txt(t.agora.texto, 40), temp: num(t.agora.temp) };
  const dias = (Array.isArray(t.dias) ? t.dias : [])
    .filter((d) => d && typeof d === "object")
    .slice(0, 5)
    .map((d) => ({ curto: txt(d.curto, 8), cond: cond(d.cond), texto: txt(d.texto, 40), max: num(d.max), min: num(d.min), chuva: num(d.chuva) }));
  if (!agora.texto && agora.temp == null) return null;
  const ar = t.ar && typeof t.ar === "object" && num(t.ar.indice) != null && txt(t.ar.palavra, 40) ? { indice: num(t.ar.indice), palavra: txt(t.ar.palavra, 40), evitar: txt(t.ar.evitar, 160), bad: !["good", "moderate"].includes(t.ar.nivel) } : null;
  return { un: txt(t.un, 4) || "°C", agora, dias, ...(ar ? { ar } : {}) };
}

/**
 * The two blocks of the CorrerIA 1.50.0 ({esquerda, meio}, each a page or null); null: the Quadro is off there, and the panel is the one of always
 * (the Placar in the middle).
 */
export function cleanBlocos(b) {
  if (!b || typeof b !== "object") return null;
  // The nine blocks of the CorrerIA 1.76.0 (nove: true); the two of before, as they were
  if (BLOCOS9.some((k) => k in b)) return { nove: true, ...Object.fromEntries(BLOCOS9.map((k) => [k, cleanQuadro(b[k])])) };
  return { esquerda: cleanQuadro(b.esquerda), meio: cleanQuadro(b.meio) };
}

/**
 * Three columns, each with the block on top, the middle one and the one at the bottom. What was fixed here (A
 * seguir, Depois, Tarefas do dia, the sheet of the MemorIA and the Placar) is a list the CorrerIA puts in any of them.
 */
export const BLOCOS9 = ["esq_cima", "esq_meio", "esq_baixo", "meio_cima", "meio_meio", "meio_baixo", "dir_cima", "dir_meio", "dir_baixo"];
// O Acontecendo agora (agora) é um fixo à parte do A seguir (aseguir), no bloco que o CorrerIA 1.84.0 disser
export const FIXOS = ["agora", "aseguir", "depois", "tarefasdia", "folha"];

/**
 * What the CorrerIA tells of a quick request ({enviando, texto, resposta, confirmar, erro}); the answer without the marks of the chat (**, the "- "
 * of the lists), a few lines.
 */
export function cleanPedido(p) {
  if (!p || typeof p !== "object") return null;
  const txt = (v, max) => String(v == null ? "" : v).slice(0, max);
  const resposta = txt(p.resposta, 600)
    .replace(/\*\*?([^*]+)\*\*?/g, "$1")
    .replace(/^\s*[-•]\s+/gm, "· ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
  return { enviando: p.enviando === true, texto: txt(p.texto, 300), resposta, confirmar: p.confirmar === true && !p.enviando, erro: txt(p.erro, 200).trim() };
}

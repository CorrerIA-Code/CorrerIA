// A receita de uma página da internet. Quase todo site de receita leva, escondida na página, a receita arrumada que o Google pede (JSON-LD,
// schema.org/Recipe): o nome, os ingredientes, os passos e a foto. Dela sai a folha, sem IA; num site que não a leva, a IA lê o texto da página
// (ai/ai.js). A folha serve ao Cardápio da semana e ao Pôr na lista de compras (services/ingredients.js lê o que está embaixo de Ingredientes).
import { undo } from "../shared/security.js";
import { domainOf } from "../helpers/links.js";
import { needsBrowser } from "../integrations/rendered-page.js";
import { NAME } from "../shared/text-sizes.js";

/** O texto da página que vai para a IA. */
export const MAX_FOR_AI = 60000;

const LETTERS = { aacute: "á", eacute: "é", iacute: "í", oacute: "ó", uacute: "ú", acirc: "â", ecirc: "ê", ocirc: "ô", atilde: "ã", otilde: "õ", agrave: "à", ccedil: "ç", uuml: "ü" };
const SIGNALS = { ordm: "º", ordf: "ª", deg: "°", frac12: "½", frac14: "¼", frac34: "¾", ndash: "–", mdash: "—", hellip: "…", lsquo: "‘", rsquo: "’", ldquo: "“", rdquo: "”", times: "×", bull: "•" };
const letters = (s) =>
  undo(s.replace(/&([a-z]+\d*);/gi, (m, e) => {
    const l = LETTERS[e.toLowerCase()];
    return SIGNALS[e] ?? (l ? (e[0] === e[0].toUpperCase() ? l.toUpperCase() : l) : m);
  }));

/** Um texto da receita numa linha, sem as marcas da página nem as da folha (o negrito, os links e as fotos do MemorIA). */
const row = (v, max = Infinity) => {
  const s = typeof v === "string" || typeof v === "number" ? String(v) : "";
  // duas vezes: há site que manda «&amp;aacute;»
  return letters(letters(s)).replace(/<\/?(?:a|b|i|u|em|strong|span|small|sup|sub|mark)\b[^>]{0,2000}>/gi, "").replace(/<[^>]{1,2000}>/g, " ").replace(/\[/g, "(").replace(/\]/g, ")").replace(/\*\*|\r/g, "").replace(/\s+/g, " ").trim().slice(0, max);
};
const itemList = (v) => (Array.isArray(v) ? v : v == null ? [] : [v]);
// o número do passo sai; o da quantidade fica («1.5 kg», «1.500 g», «2-3 ovos»)
const noNumber = (s) => s.replace(/^(?:(?:passo\s*)?\d{1,2}\s*(?:[.)ºª:](?!\d)|[–-](?!\s*\d))\s*|[-–•*·]\s+)/i, "").trim();
/** Um texto corrido com vários passos: cada linha (ou cada <br>, <p>, <li>) é um. */
const lineBreak = (v) => String(v || "").replace(/<\/?(?:br|p|li|div)\b[^>]*>/gi, "\n").split(/\r?\n/).map((x) => noNumber(row(x))).filter(Boolean);

/** Os passos, com o nome de cada parte («Massa», «Cobertura»): [{parte?, texto}]. */
function stepsOf(v, part = "", level = 0) {
  if (level > 4) return [];
  return itemList(v).flatMap((x) => {
    if (typeof x === "string") return lineBreak(x).map((text) => ({ parte: part, texto: text }));
    if (!x || typeof x !== "object") return [];
    if (x.itemListElement) return stepsOf(x.itemListElement, /section/i.test(String(x["@type"])) ? row(x.name, 80) || part : part, level + 1);
    return lineBreak(x.text || x.name).map((text) => ({ parte: part, texto: text }));
  });
}

/** «PT1H30M» → «1 h 30 min»; o que não é um tempo, vazio. */
export function timeOf(v) {
  const m = /^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:[\d.]+S)?)?$/i.exec(String(v || "").trim());
  const min = m ? (+m[1] || 0) * 1440 + (+m[2] || 0) * 60 + (+m[3] || 0) : 0;
  if (!min || min > 7 * 1440) return "";
  const [h, r] = [Math.floor(min / 60), min % 60];
  return [h ? `${h} h` : "", r ? `${r} min` : ""].filter(Boolean).join(" ");
}

function yieldOf(v) {
  const l = itemList(v).map((x) => row(x && typeof x === "object" ? x.value : x, 60)).filter(Boolean);
  const s = (l.find((x) => /\d.*\p{L}/u.test(x)) || l[0] || "").replace(/^(?:rende|rendimento)\s*:?\s*/i, "");
  return /^\d+$/.test(s) ? `${s} ${s === "1" ? "porção" : "porções"}` : s;
}

const imageOf = (v) => itemList(v).map((x) => (typeof x === "string" ? x : x && (x.url || x.contentUrl))).flatMap(itemList).find((x) => typeof x === "string" && x) || "";

/** As receitas de um JSON-LD, em qualquer fundura dele. */
function finds(o, out, level = 0) {
  if (!o || typeof o !== "object" || level > 8) return out;
  if (!Array.isArray(o) && itemList(o["@type"]).some((t) => /(?:^|\/)Recipe$/.test(String(t)))) out.push(o);
  for (const v of Object.values(o)) finds(v, out, level + 1);
  return out;
}

/** O endereço de uma imagem da página, inteiro. */
const integer = (v, url) => {
  try {
    return v ? new URL(v, url).href : "";
  } catch {
    return "";
  }
};

/** A receita arrumada que a página leva: {titulo, rende, tempo, ingredientes, passos, foto}; null sem uma com ingredientes. */
export function pageRecipe(html, url) {
  const found = [];
  for (const [, body] of String(html || "").matchAll(/<script\b[^>]*application\/ld\+json[^>]*>([\s\S]*?)<\/script[^>]*>/gi)) {
    try {
      // há site que põe a quebra de linha crua dentro do texto, o que o JSON não aceita
      finds(JSON.parse(body.replace(/^\s*<!--|--!?>\s*$/g, "").replace(/[\u0000-\u001f]+/g, " ")), found);
    } catch {
      /* um pedaço que não se lê: vale o próximo */
    }
  }
  const readItems = found.map((r) => ({
    titulo: row(r.name, NAME),
    rende: yieldOf(r.recipeYield),
    tempo: timeOf(r.totalTime) || timeOf(r.cookTime) || timeOf(r.prepTime),
    ingredientes: itemList(r.recipeIngredient || r.ingredients).flatMap((x) => (typeof x === "string" ? lineBreak(x) : [])),
    passos: stepsOf(r.recipeInstructions),
    foto: integer(imageOf(r.image), url),
  })).filter((r) => r.titulo && r.ingredientes.length);
  return readItems.sort((a, b) => b.passos.length + b.ingredientes.length - (a.passos.length + a.ingredientes.length))[0] || null;
}

/** Um <meta> da página (o og:title, o og:image). */
const goalOf = (html, name) => {
  const tag = (html.match(/<meta\b[^>]*>/gi) || []).find((t) => new RegExp(`(?:property|name)\\s*=\\s*["']${name}["']`, "i").test(t));
  const m = tag && /\bcontent\s*=\s*(?:"([^"]*)"|'([^']*)')/i.exec(tag);
  return m ? letters(m[1] ?? m[2]) : "";
};

/** Para a IA, numa página sem a receita arrumada: {titulo, texto, foto}; o texto começa perto dos ingredientes. */
export function pageText(html, url) {
  const h = String(html || "");
  const text = letters(
    h
      .replace(/<!--[\s\S]*?-->/g, " ")
      .replace(/<(script|style|noscript|svg|head|nav|footer|form|iframe|template)\b[\s\S]*?<\/\1\s*>/gi, " ")
      .replace(/<\/?(?:p|br|li|ul|ol|div|h[1-6]|tr|section|article|table|dd|dt)\b[^>]*>/gi, "\n")
      .replace(/<[^>]{1,2000}>/g, " "),
  )
    .split("\n")
    .map((l) => l.replace(/\s+/g, " ").trim())
    .filter(Boolean)
    .join("\n");
  const at = text.search(/ingredientes/i);
  return {
    titulo: row(goalOf(h, "og:title") || (/<title[^>]*>([\s\S]*?)<\/title>/i.exec(h) || [])[1], 120),
    texto: text.slice(Math.max(0, at - 1500)).slice(0, MAX_FOR_AI),
    foto: integer(goalOf(h, "og:image"), url),
  };
}

/** Sem IA: os passos que vêm no texto da página embaixo de «Modo de preparo», até a primeira linha que não é uma frase. */
export function textSteps(text) {
  const l = String(text || "").split("\n");
  const src = l.findIndex((x) => x.length < 60 && /^(?:modo de (?:preparo|fazer|preparar)|como (?:fazer|preparar)|preparo)\b/i.test(x));
  const out = [];
  for (const x of src < 0 ? [] : l.slice(src + 1)) {
    const s = noNumber(row(x));
    if (!s || /^\d{1,2}$/.test(s)) continue; // o número do passo, sozinho numa linha
    if (/^\p{L}[^.!?]{1,60}:$/u.test(s) && !out.length) continue;
    if (s.length < 15 || !/[.!;:)]$/.test(s)) break;
    out.push({ parte: "", texto: s });
  }
  return out;
}

/** O que a IA leu na página, conferido como o do site; null sem ingredientes (a página não é de uma receita). */
export function aiRecipe(d) {
  const o = d && typeof d === "object" ? d : {};
  const l = (v) => itemList(v).flatMap((x) => (typeof x === "string" ? lineBreak(x) : []));
  const r = { titulo: row(o.titulo, NAME), rende: yieldOf(o.rende), tempo: row(o.tempo, 40), ingredientes: l(o.ingredientes), passos: l(o.passos).map((text) => ({ parte: "", texto: text })) };
  return r.titulo && r.ingredientes.length ? r : null;
}

/** Os sites de vídeo e as redes sociais, que o app não lê (tables/video-sites.json). */
export const VIDEO_SITES = "video-sites";
let videoSites = [];
export function checkVideoSites(data) {
  if (!Array.isArray(data && data.sites) || !data.sites.length || data.sites.length > 200 || !data.sites.every((x) => /^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(x))) throw new Error("os sites de vídeo");
}
export const useVideoSites = (data) => void (videoSites = data.sites);
export const isVideo = (url) => {
  const domain = String(domainOf(url) || "").toLowerCase();
  return videoSites.some((site) => domain === site || domain.endsWith(`.${site}`));
};

/** A folha da receita: o nome, o rendimento e o tempo, os ingredientes, o modo de preparo e o link do site. */
export function recipeSheet(r, url) {
  const yields = [r.rende && `Rende ${/^\d/.test(r.rende) ? r.rende : r.rende.toLowerCase()}`, r.tempo].filter(Boolean).join(" · ");
  const steps = [];
  let part = "";
  let n = 0;
  for (const p of r.passos) {
    if (p.parte && p.parte !== part) {
      steps.push(`${p.parte.replace(/:$/, "")}:`);
      n = 0;
    }
    part = p.parte;
    steps.push(`${(n += 1)}. ${p.texto}`);
  }
  return [
    r.titulo,
    ...(yields ? [yields] : []),
    "",
    "**Ingredientes**",
    ...r.ingredientes.map((x) => (/:$/.test(x) ? x : `- ${x}`)),
    ...(steps.length ? ["", "**Modo de preparo**", ...steps] : []),
    "",
    `[Receita do site ${domainOf(url)}](${url.replace(/\(/g, "%28").replace(/\)/g, "%29")})`,
  ].join("\n");
}

const coded = (code, message) => Object.assign(new Error(message), { code });

/**
 * A receita de um link: {texto (a folha), titulo, site, foto (o endereço da imagem), provider? (a IA que leu)}. paginas: integrations/web-page.js;
 * ia: ({titulo, texto}) => {dados, provider}, ou null com a IA desligada ou sem nenhuma; navegador: (url) => {url, html}, a página que veio em branco, depois
 * de pronta (integrations/rendered-page.js).
 */
export async function readRecipe(address, { paginas: pages, ia = null, navegador: browser = null }) {
  const request = String(address || "").trim();
  if (isVideo(/^https?:/i.test(request) ? request : `https://${request}`)) throw coded("video", "O MemorIA não lê vídeos nem redes sociais. Cole o link de um site de receitas, ou o texto dela em Colar mensagem.");
  let { url, html } = await pages.html(request).catch((err) => {
    if (err.code === "barrou") err.message += " Copie o texto da receita e use Colar mensagem.";
    throw err;
  });
  let r = pageRecipe(html, url);
  if (!r && browser && needsBrowser(html) && !/ingredientes/i.test(pageText(html, url).texto)) {
    ({ url, html } = await browser(url).catch((err) => {
      err.message += " Você também pode copiar o texto da receita e usar Colar mensagem.";
      throw err;
    }));
    r = pageRecipe(html, url);
  }
  const page = r && r.passos.length ? null : pageText(html, url);
  if (r && !r.passos.length) r = { ...r, passos: textSteps(page.texto) };
  let providerName = null;
  if (!r || !r.passos.length) {
    try {
      if (!ia) throw coded("sem_receita", "Este site não entrega a receita pronta, e o MemorIA precisa da IA para ler a página. Copie o texto da receita e use Colar mensagem.");
      const read = await ia({ titulo: page.titulo, texto: page.texto });
      const newOne = aiRecipe(read.dados);
      if (!newOne && !r) throw coded("sem_receita", "Não achei uma receita nesta página. Cole o endereço da página da receita.");
      if (newOne) {
        r = { ...newOne, foto: (r && r.foto) || page.foto };
        providerName = read.provider;
      }
    } catch (err) {
      if (!r) throw err; // com os ingredientes do site, a folha sai sem o modo de preparo
    }
  }
  return { texto: recipeSheet(r, url), titulo: r.titulo, site: domainOf(url), foto: r.foto, passos: r.passos.length, ...(providerName ? { provider: providerName } : {}) };
}

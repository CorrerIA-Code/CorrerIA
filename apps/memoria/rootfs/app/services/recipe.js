// A receita de uma página da internet. Quase todo site de receita leva, escondida na página, a receita arrumada que o Google pede (JSON-LD,
// schema.org/Recipe): o nome, os ingredientes, os passos e a foto. Dela sai a folha, sem IA; num site que não a leva, a IA lê o texto da página
// (ai/ai.js). A folha serve ao Cardápio da semana e ao Pôr na lista de compras (services/ingredients.js lê o que está embaixo de Ingredientes).
import { desfazer } from "../shared/security.js";
import { domainOf } from "../helpers/links.js";
import { needsBrowser } from "../integrations/rendered-page.js";

const MAX_INGREDIENTES = 80;
const MAX_PASSOS = 60;
/** O texto da página que vai para a IA. */
export const MAX_PARA_IA = 16000;

const LETRAS = { aacute: "á", eacute: "é", iacute: "í", oacute: "ó", uacute: "ú", acirc: "â", ecirc: "ê", ocirc: "ô", atilde: "ã", otilde: "õ", agrave: "à", ccedil: "ç", uuml: "ü" };
const SINAIS = { ordm: "º", ordf: "ª", deg: "°", frac12: "½", frac14: "¼", frac34: "¾", ndash: "–", mdash: "—", hellip: "…", lsquo: "‘", rsquo: "’", ldquo: "“", rdquo: "”", times: "×", bull: "•" };
const letras = (s) =>
  desfazer(s.replace(/&([a-z]+\d*);/gi, (m, e) => {
    const l = LETRAS[e.toLowerCase()];
    return SINAIS[e] ?? (l ? (e[0] === e[0].toUpperCase() ? l.toUpperCase() : l) : m);
  }));

/** Um texto da receita numa linha, sem as marcas da página nem as da folha (o negrito, os links e as fotos do MemorIA). */
const linha = (v, max = 1500) => {
  const s = typeof v === "string" || typeof v === "number" ? String(v) : "";
  // duas vezes: há site que manda «&amp;aacute;»
  return letras(letras(s)).replace(/<\/?(?:a|b|i|u|em|strong|span|small|sup|sub|mark)\b[^>]{0,2000}>/gi, "").replace(/<[^>]{1,2000}>/g, " ").replace(/\[/g, "(").replace(/\]/g, ")").replace(/\*\*|\r/g, "").replace(/\s+/g, " ").trim().slice(0, max);
};
const lista = (v) => (Array.isArray(v) ? v : v == null ? [] : [v]);
const semNumero = (s) => s.replace(/^(?:(?:passo\s*)?\d{1,2}\s*[.)ºª:–-]\s*|[-–•*·]\s+)/i, "").trim();
/** Um texto corrido com vários passos: cada linha (ou cada <br>, <p>, <li>) é um. */
const quebra = (v) => String(v || "").replace(/<\/?(?:br|p|li|div)\b[^>]*>/gi, "\n").split(/\r?\n/).map((x) => semNumero(linha(x))).filter(Boolean);

/** Os passos, com o nome de cada parte («Massa», «Cobertura»): [{parte?, texto}]. */
function passosDe(v, parte = "", nivel = 0) {
  if (nivel > 4) return [];
  return lista(v).flatMap((x) => {
    if (typeof x === "string") return quebra(x).map((texto) => ({ parte, texto }));
    if (!x || typeof x !== "object") return [];
    if (x.itemListElement) return passosDe(x.itemListElement, /section/i.test(String(x["@type"])) ? linha(x.name, 80) || parte : parte, nivel + 1);
    return quebra(x.text || x.name).map((texto) => ({ parte, texto }));
  });
}

/** «PT1H30M» → «1 h 30 min»; o que não é um tempo, vazio. */
export function tempoDe(v) {
  const m = /^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:[\d.]+S)?)?$/i.exec(String(v || "").trim());
  const min = m ? (+m[1] || 0) * 1440 + (+m[2] || 0) * 60 + (+m[3] || 0) : 0;
  if (!min || min > 7 * 1440) return "";
  const [h, r] = [Math.floor(min / 60), min % 60];
  return [h ? `${h} h` : "", r ? `${r} min` : ""].filter(Boolean).join(" ");
}

function rendeDe(v) {
  const l = lista(v).map((x) => linha(x && typeof x === "object" ? x.value : x, 60)).filter(Boolean);
  const s = (l.find((x) => /\d.*\p{L}/u.test(x)) || l[0] || "").replace(/^(?:rende|rendimento)\s*:?\s*/i, "");
  return /^\d+$/.test(s) ? `${s} ${s === "1" ? "porção" : "porções"}` : s;
}

const imagemDe = (v) => lista(v).map((x) => (typeof x === "string" ? x : x && (x.url || x.contentUrl))).flatMap(lista).find((x) => typeof x === "string" && x) || "";

/** As receitas de um JSON-LD, em qualquer fundura dele. */
function acha(o, out, nivel = 0) {
  if (!o || typeof o !== "object" || nivel > 8) return out;
  if (!Array.isArray(o) && lista(o["@type"]).some((t) => /(?:^|\/)Recipe$/.test(String(t)))) out.push(o);
  for (const v of Object.values(o)) acha(v, out, nivel + 1);
  return out;
}

/** O endereço de uma imagem da página, inteiro. */
const inteiro = (v, url) => {
  try {
    return v ? new URL(v, url).href : "";
  } catch {
    return "";
  }
};

/** A receita arrumada que a página leva: {titulo, rende, tempo, ingredientes, passos, foto}; null sem uma com ingredientes. */
export function receitaDaPagina(html, url) {
  const achadas = [];
  for (const [, corpo] of String(html || "").matchAll(/<script\b[^>]*application\/ld\+json[^>]*>([\s\S]*?)<\/script[^>]*>/gi)) {
    try {
      // há site que põe a quebra de linha crua dentro do texto, o que o JSON não aceita
      acha(JSON.parse(corpo.replace(/^\s*<!--|--!?>\s*$/g, "").replace(/[\u0000-\u001f]+/g, " ")), achadas);
    } catch {
      /* um pedaço que não se lê: vale o próximo */
    }
  }
  const lidas = achadas.map((r) => ({
    titulo: linha(r.name, 120),
    rende: rendeDe(r.recipeYield),
    tempo: tempoDe(r.totalTime) || tempoDe(r.cookTime) || tempoDe(r.prepTime),
    ingredientes: lista(r.recipeIngredient || r.ingredients).flatMap((x) => (typeof x === "string" ? quebra(x) : [])).map((x) => x.slice(0, 200)).slice(0, MAX_INGREDIENTES),
    passos: passosDe(r.recipeInstructions).slice(0, MAX_PASSOS),
    foto: inteiro(imagemDe(r.image), url),
  })).filter((r) => r.titulo && r.ingredientes.length);
  return lidas.sort((a, b) => b.passos.length + b.ingredientes.length - (a.passos.length + a.ingredientes.length))[0] || null;
}

/** Um <meta> da página (o og:title, o og:image). */
const metaDe = (html, nome) => {
  const tag = (html.match(/<meta\b[^>]*>/gi) || []).find((t) => new RegExp(`(?:property|name)\\s*=\\s*["']${nome}["']`, "i").test(t));
  const m = tag && /\bcontent\s*=\s*(?:"([^"]*)"|'([^']*)')/i.exec(tag);
  return m ? letras(m[1] ?? m[2]) : "";
};

/** Para a IA, numa página sem a receita arrumada: {titulo, texto, foto}; o texto começa perto dos ingredientes. */
export function textoDaPagina(html, url) {
  const h = String(html || "");
  const texto = letras(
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
  const em = texto.search(/ingredientes/i);
  return {
    titulo: linha(metaDe(h, "og:title") || (/<title[^>]*>([\s\S]*?)<\/title>/i.exec(h) || [])[1], 120),
    texto: texto.slice(Math.max(0, em - 1500)).slice(0, MAX_PARA_IA),
    foto: inteiro(metaDe(h, "og:image"), url),
  };
}

/** Sem IA: os passos que vêm no texto da página embaixo de «Modo de preparo», até a primeira linha que não é uma frase. */
export function passosDoTexto(texto) {
  const l = String(texto || "").split("\n");
  const de = l.findIndex((x) => x.length < 60 && /^(?:modo de (?:preparo|fazer|preparar)|como (?:fazer|preparar)|preparo)\b/i.test(x));
  const out = [];
  for (const x of de < 0 ? [] : l.slice(de + 1)) {
    const s = semNumero(linha(x));
    if (!s || /^\d{1,2}$/.test(s)) continue; // o número do passo, sozinho numa linha
    if (/^\p{L}[^.!?]{1,60}:$/u.test(s) && !out.length) continue;
    if (s.length < 15 || !/[.!;:)]$/.test(s)) break;
    out.push({ parte: "", texto: s });
  }
  return out.slice(0, MAX_PASSOS);
}

/** O que a IA leu na página, conferido como o do site; null sem ingredientes (a página não é de uma receita). */
export function receitaDaIa(d) {
  const o = d && typeof d === "object" ? d : {};
  const l = (v) => lista(v).flatMap((x) => (typeof x === "string" ? quebra(x) : []));
  const r = { titulo: linha(o.titulo, 120), rende: rendeDe(o.rende), tempo: linha(o.tempo, 40), ingredientes: l(o.ingredientes).map((x) => x.slice(0, 200)).slice(0, MAX_INGREDIENTES), passos: l(o.passos).slice(0, MAX_PASSOS).map((texto) => ({ parte: "", texto })) };
  return r.titulo && r.ingredientes.length ? r : null;
}

/** Um vídeo (ou uma rede social), que o app não lê? */
export const ehVideo = (url) => /(?:^|\.)(?:instagram\.com|tiktok\.com|youtube\.com|youtu\.be|facebook\.com|fb\.watch|kwai\.com)$/i.test(domainOf(url));

/** A folha da receita: o nome, o rendimento e o tempo, os ingredientes, o modo de preparo e o link do site. */
export function folhaDaReceita(r, url) {
  const rende = [r.rende && `Rende ${/^\d/.test(r.rende) ? r.rende : r.rende.toLowerCase()}`, r.tempo].filter(Boolean).join(" · ");
  const passos = [];
  let parte = "";
  let n = 0;
  for (const p of r.passos) {
    if (p.parte && p.parte !== parte) {
      passos.push(`${p.parte.replace(/:$/, "")}:`);
      n = 0;
    }
    parte = p.parte;
    passos.push(`${(n += 1)}. ${p.texto}`);
  }
  return [
    r.titulo,
    ...(rende ? [rende] : []),
    "",
    "**Ingredientes**",
    ...r.ingredientes.map((x) => (/:$/.test(x) ? x : `- ${x}`)),
    ...(passos.length ? ["", "**Modo de preparo**", ...passos] : []),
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
export async function lerReceita(endereco, { paginas, ia = null, navegador = null }) {
  const pedido = String(endereco || "").trim();
  if (ehVideo(/^https?:/i.test(pedido) ? pedido : `https://${pedido}`)) throw coded("video", "O MemorIA não lê vídeos nem redes sociais. Cole o link de um site de receitas, ou o texto dela em Colar mensagem.");
  let { url, html } = await paginas.html(pedido).catch((err) => {
    if (err.code === "barrou") err.message += " Copie o texto da receita e use Colar mensagem.";
    throw err;
  });
  let r = receitaDaPagina(html, url);
  if (!r && navegador && needsBrowser(html) && !/ingredientes/i.test(textoDaPagina(html, url).texto)) {
    ({ url, html } = await navegador(url).catch((err) => {
      err.message += " Você também pode copiar o texto da receita e usar Colar mensagem.";
      throw err;
    }));
    r = receitaDaPagina(html, url);
  }
  const pagina = r && r.passos.length ? null : textoDaPagina(html, url);
  if (r && !r.passos.length) r = { ...r, passos: passosDoTexto(pagina.texto) };
  let provider = null;
  if (!r || !r.passos.length) {
    try {
      if (!ia) throw coded("sem_receita", "Este site não entrega a receita pronta, e o MemorIA precisa da IA para ler a página. Copie o texto da receita e use Colar mensagem.");
      const lida = await ia({ titulo: pagina.titulo, texto: pagina.texto });
      const nova = receitaDaIa(lida.dados);
      if (!nova && !r) throw coded("sem_receita", "Não achei uma receita nesta página. Cole o endereço da página da receita.");
      if (nova) {
        r = { ...nova, foto: (r && r.foto) || pagina.foto };
        provider = lida.provider;
      }
    } catch (err) {
      if (!r) throw err; // com os ingredientes do site, a folha sai sem o modo de preparo
    }
  }
  return { texto: folhaDaReceita(r, url), titulo: r.titulo, site: domainOf(url), foto: r.foto, passos: r.passos.length, ...(provider ? { provider } : {}) };
}

// A página que só se monta num navegador, lida pelo Leitor de página do CorrerIA (POST /api/central/pagina; o contrato está no contract-central.md, na skill
// ai-standards). O MemorIA só pede depois que a leitura simples (web-page.js) abriu a página e ela veio em branco.
import { readCentral } from "../shared/correria.js";

const LEITOR = "Mais › Configurações › Integrações › Leitor de página";
const LIGAR = `Essa página só aparece num navegador. No CorrerIA, ligue ${LEITOR}.`;
const LIGAR_OS_DOIS = "Essa página só aparece num navegador. Ligue Usar com o CorrerIA em Mais › Configurações › Integrações › CorrerIA e, no CorrerIA, o Leitor de página.";
const LITTLE = 400; // letras à vista: menos que isso, com scripts, a página ainda não se montou

const coded = (message) => Object.assign(new Error(message), { code: "navegador" });

/** A página veio vazia, só com os scripts? */
export function needsBrowser(html) {
  const h = String(html || "");
  if (!/<script\b/i.test(h)) return false;
  if (/<(?:div|main|app-root)\b[^>]*\bid=["']?(?:root|app|__next|__nuxt|___gatsby|q-app|main)["']?[^>]*>\s*<\//i.test(h)) return true;
  const visible = h.replace(/<(script|style|noscript|template|svg|head)\b[^>]*>[\s\S]*?<\/\1\s*>|<[^>]*>/gi, " ").replace(/\s+/g, " ").trim();
  return visible.length < LITTLE;
}

/** A página depois de pronta: {url, html}. O erro (code: navegador) diz o que houve ou onde ligar. */
export async function renderedPage(correria, url) {
  const central = correria.enabled() ? readCentral(correria.centralFile) : null;
  if (!central || !central.pagina) throw coded(correria.enabled() ? LIGAR : LIGAR_OS_DOIS);
  const r = await correria._askFor(central, central.pagina, { url }, "O Leitor de página do CorrerIA").catch((err) => {
    throw coded(err.message);
  });
  if (!r || typeof r.html !== "string" || !r.html) throw coded("Não deu para ler a resposta do Leitor de página. Tente de novo.");
  return { url: typeof r.url === "string" && /^https?:/i.test(r.url) ? r.url : url, html: r.html };
}

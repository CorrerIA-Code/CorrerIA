// O toque numa etiqueta de encostar, que o aplicativo do Android leu (android/phone). A etiqueta só tem um código sorteado: quem sabe o que ele faz são
// o CronologIA (marca o Feito) e o InventarIA (abre o lugar), cada um com a própria barreira de quem abre.
import { doPainel } from "./addresses.js";
import { Recusa } from "./people.js";

const WHO_KNOWS = ["cronologia", "inventario"];
const WAIT = 15 * 1000; // o celular espera 20
const CODE = /^[\w-]{22}$/;
const TOUCH_ID = /^[\w-]{16,40}$/;

/** O que um app diz do código; null quando ele não conhece ou não é da pessoa; undefined quando não respondeu. */
async function ask(portao, req, app, person, body) {
  try {
    const r = await fetch(`${app.url}/api/etiqueta/toque`, { method: "POST", body, redirect: "error", signal: AbortSignal.timeout(WAIT / WHO_KNOWS.length), headers: { "content-type": "application/json", ...portao._deQuem(req, app, person) } });
    if (r.status >= 500) return undefined;
    const d = r.status === 200 ? await r.json() : null;
    return d && d.conhece === true ? d : null;
  } catch (e) {
    portao.log(`Portão: o ${app.nome} não respondeu à etiqueta:`, e.message);
    return undefined;
  }
}

/**
 * {codigo, toque (o número dele), idade_ms (há quanto tempo foi), pessoa (quem encostou)} → {titulo, frase}, {lugar}, {repetido: true} ou
 * {nada: true}. 503: um app não respondeu e nenhum outro conhece o código, e o celular manda de novo.
 */
export async function tagTouch(portao, req, person, d) {
  const fits = (v, shape) => typeof v === "string" && shape.test(v);
  if (!fits(d.codigo, CODE) || !fits(d.toque, TOUCH_ID) || !Number.isFinite(d.idade_ms) || d.idade_ms < 0) throw new Recusa("Esta etiqueta não é do CorrerIA.");
  if (d.pessoa && d.pessoa !== person.login) throw new Recusa("Este toque é de outra pessoa.", 409); // outra pessoa entrou enquanto ele esperava
  const body = JSON.stringify({ codigo: d.codigo, toque: d.toque, idade_ms: d.idade_ms });
  let silent = false;
  for (const id of WHO_KNOWS) {
    const app = portao.apps.find((a) => a.id === id);
    if (!app || !portao.podeAbrir(app, person)) continue;
    const r = await ask(portao, req, app, person, body);
    if (r === undefined) silent = true;
    if (!r) continue;
    if (r.repetido) return { repetido: true };
    const place = r.lugar && doPainel(r.lugar);
    return place ? { lugar: place } : { titulo: String(r.titulo || "").slice(0, 200), frase: String(r.frase || "").slice(0, 400) };
  }
  if (silent) throw new Recusa("O CronologIA ou o InventarIA não respondeu. Encoste de novo daqui a pouco.", 503);
  return { nada: true };
}

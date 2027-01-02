/* Roda uma expressão dentro da página de verdade, numa casa dada: recebe [{cfg, of, similar, api, run}] e devolve o que cada `run` dá (também a promessa dele). Quem chama é o on_screen, do
   page_functions.py. */
import { openPage } from "./_page.mjs";

const inside = openPage(["DEPARTMENTS", "MKT", "NORMS", "SIMILAR_ONES", "STORE_GENERICS", "DISCOUNT_NAME"]);
const open = inside("(h) => { setD(h.of || {versao: 2, categorias: [], lista: []}); indexes(); setState(normalizes(h.cfg)); storeAnswers({...h.api, parecidos: h.similar}); }");

let text = "";
for await (const part of process.stdin) text += part;
const answers = [];
for (const h of JSON.parse(text)) { open(h); answers.push((await inside(`(${h.run})`)) ?? null); }
process.stdout.write(JSON.stringify(answers));

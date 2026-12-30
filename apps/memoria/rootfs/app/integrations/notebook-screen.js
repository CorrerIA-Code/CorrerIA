// O NotebookLM pelo CorrerIA, e o que há de novo para a tela.
import { default as path } from "node:path";
import { rememberScreen, storedScreen } from "../shared/correria.js";
import { featuresOf } from "../ai/tools.js";
import { withMealPlan } from "../services/week-menu.js";
import { log } from "../shared/http.js";
import { DATA_DIR, store, outside, correriaOn, notebook, nbOn, shoppingOn, equipsOn } from "../services/context.js";
import { correria, integration } from "../services/wiring.js";

// Mais › Configurações › Integrações › CorrerIA (off unless turned on; it doesn't need Usar IA: the AI is the CorrerIA's, the Claude's or the
// Gemini's): o correria.json leva também a tela (o endereço da tela no navegador, do X-Ingress-Path, guardado em /data/tela.txt) e os novos (o que o
// + daqui cria, só o que está ligado), e o CorrerIA abre a janela de cadastro daqui por cima dele (<tela>/?novo=<tipo>&janela=1)
const SCREEN_FILE = path.join(DATA_DIR, "tela.txt");
export let screen = storedScreen(SCREEN_FILE);
export const featuresHere = () => featuresOf(store.data.app, { notebook: nbOn(), compras: shoppingOn(), cardapio: withMealPlan(outside.data).length > 0 });
export const notebookScreen = () => notebook.toScreen(outside.data, nbOn());
/** Manda o bloco (a tela, a ferramenta e o «Mandar de novo quando mudar»); a tela de todos ouve o status. */
export function sendToNotebook(block) {
  if (!nbOn()) throw Object.assign(new Error("O Gemini Notebook não está conectado no CorrerIA."), { code: "invalid_format" });
  if (block.so) throw Object.assign(new Error("Um bloco com Só eu vejo não vai para o Gemini Notebook."), { code: "invalid_format" });
  const r = notebook.doSend(outside.data, block, { cats: store.data.app.cats_off !== true });
  log.info(`Gemini Notebook: o bloco ${block.id} foi para a fila do CorrerIA${r.partes > 1 ? ` (${r.partes} partes)` : ""}`);
  return { ...r, evento: { kind: "notebook", notebook: notebookScreen() } };
}
/** O que o + daqui cria, na ordem dele (a folha, o bloco e, em Mais › Categorias, a categoria); sem as categorias, sem ela. */
export function newFromHere() {
  return [
    { tipo: "folha", nome: "Folha", ic: "notebook-text" },
    { tipo: "bloco", nome: "Bloco", ic: "notebook" },
    ...(store.data.app.cats_off === true ? [] : [{ tipo: "categoria", nome: "Categoria", ic: "tag" }]),
  ];
}
/** Um pedido da tela (pelo ingress): o endereço dela, guardado; mudou, o correria.json de novo. */
export function noteScreen(req) {
  const t = rememberScreen(req.headers, SCREEN_FILE);
  screen = t.tela;
  if (t.mudou && correriaOn()) correria.publish();
  if (t.mudou && equipsOn()) integration.publish(); // O InventarIA abre a Nova folha daqui pela tela
}

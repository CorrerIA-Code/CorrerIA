// O NotebookLM pelo CorrerIA, e o que há de novo para a tela.
import { default as path } from "node:path";
import { lembrarTela, telaGuardada } from "../shared/correria.js";
import { recursosDe } from "../ai/ferramentas.js";
import { comCardapio } from "../services/cardapio.js";
import { log } from "../shared/http.js";
import { DATA_DIR, store, fora, correriaOn, notebook, nbOn, comprasOn, equipsOn } from "../services/context.js";
import { correria, integracao } from "../services/wiring.js";

// Mais › Configurações › Integrações › CorrerIA (off unless turned on; it doesn't need Usar IA: the AI is the CorrerIA's, the Claude's or the
// Gemini's): o correria.json leva também a tela (o endereço da tela no navegador, do X-Ingress-Path, guardado em /data/tela.txt) e os novos (o que o
// + daqui cria, só o que está ligado), e o CorrerIA abre a janela de cadastro daqui por cima dele (<tela>/?novo=<tipo>&janela=1)
const TELA_FILE = path.join(DATA_DIR, "tela.txt");
export let tela = telaGuardada(TELA_FILE);
export const recursosAqui = () => recursosDe(store.data.app, { notebook: nbOn(), compras: comprasOn(), cardapio: comCardapio(fora.data).length > 0 });
export const notebookTela = () => notebook.paraTela(fora.data, nbOn());
/** Manda o bloco (a tela, a ferramenta e o «Mandar de novo quando mudar»); a tela de todos ouve o status. */
export function mandarAoNotebook(block) {
  if (!nbOn()) throw Object.assign(new Error("O Gemini Notebook não está conectado no CorrerIA."), { code: "invalid_format" });
  if (block.so) throw Object.assign(new Error("Um bloco com Só eu vejo não vai para o Gemini Notebook."), { code: "invalid_format" });
  const r = notebook.mandar(fora.data, block, { cats: store.data.app.cats_off !== true });
  log.info(`Gemini Notebook: o bloco ${block.id} foi para a fila do CorrerIA${r.partes > 1 ? ` (${r.partes} partes)` : ""}`);
  return { ...r, evento: { kind: "notebook", notebook: notebookTela() } };
}
/** O que o + daqui cria, na ordem dele (a folha, o bloco e, em Mais › Categorias, a categoria); sem as categorias, sem ela. */
export function novosDaqui() {
  return [
    { tipo: "folha", nome: "Folha", ic: "notebook-text" },
    { tipo: "bloco", nome: "Bloco", ic: "notebook" },
    ...(store.data.app.cats_off === true ? [] : [{ tipo: "categoria", nome: "Categoria", ic: "tag" }]),
  ];
}
/** Um pedido da tela (pelo ingress): o endereço dela, guardado; mudou, o correria.json de novo. */
export function notarTela(req) {
  const t = lembrarTela(req.headers, TELA_FILE);
  tela = t.tela;
  if (t.mudou && correriaOn()) correria.publish();
  if (t.mudou && equipsOn()) integracao.publish(); // O InventarIA abre a Nova folha daqui pela tela
}

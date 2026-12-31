// As opções do bloco que a IA muda além do nome, da cor e do horário (tools.js): o Fica no Agora, o Só eu vejo e o Gemini Notebook, com as mesmas
// regras do Ajustes do bloco; e os erros das ferramentas.
import { durOk } from "../services/schedule.js";

export class ToolError extends Error {}
export class UnknownTool extends Error {}

export const has = (a, k) => a[k] !== undefined && a[k] !== null;
export const catsOn = (store) => (store.data.app || {}).cats_off !== true;
export const CATS_OFF = "Usar categorias está desligado no MemorIA (Mais › Configurações › Opções). Para ligar: memoria_mudar_opcoes com usar_categorias: true.";
export const ownersOn = (store) => (store.data.app || {}).owners_off !== true;
/** De quem o bloco é; "" com o Controle por pessoa desligado (o dono continua guardado). */
export const ownerOf = (store, b) => (ownersOn(store) ? b.owner || "" : "");
export const OWNERS_OFF = "O Controle por pessoa está desligado no MemorIA (Mais › Configurações › Opções). Para ligar: memoria_mudar_opcoes com controle_por_pessoa: true.";
export const HIDDEN = "Agora só quem pediu vê o bloco, na tela do MemorIA; daqui ele some. Para desligar, o Ajustes do bloco.";
export const NO_NOTEBOOK = "O Gemini Notebook não está conectado no CorrerIA: conecte em CorrerIA › Integrações › Gemini Notebook.";

/** O Fica no Agora pedido ({dur}, ou {} sem mudança), como na tela: só com um horário; sem nenhum, o tempo que havia sai junto. */
export function stays(a, before, opensAlone) {
  if (!has(a, "fica_no_agora")) return before && !opensAlone ? { dur: 0 } : {};
  const dur = a.fica_no_agora;
  if (dur !== 0 && !durOk(dur)) throw new ToolError("fica_no_agora: de 5 a 1440 minutos, de 5 em 5; ou 0, até o próximo.");
  if (dur && !opensAlone) throw new ToolError("O fica_no_agora só vale com um horário: mande também quando abre.");
  return { dur };
}

/** Só eu vejo, como o Ajustes do bloco: o bloco passa a ser de quem pede (login: o do Home Assistant, da pessoa da casa). */
export function mineOnly(store, a, { login = "", pessoa: person = "" }) {
  if (!has(a, "so_eu_vejo")) return {};
  if (!ownersOn(store)) throw new ToolError(OWNERS_OFF);
  if (typeof a.so_eu_vejo !== "boolean") throw new ToolError("so_eu_vejo: true (só quem pede vê).");
  if (!a.so_eu_vejo) throw new ToolError("Um bloco Só eu vejo não aparece aqui: quem ligou desliga na tela do MemorIA, no Ajustes do bloco.");
  if (!login) throw new ToolError("Não sei qual é o login de quem pede: ligue o Só eu vejo na tela do MemorIA, no Ajustes do bloco.");
  if (a.gemini_notebook || a.gemini_notebook_sozinho) throw new ToolError("Um bloco Só eu vejo não vai para o Gemini Notebook, que é da casa. Mande um ou o outro.");
  return { so: login, owner: person };
}

/** O Gemini Notebook do bloco e o Mandar de novo quando mudar ({nb, nb_auto}); ligar pede o CorrerIA conectado (notebook, do server.js). */
export function toNotebook(a, { notebook = null }) {
  const out = {};
  for (const [k, field] of [["gemini_notebook", "nb"], ["gemini_notebook_sozinho", "nb_auto"]]) {
    if (!has(a, k)) continue;
    if (typeof a[k] !== "boolean") throw new ToolError(`${k}: true (ligar) ou false (desligar).`);
    if (a[k] && !notebook) throw new ToolError(NO_NOTEBOOK);
    out[field] = a[k];
  }
  if (out.nb_auto) out.nb = true;
  return out;
}

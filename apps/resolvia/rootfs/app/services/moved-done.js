// A tarefa concluída que muda de lista, pela tela ou por uma ferramenta: chega concluída, e a conclusão continua a de antes. O Home Assistant só cria
// tarefa pendente, então ela entra e é concluída em seguida, sem contar de novo no histórico, nos pontos nem na repetição.
import { log } from "../shared/http.js";
import { historyLog, rawItems, todoStates } from "./context.js";
import { appSend, recurring } from "./lists.js";
import { restore } from "./wiring.js";
import { movePoints, pointsDidNotMove } from "./points.js";

const UPDATE = 4; // UPDATE_TODO_ITEM
const TRIES = 5; // a lista de longe pode demorar um pouco para mostrar a nova
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

/** O uid da que acabou de entrar com esse nome, ou "". */
async function uidOfNew(list, summary, before) {
  for (let n = 0; n < TRIES; n++) {
    if (n) await pause(400);
    const { items } = (await appSend({ type: "todo/item/list", entity_id: list })) || {};
    const made = (items || []).find((i) => i.uid && i.summary === summary && !before.has(i.uid));
    if (made) return made.uid;
  }
  return "";
}

/** msg: o add_item, com feita: {entity_id, uid}, a de antes. A que alguém reabriu no meio do caminho, ou a lista que não deixa concluir: entra pendente. */
export async function addDone({ feita: from, ...msg }) {
  const [list] = [].concat(msg.target.entity_id);
  const summary = String(msg.service_data.item || "");
  const features = Number(((todoStates.get(list) || {}).attributes || {}).supported_features) || 0;
  const was = (rawItems.get(from.entity_id) || []).find((i) => i.uid === from.uid);
  if (!was || was.status !== "completed" || !(features & UPDATE)) return appSend(msg);
  const before = new Set((rawItems.get(list) || []).map((i) => i.uid));
  const notNew = restore.expect(list, summary); // para os Gráficos, não é uma tarefa criada agora
  const out = await appSend(msg).catch((err) => {
    notNew();
    throw err;
  });
  let uid = "";
  try {
    uid = await uidOfNew(list, summary, before);
    if (!uid) throw new Error("ela não apareceu na lista");
    historyLog.moved(list, uid, from);
    recurring.moved(list, uid, from);
    movePoints(from, { entity_id: list, uid });
    await appSend({ type: "call_service", domain: "todo", service: "update_item", service_data: { item: uid, status: "completed" }, target: { entity_id: [list] } });
  } catch (err) {
    // pendente lá: a próxima conclusão é de verdade, e conta
    if (uid) (historyLog.notMoved(list, uid), recurring.notMoved(list, uid), pointsDidNotMove({ entity_id: list, uid }));
    log.warn(`“${summary}” mudou de lista, mas ficou pendente em ${list}: ${err.message}`);
  }
  return out;
}

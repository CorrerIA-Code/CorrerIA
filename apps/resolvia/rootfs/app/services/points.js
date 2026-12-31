// Os pontos das tarefas, que vão para a pontuação do CronologIA.
import { GivenKeys } from "../integrations/scoreboard.js";
import { opens } from "../shared/access.js";
import { NAME } from "../shared/text-sizes.js";
import { log } from "../shared/http.js";
import { SHARE_DIR, store, ha, historyLog, scoreboard } from "./context.js";
import { messagesLeft } from "./alerts.js";

const pad2 = (n) => String(n).padStart(2, "0");
const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
};

// the keys the completions gave, for an hour: undoing after midnight takes back the points of yesterday's key
const givenKeys = new GivenKeys();
const cleanUid = (uid) => String(uid).slice(0, 300).replace(/\|/g, "");
const keyOfToday = (list, uid) => `resolvia|${list}|${cleanUid(uid)}|${today()}`;
/** A tarefa concluída mudou de lista ({entity_id, uid} de antes e de agora): o Desfazer dela tira os pontos que ela já deu. */
export const movePoints = (from, to) => givenKeys.moved(`${from.entity_id}|${from.uid}`, `${to.entity_id}|${to.uid}`, keyOfToday(from.entity_id, from.uid));

export const pointsDidNotMove = (to) => givenKeys.notMoved(`${to.entity_id}|${to.uid}`);

/** Points to the CronologIA scoreboard (it listens to this event; Closed, it takes them when it opens: shared/app-messages.js). */
export async function sendPoints(data) {
  await ha.send({ type: "fire_event", event_type: "cronologia_pontos", event_data: messagesLeft.guardar("cronologia_pontos", { ...data, origem: "ResolvIA" }) });
}

/**
 * What completing (done) or reopening a task means for the scoreboard, without doing it: {points: 0[, reason]} (nothing
 * to give), {ask: true, points, participantes} (who did it?), {key, who, points, participantes, mirrored?} (to give) or
 * {undo: key}. msg: {entity_id, uid, summary, done, quem?, userId?} (quem: a name of the scoreboard; userId: the user of
 * Home Assistant, as in its usuarios). A wrong quem throws invalid_format.
 */
export function pointsPlan(msg) {
  const uid = cleanUid(msg.uid);
  const wrong = () => Object.assign(new Error("Essa pessoa não está no placar."), { code: "invalid_format" });
  // a maintenance or routine of the CronologIA: it marks it done itself; we only say who (or undo)
  const esp = scoreboard.ofCronologia(msg.entity_id, msg.uid);
  if (esp) {
    const key = `espelho|${msg.entity_id}|${uid}`;
    if (!msg.done) return { undo: key };
    const foot = scoreboard.read();
    // Recompensas off here: the CronologIA still marks it done, with no one's points
    if (!store.prefs.app.points_on || !esp.pontos || !foot || !foot.ativo) return { points: 0 };
    const who = msg.quem ? scoreboard.participant(String(msg.quem)) : foot.usuarios[msg.userId] || null;
    if (msg.quem && !who) throw wrong();
    if (!who) return { ask: true, points: esp.pontos, participantes: foot.participantes };
    return { key, who, points: esp.pontos, participantes: foot.participantes, mirrored: true };
  }
  const n = store.prefs.app.points_on ? store.pointsFor(msg.entity_id, String(msg.summary || "")) : 0;
  if (!n) return { points: 0 };
  const key = keyOfToday(msg.entity_id, uid);
  if (!msg.done) return { undo: key };
  const p = scoreboard.read();
  if (!p || !p.ativo) return { points: 0, reason: "placar" };
  const who = msg.quem ? scoreboard.participant(String(msg.quem)) : p.usuarios[msg.userId] || null;
  if (msg.quem && !who) throw wrong();
  if (!who) return { ask: true, points: n, participantes: p.participantes };
  return { key, who, points: n, participantes: p.participantes };
}

/** Completing or reopening a task, for the scoreboard of the CronologIA (the screen and the CorrerIA): see pointsPlan. */
export async function pointsDone(msg) {
  const plan = pointsPlan(msg);
  const task = `${msg.entity_id}|${msg.uid}`;
  if (plan.undo) {
    // a chave que a conclusão deu (concluída às 23h50, desfeita às 00h10: a de hoje é outra)
    const key = givenKeys.desfazer(task, plan.undo);
    await sendPoints({ acao: "desfazer", chave: key });
    historyLog.didUndo(msg.entity_id, String(msg.uid));
    return { points: 0, key: key };
  }
  if (!plan.who) return plan;
  const { mirrored, ...out } = plan;
  await sendPoints({ acao: "somar", chave: plan.key, quem: plan.who, pontos: plan.points, titulo: String(msg.summary || "Tarefa").slice(0, NAME) });
  givenKeys.dar(task, plan.key);
  historyLog.quem(msg.entity_id, String(msg.uid), plan.who); // O mesmo quem do Extrato, no Concluídas por pessoa
  log.info(`+${plan.points} para ${plan.who}: ${msg.summary}${mirrored ? " (CronologIA)" : ""}`);
  return out;
}

/**
 * As tarefas levadas do CronologIA que acabaram de ser concluídas, em qualquer tela, com ou sem pontos: ele fica com a hora. Com ele fechado, sem
 * isto, a próxima vez contava do dia em que ele abrisse. antes: os itens da lista até agora.
 */
export function doneInAgenda(list, before, items) {
  const open = new Set((before || []).filter((i) => i && i.status !== "completed").map((i) => i.uid));
  for (const i of items)
    if (i && i.uid && i.status === "completed" && open.has(i.uid) && scoreboard.ofCronologia(list, i.uid)) {
      sendPoints({ acao: "feita", chave: `espelho|${list}|${cleanUid(i.uid)}` }).catch((err) => log.warn(`Feita, para o CronologIA: ${err.message}`));
    }
}

/** Mais > Configurações > Integrações > Recompensas, and the points of each task. */
export function pointsState(userId) {
  const p = scoreboard.read();
  const view = scoreboard.view(userId);
  if (view && view.tela && !opens(SHARE_DIR, "cronologia", userId)) view.tela = ""; // O caminho, só para quem abre o CronologIA
  return { on: !!store.prefs.app.points_on, points: store.points, placar: view, espelho: (p && p.espelho) || {} };
}

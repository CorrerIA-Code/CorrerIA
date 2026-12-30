// O que o app avisa: o que vence hoje, o Lembrar alguém, os lembretes de chegar num lugar e os recados do CorrerIA.
import { AppMessages } from "../shared/app-messages.js";
import { dueParts, ingressUrl, listFor } from "./due-alert.js";
import { Remember } from "../shared/remind.js";
import { OnArrival, noPerson } from "./on-arrival.js";
import { log } from "../shared/http.js";
import { DATA_DIR, SHARE_DIR, store, ha, rawItems, notifyData } from "./context.js";
import { tools } from "./wiring.js";
import { recurring, dueLists, dueAlert, isTodo, forgetTaken } from "./lists.js";
import { externalRoom } from "./house.js";
import { taskKey } from "../helpers/task-key.js";
import { toIsoDay } from "../shared/dates.js";

// Lembrar alguém: o aviso no celular da pessoa, com Concluir e Mais tarde (shared/remind.js). A chave de um item é a das ferramentas, <lista>:<uid>
const itemByKey = (withPerson) => {
  const key = noPerson(withPerson); // a de quem chegou a um lugar traz a pessoa (services/on-arrival.js)
  const itemList = key.slice(0, key.indexOf(":"));
  const items = recurring.items.get(itemList);
  if (!items || !items.length) return undefined; // a lista não chegou (ou um soluço do Home Assistant)
  return items.find((i) => i && String(i.uid || i.summary) === key.slice(itemList.length + 1) && i.status !== "completed") || null;
};
/** «Vence hoje às 10:00», «Venceu ontem», «Vence 02/01»: a linha de baixo do aviso. */
const dueIn = (due) => {
  const p = store.prefs.app.due_off === true ? null : dueParts(due);
  if (!p) return "";
  const day = (n) => ((d) => (d.setDate(d.getDate() + n), toIsoDay(d)))(new Date());
  const when = { [day(-1)]: "ontem", [day(0)]: "hoje", [day(1)]: "amanhã" }[p.day] || `${p.day.slice(8)}/${p.day.slice(5, 7)}`;
  return `${p.day < day(0) ? "Venceu" : "Vence"} ${when}${p.time ? ` às ${p.time}` : ""}`;
};
export const remember = new Remember({
  app: "ResolvIA",
  ha,
  dir: DATA_DIR,
  icone: "mdi:checkbox-marked-circle-outline",
  log,
  acabou: "Esse item já foi concluído ou saiu da lista.",
  acha: (key) => {
    const i = itemByKey(key);
    return i && { nome: String(i.summary).trim(), mais: dueIn(i.due) };
  },
  conclui: async (key, person) => {
    await tools.completeViaPhone(noPerson(key), { id: person.id, nome: person.name });
    notifyData({ ferramenta: "concluir_tarefa" });
  },
  url: (key) => ((base) => (base ? `${base}/lista/${key.slice(0, key.indexOf(":"))}` : null))(ingressUrl()),
});
// Quando chegar em: quem chega a um lugar do mapa recebe o que falta nele (services/on-arrival.js)
export const arrive = new OnArrival({
  ha,
  lembrar: remember,
  icone: "mdi:map-marker-check-outline",
  log,
  pessoas: () => dueAlert.recipients(),
  tarefas: (zone, name) => {
    const out = [];
    for (const [id, l] of dueLists()) {
      const map = store.chegar[id];
      if (!map || !listFor(l.prefs, name)) continue; // a lista de outra pessoa só lembra a ela
      for (const i of recurring.items.get(id) || [])
        if (i && i.status !== "completed" && store.arriveFor(id, i.summary).includes(zone)) out.push({ chave: `${id}:${i.uid || i.summary}`, nome: String(i.summary).trim() });
    }
    return out;
  },
  url: () => ingressUrl(),
});
/** O estado de um lugar ou de uma pessoa; a que acabou de chegar recebe o que falta ali. */
export function where(id, st) {
  if (/^zone\./.test(id)) return arrive.zona(id, st);
  const zone = arrive.pessoa(id, st);
  if (zone) arrive.chegou(id, zone).catch((err) => log.warn(`Lembrar ao chegar: ${err.message}`));
}
/** Lembra a pessoa (o person.* dela) de um item; de: o nome de quem pediu. */
export async function rememberFor(key, person, src) {
  const member = (await dueAlert.recipients()).find((r) => r.id === person);
  if (!member) throw Object.assign(new Error("Essa pessoa não está no Home Assistant."), { code: "not_a_person" });
  return remember.manda(key, member, { de: src });
}

// O que este app e o CronologIA mandam um ao outro espera o que estava fechado (shared/app-messages.js). O que chega é feito com a lista já lida nesta
// conexão (lidas). O cômodo e o prazo esperam a tarefa aparecer nela, por 10 minutos: com várias criadas em seguida, o recado da próxima está no
// arquivo antes de ela chegar aqui, e o prazo de quem não está na lista sai (o followDues). No primeiro minuto, a pendente: a já feita com o mesmo
// nome é outra. Depois dos 10, basta algum item (vazia, pode ser um soluço)
export const readItems = new Set();
export const messagesLeft = new AppMessages({
  app: "resolvia",
  outro: "cronologia",
  shareDir: SHARE_DIR,
  dataDir: DATA_DIR,
  log,
  eventos: ["resolvia_comodo", "resolvia_esquecer"],
  pode: (event, d, at) => {
    if (!isTodo(d.entity_id)) return true;
    if (!readItems.has(d.entity_id) || event === "resolvia_esquecer") return readItems.has(d.entity_id);
    const items = rawItems.get(d.entity_id) || [];
    const age = Date.now() - at;
    if (age > 10 * 60000) return items.length > 0;
    return items.some((i) => taskKey(i.summary) === taskKey(String(d.tarefa)) && (age > 60000 || i.status === "needs_action"));
  },
  fazer: (event, d, at) => {
    if (event === "resolvia_esquecer") forgetTaken(d || {});
    else externalRoom(d || {}, at);
    store.flush(); // o recado já está anotado como feito: o que ele trouxe não espera a próxima gravação (a luz pode cair)
  },
});

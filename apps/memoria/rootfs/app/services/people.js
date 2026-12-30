// As pessoas da casa: quem está usando, quem escreveu e o que cada uma pode ver.
import { default as path } from "node:path";
import { CronologiaPeople } from "../integrations/cronologia-people.js";
import { opens } from "../shared/access.js";
import { SHARE_DIR, ha, access } from "./context.js";

// The people and pets of the CronologIA with their colors (the buttons of a person here)
const cronologiaPeople = new CronologiaPeople({ shareRoot: path.dirname(SHARE_DIR) });

// De quem é: the people of the house (person.* in Home Assistant), [{id, name, user_id}] by name, kept for a minute
export let peopleCache = { at: 0, list: null };
async function people(fresh = false) {
  if (!fresh && peopleCache.list && Date.now() - peopleCache.at < 60000) return peopleCache.list;
  // without Home Assistant right now: the last ones known (none: it fails, and the screen offers a name to write)
  if (!ha.ready && peopleCache.list) return peopleCache.list;
  const states = (await ha.sendNow({ type: "get_states" }, 15000)) || [];
  const list = states
    .filter((st) => /^person\.[a-z0-9_]+$/.test(st.entity_id || ""))
    .map((st) => ({ id: st.entity_id, name: String((st.attributes && st.attributes.friendly_name) || st.entity_id.slice(7)).slice(0, 80), user_id: (st.attributes && st.attributes.user_id) || null }))
    .sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  peopleCache = { at: Date.now(), list };
  return list;
}
export const peopleSafe = (fresh) => people(fresh).catch(() => null);

/** Quem escreve, para o histórico: a pessoa da casa deste login (a última lista lida) ou, sem ela, o nome do login. */
export function whoWrites(user) {
  const me = user.id && peopleCache.list ? peopleCache.list.find((p) => p.user_id === user.id) : null;
  return me ? me.name : user.name || "";
}

/**
 * The people for the screen: the names, and the person of this login ("": a login that is not a person of the house); pessoas: the people and pets
 * of the CronologIA with their colors ([{nome, pet, cor}]; without it, []).
 */
export async function peopleFor(user, fresh = false) {
  const list = (await peopleSafe(fresh)) || [];
  const me = user.id ? list.find((p) => p.user_id === user.id) : null;
  return { people: list.map((p) => p.name), person: me ? me.name : "", pessoas: cronologiaPeople.lista() };
}
/** O que vai a cada tela: o caminho para outro app, só para quem abre esse app. */
export const ofPerson = (e, uid) =>
  e.kind === "gravacoes" ? { ...e, janelas: Object.fromEntries(Object.entries(e.janelas).map(([app, screen]) => [app, screen && opens(access.share, app, uid) ? screen : ""])) } : e;

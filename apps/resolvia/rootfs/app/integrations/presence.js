// O arquivo que o app deixa na pasta share para os outros da casa: as listas, a tela e o que ele aceita.
import { default as fs } from "node:fs";
import { default as path } from "node:path";
import { datesInfo } from "../data/store.js";
import { listLooks } from "../reports/report.js";
import { toApps } from "../services/repairs.js";
import { storedScreen } from "../shared/correria.js";
import { VERSION } from "../helpers/version.js";
import { log } from "../shared/http.js";
import {
  SHARE_DIR, store, todoStates, appDueIds, appDescIds, rawStates, roomsOn, itemsOn, ownersOn, repairsAreOn, SCREEN_PATH,
} from "../services/context.js";
import { inventaria } from "../services/wiring.js";
import { repeatMap, returnMap, registries, lookOfLists } from "../services/lists.js";

export let lastRepeat = "";

/**
 * Lets the other apps of the family (CronologIA) know the ResolvIA runs here:
 * share/resolvia/integracao.json, rewritten every 15 minutes and when a list
 * changes. No key: they read the lists from Home Assistant itself.
 * sem_prazo: lists whose dates are information, not deadlines (so the
 * CronologIA doesn't show them as overdue tasks either).
 */
let publishWarned = false;
const TODO_CREATE = 1; // TodoListEntityFeature.CREATE_TODO_ITEM
export let lastLists = "";
/** The lists for share/resolvia/integracao.json: [{id, nome, cor, prazo}] (cor: the fill of the color of the list). */
export function publishedLists() {
  const looks = listLooks({ states: todoStates, entities: registries.entities, devices: registries.devices, prefs: store.prefs.lists || {} });
  const dueOn = store.prefs.app.due_off !== true;
  const out = [];
  for (const [id, look] of looks) {
    const st = todoStates.get(id);
    const prefs = store.prefs.lists[id] || {};
    const features = Number(st && st.attributes && st.attributes.supported_features) || 0;
    if (!(features & TODO_CREATE) || prefs.hidden || !st || st.state === "unavailable" || st.state === "unknown") continue;
    // prazo_app: the deadline of the app (a list without dates): the InventarIA sends it in resolvia_comodo (prazo stays false there, for an
    // InventarIA of before, which writes the date in Home Assistant)
    const app = appDueIds.has(id);
    out.push({ id, nome: look.name, cor: look.color, prazo: dueOn && !datesInfo(prefs, features) && !app, ...(app && dueOn && !prefs.dates_info ? { prazo_app: true } : {}) });
  }
  return out;
}
export function publishPresence() {
  // the names of the lists without the device in front need the registries (read again every 5 minutes)
  if (Date.now() - registries.at > 5 * 60000) lookOfLists().then(() => JSON.stringify(publishedLists()) !== lastLists && publishPresence()).catch(() => {});
  try {
    const dir = path.join(SHARE_DIR, "resolvia");
    fs.mkdirSync(dir, { recursive: true });
    const tmp = path.join(dir, ".integracao.json.tmp");
    // sem_prazo: by what Home Assistant takes (a list with the deadlines of the app is here too: the CronologIA and the
    // InventarIA write the date in Home Assistant, which refuses it there; prazos_app has those deadlines)
    const noDueDate = [...rawStates].filter(([id, st]) => datesInfo(store.prefs.lists[id], st && st.attributes && st.attributes.supported_features)).map(([id]) => id);
    // pontos: what each task is worth, so the CronologIA gives the same points when a task is concluded there
    const pointList = store.prefs.app.points_on ? store.points : {};
    const repeats = repeatMap();
    const back = returnMap();
    lastRepeat = JSON.stringify([repeats, back]);
    // prazos: Mais › Configurações › Opções › Controlar prazos (false: the CronologIA doesn't offer a deadline for new tasks either)
    const dueDates = !store.prefs.app.due_off;
    // comodos: the rooms of the InventarIA and the room of each task, so the CronologIA shows and asks for them too
    // With the color of each room (the one of the InventarIA), so the CronologIA paints its buttons with it too
    const rooms = roomsOn() && inventaria.state.comodos.length ? { lista: inventaria.state.comodos.map((c) => ({ id: c.id, nome: c.nome, ...(c.tipo ? { tipo: c.tipo } : {}), ...(c.cor ? { cor: c.cor } : {}) })), tarefas: store.rooms } : null;
    // equipamentos: the items of the InventarIA (with their room) and the item of each task
    // Sem a resposta do InventarIA, as ligações vão mesmo sem os nomes: sem elas, ele achava Usar equipamentos desligado
    const equipmentList = itemsOn() && (inventaria.state.itens.length || inventaria.state.erro) ? { lista: inventaria.state.itens.map((i) => ({ id: i.id, nome: i.nome, comodo: inventaria.nameOf(i.comodo) || "" })), tarefas: store.equips } : null;
    // donos: whose each list is (De quem é, 2.42.0+): the CronologIA shows it only to that person
    const owners = ownersOn() ? store.owners : {};
    // listas: the lists that take a new task, as Nova tarefa here shows them (the name and the color of the app, in its
    // order; not the ones unmarked in Mais › Listas) and whether they take a deadline: the InventarIA creates tasks with it
    const allLists = publishedLists();
    lastLists = JSON.stringify(allLists);
    // inativas: the lists unmarked in Mais › Listas (Personalizar › Ativa off), so the CronologIA leaves them out too
    const inactiveList = [...todoStates.keys()].filter((id) => (store.prefs.lists[id] || {}).hidden === true);
    // prazos_app: the deadlines the app keeps for the lists without dates ({todo.x: {task key: deadline}}), so the
    // CronologIA shows those tasks in the calendar too (only with Controlar prazos on)
    const appDueDates = dueDates ? Object.fromEntries(Object.entries(store.dues).filter(([id]) => appDueIds.has(id) && !(store.prefs.lists[id] || {}).dates_info)) : {};
    // notas_app e anexos: as observações que o app guarda das listas que não as aceitam, e quantos anexos cada tarefa tem ({lista: {taskKey: texto
    // ou quantos}}): o Trazer do CronologIA leva as observações e avisa dos anexos
    const notesApp = Object.fromEntries(Object.entries(store.notas).filter(([id]) => appDescIds.has(id)));
    const attachments = Object.fromEntries(Object.entries(store.photos).map(([id, map]) => [id, Object.fromEntries(Object.entries(map).map(([k, v]) => [k, v.length]))]));
    // passos: os de cada tarefa, só o texto: o Trazer do CronologIA os leva nas observações
    const steps = Object.fromEntries(Object.entries(store.passos).map(([id, map]) => [id, Object.fromEntries(Object.entries(map).map(([k, v]) => [k, v.map((p) => p.t)]))]));
    // com_prazo_app: the lists whose deadline the app keeps, so the CronologIA offers one in Adicionar › Tarefa (and sends it in resolvia_comodo)
    const withDueDateApp = dueDates ? [...appDueIds].filter((id) => !(store.prefs.lists[id] || {}).dates_info) : [];
    // the start is the same in every app of the family (app, nome, versao, gravado_em); app is still the name here, for the CronologIA of before
    // The id ("resolvia") comes in a next version, the readers already take both tela: o endereço desta tela no navegador (o
    // X-Ingress-Path, o mesmo do correria.json), para o InventarIA abrir a janela Nova tarefa daqui (?novo=item&janela=1&equipamento=<id>) na ficha de
    // um item de lá
    const screen = storedScreen(SCREEN_PATH);
    fs.writeFileSync(tmp, JSON.stringify({ app: "ResolvIA", nome: "ResolvIA", versao: VERSION, gravado_em: new Date().toISOString(), ...(screen ? { tela: screen, janela_com: ["nome", "data", "hora"] } : {}), prazos: dueDates, sem_prazo: noDueDate, prazos_app: appDueDates, com_prazo_app: withDueDateApp, notas_app: notesApp, anexos: attachments, passos: steps, pontos: pointList, repete: repeats, volta: back, donos: owners, listas: allLists, inativas: inactiveList, ...(rooms ? { comodos: rooms } : {}), ...(equipmentList ? { equipamentos: equipmentList } : {}), ...(repairsAreOn() ? { consertos: toApps(store.consertos) } : {}) }, null, 1));
    fs.renameSync(tmp, path.join(dir, "integracao.json"));
    publishWarned = false;
  } catch (err) {
    if (!publishWarned) log.warn(`Não consegui gravar share/resolvia/integracao.json: ${err.message}`);
    publishWarned = true;
  }
}

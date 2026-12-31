// As peças que dependem dos assuntos: as ferramentas do CorrerIA, os sensores, o Restaurar e o InventarIA. (Fora do context.js, que
// abre primeiro e não conhece nenhum deles.)
import { staleAfter } from "./per-task.js";
import { default as fs } from "node:fs";
import { default as crypto } from "node:crypto";
import { default as path } from "node:path";
import { TaskSensors } from "../integrations/sensors.js";
import { Restore } from "../data/restore.js";
import { Inventaria } from "../integrations/inventaria.js";
import { Tools } from "../ai/tools.js";
import { log } from "../shared/http.js";
import { sweepPhotos, makeBackup } from "./copies.js";
import { namesInList, appSend, haApp, recurring, dueLists, dueAlert, toolLists, createList } from "./lists.js";
import { storeRepair, roomsFromEquips, applyApp, splitPeople, writeSplit } from "./house.js";
import { pointsPlan, pointsDone } from "./points.js";
import { runSuggest, suggestion } from "./suggest-run.js";
import { arrive, rememberFor } from "./alerts.js";
import { userPerson, signalsNow, indicatorsNow } from "./snapshots.js";
import { attachmentInfo } from "../routes/photos.js";
import { publishPresence } from "../integrations/presence.js";
import {
  TOKEN, SHARE_DIR, store, PHOTO_DIR, stored, todoStates, notifyData, repeatOn, historyLog, scoreboard, roomsOn, equipsOn, assetsOn, itemsOn,
  ownersOn, isTimeOn, splitOnMark, sheetsOn, sheets, repairsAreOn, HA_REST, ai, userOf, adminsOnly, ages, tables,
} from "./context.js";
import { taskKey } from "../helpers/task-key.js";
import { SENSOR_LIMITS } from "../shared/sensor-lists.js";

export const restore = new Restore({ ha: haApp, store, recurring, states: todoStates, log, historico: historyLog });
export const inventaria = new Inventaria({ shareDir: SHARE_DIR, log, enabled: roomsOn, items: itemsOn, bens: assetsOn, soBens: () => assetsOn() && !equipsOn(), onChange: () => {
    // An item that changed rooms there takes its tasks along: they stayed in the room of before
    for (const [itemList, tasks] of Object.entries(itemsOn() ? store.equips : {})) for (const key of Object.keys(tasks)) roomsFromEquips(itemList, key);
    publishPresence();
    // The open screens read the rooms again (the InventarIA answered after them)
    notifyData({ comodos: true });
  } });
// Sensores no Home Assistant: atrasados, vence hoje e compras, with the same switch of sensor.resolvia_ia_hoje
export const taskSensors = new TaskSensors({ rest: HA_REST, token: TOKEN, log, enabled: () => store.prefs.app.sensors_on === true, lists: dueLists, items: recurring.items, dueOn: () => store.prefs.app.due_off !== true, ownersOn: () => store.prefs.app.owners_on === true, idades: () => ages.all(), parada: () => staleAfter(store.prefs.app), limits: () => tables.data(SENSOR_LIMITS) });

export const tools = new Tools({
  // The reading of a photo or a PDF by the AI of this app (the same of Fotos e mensagens), for resolvia_ler_arquivo
  ler: async ({ text, images, lists }) => {
    if (store.prefs.app.ai_off) throw new Error("a IA está desligada no ResolvIA (Mais › Configurações › Integrações › Usar IA).");
    const rooms = roomsOn() ? inventaria.state.comodos.map((c) => ({ id: c.id, name: c.nome })) : [];
    return ai.extract({ text, images, lists, rooms, equips: [], kind: "arquivo" }); // Uso da IA: Ler arquivo pelo CorrerIA
  },
  // A photo that came by the CorrerIA: kept as a file of the photos, like one sent by the screen
  addPhoto: (jpg) => {
    fs.mkdirSync(PHOTO_DIR, { recursive: true });
    const file = `${crypto.randomBytes(8).toString("hex")}.jpg`;
    fs.writeFileSync(path.join(PHOTO_DIR, file), jpg, { mode: 0o600 });
    return file;
  },
  lists: toolLists,
  anexoInfo: (f) => attachmentInfo(f), // The name, type, size and date of an attachment, for resolvia_anexos
  items: async (id) => (await appSend({ type: "todo/item/list", entity_id: id })).items,
  call: (service, data, entityId, more = {}) => appSend({ type: "call_service", domain: "todo", service, service_data: data, target: { entity_id: [entityId] }, ...more }),
  store,
  recurring,
  placar: scoreboard,
  inventaria,
  storeRepair: (c) => storeRepair(c, false),
  on: () => ({ due: store.prefs.app.due_off !== true, notes: store.prefs.app.notes_off !== true, repeat: repeatOn(), points: !!store.prefs.app.points_on, rooms: roomsOn(), equips: itemsOn(), consertos: repairsAreOn(), tempo: isTimeOn(), dividir: splitOnMark(), folha: sheetsOn(), ext: store.prefs.app.ext_off !== true, owners: ownersOn(), ia: store.prefs.app.ai_off !== true }),
  // O Comece por aqui (a última escolha da IA) e uma lista nova no Home Assistant, para as ferramentas do CorrerIA
  suggest: () => suggestion.last,
  // O que só a tela fazia: o Comece por aqui de novo, as opções, tirar fotos, as repetições e o backup
  runSuggest: (items) => {
    if (store.prefs.app.ai_off) throw new Error("a IA está desligada no ResolvIA (Mais › Configurações › Integrações › Usar IA).");
    return runSuggest(items);
  },
  setApp: (p) => applyApp(p),
  prefs: () => store.prefs.app,
  recipients: () => dueAlert.recipients(),
  lembrar: (key, person, src) => rememberFor(key, person, src),
  lugares: () => arrive.lista(), // Os do mapa do Home Assistant
  folha: (v) => sheets.acha(v), // A folha do MemorIA pelo título ou pelo id
  apagados: () => stored.fora(namesInList), // Dados › Apagados pelo CorrerIA
  guardado: (id, summary) => stored.itens.find((x) => x.lista === id && taskKey(x.item.summary) === taskKey(summary)) || null,
  divisao: { pessoas: () => splitPeople(), grava: (items, notify) => writeSplit(items, notify) },
  setPhotos: (listId, summary, files) => {
    sweepPhotos(store.setPhotos(listId, summary, files, null));
    publishPresence();
  },
  clearRules: () => {
    const n = recurring.clearAll();
    log.info(`Repetições apagadas: ${n}`);
    publishPresence();
    return n;
  },
  backup: () => makeBackup(),
  ages: () => ages.all(), // Há quanto tempo cada pendente está na lista (na_lista_ha_dias)
  // Os gráficos de tendência (indicadores), os sinais ruins (o agora e as rondas) e quem concluiu
  indicadores: (a) => indicatorsNow(a),
  sinais: () => signalsNow(),
  // quem pediu pelo CorrerIA: o nome dele no placar ou no Home Assistant (o mesmo da tela), senão o que o CorrerIA diz
  quemFez: async (itemList, uid, name, person = null) => {
    const u = person ? await userOf(person).catch(() => null) : null;
    historyLog.quem(itemList, uid, (u && userPerson(u)) || name);
  },
  createList,
  userOf,
  adminsOnly: async (person, action) => adminsOnly(await userOf(person), action),
  pointsPlan,
  pointsDone,
  roomsFromEquips,
  changed: () => publishPresence(),
  now: () => Date.now(),
});

// As peças que dependem dos assuntos: as ferramentas do CorrerIA, os sensores, o Restaurar e o InventarIA. (Fora do context.js, que
// abre primeiro e não conhece nenhum deles.)
import { default as fs } from "node:fs";
import { default as crypto } from "node:crypto";
import { default as path } from "node:path";
import { taskKey } from "../data/store.js";
import { TaskSensors } from "../integrations/sensors.js";
import { Restore } from "../data/restore.js";
import { Inventaria } from "../integrations/inventaria.js";
import { Ferramentas } from "../ai/ferramentas.js";
import { log } from "../shared/http.js";
import { sweepPhotos, makeBackup } from "./copies.js";
import { nomesNaLista, appSend, haApp, recurring, dueLists, dueAlert, toolLists, createList } from "./lists.js";
import { guardaConserto, roomsFromEquips, applyApp, pessoasDaDivisao, gravaDivisao } from "./house.js";
import { pointsPlan, pointsDone } from "./points.js";
import { runSuggest, suggestion } from "./suggest-run.js";
import { chegar, lembrarDe } from "./alerts.js";
import { pessoaDoUsuario, sinaisAgora, indicadoresAgora } from "./snapshots.js";
import { anexoInfo } from "../routes/photos.js";
import { publishPresence } from "../integrations/presence.js";
import {
  TOKEN, SHARE_DIR, store, PHOTO_DIR, guardados, todoStates, avisarDados, repeatOn, historico, placar, roomsOn, equipsOn, bensOn, itemsOn,
  ownersOn, tempoOn, dividirOn, folhasOn, folhas, consertosOn, HA_REST, ai, userOf, ages,
} from "./context.js";

export const restore = new Restore({ ha: haApp, store, recurring, states: todoStates, log, historico });
export const inventaria = new Inventaria({ shareDir: SHARE_DIR, log, enabled: roomsOn, items: itemsOn, bens: bensOn, soBens: () => bensOn() && !equipsOn(), onChange: () => {
    // An item that changed rooms there takes its tasks along: they stayed in the room of before
    for (const [lista, tarefas] of Object.entries(itemsOn() ? store.equips : {})) for (const chave of Object.keys(tarefas)) roomsFromEquips(lista, chave);
    publishPresence();
    // The open screens read the rooms again (the InventarIA answered after them)
    avisarDados({ comodos: true });
  } });
// Sensores no Home Assistant: atrasados, vence hoje e compras, with the same switch of sensor.resolvia_ia_hoje
export const taskSensors = new TaskSensors({ rest: HA_REST, token: TOKEN, log, enabled: () => store.prefs.app.sensors_on === true, lists: dueLists, items: recurring.items, dueOn: () => store.prefs.app.due_off !== true, ownersOn: () => store.prefs.app.owners_on === true, idades: () => ages.all() });

export const ferramentas = new Ferramentas({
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
  anexoInfo: (f) => anexoInfo(f), // The name, type, size and date of an attachment, for resolvia_anexos
  items: async (id) => (await appSend({ type: "todo/item/list", entity_id: id })).items,
  call: (service, data, entityId, mais = {}) => appSend({ type: "call_service", domain: "todo", service, service_data: data, target: { entity_id: [entityId] }, ...mais }),
  store,
  recurring,
  placar,
  inventaria,
  guardaConserto: (c) => guardaConserto(c, false),
  on: () => ({ due: store.prefs.app.due_off !== true, repeat: repeatOn(), points: !!store.prefs.app.points_on, rooms: roomsOn(), equips: itemsOn(), consertos: consertosOn(), tempo: tempoOn(), dividir: dividirOn(), folha: folhasOn(), ext: store.prefs.app.ext_off !== true, owners: ownersOn() }),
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
  lembrar: (chave, person, de) => lembrarDe(chave, person, de),
  lugares: () => chegar.lista(), // Os do mapa do Home Assistant
  folha: (v) => folhas.acha(v), // A folha do MemorIA pelo título ou pelo id
  apagados: () => guardados.fora(nomesNaLista), // Dados › Apagados pelo CorrerIA
  guardado: (id, summary) => guardados.itens.find((x) => x.lista === id && taskKey(x.item.summary) === taskKey(summary)) || null,
  divisao: { pessoas: () => pessoasDaDivisao(), grava: (itens, avisar) => gravaDivisao(itens, avisar) },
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
  indicadores: (a) => indicadoresAgora(a),
  sinais: () => sinaisAgora(),
  // quem pediu pelo CorrerIA: o nome dele no placar ou no Home Assistant (o mesmo da tela), senão o que o CorrerIA diz
  quemFez: async (lista, uid, nome, pessoa = null) => {
    const u = pessoa ? await userOf(pessoa).catch(() => null) : null;
    historico.quem(lista, uid, (u && pessoaDoUsuario(u)) || nome);
  },
  createList,
  userOf,
  pointsPlan,
  pointsDone,
  roomsFromEquips,
  changed: () => publishPresence(),
  now: () => Date.now(),
});

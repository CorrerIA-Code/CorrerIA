// A casa da Ana e do Beto para os testes das janelas de uma lista (não é um arquivo de teste): o painel do _panel.mjs com o Personalizar, a Nova lista e
// o Selecionar de verdade (frontend/src/screens/edit-list.js e selection.js) e um servidor de mentira, que guarda o que a tela manda e a avisa.
//
//   const p = openHouse();              p.saved diz o que ficou guardado: {prefs, points, rooms, equips, ext}; p.tasks(lista), as tarefas
//   p.window                            a janela aberta, para o text, o click e o fire do _lit.mjs; field(p.window, "prazo"), só um campo dela
//   p.recusa = noNetwork("add_item")    o pedido que não vai (o recusa do _panel.mjs); p.pedidos, os que a tela mandou
import { controls } from "./_lit.mjs";
import { screenOf } from "./_panel.mjs";
import { historyLog } from "./_screen.mjs";
import { EditList } from "../frontend/src/screens/edit-list.js";
import { SelectionMixin } from "../frontend/src/screens/selection.js";
import { StoreMixin } from "../frontend/src/shared/unsaved-changes.js";
import { F, keyOf, NO_CONNECTION } from "../frontend/src/helpers/util.js";
import { taskKey } from "../rootfs/app/helpers/task-key.js";

export const HOME = "todo.casa";
export const GARDEN = "todo.jardim";
export const SHOPPING = "todo.mercado";
/** Tudo o que uma lista do Home Assistant deixa fazer. */
export const ALL = 127;
/** Uma lista simples: sem prazo e sem apagar. */
export const PLAIN = F.CREATE | F.UPDATE;

const LISTS = {
  [HOME]: { nome: "Casa", itens: [{ uid: "h1", summary: "Regar a horta", due: "2026-09-20" }, { uid: "h2", summary: "Lavar o carro" }, { uid: "h3", summary: "Varrer a garagem" }, { uid: "h4", summary: "Trocar a lâmpada", status: "completed" }] },
  [GARDEN]: { nome: "Jardim", itens: [{ uid: "g1", summary: "Podar a roseira" }] },
};
/** Os cômodos e os equipamentos do InventarIA, com a área Bens. */
export const ROOMS = {
  comodos: [{ id: "sala", nome: "Sala", cor: "azul" }, { id: "cozinha", nome: "Cozinha" }, { id: "bens", nome: "Bens", tipo: "bens" }],
  itens: [{ id: "tv", nome: "Televisão", comodo: "sala" }, { id: "fogao", nome: "Fogão", comodo: "cozinha" }, { id: "carro", nome: "Carro", comodo: "bens" }],
};

const change = (map, list, summary, value) => {
  const tasks = { ...map[list] };
  if (value == null || value === 0 || value.length === 0) delete tasks[taskKey(summary)];
  else tasks[taskKey(summary)] = value;
  return { ...map, [list]: tasks };
};
/** Um pedido (ou só a vez dele, a partir de 1) que cai sem conexão, ou que o servidor recusa com esta frase. */
const fallsWith = (makeError) => (kind, occasion = 0) => {
  let k = 0;
  return (x) => (x === kind && (!occasion || ++k === occasion) ? makeError() : null);
};
export const noNetwork = fallsWith(() => Object.assign(new Error(NO_CONNECTION), { code: "disconnected" }));
export const refusal = (kind, sentence) => fallsWith(() => new Error(sentence))(kind);

/** O servidor: guarda em saved e avisa a tela p quando as tarefas de uma lista mudam. */
function serverOf(p, saved) {
  const tell = (id) => p._setItems(id, structuredClone(saved.tasks[id]));
  const place = () => ({ ...saved.place, map: saved.rooms, emap: saved.equips });
  const points = () => ({ on: saved.pointsOn, placar: { ativo: true, pessoas: [] }, points: saved.points });
  let created = 0;
  const answers = {
    "resolvia/prefs/get": () => saved.prefs,
    "resolvia/prefs/set_list": ({ entity_id: id, prefs }) => {
      const kept = Object.entries({ ...saved.prefs.lists[id], ...prefs }).filter(([, v]) => v !== null);
      saved.prefs.lists[id] = Object.fromEntries(kept);
      return saved.prefs;
    },
    "resolvia/lists/create": ({ name, color }) => {
      const id = `todo.${taskKey(name).replaceAll(" ", "_")}`;
      p.hass.states[id] = { entity_id: id, state: "0", attributes: { friendly_name: name, supported_features: ALL } };
      saved.prefs.lists[id] = { color };
    },
    "resolvia/people": () => ["Ana", "Beto"],
    "resolvia/points/get": points,
    "resolvia/points/set": (m) => ((saved.points = change(saved.points, m.entity_id, m.summary, m.points)), points()),
    "resolvia/rooms/get": place,
    "resolvia/rooms/set": (m) => ((saved.rooms = change(saved.rooms, m.entity_id, m.summary, m.rooms)), place()),
    "resolvia/equips/set": (m) => {
      saved.equips = change(saved.equips, m.entity_id, m.summary, m.equips);
      if (m.equips.length) saved.rooms = change(saved.rooms, m.entity_id, m.summary, m.equips.map((id) => saved.place.itens.find((i) => i.id === id).comodo));
      return place();
    },
    "resolvia/place/move": (m) => {
      for (const what of ["rooms", "equips"]) {
        const value = (saved[what][m.entity_id] || {})[taskKey(m.summary)];
        saved[what] = change(change(saved[what], m.entity_id, m.summary, null), m.to_entity_id, m.to_summary, value);
      }
      return place();
    },
    "resolvia/external/get": () => ({ ext: saved.ext }),
    "resolvia/external/set": (m) => ((saved.ext = change(saved.ext, m.entity_id, m.summary, m.value)), { ext: saved.ext }),
    "todo/item/list": ({ entity_id: id }) => ({ items: saved.tasks[id] }),
    "todo/item/move": ({ entity_id: id, uid, previous_uid: previous }) => {
      const others = saved.tasks[id].filter((i) => i.uid !== uid);
      others.splice(previous ? others.findIndex((i) => i.uid === previous) + 1 : 0, 0, saved.tasks[id].find((i) => i.uid === uid));
      saved.tasks[id] = others;
      tell(id);
    },
  };
  const dueOf = (data) => ("due_date" in data ? { due: data.due_date } : "due_datetime" in data ? { due: data.due_datetime && data.due_datetime.replace(" ", "T") } : {});
  const services = {
    add_item: (id, { item, description, ...data }) => saved.tasks[id].push({ uid: `new${++created}`, summary: item, status: "needs_action", ...(description ? { description } : {}), ...dueOf(data) }),
    update_item: (id, { item, status, ...data }) => (saved.tasks[id] = saved.tasks[id].map((i) => (i.uid === item || i.summary === item ? { ...i, ...(status ? { status } : {}), ...dueOf(data) } : i))),
    // apagada a tarefa, sai tudo o que o app guardava dela
    remove_item: (id, { item }) => {
      const gone = saved.tasks[id].filter((i) => item.includes(keyOf(i)));
      saved.tasks[id] = saved.tasks[id].filter((i) => !gone.includes(i));
      for (const { summary } of gone) for (const what of ["points", "rooms", "equips", "ext"]) saved[what] = change(saved[what], id, summary, null);
    },
  };
  return {
    callWS: async ({ type, ...m }) => structuredClone((answers[type] ? answers[type](m) : null) ?? {}),
    callService: async (domain, service, data, { entity_id: id }) => {
      services[service](id, data);
      tell(id);
    },
  };
}

/** As janelas de verdade por cima do painel; ao abrir, o que estava no formulário fica guardado para a pergunta «Salvar as mudanças?». */
const withWindows = (Panel) =>
  class extends StoreMixin(SelectionMixin(EditList(Panel))) {
    _openSheet(name, form) {
      super._openSheet(name, form);
      this._storeOpened();
    }
    _refuse(what) {
      this._missing = what;
    }
    get window() {
      const draws = { customize: "_renderCustomize", lista: "_renderNewListForm", bulk: "_renderBulkSheet", move: "_renderMoveSheet", adiar: "_renderSnoozeSheet", confirm: "_renderConfirm" };
      return this[draws[this._sheet]]();
    }
    /** As tarefas de uma lista que o servidor tem, pelo nome. */
    tasks(id) {
      return this.saved.tasks[id].map((i) => i.summary);
    }
  };

/** O painel aberto. lists: como no screenOf; place: os cômodos e os equipamentos ({ on, equips_on, comodos, itens }). */
export function openHouse({ lists = LISTS, prefs = {}, app = {}, place = { comodos: [], itens: [] }, points = null, user } = {}) {
  const p = screenOf(lists, { prefs: structuredClone(prefs), app, ...(user ? { user } : {}), mais: ["_toggleCal", "_renderCal", "_timeBox", "_pickTime", "_whatIsMissing", "_storeSave"] });
  Object.setPrototypeOf(p, withWindows(p.constructor).prototype);
  const tasks = Object.fromEntries(Object.keys(lists).map((id) => [id, structuredClone(p._items.get(id) || [])]));
  p.saved = { prefs: { lists: structuredClone(prefs), app }, tasks, points: {}, rooms: {}, equips: {}, ext: {}, place, pointsOn: !!points, ...(points ? { points } : {}) };
  p.hass = { states: p.hass.states, user: p.hass.user, connected: true, resolvia: {}, ...serverOf(p, p.saved) };
  Object.assign(p, { _prefsRemote: true, _people: ["Ana", "Beto"], _rooms: { ...place, map: {}, emap: {} }, _ext: {} });
  if (points) p._pts = { on: true, placar: { ativo: true, pessoas: [] }, points };
  p.history = historyLog();
  p.history.back = () => (p.history.state = {});
  return p;
}

/** Só um campo da janela, pelo data-f dele (o «Manter» de cada campo tem o mesmo nome). */
export function field(view, name) {
  if (Array.isArray(view)) return view.map((v) => field(v, name)).find(Boolean) || null;
  if (!view || !view.strings) return null;
  return view.strings[0].includes(`data-f="${name}"`) ? view : field(view.values, name);
}
/** Os botões marcados (a classe on), como a pessoa os lê. */
export const chosen = (view) => controls(view).filter((c) => /class="[^"]*\bon\b/.test(c.attrs)).map((c) => c.text);
/** O botão com este nome está desligado? */
export const isOff = (view, label) => controls(view).some((c) => c.text === label && /\sdisabled/.test(c.attrs));

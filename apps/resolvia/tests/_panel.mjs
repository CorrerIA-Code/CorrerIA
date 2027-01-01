// Um celular para os testes (não é um teste: o corredor só pega *.test.mjs). O <resolvia-panel> não abre no Node sem levar a
// tela inteira para a conta da cobertura: os métodos dele saem do código, pelo nome, e ficam por cima dos mixins de verdade
// (o salvar, os pontos, os cômodos, quem faz e os anexos), como na tela.
import { Host } from "./_lit.mjs";
import { html, nothing, repeat, live } from "../frontend/vendor/lit-all.min.js";
import { readFileSync } from "./_source.mjs";
import * as util from "../frontend/src/helpers/util.js";
import * as repeats from "../rootfs/app/services/repeat-types.js";
import { PointsMixin, stripMark, markOf } from "../frontend/src/screens/points.js";
import { RoomsMixin } from "../frontend/src/screens/rooms.js";
import { ExternalMixin } from "../frontend/src/components/external.js";
import { PhotosMixin } from "../frontend/src/components/photos.js";
import { SaveMixin } from "../frontend/src/core/save.js";
import { QueueMixin } from "../frontend/src/core/offline-queue.js";
import { RememberMixin } from "../frontend/src/components/remind.js";
import { StepsMixin, stepsOk } from "../frontend/src/components/steps.js";
import { RepairsMixin } from "../frontend/src/screens/who-repaired.js";
import { OnNowMixin, timeTxt } from "../frontend/src/screens/now-extras.js";
import { SplitMixin } from "../frontend/src/components/split-tasks.js";
import { HowToMixin } from "../frontend/src/shared/how-to.js";
import { ArriveMixin } from "../frontend/src/components/on-arrival.js";
import { SuggestMixin, DUE_GROUPS } from "../frontend/src/screens/suggest.js";
import { SearchMixin, closedTop, hasAll } from "../frontend/src/shared/search.js";
import { findDate, markedBackground, scrollBackground } from "../frontend/src/shared/date-in-name.js";
import { CENTRAL_SPEECH } from "../frontend/src/shared/voice.js";
import { CameraMixin } from "../frontend/src/components/camera.js";
import { FoldsMixin } from "../frontend/src/components/folds.js";
import { AiPanels } from "../frontend/src/shared/ai-panels.js";
import { renderCalendar, monthOf } from "../frontend/src/shared/calendar.js";
import { OptionsWaiting } from "../frontend/src/shared/options-waiting.js";

const src = readFileSync(new URL("../frontend/src/core/resolvia-panel.js", import.meta.url), "utf8").replace(/\r\n/g, "\n");

/** O código de um método do painel. */
export function ofPanel(name) {
  // no shared/, os mixins ficam dois espaços mais para dentro
  const m = new RegExp(String.raw`\n(( {2}| {4})(?:async )?${name}\((?:[^\n]*\{\n[\s\S]*?\n\2\}|[^\n]*\}))\n`).exec(src);
  if (!m) throw new Error(`o painel não tem mais o ${name}`);
  return m[1];
}

const METHODS = `_list _setForm _openAdd _openEdit _listForNew _lastList _setRule _ruleFor _ruleSpec _repForm _repKey _repSpec _repLacks _setItems _patchItem
  _leastUsedColor _computeLists _loadPrefs _waitingOptions _prefsWithList _saveListPrefs _saveAppPrefs _bulkRows _bulkLocked _bkey _endBulk _endSelect _toggle _restoreText _todoIds _visible
  _repeatOn _dueOn _ownersOn _app _importListOf _importTargets _deletables _fetchItems _storesDueDate _dateFromName _sentenceFor`.split(/\s+/);
/** O que o painel guarda fora dos métodos e eles usam, tirado do código como eles. */
const LOOSE_ITEMS = "REPEAT_PICKS REPEAT_MODES WEEK_LETTER FIELD_WAS DEFAULT_TIME quickIc"
  .split(" ")
  .map((name) => (new RegExp(String.raw`\n(?:export )?const ${name} = (?:[^\n]*;|[[{]\n[\s\S]*?\n[\]}];)`).exec(src) || [""])[0].replace("export ", ""))
  .join("");
// As telas (o Catálogo, Tarefas e uma lista), para o teste que as desenha
const SCREEN_LIST = `_renderList _renderListCard _listCardLabel _renderItem _renderText _highlight _returnOf _listGroupNow _listGroupOps _renderListGroupBy _listGroups
  _renderListGroups _selOn _startSelect _toggleSel _selEntry _renderMoveSheet _renderSearch _searchLists _searchWhoNow _searchPeople _searchGroupNow _renderSearchWho
  _renderSearchGroup _searchToggle _filtersVal _byDue _byRoom _dueRows _bselOn _startBulk _toggleBulk _foldAll _renderNewList _canNewList _newList _addHere _addList
  _addName _addButtonLabel _renderSelHead _renderSelDelete _renderSelUpdate _renderLists _byPending _listsGroupOps _listsGroupNow _renderListsGroupBy`.split(/\s+/);
const KEYS = Object.fromEntries([...src.matchAll(/^const ([A-Z_]+_KEY) = "([^"]+)";/gm)].map((m) => [m[1], m[2]]));

/** O que o painel dá aos métodos dele, com o registro do que a pessoa viu. */
class Base extends CameraMixin(FoldsMixin(AiPanels(Host))) {
  constructor() {
    super(null);
    Object.assign(this, { _form: null, _items: new Map(), _prefs: { lists: {}, app: {} }, _rules: [], _rulesOk: true, _recent: new Map() });
    Object.assign(this, { pedidos: [], recusa: null, tela: "", janela: [], updateComplete: Promise.resolve(), renderRoot: { querySelector: () => null } });
  }
  /** recusa(tipo, dados): um Error (o pedido não vai) ou "perdeu" (vai, e a resposta se perde no caminho). */
  set hass(h) {
    const passes = async (kind, data, goes) => {
      this.pedidos.push([kind, data]);
      const r = this.recusa && this.recusa(kind, data);
      if (r instanceof Error) throw r;
      const v = await goes();
      if (r === "perdeu") throw Object.assign(new Error(util.NO_ANSWER), { code: "timeout" });
      return v;
    };
    this._hass = h && {
      ...h,
      callWS: (m) => passes(m.type, m, () => h.callWS(m)),
      callService: (domain, s, data, target, ...more) => passes(s, data, () => h.callService(domain, s, data, target, ...more)),
    };
  }
  get hass() {
    return this._hass;
  }
  get _L() {
    return this._computeLists();
  }
  _view() {
    return { name: "list", id: this.tela };
  }
  _inHA() {
    return false;
  }
  _closeSheet() {
    this._sheet = null;
    this._form = null;
  }
  _refuse(field) {
    this.recusado = field;
  }
  _prefsEnd() {}
  _selExit() {}
  _releaseImages() {}
  // a janela aberta por outro app (window-only.js): o que ela ouviria
  _dialogSave() {
    this.janela.push("salvando");
  }
  _dialogSaved(ok, name) {
    this.janela.push(ok ? `salvo: ${name}` : "não foi");
    return false;
  }
  _dialogAdded(name) {
    this.janela.push(`adicionado: ${name}`);
  }
  /** O aviso de dentro da janela, como a pessoa lê. */
  get aviso() {
    return this._form ? this._form.erro || this._form.aviso || "" : null;
  }
  /** O item de uma lista, pelo nome (o que ainda não foi feito). */
  item(itemList, name) {
    return (this._items.get(itemList) || []).find((i) => i.summary === name && i.status !== "completed") || null;
  }
  edits(itemList, name) {
    this._openEdit(this._list(itemList), this.item(itemList, name));
  }
}

export function dashboard(store = new Map(), { telas: screenList = [] } = {}) {
  const outside = {
    ...KEYS,
    html,
    nothing,
    repeat,
    live,
    DUE_GROUPS,
    closedTop,
    hasAll,
    findDate,
    markedBackground,
    scrollBackground,
    CENTRAL_SPEECH,
    renderCalendar,
    monthOf,
    OptionsWaiting,
    icon: (name) => html`<svg data-i=${name}></svg>`,
    ...util,
    ...repeats,
    stripMark,
    markOf,
    stepsOk,
    hasHA: () => window.appsDoSite.casa().ha,
    timeTxt,
    LAST_LIST_KEY: "ultima",
    LOCAL_PREFS_KEY: "prefs",
    store: { get: (k, d) => (store.has(k) ? store.get(k) : d), set: (k, v) => store.set(k, v) },
  };
  const Mixins = QueueMixin(SaveMixin(HowToMixin(RememberMixin(ArriveMixin(StepsMixin(RepairsMixin(SplitMixin(OnNowMixin(PhotosMixin(ExternalMixin(RoomsMixin(PointsMixin(SuggestMixin(SearchMixin(Base)))))))))))))));
  const ClassName = new Function("Mixins", ...Object.keys(outside), `${LOOSE_ITEMS}\nreturn class extends Mixins {\n${[...METHODS, ...screenList.filter((name) => !(name in Base.prototype))].map(ofPanel).join("\n\n")}\n};`)(Mixins, ...Object.values(outside));
  return new ClassName();
}

/**
 * O painel com as telas e as listas dadas ({id: {nome, itens, faz, ...attributes}}), sem servidor: o que ele desenha se lê com o
 * render e o text do _lit.mjs. prefs e app: o que a casa escolheu.
 */
export function screenOf(allLists, { prefs = {}, app = {}, user = { name: "Ana", is_admin: true }, mais: more = [] } = {}) {
  const p = dashboard(new Map(), { telas: [...SCREEN_LIST, ...more] });
  const states = Object.fromEntries(Object.entries(allLists).map(([id, l]) => [id, { entity_id: id, state: l.fora ? "unavailable" : String((l.itens || []).filter((i) => i.status !== "completed").length), attributes: { friendly_name: l.nome, supported_features: l.faz ?? 127 } }]));
  p.hass = { states, user, connected: true, resolvia: {}, callWS: async () => ({}), callService: async () => ({}) };
  p._prefs = { lists: prefs, app };
  for (const [id, l] of Object.entries(allLists)) if (l.itens) p._items.set(id, l.itens.map((i, k) => ({ uid: `${id}-${k}`, status: "needs_action", ...i })));
  Object.assign(p, { _doneOpen: {}, _query: "", _searchShut: new Set(), _path: "", _sel: null, _bsel: null, idas: [], _go: (x) => p.idas.push(x) });
  Object.assign(p, { _renderPageHead: (name) => html`<h1>${name}</h1>`, _renderBrandRow: () => nothing, _searchField: (k, ph, nothingVal, side) => html`<div class="search">${ph}${side}</div>` });
  return p;
}

const openItems = [];

/** Um celular ligado ao servidor de verdade (pelo app-hass.js), com as listas pedidas à vista. */
export async function phone(url, allLists) {
  globalThis.location = new URL(`${url}/`);
  const { createAppHass } = await import("../frontend/src/api/app-hass.js");
  const c = dashboard();
  const each = globalThis.setInterval;
  globalThis.setInterval = (...a) => each(...a).unref(); // o relógio do tema não segura o fim do teste
  try {
    const h = await createAppHass((x) => (c.hass = x));
    c.hass = h;
    openItems.push(h.connection);
    for (const id of allLists) await h.connection.subscribeMessage((m) => c._setItems(id, (m && m.items) || []), { type: "todo/item/subscribe", entity_id: id });
    await h.connection.subscribeMessage((ev) => (c._rules = (ev && ev.rules) || []), { type: "resolvia/recurring/subscribe" });
  } finally {
    globalThis.setInterval = each;
  }
  c.leTudo = async () => {
    await c._loadPrefs();
    await c._rereadData();
  };
  await c.leTudo();
  return c;
}

/** Os celulares dos testes desligam (senão tentariam a conexão para sempre). */
export function disables() {
  for (const con of openItems.splice(0)) {
    con._connect = () => {};
    clearTimeout(con._return);
    clearTimeout(con._haT);
    con.ws.onclose = null;
    con.ws.close();
  }
}

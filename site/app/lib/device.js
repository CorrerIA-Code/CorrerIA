// O que o aplicativo do Android conta deste site (a pasta apk): a bateria, o próximo despertador, as medidas de saúde, o aviso do banco e os
// apps usados. Para os apps, são os mesmos sensores do aplicativo do Home Assistant (sensor.site_<id>_battery_level…), no aparelho que tem o
// rastreador device_tracker.site_<id>: nenhum app sabe a diferença. Quem escolhe o que contar é a pessoa, no próprio celular; cada pedido diz
// tudo o que está ligado, e o que saiu da lista some daqui na hora. A posição não fica neste arquivo: vai para o places.js (casa.lugar).
import crypto from "node:crypto";
import path from "node:path";
import { write, read } from "./safe-write.js";
import { Refusal } from "./people.js";

const DAY = 24 * 60 * 60 * 1000;
const STORES = 90 * DAY; // como uma sessão
const HISTORY = 10 * DAY; // os apps usados: o que o Home Assistant também guarda
const MAX_USE_COUNT = 600;
export const SHARE = "mobile_app.share"; // o Compartilhar do celular, como o Home Assistant o conta
const NOTHING = "unknown", WITHOUT = "unavailable";
const CURRENCY = { unit_of_measurement: "%", device_class: "battery", state_class: "measurement" };

const text = (v, n) => String(v ?? "").replace(/[\0-\x08\x0b-\x1f\x7f]/g, " ").trim().slice(0, n);
const number = (v, src, until) => (typeof v === "number" && Number.isFinite(v) && v >= src && v <= until ? v : null);
const itemList = (v, n) => (Array.isArray(v) ? v : []).filter((x) => x && typeof x === "object").slice(-n);
const object = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : null);

/** O que se conta → os sensores: [o fim do nome, o fim do unique_id, o nome na tela, os atributos]. O unique_id é o do aplicativo do Home
 *  Assistant: é por ele que o InventarIA acha o sensor. */
export const ACCOUNT = {
  posicao: [],
  bateria: [["battery_level", "battery_level", "bateria", CURRENCY], ["battery_state", "battery_state", "carregador", {}]],
  despertador: [["next_alarm", "next_alarm", "próximo despertador", { device_class: "timestamp" }]],
  saude: [
    ["weight", "health_connect_weight", "peso", { unit_of_measurement: "kg", device_class: "weight" }],
    ["systolic_blood_pressure", "health_connect_systolic_blood_pressure", "pressão máxima", { unit_of_measurement: "mmHg", device_class: "pressure" }],
    ["diastolic_blood_pressure", "health_connect_diastolic_blood_pressure", "pressão mínima", { unit_of_measurement: "mmHg", device_class: "pressure" }],
    ["body_temperature", "health_connect_body_temperature", "temperatura", { unit_of_measurement: "°C", device_class: "temperature" }],
  ],
  compras: [["last_notification", "last_notification", "aviso do banco", {}]],
  apps: [["last_used_app", "last_used_app", "último app usado", {}]],
};
const WORKLOAD = new Set(["charging", "discharging", "full", "not_charging"]);
const PACKAGE = /^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$/;

/** Sem o aplicativo: nenhum aparelho conta nada. */
export const NO_DEVICE = { trackers: () => new Map(), estado: () => null, estados: () => [], registro: () => [], deviceList: () => [], historico: () => [], conferir() {}, idOf: () => "" };

export class Devices {
  /** pessoas: Pessoas (de quem é cada sessão). casa: a Casa (os eventos, os avisos e o lugar). nomes(): login → o nome da pessoa. */
  constructor(folder, { pessoas: peopleList, casa: home, agora: now = () => Date.now() }) {
    Object.assign(this, { pessoas: peopleList, casa: home, agora: now });
    this.arq = path.join(folder, "aparelhos.json");
    // {id, marca, login, nome, sessao, em, conta: [], estados: {fim: {state, attributes, last_changed}}, usos: [[pacote, nome, ms]]}
    this.d = read(this.arq, []);
    this.soAqui = new Map(); // "<id> last_notification" → o estado: o texto de um aviso não vai para o arquivo
    this.eram = new Map(this.vivos().map((a) => [a.id, a.conta])); // o que os apps já viram de cada um
  }

  _persist() {
    write(this.arq, this.d);
  }

  /** Só vale o aparelho com a sessão aberta, como nos avisos. */
  vivos() {
    const s = new Map(this.pessoas.d.sessoes.map((x) => [x.id, x.login]));
    return this.d.filter((a) => a.conta.length && s.get(a.sessao) === a.login);
  }

  /** O id do aparelho que conta nesta sessão: ligar os avisos nele usa o mesmo. */
  idOf(session) {
    return (this.vivos().find((a) => a.sessao === session) || {}).id || "";
  }

  // ---- o que os apps veem
  trackers() {
    const m = new Map();
    for (const a of this.vivos()) m.set(a.login, [...(m.get(a.login) || []), `device_tracker.site_${a.id}`]);
    return m;
  }

  _ends(account) {
    return account.flatMap((c) => ACCOUNT[c]);
  }

  _state(a, [end, , name, recurrings]) {
    const e = this.soAqui.get(`${a.id} ${end}`) || a.estados[end] || { state: NOTHING, attributes: {}, last_changed: new Date(a.em).toISOString() };
    return { entity_id: `sensor.site_${a.id}_${end}`, state: e.state, attributes: { friendly_name: `${this._nome(a)}: ${name}`, ...recurrings, ...e.attributes }, last_changed: e.last_changed, last_updated: e.last_changed, context: { id: `${a.id}${end}`, parent_id: null, user_id: null } };
  }

  _nome(a) {
    return `Celular de ${a.nome}`;
  }

  estados() {
    return this.vivos().flatMap((a) => this._ends(a.conta).map((s) => this._state(a, s)));
  }

  estado(entity) {
    return (String(entity).startsWith("sensor.site_") && this.estados().find((e) => e.entity_id === entity)) || null;
  }

  /** Os sensores e o rastreador, como o registro do Home Assistant os diz. */
  registro(kind) {
    const l = this.vivos().flatMap((a) => [{ a, id: `device_tracker.site_${a.id}`, unico: "device_tracker", nome: this._nome(a) }, ...this._ends(a.conta).map(([end, unique, name]) => ({ a, id: `sensor.site_${a.id}_${end}`, unico: unique, nome: `${this._nome(a)}: ${name}` }))]);
    if (kind === "config/entity_registry/list_for_display") return l.map((x) => ({ ei: x.id, pl: "mobile_app", di: `site_${x.a.id}`, en: x.nome }));
    return l.map((x) => ({
      entity_id: x.id, id: `site_${x.a.id}_${x.unico}`, unique_id: `site_${x.a.id}_${x.unico}`, platform: "mobile_app", config_entry_id: `site_${x.a.id}`, device_id: `site_${x.a.id}`, area_id: null, name: null, original_name: x.nome,
      disabled_by: null, hidden_by: null, entity_category: null, has_entity_name: false, icon: null, labels: [], categories: {}, options: {}, translation_key: null,
    }));
  }

  /** Os aparelhos. O name vira o serviço de avisos (mobile_app_site_<id>), e o name_by_user é o que a pessoa lê. */
  deviceList() {
    return this.vivos().map((a) => ({
      id: `site_${a.id}`, name: `Site ${a.id}`, name_by_user: this._nome(a), identifiers: [["mobile_app", `site_${a.id}`]], connections: [], config_entries: [`site_${a.id}`], manufacturer: null, model: null,
      sw_version: null, hw_version: null, serial_number: null, via_device_id: null, area_id: null, disabled_by: null, entry_type: null, labels: [], configuration_url: null,
    }));
  }

  /** O histórico de um sensor, como o /api/history/period o diz: [[estado…]]. Só o dos apps usados é guardado; dos outros vale o de agora. */
  historico(entity, src, until) {
    const now = this.estado(entity), a = now && this.vivos().find((x) => entity === `sensor.site_${x.id}_last_used_app`);
    if (!now) return [];
    if (!a) return [[now]];
    const beginning = Date.parse(src) || 0, end = Date.parse(until) || Infinity;
    const l = a.usos.filter(([, , at]) => at > beginning && at <= end).map(([package_, name, at]) => ({ ...now, state: package_, attributes: { ...now.attributes, Label: name }, last_changed: new Date(at).toISOString(), last_updated: new Date(at).toISOString() }));
    return l.length ? [l] : [];
  }

  // ---- o que chega
  /** Um pedido do aplicativo: quem é e o que está ligado. Devolve {id, avisos: este aparelho recebe os avisos}. */
  counted({ id: session, login, nome: name }, d) {
    const brand = String(d.marca || "");
    if (!/^[\w-]{16,64}$/.test(brand)) throw new Refusal("Este aparelho não disse quem é.");
    const account = Object.keys(ACCOUNT).filter((c) => (Array.isArray(d.conta) ? d.conta : []).includes(c));
    const before = this.d.find((a) => a.marca === brand && a.login === login), ofNotices = this.casa.avisos.daSessao ? this.casa.avisos.daSessao(session) : null;
    const id = (ofNotices || before || { id: "" }).id || crypto.randomBytes(4).toString("hex");
    const a = before && before.id === id ? before : { id, marca: brand, login, conta: [], estados: {}, usos: [] };
    const was = this.eram.get(id) || [], position = account.includes("posicao") ? this._position(d.posicao) : null;
    for (const [f] of this._ends(a.conta.filter((c) => !account.includes(c)))) {
      delete a.estados[f];
      this.soAqui.delete(`${id} ${f}`);
    }
    Object.assign(a, { nome: text(name, 60) || a.nome || "alguém da casa", sessao: session, conta: account, em: this.agora() });
    if (!account.includes("apps")) a.usos = [];
    // um celular é de uma pessoa só, e os que não voltam em 90 dias saem
    this.d = [...this.d.filter((x) => x !== a && x.marca !== brand && x.em > this.agora() - STORES), ...(account.length ? [a] : [])];
    this.conferir();
    if (account.length) {
      this.eram.set(id, account);
      this._disappeared(id, was.filter((c) => !account.includes(c)));
      for (const [f] of this._ends(account.filter((c) => !was.includes(c)))) this.casa.emitir("entity_registry_updated", { action: "create", entity_id: `sensor.site_${id}_${f}` });
      if (!was.length) this.casa.folksChanged(); // o rastreador entrou na pessoa
    }
    this._battery(a, object(d.bateria));
    this._wakeAlarm(a, object(d.despertador));
    this._health(a, object(d.saude));
    this._compras(a, itemList(d.avisos, 20));
    this._apps(a, itemList(d.apps, 100));
    this._persist();
    if (position && this.casa.lugar.vale()) this.casa.lugar.posicao({ id, login, ...position }); // com a base no Home Assistant, é ele que diz onde cada um está
    return { id, avisos: !!ofNotices };
  }

  /** O que a pessoa compartilhou com o aplicativo: o CorrerIA recebe como o Compartilhar do aplicativo do Home Assistant. */
  didSend({ id: session, login }, d) {
    const v = { url: text(d.url, 2000), text: text(d.texto, 8000), subject: text(d.titulo, 300) };
    if (!v.url && !v.text && !v.subject) throw new Refusal("Não veio nada para guardar.");
    this.casa.emitir(SHARE, Object.fromEntries(Object.entries(v).filter(([, x]) => x)), login);
    return { avisos: !!(this.casa.avisos.daSessao && this.casa.avisos.daSessao(session)) };
  }

  /** Quem saiu do site não conta mais nada: os sensores dele somem, e a posição é esquecida. */
  conferir() {
    const aliveItems = new Set(this.vivos().map((a) => a.id)), were = [...this.eram].filter(([id]) => !aliveItems.has(id));
    for (const [id, account] of were) {
      this.eram.delete(id);
      for (const k of [...this.soAqui.keys()]) if (k.startsWith(`${id} `)) this.soAqui.delete(k);
      this._disappeared(id, account);
    }
    if (were.length) this.casa.folksChanged();
  }

  /** O que este aparelho não conta mais. */
  _disappeared(id, account) {
    if (account.includes("posicao")) this.casa.lugar.esquecer(id);
    for (const [f] of this._ends(account)) {
      this.casa.emitir("entity_registry_updated", { action: "remove", entity_id: `sensor.site_${id}_${f}` });
      this.casa.emitir("state_changed", { entity_id: `sensor.site_${id}_${f}`, old_state: null, new_state: null });
    }
  }

  /** Um sensor mudou: o evento vai a quem acompanha. Igual ao que já estava, nada acontece. */
  _doChange(a, end, state, attributes = {}, at = this.agora()) {
    const s = this._ends(a.conta).find((x) => x[0] === end), before = this._state(a, s), where = end === "last_notification" ? null : a.estados;
    const kept = (where ? where[end] : this.soAqui.get(`${a.id} ${end}`)) || { state: NOTHING, attributes: {} };
    if (kept.state === state && JSON.stringify(kept.attributes) === JSON.stringify(attributes)) return;
    const newItem = { state, attributes, last_changed: new Date(at).toISOString() };
    if (where) where[end] = newItem;
    else this.soAqui.set(`${a.id} ${end}`, newItem);
    this.casa.emitir("state_changed", { entity_id: before.entity_id, old_state: before, new_state: this._state(a, s) });
  }

  _position(p) {
    const v = object(p), lat = v && number(v.lat, -90, 90), lon = v && number(v.lon, -180, 180), at = v && number(v.em, 1, this.agora() + 5 * 60000);
    return lat === null || lon === null || at === null || !(lat || lon) ? null : { lat, lon, precisao: number(v.precisao, 0, 1e6) ?? 0, em: at };
  }

  _battery(a, b) {
    const n = b && number(b.nivel, 0, 100);
    if (!a.conta.includes("bateria") || n === null) return;
    this._doChange(a, "battery_level", String(Math.round(n)));
    this._doChange(a, "battery_state", WORKLOAD.has(b.estado) ? b.estado : NOTHING);
  }

  /** Sem despertador nenhum, o estado é o do aplicativo do Home Assistant: unavailable. */
  _wakeAlarm(a, d) {
    if (!a.conta.includes("despertador") || !d) return;
    const at = number(d.em, 1, this.agora() + 400 * DAY);
    this._doChange(a, "next_alarm", at === null ? WITHOUT : new Date(at).toISOString(), at === null ? {} : { "Time in Milliseconds": at, Package: text(d.app, 120) });
  }

  /** A última de cada medida, com o dia em que foi tirada (o CronologIA não repete a que já tem). */
  _health(a, s) {
    if (!a.conta.includes("saude") || !s) return;
    const single = (name, endList, bands) => {
      const m = object(s[name]), at = m && number(m.em, 1, this.agora() + 5 * 60000), ns = endList.map((_, i) => m && number(i ? m.w : m.v, ...bands[i]));
      if (at === null || ns.includes(null)) return; // a pressão só vale com as duas
      endList.forEach((end, i) => this._doChange(a, end, String(Math.round(ns[i] * 1000) / 1000), { date: new Date(at).toISOString() }));
    };
    single("peso", ["weight"], [[0.05, 500]]);
    single("pressao", ["systolic_blood_pressure", "diastolic_blood_pressure"], [[20, 300], [10, 200]]);
    single("temperatura", ["body_temperature"], [[25, 45]]);
  }

  /** Cada aviso do banco é uma mudança do sensor: o GerencIA lê a compra dele. O aplicativo manda de novo o que não sabe se chegou, e a hora de
   *  cada um só cresce: o que já veio não vira outra compra. */
  _compras(a, notices) {
    if (!a.conta.includes("compras")) return;
    for (const x of notices) {
      const package_ = text(x.pacote, 120), at = number(x.em, 1, this.agora() + 5 * 60000), t = text(x.texto, 600);
      if (!PACKAGE.test(package_) || at === null || at <= (a.visto || 0) || !(t || x.titulo)) continue;
      a.visto = at;
      this._doChange(a, "last_notification", t.slice(0, 255) || NOTHING, { "android.title": text(x.titulo, 200), "android.text": t, package: package_, post_time: at });
    }
  }

  _apps(a, usages) {
    if (!a.conta.includes("apps")) return;
    const last = a.usos.length ? a.usos.at(-1)[2] : 0;
    const newOnes = usages.map((x) => [text(x.pacote, 120), text(x.nome, 80), number(x.em, 1, this.agora() + 5 * 60000)]).filter(([p, , at]) => PACKAGE.test(p) && at !== null && at > last).sort((x, y) => x[2] - y[2]);
    if (!newOnes.length) return;
    a.usos = [...a.usos, ...newOnes].filter(([, , at]) => at > this.agora() - HISTORY).slice(-MAX_USE_COUNT);
    const [package_, name, at] = newOnes.at(-1);
    this._doChange(a, "last_used_app", package_, { Label: name }, at);
  }
}

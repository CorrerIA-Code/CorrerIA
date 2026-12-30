// A casa do site: as listas e as agendas criadas aqui, os estados e os eventos, com as regras do Home Assistant. Quem pergunta é a requests.js.
// As do Google e do Outlook (external.js) aparecem junto; só as daqui se criam, se renomeiam e se apagam (this.lista).
//   casa.json          [{id, tipo, nome, arquivo}]: id é o nome que os apps guardam (todo.site_compras, calendar.site_familia)
//   casa/<arquivo>     os itens de cada lista e os compromissos de cada agenda
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { Calendar, INVALID, NOT_FOUND, wall, refusal as error } from "./calendar.js";
import { NO_DEVICE } from "./device.js";
import { ExternalAccess } from "./external.js";
import { write, read } from "./safe-write.js";
import { withDevices, withPeople } from "./household.js";
import { NAME } from "./text-sizes.js";
import { ItemList } from "./todo-list.js";
import { Place } from "./places.js";
import { Refusal } from "./people.js";

export const KINDS = {
  lista: { dominio: "todo", bits: 127, de: "local_todo", campo: "todo_list_name" },
  agenda: { dominio: "calendar", bits: 7, de: "local_calendar", campo: "calendar_name" },
};
/** Sem os avisos do site: ninguém recebe. */
const NO_NOTICES = { tem: () => false, servicos: () => ({}), trackers: () => new Map() };
export const SERVICE_LIST = { add_item: {}, update_item: {}, remove_item: {}, remove_completed_items: {}, get_items: {} };
const MINUTE = 60000;
export const isPromise = (r) => !!r && typeof r.then === "function";

export { error };
const inUTC = () => new Date().toISOString().replace("Z", "+00:00");
const homeNow = () => wall(new Date().toISOString());
const noAccent = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");

export class Home {
  /** modo(): "ha", "site" ou "aparelhos" (requests.js). gente(): as pessoas cadastradas no site. site: o endereço dele. fora: da external.js. */
  constructor(folder, { modo: mode = () => "site", gente: folks = () => [], site = "", fora: outside = {}, lugar: place = {} } = {}) {
    this.pasta = folder;
    this.arq = path.join(folder, "casa.json");
    this.modo = mode;
    this.gente = folks;
    this.site = site;
    this.avisos = NO_NOTICES; // os do site (notices.js), que o server.js põe
    this.aparelho = NO_DEVICE; // o que o aplicativo do Android conta (device.js), que o server.js põe
    this.lista = read(this.arq, []);
    this.abertas = new Map(); // id → a Lista ou a Agenda, lida quando alguém pede
    this.estados = new Map(); // o que os apps publicam (os sensores): os apps mandam de novo quando o site reinicia
    this.ligacoes = new Set();
    this.fluxos = new Map(); // «Nova lista» de um app: o id do pedido → o tipo
    this.antes = new Map(); // id → o estado da agenda no último minuto
    this.fora = new ExternalAccess(folder, {
      vale: () => ["site", "aparelhos"].includes(this.modo()),
      mudou: (id) => this._onChange(id),
      entrou: (id, existed) => (this.emitir("entity_registry_updated", { action: existed ? "update" : "create", entity_id: id, ...(existed ? { changes: {} } : {}) }), this._onChange(id)),
      saiu: (id) => this._left(id),
      ...outside,
    });
    this.lugar = new Place(folder, {
      vale: () => ["site", "aparelhos"].includes(this.modo()),
      gente: () => this.gente(),
      tudo: () => [...this.lugar.estados(), ...this._pessoas()],
      mudou: (newItem, before) => this.emitir("state_changed", { entity_id: (newItem || before).entity_id, old_state: before, new_state: newItem }),
      ...place,
    });
    this.relogio = setInterval(() => this._minute(), MINUTE);
    this.relogio.unref();
  }

  fechar() {
    clearInterval(this.relogio);
    this.fora.fechar();
    this.lugar.fechar();
  }

  // ---- as listas e as agendas
  /** As daqui e as de fora. A trazida do Home Assistant tem o nome de lá: com a base nele, vale a dele. */
  get todas() {
    return [...(this.modo() === "ha" ? this.lista.filter((x) => !x.trazida) : this.lista), ...this.fora.lista];
  }

  tem(id) {
    return this.todas.some((x) => x.id === id);
  }

  _aSingle(id, kind) {
    const x = this.todas.find((y) => y.id === id && (!kind || y.tipo === kind));
    if (!x) throw error(NOT_FOUND, kind === "agenda" ? "Esta agenda não existe mais." : "Esta lista não existe mais.");
    return x;
  }

  _arquivo(x) {
    return path.join(this.pasta, "casa", x.arquivo);
  }

  /** O que há dentro da lista ou da agenda. */
  dentro(id, kind) {
    const x = this._aSingle(id, kind);
    if (x.conta) return this.fora.dentro(id);
    if (!this.abertas.has(id)) this.abertas.set(id, x.tipo === "lista" ? new ItemList(read(this._arquivo(x), [])) : new Calendar(read(this._arquivo(x), {})));
    return this.abertas.get(id);
  }

  /** Faz (o nome do que a Lista ou a Agenda faz, e com o quê) e grava; se for recusado ou não gravar, vale o que estava no arquivo.
   *  Numa de fora, a resposta é uma promessa: o serviço responde primeiro. */
  _changing(id, kind, name, ...a) {
    const x = this._aSingle(id, kind);
    if (x.conta) return this.fora.mudar(id, name, a);
    const d = this.dentro(id);
    let r;
    try {
      r = d[name](...a);
      write(this._arquivo(x), x.tipo === "lista" ? d.itens : d.eventos);
    } catch (e) {
      this.abertas.delete(id);
      throw e;
    }
    this._onChange(id);
    return r;
  }

  _nome(name, kind, less) {
    const n = String(name || "").trim().replace(/\s+/g, " ").slice(0, NAME);
    if (!n) throw new Refusal("Escreva o nome.");
    if (this.lista.some((x) => x.tipo === kind && x.id !== less && x.nome.toLowerCase() === n.toLowerCase())) throw new Refusal(`Já existe uma ${kind} com este nome.`);
    return n;
  }

  criar(kind, name) {
    if (!Object.hasOwn(KINDS, kind)) throw new Refusal("Escolha lista ou agenda.");
    const n = this._nome(name, kind), base = `${KINDS[kind].dominio}.site_${noAccent(n) || kind}`;
    let id = base;
    for (let i = 2; this.tem(id); i++) id = `${base}_${i}`;
    return this._enter({ id, tipo: kind, nome: n, arquivo: `${id}.json` }, kind === "lista" ? [] : {});
  }

  /** Uma lista ou uma agenda que veio do Home Assistant, com o id de lá e tudo o que há dentro (from-home-assistant.js). */
  receber({ id, tipo: kind, nome: name }, inside) {
    if (!/^(?:todo|calendar)\.[a-z0-9_]{1,200}$/.test(id) || this.tem(id)) throw new Refusal("Esta já está no site.");
    let n = name;
    for (let i = 2; this.lista.some((x) => x.tipo === kind && x.nome.toLowerCase() === n.toLowerCase()); i++) n = `${name.slice(0, NAME - 4)} ${i}`;
    return this._enter({ id, tipo: kind, nome: this._nome(n, kind), arquivo: `${id}.json`, trazida: true }, inside);
  }

  _enter(x, inside) {
    x.chave = crypto.randomUUID().replaceAll("-", "");
    write(this._arquivo(x), inside);
    this.lista.push(x);
    write(this.arq, this.lista);
    this.abertas.delete(x.id);
    this.emitir("entity_registry_updated", { action: "create", entity_id: x.id });
    this._onChange(x.id);
    return x;
  }

  rename(id, name) {
    const x = this._aSingle(id);
    x.nome = this._nome(name, x.tipo, id);
    write(this.arq, this.lista);
    this.emitir("entity_registry_updated", { action: "update", entity_id: id, changes: {} });
    this._onChange(id);
  }

  /** Apaga com tudo o que há dentro. */
  apagar(id) {
    const x = this._aSingle(id);
    this.lista = this.lista.filter((y) => y !== x);
    write(this.arq, this.lista);
    fs.rmSync(this._arquivo(x), { force: true });
    this.abertas.delete(id);
    this._left(id);
  }

  _left(id) {
    this.antes.delete(id);
    this.emitir("entity_registry_updated", { action: "remove", entity_id: id });
    this.emitir("state_changed", { entity_id: id, old_state: null, new_state: null });
  }

  /** Para a tela de quem administra: [{id, tipo, nome, quantos}]. */
  summary() {
    return this.lista.map((x) => ({ id: x.id, tipo: x.tipo, nome: x.nome, quantos: x.tipo === "lista" ? this.dentro(x.id).abertos : Object.keys(this.dentro(x.id).eventos).length }));
  }

  // ---- os estados
  estado(id) {
    const x = this.todas.find((y) => y.id === id);
    if (!x) return this.aparelho.estado(id) || this.estados.get(id) || [...this.lugar.estados(), ...this._pessoas()].find((e) => e.entity_id === id) || null;
    const a = { friendly_name: x.nome, supported_features: x.bits ?? KINDS[x.tipo].bits };
    let state;
    if (x.tipo === "lista") state = String(this.dentro(id).abertos);
    else {
      const already = homeNow(), nxt = this.dentro(id).proximo(already);
      state = nxt && +wall(nxt.start) <= +already ? "on" : "off";
      const time = (t) => (nxt.all_day ? `${t} 00:00:00` : t.slice(0, 19).replace("T", " "));
      if (nxt) Object.assign(a, { message: nxt.summary, all_day: nxt.all_day, start_time: time(nxt.start), end_time: time(nxt.end), location: nxt.location || "", description: nxt.description || "" });
    }
    return { entity_id: id, state, attributes: a, last_changed: inUTC(), last_updated: inUTC(), context: { id: x.chave, parent_id: null, user_id: null } };
  }

  ofHome() {
    return [...this.todas.map((x) => this.estado(x.id)), ...this.lugar.estados()];
  }

  /** As pessoas do site, com os aparelhos e o lugar em que cada uma está. */
  _pessoas() {
    const r = this.trackers();
    return withPeople("get_states", [], this.gente()).map((e) => this.lugar.withPlace(withDevices(e, r)));
  }

  /** Um sensor que um app publica. Devolve true quando é novo. */
  publish(id, d) {
    if (!/^[a-z_]+\.[a-z0-9_]+$/.test(id) || d === null || typeof d !== "object" || d.state === undefined) throw error(INVALID, "O estado não vale.");
    if (this.tem(id)) throw error(INVALID, "Este nome é de uma lista ou de uma agenda.");
    const before = this.estados.get(id) || null, at = inUTC(), state = String(d.state);
    const newItem = { entity_id: id, state, attributes: d.attributes || {}, last_changed: before && before.state === state ? before.last_changed : at, last_updated: at, context: { id: crypto.randomUUID().replaceAll("-", ""), parent_id: null, user_id: null } };
    this.estados.set(id, newItem);
    this.emitir("state_changed", { entity_id: id, old_state: before, new_state: newItem });
    return !before;
  }

  esquecer(id) {
    const before = this.estados.get(id);
    if (!before) return false;
    this.estados.delete(id);
    this.emitir("state_changed", { entity_id: id, old_state: before, new_state: null });
    return true;
  }

  // ---- os eventos
  emitir(kind, data = {}, user_id = null) {
    const event = { event_type: kind, data, origin: "LOCAL", time_fired: inUTC(), context: { id: crypto.randomUUID().replaceAll("-", ""), parent_id: null, user_id } };
    for (const l of [...this.ligacoes]) l.evento(kind, event);
  }

  _onChange(id) {
    const e = this.estado(id);
    if (id.startsWith("calendar.")) this.antes.set(id, `${e.state} ${e.attributes.start_time}`);
    this.emitir("state_changed", { entity_id: id, old_state: null, new_state: e });
    for (const l of [...this.ligacoes]) l.conteudo(id);
  }

  /** Alguém entrou no cadastro de pessoas do site, mudou, saiu ou ligou os avisos num aparelho. */
  folksChanged() {
    if (this.modo() === "") return;
    for (const e of this._pessoas()) this.emitir("state_changed", { entity_id: e.entity_id, old_state: null, new_state: e });
  }

  /** login → os rastreadores dos aparelhos do site: os que recebem os avisos e os que contam algo à casa. */
  trackers() {
    const m = new Map(this.avisos.trackers());
    for (const [login, l] of this.aparelho.trackers()) m.set(login, [...new Set([...(m.get(login) || []), ...l])]);
    return m;
  }

  /** A agenda que começa ou acaba um compromisso muda de estado sozinha. */
  _minute() {
    if (!this.ligacoes.size) return;
    for (const x of this.todas) {
      if (x.tipo !== "agenda") continue;
      const e = this.estado(x.id), now = `${e.state} ${e.attributes.start_time}`, before = this.antes.get(x.id);
      this.antes.set(x.id, now);
      if (before !== undefined && before !== now) this.emitir("state_changed", { entity_id: x.id, old_state: null, new_state: e });
    }
  }

  // ---- os pedidos
  /** Um serviço das listas (todo.*) numa lista daqui. Devolve {items} no get_items, e nos outros null ou, numa de fora, a promessa. */
  servico(name, id, d) {
    if (name === "get_items") return { items: this._look(id, "lista").ler(d.status === undefined ? undefined : [].concat(d.status)) };
    const does = { add_item: ["por", d], update_item: ["mudar", d], remove_item: ["tirar", d.item ?? []], remove_completed_items: ["tirarFeitos"] }[name];
    if (!does) throw error("service_not_found", `O serviço todo.${name} não existe.`);
    const r = this._changing(id, "lista", ...does);
    return isPromise(r) ? r.then(() => null) : null;
  }

  /** O que há dentro, para quem abriu: uma de fora é lida de novo por trás. */
  _look(id, kind) {
    if (this._aSingle(id, kind).conta) this.fora.olhou(id);
    return this.dentro(id, kind);
  }

  /** As listas e as agendas daqui, como o registro do Home Assistant as diz. */
  registro(kind) {
    if (kind === "config/entity_registry/list_for_display") return [...this.todas.map((x) => ({ ei: x.id, pl: x.de || KINDS[x.tipo].de, en: x.nome })), ...this.aparelho.registro(kind)];
    return [...this.todas.map((x) => ({
      entity_id: x.id, id: x.chave, unique_id: x.chave, platform: x.de || KINDS[x.tipo].de, config_entry_id: x.chave, device_id: null, area_id: null, name: null, original_name: x.nome,
      disabled_by: null, hidden_by: null, entity_category: null, has_entity_name: false, icon: null, labels: [], categories: {}, options: {}, translation_key: null,
    })), ...this.aparelho.registro(kind)];
  }

  /** A resposta do Home Assistant com o que é daqui junto (as pessoas, as listas e as agendas); sem ele, `r` vem vazio. */
  doMerge(d, r) {
    const v = withPeople(d.type, this._withMine(d, r), this.gente()), its = this.trackers();
    if (d.type === "get_states") return v.map((e) => this.lugar.withPlace(withDevices(e, its)));
    if (!its.size) return v;
    if (d.type === "person/list") return Object.fromEntries(Object.entries(v).map(([k, l]) => [k, l.map((p) => (its.has(p.user_id) ? { ...p, device_trackers: [...(p.device_trackers || []), ...its.get(p.user_id)] } : p))]));
    if (d.type === "get_services") return { ...v, notify: { ...v.notify, ...this.avisos.servicos() } };
    return v;
  }

  _withMine(d, r) {
    if (d.type === "get_states") return [...r.filter((x) => !this.tem(x.entity_id)), ...this.ofHome(), ...this.estados.values(), ...this.aparelho.estados()];
    if (d.type === "config/device_registry/list") return [...r, ...this.aparelho.deviceList()];
    if (d.type === "config/entity_registry/list") return [...r, ...this.registro(d.type)];
    if (d.type === "config/entity_registry/list_for_display") return { ...r, entities: [...(r.entities || []), ...this.registro(d.type)] };
    if (d.type === "config/entity_registry/get_entries") return { ...r, ...Object.fromEntries(this.registro("").filter((x) => (d.entity_ids || []).includes(x.entity_id)).map((x) => [x.entity_id, x])) };
    return r;
  }

  /** Um pedido (WebSocket) sobre uma lista ou uma agenda daqui → o resultado (ou a promessa dele, numa de fora). */
  ofSingle(d) {
    const id = d.entity_id, fromThere = d.recurrence_range === "THISANDFUTURE";
    if (d.type === "todo/item/list") return { items: this._look(id, "lista").ler() };
    const does = {
      "todo/item/move": ["lista", "mover", d.uid, d.previous_uid],
      "calendar/event/create": ["agenda", "criar", d.event || {}],
      "calendar/event/update": ["agenda", "mudar", d.uid, d.event || {}, d.recurrence_id, fromThere],
      "calendar/event/delete": ["agenda", "apagar", d.uid, d.recurrence_id, fromThere],
    }[d.type];
    if (!does) throw error("unknown_command", "Pedido desconhecido.");
    const r = this._changing(id, ...does);
    return isPromise(r) ? r.then(() => null) : null;
  }

  /** Os compromissos de uma agenda entre duas datas. */
  compromissos(id, src, until) {
    const a = wall(src), b = wall(until);
    if (!a || !b || b < a) throw error(INVALID, "O período não vale.");
    return this._look(id, "agenda").between(a, b);
  }

  /** O weather.get_forecasts, na resposta do Home Assistant. */
  forecast(ids, d) {
    if (!["daily", "hourly"].includes(d.type)) throw error(INVALID, "A previsão é por dia ou por hora.");
    const has = this.lugar.estados().map((e) => e.entity_id);
    return Object.fromEntries(ids.filter((id) => id.startsWith("weather.") && has.includes(id)).map((id) => [id, { forecast: this.lugar.forecast(d.type) }]));
  }

  config() {
    const c = this.lugar.d.casa, country = (c && c.pais) || "BR"; // o país diz o código do telefone
    return {
      ...(c ? { latitude: c.lat, longitude: c.lon, radius: c.raio } : {}),
      location_name: "Casa", time_zone: process.env.TZ || Intl.DateTimeFormat().resolvedOptions().timeZone, version: "", state: "RUNNING", components: ["todo", "calendar"], language: country === "PT" ? "pt-PT" : "pt-BR", country, currency: "BRL",
      unit_system: { temperature: "°C", length: "km" }, external_url: this.site || null, internal_url: this.site || null,
    };
  }

  /** O «Nova lista» de um app, no caminho do Home Assistant: o primeiro passo pede o nome, o segundo cria. */
  flux(id, d) {
    if (!id) {
      const kind = Object.keys(KINDS).find((t) => KINDS[t].de === d.handler);
      if (!kind) throw error(NOT_FOUND, "Isto só existe no Home Assistant.");
      const flowId = crypto.randomUUID().replaceAll("-", "");
      if (this.fluxos.size > 50) this.fluxos.clear();
      this.fluxos.set(flowId, kind);
      return { type: "form", flow_id: flowId, handler: d.handler, step_id: "user", data_schema: [{ name: KINDS[kind].campo, required: true }], errors: {} };
    }
    const kind = this.fluxos.get(id);
    if (!kind) throw error(NOT_FOUND, "Este pedido acabou. Comece de novo.");
    this.fluxos.delete(id);
    try {
      const x = this.criar(kind, d[KINDS[kind].campo]);
      return { type: "create_entry", flow_id: id, handler: KINDS[kind].de, title: x.nome, result: { entry_id: x.chave, title: x.nome, domain: KINDS[kind].de } };
    } catch (e) {
      if (e instanceof Refusal) return { type: "abort", flow_id: id, handler: KINDS[kind].de, reason: e.message };
      throw e;
    }
  }
}

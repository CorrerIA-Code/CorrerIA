// A casa do site: as listas e as agendas criadas aqui, os estados e os eventos, com as regras do Home Assistant. Quem pergunta é a requests.js.
// As do Google e do Outlook (external.js) aparecem junto; só as daqui se criam, se renomeiam e se apagam (this.lista).
//   casa.json          [{id, tipo, nome, arquivo}]: id é o nome que os apps guardam (todo.site_compras, calendar.site_familia)
//   casa/<arquivo>     os itens de cada lista e os compromissos de cada agenda
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { Agenda, INVALIDO, NAO_ACHEI, parede, recusa as erro } from "./calendar.js";
import { SEM_APARELHO } from "./device.js";
import { Fora } from "./external.js";
import { gravar, ler } from "./safe-write.js";
import { comAparelhos, comGente } from "./household.js";
import { Lista } from "./todo-list.js";
import { Lugar } from "./places.js";
import { Recusa } from "./people.js";

export const TIPOS = {
  lista: { dominio: "todo", bits: 127, de: "local_todo", campo: "todo_list_name" },
  agenda: { dominio: "calendar", bits: 7, de: "local_calendar", campo: "calendar_name" },
};
export const NOME_MAX = 60;
/** Sem os avisos do site: ninguém recebe. */
const SEM_AVISOS = { tem: () => false, servicos: () => ({}), rastreadores: () => new Map() };
export const SERVICOS = { add_item: {}, update_item: {}, remove_item: {}, remove_completed_items: {}, get_items: {} };
const MINUTO = 60000;
export const ePromessa = (r) => !!r && typeof r.then === "function";

export { erro };
const emUTC = () => new Date().toISOString().replace("Z", "+00:00");
const agoraDaCasa = () => parede(new Date().toISOString());
const semAcento = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");

export class Casa {
  /** modo(): "ha", "site" ou "aparelhos" (requests.js). gente(): as pessoas cadastradas no site. site: o endereço dele. fora: da external.js. */
  constructor(pasta, { modo = () => "site", gente = () => [], site = "", fora = {}, lugar = {} } = {}) {
    this.pasta = pasta;
    this.arq = path.join(pasta, "casa.json");
    this.modo = modo;
    this.gente = gente;
    this.site = site;
    this.avisos = SEM_AVISOS; // os do site (notices.js), que o server.js põe
    this.aparelho = SEM_APARELHO; // o que o aplicativo do Android conta (device.js), que o server.js põe
    this.lista = ler(this.arq, []);
    this.abertas = new Map(); // id → a Lista ou a Agenda, lida quando alguém pede
    this.estados = new Map(); // o que os apps publicam (os sensores): os apps mandam de novo quando o site reinicia
    this.ligacoes = new Set();
    this.fluxos = new Map(); // «Nova lista» de um app: o id do pedido → o tipo
    this.antes = new Map(); // id → o estado da agenda no último minuto
    this.fora = new Fora(pasta, {
      vale: () => ["site", "aparelhos"].includes(this.modo()),
      mudou: (id) => this._mudou(id),
      entrou: (id, havia) => (this.emitir("entity_registry_updated", { action: havia ? "update" : "create", entity_id: id, ...(havia ? { changes: {} } : {}) }), this._mudou(id)),
      saiu: (id) => this._saiu(id),
      ...fora,
    });
    this.lugar = new Lugar(pasta, {
      vale: () => ["site", "aparelhos"].includes(this.modo()),
      gente: () => this.gente(),
      tudo: () => [...this.lugar.estados(), ...this._pessoas()],
      mudou: (novo, antes) => this.emitir("state_changed", { entity_id: (novo || antes).entity_id, old_state: antes, new_state: novo }),
      ...lugar,
    });
    this.relogio = setInterval(() => this._minuto(), MINUTO);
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

  _uma(id, tipo) {
    const x = this.todas.find((y) => y.id === id && (!tipo || y.tipo === tipo));
    if (!x) throw erro(NAO_ACHEI, tipo === "agenda" ? "Esta agenda não existe mais." : "Esta lista não existe mais.");
    return x;
  }

  _arquivo(x) {
    return path.join(this.pasta, "casa", x.arquivo);
  }

  /** O que há dentro da lista ou da agenda. */
  dentro(id, tipo) {
    const x = this._uma(id, tipo);
    if (x.conta) return this.fora.dentro(id);
    if (!this.abertas.has(id)) this.abertas.set(id, x.tipo === "lista" ? new Lista(ler(this._arquivo(x), [])) : new Agenda(ler(this._arquivo(x), {})));
    return this.abertas.get(id);
  }

  /** Faz (o nome do que a Lista ou a Agenda faz, e com o quê) e grava; se for recusado ou não gravar, vale o que estava no arquivo.
   *  Numa de fora, a resposta é uma promessa: o serviço responde primeiro. */
  _mudando(id, tipo, nome, ...a) {
    const x = this._uma(id, tipo);
    if (x.conta) return this.fora.mudar(id, nome, a);
    const d = this.dentro(id);
    let r;
    try {
      r = d[nome](...a);
      gravar(this._arquivo(x), x.tipo === "lista" ? d.itens : d.eventos);
    } catch (e) {
      this.abertas.delete(id);
      throw e;
    }
    this._mudou(id);
    return r;
  }

  _nome(nome, tipo, menos) {
    const n = String(nome || "").trim().replace(/\s+/g, " ").slice(0, NOME_MAX);
    if (!n) throw new Recusa("Escreva o nome.");
    if (this.lista.some((x) => x.tipo === tipo && x.id !== menos && x.nome.toLowerCase() === n.toLowerCase())) throw new Recusa(`Já existe uma ${tipo} com este nome.`);
    return n;
  }

  criar(tipo, nome) {
    if (!Object.hasOwn(TIPOS, tipo)) throw new Recusa("Escolha lista ou agenda.");
    const n = this._nome(nome, tipo), base = `${TIPOS[tipo].dominio}.site_${semAcento(n) || tipo}`;
    let id = base;
    for (let i = 2; this.tem(id); i++) id = `${base}_${i}`;
    return this._entrar({ id, tipo, nome: n, arquivo: `${id}.json` }, tipo === "lista" ? [] : {});
  }

  /** Uma lista ou uma agenda que veio do Home Assistant, com o id de lá e tudo o que há dentro (from-home-assistant.js). */
  receber({ id, tipo, nome }, dentro) {
    if (!/^(?:todo|calendar)\.[a-z0-9_]{1,200}$/.test(id) || this.tem(id)) throw new Recusa("Esta já está no site.");
    let n = nome;
    for (let i = 2; this.lista.some((x) => x.tipo === tipo && x.nome.toLowerCase() === n.toLowerCase()); i++) n = `${nome.slice(0, NOME_MAX - 4)} ${i}`;
    return this._entrar({ id, tipo, nome: this._nome(n, tipo), arquivo: `${id}.json`, trazida: true }, dentro);
  }

  _entrar(x, dentro) {
    x.chave = crypto.randomUUID().replaceAll("-", "");
    gravar(this._arquivo(x), dentro);
    this.lista.push(x);
    gravar(this.arq, this.lista);
    this.abertas.delete(x.id);
    this.emitir("entity_registry_updated", { action: "create", entity_id: x.id });
    this._mudou(x.id);
    return x;
  }

  renomear(id, nome) {
    const x = this._uma(id);
    x.nome = this._nome(nome, x.tipo, id);
    gravar(this.arq, this.lista);
    this.emitir("entity_registry_updated", { action: "update", entity_id: id, changes: {} });
    this._mudou(id);
  }

  /** Apaga com tudo o que há dentro. */
  apagar(id) {
    const x = this._uma(id);
    this.lista = this.lista.filter((y) => y !== x);
    gravar(this.arq, this.lista);
    fs.rmSync(this._arquivo(x), { force: true });
    this.abertas.delete(id);
    this._saiu(id);
  }

  _saiu(id) {
    this.antes.delete(id);
    this.emitir("entity_registry_updated", { action: "remove", entity_id: id });
    this.emitir("state_changed", { entity_id: id, old_state: null, new_state: null });
  }

  /** Para a tela de quem administra: [{id, tipo, nome, quantos}]. */
  resumo() {
    return this.lista.map((x) => ({ id: x.id, tipo: x.tipo, nome: x.nome, quantos: x.tipo === "lista" ? this.dentro(x.id).abertos : Object.keys(this.dentro(x.id).eventos).length }));
  }

  // ---- os estados
  estado(id) {
    const x = this.todas.find((y) => y.id === id);
    if (!x) return this.aparelho.estado(id) || this.estados.get(id) || [...this.lugar.estados(), ...this._pessoas()].find((e) => e.entity_id === id) || null;
    const a = { friendly_name: x.nome, supported_features: x.bits ?? TIPOS[x.tipo].bits };
    let state;
    if (x.tipo === "lista") state = String(this.dentro(id).abertos);
    else {
      const ja = agoraDaCasa(), prox = this.dentro(id).proximo(ja);
      state = prox && +parede(prox.start) <= +ja ? "on" : "off";
      const hora = (t) => (prox.all_day ? `${t} 00:00:00` : t.slice(0, 19).replace("T", " "));
      if (prox) Object.assign(a, { message: prox.summary, all_day: prox.all_day, start_time: hora(prox.start), end_time: hora(prox.end), location: prox.location || "", description: prox.description || "" });
    }
    return { entity_id: id, state, attributes: a, last_changed: emUTC(), last_updated: emUTC(), context: { id: x.chave, parent_id: null, user_id: null } };
  }

  daCasa() {
    return [...this.todas.map((x) => this.estado(x.id)), ...this.lugar.estados()];
  }

  /** As pessoas do site, com os aparelhos e o lugar em que cada uma está. */
  _pessoas() {
    const r = this.rastreadores();
    return comGente("get_states", [], this.gente()).map((e) => this.lugar.comLugar(comAparelhos(e, r)));
  }

  /** Um sensor que um app publica. Devolve true quando é novo. */
  publicar(id, d) {
    if (!/^[a-z_]+\.[a-z0-9_]+$/.test(id) || d === null || typeof d !== "object" || d.state === undefined) throw erro(INVALIDO, "O estado não vale.");
    if (this.tem(id)) throw erro(INVALIDO, "Este nome é de uma lista ou de uma agenda.");
    const antes = this.estados.get(id) || null, em = emUTC(), state = String(d.state);
    const novo = { entity_id: id, state, attributes: d.attributes || {}, last_changed: antes && antes.state === state ? antes.last_changed : em, last_updated: em, context: { id: crypto.randomUUID().replaceAll("-", ""), parent_id: null, user_id: null } };
    this.estados.set(id, novo);
    this.emitir("state_changed", { entity_id: id, old_state: antes, new_state: novo });
    return !antes;
  }

  esquecer(id) {
    const antes = this.estados.get(id);
    if (!antes) return false;
    this.estados.delete(id);
    this.emitir("state_changed", { entity_id: id, old_state: antes, new_state: null });
    return true;
  }

  // ---- os eventos
  emitir(tipo, data = {}, user_id = null) {
    const event = { event_type: tipo, data, origin: "LOCAL", time_fired: emUTC(), context: { id: crypto.randomUUID().replaceAll("-", ""), parent_id: null, user_id } };
    for (const l of [...this.ligacoes]) l.evento(tipo, event);
  }

  _mudou(id) {
    const e = this.estado(id);
    if (id.startsWith("calendar.")) this.antes.set(id, `${e.state} ${e.attributes.start_time}`);
    this.emitir("state_changed", { entity_id: id, old_state: null, new_state: e });
    for (const l of [...this.ligacoes]) l.conteudo(id);
  }

  /** Alguém entrou no cadastro de pessoas do site, mudou, saiu ou ligou os avisos num aparelho. */
  mudouGente() {
    if (this.modo() === "") return;
    for (const e of this._pessoas()) this.emitir("state_changed", { entity_id: e.entity_id, old_state: null, new_state: e });
  }

  /** login → os rastreadores dos aparelhos do site: os que recebem os avisos e os que contam algo à casa. */
  rastreadores() {
    const m = new Map(this.avisos.rastreadores());
    for (const [login, l] of this.aparelho.rastreadores()) m.set(login, [...new Set([...(m.get(login) || []), ...l])]);
    return m;
  }

  /** A agenda que começa ou acaba um compromisso muda de estado sozinha. */
  _minuto() {
    if (!this.ligacoes.size) return;
    for (const x of this.todas) {
      if (x.tipo !== "agenda") continue;
      const e = this.estado(x.id), agora = `${e.state} ${e.attributes.start_time}`, antes = this.antes.get(x.id);
      this.antes.set(x.id, agora);
      if (antes !== undefined && antes !== agora) this.emitir("state_changed", { entity_id: x.id, old_state: null, new_state: e });
    }
  }

  // ---- os pedidos
  /** Um serviço das listas (todo.*) numa lista daqui. Devolve {items} no get_items, e nos outros null ou, numa de fora, a promessa. */
  servico(nome, id, d) {
    if (nome === "get_items") return { items: this._olhar(id, "lista").ler(d.status === undefined ? undefined : [].concat(d.status)) };
    const faz = { add_item: ["por", d], update_item: ["mudar", d], remove_item: ["tirar", d.item ?? []], remove_completed_items: ["tirarFeitos"] }[nome];
    if (!faz) throw erro("service_not_found", `O serviço todo.${nome} não existe.`);
    const r = this._mudando(id, "lista", ...faz);
    return ePromessa(r) ? r.then(() => null) : null;
  }

  /** O que há dentro, para quem abriu: uma de fora é lida de novo por trás. */
  _olhar(id, tipo) {
    if (this._uma(id, tipo).conta) this.fora.olhou(id);
    return this.dentro(id, tipo);
  }

  /** As listas e as agendas daqui, como o registro do Home Assistant as diz. */
  registro(tipo) {
    if (tipo === "config/entity_registry/list_for_display") return [...this.todas.map((x) => ({ ei: x.id, pl: x.de || TIPOS[x.tipo].de, en: x.nome })), ...this.aparelho.registro(tipo)];
    return [...this.todas.map((x) => ({
      entity_id: x.id, id: x.chave, unique_id: x.chave, platform: x.de || TIPOS[x.tipo].de, config_entry_id: x.chave, device_id: null, area_id: null, name: null, original_name: x.nome,
      disabled_by: null, hidden_by: null, entity_category: null, has_entity_name: false, icon: null, labels: [], categories: {}, options: {}, translation_key: null,
    })), ...this.aparelho.registro(tipo)];
  }

  /** A resposta do Home Assistant com o que é daqui junto (as pessoas, as listas e as agendas); sem ele, `r` vem vazio. */
  juntar(d, r) {
    const v = comGente(d.type, this._comAsMinhas(d, r), this.gente()), dela = this.rastreadores();
    if (d.type === "get_states") return v.map((e) => this.lugar.comLugar(comAparelhos(e, dela)));
    if (!dela.size) return v;
    if (d.type === "person/list") return Object.fromEntries(Object.entries(v).map(([k, l]) => [k, l.map((p) => (dela.has(p.user_id) ? { ...p, device_trackers: [...(p.device_trackers || []), ...dela.get(p.user_id)] } : p))]));
    if (d.type === "get_services") return { ...v, notify: { ...v.notify, ...this.avisos.servicos() } };
    return v;
  }

  _comAsMinhas(d, r) {
    if (d.type === "get_states") return [...r.filter((x) => !this.tem(x.entity_id)), ...this.daCasa(), ...this.estados.values(), ...this.aparelho.estados()];
    if (d.type === "config/device_registry/list") return [...r, ...this.aparelho.dispositivos()];
    if (d.type === "config/entity_registry/list") return [...r, ...this.registro(d.type)];
    if (d.type === "config/entity_registry/list_for_display") return { ...r, entities: [...(r.entities || []), ...this.registro(d.type)] };
    if (d.type === "config/entity_registry/get_entries") return { ...r, ...Object.fromEntries(this.registro("").filter((x) => (d.entity_ids || []).includes(x.entity_id)).map((x) => [x.entity_id, x])) };
    return r;
  }

  /** Um pedido (WebSocket) sobre uma lista ou uma agenda daqui → o resultado (ou a promessa dele, numa de fora). */
  deUma(d) {
    const id = d.entity_id, dali = d.recurrence_range === "THISANDFUTURE";
    if (d.type === "todo/item/list") return { items: this._olhar(id, "lista").ler() };
    const faz = {
      "todo/item/move": ["lista", "mover", d.uid, d.previous_uid],
      "calendar/event/create": ["agenda", "criar", d.event || {}],
      "calendar/event/update": ["agenda", "mudar", d.uid, d.event || {}, d.recurrence_id, dali],
      "calendar/event/delete": ["agenda", "apagar", d.uid, d.recurrence_id, dali],
    }[d.type];
    if (!faz) throw erro("unknown_command", "Pedido desconhecido.");
    const r = this._mudando(id, ...faz);
    return ePromessa(r) ? r.then(() => null) : null;
  }

  /** Os compromissos de uma agenda entre duas datas. */
  compromissos(id, de, ate) {
    const a = parede(de), b = parede(ate);
    if (!a || !b || b < a) throw erro(INVALIDO, "O período não vale.");
    return this._olhar(id, "agenda").entre(a, b);
  }

  /** O weather.get_forecasts, na resposta do Home Assistant. */
  previsao(ids, d) {
    if (!["daily", "hourly"].includes(d.type)) throw erro(INVALIDO, "A previsão é por dia ou por hora.");
    const tem = this.lugar.estados().map((e) => e.entity_id);
    return Object.fromEntries(ids.filter((id) => id.startsWith("weather.") && tem.includes(id)).map((id) => [id, { forecast: this.lugar.previsao(d.type) }]));
  }

  config() {
    const c = this.lugar.d.casa;
    return {
      ...(c ? { latitude: c.lat, longitude: c.lon, radius: c.raio } : {}),
      location_name: "Casa", time_zone: process.env.TZ || Intl.DateTimeFormat().resolvedOptions().timeZone, version: "", state: "RUNNING", components: ["todo", "calendar"], language: "pt-BR", country: "BR", currency: "BRL",
      unit_system: { temperature: "°C", length: "km" }, external_url: this.site || null, internal_url: this.site || null,
    };
  }

  /** O «Nova lista» de um app, no caminho do Home Assistant: o primeiro passo pede o nome, o segundo cria. */
  fluxo(id, d) {
    if (!id) {
      const tipo = Object.keys(TIPOS).find((t) => TIPOS[t].de === d.handler);
      if (!tipo) throw erro(NAO_ACHEI, "Isto só existe no Home Assistant.");
      const flow_id = crypto.randomUUID().replaceAll("-", "");
      if (this.fluxos.size > 50) this.fluxos.clear();
      this.fluxos.set(flow_id, tipo);
      return { type: "form", flow_id, handler: d.handler, step_id: "user", data_schema: [{ name: TIPOS[tipo].campo, required: true }], errors: {} };
    }
    const tipo = this.fluxos.get(id);
    if (!tipo) throw erro(NAO_ACHEI, "Este pedido acabou. Comece de novo.");
    this.fluxos.delete(id);
    try {
      const x = this.criar(tipo, d[TIPOS[tipo].campo]);
      return { type: "create_entry", flow_id: id, handler: TIPOS[tipo].de, title: x.nome, result: { entry_id: x.chave, title: x.nome, domain: TIPOS[tipo].de } };
    } catch (e) {
      if (e instanceof Recusa) return { type: "abort", flow_id: id, handler: TIPOS[tipo].de, reason: e.message };
      throw e;
    }
  }
}

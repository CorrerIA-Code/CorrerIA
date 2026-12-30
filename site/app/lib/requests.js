// Os pedidos dos apps que a casa do site responde: pelo WebSocket (HomeConnection) e por http (rest). Quem responde depende do modo:
//   "ha"         a base é o Home Assistant: daqui, só as listas e as agendas do site, juntas com as dele
//   "site"       a base é o site: tudo é respondido aqui, e o que só existe no Home Assistant vem vazio
//   "aparelhos"  a base é o site, e o Home Assistant fica ligado só para luz, tomada, porta, sensor e câmera
import { INVALID, NOT_FOUND } from "./calendar.js";
import { SERVICE_LIST, isPromise, error } from "./house.js";
import { withDevices } from "./household.js";

/** O que é da base: com ela no site, nada disto vem do Home Assistant, mesmo com os aparelhos ligados. */
const FROM_BASE = new Set(["person", "zone", "device_tracker", "todo", "calendar", "weather", "notify", "persistent_notification", "ai_task", "conversation", "stt", "tts", "tag", "assist_satellite", "wake_word", "imap"]);
const domain = (id) => String(id || "").split(".")[0];
/** As caixas de som são aparelhos: a Alexa é uma entidade notify, e as outras falam pela Texto para fala. */
const OF_SPEAKERS = new Set(["notify.send_message", "tts.speak"]);
export const fromDevice = (id) => !FROM_BASE.has(domain(id)) || domain(id) === "notify";
const deviceService = (domain, service) => !FROM_BASE.has(domain) || OF_SPEAKERS.has(`${domain}.${service}`);
const OF_DEVICES = /^(get_states|tts\/engine\/list|subscribe_trigger|config\/(entity|device|area|floor|label)_registry\/|energy\/|recorder\/|history\/|homeassistant\/expose_entity\/)/;
const DEVICE_EVENTS = ["state_changed", "entity_registry_updated", "tag_scanned"]; // o tag_scanned: a Etiqueta de encostar do CronologIA
const ONLY_WITH_HA = "Isto só existe com o Home Assistant.";

const ONE_BY = /^(todo\/item\/|calendar\/event\/)/;
const MERGE_WINDOW = ["get_states", "get_services", "config/auth/list", "person/list", "config/entity_registry/list", "config/entity_registry/list_for_display", "config/entity_registry/get_entries", "config/device_registry/list"];

function failure(code, sentence) {
  throw error(code, sentence);
}

const BELL = { create: {}, dismiss: {} };
const TIME = { get_forecasts: {} };
const isWeather = (domain, service, onItsOwn) => onItsOwn && domain === "weather" && service === "get_forecasts";
/** O serviço notify ou o sino que é daqui: a promessa do envio, ou null quando é do Home Assistant. O sino só é daqui com a base no site. */
function notice(home, domain, service, data, onItsOwn) {
  if (domain === "notify" && home.avisos.tem(service)) return home.avisos.doSend(service, data);
  return domain === "persistent_notification" && onItsOwn && home.avisos.sino ? home.avisos.sino(service, data) : null;
}

/** O que o Home Assistant responderia numa casa sem nada; o que não está aqui é um comando desconhecido. */
const EMPTY = {
  get_states: () => [], get_panels: () => ({}), "config/entity_registry/list": () => [], "config/entity_registry/list_for_display": () => ({ entity_categories: {}, entities: [] }),
  "config/entity_registry/get_entries": () => ({}), "config/device_registry/list": () => [], "config/area_registry/list": () => [], "config/auth/list": () => [], "person/list": () => ({ storage: [], config: [] }),
  "config_entries/get": () => [], get_services: () => ({ todo: SERVICE_LIST, notify: {}, persistent_notification: BELL, weather: TIME }), get_config: (home) => home.config(),
};

/** Uma ligação (WebSocket) de um app com a casa do site. enviar(objeto). */
export class HomeConnection {
  constructor(home, submit) {
    this.casa = home;
    this.enviar = submit;
    this.assina = new Map(); // id do pedido → {evento} ou {de, comeco, fim}
    home.ligacoes.add(this);
  }

  fechar() {
    this.casa.ligacoes.delete(this);
  }

  evento(kind, event) {
    for (const [id, a] of this.assina) {
      if (a.evento !== undefined && (a.evento === null || a.evento === kind)) this.enviar({ id, type: "event", event });
      if (a.gatilho && kind === "state_changed" && a.gatilho.has(event.data.entity_id) && event.data.new_state) this.enviar({ id, type: "event", event: { variables: { trigger: { platform: "state", entity_id: event.data.entity_id, from_state: event.data.old_state, to_state: event.data.new_state, for: null } }, context: event.context } });
    }
  }

  /** O que mudou numa lista ou numa agenda vai inteiro a quem a acompanha. */
  conteudo(src) {
    for (const [id, a] of this.assina) if (a.de === src) this.enviar({ id, type: "event", event: this._content(a) });
  }

  _content(a) {
    return a.comeco === undefined ? { items: this.casa.dentro(a.de, "lista").ler() } : { events: this.casa.compromissos(a.de, a.comeco, a.fim) };
  }

  /** Responde ao pedido com o que `fazer` devolve (na hora ou, numa agenda de fora, quando o serviço responder), ou com a recusa dele. true: deu certo. */
  _make(d, make) {
    const correct = (r) => (this.enviar({ id: d.id, type: "result", success: true, result: r ?? null }), true);
    const refused = (e) => {
      if (!e.codigo) throw e;
      this.enviar({ id: d.id, type: "result", success: false, error: { code: e.codigo, message: e.message } });
      return false;
    };
    let r;
    try {
      r = make();
    } catch (e) {
      return refused(e);
    }
    return isPromise(r) ? (r.then(correct, refused), true) : correct(r);
  }

  /** Um pedido de um app. true: respondido aqui. false: vai ao Home Assistant. noHA: os aparelhos estão fora do ar. */
  asked(d, noHA = false) {
    const mode = this.casa.modo(), onItsOwn = mode !== "ha", devices = mode === "aparelhos" && !noHA, kind = String(d.type || "");
    if (ONE_BY.test(kind) && (onItsOwn || this.casa.tem(d.entity_id))) return this._ofOne(d, kind), true;
    if (kind === "call_service") return this._service(d, onItsOwn, devices);
    if (kind === "unsubscribe_events") {
      const a = this.assina.get(d.subscription);
      this.assina.delete(d.subscription);
      if (!(a && (a.de || (a.gatilho && !a.tambem))) && (!onItsOwn || (devices && (!a || a.tambem)))) return false;
      this._make(d, () => (a ? null : failure(NOT_FOUND, "Esta assinatura não existe.")));
      return true;
    }
    if (kind === "subscribe_events") {
      const also = !onItsOwn || (devices && DEVICE_EVENTS.includes(d.event_type));
      this.assina.set(d.id, { evento: d.event_type ?? null, tambem: also });
      return !also && (this._make(d, () => null), true);
    }
    if (kind === "subscribe_trigger" && d.trigger && d.trigger.platform === "state") {
      // o app acompanha um sensor do aplicativo do Android: os daqui são avisados daqui, e os outros, pelo Home Assistant
      const ids = [].concat(d.trigger.entity_id ?? []), mineList = ids.filter((id) => this.casa.aparelho.estado(id)), also = !!mineList.length && mineList.length < ids.length && (!onItsOwn || devices);
      if (mineList.length) this.assina.set(d.id, { gatilho: new Set(mineList), tambem: also });
      if (mineList.length && !also) return this._make(d, () => null), true;
    }
    if (!onItsOwn || (devices && OF_DEVICES.test(kind))) return false;
    if (kind === "ping") this.enviar({ id: d.id, type: "pong" });
    else if (kind === "fire_event") this._make(d, () => (this.casa.emitir(String(d.event_type), d.event_data || {}), { context: {} }));
    else this._make(d, () => this.casa.doMerge(d, (Object.hasOwn(EMPTY, kind) ? EMPTY[kind] : () => failure("unknown_command", ONLY_WITH_HA))(this.casa)));
    return true;
  }

  _ofOne(d, kind) {
    if (!kind.endsWith("/subscribe")) return this._make(d, () => this.casa.ofSingle(d));
    const a = { de: d.entity_id, ...(kind.startsWith("calendar") ? { comeco: d.start, fim: d.end } : {}) };
    let event;
    if (!this._make(d, () => void (event = this._content(a)))) return false;
    this.assina.set(d.id, a);
    return this.enviar({ id: d.id, type: "event", event }); // depois do resultado, como no Home Assistant
  }

  _service(d, onItsOwn, devices) {
    const data = d.service_data || {}, target = [].concat((d.target && d.target.entity_id) ?? data.entity_id ?? []);
    if (d.domain === "todo" && target.length && (onItsOwn || target.every((id) => this.casa.tem(id)))) {
      this._make(d, () => {
        const l = target.map((id) => this.casa.servico(d.service, id, data));
        const r = () => ({ context: {}, response: d.service === "get_items" ? Object.fromEntries(target.map((id, i) => [id, l[i]])) : null });
        return l.some(isPromise) ? Promise.all(l).then(r) : r();
      });
      return true;
    }
    const myOne = notice(this.casa, d.domain, d.service, data, onItsOwn);
    if (myOne) return this._make(d, () => myOne.then(() => ({ context: {}, response: null })));
    if (isWeather(d.domain, d.service, onItsOwn)) return this._make(d, () => ({ context: {}, response: this.casa.forecast(target, data) })), true;
    if (!onItsOwn || (devices && deviceService(d.domain, d.service))) return false;
    this._make(d, () => failure("service_not_found", ONLY_WITH_HA));
    return true;
  }
}

/** Do que vem do Home Assistant, só os aparelhos (com a base no site). */
function devicesOnly(d, r) {
  if (d.type === "get_states" || d.type === "config/entity_registry/list") return r.filter((x) => fromDevice(x.entity_id));
  if (d.type === "config/entity_registry/list_for_display") return { ...r, entities: (r.entities || []).filter((x) => fromDevice(x.ei)) };
  return r;
}
export const doMerge = (home, d, r) => home.doMerge(d, home.modo() === "aparelhos" ? devicesOnly(d, r) : r);

/** O que foi ao Home Assistant: pediu() guarda o que um app perguntou, e veio() junta na resposta o que é daqui. */
export function matcher(home) {
  const waits = new Map(), devices = home.modo() === "aparelhos"; // o id do pedido → o pedido
  return {
    espera: waits,
    asked(d) {
      if (devices || MERGE_WINDOW.includes(d.type)) waits.set(d.id, d);
    },
    /** O texto que vai ao app; "" quando não é para ele. */
    veio(text) {
      const peopleList = text.includes("person.") && text.includes('"state_changed"') ? home.trackers() : null;
      const event = (devices && text.includes('"event_type"')) || (peopleList && peopleList.size);
      if (!event && (!waits.size || !text.includes('"result"'))) return text;
      const v = JSON.parse(text), l = [];
      for (const m of [].concat(v)) {
        if (m.type === "event" && devices && m.event && m.event.data.entity_id && DEVICE_EVENTS.includes(m.event.event_type) && !fromDevice(m.event.data.entity_id)) continue;
        if (peopleList && m.type === "event" && m.event && m.event.event_type === "state_changed") m.event.data.new_state = withDevices(m.event.data.new_state, peopleList);
        if (m.type === "result" && waits.has(m.id)) {
          if (m.success && m.result) m.result = doMerge(home, waits.get(m.id), m.result);
          waits.delete(m.id);
        }
        l.push(m);
      }
      return l.length ? JSON.stringify(Array.isArray(v) ? l : l[0]) : "";
    },
  };
}

// ---- http
/** A lista dos serviços (/api/services) com os aparelhos que recebem os avisos do site. */
export function withServices(home, l) {
  const mineList = home.avisos.servicos();
  if (!Object.keys(mineList).length) return l;
  const before = l.find((x) => x.domain === "notify");
  return [...l.filter((x) => x !== before), { domain: "notify", services: { ...(before && before.services), ...mineList } }];
}

const STATUS = { [NOT_FOUND]: 404, [INVALID]: 400, service_not_found: 400 }; // o resto é de uma agenda de fora: 503
const when = (t) => (t.length === 10 ? { date: t } : { dateTime: t });

/** Um pedido http de um app (/api/…): {status, d} quando a resposta é daqui; null quando é do Home Assistant. */
export async function rest(home, method, path, body, noHA = false) {
  const u = new URL(path, "http://casa"), parts = u.pathname.replace(/^\/api\/?/, "").split("/"), mode = home.modo();
  try {
    const d = body && body.length ? JSON.parse(body.toString("utf8")) : {};
    const r = await fromHere(home, method, parts.map(decodeURIComponent), u.searchParams, d, mode !== "ha", mode === "aparelhos" && !noHA);
    return r === undefined ? { status: 404, d: { message: ONLY_WITH_HA } } : r;
  } catch (e) {
    if (e instanceof SyntaxError || e instanceof URIError) return mode === "ha" ? null : { status: 400, d: { message: "O pedido não vale." } };
    if (!e.codigo) throw e;
    return { status: STATUS[e.codigo] || 503, d: { message: e.message } };
  }
}

/** Dos aparelhos, por http. Um modelo (template) que fala das pessoas ou dos lugares é da base. */
function isFromDevices(home, method, a, b, c, d) {
  if (a === "states") return method === "GET" && (!b || (fromDevice(b) && !home.estado(b)));
  if (a === "services") return method === "POST" && deviceService(b, c);
  if (a === "template") return !/\b(person|zone|device_tracker)\b/.test(String(d.template));
  return ["history", "camera_proxy", "conversation"].includes(a);
}

/** {status, d}; null: é do Home Assistant; undefined: não existe aqui. */
async function fromHere(home, method, [a, b = "", c = "", part = ""], q, d, onItsOwn, devices) {
  const ok = (r, status = 200) => ({ status, d: r }), bad = (status, message) => ({ status, d: { message } });
  if (a === "calendars" && method === "GET" && (onItsOwn || home.tem(b))) {
    if (!b) return ok(home.todas.filter((x) => x.tipo === "agenda").map((x) => ({ entity_id: x.id, name: x.nome })));
    return ok(home.compromissos(b, q.get("start"), q.get("end")).map(({ all_day, ...e }) => ({ ...e, start: when(e.start), end: when(e.end) })));
  }
  if (a === "services" && b === "todo" && method === "POST") {
    const target = [].concat(d.entity_id ?? []);
    if (!onItsOwn && !(target.length && target.every((id) => home.tem(id)))) return null;
    const l = await Promise.all(target.map((id) => home.servico(c, id, d))), r = Object.fromEntries(target.map((id, i) => [id, l[i]]));
    return ok(q.has("return_response") ? { changed_states: [], service_response: r } : []);
  }
  const myOne = a === "services" && method === "POST" && notice(home, b, c, d, onItsOwn);
  if (myOne) return await myOne, ok([]);
  if (a === "services" && method === "POST" && isWeather(b, c, onItsOwn)) return ok({ changed_states: [], service_response: home.forecast([].concat(d.entity_id ?? []), d) });
  if (a === "states" && b && home.tem(b)) return method === "GET" ? ok(home.estado(b)) : bad(400, "Este nome é de uma lista ou de uma agenda.");
  if (a === "states" && method === "GET" && home.aparelho.estado(b)) return ok(home.aparelho.estado(b));
  const whose = a === "history" && b === "period" && String(q.get("filter_entity_id") || "");
  if (whose && home.aparelho.estado(whose)) return ok(home.aparelho.historico(whose, c, q.get("end_time")));
  if (!onItsOwn || (devices && isFromDevices(home, method, a, b, c, d))) return null;
  if (a === "" && method === "GET") return ok({ message: "API running." });
  if (a === "states") {
    if (method === "GET" && !b) return ok(home.doMerge({ type: "get_states" }, []));
    if (method === "POST") return home.publish(b, d) ? ok(home.estado(b), 201) : ok(home.estado(b));
    const e = method === "DELETE" ? home.esquecer(b) && { message: "Entity removed." } : home.estado(b);
    return e ? ok(e) : bad(404, "Entity not found.");
  }
  if (a === "config" && !b) return ok(home.config());
  if (a === "config" && b === "config_entries" && c === "flow" && method === "POST") return ok(home.flux(part, d));
  if (a === "services") return method === "GET" ? ok(withServices(home, [{ domain: "todo", services: SERVICE_LIST }, { domain: "persistent_notification", services: BELL }, { domain: "weather", services: TIME }])) : bad(400, ONLY_WITH_HA);
  if (a === "events" && b && method === "POST") return home.emitir(b, d), ok({ message: `Event ${b} fired.` });
  if (a === "history") return ok([]);
  return undefined;
}

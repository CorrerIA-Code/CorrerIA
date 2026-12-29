// Os pedidos dos apps que a casa do site responde: pelo WebSocket (LigacaoDaCasa) e por http (rest). Quem responde depende do modo:
//   "ha"         a base é o Home Assistant: daqui, só as listas e as agendas do site, juntas com as dele
//   "site"       a base é o site: tudo é respondido aqui, e o que só existe no Home Assistant vem vazio
//   "aparelhos"  a base é o site, e o Home Assistant fica ligado só para luz, tomada, porta, sensor e câmera
import { INVALIDO, NAO_ACHEI } from "./calendar.js";
import { SERVICOS, ePromessa, erro } from "./house.js";
import { comAparelhos } from "./household.js";

/** O que é da base: com ela no site, nada disto vem do Home Assistant, mesmo com os aparelhos ligados. */
const DA_BASE = new Set(["person", "zone", "device_tracker", "todo", "calendar", "weather", "notify", "persistent_notification", "ai_task", "conversation", "stt", "tts", "tag", "assist_satellite", "wake_word", "imap"]);
const dominio = (id) => String(id || "").split(".")[0];
/** As caixas de som são aparelhos: a Alexa é uma entidade notify, e as outras falam pela Texto para fala. */
const DAS_CAIXAS = new Set(["notify.send_message", "tts.speak"]);
export const deAparelho = (id) => !DA_BASE.has(dominio(id)) || dominio(id) === "notify";
const servicoDeAparelho = (dominio_, servico) => !DA_BASE.has(dominio_) || DAS_CAIXAS.has(`${dominio_}.${servico}`);
const DOS_APARELHOS = /^(get_states|tts\/engine\/list|subscribe_trigger|config\/(entity|device|area|floor|label)_registry\/|energy\/|recorder\/|history\/|homeassistant\/expose_entity\/)/;
const EVENTOS_DOS_APARELHOS = ["state_changed", "entity_registry_updated", "tag_scanned"]; // o tag_scanned: a Etiqueta de encostar do CronologIA
const SO_COM_HA = "Isto só existe com o Home Assistant.";

const DE_UMA = /^(todo\/item\/|calendar\/event\/)/;
const JUNTA = ["get_states", "get_services", "config/auth/list", "person/list", "config/entity_registry/list", "config/entity_registry/list_for_display", "config/entity_registry/get_entries", "config/device_registry/list"];

function falha(codigo, frase) {
  throw erro(codigo, frase);
}

const SINO = { create: {}, dismiss: {} };
const TEMPO = { get_forecasts: {} };
const eTempo = (dominio_, servico, sozinha) => sozinha && dominio_ === "weather" && servico === "get_forecasts";
/** O serviço notify ou o sino que é daqui: a promessa do envio, ou null quando é do Home Assistant. O sino só é daqui com a base no site. */
function aviso(casa, dominio_, servico, dados, sozinha) {
  if (dominio_ === "notify" && casa.avisos.tem(servico)) return casa.avisos.mandar(servico, dados);
  return dominio_ === "persistent_notification" && sozinha && casa.avisos.sino ? casa.avisos.sino(servico, dados) : null;
}

/** O que o Home Assistant responderia numa casa sem nada; o que não está aqui é um comando desconhecido. */
const VAZIO = {
  get_states: () => [], get_panels: () => ({}), "config/entity_registry/list": () => [], "config/entity_registry/list_for_display": () => ({ entity_categories: {}, entities: [] }),
  "config/entity_registry/get_entries": () => ({}), "config/device_registry/list": () => [], "config/area_registry/list": () => [], "config/auth/list": () => [], "person/list": () => ({ storage: [], config: [] }),
  "config_entries/get": () => [], get_services: () => ({ todo: SERVICOS, notify: {}, persistent_notification: SINO, weather: TEMPO }), get_config: (casa) => casa.config(),
};

/** Uma ligação (WebSocket) de um app com a casa do site. enviar(objeto). */
export class LigacaoDaCasa {
  constructor(casa, enviar) {
    this.casa = casa;
    this.enviar = enviar;
    this.assina = new Map(); // id do pedido → {evento} ou {de, comeco, fim}
    casa.ligacoes.add(this);
  }

  fechar() {
    this.casa.ligacoes.delete(this);
  }

  evento(tipo, event) {
    for (const [id, a] of this.assina) {
      if (a.evento !== undefined && (a.evento === null || a.evento === tipo)) this.enviar({ id, type: "event", event });
      if (a.gatilho && tipo === "state_changed" && a.gatilho.has(event.data.entity_id) && event.data.new_state) this.enviar({ id, type: "event", event: { variables: { trigger: { platform: "state", entity_id: event.data.entity_id, from_state: event.data.old_state, to_state: event.data.new_state, for: null } }, context: event.context } });
    }
  }

  /** O que mudou numa lista ou numa agenda vai inteiro a quem a acompanha. */
  conteudo(de) {
    for (const [id, a] of this.assina) if (a.de === de) this.enviar({ id, type: "event", event: this._conteudo(a) });
  }

  _conteudo(a) {
    return a.comeco === undefined ? { items: this.casa.dentro(a.de, "lista").ler() } : { events: this.casa.compromissos(a.de, a.comeco, a.fim) };
  }

  /** Responde ao pedido com o que `fazer` devolve (na hora ou, numa agenda de fora, quando o serviço responder), ou com a recusa dele. true: deu certo. */
  _fazer(d, fazer) {
    const certo = (r) => (this.enviar({ id: d.id, type: "result", success: true, result: r ?? null }), true);
    const recusado = (e) => {
      if (!e.codigo) throw e;
      this.enviar({ id: d.id, type: "result", success: false, error: { code: e.codigo, message: e.message } });
      return false;
    };
    let r;
    try {
      r = fazer();
    } catch (e) {
      return recusado(e);
    }
    return ePromessa(r) ? (r.then(certo, recusado), true) : certo(r);
  }

  /** Um pedido de um app. true: respondido aqui. false: vai ao Home Assistant. semHA: os aparelhos estão fora do ar. */
  pediu(d, semHA = false) {
    const modo = this.casa.modo(), sozinha = modo !== "ha", aparelhos = modo === "aparelhos" && !semHA, tipo = String(d.type || "");
    if (DE_UMA.test(tipo) && (sozinha || this.casa.tem(d.entity_id))) return this._deUma(d, tipo), true;
    if (tipo === "call_service") return this._servico(d, sozinha, aparelhos);
    if (tipo === "unsubscribe_events") {
      const a = this.assina.get(d.subscription);
      this.assina.delete(d.subscription);
      if (!(a && (a.de || (a.gatilho && !a.tambem))) && (!sozinha || (aparelhos && (!a || a.tambem)))) return false;
      this._fazer(d, () => (a ? null : falha(NAO_ACHEI, "Esta assinatura não existe.")));
      return true;
    }
    if (tipo === "subscribe_events") {
      const tambem = !sozinha || (aparelhos && EVENTOS_DOS_APARELHOS.includes(d.event_type));
      this.assina.set(d.id, { evento: d.event_type ?? null, tambem });
      return !tambem && (this._fazer(d, () => null), true);
    }
    if (tipo === "subscribe_trigger" && d.trigger && d.trigger.platform === "state") {
      // o app acompanha um sensor do aplicativo do Android: os daqui são avisados daqui, e os outros, pelo Home Assistant
      const ids = [].concat(d.trigger.entity_id ?? []), meus = ids.filter((id) => this.casa.aparelho.estado(id)), tambem = !!meus.length && meus.length < ids.length && (!sozinha || aparelhos);
      if (meus.length) this.assina.set(d.id, { gatilho: new Set(meus), tambem });
      if (meus.length && !tambem) return this._fazer(d, () => null), true;
    }
    if (!sozinha || (aparelhos && DOS_APARELHOS.test(tipo))) return false;
    if (tipo === "ping") this.enviar({ id: d.id, type: "pong" });
    else if (tipo === "fire_event") this._fazer(d, () => (this.casa.emitir(String(d.event_type), d.event_data || {}), { context: {} }));
    else this._fazer(d, () => this.casa.juntar(d, (Object.hasOwn(VAZIO, tipo) ? VAZIO[tipo] : () => falha("unknown_command", SO_COM_HA))(this.casa)));
    return true;
  }

  _deUma(d, tipo) {
    if (!tipo.endsWith("/subscribe")) return this._fazer(d, () => this.casa.deUma(d));
    const a = { de: d.entity_id, ...(tipo.startsWith("calendar") ? { comeco: d.start, fim: d.end } : {}) };
    let event;
    if (!this._fazer(d, () => void (event = this._conteudo(a)))) return false;
    this.assina.set(d.id, a);
    return this.enviar({ id: d.id, type: "event", event }); // depois do resultado, como no Home Assistant
  }

  _servico(d, sozinha, aparelhos) {
    const dados = d.service_data || {}, alvo = [].concat((d.target && d.target.entity_id) ?? dados.entity_id ?? []);
    if (d.domain === "todo" && alvo.length && (sozinha || alvo.every((id) => this.casa.tem(id)))) {
      this._fazer(d, () => {
        const l = alvo.map((id) => this.casa.servico(d.service, id, dados));
        const r = () => ({ context: {}, response: d.service === "get_items" ? Object.fromEntries(alvo.map((id, i) => [id, l[i]])) : null });
        return l.some(ePromessa) ? Promise.all(l).then(r) : r();
      });
      return true;
    }
    const meu = aviso(this.casa, d.domain, d.service, dados, sozinha);
    if (meu) return this._fazer(d, () => meu.then(() => ({ context: {}, response: null })));
    if (eTempo(d.domain, d.service, sozinha)) return this._fazer(d, () => ({ context: {}, response: this.casa.previsao(alvo, dados) })), true;
    if (!sozinha || (aparelhos && servicoDeAparelho(d.domain, d.service))) return false;
    this._fazer(d, () => falha("service_not_found", SO_COM_HA));
    return true;
  }
}

/** Do que vem do Home Assistant, só os aparelhos (com a base no site). */
function soAparelhos(d, r) {
  if (d.type === "get_states" || d.type === "config/entity_registry/list") return r.filter((x) => deAparelho(x.entity_id));
  if (d.type === "config/entity_registry/list_for_display") return { ...r, entities: (r.entities || []).filter((x) => deAparelho(x.ei)) };
  return r;
}
export const juntar = (casa, d, r) => casa.juntar(d, casa.modo() === "aparelhos" ? soAparelhos(d, r) : r);

/** O que foi ao Home Assistant: pediu() guarda o que um app perguntou, e veio() junta na resposta o que é daqui. */
export function acertador(casa) {
  const espera = new Map(), aparelhos = casa.modo() === "aparelhos"; // o id do pedido → o pedido
  return {
    espera,
    pediu(d) {
      if (aparelhos || JUNTA.includes(d.type)) espera.set(d.id, d);
    },
    /** O texto que vai ao app; "" quando não é para ele. */
    veio(texto) {
      const pessoas = texto.includes("person.") && texto.includes('"state_changed"') ? casa.rastreadores() : null;
      const evento = (aparelhos && texto.includes('"event_type"')) || (pessoas && pessoas.size);
      if (!evento && (!espera.size || !texto.includes('"result"'))) return texto;
      const v = JSON.parse(texto), l = [];
      for (const m of [].concat(v)) {
        if (m.type === "event" && aparelhos && m.event && m.event.data.entity_id && EVENTOS_DOS_APARELHOS.includes(m.event.event_type) && !deAparelho(m.event.data.entity_id)) continue;
        if (pessoas && m.type === "event" && m.event && m.event.event_type === "state_changed") m.event.data.new_state = comAparelhos(m.event.data.new_state, pessoas);
        if (m.type === "result" && espera.has(m.id)) {
          if (m.success && m.result) m.result = juntar(casa, espera.get(m.id), m.result);
          espera.delete(m.id);
        }
        l.push(m);
      }
      return l.length ? JSON.stringify(Array.isArray(v) ? l : l[0]) : "";
    },
  };
}

// ---- http
/** A lista dos serviços (/api/services) com os aparelhos que recebem os avisos do site. */
export function comServicos(casa, l) {
  const meus = casa.avisos.servicos();
  if (!Object.keys(meus).length) return l;
  const antes = l.find((x) => x.domain === "notify");
  return [...l.filter((x) => x !== antes), { domain: "notify", services: { ...(antes && antes.services), ...meus } }];
}

const STATUS = { [NAO_ACHEI]: 404, [INVALIDO]: 400, service_not_found: 400 }; // o resto é de uma agenda de fora: 503
const quando = (t) => (t.length === 10 ? { date: t } : { dateTime: t });

/** Um pedido http de um app (/api/…): {status, d} quando a resposta é daqui; null quando é do Home Assistant. */
export async function rest(casa, metodo, caminho, corpo, semHA = false) {
  const u = new URL(caminho, "http://casa"), partes = u.pathname.replace(/^\/api\/?/, "").split("/"), modo = casa.modo();
  try {
    const d = corpo && corpo.length ? JSON.parse(corpo.toString("utf8")) : {};
    const r = await daqui(casa, metodo, partes.map(decodeURIComponent), u.searchParams, d, modo !== "ha", modo === "aparelhos" && !semHA);
    return r === undefined ? { status: 404, d: { message: SO_COM_HA } } : r;
  } catch (e) {
    if (e instanceof SyntaxError || e instanceof URIError) return modo === "ha" ? null : { status: 400, d: { message: "O pedido não vale." } };
    if (!e.codigo) throw e;
    return { status: STATUS[e.codigo] || 503, d: { message: e.message } };
  }
}

/** Dos aparelhos, por http. Um modelo (template) que fala das pessoas ou dos lugares é da base. */
function ehDosAparelhos(casa, metodo, a, b, c, d) {
  if (a === "states") return metodo === "GET" && (!b || (deAparelho(b) && !casa.estado(b)));
  if (a === "services") return metodo === "POST" && servicoDeAparelho(b, c);
  if (a === "template") return !/\b(person|zone|device_tracker)\b/.test(String(d.template));
  return ["history", "camera_proxy", "conversation"].includes(a);
}

/** {status, d}; null: é do Home Assistant; undefined: não existe aqui. */
async function daqui(casa, metodo, [a, b = "", c = "", parte = ""], q, d, sozinha, aparelhos) {
  const ok = (r, status = 200) => ({ status, d: r }), ruim = (status, message) => ({ status, d: { message } });
  if (a === "calendars" && metodo === "GET" && (sozinha || casa.tem(b))) {
    if (!b) return ok(casa.todas.filter((x) => x.tipo === "agenda").map((x) => ({ entity_id: x.id, name: x.nome })));
    return ok(casa.compromissos(b, q.get("start"), q.get("end")).map(({ all_day, ...e }) => ({ ...e, start: quando(e.start), end: quando(e.end) })));
  }
  if (a === "services" && b === "todo" && metodo === "POST") {
    const alvo = [].concat(d.entity_id ?? []);
    if (!sozinha && !(alvo.length && alvo.every((id) => casa.tem(id)))) return null;
    const l = await Promise.all(alvo.map((id) => casa.servico(c, id, d))), r = Object.fromEntries(alvo.map((id, i) => [id, l[i]]));
    return ok(q.has("return_response") ? { changed_states: [], service_response: r } : []);
  }
  const meu = a === "services" && metodo === "POST" && aviso(casa, b, c, d, sozinha);
  if (meu) return await meu, ok([]);
  if (a === "services" && metodo === "POST" && eTempo(b, c, sozinha)) return ok({ changed_states: [], service_response: casa.previsao([].concat(d.entity_id ?? []), d) });
  if (a === "states" && b && casa.tem(b)) return metodo === "GET" ? ok(casa.estado(b)) : ruim(400, "Este nome é de uma lista ou de uma agenda.");
  if (a === "states" && metodo === "GET" && casa.aparelho.estado(b)) return ok(casa.aparelho.estado(b));
  const deQuem = a === "history" && b === "period" && String(q.get("filter_entity_id") || "");
  if (deQuem && casa.aparelho.estado(deQuem)) return ok(casa.aparelho.historico(deQuem, c, q.get("end_time")));
  if (!sozinha || (aparelhos && ehDosAparelhos(casa, metodo, a, b, c, d))) return null;
  if (a === "" && metodo === "GET") return ok({ message: "API running." });
  if (a === "states") {
    if (metodo === "GET" && !b) return ok(casa.juntar({ type: "get_states" }, []));
    if (metodo === "POST") return casa.publicar(b, d) ? ok(casa.estado(b), 201) : ok(casa.estado(b));
    const e = metodo === "DELETE" ? casa.esquecer(b) && { message: "Entity removed." } : casa.estado(b);
    return e ? ok(e) : ruim(404, "Entity not found.");
  }
  if (a === "config" && !b) return ok(casa.config());
  if (a === "config" && b === "config_entries" && c === "flow" && metodo === "POST") return ok(casa.fluxo(parte, d));
  if (a === "services") return metodo === "GET" ? ok(comServicos(casa, [{ domain: "todo", services: SERVICOS }, { domain: "persistent_notification", services: SINO }, { domain: "weather", services: TEMPO }])) : ruim(400, SO_COM_HA);
  if (a === "events" && b && metodo === "POST") return casa.emitir(b, d), ok({ message: `Event ${b} fired.` });
  if (a === "history") return ok([]);
  return undefined;
}

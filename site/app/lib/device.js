// O que o aplicativo do Android conta deste site (a pasta apk): a bateria, o próximo despertador, as medidas de saúde, o aviso do banco e os
// apps usados. Para os apps, são os mesmos sensores do aplicativo do Home Assistant (sensor.site_<id>_battery_level…), no aparelho que tem o
// rastreador device_tracker.site_<id>: nenhum app sabe a diferença. Quem escolhe o que contar é a pessoa, no próprio celular; cada pedido diz
// tudo o que está ligado, e o que saiu da lista some daqui na hora. A posição não fica neste arquivo: vai para o places.js (casa.lugar).
import crypto from "node:crypto";
import path from "node:path";
import { gravar, ler } from "./safe-write.js";
import { Recusa } from "./people.js";

const DIA = 24 * 60 * 60 * 1000;
const GUARDA = 90 * DIA; // como uma sessão
const HISTORICO = 10 * DIA; // os apps usados: o que o Home Assistant também guarda
const MAX_USOS = 600;
export const SHARE = "mobile_app.share"; // o Compartilhar do celular, como o Home Assistant o conta
const NADA = "unknown", SEM = "unavailable";
const MOEDA = { unit_of_measurement: "%", device_class: "battery", state_class: "measurement" };

const texto = (v, n) => String(v ?? "").replace(/[\0-\x08\x0b-\x1f\x7f]/g, " ").trim().slice(0, n);
const numero = (v, de, ate) => (typeof v === "number" && Number.isFinite(v) && v >= de && v <= ate ? v : null);
const lista = (v, n) => (Array.isArray(v) ? v : []).filter((x) => x && typeof x === "object").slice(-n);
const objeto = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : null);

/** O que se conta → os sensores: [o fim do nome, o fim do unique_id, o nome na tela, os atributos]. O unique_id é o do aplicativo do Home
 *  Assistant: é por ele que o CronologIA, o GerencIA e o InventarIA acham o sensor. */
export const CONTA = {
  posicao: [],
  bateria: [["battery_level", "battery_level", "bateria", MOEDA], ["battery_state", "battery_state", "carregador", {}]],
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
const CARGA = new Set(["charging", "discharging", "full", "not_charging"]);
const PACOTE = /^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$/;

/** Sem o aplicativo: nenhum aparelho conta nada. */
export const SEM_APARELHO = { rastreadores: () => new Map(), estado: () => null, estados: () => [], registro: () => [], dispositivos: () => [], historico: () => [], conferir() {}, idDe: () => "" };

export class Aparelhos {
  /** pessoas: Pessoas (de quem é cada sessão). casa: a Casa (os eventos, os avisos e o lugar). nomes(): login → o nome da pessoa. */
  constructor(pasta, { pessoas, casa, agora = () => Date.now() }) {
    Object.assign(this, { pessoas, casa, agora });
    this.arq = path.join(pasta, "aparelhos.json");
    // {id, marca, login, nome, sessao, em, conta: [], estados: {fim: {state, attributes, last_changed}}, usos: [[pacote, nome, ms]]}
    this.d = ler(this.arq, []);
    this.soAqui = new Map(); // "<id> last_notification" → o estado: o texto de um aviso não vai para o arquivo
    this.eram = new Map(this.vivos().map((a) => [a.id, a.conta])); // o que os apps já viram de cada um
  }

  _gravar() {
    gravar(this.arq, this.d);
  }

  /** Só vale o aparelho com a sessão aberta, como nos avisos. */
  vivos() {
    const s = new Map(this.pessoas.d.sessoes.map((x) => [x.id, x.login]));
    return this.d.filter((a) => a.conta.length && s.get(a.sessao) === a.login);
  }

  /** O id do aparelho que conta nesta sessão: ligar os avisos nele usa o mesmo. */
  idDe(sessao) {
    return (this.vivos().find((a) => a.sessao === sessao) || {}).id || "";
  }

  // ---- o que os apps veem
  rastreadores() {
    const m = new Map();
    for (const a of this.vivos()) m.set(a.login, [...(m.get(a.login) || []), `device_tracker.site_${a.id}`]);
    return m;
  }

  _fins(conta) {
    return conta.flatMap((c) => CONTA[c]);
  }

  _estado(a, [fim, , nome, fixos]) {
    const e = this.soAqui.get(`${a.id} ${fim}`) || a.estados[fim] || { state: NADA, attributes: {}, last_changed: new Date(a.em).toISOString() };
    return { entity_id: `sensor.site_${a.id}_${fim}`, state: e.state, attributes: { friendly_name: `${this._nome(a)}: ${nome}`, ...fixos, ...e.attributes }, last_changed: e.last_changed, last_updated: e.last_changed, context: { id: `${a.id}${fim}`, parent_id: null, user_id: null } };
  }

  _nome(a) {
    return `Celular de ${a.nome}`;
  }

  estados() {
    return this.vivos().flatMap((a) => this._fins(a.conta).map((s) => this._estado(a, s)));
  }

  estado(entidade) {
    return (String(entidade).startsWith("sensor.site_") && this.estados().find((e) => e.entity_id === entidade)) || null;
  }

  /** Os sensores e o rastreador, como o registro do Home Assistant os diz. */
  registro(tipo) {
    const l = this.vivos().flatMap((a) => [{ a, id: `device_tracker.site_${a.id}`, unico: "device_tracker", nome: this._nome(a) }, ...this._fins(a.conta).map(([fim, unico, nome]) => ({ a, id: `sensor.site_${a.id}_${fim}`, unico, nome: `${this._nome(a)}: ${nome}` }))]);
    if (tipo === "config/entity_registry/list_for_display") return l.map((x) => ({ ei: x.id, pl: "mobile_app", di: `site_${x.a.id}`, en: x.nome }));
    return l.map((x) => ({
      entity_id: x.id, id: `site_${x.a.id}_${x.unico}`, unique_id: `site_${x.a.id}_${x.unico}`, platform: "mobile_app", config_entry_id: `site_${x.a.id}`, device_id: `site_${x.a.id}`, area_id: null, name: null, original_name: x.nome,
      disabled_by: null, hidden_by: null, entity_category: null, has_entity_name: false, icon: null, labels: [], categories: {}, options: {}, translation_key: null,
    }));
  }

  /** Os aparelhos. O name vira o serviço de avisos (mobile_app_site_<id>), e o name_by_user é o que a pessoa lê. */
  dispositivos() {
    return this.vivos().map((a) => ({
      id: `site_${a.id}`, name: `Site ${a.id}`, name_by_user: this._nome(a), identifiers: [["mobile_app", `site_${a.id}`]], connections: [], config_entries: [`site_${a.id}`], manufacturer: null, model: null,
      sw_version: null, hw_version: null, serial_number: null, via_device_id: null, area_id: null, disabled_by: null, entry_type: null, labels: [], configuration_url: null,
    }));
  }

  /** O histórico de um sensor, como o /api/history/period o diz: [[estado…]]. Só o dos apps usados é guardado; dos outros vale o de agora. */
  historico(entidade, de, ate) {
    const agora = this.estado(entidade), a = agora && this.vivos().find((x) => entidade === `sensor.site_${x.id}_last_used_app`);
    if (!agora) return [];
    if (!a) return [[agora]];
    const comeco = Date.parse(de) || 0, fim = Date.parse(ate) || Infinity;
    const l = a.usos.filter(([, , em]) => em > comeco && em <= fim).map(([pacote, nome, em]) => ({ ...agora, state: pacote, attributes: { ...agora.attributes, Label: nome }, last_changed: new Date(em).toISOString(), last_updated: new Date(em).toISOString() }));
    return l.length ? [l] : [];
  }

  // ---- o que chega
  /** Um pedido do aplicativo: quem é e o que está ligado. Devolve {id, avisos: este aparelho recebe os avisos}. */
  contou({ id: sessao, login, nome }, d) {
    const marca = String(d.marca || "");
    if (!/^[\w-]{16,64}$/.test(marca)) throw new Recusa("Este aparelho não disse quem é.");
    const conta = Object.keys(CONTA).filter((c) => (Array.isArray(d.conta) ? d.conta : []).includes(c));
    const antes = this.d.find((a) => a.marca === marca && a.login === login), dosAvisos = this.casa.avisos.daSessao ? this.casa.avisos.daSessao(sessao) : null;
    const id = (dosAvisos || antes || { id: "" }).id || crypto.randomBytes(4).toString("hex");
    const a = antes && antes.id === id ? antes : { id, marca, login, conta: [], estados: {}, usos: [] };
    const era = this.eram.get(id) || [], posicao = conta.includes("posicao") ? this._posicao(d.posicao) : null;
    for (const [f] of this._fins(a.conta.filter((c) => !conta.includes(c)))) {
      delete a.estados[f];
      this.soAqui.delete(`${id} ${f}`);
    }
    Object.assign(a, { nome: texto(nome, 60) || a.nome || "alguém da casa", sessao, conta, em: this.agora() });
    if (!conta.includes("apps")) a.usos = [];
    // um celular é de uma pessoa só, e os que não voltam em 90 dias saem
    this.d = [...this.d.filter((x) => x !== a && x.marca !== marca && x.em > this.agora() - GUARDA), ...(conta.length ? [a] : [])];
    this.conferir();
    if (conta.length) {
      this.eram.set(id, conta);
      this._sumiu(id, era.filter((c) => !conta.includes(c)));
      for (const [f] of this._fins(conta.filter((c) => !era.includes(c)))) this.casa.emitir("entity_registry_updated", { action: "create", entity_id: `sensor.site_${id}_${f}` });
      if (!era.length) this.casa.mudouGente(); // o rastreador entrou na pessoa
    }
    this._bateria(a, objeto(d.bateria));
    this._despertador(a, objeto(d.despertador));
    this._saude(a, objeto(d.saude));
    this._compras(a, lista(d.avisos, 20));
    this._apps(a, lista(d.apps, 100));
    this._gravar();
    if (posicao && this.casa.lugar.vale()) this.casa.lugar.posicao({ id, login, ...posicao }); // com a base no Home Assistant, é ele que diz onde cada um está
    return { id, avisos: !!dosAvisos };
  }

  /** O que a pessoa compartilhou com o aplicativo: o CorrerIA recebe como o Compartilhar do aplicativo do Home Assistant. */
  mandou({ id: sessao, login }, d) {
    const v = { url: texto(d.url, 2000), text: texto(d.texto, 8000), subject: texto(d.titulo, 300) };
    if (!v.url && !v.text && !v.subject) throw new Recusa("Não veio nada para guardar.");
    this.casa.emitir(SHARE, Object.fromEntries(Object.entries(v).filter(([, x]) => x)), login);
    return { avisos: !!(this.casa.avisos.daSessao && this.casa.avisos.daSessao(sessao)) };
  }

  /** Quem saiu do site não conta mais nada: os sensores dele somem, e a posição é esquecida. */
  conferir() {
    const vivos = new Set(this.vivos().map((a) => a.id)), foram = [...this.eram].filter(([id]) => !vivos.has(id));
    for (const [id, conta] of foram) {
      this.eram.delete(id);
      for (const k of [...this.soAqui.keys()]) if (k.startsWith(`${id} `)) this.soAqui.delete(k);
      this._sumiu(id, conta);
    }
    if (foram.length) this.casa.mudouGente();
  }

  /** O que este aparelho não conta mais. */
  _sumiu(id, conta) {
    if (conta.includes("posicao")) this.casa.lugar.esquecer(id);
    for (const [f] of this._fins(conta)) {
      this.casa.emitir("entity_registry_updated", { action: "remove", entity_id: `sensor.site_${id}_${f}` });
      this.casa.emitir("state_changed", { entity_id: `sensor.site_${id}_${f}`, old_state: null, new_state: null });
    }
  }

  /** Um sensor mudou: o evento vai a quem acompanha. Igual ao que já estava, nada acontece. */
  _mudar(a, fim, state, attributes = {}, em = this.agora()) {
    const s = this._fins(a.conta).find((x) => x[0] === fim), antes = this._estado(a, s), onde = fim === "last_notification" ? null : a.estados;
    const guardado = (onde ? onde[fim] : this.soAqui.get(`${a.id} ${fim}`)) || { state: NADA, attributes: {} };
    if (guardado.state === state && JSON.stringify(guardado.attributes) === JSON.stringify(attributes)) return;
    const novo = { state, attributes, last_changed: new Date(em).toISOString() };
    if (onde) onde[fim] = novo;
    else this.soAqui.set(`${a.id} ${fim}`, novo);
    this.casa.emitir("state_changed", { entity_id: antes.entity_id, old_state: antes, new_state: this._estado(a, s) });
  }

  _posicao(p) {
    const v = objeto(p), lat = v && numero(v.lat, -90, 90), lon = v && numero(v.lon, -180, 180), em = v && numero(v.em, 1, this.agora() + 5 * 60000);
    return lat === null || lon === null || em === null || !(lat || lon) ? null : { lat, lon, precisao: numero(v.precisao, 0, 1e6) ?? 0, em };
  }

  _bateria(a, b) {
    const n = b && numero(b.nivel, 0, 100);
    if (!a.conta.includes("bateria") || n === null) return;
    this._mudar(a, "battery_level", String(Math.round(n)));
    this._mudar(a, "battery_state", CARGA.has(b.estado) ? b.estado : NADA);
  }

  /** Sem despertador nenhum, o estado é o do aplicativo do Home Assistant: unavailable. */
  _despertador(a, d) {
    if (!a.conta.includes("despertador") || !d) return;
    const em = numero(d.em, 1, this.agora() + 400 * DIA);
    this._mudar(a, "next_alarm", em === null ? SEM : new Date(em).toISOString(), em === null ? {} : { "Time in Milliseconds": em, Package: texto(d.app, 120) });
  }

  /** A última de cada medida, com o dia em que foi tirada (o CronologIA não repete a que já tem). */
  _saude(a, s) {
    if (!a.conta.includes("saude") || !s) return;
    const uma = (nome, fins, faixas) => {
      const m = objeto(s[nome]), em = m && numero(m.em, 1, this.agora() + 5 * 60000), ns = fins.map((_, i) => m && numero(i ? m.w : m.v, ...faixas[i]));
      if (em === null || ns.includes(null)) return; // a pressão só vale com as duas
      fins.forEach((fim, i) => this._mudar(a, fim, String(Math.round(ns[i] * 1000) / 1000), { date: new Date(em).toISOString() }));
    };
    uma("peso", ["weight"], [[0.05, 500]]);
    uma("pressao", ["systolic_blood_pressure", "diastolic_blood_pressure"], [[20, 300], [10, 200]]);
    uma("temperatura", ["body_temperature"], [[25, 45]]);
  }

  /** Cada aviso do banco é uma mudança do sensor: o GerencIA lê a compra dele. O aplicativo manda de novo o que não sabe se chegou, e a hora de
   *  cada um só cresce: o que já veio não vira outra compra. */
  _compras(a, avisos) {
    if (!a.conta.includes("compras")) return;
    for (const x of avisos) {
      const pacote = texto(x.pacote, 120), em = numero(x.em, 1, this.agora() + 5 * 60000), t = texto(x.texto, 600);
      if (!PACOTE.test(pacote) || em === null || em <= (a.visto || 0) || !(t || x.titulo)) continue;
      a.visto = em;
      this._mudar(a, "last_notification", t.slice(0, 255) || NADA, { "android.title": texto(x.titulo, 200), "android.text": t, package: pacote, post_time: em });
    }
  }

  _apps(a, usos) {
    if (!a.conta.includes("apps")) return;
    const ultimo = a.usos.length ? a.usos.at(-1)[2] : 0;
    const novos = usos.map((x) => [texto(x.pacote, 120), texto(x.nome, 80), numero(x.em, 1, this.agora() + 5 * 60000)]).filter(([p, , em]) => PACOTE.test(p) && em !== null && em > ultimo).sort((x, y) => x[2] - y[2]);
    if (!novos.length) return;
    a.usos = [...a.usos, ...novos].filter(([, , em]) => em > this.agora() - HISTORICO).slice(-MAX_USOS);
    const [pacote, nome, em] = novos.at(-1);
    this._mudar(a, "last_used_app", pacote, { Label: nome }, em);
  }
}

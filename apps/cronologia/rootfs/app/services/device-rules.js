// O aparelho que marca a rotina, ou que diz a hora de fazer. As contas puras, do servidor (integrations/devices.js) e da tela (device-ui.js): o
// que cada aparelho do Home Assistant sabe dizer, e em que ponto ele está. As palavras das marcas vêm da tabela shared/tables/appliance-states.json; o
// estado que a pessoa disse que é o fim vale mais que ela.
import bundled from "../tables/appliance-states.json" with { type: "json" };

const MIN = 60000;
export const ENABLE_W = 10; // a tomada que mede: daqui para cima, está trabalhando, se a rotina não diz outro número
export const MAX_W = 5000;
const wattsFrom = (v) => (Number.isFinite(v) && v > 0 && v <= MAX_W ? Math.round(v * 10) / 10 : 0);
export const IS_QUIET = 5 * MIN; // parou de gastar ou de tremer por este tempo: terminou (a lavadora para entre uma etapa e outra)
export const RAN = 3 * MIN; // menos que isto foi só um teste
export const VERB = { terminou: "termina", abriu: "abre", desligou: "desliga" };
export const MODES = ["marca", "lembra"];

const OPENS = new Set(["door", "window", "garage_door", "opening"]);
const SHAKE = new Set(["running", "moving", "vibration", "power", "sound"]);
const ENABLE = new Set(["switch", "light", "fan", "climate", "media_player", "humidifier"]);
const NOTHING = new Set(["", "unknown", "unavailable"]);
const MAX_ESTADOS = 200; // os que a pessoa marca como o fim

const ALL_LISTS = ["trabalhando", "terminou", "parado", "outros"];
const WORD = /^[a-z0-9_]{1,60}\*?$/; // «running_*»: tudo o que começa assim
/** Confere a tabela inteira; lança no primeiro erro. */
export function checkStates(data) {
  const sights = new Set();
  for (const name of ALL_LISTS) {
    const l = data && data[name];
    if (!Array.isArray(l) || l.length > 600 || (name !== "outros" && !l.length)) throw new Error(`estados dos aparelhos: ${name}`);
    for (const w of l) {
      if (typeof w !== "string" || !WORD.test(w) || sights.has(w)) throw new Error(`estados dos aparelhos: ${w}`);
      sights.add(w);
    }
  }
}
let words = null;
/** Passa a usar estas palavras. */
export function useStates(data) {
  words = Object.fromEntries(ALL_LISTS.map((name) => [name, { certas: new Set(data[name].filter((w) => !w.endsWith("*"))), comecos: data[name].filter((w) => w.endsWith("*")).map((w) => w.slice(0, -1)) }]));
}
useStates(bundled.data);
/** «trabalhando», «terminou», «parado», «outros» ou "", quando a tabela não conhece a palavra. */
export const queEstado = (s) => ALL_LISTS.find((name) => words[name].certas.has(s) || words[name].comecos.some((c) => s.startsWith(c))) || "";

const watts = (st) => Number(st.state) * ({ kW: 1000, mW: 0.001 }[(st.attributes || {}).unit_of_measurement] || 1);

/** O que esta entidade sabe dizer: "terminou", "abriu", "desligou" ou "". */
export function canTell(st) {
  const id = String((st && st.entity_id) || "");
  const dom = id.split(".")[0];
  const a = (st && st.attributes) || {};
  if (dom === "vacuum" || dom === "lawn_mower") return "terminou";
  if (dom === "sensor" && a.device_class === "power") return "terminou";
  if (dom === "sensor" && a.device_class === "enum" && Array.isArray(a.options)) return a.options.some((o) => queEstado(o) === "trabalhando") && a.options.some((o) => queEstado(o) === "terminou") ? "terminou" : "";
  if (dom === "binary_sensor") return OPENS.has(a.device_class) ? "abriu" : SHAKE.has(a.device_class) ? "terminou" : "";
  if (dom === "cover" || dom === "lock") return "abriu";
  return ENABLE.has(dom) ? "desligou" : "";
}

/** Um sensor que diz o estado com palavras, sem a tabela saber qual delas é o fim: a pessoa escolhe. */
export function dizComPalavras(st) {
  const a = (st && st.attributes) || {};
  const s = String((st && st.state) ?? "");
  if (!/^sensor\./.test((st && st.entity_id) || "") || a.unit_of_measurement || a.state_class || (a.device_class && a.device_class !== "enum")) return false;
  return a.device_class === "enum" || (s.length <= 60 && !/^[-+]?[\d.,:\s/TZ-]+$/.test(s));
}

/**
 * Em que ponto está: "vai" (trabalhando, fechado ou ligado), "fim" (já é o que se espera), "parou" (é o fim, se continuar assim) ou "". estados: os que
 * a pessoa disse que são o fim; com eles, o resto é trabalho, menos o que a tabela sabe que é parada ou espera. ligado: a partir de quantos watts ele trabalha.
 */
export function pointOf(st, does, states = [], onFrom = 0) {
  const s = String((st && st.state) ?? "");
  const dom = String((st && st.entity_id) || "").split(".")[0];
  if (NOTHING.has(s)) return "";
  if (does === "desligou") return s === "off" || (dom === "media_player" && s === "standby") ? "fim" : "vai";
  if (does === "abriu") return ["closed", "off", "locked"].includes(s) ? "vai" : ["open", "opening", "on", "unlocked"].includes(s) ? "fim" : "";
  if (dom === "vacuum" || dom === "lawn_mower") return s === "cleaning" || s === "mowing" ? "vai" : s === "docked" ? "fim" : s === "idle" ? "parou" : "";
  if (dom === "binary_sensor") return s === "on" ? "vai" : "parou";
  if ((st.attributes || {}).device_class === "power") return Number.isFinite(watts(st)) ? (watts(st) >= (onFrom || ENABLE_W) ? "vai" : "parou") : "";
  const eh = queEstado(s);
  if (states.length) return states.includes(s) ? "fim" : eh === "parado" || eh === "outros" ? "" : "vai";
  return { trabalhando: "vai", terminou: "fim", parado: "parou" }[eh] || "";
}

/** O que a pessoa escolheu, conferido: {id, faz, modo, aparelho, estados?, ligado?}; null sem um deles. estados: as palavras que querem dizer «terminou»; ligado:
    a partir de quantos watts a tomada diz que ele trabalha, quando não são os ENABLE_W. */
export function cleanChoice(v) {
  if (!v || typeof v !== "object" || !/^[a-z_]+\.[a-z0-9_]+$/.test(v.id || "") || !VERB[v.faz] || !MODES.includes(v.modo)) return null;
  const states = v.faz === "terminou" && Array.isArray(v.estados) ? [...new Set(v.estados.filter((s) => typeof s === "string" && s.length <= 80 && !NOTHING.has(s)))].slice(0, MAX_ESTADOS) : [];
  const onFrom = v.faz === "terminou" ? wattsFrom(v.ligado) : 0;
  return { id: v.id, faz: v.faz, modo: v.modo, aparelho: String(v.aparelho || "").replace(/\s+/g, " ").trim().slice(0, 80) || v.id, ...(states.length ? { estados: states } : {}), ...(onFrom && onFrom !== ENABLE_W ? { ligado: onFrom } : {}) };
}

/**
 * Os estados que este sensor já teve, para a pessoa tocar no que quer dizer «terminou»: [{estado, quer_dizer}], o de agora primeiro e os mais recentes
 * antes. historia: as linhas do history/history_during_period; quer_dizer: o que a tabela sabe dele, ou "".
 */
export function estadosQueTeve(st, story = []) {
  const before = (Array.isArray(story) ? story : []).map((h) => String((h && (h.s ?? h.state)) ?? "")).reverse();
  const options = ((st && st.attributes) || {}).options;
  const l = [String((st && st.state) ?? ""), ...before, ...(Array.isArray(options) ? options.map(String) : [])];
  return [...new Set(l)].filter((s) => !NOTHING.has(s) && s.length <= 80).slice(0, 200).map((state) => ({ estado: state, quer_dizer: queEstado(state) }));
}

/** «Quando Robô aspirador termina, marca Feito.» */
export const sentenceFrom = (v) => `Quando ${v.aparelho} ${VERB[v.faz]}, ${v.modo === "marca" ? "marca Feito" : "a rotina aparece"}.`;

/**
 * Os aparelhos da casa que sabem dizer algo: [{nome, onde, opcoes: [{id, faz, nome}]}]; nome da opção: só quando há duas iguais (a
 * tomada de três saídas); palavras: true, no sensor que diz o estado com palavras; watts: quanto a tomada que mede diz que ele gasta agora. comPalavras: em vez deles, só os que a tabela não reconhece. ents: config/entity_registry/list_for_display; devs e areas: os registros; states: get_states.
 */
export function homeDevices({ states = [], ents = null, devs = [], areas = [], comPalavras = false }) {
  const ofLog = new Map(((ents && ents.entities) || []).map((e) => [e.ei, e]));
  const byId = new Map(devs.map((d) => [d.id, d]));
  const room = new Map(areas.map((a) => [a.area_id, a.name]));
  const out = new Map();
  for (const st of states) {
    const reconhece = canTell(st);
    const does = !comPalavras ? reconhece : !reconhece && dizComPalavras(st) ? "terminou" : "";
    const e = ofLog.get(st.entity_id) || {};
    if (!does || e.hb || e.ec != null) continue;
    const d = byId.get(e.di);
    const name = String((st.attributes || {}).friendly_name || st.entity_id);
    const g = d ? d.id : st.entity_id;
    if (!out.has(g)) out.set(g, { nome: String((d && (d.name_by_user || d.name)) || name), onde: room.get(e.ai || (d && d.area_id)) || "", opcoes: [] });
    out.get(g).opcoes.push({ id: st.entity_id, faz: does, nome: name, ...(does === "terminou" && dizComPalavras(st) ? { palavras: true } : {}), ...((st.attributes || {}).device_class === "power" ? { watts: Number.isFinite(watts(st)) ? Math.round(watts(st) * 10) / 10 : null } : {}) });
  }
  for (const a of out.values()) {
    const equal = (o) => a.opcoes.filter((x) => x.faz === o.faz).length > 1;
    a.opcoes = a.opcoes.map((o) => ({ ...o, nome: equal(o) ? o.nome.replace(`${a.nome} `, "") : "" })).sort((x, y) => Object.keys(VERB).indexOf(x.faz) - Object.keys(VERB).indexOf(y.faz) || x.nome.localeCompare(y.nome, "pt-BR", { numeric: true }));
  }
  const ends = (a) => (a.opcoes[0].faz === "terminou" ? 0 : 1);
  return [...out.values()].sort((a, b) => ends(a) - ends(b) || a.nome.localeCompare(b.nome, "pt-BR", { numeric: true }) || a.onde.localeCompare(b.onde, "pt-BR"));
}

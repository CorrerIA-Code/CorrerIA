// O aparelho que marca a rotina, ou que diz a hora de fazer. As contas puras, do servidor (integrations/devices.js) e da tela (device-ui.js): o
// que cada aparelho do Home Assistant sabe dizer, e em que ponto ele está. As palavras das marcas vêm da tabela shared/tables/appliance-states.json; o
// estado que a pessoa disse que é o fim vale mais que ela.
import bundled from "../tables/appliance-states.json" with { type: "json" };

const MIN = 60000;
export const LIGA_W = 10; // a tomada que mede: daqui para cima, está trabalhando
export const QUIETO = 5 * MIN; // parou de gastar ou de tremer por este tempo: terminou (a lavadora para entre uma etapa e outra)
export const RODOU = 3 * MIN; // menos que isto foi só um teste
export const VERBO = { terminou: "termina", abriu: "abre", desligou: "desliga" };
export const MODOS = ["marca", "lembra"];

const ABRE = new Set(["door", "window", "garage_door", "opening"]);
const TREME = new Set(["running", "moving", "vibration", "power", "sound"]);
const LIGA = new Set(["switch", "light", "fan", "climate", "media_player", "humidifier"]);
const NADA = new Set(["", "unknown", "unavailable"]);
const MAX_ESTADOS = 5; // os que a pessoa marca como o fim

const LISTAS = ["trabalhando", "terminou", "parado", "outros"];
const PALAVRA = /^[a-z0-9_]{1,60}\*?$/; // «running_*»: tudo o que começa assim
/** Confere a tabela inteira; lança no primeiro erro. */
export function checkStates(data) {
  const vistas = new Set();
  for (const nome of LISTAS) {
    const l = data && data[nome];
    if (!Array.isArray(l) || l.length > 600 || (nome !== "outros" && !l.length)) throw new Error(`estados dos aparelhos: ${nome}`);
    for (const w of l) {
      if (typeof w !== "string" || !PALAVRA.test(w) || vistas.has(w)) throw new Error(`estados dos aparelhos: ${w}`);
      vistas.add(w);
    }
  }
}
let palavras = null;
/** Passa a usar estas palavras. */
export function useStates(data) {
  palavras = Object.fromEntries(LISTAS.map((nome) => [nome, { certas: new Set(data[nome].filter((w) => !w.endsWith("*"))), comecos: data[nome].filter((w) => w.endsWith("*")).map((w) => w.slice(0, -1)) }]));
}
useStates(bundled.data);
/** «trabalhando», «terminou», «parado», «outros» ou "", quando a tabela não conhece a palavra. */
export const queEstado = (s) => LISTAS.find((nome) => palavras[nome].certas.has(s) || palavras[nome].comecos.some((c) => s.startsWith(c))) || "";

const watts = (st) => Number(st.state) * ({ kW: 1000, mW: 0.001 }[(st.attributes || {}).unit_of_measurement] || 1);

/** O que esta entidade sabe dizer: "terminou", "abriu", "desligou" ou "". */
export function sabeDizer(st) {
  const id = String((st && st.entity_id) || "");
  const dom = id.split(".")[0];
  const a = (st && st.attributes) || {};
  if (dom === "vacuum" || dom === "lawn_mower") return "terminou";
  if (dom === "sensor" && a.device_class === "power") return "terminou";
  if (dom === "sensor" && a.device_class === "enum" && Array.isArray(a.options)) return a.options.some((o) => queEstado(o) === "trabalhando") && a.options.some((o) => queEstado(o) === "terminou") ? "terminou" : "";
  if (dom === "binary_sensor") return ABRE.has(a.device_class) ? "abriu" : TREME.has(a.device_class) ? "terminou" : "";
  if (dom === "cover" || dom === "lock") return "abriu";
  return LIGA.has(dom) ? "desligou" : "";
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
 * a pessoa disse que são o fim; com eles, o resto é trabalho, menos o que a tabela sabe que é parada ou espera.
 */
export function pontoDe(st, faz, estados = []) {
  const s = String((st && st.state) ?? "");
  const dom = String((st && st.entity_id) || "").split(".")[0];
  if (NADA.has(s)) return "";
  if (faz === "desligou") return s === "off" || (dom === "media_player" && s === "standby") ? "fim" : "vai";
  if (faz === "abriu") return ["closed", "off", "locked"].includes(s) ? "vai" : ["open", "opening", "on", "unlocked"].includes(s) ? "fim" : "";
  if (dom === "vacuum" || dom === "lawn_mower") return s === "cleaning" || s === "mowing" ? "vai" : s === "docked" ? "fim" : s === "idle" ? "parou" : "";
  if (dom === "binary_sensor") return s === "on" ? "vai" : "parou";
  if ((st.attributes || {}).device_class === "power") return Number.isFinite(watts(st)) ? (watts(st) >= LIGA_W ? "vai" : "parou") : "";
  const eh = queEstado(s);
  if (estados.length) return estados.includes(s) ? "fim" : eh === "parado" || eh === "outros" ? "" : "vai";
  return { trabalhando: "vai", terminou: "fim", parado: "parou" }[eh] || "";
}

/** O que a pessoa escolheu, conferido: {id, faz, modo, aparelho, estados?}; null sem um deles. estados: as palavras que querem dizer «terminou». */
export function limpaEscolha(v) {
  if (!v || typeof v !== "object" || !/^[a-z_]+\.[a-z0-9_]+$/.test(v.id || "") || !VERBO[v.faz] || !MODOS.includes(v.modo)) return null;
  const estados = v.faz === "terminou" && Array.isArray(v.estados) ? [...new Set(v.estados.filter((s) => typeof s === "string" && s.length <= 80 && !NADA.has(s)))].slice(0, MAX_ESTADOS) : [];
  return { id: v.id, faz: v.faz, modo: v.modo, aparelho: String(v.aparelho || "").replace(/\s+/g, " ").trim().slice(0, 80) || v.id, ...(estados.length ? { estados } : {}) };
}

/**
 * Os estados que este sensor já teve, para a pessoa tocar no que quer dizer «terminou»: [{estado, quer_dizer}], o de agora primeiro e os mais recentes
 * antes. historia: as linhas do history/history_during_period; quer_dizer: o que a tabela sabe dele, ou "".
 */
export function estadosQueTeve(st, historia = []) {
  const antes = (Array.isArray(historia) ? historia : []).map((h) => String((h && (h.s ?? h.state)) ?? "")).reverse();
  const opcoes = ((st && st.attributes) || {}).options;
  const l = [String((st && st.state) ?? ""), ...antes, ...(Array.isArray(opcoes) ? opcoes.map(String) : [])];
  return [...new Set(l)].filter((s) => !NADA.has(s) && s.length <= 80).slice(0, 40).map((estado) => ({ estado, quer_dizer: queEstado(estado) }));
}

/** «Quando Robô aspirador termina, marca Feito.» */
export const fraseDo = (v) => `Quando ${v.aparelho} ${VERBO[v.faz]}, ${v.modo === "marca" ? "marca Feito" : "a rotina aparece"}.`;

/**
 * Os aparelhos da casa que sabem dizer algo: [{nome, onde, opcoes: [{id, faz, nome}]}]; nome da opção: só quando há duas iguais (a
 * tomada de três saídas); palavras: true, no sensor que diz o estado com palavras. comPalavras: em vez deles, só os que a tabela não reconhece. ents: config/entity_registry/list_for_display; devs e areas: os registros; states: get_states.
 */
export function aparelhosDaCasa({ states = [], ents = null, devs = [], areas = [], comPalavras = false }) {
  const doRegistro = new Map(((ents && ents.entities) || []).map((e) => [e.ei, e]));
  const porId = new Map(devs.map((d) => [d.id, d]));
  const comodo = new Map(areas.map((a) => [a.area_id, a.name]));
  const out = new Map();
  for (const st of states) {
    const reconhece = sabeDizer(st);
    const faz = !comPalavras ? reconhece : !reconhece && dizComPalavras(st) ? "terminou" : "";
    const e = doRegistro.get(st.entity_id) || {};
    if (!faz || e.hb || e.ec != null) continue;
    const d = porId.get(e.di);
    const nome = String((st.attributes || {}).friendly_name || st.entity_id);
    const g = d ? d.id : st.entity_id;
    if (!out.has(g)) out.set(g, { nome: String((d && (d.name_by_user || d.name)) || nome), onde: comodo.get(e.ai || (d && d.area_id)) || "", opcoes: [] });
    out.get(g).opcoes.push({ id: st.entity_id, faz, nome, ...(faz === "terminou" && dizComPalavras(st) ? { palavras: true } : {}) });
  }
  for (const a of out.values()) {
    const iguais = (o) => a.opcoes.filter((x) => x.faz === o.faz).length > 1;
    a.opcoes = a.opcoes.map((o) => ({ ...o, nome: iguais(o) ? o.nome.replace(`${a.nome} `, "") : "" })).sort((x, y) => Object.keys(VERBO).indexOf(x.faz) - Object.keys(VERBO).indexOf(y.faz) || x.nome.localeCompare(y.nome, "pt-BR", { numeric: true }));
  }
  const termina = (a) => (a.opcoes[0].faz === "terminou" ? 0 : 1);
  return [...out.values()].sort((a, b) => termina(a) - termina(b) || a.nome.localeCompare(b.nome, "pt-BR", { numeric: true }) || a.onde.localeCompare(b.onde, "pt-BR"));
}

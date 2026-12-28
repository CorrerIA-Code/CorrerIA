// O aparelho que marca a rotina, ou que diz a hora de fazer. As contas puras, do servidor (integrations/aparelhos.js) e da tela (aparelho-ui.js): o
// que cada aparelho do Home Assistant sabe dizer, e em que ponto ele está.
const MIN = 60000;
export const LIGA_W = 10; // a tomada que mede: daqui para cima, está trabalhando
export const QUIETO = 5 * MIN; // parou de gastar ou de tremer por este tempo: terminou (a lavadora para entre uma etapa e outra)
export const RODOU = 3 * MIN; // menos que isto foi só um teste
export const VERBO = { terminou: "termina", abriu: "abre", desligou: "desliga" };
export const MODOS = ["marca", "lembra"];

const ABRE = new Set(["door", "window", "garage_door", "opening"]);
const TREME = new Set(["running", "moving", "vibration", "power", "sound"]);
const LIGA = new Set(["switch", "light", "fan", "climate", "media_player", "humidifier"]);
// as etapas que as integrações das marcas dizem (Home Connect, SmartThings, LG ThinQ, Miele…)
const RODANDO = /^(run|running|in_use|washing|wash|rinsing|rinse|spinning|spin|drying|cooking|cleaning|heating|running_.+)$/;
const ACABOU = /^(finish|finished|end|ended|complete|completed|cycle_complete|program_ended|done|stop|stopped)$/;
const NADA = new Set(["", "unknown", "unavailable"]);

const watts = (st) => Number(st.state) * ({ kW: 1000, mW: 0.001 }[(st.attributes || {}).unit_of_measurement] || 1);

/** O que esta entidade sabe dizer: "terminou", "abriu", "desligou" ou "". */
export function sabeDizer(st) {
  const id = String((st && st.entity_id) || "");
  const dom = id.split(".")[0];
  const a = (st && st.attributes) || {};
  if (dom === "vacuum" || dom === "lawn_mower") return "terminou";
  if (dom === "sensor" && a.device_class === "power") return "terminou";
  if (dom === "sensor" && a.device_class === "enum" && Array.isArray(a.options)) return a.options.some((o) => RODANDO.test(o)) && a.options.some((o) => ACABOU.test(o)) ? "terminou" : "";
  if (dom === "binary_sensor") return ABRE.has(a.device_class) ? "abriu" : TREME.has(a.device_class) ? "terminou" : "";
  if (dom === "cover" || dom === "lock") return "abriu";
  return LIGA.has(dom) ? "desligou" : "";
}

/** Em que ponto está: "vai" (trabalhando, fechado ou ligado), "fim" (já é o que se espera), "parou" (é o fim, se continuar assim) ou "". */
export function pontoDe(st, faz) {
  const s = String((st && st.state) ?? "");
  const dom = String((st && st.entity_id) || "").split(".")[0];
  if (NADA.has(s)) return "";
  if (faz === "desligou") return s === "off" || (dom === "media_player" && s === "standby") ? "fim" : "vai";
  if (faz === "abriu") return ["closed", "off", "locked"].includes(s) ? "vai" : ["open", "opening", "on", "unlocked"].includes(s) ? "fim" : "";
  if (dom === "vacuum" || dom === "lawn_mower") return s === "cleaning" || s === "mowing" ? "vai" : s === "docked" ? "fim" : s === "idle" ? "parou" : "";
  if (dom === "binary_sensor") return s === "on" ? "vai" : "parou";
  if ((st.attributes || {}).device_class === "power") return Number.isFinite(watts(st)) ? (watts(st) >= LIGA_W ? "vai" : "parou") : "";
  return RODANDO.test(s) ? "vai" : ACABOU.test(s) ? "fim" : /^(off|power_off|idle|ready|standby|inactive|none)$/.test(s) ? "parou" : "";
}

/** O que a pessoa escolheu, conferido: {id, faz, modo, aparelho}; null sem um deles. */
export function limpaEscolha(v) {
  if (!v || typeof v !== "object" || !/^[a-z_]+\.[a-z0-9_]+$/.test(v.id || "") || !VERBO[v.faz] || !MODOS.includes(v.modo)) return null;
  return { id: v.id, faz: v.faz, modo: v.modo, aparelho: String(v.aparelho || "").replace(/\s+/g, " ").trim().slice(0, 80) || v.id };
}

/** «Quando Robô aspirador termina, marca Feito.» */
export const fraseDo = (v) => `Quando ${v.aparelho} ${VERBO[v.faz]}, ${v.modo === "marca" ? "marca Feito" : "a rotina aparece"}.`;

/**
 * Os aparelhos da casa que sabem dizer algo: [{nome, onde, opcoes: [{id, faz, nome}]}]; nome da opção: só quando há duas iguais (a
 * tomada de três saídas). ents: config/entity_registry/list_for_display; devs e areas: os registros; states: get_states.
 */
export function aparelhosDaCasa({ states = [], ents = null, devs = [], areas = [] }) {
  const doRegistro = new Map(((ents && ents.entities) || []).map((e) => [e.ei, e]));
  const porId = new Map(devs.map((d) => [d.id, d]));
  const comodo = new Map(areas.map((a) => [a.area_id, a.name]));
  const out = new Map();
  for (const st of states) {
    const faz = sabeDizer(st);
    const e = doRegistro.get(st.entity_id) || {};
    if (!faz || e.hb || e.ec != null) continue;
    const d = porId.get(e.di);
    const nome = String((st.attributes || {}).friendly_name || st.entity_id);
    const g = d ? d.id : st.entity_id;
    if (!out.has(g)) out.set(g, { nome: String((d && (d.name_by_user || d.name)) || nome), onde: comodo.get(e.ai || (d && d.area_id)) || "", opcoes: [] });
    out.get(g).opcoes.push({ id: st.entity_id, faz, nome });
  }
  for (const a of out.values()) {
    const iguais = (o) => a.opcoes.filter((x) => x.faz === o.faz).length > 1;
    a.opcoes = a.opcoes.map((o) => ({ id: o.id, faz: o.faz, nome: iguais(o) ? o.nome.replace(`${a.nome} `, "") : "" })).sort((x, y) => Object.keys(VERBO).indexOf(x.faz) - Object.keys(VERBO).indexOf(y.faz) || x.nome.localeCompare(y.nome, "pt-BR", { numeric: true }));
  }
  const termina = (a) => (a.opcoes[0].faz === "terminou" ? 0 : 1);
  return [...out.values()].sort((a, b) => termina(a) - termina(b) || a.nome.localeCompare(b.nome, "pt-BR", { numeric: true }) || a.onde.localeCompare(b.onde, "pt-BR"));
}

// Peso, pressão e temperatura de cada pessoa e pet. Puro: a tela, o servidor e a folha do médico usam as mesmas contas. O app guarda e mostra o
// número; nunca diz se está bom ou ruim.
import { foldText } from "./kinds.js";

const DIA = 86400000;
const MAX = 3000; // por pessoa
/** v (e w, a mínima da pressão): o menor e o maior que valem; casas: quantas depois da vírgula. */
export const TIPOS = {
  peso: { nome: "Peso", icone: "weight", un: "kg", de: 0.05, ate: 500, casas: 3 },
  pressao: { nome: "Pressão", icone: "activity", un: "mmHg", de: 40, ate: 300, casas: 0 },
  temperatura: { nome: "Temperatura", icone: "thermometer", un: "°C", de: 25, ate: 45, casas: 1 },
};
export const QUAIS = Object.keys(TIPOS);

const pad = (n) => String(n).padStart(2, "0");
const arr = (n, casas) => Math.round(n * 10 ** casas) / 10 ** casas;
const noMinuto = (ms) => new Date(Math.floor(ms / 60000) * 60000).toISOString();
/** 62.4 → «62,4»; sem zeros à toa. */
export const numero = (n) => String(n).replace(".", ",");
/** «62,4 kg», «120/80», «37,8 °C»; o espaço não quebra a linha. */
export const texto = (m) => (m.t === "pressao" ? `${m.v}/${m.w}` : `${numero(m.v)}\u00a0${TIPOS[m.t].un}`);

/** O que a pessoa escreveu: «62,4» → 62.4; o que não é número, NaN. */
export const lerNumero = (s) => {
  const t = String(s ?? "").trim().replace(",", ".");
  return /^\d+(\.\d+)?$/.test(t) ? Number(t) : NaN;
};

/** {t, v, w} conferido e arredondado, ou {erro}. A pressão dita «12 por 8» vira 120/80. */
export function confere({ t, v, w }) {
  const k = TIPOS[t];
  if (!k) return { erro: "Escolha peso, pressão ou temperatura." };
  if (t !== "pressao") {
    const n = arr(Number(v), k.casas);
    return n >= k.de && n <= k.ate ? { t, v: n } : { erro: `${k.nome}: de ${numero(k.de)} a ${k.ate} ${k.un}.` };
  }
  const cm = Number(v) > 0 && Number(v) <= 30 && Number(w) > 0 && Number(w) <= 20 ? 10 : 1;
  const [a, b] = [Math.round(Number(v) * cm), Math.round(Number(w) * cm)];
  return a >= k.de && a <= k.ate && b >= 20 && b < a ? { t, v: a, w: b } : { erro: "Pressão: a máxima e a mínima, como 120 e 80." };
}

/** O arquivo conferido: {nome: [{id, t, v, w, em, de}]}, da mais antiga para a mais nova; de "cel": veio do celular. */
export function limpaMedidas(raw) {
  const out = {};
  for (const [nome, l] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(0, 60)) {
    const n = nome.trim().slice(0, 40);
    const ids = new Set();
    const boas = (Array.isArray(l) ? l : []).flatMap((m) => {
      const em = Date.parse(m && m.em);
      const c = m && Number.isFinite(em) && /^[a-z0-9]{1,16}$/.test(m.id || "") && !ids.has(m.id) ? confere(m) : { erro: "x" };
      if (c.erro) return [];
      ids.add(m.id);
      return [{ id: m.id, ...c, em: new Date(em).toISOString(), ...(m.de === "cel" ? { de: "cel" } : {}) }];
    });
    if (n && boas.length) out[n] = boas.sort(porDia).slice(-MAX);
  }
  return out;
}
const porDia = (a, b) => a.em.localeCompare(b.em);

/** A última medida que cada celular mandou: {"aparelho|tipo": o dia ou os números}. */
export const limpaMarcas = (raw) => Object.fromEntries(Object.entries(raw && typeof raw === "object" ? raw : {}).filter(([k, v]) => k.length <= 120 && typeof v === "string" && v.length <= 40).slice(-200));

/** As opções: {on, celular}, ou null com tudo desligado. */
export const limpaOpcoes = (v) => (v && typeof v === "object" && (v.on === true || v.celular === true) ? { on: v.on === true, celular: v.celular === true } : null);

/** Junta uma medida à lista de alguém: {lista, medida}; a mesma no mesmo minuto não entra duas vezes. */
export function junta(lista, { t, v, w, em, de }, id) {
  const c = confere({ t, v, w });
  if (c.erro) throw new Error(c.erro);
  const quando = noMinuto(em);
  const igual = lista.find((m) => m.t === t && m.em === quando && m.v === c.v && m.w === c.w);
  if (igual) return { lista, medida: igual, igual: true };
  const medida = { id, ...c, em: quando, ...(de === "cel" ? { de } : {}) };
  return { lista: [...lista, medida].sort(porDia).slice(-MAX), medida };
}

/** A última de cada tipo: [{t, v, w, em}], da mais nova para a mais antiga. */
export const ultimas = (lista) => QUAIS.flatMap((t) => lista.filter((m) => m.t === t).slice(-1)).sort((a, b) => porDia(b, a));

/** As de um tipo nos últimos dias (0: todas). */
export const doPeriodo = (lista, t, dias, agora = Date.now()) => lista.filter((m) => m.t === t && (!dias || Date.parse(m.em) > agora - dias * DIA));

/** «hoje às 14:20», «ontem às 08:00», «20/12», «20/12/2025»; com hora, sempre com ela. */
export function quando(em, agora = Date.now(), hora = false) {
  const d = new Date(em);
  const h = new Date(agora);
  const dias = Math.round((new Date(h.getFullYear(), h.getMonth(), h.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / DIA);
  const hm = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  if (dias === 0 || dias === 1) return `${dias ? "ontem" : "hoje"} às ${hm}`;
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}${d.getFullYear() === h.getFullYear() ? "" : `/${d.getFullYear()}`}${hora ? ` às ${hm}` : ""}`;
}

/** Um passo redondo para a escala: 0,1, 0,2, 0,5, 1, 2, 5, 10… */
function passo(vao) {
  const p = 10 ** Math.floor(Math.log10(vao));
  return [1, 2, 5, 10].map((x) => x * p).find((x) => x >= vao * 0.999);
}

/**
 * O desenho do gráfico: {linhas: [[{x, y}]], marcas: [{x, nome, dia}], escala: [{y, n}], de, ate}; x e y de 0 a 1, com o y para baixo. A
 * pressão tem duas linhas, a máxima e a mínima. remedios: [{nome, desde: "AAAA-MM-DD"}]; só os que começaram dentro do período.
 * null com menos de duas medidas.
 */
export function grafico(lista, remedios = []) {
  if (lista.length < 2) return null;
  const x0 = Date.parse(lista[0].em);
  const x1 = Date.parse(lista[lista.length - 1].em);
  const todos = lista.flatMap((m) => (m.w ? [m.v, m.w] : [m.v]));
  const [min, max] = [Math.min(...todos), Math.max(...todos)];
  const p = passo(Math.max(max - min, lista[0].t === "pressao" ? 20 : lista[0].t === "temperatura" ? 1 : max / 50) / 3);
  const [a, b] = [Math.floor(min / p + 1e-9) * p, Math.ceil(max / p - 1e-9) * p];
  const topo = b > a ? b : a + p;
  const x = (ms) => (x1 > x0 ? (ms - x0) / (x1 - x0) : 0.5);
  const y = (n) => 1 - (n - a) / (topo - a);
  const escala = [];
  for (let i = 0; a + i * p <= topo + p / 100; i++) escala.push({ y: y(a + i * p), n: numero(arr(a + i * p, 3)) });
  const linha = (k) => lista.map((m) => ({ x: x(Date.parse(m.em)), y: y(m[k]) }));
  const marcas = remedios
    .map((r) => ({ nome: r.nome, dia: r.desde, ms: Date.parse(`${r.desde}T12:00:00`) }))
    .filter((r) => r.ms >= x0 - DIA && r.ms <= x1 + DIA)
    .sort((m, n) => m.ms - n.ms || m.nome.localeCompare(n.nome, "pt-BR"))
    .map(({ nome, dia, ms }) => ({ nome, dia, x: Math.min(1, Math.max(0, x(ms))) }));
  return { linhas: lista[0].t === "pressao" ? [linha("v"), linha("w")] : [linha("v")], marcas, escala, de: lista[0].em, ate: lista[lista.length - 1].em };
}

// ---------------------------------------------------------------- o celular (o app Home Assistant: Conexão Saúde e Saúde do iPhone)

// o fim do unique_id do sensor do app Home Assistant: o do Android (health_connect_…) e o do iPhone (health_…)
const SENSORES = {
  health_connect_weight: ["peso", "v"],
  health_body_mass: ["peso", "v"],
  health_connect_systolic_blood_pressure: ["pressao", "v"],
  health_blood_pressure_systolic: ["pressao", "v"],
  health_connect_diastolic_blood_pressure: ["pressao", "w"],
  health_blood_pressure_diastolic: ["pressao", "w"],
  health_connect_body_temperature: ["temperatura", "v"],
  health_body_temperature: ["temperatura", "v"],
};
const UNIDADES = {
  peso: { kg: (n) => n, g: (n) => n / 1000, lb: (n) => n * 0.45359237, oz: (n) => n * 0.028349523125, st: (n) => n * 6.35029318 },
  pressao: { mmHg: (n) => n, kPa: (n) => n * 7.50062, cbar: (n) => n * 7.50062, bar: (n) => n * 750.062, psi: (n) => n * 51.7149 },
  temperatura: { "°C": (n) => n, "°F": (n) => ((n - 32) * 5) / 9, K: (n) => n - 273.15 },
};

/**
 * Os sensores de medida de cada aparelho: Map entity_id → {aparelho, t, parte}. ents: config/entity_registry/list, o único que diz o
 * unique_id (o nome do sensor vem no idioma do celular).
 */
export function sensoresDoCelular(ents) {
  const out = new Map();
  for (const e of Array.isArray(ents) ? ents : []) {
    if (!e || e.platform !== "mobile_app" || !e.device_id || e.disabled_by || !/^sensor\./.test(e.entity_id || "")) continue;
    const fim = /_(health_[a-z_]+)$/.exec(e.unique_id || "");
    const s = fim && SENSORES[fim[1]];
    if (s) out.set(e.entity_id, { aparelho: e.device_id, t: s[0], parte: s[1] });
  }
  return out;
}

/** O número de um estado, na unidade do app, e quando foi medido (o Android diz; o iPhone não): {n, em} ou null. */
export function lerEstado(t, st) {
  const n = st && !["", "unknown", "unavailable"].includes(String(st.state ?? "")) ? Number(st.state) : NaN;
  const a = (st && st.attributes) || {};
  const conta = UNIDADES[t][a.unit_of_measurement || TIPOS[t].un];
  if (!Number.isFinite(n) || !conta) return null;
  const em = Date.parse(a.date);
  return { n: conta(n), em: Number.isFinite(em) ? em : null };
}

/** O nome como está guardado, sem ligar para maiúscula e acento. */
export const chaveDe = (medidas, nome) => Object.keys(medidas).find((n) => foldText(n) === foldText(nome)) || String(nome).trim().slice(0, 40);

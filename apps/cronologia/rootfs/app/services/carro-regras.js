// O carro pelos quilômetros: a manutenção vence pelo tempo ou pelos quilômetros, o que vier primeiro. As contas do servidor (services/carros.js), da
// tela (carro-ui.js) e das ferramentas: quanto o carro anda por mês, quantos quilômetros ele tem hoje e em que dia chega ao limite. Os carros ficam
// em store.data.carros: {id, nome, sensor, por_mes, leituras: [{em: "AAAA-MM-DD", km, de}]}.
import { addEvery, foldText, milhar, ymdOf } from "./kinds.js";

export const MAX_CARROS = 8;
export const VOLTA_DIAS = 30; // o carro que saiu da lista ainda volta, com as leituras
const MAX_SAIDOS = 20;
export const MAX_LEITURAS = 400;
export const KM_MAX = 2000000;
export const KM_CADA = [5000, 10000, 15000]; // os botões do Quilômetros da manutenção; o resto, no Outro
export const CADA_KM_MIN = 100;
export const CADA_KM_MAX = 200000;
export const POR_MES = [500, 1000, 1500]; // enquanto as leituras não dizem
export const MES_MAX = 30000;
const DIA = 86400000;
const MES = 365.25 / 12;
const JANELA = 365; // o ritmo é o do último ano
const CURTO = 14; // com menos dias entre a primeira e a última leitura, vale o que a pessoa disse
export const VELHA = 30; // depois de tantos dias, a leitura pede outra
const FOLGA = 3; // a data só muda com três dias ou mais de diferença

const dia = (s) => {
  const [y, m, d] = String(s).slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
};
const entre = (a, b) => Math.round((dia(b) - dia(a)) / DIA);
const mais = (s, n) => {
  const d = dia(s);
  return ymdOf(new Date(d.getFullYear(), d.getMonth(), d.getDate() + n));
};
const ehDia = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s || "") && ymdOf(dia(s)) === s;

/** «45.230», "45230 km", 45230.4 -> 45230; o que não é um número de quilômetros, null. */
export function lerKm(v, max = KM_MAX) {
  let s = String(v ?? "").toLowerCase().replace(/km|quil[oô]metros?/g, "").replace(/[\s\u00a0]/g, "");
  if (typeof v !== "number") s = s.replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", ".");
  if (!/^\d+(\.\d+)?$/.test(s)) return null;
  const n = Math.round(Number(s));
  return n <= max ? n : null;
}
export const kmTexto = (n) => `${milhar(Math.round(n))}\u00a0km`;

// ------------------------------------------------------------------ o que se guarda

const nomeLimpo = (s) => String(s || "").replace(/[\s;:]+/g, " ").trim().slice(0, 40);

export function limpaCarros(raw) {
  const out = [];
  for (const c of Array.isArray(raw) ? raw : []) {
    if (!c || typeof c !== "object" || !/^[a-z0-9]{1,16}$/.test(c.id || "") || !nomeLimpo(c.nome) || out.some((x) => x.id === c.id)) continue;
    const leituras = new Map();
    for (const l of Array.isArray(c.leituras) ? c.leituras : []) {
      const km = l ? lerKm(l.km) : null;
      if (km !== null && ehDia(l.em)) leituras.set(l.em, { em: l.em, km, ...(l.de === "carro" ? { de: "carro" } : {}) });
    }
    const antes = (Array.isArray(c.antes) ? c.antes : []).map(nomeLimpo).filter(Boolean).slice(0, 6);
    out.push({
      id: c.id,
      nome: nomeLimpo(c.nome),
      ...(antes.length ? { antes } : {}),
      sensor: /^[a-z_]+\.[a-z0-9_]+$/.test(c.sensor || "") ? c.sensor : "",
      por_mes: Math.min(MES_MAX, Math.max(1, lerKm(c.por_mes) || 1000)),
      leituras: [...leituras.values()].sort((a, b) => (a.em < b.em ? -1 : 1)).slice(-MAX_LEITURAS),
    });
  }
  return out.slice(0, MAX_CARROS);
}

/** Os que saíram da lista nos últimos 30 dias (store.data.carros_saidos): o carro inteiro, {saiu: quando, pos: o lugar dele}. */
export function limpaSaidos(raw, agora = Date.now()) {
  const out = new Map();
  for (const s of Array.isArray(raw) ? raw : []) {
    const em = Date.parse((s && s.saiu) || "");
    const [c] = em > agora - VOLTA_DIAS * 86400000 ? limpaCarros([s]) : [];
    if (!c) continue;
    out.delete(c.id);
    out.set(c.id, { ...c, saiu: new Date(em).toISOString(), pos: Math.min(MAX_CARROS, Math.max(0, Math.trunc(Number(s.pos)) || 0)) });
  }
  return [...out.values()].slice(-MAX_SAIDOS);
}

/**
 * O dia em que o app pôs cada manutenção: {"cal|uid": "AAAA-MM-DD"}; com «mao|» na frente, quem escolheu o dia foi a pessoa; com
 * «@AAAA-MM-DD» no fim, a manutenção foi pulada ou nunca foi feita, e esse é o dia dela pelo tempo.
 */
export function limpaPostos(raw) {
  const pares = Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {});
  return Object.fromEntries(pares.filter(([k, v]) => k.includes("|") && /^(mao\|)?\d{4}-\d{2}-\d{2}(@\d{4}-\d{2}-\d{2})?$/.test(v)).slice(-200));
}

/** O carro da manutenção, pelo nome de agora ou por um que ele já teve. */
export function acharCarro(carros, nome) {
  const n = foldText(nome);
  if (!n) return null;
  const l = carros || [];
  return l.find((c) => foldText(c.nome) === n) || l.find((c) => (c.antes || []).some((x) => foldText(x) === n)) || null;
}

// ------------------------------------------------------------------ as contas

export const ultimaLeitura = (c) => (c && c.leituras && c.leituras[c.leituras.length - 1]) || null;

/** Quilômetros por dia pelas leituras do último ano, com 14 dias ou mais entre a primeira e a última; sem isso, 0. */
function porDiaMedido(c) {
  const l = (c && c.leituras) || [];
  const fim = l[l.length - 1];
  const ini = fim && l.find((x) => entre(x.em, fim.em) <= JANELA);
  if (ini && entre(ini.em, fim.em) >= CURTO && fim.km > ini.km) return (fim.km - ini.km) / entre(ini.em, fim.em);
  return 0;
}
/** Quanto o carro anda: {porMes, medido}; sem leituras que bastem, o que a pessoa disse. */
export function ritmo(c) {
  const d = porDiaMedido(c);
  return d ? { porMes: Math.max(1, Math.round(d * MES)), medido: true } : { porMes: (c && c.por_mes) || 1000, medido: false };
}
const porDia = (c) => porDiaMedido(c) || ritmo(c).porMes / MES;

/** Quantos quilômetros o carro tem (ou tinha) num dia: entre duas leituras, pela conta das duas; fora delas, pelo ritmo. */
export function kmNoDia(c, quando) {
  const l = (c && c.leituras) || [];
  if (!l.length) return null;
  const depois = l.findIndex((x) => x.em >= quando);
  if (depois > 0) {
    const [a, b] = [l[depois - 1], l[depois]];
    return Math.round(a.km + ((b.km - a.km) * entre(a.em, quando)) / entre(a.em, b.em));
  }
  const base = depois === 0 ? l[0] : l[l.length - 1];
  return Math.max(0, Math.round(base.km + porDia(c) * entre(base.em, quando)));
}

/** O dia em que o carro chega (ou chegou) a esses quilômetros. Sem leitura, null. */
export function diaDosKm(c, km) {
  const l = (c && c.leituras) || [];
  if (!l.length) return null;
  const passou = l.findIndex((x) => x.km >= km);
  if (passou > 0) {
    const [a, b] = [l[passou - 1], l[passou]];
    return mais(a.em, Math.ceil((entre(a.em, b.em) * (km - a.km)) / (b.km - a.km)));
  }
  if (passou === 0) return l[0].em;
  const fim = l[l.length - 1];
  const dias = Math.ceil((km - fim.km) / porDia(c) - 1e-6);
  return mais(fim.em, Math.min(dias, 3650));
}

/**
 * A próxima vez de uma manutenção: {dia, por: "tempo"|"km", tempo, km, limite, falta}. tempo e km: o dia de cada conta; limite: a
 * quantos quilômetros; falta: quantos quilômetros faltam hoje (negativo, passou). Sem quilômetros ou sem o carro, só o tempo.
 */
export function proximaVez(k, carros, { tempo, hoje }) {
  const c = k.km ? acharCarro(carros, k.carro) : null;
  if (!c || k.kmFeita == null) return { dia: tempo, por: "tempo", tempo, km: null };
  const limite = k.kmFeita + k.km;
  const d = diaDosKm(c, limite);
  if (!d) return { dia: tempo, por: "tempo", tempo, km: null, limite };
  const agora = kmNoDia(c, hoje);
  return { dia: d < tempo ? d : tempo, por: d < tempo ? "km" : "tempo", tempo, km: d, limite, falta: limite - agora };
}

/** O dia pelo tempo: a última vez mais o A cada (numa pulada ou nunca feita, o que ficou no posto); sem ela, o dia em que o evento está. */
export function peloTempo(k, comeca, posto = "") {
  const pulada = posto.split("@")[1] || "";
  const ultima = k.history && k.history[0];
  const d = ultima ? ymdOf(addEvery(dia(ultima), k.every)) : String(comeca).slice(0, 10);
  return pulada > d ? pulada : d;
}

/**
 * Para onde a manutenção vai: {dia, posto}. dia: null quando ela fica onde está; posto: o que guardar. O dia que a pessoa escolheu
 * (outro que não o que o app pôs) fica, até o Feito.
 */
export function ondePor(k, carros, comeca, posto, hoje) {
  const agora = String(comeca).slice(0, 10);
  const [era, dito] = posto.split("@");
  // a pulada e a que nunca foi feita: o dia pelo tempo só está no evento, e sair dele por causa dos quilômetros o perderia
  const pulada = dito || (k.history && k.history[0] ? "" : agora);
  const fim = pulada ? `@${pulada}` : "";
  if (era === `mao|${agora}`) return { dia: null, posto };
  const { dia: certo } = proximaVez(k, carros, { tempo: peloTempo(k, agora, posto), hoje });
  // o que já venceu fica no dia em que está; o que acabou de vencer vem para hoje, nunca para um dia que passou
  const vai = certo > hoje ? certo : agora > hoje ? hoje : agora;
  const longe = Math.abs(entre(agora, vai)) >= FOLGA || (vai === hoje && agora > hoje);
  if (!longe) return { dia: null, posto: agora + fim };
  if (era && era !== agora) return { dia: null, posto: `mao|${agora}${fim}` };
  return { dia: vai, posto: vai + fim };
}

/**
 * Mais uma leitura (ou a do mesmo dia, trocada): a lista nova. O número não pode ser menor que o de um dia antes nem maior que o de
 * um dia depois: o erro diz qual.
 */
export function comLeitura(c, { em, km, de }, hoje) {
  if (!ehDia(em) || em > hoje) throw new Error("O dia da leitura não pode ser depois de hoje.");
  const n = lerKm(km);
  if (n === null) throw new Error("Escreva só o número do painel, como 45.230.");
  const l = c.leituras.filter((x) => x.em !== em);
  const br = (s) => s.split("-").reverse().join("/");
  const antes = l.filter((x) => x.em < em).pop();
  const depois = l.find((x) => x.em > em);
  if (antes && n < antes.km) throw new Error(`Em ${br(antes.em)} o painel marcava ${kmTexto(antes.km)}. Confira o número.`);
  if (depois && n > depois.km) throw new Error(`Em ${br(depois.em)} o painel marcava ${kmTexto(depois.km)}. Confira o número.`);
  return [...l, { em, km: n, ...(de === "carro" ? { de } : {}) }].sort((a, b) => (a.em < b.em ? -1 : 1)).slice(-MAX_LEITURAS);
}

/** Faz quantos dias da última leitura; sem nenhuma, null. */
export const idadeDaLeitura = (c, hoje) => (ultimaLeitura(c) ? entre(ultimaLeitura(c).em, hoje) : null);

// ------------------------------------------------------------------ o carro ligado ao Home Assistant

const KM_DE = { km: 1, mi: 1.609344, m: 0.001 };
/** O número do hodômetro num estado do Home Assistant, em quilômetros; null quando não é um. */
export function kmDoEstado(st) {
  const f = st && KM_DE[(st.attributes || {}).unit_of_measurement];
  const n = f && /^\d/.test(st.state) ? Number(st.state) * f : NaN;
  return Number.isFinite(n) && n > 0 && n <= KM_MAX ? Math.round(n) : null;
}

const HODOMETRO = /odometer|hodometr|odometr|mileage|quilometragem|kilometr|total_distance/;
/** Os sensores que marcam o total de quilômetros: [{id, nome, km}], pelo nome. */
export function hodometros(estados) {
  return (estados || [])
    .filter((s) => /^(sensor|input_number|number)\./.test(s.entity_id) && HODOMETRO.test(foldText(`${s.entity_id} ${(s.attributes || {}).friendly_name || ""}`)) && kmDoEstado(s) !== null)
    .map((s) => ({ id: s.entity_id, nome: String((s.attributes || {}).friendly_name || s.entity_id).slice(0, 80), km: kmDoEstado(s) }))
    .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"))
    .slice(0, 40);
}

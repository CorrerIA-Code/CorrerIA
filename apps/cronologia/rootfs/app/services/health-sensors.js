// Qual sensor da casa diz o peso, a pressão, a temperatura e o sono de cada pessoa. Quem escolhe é a pessoa, na tela; daqui saem a lista do que
// serve em cada campo e a sugestão, pelo que o sensor é: a unidade, o device_class, os atributos e de quem é o aparelho. Puro: servidor e tela.
import { TIPOS, UNIDADES } from "./measure-rules.js";

export const EM_MINUTOS = { ms: 1 / 60000, s: 1 / 60, min: 1, h: 60, d: 1440 };

/** Os campos de cada grupo, na ordem da tela: {campo: [nome, ícone]}. */
export const GRUPOS = {
  medidas: { peso: ["Peso", "weight"], maxima: ["Pressão máxima", "activity"], minima: ["Pressão mínima", "activity"], temperatura: ["Temperatura", "thermometer"] },
  sono: {
    dormiu: ["Quanto dormiu", "moon"],
    inicio: ["Hora em que dormiu", "clock"],
    fim: ["Hora em que acordou", "clock"],
    profundo: ["Sono profundo", "layers"],
    leve: ["Sono leve", "layers"],
    rem: ["Sono REM", "layers"],
    acordado: ["Sem dormir", "eye"],
    cama: ["Na cama", "clock"],
    batimentos: ["Batimentos em repouso", "heart"],
    variacao: ["Variação dos batimentos", "activity"],
    oxigenio: ["Oxigênio no sangue", "droplet"],
    respiracao: ["Respiração", "wind"],
  },
};
/** O campo → o tipo da medida e a parte dela (a pressão tem duas). */
export const PARTE = { peso: ["peso", "v"], maxima: ["pressao", "v"], minima: ["pressao", "w"], temperatura: ["temperatura", "v"] };

const SEM_VALOR = new Set(["", "unknown", "unavailable"]);
const DURACAO = new Set(["dormiu", "profundo", "leve", "rem", "acordado", "cama"]);
const ENTIDADE = /^[a-z_]+\.[a-z0-9_]{1,200}$/;
// As palavras do sono só sugerem: as fases têm todas a mesma unidade, e o sensor não diz qual é a dele de outro jeito
const SONO = /\b(sleep|sleeping|asleep|sono|dormiu|dormindo|dormir|noite|bedtime)\b/;
const FASE = {
  profundo: /\b(deep|profundo)\b/,
  leve: /\b(light|leve|core)\b/,
  rem: /\brem\b/,
  acordado: /\b(awake|acordad[oa]|wakefulness)\b/,
  cama: /\b(in bed|na cama|cama|bed)\b/,
};
const SINAL = { batimentos: /\b(rest|resting|repouso)\b/, variacao: /\b(variability|variabilidade|variacao|hrv)\b/, oxigenio: /\b(oxygen|oxigenio|spo2|saturation|saturacao)\b/, respiracao: /\b(respiratory|respiration|respiracao|respiratoria|breathing)\b/ };
const UNIDADE = { batimentos: /^(bpm|beats?(\/| per )min(ute)?|batimentos.*)$/i, variacao: /^ms$/, oxigenio: /^%$/, respiracao: /^(rpm|brpm|bpm|br\/min|breaths?.*|resp.*)$/i };

const plano = (t) =>
  String(t || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
const atributos = (st) => (st && st.attributes) || {};
const temValor = (st) => !!st && !SEM_VALOR.has(String(st.state ?? ""));
const numero = (st) => (temValor(st) && Number.isFinite(Number(st.state)) ? Number(st.state) : null);
const hora = (st) => (temValor(st) ? Date.parse(st.state) : NaN);

/** Este estado serve para este campo? Sem valor agora, basta a unidade ou o device_class. */
export function serve(campo, st) {
  if (!/^sensor\./.test((st && st.entity_id) || "")) return false;
  const a = atributos(st);
  const un = a.unit_of_measurement;
  if (campo === "inicio" || campo === "fim") return a.device_class === "timestamp";
  if (DURACAO.has(campo)) return un !== "ms" && !!EM_MINUTOS[un] && (a.device_class === "duration" || !a.device_class) && !(numero(st) * EM_MINUTOS[un] > 1440);
  if (UNIDADE[campo]) return UNIDADE[campo].test(String(un || "")) && !["battery", "humidity", "moisture"].includes(a.device_class);
  const t = PARTE[campo][0];
  const conta = UNIDADES[t][un];
  if (!conta || a.device_class === "duration") return false;
  const n = numero(st);
  return !temValor(st) || (n !== null && conta(n) >= TIPOS[t].de && conta(n) <= TIPOS[t].ate);
}

/** «82,4 kg», «23:10»; sem valor, "". */
export function valorDe(st) {
  if (!temValor(st)) return "";
  const a = atributos(st);
  if (a.device_class === "timestamp") {
    const d = new Date(st.state);
    const dois = (n) => String(n).padStart(2, "0");
    return Number.isNaN(d.getTime()) ? "" : `${dois(d.getDate())}/${dois(d.getMonth() + 1)} às ${dois(d.getHours())}:${dois(d.getMinutes())}`;
  }
  const n = numero(st);
  const texto = n === null ? String(st.state).slice(0, 40) : String(Math.round(n * 100) / 100).replace(".", ",");
  return a.unit_of_measurement ? `${texto} ${a.unit_of_measurement}` : texto;
}

const maior = (l, f) => l.reduce((m, x) => (m && f(m) >= f(x) ? m : x), null);

/**
 * A sugestão para cada campo, só com os sensores dos aparelhos da pessoa: {campo: entity_id}. meus: [{st, nome}], o nome é o texto que o
 * registro e o estado dão ao sensor.
 */
export function sugere(grupo, meus) {
  const out = {};
  const dos = (campo) => meus.filter((m) => serve(campo, m.st));
  const poe = (campo, m) => {
    if (m) out[campo] = m.st.entity_id;
  };
  if (grupo === "medidas") {
    // o corpo inteiro pesa mais que os ossos, a água e a massa magra, que o celular também manda em quilos
    const pesos = dos("peso");
    const kg = (m) => UNIDADES.peso[atributos(m.st).unit_of_measurement](numero(m.st));
    poe("peso", pesos.length === 1 ? pesos[0] : maior(pesos.filter((m) => numero(m.st) !== null), kg));
    // a máxima é a maior das duas
    const pressao = dos("maxima").filter((m) => numero(m.st) !== null);
    if (pressao.length === 2) {
      const [x, y] = pressao.sort((m, n) => numero(n.st) - numero(m.st));
      if (numero(x.st) > numero(y.st)) poe("maxima", x), poe("minima", y);
    }
    // a bateria do celular também tem temperatura: a do corpo diz o dia em que foi medida
    const comDia = dos("temperatura").filter((m) => Number.isFinite(Date.parse(atributos(m.st).date)));
    poe("temperatura", maior(comDia, (m) => Date.parse(atributos(m.st).date)));
    return out;
  }
  const texto = (m) => plano(`${m.nome} ${m.st.entity_id.split(".")[1]} ${atributos(m.st).friendly_name || ""}`);
  const duracoes = dos("dormiu").filter((m) => SONO.test(texto(m)) || Object.values(FASE).some((r) => r.test(texto(m))));
  for (const [campo, palavra] of Object.entries(FASE)) poe(campo, duracoes.find((m) => palavra.test(texto(m))));
  poe("dormiu", duracoes.find((m) => SONO.test(texto(m)) && !Object.values(FASE).some((r) => r.test(texto(m)))));
  if (!Object.keys(out).length) return {};
  // dormir vem antes de acordar
  const horas = dos("inicio").filter((m) => SONO.test(texto(m)));
  if (horas.length === 2 && horas.every((m) => Number.isFinite(hora(m.st)))) {
    const [a, b] = horas.sort((m, n) => hora(m.st) - hora(n.st));
    poe("inicio", a);
    poe("fim", b);
  } else {
    poe("inicio", horas.find((m) => /\b(start|inicio|comeco|bedtime)\b/.test(texto(m))));
    poe("fim", horas.find((m) => /\b(end|fim|wake|wakeup|acordou|acordar)\b/.test(texto(m))));
  }
  for (const [campo, palavra] of Object.entries(SINAL)) poe(campo, dos(campo).find((m) => palavra.test(texto(m))));
  return out;
}

/** O aparelho é desta pessoa: o celular que a rastreia, ou o único que tem o primeiro nome dela. */
export function aparelhosDe(pessoa, devs, rastreadores = []) {
  const meus = new Set(rastreadores);
  const nome = plano(pessoa).split(" ")[0];
  const comNome = nome ? devs.filter((d) => plano(d.name_by_user || d.name).split(" ").includes(nome)) : [];
  for (const d of comNome) meus.add(d.id);
  return meus;
}

/**
 * Para a tela: {opcoes: {campo: [{id, nome, onde, agora}]}, sugestoes: {pessoa: {campo: id}}}. ents: config/entity_registry/list_for_display;
 * devs: os aparelhos; pessoas: [{nome, rastreadores: [o id do aparelho]}].
 */
export function sensoresParaEscolher(grupo, { states = [], ents = null, devs = [], pessoas = [] }) {
  const reg = new Map(((ents && ents.entities) || []).map((e) => [e.ei, e]));
  const porId = new Map(devs.map((d) => [d.id, d]));
  const opcoes = {};
  for (const campo of Object.keys(GRUPOS[grupo])) {
    opcoes[campo] = states
      .filter((st) => serve(campo, st))
      .map((st) => {
        const d = porId.get((reg.get(st.entity_id) || {}).di);
        return { id: st.entity_id, nome: String(atributos(st).friendly_name || st.entity_id).slice(0, 120), onde: String((d && (d.name_by_user || d.name)) || "").slice(0, 80), agora: valorDe(st) };
      })
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR", { numeric: true }));
  }
  const sugestoes = {};
  for (const p of pessoas) {
    const meus = aparelhosDe(p.nome, devs, p.rastreadores);
    const dela = states.flatMap((st) => {
      const e = reg.get(st.entity_id);
      return e && meus.has(e.di) ? [{ st, nome: `${e.en || ""} ${e.tk || ""}` }] : [];
    });
    const s = sugere(grupo, dela);
    if (Object.keys(s).length) sugestoes[p.nome] = s;
  }
  return { opcoes, sugestoes };
}

/** O que a pessoa escolheu, conferido: {pessoa: {campo: entity_id}}; quem não escolheu nada fica com {}. */
export function limpaSensores(raw, grupo) {
  const out = {};
  for (const [nome, v] of Object.entries(raw && typeof raw === "object" && !Array.isArray(raw) ? raw : {}).slice(0, 30)) {
    const n = String(nome).trim().slice(0, 40);
    if (n && v && typeof v === "object") out[n] = Object.fromEntries(Object.keys(GRUPOS[grupo]).flatMap((c) => (ENTIDADE.test(v[c] || "") ? [[c, v[c]]] : [])));
  }
  return out;
}

/** As opções das medidas: {on, celular, sensores?}, ou null sem nada; sensores: {pessoa: {campo: entity_id}}, e sem ele ninguém escolheu ainda. */
export function limpaOpcoes(v) {
  if (!v || typeof v !== "object") return null;
  const sensores = v.sensores && typeof v.sensores === "object" ? { sensores: limpaSensores(v.sensores, "medidas") } : {};
  return v.on === true || v.celular === true || Object.keys(sensores.sensores || {}).length ? { on: v.on === true, celular: v.celular === true, ...sensores } : null;
}

/** Um sensor mudou de id no Home Assistant: a escolha com o id novo, ou null quando ninguém o usa. */
export function trocaSensor(escolhas, de, para) {
  if (!Object.values(escolhas || {}).some((v) => Object.values(v).includes(de))) return null;
  return Object.fromEntries(Object.entries(escolhas).map(([p, v]) => [p, Object.fromEntries(Object.entries(v).map(([c, id]) => [c, id === de ? para : id]))]));
}

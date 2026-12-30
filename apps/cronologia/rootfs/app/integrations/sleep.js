// «A noite»: quanto cada pessoa dormiu, pelos sensores que ela escolheu (services/health-sensors.js): o relógio, a pulseira, o celular. Nada aqui
// sabe o nome de um sensor.
import { EM_MINUTOS, trocaSensor } from "../services/health-sensors.js";
import { sonoDeAntes } from "../services/old-health-sensors.js";

const DURACOES = ["dormiu", "profundo", "leve", "rem", "acordado", "cama"];
const CORPO = ["batimentos", "variacao", "oxigenio", "respiracao"];

const dois = (n) => String(n).padStart(2, "0");
const hhmm = (d) => `${dois(d.getHours())}:${dois(d.getMinutes())}`;
const mesmoDia = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
const data = (v) => {
  const d = v ? new Date(v) : null;
  return d && !Number.isNaN(d.getTime()) ? d : null;
};

/**
 * A noite que acabou hoje, ou null: {dormiu, inicio, fim, profundo, leve, rem, acordado, cama (minutos), batimentos, variacao, oxigenio,
 * respiracao}, só com o que há. sensores: {campo: entity_id}; estado(entity_id) → o estado do Home Assistant. A noite de ontem (hoje não chegou
 * nada), a soneca da tarde e um sensor sem valor não são noite.
 */
export function noiteDeHoje(sensores, estado, agora = new Date()) {
  const ler = (campo) => {
    const s = sensores[campo] && estado(sensores[campo]);
    return s && !["", "unknown", "unavailable"].includes(String(s.state ?? "")) ? s : null;
  };
  const numero = (s) => (s && Number.isFinite(Number(s.state)) && Number(s.state) >= 0 ? Number(s.state) : null);
  const minutos = (campo) => {
    const s = ler(campo);
    const n = numero(s);
    const vezes = EM_MINUTOS[(s && s.attributes && s.attributes.unit_of_measurement) || "min"];
    return n === null || !vezes ? null : Math.round(n * vezes);
  };
  // sem o sensor da hora, o próprio «quanto dormiu» às vezes a diz (o Conexão Saúde do Android)
  const total = ler("dormiu");
  const doTotal = (total && total.attributes) || {};
  const fim = data((ler("fim") || {}).state) || data(doTotal.endTime);
  const inicio = data((ler("inicio") || {}).state) || data(doTotal.startTime);
  const chegou = fim || (sensores.fim ? null : data(total && total.last_changed));
  if (!chegou || !mesmoDia(chegou, agora) || chegou > agora) return null;
  if (inicio && ((fim && inicio >= fim) || (mesmoDia(inicio, agora) && inicio.getHours() >= 12))) return null;
  const out = {};
  for (const campo of DURACOES) {
    const n = minutos(campo);
    if (n !== null) out[campo] = n;
  }
  // sem o total: a soma das fases ou, sem elas, o tempo entre as duas horas, sem o acordado
  if (!out.dormiu) {
    const fases = (out.profundo || 0) + (out.leve || 0) + (out.rem || 0);
    out.dormiu = fases || (inicio && fim ? Math.round((fim - inicio) / 60000) - (out.acordado || 0) : 0);
  }
  if (!(out.dormiu > 0)) return null;
  if (inicio) out.inicio = hhmm(inicio);
  if (fim) out.fim = hhmm(fim);
  for (const campo of CORPO) {
    const n = numero(ler(campo));
    if (n) out[campo] = Math.round(n * 10) / 10;
  }
  return out;
}

const igual = (t) =>
  String(t || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .trim();

/**
 * A noite de cada pessoa ao vivo. Desligada (de início), não guarda número de ninguém. O sono fica na casa: não vai à IA, ao CorrerIA nem ao
 * integracao.json.
 */
export class Noites {
  /** enabled(): a chave do Sono; escolhas(): {pessoa: {campo: entity_id}}, ou undefined antes da primeira escolha; antes(): a escolha da versão de
   *  antes; guardar(escolhas). */
  constructor({ ha, log, onChange, enabled = () => false, escolhas = () => ({}), antes = () => ({}), guardar = () => {} }) {
    Object.assign(this, { ha, log, onChange, enabled, escolhas, antes, guardar });
    this.reg = null; // os registros, só até a mudança da versão de antes
    this.estados = new Map();
    this.leu = false;
    this.lendo = null;
  }

  quero() {
    return new Set(Object.values(this.escolhas() || {}).flatMap((v) => Object.values(v)));
  }

  /** O registro acabou de ser lido. */
  registro(ents, devs) {
    this.reg = this.escolhas() ? null : [ents, devs];
  }

  /** Quem já usava: os sensores que eram achados pelo nome ficam escolhidos, uma vez só. */
  trazDeAntes(pessoas) {
    if (!this.reg || !this.enabled() || this.escolhas() || !pessoas.length) return;
    const nomes = pessoas.filter((p) => !p.pet).map((p) => p.name);
    this.guardar(sonoDeAntes(...this.reg, nomes, this.antes()));
    this.reg = null;
    this.ler();
  }

  /** Os números de agora: ao ligar, numa escolha nova e ao voltar a falar com o Home Assistant. */
  ler() {
    if (!this.enabled()) this.estados.clear();
    if (!this.enabled() || !this.quero().size) return Promise.resolve();
    this.lendo ||= this.ha
      .send({ type: "get_states" })
      .then((todos) => {
        this.estados.clear();
        for (const st of todos || []) this.estado(st.entity_id, st, false);
        this.leu = true;
        this.onChange();
      })
      .catch((err) => this.log.warn(`Sono: ${err.message}`))
      .finally(() => (this.lendo = null));
    return this.lendo;
  }

  /** Um estado que mudou; diz se era de um destes sensores. */
  estado(id, st, avisa = true) {
    if (!this.enabled() || !this.quero().has(id)) return false;
    if (st) this.estados.set(id, st);
    else this.estados.delete(id);
    if (avisa) this.onChange();
    return true;
  }

  /** O sensor mudou de id no Home Assistant: a escolha vai junto. */
  trocou(de, para) {
    const novas = trocaSensor(this.escolhas(), de, para);
    if (novas) this.guardar(novas);
  }

  /** O pedaço do índice da casa: pessoas são as de Mais › Família ({name, pet}); pet não tem noite. sumiram: os escolhidos que não existem mais. */
  index(pessoas, agora = new Date()) {
    if (!this.enabled()) return { ligado: false };
    this.trazDeAntes(pessoas);
    const ditas = new Map(Object.entries(this.escolhas() || {}).map(([n, v]) => [igual(n), v]));
    const delas = pessoas.filter((p) => !p.pet).flatMap((p) => (ditas.has(igual(p.name)) ? [{ quem: p.name, sensores: ditas.get(igual(p.name)) }] : []));
    return {
      ligado: true,
      noites: delas.flatMap(({ quem, sensores }) => {
        const n = noiteDeHoje(sensores, (id) => this.estados.get(id), agora);
        return n ? [{ quem, ...n }] : [];
      }),
      ...(this.leu ? { sumiram: delas.flatMap(({ quem, sensores }) => Object.entries(sensores).flatMap(([campo, id]) => (this.estados.has(id) ? [] : [{ quem, campo }]))) } : {}),
    };
  }
}

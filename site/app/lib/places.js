// Onde fica a casa e os outros lugares, o tempo que faz nela e quem está em cada um, sem o Home Assistant. Para os apps são os nomes dele:
// zone.home, zone.site_<lugar>, weather.site_casa e, de cada celular que manda onde está, device_tracker.site_<id>.
//   lugares.json  {casa: {nome, lat, lon, raio}, lugares: [{id, nome, lat, lon, raio}], fonte, chaves: {fonte: chave}}
//   onde.json     {id do aparelho: {login, lat, lon, precisao, em}}: só a última posição de cada um
// O endereço e a posição nunca vão para o registro.
import crypto from "node:crypto";
import path from "node:path";
import { pessoaDe } from "./household.js";
import { gravar, ler } from "./safe-write.js";
import { Recusa } from "./people.js";
import { FONTES, acharCidade, lerTempo, readAddresses } from "./weather.js";

const MINUTO = 60000, CADA = 30 * MINUTO, DE_NOVO = 5 * MINUTO, VALE = 180 * MINUTO;
export const RAIOS = [100, 200, 500, 1000];
export const TEMPO = "weather.site_casa";
const LUGARES_MAX = 30, HORAS = 72;
const emUTC = (t) => new Date(t).toISOString().replace("Z", "+00:00");
const semAcento = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
const contexto = () => ({ id: crypto.randomUUID().replaceAll("-", ""), parent_id: null, user_id: null });

/** Os metros entre dois pontos (haversine). */
export function metros(a, b) {
  const r = (g) => (g * Math.PI) / 180, s = Math.sin(r(b.lat - a.lat) / 2) ** 2 + Math.cos(r(a.lat)) * Math.cos(r(b.lat)) * Math.sin(r(b.lon - a.lon) / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(s)));
}

/** Uma posição que veio da tela ou de um celular; null se não vale. */
export function ponto(lat, lon) {
  const p = { lat: Number(lat), lon: Number(lon) };
  return lat !== null && lon !== null && lat !== "" && lon !== "" && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180 && (p.lat || p.lon) ? p : null;
}

/** «-22,9056, -47,0608», «-22.9056 -47.0608» ou um link do mapa com os dois números. */
export function doTexto(t) {
  const m = /(-?\d{1,2}[.,]\d{3,})\s*[,;\s]\s*(-?\d{1,3}[.,]\d{3,})/.exec(String(t));
  return m && ponto(m[1].replace(",", "."), m[2].replace(",", "."));
}

export class Lugar {
  /** vale(): a base da casa é o site. gente(): as pessoas dele. tudo(): os estados daqui e os das pessoas. mudou(o estado novo, o de antes). */
  constructor(pasta, { vale = () => true, gente = () => [], tudo = () => [], mudou = () => {}, bases = null, cidades, buscar = (...a) => fetch(...a), agora = () => Date.now(), log = () => {} } = {}) {
    Object.assign(this, { vale, gente, tudo, mudou, bases, cidades, buscar, agora, log });
    this.arq = path.join(pasta, "lugares.json");
    this.arqOnde = path.join(pasta, "onde.json");
    this.d = { casa: null, lugares: [], fonte: "open-meteo", chaves: {}, ...ler(this.arq, {}) };
    this.onde = ler(this.arqOnde, {});
    this.tempo = null; // {em, agora, horas, dias}
    this.erro = "";
    this.proxima = 0;
    this.addressesUntil = bases ? Infinity : 0; // os testes dizem os deles
    this.desde = new Map(); // o estado de cada entidade e desde quando
    this.antes = new Map(); // o último estado que os apps viram
    this.relogio = setInterval(() => this.minuto(), MINUTO);
    this.relogio.unref();
    setTimeout(() => this.minuto(), 1000).unref();
  }

  fechar() {
    clearInterval(this.relogio);
    this.fechado = true;
  }

  _gravar() {
    gravar(this.arq, this.d);
    this.avisar();
  }

  // ---- os lugares
  /** [{id, nome, lat, lon, raio}], com a casa na frente. */
  get lugares() {
    return [...(this.d.casa ? [{ ...this.d.casa, id: "zone.home", nome: "Casa" }] : []), ...this.d.lugares];
  }

  /** {id, nome, onde, lat, lon, raio}: sem id, um lugar novo; id «zone.home», a casa. */
  salvar({ id, nome, onde, lat, lon, raio }) {
    const p = ponto(lat, lon), r = RAIOS.includes(Number(raio)) ? Number(raio) : RAIOS[0];
    if (!p) throw new Recusa("Escolha onde fica.");
    if (id === "zone.home") {
      const mudou = !this.d.casa || metros(this.d.casa, p) > 1000;
      this.d.casa = { onde: String(onde || "").trim().slice(0, 100), ...p, raio: r };
      this._gravar();
      if (mudou) this._outroTempo();
      return "zone.home";
    }
    const n = String(nome || "").trim().replace(/\s+/g, " ").slice(0, 60), x = this.d.lugares.find((y) => y.id === id);
    if (!n) throw new Recusa("Escreva o nome.");
    if (["casa", "home", "not_home"].includes(n.toLowerCase()) || this.d.lugares.some((y) => y !== x && y.nome.toLowerCase() === n.toLowerCase())) throw new Recusa("Já existe um lugar com este nome.");
    if (id && !x) throw new Recusa("Este lugar não existe mais.", 404);
    if (!x && this.d.lugares.length >= LUGARES_MAX) throw new Recusa(`Dá para ter até ${LUGARES_MAX} lugares.`);
    const novo = { id: x ? x.id : this._id(n), nome: n, onde: String(onde || "").trim().slice(0, 100), ...p, raio: r };
    this.d.lugares = x ? this.d.lugares.map((y) => (y === x ? novo : y)) : [...this.d.lugares, novo];
    this._gravar();
    return novo.id;
  }

  _id(nome) {
    const base = `zone.site_${semAcento(nome) || "lugar"}`;
    let id = base;
    for (let i = 2; this.d.lugares.some((x) => x.id === id); i++) id = `${base}_${i}`;
    return id;
  }

  apagar(id) {
    if (!this.d.lugares.some((x) => x.id === id)) throw new Recusa("Este lugar não existe mais.", 404);
    this.d.lugares = this.d.lugares.filter((x) => x.id !== id);
    this._gravar();
  }

  /** O que a pessoa escreveu no campo: os números do mapa ou o nome da cidade. */
  async procurar(texto) {
    const t = String(texto || "").trim().slice(0, 300), p = doTexto(t);
    if (p) return [{ nome: `${p.lat.toFixed(4)}, ${p.lon.toFixed(4)}`, ...p }];
    if (t.length < 2) throw new Recusa("Escreva a cidade ou os números do mapa.");
    try {
      return await acharCidade(t, { base: this.cidades, buscar: this.buscar });
    } catch (e) {
      throw new Recusa(e.message, 502);
    }
  }

  // ---- onde cada um está
  /** Um celular disse onde está. id: o do aparelho (device_tracker.site_<id>). */
  posicao({ id, login, lat, lon, precisao = 0, em = this.agora() }) {
    const p = ponto(lat, lon);
    if (!p || !/^[0-9a-z]{4,32}$/.test(String(id)) || !login) throw new Recusa("A posição não vale.");
    const antes = this.onde[id], t = Math.min(Number(em) || this.agora(), this.agora());
    if (antes && antes.login === login && antes.em > t) return; // uma de antes que chegou atrasada
    this.onde[id] = { login, ...p, precisao: Math.max(0, Math.round(Number(precisao) || 0)), em: t };
    gravar(this.arqOnde, this.onde);
    this.avisar();
  }

  /** O aparelho deixou de mandar, ou a pessoa saiu do site: a posição dele some. */
  esquecer(id) {
    if (!this.onde[id]) return;
    delete this.onde[id];
    gravar(this.arqOnde, this.onde);
    this.avisar();
  }

  /** A pessoa saiu do site: a posição de todos os aparelhos dela some. */
  esquecerDe(login) {
    for (const [id, x] of Object.entries(this.onde)) if (x.login === login) this.esquecer(id);
  }

  /** O lugar de uma posição, como o Home Assistant escolhe: o mais perto entre os que a alcançam, contando o erro do celular. */
  lugarDe(p) {
    let certo = null, perto = Infinity;
    for (const z of this.lugares) {
      const m = metros(z, p);
      if (m - p.precisao >= z.raio || m > perto || (m === perto && z.raio >= certo.raio)) continue;
      [certo, perto] = [z, m];
    }
    return certo;
  }

  _estadoDe(p) {
    const z = this.lugarDe(p);
    return z ? (z.id === "zone.home" ? "home" : z.nome) : "not_home";
  }

  /** A posição mais nova da pessoa: {id, lat, lon, precisao, em}, ou null. */
  dela(login) {
    return Object.entries(this.onde).filter(([, x]) => x.login === login).map(([id, x]) => ({ id, ...x })).sort((a, b) => b.em - a.em)[0] || null;
  }

  // ---- o tempo
  fonte() {
    return Object.hasOwn(FONTES, this.d.fonte) ? this.d.fonte : "open-meteo";
  }

  /** Escolhe a fonte. Uma com chave só vale depois de responder. */
  async escolher({ fonte, chave }) {
    if (!Object.hasOwn(FONTES, fonte)) throw new Recusa("Escolha de onde vem a previsão.");
    const c = String(chave || "").trim() || this.d.chaves[fonte] || "";
    if (FONTES[fonte].chaves && !/^[\w-]{16,100}$/.test(c)) throw new Recusa(c ? "Essa chave parece incompleta." : "Cole a chave.");
    let novo = null;
    if (this.d.casa) {
      try {
        novo = await this._buscar(fonte, c);
      } catch (e) {
        throw new Recusa(e.message, 502);
      }
    }
    this.d.fonte = fonte;
    if (FONTES[fonte].chaves) this.d.chaves = { ...this.d.chaves, [fonte]: c };
    if (novo) this._chegou(novo);
    this._gravar();
  }

  _buscar(fonte, chave) {
    return lerTempo(fonte, { lat: this.d.casa.lat, lon: this.d.casa.lon, chave, bases: this.bases || this.d.enderecos || {}, buscar: this.buscar });
  }

  _chegou(t) {
    Object.assign(this, { tempo: { ...t, em: this.agora() }, erro: "", proxima: this.agora() + CADA });
  }

  _outroTempo() {
    Object.assign(this, { tempo: null, proxima: 0 });
    this.minuto();
  }

  /** Uma vez por dia, o endereço de cada serviço; não veio, de novo em 6 horas. */
  async _addresses() {
    if (this.addressesUntil > this.agora()) return;
    this.addressesUntil = this.agora() + 6 * 60 * MINUTO;
    try {
      const enderecos = await readAddresses(this.buscar);
      this.addressesUntil = this.agora() + 24 * 60 * MINUTO;
      if (JSON.stringify(enderecos) !== JSON.stringify(this.d.enderecos)) gravar(this.arq, (this.d = { ...this.d, enderecos }));
    } catch (e) {
      this.log(`Endereços da previsão do tempo: ${e.message}`);
    }
  }

  /** De meia em meia hora, a previsão. Falhou: a de antes vale por 3 horas, e tenta de novo em 5 minutos. */
  minuto() {
    if (this.fechado || !this.vale() || !this.d.casa || this.lendo || this.proxima > this.agora()) return this.lendo || Promise.resolve();
    const fonte = this.fonte(), { casa } = this.d;
    this.proxima = this.agora() + DE_NOVO;
    this.lendo = this._addresses().then(() => this._buscar(fonte, this.d.chaves[fonte] || "")).then(
      (t) => casa === this.d.casa && fonte === this.fonte() && this._chegou(t),
      (e) => {
        if (this.erro !== e.message) this.log(`Previsão do tempo: ${e.message}`);
        this.erro = e.message;
      },
    ).finally(() => {
      this.lendo = null;
      this.avisar();
    });
    return this.lendo;
  }

  get fresco() {
    return !!this.tempo && this.agora() - this.tempo.em < VALE;
  }

  /** O weather.get_forecasts: por hora («hourly») ou por dia («daily»), de agora em diante. */
  previsao(tipo) {
    if (!this.fresco) return [];
    if (tipo === "hourly") {
      const ja = Math.floor(this.agora() / 1000) - 3600;
      return this.tempo.horas.filter((h) => h.t > ja).slice(0, HORAS).map(({ t, ...h }) => h);
    }
    const hoje = this.tempo.dias.length && new Intl.DateTimeFormat("en-CA", { timeZone: process.env.TZ || undefined }).format(this.agora());
    return this.tempo.dias.filter((d) => d.datetime.slice(0, 10) >= hoje);
  }

  // ---- para os apps
  _estado(id, state, attributes) {
    const antes = this.desde.get(id), em = antes && antes.state === state ? antes.em : emUTC(this.agora());
    this.desde.set(id, { state, em });
    return { entity_id: id, state, attributes, last_changed: em, last_updated: emUTC(this.agora()), context: contexto() };
  }

  /** Os estados daqui: os lugares, o tempo e os celulares. */
  estados() {
    if (!this.vale()) return [];
    const l = [], quem = new Map();
    for (const p of this.gente()) {
      const x = this.dela(p.id), z = x && this.lugarDe(x);
      if (z) quem.set(z.id, [...(quem.get(z.id) || []), pessoaDe(p)]);
    }
    for (const z of this.lugares) {
      const persons = quem.get(z.id) || [];
      l.push(this._estado(z.id, String(persons.length), {
        latitude: z.lat, longitude: z.lon, radius: z.raio, passive: false, persons, editable: true, icon: z.id === "zone.home" ? "mdi:home" : "mdi:map-marker", friendly_name: z.nome,
      }));
    }
    if (this.d.casa) {
      const { agora: a } = this.fresco ? this.tempo : { agora: null };
      l.push(this._estado(TEMPO, a ? a.cond : "unavailable", {
        ...(a ? { temperature: a.temp, apparent_temperature: a.sensacao, humidity: a.umidade, wind_speed: a.vento } : {}), temperature_unit: "°C", wind_speed_unit: "km/h", precipitation_unit: "mm",
        attribution: FONTES[this.fonte()].nome, friendly_name: "Casa", supported_features: 3,
      }));
    }
    for (const [id, x] of Object.entries(this.onde)) {
      const e = this._estado(`device_tracker.site_${id}`, this._estadoDe(x), { source_type: "gps", latitude: x.lat, longitude: x.lon, gps_accuracy: x.precisao, friendly_name: "Celular" });
      l.push({ ...e, last_updated: emUTC(x.em) });
    }
    return l;
  }

  /** O estado de uma pessoa do site com o lugar em que ela está. */
  comLugar(e) {
    const x = this.vale() && e && e.attributes && this.dela(e.attributes.user_id);
    if (!x) return e;
    const state = this._estadoDe(x), { last_changed } = this._estado(e.entity_id, state, {});
    return { ...e, state, last_changed, last_updated: emUTC(x.em), attributes: { ...e.attributes, latitude: x.lat, longitude: x.lon, gps_accuracy: x.precisao, source: `device_tracker.site_${x.id}` } };
  }

  /** Conta aos apps o que mudou desde a última vez. */
  avisar() {
    if (!this.vale()) return;
    const novos = new Map(this.tudo().map((e) => [e.entity_id, e]));
    const igual = (a, b) => a.state === b.state && JSON.stringify(a.attributes) === JSON.stringify(b.attributes);
    for (const [id, e] of novos) if (!this.antes.has(id) || !igual(this.antes.get(id), e)) this.mudou(e, this.antes.get(id) || null);
    for (const [id, e] of this.antes) if (!novos.has(id)) this.mudou(null, e);
    this.antes = novos;
  }

  /** Para a tela de quem administra. */
  publico() {
    const f = this.fonte();
    return {
      celulares: Object.keys(this.onde).length > 0, lugares: this.lugares.map(({ id, nome, onde, lat, lon, raio }) => ({ id, nome, onde: onde || `${lat.toFixed(4)}, ${lon.toFixed(4)}`, lat, lon, raio })), raios: RAIOS,
      tempo: {
        fonte: f, erro: this.erro, agora: this.fresco ? { cond: this.tempo.agora.cond, temp: this.tempo.agora.temp } : null, dias: this.fresco ? this.tempo.dias.length : 0,
        fontes: Object.entries(FONTES).map(([id, x]) => ({ id, nome: x.nome, site: x.site, chaves: x.chaves || "", chave: this.d.chaves[id] ? `••••${this.d.chaves[id].slice(-4)}` : "" })),
      },
    };
  }
}

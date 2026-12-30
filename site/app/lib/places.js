// Onde fica a casa e os outros lugares, o tempo que faz nela e quem está em cada um, sem o Home Assistant. Para os apps são os nomes dele:
// zone.home, zone.site_<lugar>, weather.site_casa e, de cada celular que manda onde está, device_tracker.site_<id>.
//   lugares.json  {casa: {nome, lat, lon, raio}, lugares: [{id, nome, lat, lon, raio}], fonte, chaves: {fonte: chave}}
//   onde.json     {id do aparelho: {login, lat, lon, precisao, em}}: só a última posição de cada um
// O endereço e a posição nunca vão para o registro.
import crypto from "node:crypto";
import path from "node:path";
import { personOf } from "./household.js";
import { write, read } from "./safe-write.js";
import { Refusal } from "./people.js";
import { countryCodes } from "./phone-codes.js";
import { NAME, TEXT } from "./text-sizes.js";
import { SOURCES, findCity, readWeather, readAddresses } from "./weather.js";

const MINUTE = 60000, EACH = 30 * MINUTE, AGAIN = 5 * MINUTE, IS_VALID = 180 * MINUTE;
export const RADII = [100, 200, 500, 1000];
export const TIME = "weather.site_casa";
const HOURS = 72;
const inUTC = (t) => new Date(t).toISOString().replace("Z", "+00:00");
const noAccent = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
const context = () => ({ id: crypto.randomUUID().replaceAll("-", ""), parent_id: null, user_id: null });

/** Os metros entre dois pontos (haversine). */
export function metersOf(a, b) {
  const r = (g) => (g * Math.PI) / 180, s = Math.sin(r(b.lat - a.lat) / 2) ** 2 + Math.cos(r(a.lat)) * Math.cos(r(b.lat)) * Math.sin(r(b.lon - a.lon) / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(s)));
}

/** Uma posição que veio da tela ou de um celular; null se não vale. */
export function point(lat, lon) {
  const p = { lat: Number(lat), lon: Number(lon) };
  return lat !== null && lon !== null && lat !== "" && lon !== "" && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180 && (p.lat || p.lon) ? p : null;
}

/** «-22,9056, -47,0608», «-22.9056 -47.0608» ou um link do mapa com os dois números. */
export function ofText(t) {
  const m = /(-?\d{1,2}[.,]\d{3,})\s*[,;\s]\s*(-?\d{1,3}[.,]\d{3,})/.exec(String(t));
  return m && point(m[1].replace(",", "."), m[2].replace(",", "."));
}

export class Place {
  /** vale(): a base da casa é o site. gente(): as pessoas dele. tudo(): os estados daqui e os das pessoas. mudou(o estado novo, o de antes). */
  constructor(folder, { vale: isValid = () => true, gente: folks = () => [], tudo: everything = () => [], mudou: changed = () => {}, bases = null, cidades: cities, buscar: fetchData = (...a) => fetch(...a), agora: now = () => Date.now(), log = () => {} } = {}) {
    Object.assign(this, { vale: isValid, gente: folks, tudo: everything, mudou: changed, bases, cidades: cities, buscar: fetchData, agora: now, log });
    this.arq = path.join(folder, "lugares.json");
    this.arqOnde = path.join(folder, "onde.json");
    this.d = { casa: null, lugares: [], fonte: "open-meteo", chaves: {}, ...read(this.arq, {}) };
    this.onde = read(this.arqOnde, {});
    this.tempo = null; // {em, agora, horas, dias}
    this.erro = "";
    this.proxima = 0;
    this.addressesUntil = bases ? Infinity : 0; // os testes dizem os deles
    this.desde = new Map(); // o estado de cada entidade e desde quando
    this.antes = new Map(); // o último estado que os apps viram
    this.relogio = setInterval(() => this.minute(), MINUTE);
    this.relogio.unref();
    setTimeout(() => this.minute(), 1000).unref();
  }

  fechar() {
    clearInterval(this.relogio);
    this.fechado = true;
  }

  _persist() {
    write(this.arq, this.d);
    this.avisar();
  }

  // ---- os lugares
  /** [{id, nome, lat, lon, raio}], com a casa na frente. */
  get lugares() {
    return [...(this.d.casa ? [{ ...this.d.casa, id: "zone.home", nome: "Casa" }] : []), ...this.d.lugares];
  }

  /** {id, nome, onde, lat, lon, raio}: sem id, um lugar novo; id «zone.home», a casa. */
  salvar({ id, nome: name, onde: where, lat, lon, raio: radius, pais: country }) {
    const p = point(lat, lon), r = RADII.includes(Number(radius)) ? Number(radius) : RADII[0];
    if (!p) throw new Refusal("Escolha onde fica.");
    if (id === "zone.home") {
      const changed = !this.d.casa || metersOf(this.d.casa, p) > 1000;
      this.d.casa = { onde: String(where || "").trim().slice(0, TEXT), ...p, raio: r, pais: countryCodes().includes(country) ? country : (this.d.casa || {}).pais || "BR" };
      this._persist();
      if (changed) this._otherTime();
      return "zone.home";
    }
    const n = String(name || "").trim().replace(/\s+/g, " ").slice(0, NAME), x = this.d.lugares.find((y) => y.id === id);
    if (!n) throw new Refusal("Escreva o nome.");
    if (["casa", "home", "not_home"].includes(n.toLowerCase()) || this.d.lugares.some((y) => y !== x && y.nome.toLowerCase() === n.toLowerCase())) throw new Refusal("Já existe um lugar com este nome.");
    if (id && !x) throw new Refusal("Este lugar não existe mais.", 404);
    const newItem = { id: x ? x.id : this._id(n), nome: n, onde: String(where || "").trim().slice(0, TEXT), ...p, raio: r };
    this.d.lugares = x ? this.d.lugares.map((y) => (y === x ? newItem : y)) : [...this.d.lugares, newItem];
    this._persist();
    return newItem.id;
  }

  _id(name) {
    const base = `zone.site_${noAccent(name) || "lugar"}`;
    let id = base;
    for (let i = 2; this.d.lugares.some((x) => x.id === id); i++) id = `${base}_${i}`;
    return id;
  }

  apagar(id) {
    if (!this.d.lugares.some((x) => x.id === id)) throw new Refusal("Este lugar não existe mais.", 404);
    this.d.lugares = this.d.lugares.filter((x) => x.id !== id);
    this._persist();
  }

  /** O que a pessoa escreveu no campo: os números do mapa ou o nome da cidade. */
  async procurar(text) {
    const t = String(text || "").trim().slice(0, TEXT), p = ofText(t);
    if (p) return [{ nome: `${p.lat.toFixed(4)}, ${p.lon.toFixed(4)}`, ...p }];
    if (t.length < 2) throw new Refusal("Escreva a cidade ou os números do mapa.");
    await this._addresses();
    try {
      return await findCity(t, { base: this.cidades || (this.d.enderecos || {}).cities, buscar: this.buscar });
    } catch (e) {
      throw new Refusal(e.message, 502);
    }
  }

  // ---- onde cada um está
  /** Um celular disse onde está. id: o do aparelho (device_tracker.site_<id>). */
  posicao({ id, login, lat, lon, precisao: precision = 0, em: at = this.agora() }) {
    const p = point(lat, lon);
    if (!p || !/^[0-9a-z]{4,32}$/.test(String(id)) || !login) throw new Refusal("A posição não vale.");
    const before = this.onde[id], t = Math.min(Number(at) || this.agora(), this.agora());
    if (before && before.login === login && before.em > t) return; // uma de antes que chegou atrasada
    this.onde[id] = { login, ...p, precisao: Math.max(0, Math.round(Number(precision) || 0)), em: t };
    write(this.arqOnde, this.onde);
    this.avisar();
  }

  /** O aparelho deixou de mandar, ou a pessoa saiu do site: a posição dele some. */
  esquecer(id) {
    if (!this.onde[id]) return;
    delete this.onde[id];
    write(this.arqOnde, this.onde);
    this.avisar();
  }

  /** A pessoa saiu do site: a posição de todos os aparelhos dela some. */
  forgetOf(login) {
    for (const [id, x] of Object.entries(this.onde)) if (x.login === login) this.esquecer(id);
  }

  /** O lugar de uma posição, como o Home Assistant escolhe: o mais perto entre os que a alcançam, contando o erro do celular. */
  placeOf(p) {
    let correct = null, near = Infinity;
    for (const z of this.lugares) {
      const m = metersOf(z, p);
      if (m - p.precisao >= z.raio || m > near || (m === near && z.raio >= correct.raio)) continue;
      [correct, near] = [z, m];
    }
    return correct;
  }

  _stateOf(p) {
    const z = this.placeOf(p);
    return z ? (z.id === "zone.home" ? "home" : z.nome) : "not_home";
  }

  /** A posição mais nova da pessoa: {id, lat, lon, precisao, em}, ou null. */
  dela(login) {
    return Object.entries(this.onde).filter(([, x]) => x.login === login).map(([id, x]) => ({ id, ...x })).sort((a, b) => b.em - a.em)[0] || null;
  }

  // ---- o tempo
  fonte() {
    return Object.hasOwn(SOURCES, this.d.fonte) ? this.d.fonte : "open-meteo";
  }

  /** Escolhe a fonte. Uma com chave só vale depois de responder. */
  async escolher({ fonte: source, chave: key }) {
    if (!Object.hasOwn(SOURCES, source)) throw new Refusal("Escolha de onde vem a previsão.");
    const c = String(key || "").trim() || this.d.chaves[source] || "";
    if (SOURCES[source].chaves && !/^[\w-]{16,100}$/.test(c)) throw new Refusal(c ? "Essa chave parece incompleta." : "Cole a chave.");
    let newItem = null;
    if (this.d.casa) {
      try {
        newItem = await this._fetch(source, c);
      } catch (e) {
        throw new Refusal(e.message, 502);
      }
    }
    this.d.fonte = source;
    if (SOURCES[source].chaves) this.d.chaves = { ...this.d.chaves, [source]: c };
    if (newItem) this._chegou(newItem);
    this._persist();
  }

  _fetch(source, key) {
    return readWeather(source, { lat: this.d.casa.lat, lon: this.d.casa.lon, chave: key, bases: this.bases || this.d.enderecos || {}, buscar: this.buscar });
  }

  _chegou(t) {
    Object.assign(this, { tempo: { ...t, em: this.agora() }, erro: "", proxima: this.agora() + EACH });
  }

  _otherTime() {
    Object.assign(this, { tempo: null, proxima: 0 });
    this.minute();
  }

  /** Uma vez por dia, o endereço de cada serviço; não veio, de novo em 6 horas. */
  async _addresses() {
    if (this.addressesUntil > this.agora()) return;
    this.addressesUntil = this.agora() + 6 * 60 * MINUTE;
    try {
      const addresses = await readAddresses(this.buscar);
      this.addressesUntil = this.agora() + 24 * 60 * MINUTE;
      if (JSON.stringify(addresses) !== JSON.stringify(this.d.enderecos)) write(this.arq, (this.d = { ...this.d, enderecos: addresses }));
    } catch (e) {
      this.log(`Endereços da previsão do tempo: ${e.message}`);
    }
  }

  /** De meia em meia hora, a previsão. Falhou: a de antes vale por 3 horas, e tenta de novo em 5 minutos. */
  minute() {
    if (this.fechado || !this.vale() || !this.d.casa || this.lendo || this.proxima > this.agora()) return this.lendo || Promise.resolve();
    const source = this.fonte(), { casa: home } = this.d;
    this.proxima = this.agora() + AGAIN;
    this.lendo = this._addresses().then(() => this._fetch(source, this.d.chaves[source] || "")).then(
      (t) => home === this.d.casa && source === this.fonte() && this._chegou(t),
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

  get recent() {
    return !!this.tempo && this.agora() - this.tempo.em < IS_VALID;
  }

  /** O weather.get_forecasts: por hora («hourly») ou por dia («daily»), de agora em diante. */
  forecast(kind) {
    if (!this.recent) return [];
    if (kind === "hourly") {
      const already = Math.floor(this.agora() / 1000) - 3600;
      return this.tempo.horas.filter((h) => h.t > already).slice(0, HOURS).map(({ t, ...h }) => h);
    }
    const today = this.tempo.dias.length && new Intl.DateTimeFormat("en-CA", { timeZone: process.env.TZ || undefined }).format(this.agora());
    return this.tempo.dias.filter((d) => d.datetime.slice(0, 10) >= today);
  }

  // ---- para os apps
  _state(id, state, attributes) {
    const before = this.desde.get(id), at = before && before.state === state ? before.em : inUTC(this.agora());
    this.desde.set(id, { state, em: at });
    return { entity_id: id, state, attributes, last_changed: at, last_updated: inUTC(this.agora()), context: context() };
  }

  /** Os estados daqui: os lugares, o tempo e os celulares. */
  estados() {
    if (!this.vale()) return [];
    const l = [], who = new Map();
    for (const p of this.gente()) {
      const x = this.dela(p.id), z = x && this.placeOf(x);
      if (z) who.set(z.id, [...(who.get(z.id) || []), personOf(p)]);
    }
    for (const z of this.lugares) {
      const persons = who.get(z.id) || [];
      l.push(this._state(z.id, String(persons.length), {
        latitude: z.lat, longitude: z.lon, radius: z.raio, passive: false, persons, editable: true, icon: z.id === "zone.home" ? "mdi:home" : "mdi:map-marker", friendly_name: z.nome,
      }));
    }
    if (this.d.casa) {
      const { agora: a } = this.recent ? this.tempo : { agora: null };
      l.push(this._state(TIME, a ? a.cond : "unavailable", {
        ...(a ? { temperature: a.temp, apparent_temperature: a.sensacao, humidity: a.umidade, wind_speed: a.vento } : {}), temperature_unit: "°C", wind_speed_unit: "km/h", precipitation_unit: "mm",
        attribution: SOURCES[this.fonte()].nome, friendly_name: "Casa", supported_features: 3,
      }));
    }
    for (const [id, x] of Object.entries(this.onde)) {
      const e = this._state(`device_tracker.site_${id}`, this._stateOf(x), { source_type: "gps", latitude: x.lat, longitude: x.lon, gps_accuracy: x.precisao, friendly_name: "Celular" });
      l.push({ ...e, last_updated: inUTC(x.em) });
    }
    return l;
  }

  /** O estado de uma pessoa do site com o lugar em que ela está. */
  withPlace(e) {
    const x = this.vale() && e && e.attributes && this.dela(e.attributes.user_id);
    if (!x) return e;
    const state = this._stateOf(x), { last_changed: lastChanged } = this._state(e.entity_id, state, {});
    return { ...e, state, last_changed: lastChanged, last_updated: inUTC(x.em), attributes: { ...e.attributes, latitude: x.lat, longitude: x.lon, gps_accuracy: x.precisao, source: `device_tracker.site_${x.id}` } };
  }

  /** Conta aos apps o que mudou desde a última vez. */
  avisar() {
    if (!this.vale()) return;
    const newOnes = new Map(this.tudo().map((e) => [e.entity_id, e]));
    const isEqual = (a, b) => a.state === b.state && JSON.stringify(a.attributes) === JSON.stringify(b.attributes);
    for (const [id, e] of newOnes) if (!this.antes.has(id) || !isEqual(this.antes.get(id), e)) this.mudou(e, this.antes.get(id) || null);
    for (const [id, e] of this.antes) if (!newOnes.has(id)) this.mudou(null, e);
    this.antes = newOnes;
  }

  /** Para a tela de quem administra. */
  publicItem() {
    const f = this.fonte();
    return {
      paises: countryCodes(), pais: (this.d.casa || {}).pais || "BR", celulares: Object.keys(this.onde).length > 0, lugares: this.lugares.map(({ id, nome: name, onde: where, lat, lon, raio: radius }) => ({ id, nome: name, onde: where || `${lat.toFixed(4)}, ${lon.toFixed(4)}`, lat, lon, raio: radius })), raios: RADII,
      tempo: {
        fonte: f, erro: this.erro, agora: this.recent ? { cond: this.tempo.agora.cond, temp: this.tempo.agora.temp } : null, dias: this.recent ? this.tempo.dias.length : 0,
        fontes: Object.entries(SOURCES).map(([id, x]) => ({ id, nome: x.nome, site: x.site, chaves: x.chaves || "", chave: this.d.chaves[id] ? `••••${this.d.chaves[id].slice(-4)}` : "" })),
      },
    };
  }
}

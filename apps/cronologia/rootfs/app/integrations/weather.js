// O tempo na agenda. A previsão vem do Home Assistant (a primeira weather.* que responde, como o Tempo do CorrerIA), por hora e por dia; os avisos
// de tempestade, do INMET, para a região que a casa escolheu, e os alertas da Defesa Civil, para a cidade. Desligado de início: sem nada ligado, o app não pergunta nada a ninguém. O que a tela
// mostra vai no índice da casa (home.index.tempo).
import { parseKind, occurrenceKey, awayOn } from "../services/kinds.js";
import { outsidePage } from "../services/outside-pages.js";
import addresses from "../tables/service-addresses.json" with { type: "json" };
import { ADDRESS, readAlerts } from "./civil-defense.js";
import { REGIONS, UnknownFormat, checkFeed, readNotices, noticeLink, noticeName, whenNotice, stateCodeOf } from "./inmet.js";
import { eventTime } from "../helpers/event-weather.js";
import { viaInternet } from "../helpers/calendar-services.js";
import { dayOf } from "../data/series.js";
import { apiVersion } from "../shared/api-versions.js";
import { addresses as domainsOf } from "../shared/key-domains.js";
import { toIsoDay } from "../shared/dates.js";
import { READ_EVERY, isNoticeTime, isQuiet, readEvery } from "../services/house-hours.js";

const MIN = 60000;
const HOUR = 60 * MIN;
const AGAIN = 5 * MIN; // falhou: pergunta de novo
const IS_VALID = 3 * HOUR; // a leitura de antes serve até aí
const SILENCE = 6 * HOUR; // sem uma leitura boa por tanto tempo, o Agora também diz
const SILENCE_CHANGED = HOUR; // a lista que mudou de formato não volta sozinha: diz antes
const [DAILY_FORECAST, PER_HOUR] = [1, 2]; // supported_features do weather
export const DOMAINS = domainsOf(ADDRESS, "inmet", "ibge"); // de quem é cada endereço da tabela service-addresses
let places = addresses.data;
/** Os endereços da tabela, já conferidos. */
export function useAddresses(data) {
  places = data;
}
const SOURCES = { inmet: "do INMET", defesa: "da Defesa Civil" };
const NAMES = { previsao: "Previsão do tempo", inmet: "Avisos do INMET", defesa: "Alertas da Defesa Civil" };

const pad = (n) => String(n).padStart(2, "0");
const num = (v) => (v == null || v === "" || !Number.isFinite(Number(v)) ? null : Number(v));
const dayOnly = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s);

/** A primeira previsão do tempo da casa que responde: {id, faz}, ou null. */
export function findTime(states) {
  const w = (states || [])
    .filter((s) => s && String(s.entity_id).startsWith("weather.") && !["unavailable", "unknown"].includes(s.state))
    .sort((a, b) => a.entity_id.localeCompare(b.entity_id))[0];
  return w ? { id: w.entity_id, faz: Number((w.attributes || {}).supported_features) || 0 } : null;
}

export class Weather {
  constructor({ store, log, home, url = process.env.INMET_URL || "", alertsUrl = process.env.CIVIL_DEFENSE_URL || "", ibgeUrl = process.env.IBGE_URL || "", buscar: fetchData = (...a) => fetch(...a) }) {
    Object.assign(this, { store, log, home, url, alertsUrl, ibgeUrl, buscar: fetchData });
    this.casa = null; // {id, faz}
    this.since = Date.now(); // desde quando o app está ligado, para a que nunca respondeu
    this.prev = { horas: [], dias: [] };
    this.avisos = [];
    this.alertas = { ibge: "", lista: [] }; // os da Defesa Civil, e a cidade deles
    this.municipios = new Map(); // estado: [{ibge, nome, regiao}]
    this.centros = new Map(); // cidade: {lat, lon}
    this.em = { previsao: 0, inmet: 0, defesa: 0 }; // a última leitura que deu certo
    this.de = { previsao: 0, inmet: 0, defesa: 0 }; // a última tentativa
    this.peso = {}; // quantos bytes cada lista tinha na última leitura
    this.dito = {};
    this.outroFormato = {}; // a que respondeu, mas de um jeito que não se sabe ler
  }

  opcoes() {
    const { tempo_on: timeOn, chuva_vespera: rainEve, inmet, defesa } = this.store.data.app;
    return { mostrar: timeOn === true, vespera: rainEve === true, regiao: inmet || "", cidade: defesa || null };
  }

  /** Os estados do Home Assistant, a cada leitura das pessoas (home.loadPeople). */
  estados(states) {
    const home = findTime(states);
    if ((home || {}).id !== (this.casa || {}).id) this.de.previsao = 0;
    this.casa = home;
  }

  /** Mudou nas Configurações: pergunta já. */
  mudou() {
    this.de = { previsao: 0, inmet: 0, defesa: 0 };
    this.home.changed();
    return this.tick();
  }

  /** Para a tela: se a casa tem previsão, ela (se ligada) e os avisos de perigo da região. */
  indice(now = Date.now()) {
    const { mostrar: show, vespera: eve, regiao: region, cidade: city } = this.opcoes();
    const since = (which) => this.em[which] || this.since;
    const stopPoint = (which) => ({ desde: since(which), ...(this.outroFormato[which] ? { mudou: true } : {}) });
    const silentOne = (which) => !!this.dito[which] && (!!this.outroFormato[which] || now - this.em[which] > IS_VALID) && stopPoint(which);
    const silent = [region && "inmet", city && "defesa"].filter((which) => which && this.dito[which] && now - since(which) > (this.outroFormato[which] ? SILENCE_CHANGED : SILENCE)).map((which) => ({ fonte: SOURCES[which], ...stopPoint(which) }));
    const notices = [...this.ofRegion(region, now), ...this.daCidade(city, now)].filter((a) => a.grau > 1).sort((a, b) => b.grau - a.grau || a.inicio - b.inicio);
    return {
      tem: !!this.casa,
      ...((show || eve) && this.recent(now) ? this.prev : {}),
      ...(region || city ? { avisos: notices.map(({ regioes: regions, ...a }) => a) } : {}),
      ...(region ? { mudo: silentOne("inmet") } : {}),
      ...(city ? { defesaMuda: silentOne("defesa") } : {}),
      ...(silent.length ? { silent } : {}),
      ...(region ? { leitura: (this.peso.inmet || 0) + ((city && this.peso.defesa) || 0) } : {}), // bytes de uma leitura dos avisos
    };
  }

  recent(now) {
    return !!this.casa && now - this.em.previsao < IS_VALID;
  }

  ofRegion(region, now) {
    return this.avisos.filter((a) => a.fim > now && a.regioes.includes(region)).sort((a, b) => b.grau - a.grau || a.inicio - b.inicio);
  }

  daCidade(city, now) {
    return city && this.alertas.ibge === city.ibge ? this.alertas.lista.filter((a) => a.fim > now) : [];
  }

  /** O tempo de um evento do calendário; null: o de outro tipo, a reunião pela internet e o dia em que ninguém está em casa. */
  ofEvent(raw, now = Date.now()) {
    if (parseKind(raw.description) || viaInternet(raw.location) || !this.recent(now) || awayOn(this.store.data.app.away, dayOf(raw.start))) return null;
    return eventTime(this.prev, raw, now);
  }

  /** A cada volta do relógio (20 s): lê o que está na hora de ler e manda o que está na hora de mandar. */
  async tick(now = Date.now()) {
    const { mostrar: show, vespera: eve, regiao: region, cidade: city } = this.opcoes();
    const hasRead = await Promise.all([
      (show || eve) && this.casa ? this.le("previsao", now, () => this.readForecast()) : false,
      region ? this.le("inmet", now, () => this.readInmet()) : false,
      city ? this.le("defesa", now, () => this.leDefesa(city)) : false,
    ]);
    if (hasRead.some(Boolean)) this.home.changed();
    if (eve) await this.notifiesEve(now);
    if (region) await this.notifiesDanger(region, now);
    if (city) await this.avisaDefesa(city, now);
  }

  /** De quanto em quanto pergunta: a previsão, de meia em meia hora; os avisos, a casa escolhe. */
  cada(which) {
    return (which === "previsao" ? READ_EVERY.base : readEvery(this.store.data.app.tempo_cada)) * MIN;
  }

  async le(which, now, read) {
    if (now - this.de[which] < (this.em[which] >= this.de[which] ? this.cada(which) : AGAIN)) return false;
    this.de[which] = now;
    try {
      await read();
      this.em[which] = now;
      this.dito[which] = "";
      this.outroFormato[which] = false;
    } catch (err) {
      if (this.dito[which] !== err.message) this.log.warn(`${NAMES[which]}: ${err.message}`);
      this.dito[which] = err.message;
      this.outroFormato[which] = err instanceof UnknownFormat;
    }
    return true;
  }

  async forecastOf(type) {
    const { id } = this.casa;
    const r = await this.home.ha.send({ type: "call_service", domain: "weather", service: "get_forecasts", service_data: { type }, target: { entity_id: id }, return_response: true });
    const itemList = (((r || {}).response || {})[id] || {}).forecast;
    return (Array.isArray(itemList) ? itemList : []).filter((x) => x && Number.isFinite(Date.parse(x.datetime)));
  }

  async readForecast() {
    const { faz: does } = this.casa;
    const [hourList, days] = await Promise.all([does & PER_HOUR ? this.forecastOf("hourly") : [], does & DAILY_FORECAST ? this.forecastOf("daily") : []]);
    const how = (x) => String(x.condition || "").slice(0, 30);
    this.prev = {
      horas: hourList.slice(0, 96).map((x) => [Math.floor(Date.parse(x.datetime) / HOUR) * HOUR, num(x.temperature), num(x.precipitation_probability), num(x.precipitation), how(x)]),
      dias: days.slice(0, 10).map((x) => [toIsoDay(new Date(x.datetime)), num(x.temperature), num(x.templow), num(x.precipitation_probability), num(x.precipitation), how(x)]),
    };
  }

  async readInmet() {
    const r = await this.buscar(this.url || places.inmet, { headers: { "user-agent": "CronologIA/1.0 (Home Assistant)" }, signal: AbortSignal.timeout(30000) });
    if (!r.ok) throw new Error(`o INMET respondeu ${r.status}`);
    const xml = await r.text();
    this.peso.inmet = Buffer.byteLength(xml);
    checkFeed(xml);
    this.avisos = readNotices(xml);
    if (!stateCodeOf(this.opcoes().regiao)) throw new UnknownFormat("a região escolhida saiu da lista: escolha outra em Integrações › Tempo");
  }

  async leDefesa({ ibge }) {
    const centro = await this.centroDe(ibge).catch(() => null); // sem ele, valem os alertas que trazem o código da cidade
    const r = await this.buscar(this.alertsUrl || places[ADDRESS], { headers: { "user-agent": "CronologIA/1.0" }, signal: AbortSignal.timeout(120000) });
    if (!r.ok) throw new Error(`a Defesa Civil respondeu ${r.status}`);
    this.alertas = { ibge, lista: await readAlerts(r.body, { ibge, points: [centro, this.home.posicao].filter(Boolean) }, (bytes) => (this.peso.defesa = bytes)) };
  }

  // ------------------------------------------------------------------ as cidades, do IBGE

  async ibge(path) {
    const r = await this.buscar(`${this.ibgeUrl || places.ibge}/${path}`, { signal: AbortSignal.timeout(20000) });
    if (!r.ok) throw new Error(`o IBGE respondeu ${r.status}`);
    return r.json();
  }

  /** As cidades de uma região do INMET: [{ibge, nome}]. */
  async cities(region) {
    const uf = stateCodeOf(region);
    if (!uf) return [];
    if (!this.municipios.has(uf)) {
      const itemList = await this.ibge(`${apiVersion("ibge_places")}/localidades/estados/${uf}/municipios?view=nivelado`);
      this.municipios.set(uf, itemList.map((m) => ({ ibge: String(m["municipio-id"]), nome: m["municipio-nome"], regiao: m["mesorregiao-nome"] })));
    }
    const soUma = REGIONS[uf].length === 2;
    // a cidade criada há pouco vem sem a região: aparece em todas as do estado
    return this.municipios.get(uf).filter((m) => soUma || !m.regiao || m.regiao === region).map(({ ibge, nome: name }) => ({ ibge, nome: name }));
  }

  /** O meio da cidade, para os alertas do estado todo, que só trazem o desenho da área. */
  async centroDe(ibge) {
    if (!this.centros.has(ibge)) {
      const [{ centroide }] = await this.ibge(`${apiVersion("ibge_maps")}/malhas/municipios/${ibge}/metadados`);
      this.centros.set(ibge, { lat: centroide.latitude, lon: centroide.longitude });
    }
    return this.centros.get(ibge);
  }

  // ------------------------------------------------------------------ os avisos no celular

  /** Na hora escolhida (às 18h, de início): a chuva dos compromissos de amanhã com hora, num aviso só para cada celular. */
  async notifiesEve(now) {
    const today = new Date(now);
    if (!isNoticeTime("chuva", this.store.data.app.chuva_hora, now) || !this.recent(now)) return;
    const { agenda: calendar } = this.home;
    const tomorrow = toIsoDay(new Date(today.getFullYear(), today.getMonth(), today.getDate() + 1));
    const byPhone = new Map();
    for (const cal of this.home.calState().keys()) {
      calendar.segue(cal);
      for (const raw of this.home.eventosDe(cal)) {
        if (dayOnly(raw.start) || dayOf(raw.start) !== tomorrow) continue;
        const t = this.ofEvent(raw, now);
        const key = `chuva|${occurrenceKey(cal, raw)}`;
        if (!t || !t.chove || this.store.wasSent(key, "on", now)) continue;
        const { celulares: phones } = calendar.whose(cal);
        this.store.markSent(key, "on", phones);
        for (const c of phones) byPhone.set(c, [...(byPhone.get(c) || []), { raw, t, key }]);
      }
    }
    const reached = new Map(); // a chuva de um compromisso: em quantos celulares chegou
    for (const [phone, itemList] of byPhone) {
      itemList.sort((a, b) => Date.parse(a.raw.start) - Date.parse(b.raw.start));
      const when = ({ t }) => (t.dia ? "no dia" : `às ${new Date(t.hora).getHours()}h`);
      const hm = ({ raw }) => `${pad(new Date(raw.start).getHours())}:${pad(new Date(raw.start).getMinutes())}`;
      const [one] = itemList;
      const local = String(one.raw.location || "").replace(/\s+/g, " ").trim().slice(0, 120);
      const title = itemList.length > 1 ? "🌧️ Chuva nos compromissos de amanhã" : `🌧️ Chuva amanhã${one.t.dia ? "" : ` ${when(one)}`}`;
      const message = itemList.length > 1 ? itemList.slice(0, 6).map((x) => `${hm(x)} ${x.raw.summary}: chuva ${when(x)}`).join("\n") : `${one.raw.summary}, às ${hm(one)}${local ? ` · ${local}` : ""}`;
      const n = await calendar.envia([phone], title, message, `cronologia-chuva-${tomorrow}`);
      for (const { key } of itemList) reached.set(key, (reached.get(key) || 0) + n);
    }
    for (const [key, n] of reached) this.store.received(key, n, "on", now);
  }

  /** Já é hora de tocar? O que demora mais de 3 horas espera o fim do Não avisar entre. */
  naHora(a, now) {
    const missing = a.inicio - now;
    return a.grau > 1 && missing <= 24 * HOUR && (missing <= 3 * HOUR || !isQuiet(this.home.naoAvisar(), now));
  }

  /** Este aviso já foi? O que ainda vale continua marcado (o que já foi sai da memória em 3 dias). */
  jaFoi(key, now) {
    const already = this.store.wasSent(key, "on", now) && this.store.data.sent[key];
    if (already && now - Date.parse(already.on) > 24 * HOUR) this.store.markSent(key, "on", []);
    return !!already;
  }

  /** O Perigo e o Grande Perigo da região, uma vez cada um, nos celulares de todos. */
  async notifiesDanger(region, now) {
    for (const a of this.ofRegion(region, now)) {
      const key = `inmet|${a.evento}|${a.grau}|${toIsoDay(new Date(a.fim))}`; // o INMET republica o mesmo aviso com outro número
      if (!this.naHora(a, now) || this.jaFoi(key, now)) continue;
      await this.plays(key, now, noticeName(a), `${whenNotice(a, now)}. ${a.texto} Fonte: INMET, ${region}.`, `cronologia-inmet-${a.id}`, noticeLink(a, outsidePage("inmet_page")));
    }
  }

  /** Os alertas altos e extremos da Defesa Civil. O que só prorroga outro que ainda vale não toca de novo. */
  async avisaDefesa(city, now) {
    const itemList = this.daCidade(city, now);
    const keyOf = (a) => `defesa|${a.id}`;
    for (const a of itemList) {
      if (!this.naHora(a, now) || this.jaFoi(keyOf(a), now)) continue;
      const prorroga = itemList.some((b) => b !== a && b.evento === a.evento && b.grau >= a.grau && b.fim >= a.inicio && this.store.data.sent[keyOf(b)]);
      if (prorroga) this.store.markSent(keyOf(a), "on", []);
      else await this.plays(keyOf(a), now, noticeName(a), `${whenNotice(a, now)}. ${a.texto} Fonte: ${a.quem}.`, `cronologia-defesa-${a.id}`, a.link);
    }
  }

  async plays(key, now, name, text, tag, link) {
    const phones = this.home.agenda.todos();
    this.store.markSent(key, "on", phones);
    const n = await this.home.agenda.envia(phones, `⚠️ ${name}`, text, tag, { ...(link ? { url: link, clickAction: link } : {}), group: "cronologia-tempo", channel: "Tempestade" });
    if (phones.length) this.store.received(key, n, "on", now);
  }
}

// O tempo na agenda. A previsão vem do Home Assistant (a primeira weather.* que responde, como o Tempo do CorrerIA), por hora e por dia; os avisos
// de tempestade, do INMET, para a região que a casa escolheu, e os alertas da Defesa Civil, para a cidade. Desligado de início: sem nada ligado, o app não pergunta nada a ninguém. O que a tela
// mostra vai no índice da casa (home.index.tempo).
import { parseKind, occurrenceKey, awayOn } from "../services/kinds.js";
import addresses from "../tables/service-addresses.json" with { type: "json" };
import { ADDRESS, readAlerts } from "./civil-defense.js";
import { REGIOES, UnknownFormat, checkFeed, lerAvisos, linkDoAviso, nomeDoAviso, quandoAviso, ufDe } from "./inmet.js";
import { pelaInternet, tempoDoEvento } from "../helpers/event-weather.js";
import { diaDe } from "../data/series.js";

const MIN = 60000;
const HORA = 60 * MIN;
const CADA = 30 * MIN; // de quanto em quanto pergunta; falhou, em 5 minutos
const VALE = 3 * HORA; // a leitura de antes serve até aí
const SILENCE = 6 * HORA; // sem uma leitura boa por tanto tempo, o Agora também diz
const SILENCE_CHANGED = HORA; // a lista que mudou de formato não volta sozinha: diz antes
const VESPERA = [18, 21]; // o aviso da véspera sai às 18h; o app desligado nessa hora ainda manda até as 21h
const ACORDADO = [7, 22]; // o aviso do INMET que ainda demora espera a manhã
const [DIARIA, POR_HORA] = [1, 2]; // supported_features do weather
export const INMET = process.env.INMET_URL || "https://apiprevmet3.inmet.gov.br/avisos/rss";
let alertsAddress = addresses.data[ADDRESS];
/** Os endereços da tabela, já conferidos. */
export function useAddresses(data) {
  alertsAddress = data[ADDRESS];
}
const IBGE = process.env.IBGE_URL || "https://servicodados.ibge.gov.br/api";
const FONTES = { inmet: "do INMET", defesa: "da Defesa Civil" };
const NOMES = { previsao: "Previsão do tempo", inmet: "Avisos do INMET", defesa: "Alertas da Defesa Civil" };

const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const num = (v) => (v == null || v === "" || !Number.isFinite(Number(v)) ? null : Number(v));
const soDia = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s);

/** A primeira previsão do tempo da casa que responde: {id, faz}, ou null. */
export function acharTempo(states) {
  const w = (states || [])
    .filter((s) => s && String(s.entity_id).startsWith("weather.") && !["unavailable", "unknown"].includes(s.state))
    .sort((a, b) => a.entity_id.localeCompare(b.entity_id))[0];
  return w ? { id: w.entity_id, faz: Number((w.attributes || {}).supported_features) || 0 } : null;
}

export class Tempo {
  constructor({ store, log, home, url = INMET, alertsUrl = process.env.CIVIL_DEFENSE_URL || "", ibgeUrl = IBGE, buscar = (...a) => fetch(...a) }) {
    Object.assign(this, { store, log, home, url, alertsUrl, ibgeUrl, buscar });
    this.casa = null; // {id, faz}
    this.since = Date.now(); // desde quando o app está ligado, para a que nunca respondeu
    this.prev = { horas: [], dias: [] };
    this.avisos = [];
    this.alertas = { ibge: "", lista: [] }; // os da Defesa Civil, e a cidade deles
    this.municipios = new Map(); // estado: [{ibge, nome, regiao}]
    this.centros = new Map(); // cidade: {lat, lon}
    this.em = { previsao: 0, inmet: 0, defesa: 0 }; // a última leitura que deu certo
    this.de = { previsao: 0, inmet: 0, defesa: 0 }; // a última tentativa
    this.dito = {};
    this.outroFormato = {}; // a que respondeu, mas de um jeito que não se sabe ler
  }

  opcoes() {
    const { tempo_on, chuva_vespera, inmet, defesa } = this.store.data.app;
    return { mostrar: tempo_on === true, vespera: chuva_vespera === true, regiao: inmet || "", cidade: defesa || null };
  }

  /** Os estados do Home Assistant, a cada leitura das pessoas (home.loadPeople). */
  estados(states) {
    const casa = acharTempo(states);
    if ((casa || {}).id !== (this.casa || {}).id) this.de.previsao = 0;
    this.casa = casa;
  }

  /** Mudou nas Configurações: pergunta já. */
  mudou() {
    this.de = { previsao: 0, inmet: 0, defesa: 0 };
    this.home.changed();
    return this.tick();
  }

  /** Para a tela: se a casa tem previsão, ela (se ligada) e os avisos de perigo da região. */
  indice(agora = Date.now()) {
    const { mostrar, vespera, regiao, cidade } = this.opcoes();
    const desde = (qual) => this.em[qual] || this.since;
    const parada = (qual) => ({ desde: desde(qual), ...(this.outroFormato[qual] ? { mudou: true } : {}) });
    const calada = (qual) => !!this.dito[qual] && (!!this.outroFormato[qual] || agora - this.em[qual] > VALE) && parada(qual);
    const silent = [regiao && "inmet", cidade && "defesa"].filter((qual) => qual && this.dito[qual] && agora - desde(qual) > (this.outroFormato[qual] ? SILENCE_CHANGED : SILENCE)).map((qual) => ({ fonte: FONTES[qual], ...parada(qual) }));
    const avisos = [...this.daRegiao(regiao, agora), ...this.daCidade(cidade, agora)].filter((a) => a.grau > 1).sort((a, b) => b.grau - a.grau || a.inicio - b.inicio);
    return {
      tem: !!this.casa,
      ...((mostrar || vespera) && this.fresca(agora) ? this.prev : {}),
      ...(regiao || cidade ? { avisos: avisos.map(({ regioes, ...a }) => a) } : {}),
      ...(regiao ? { mudo: calada("inmet") } : {}),
      ...(cidade ? { defesaMuda: calada("defesa") } : {}),
      ...(silent.length ? { silent } : {}),
    };
  }

  fresca(agora) {
    return !!this.casa && agora - this.em.previsao < VALE;
  }

  daRegiao(regiao, agora) {
    return this.avisos.filter((a) => a.fim > agora && a.regioes.includes(regiao)).sort((a, b) => b.grau - a.grau || a.inicio - b.inicio);
  }

  daCidade(cidade, agora) {
    return cidade && this.alertas.ibge === cidade.ibge ? this.alertas.lista.filter((a) => a.fim > agora) : [];
  }

  /** O tempo de um evento do calendário; null: o de outro tipo, a reunião pela internet e o dia em que ninguém está em casa. */
  doEvento(raw, agora = Date.now()) {
    if (parseKind(raw.description) || pelaInternet(raw.location) || !this.fresca(agora) || awayOn(this.store.data.app.away, diaDe(raw.start))) return null;
    return tempoDoEvento(this.prev, raw, agora);
  }

  /** A cada volta do relógio (20 s): lê o que está na hora de ler e manda o que está na hora de mandar. */
  async tick(agora = Date.now()) {
    const { mostrar, vespera, regiao, cidade } = this.opcoes();
    const leu = await Promise.all([
      (mostrar || vespera) && this.casa ? this.le("previsao", agora, () => this.lePrevisao()) : false,
      regiao ? this.le("inmet", agora, () => this.leInmet()) : false,
      cidade ? this.le("defesa", agora, () => this.leDefesa(cidade)) : false,
    ]);
    if (leu.some(Boolean)) this.home.changed();
    if (vespera) await this.avisaVespera(agora);
    if (regiao) await this.avisaPerigo(regiao, agora);
    if (cidade) await this.avisaDefesa(cidade, agora);
  }

  async le(qual, agora, ler) {
    if (agora - this.de[qual] < (this.em[qual] >= this.de[qual] ? CADA : 5 * MIN)) return false;
    this.de[qual] = agora;
    try {
      await ler();
      this.em[qual] = agora;
      this.dito[qual] = "";
      this.outroFormato[qual] = false;
    } catch (err) {
      if (this.dito[qual] !== err.message) this.log.warn(`${NOMES[qual]}: ${err.message}`);
      this.dito[qual] = err.message;
      this.outroFormato[qual] = err instanceof UnknownFormat;
    }
    return true;
  }

  async previsaoDe(type) {
    const { id } = this.casa;
    const r = await this.home.ha.send({ type: "call_service", domain: "weather", service: "get_forecasts", service_data: { type }, target: { entity_id: id }, return_response: true });
    const lista = (((r || {}).response || {})[id] || {}).forecast;
    return (Array.isArray(lista) ? lista : []).filter((x) => x && Number.isFinite(Date.parse(x.datetime)));
  }

  async lePrevisao() {
    const { faz } = this.casa;
    const [horas, dias] = await Promise.all([faz & POR_HORA ? this.previsaoDe("hourly") : [], faz & DIARIA ? this.previsaoDe("daily") : []]);
    const como = (x) => String(x.condition || "").slice(0, 30);
    this.prev = {
      horas: horas.slice(0, 96).map((x) => [Math.floor(Date.parse(x.datetime) / HORA) * HORA, num(x.temperature), num(x.precipitation_probability), num(x.precipitation), como(x)]),
      dias: dias.slice(0, 10).map((x) => [ymd(new Date(x.datetime)), num(x.temperature), num(x.templow), num(x.precipitation_probability), num(x.precipitation), como(x)]),
    };
  }

  async leInmet() {
    const r = await this.buscar(this.url, { headers: { "user-agent": "CronologIA/1.0 (Home Assistant)" }, signal: AbortSignal.timeout(30000) });
    if (!r.ok) throw new Error(`o INMET respondeu ${r.status}`);
    const xml = await r.text();
    checkFeed(xml);
    this.avisos = lerAvisos(xml);
  }

  async leDefesa({ ibge }) {
    const centro = await this.centroDe(ibge).catch(() => null); // sem ele, valem os alertas que trazem o código da cidade
    const r = await this.buscar(this.alertsUrl || alertsAddress, { headers: { "user-agent": "CronologIA/1.0" }, signal: AbortSignal.timeout(120000) });
    if (!r.ok) throw new Error(`a Defesa Civil respondeu ${r.status}`);
    this.alertas = { ibge, lista: await readAlerts(r.body, { ibge, points: [centro, this.home.posicao].filter(Boolean) }) };
  }

  // ------------------------------------------------------------------ as cidades, do IBGE

  async ibge(caminho) {
    const r = await this.buscar(`${this.ibgeUrl}/${caminho}`, { signal: AbortSignal.timeout(20000) });
    if (!r.ok) throw new Error(`o IBGE respondeu ${r.status}`);
    return r.json();
  }

  /** As cidades de uma região do INMET: [{ibge, nome}]. */
  async cidades(regiao) {
    const uf = ufDe(regiao);
    if (!uf) return [];
    if (!this.municipios.has(uf)) {
      const lista = await this.ibge(`v1/localidades/estados/${uf}/municipios?view=nivelado`);
      this.municipios.set(uf, lista.map((m) => ({ ibge: String(m["municipio-id"]), nome: m["municipio-nome"], regiao: m["mesorregiao-nome"] })));
    }
    const soUma = REGIOES[uf].length === 2;
    // a cidade criada há pouco vem sem a região: aparece em todas as do estado
    return this.municipios.get(uf).filter((m) => soUma || !m.regiao || m.regiao === regiao).map(({ ibge, nome }) => ({ ibge, nome }));
  }

  /** O meio da cidade, para os alertas do estado todo, que só trazem o desenho da área. */
  async centroDe(ibge) {
    if (!this.centros.has(ibge)) {
      const [{ centroide }] = await this.ibge(`v3/malhas/municipios/${ibge}/metadados`);
      this.centros.set(ibge, { lat: centroide.latitude, lon: centroide.longitude });
    }
    return this.centros.get(ibge);
  }

  // ------------------------------------------------------------------ os avisos no celular

  /** Às 18h: a chuva dos compromissos de amanhã com hora, num aviso só para cada celular. */
  async avisaVespera(agora) {
    const hoje = new Date(agora);
    if (hoje.getHours() < VESPERA[0] || hoje.getHours() >= VESPERA[1] || !this.fresca(agora)) return;
    const { agenda } = this.home;
    const amanha = ymd(new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() + 1));
    const porCelular = new Map();
    for (const cal of this.home.calState().keys()) {
      agenda.segue(cal);
      for (const raw of this.home.eventosDe(cal)) {
        if (soDia(raw.start) || diaDe(raw.start) !== amanha) continue;
        const t = this.doEvento(raw, agora);
        const chave = `chuva|${occurrenceKey(cal, raw)}`;
        if (!t || !t.chove || this.store.data.sent[chave]) continue;
        const { celulares } = agenda.deQuem(cal);
        this.store.markSent(chave, "on", celulares);
        for (const c of celulares) porCelular.set(c, [...(porCelular.get(c) || []), { raw, t }]);
      }
    }
    for (const [celular, lista] of porCelular) {
      lista.sort((a, b) => Date.parse(a.raw.start) - Date.parse(b.raw.start));
      const quando = ({ t }) => (t.dia ? "no dia" : `às ${new Date(t.hora).getHours()}h`);
      const hm = ({ raw }) => `${pad(new Date(raw.start).getHours())}:${pad(new Date(raw.start).getMinutes())}`;
      const [um] = lista;
      const local = String(um.raw.location || "").replace(/\s+/g, " ").trim().slice(0, 120);
      const title = lista.length > 1 ? "🌧️ Chuva nos compromissos de amanhã" : `🌧️ Chuva amanhã${um.t.dia ? "" : ` ${quando(um)}`}`;
      const message = lista.length > 1 ? lista.slice(0, 6).map((x) => `${hm(x)} ${x.raw.summary}: chuva ${quando(x)}`).join("\n") : `${um.raw.summary}, às ${hm(um)}${local ? ` · ${local}` : ""}`;
      await agenda.envia([celular], title, message, `cronologia-chuva-${amanha}`);
    }
  }

  /** Já é hora de tocar? O que demora mais de 3 horas espera a manhã. */
  naHora(a, agora) {
    const [falta, h] = [a.inicio - agora, new Date(agora).getHours()];
    return a.grau > 1 && falta <= 24 * HORA && (falta <= 3 * HORA || (h >= ACORDADO[0] && h < ACORDADO[1]));
  }

  /** Este aviso já foi? O que ainda vale continua marcado (o que já foi sai da memória em 3 dias). */
  jaFoi(chave, agora) {
    const ja = this.store.data.sent[chave];
    if (ja && agora - Date.parse(ja.on) > 24 * HORA) this.store.markSent(chave, "on", []);
    return !!ja;
  }

  /** O Perigo e o Grande Perigo da região, uma vez cada um, nos celulares de todos. */
  async avisaPerigo(regiao, agora) {
    for (const a of this.daRegiao(regiao, agora)) {
      const chave = `inmet|${a.evento}|${a.grau}|${ymd(new Date(a.fim))}`; // o INMET republica o mesmo aviso com outro número
      if (!this.naHora(a, agora) || this.jaFoi(chave, agora)) continue;
      await this.toca(chave, nomeDoAviso(a), `${quandoAviso(a, agora)}. ${a.texto} Fonte: INMET, ${regiao}.`, `cronologia-inmet-${a.id}`, linkDoAviso(a));
    }
  }

  /** Os alertas altos e extremos da Defesa Civil. O que só prorroga outro que ainda vale não toca de novo. */
  async avisaDefesa(cidade, agora) {
    const lista = this.daCidade(cidade, agora);
    const chaveDe = (a) => `defesa|${a.id}`;
    for (const a of lista) {
      if (!this.naHora(a, agora) || this.jaFoi(chaveDe(a), agora)) continue;
      const prorroga = lista.some((b) => b !== a && b.evento === a.evento && b.grau >= a.grau && b.fim >= a.inicio && this.store.data.sent[chaveDe(b)]);
      if (prorroga) this.store.markSent(chaveDe(a), "on", []);
      else await this.toca(chaveDe(a), nomeDoAviso(a), `${quandoAviso(a, agora)}. ${a.texto} Fonte: ${a.quem}.`, `cronologia-defesa-${a.id}`, a.link);
    }
  }

  async toca(chave, nome, texto, tag, link) {
    const celulares = this.home.agenda.todos();
    this.store.markSent(chave, "on", celulares);
    await this.home.agenda.envia(celulares, `⚠️ ${nome}`, texto, tag, { ...(link ? { url: link, clickAction: link } : {}), group: "cronologia-tempo", channel: "Tempestade" });
  }
}

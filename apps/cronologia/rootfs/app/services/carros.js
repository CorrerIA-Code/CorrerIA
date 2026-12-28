// Os carros da casa (store.data.carros): as leituras do painel, digitadas ou do sensor de quilômetros do Home Assistant, e as manutenções que mudam
// de dia quando o carro anda mais ou menos. As contas ficam em carro-regras.js.
import { novoId } from "./documentos-regras.js";
import { acharCarro, comLeitura, hodometros, idadeDaLeitura, kmDoEstado, kmNoDia, limpaCarros, limpaSaidos, MAX_CARROS, ondePor, peloTempo, proximaVez, ritmo, ultimaLeitura, VELHA } from "./carro-regras.js";
import { cadaLabel, foldText, movedTo, ymdOf } from "./kinds.js";

const F_UPDATE = 4; // o calendário deixa mudar um evento
const DE_NOVO = 60 * 60000;
const ESPERA = 60000; // o calendário leva um instante para contar que o evento mudou

export class Carros {
  constructor({ ha, store, log, home }) {
    Object.assign(this, { ha, store, log, home });
    this.lido = 0;
    this.movi = new Map(); // o dia de antes de cada uma que o app acabou de mudar: {era, em}
    this.antes = new Map(); // o posto de antes de cada Feito, para o Desfazer dele
    this.fila = Promise.resolve();
  }

  ligado() {
    return this.store.data.app.carros_on === true;
  }

  get todos() {
    return this.store.data.carros;
  }

  de(id) {
    const c = this.todos.find((x) => x.id === id);
    if (!c) throw new Error("Esse carro já não está na lista.");
    return c;
  }

  guarda(lista) {
    this.store.data.carros = limpaCarros(lista);
    this.store.save();
    this.home.changed();
  }

  // ---------------------------------------------------------------- o cadastro

  /** Um carro novo ou mudado: {id?, nome, sensor, por_mes, km?}; km: o do painel hoje. Devolve o carro. */
  async salva(v, agora = Date.now()) {
    const nome = String((v && v.nome) || "").replace(/[\s;:]+/g, " ").trim().slice(0, 40);
    if (!nome) throw new Error("Escreva o nome do carro.");
    const era = v.id ? this.de(v.id) : null;
    const igual = acharCarro(this.todos.map((c) => ({ nome: c.nome, id: c.id })), nome);
    if (igual && igual.id !== v.id) throw new Error(`Já existe um carro com o nome ${igual.nome}.`);
    if (!era && this.todos.length >= MAX_CARROS) throw new Error(`Cabem até ${MAX_CARROS} carros.`);
    const c = { id: era ? era.id : novoId(), leituras: [], ...era, nome, sensor: String(v.sensor || ""), por_mes: v.por_mes || (era && era.por_mes) };
    // quem já se chamou assim deixa o nome para este; e este guarda o de antes, que está escrito nas manutenções
    if (era && foldText(era.nome) !== foldText(nome)) c.antes = [era.nome, ...(era.antes || [])];
    if (v.km !== undefined && v.km !== "" && v.km !== null) c.leituras = comLeitura(c, { em: ymdOf(new Date(agora)), km: v.km }, ymdOf(new Date(agora)));
    this.guarda(era ? this.todos.map((x) => (x.id === c.id ? c : x)) : [...this.todos, c]);
    if (c.sensor) await this.tick(agora, true).catch((err) => this.log.warn(`Quilômetros do carro: ${err.message}`));
    await this.acerta(agora);
    return this.de(c.id);
  }

  /** Os que saíram nos últimos 30 dias, com as leituras: o Desfazer da tela e o do «Vendeu?» do InventarIA. */
  saidos(agora = Date.now()) {
    return limpaSaidos(this.store.data.carros_saidos, agora);
  }

  apaga(id, agora = Date.now()) {
    const c = this.de(id);
    this.store.data.carros_saidos = limpaSaidos([...this.saidos(agora), { ...c, saiu: new Date(agora).toISOString(), pos: this.todos.indexOf(c) }], agora);
    this.guarda(this.todos.filter((x) => x !== c));
    return c;
  }

  volta(id, agora = Date.now()) {
    const l = this.saidos(agora);
    const s = l.find((x) => x.id === id);
    if (!s || this.todos.some((x) => x.id === id)) throw new Error("Não dá mais para desfazer.");
    const igual = acharCarro(this.todos, s.nome);
    if (igual) throw new Error(`Já existe um carro com o nome ${igual.nome}.`);
    if (this.todos.length >= MAX_CARROS) throw new Error(`Cabem até ${MAX_CARROS} carros.`);
    this.store.data.carros_saidos = l.filter((x) => x !== s);
    this.guarda([...this.todos.slice(0, s.pos), s, ...this.todos.slice(s.pos)]);
    return this.de(id);
  }

  // ---------------------------------------------------------------- as leituras

  /** Uma leitura do painel; devolve {leitura, mudaram: [{nome, dia}]}. */
  async anota(id, { km, em }, agora = Date.now()) {
    const c = this.de(id);
    const hoje = ymdOf(new Date(agora));
    c.leituras = comLeitura(c, { em: em || hoje, km }, hoje);
    this.guarda(this.todos);
    return { leitura: this.de(id).leituras.find((l) => l.em === (em || hoje)), mudaram: await this.acerta(agora) };
  }

  async tira(id, em, agora = Date.now()) {
    const c = this.de(id);
    const l = c.leituras.find((x) => x.em === em);
    if (!l) throw new Error("Essa leitura já não está na lista.");
    c.leituras = c.leituras.filter((x) => x !== l);
    this.guarda(this.todos);
    await this.acerta(agora);
    return l;
  }

  /** Os sensores do Home Assistant que marcam o total de quilômetros. */
  async sensores() {
    return hodometros(await this.ha.send({ type: "get_states" }));
  }

  /** De hora em hora: o número do carro ligado ao Home Assistant (um por dia) e o dia das manutenções. */
  async tick(agora = Date.now(), ja = false) {
    const fora = this.saidos(agora);
    if (fora.length !== (this.store.data.carros_saidos || []).length) {
      this.store.data.carros_saidos = fora; // passaram dos 30 dias
      this.store.save();
    }
    if (!this.ligado() || !this.todos.length) return void (this.lido = 0);
    if (!ja && agora - this.lido < DE_NOVO) return;
    this.lido = agora;
    const com = this.todos.filter((c) => c.sensor);
    if (com.length) {
      const estados = new Map(((await this.ha.send({ type: "get_states" })) || []).map((s) => [s.entity_id, s]));
      const hoje = ymdOf(new Date(agora));
      let mudou = false;
      for (const c of com) {
        const km = kmDoEstado(estados.get(c.sensor));
        const era = ultimaLeitura(c);
        if (km === null || (era && era.km === km && era.em !== hoje && idadeDaLeitura(c, hoje) < VELHA) || (era && era.em === hoje && era.km >= km)) continue;
        try {
          c.leituras = comLeitura(c, { em: hoje, km, de: "carro" }, hoje);
          mudou = true;
        } catch (err) {
          this.log.warn(`Quilômetros do carro: o sensor marcou menos que antes (${err.message})`);
        }
      }
      if (mudou) this.guarda(this.todos);
    }
    if (!ja) await this.acerta(agora);
  }

  // ---------------------------------------------------------------- as manutenções

  /** A próxima vez de uma manutenção, pelas duas contas (carro-regras.js, proximaVez). */
  conta(k, { cal, uid, start }, agora = Date.now()) {
    return proximaVez(k, this.ligado() ? this.todos : [], { tempo: peloTempo(k, start, this.store.data.carros_dia[`${cal}|${uid}`]), hoje: ymdOf(new Date(agora)) });
  }

  /**
   * A manutenção feita (ou pulada) no dia `feita`: os quilômetros dela e o dia da próxima. km: o do painel, dito na hora; sem ele, a
   * conta do app para esse dia.
   */
  feita(k, km, feita, agora = Date.now()) {
    if (!k.km) return {};
    const c = acharCarro(this.todos, k.carro);
    if (!c) return { kmFeita: null }; // o carro saiu da lista: só o tempo conta
    const em = ymdOf(feita);
    const hoje = ymdOf(new Date(agora));
    if (this.ligado() && km !== undefined && km !== null && km !== "") {
      c.leituras = comLeitura(c, { em, km }, hoje);
      this.guarda(this.todos);
    }
    return { kmFeita: kmNoDia(c, em) };
  }

  /** O dia da próxima, depois do Feito: o que o tempo diz ou, antes dele, o dos quilômetros. */
  proxima(k, tempo, agora = Date.now()) {
    return proximaVez(k, this.ligado() ? this.todos : [], { tempo, hoje: ymdOf(new Date(agora)) }).dia;
  }

  /** O evento da próxima vez (o maintDone ou o maintSkip), no dia certo. pulada: a última vez não mudou, e o dia pelo tempo fica guardado. */
  leva(cal, raw, k, event, pulada = false, agora = Date.now()) {
    if (!k.km || !this.ligado()) return event;
    const tempo = event.start.slice(0, 10);
    const dia = this.proxima(k, tempo, agora);
    const chave = `${cal}|${raw.uid}`;
    this.antes.set(chave, this.store.data.carros_dia[chave] || "");
    this.store.data.carros_dia[chave] = `${dia}${pulada ? `@${tempo}` : ""}`;
    this.store.save();
    this.movi.set(chave, { era: String(raw.start).slice(0, 10), em: Date.now() });
    const [y, m, d] = dia.split("-").map(Number);
    return dia === tempo ? event : movedTo(raw, new Date(y, m - 1, d), event.description);
  }

  /** O Desfazer do Feito (ou o calendário que não deixou mudar): o posto de antes, com o evento onde estava. */
  desfaz(cal, uid) {
    const chave = `${cal}|${uid}`;
    if (!this.antes.has(chave)) return;
    const era = this.antes.get(chave);
    this.antes.delete(chave);
    this.movi.delete(chave);
    if (era) this.store.data.carros_dia[chave] = era;
    else delete this.store.data.carros_dia[chave];
    this.store.save();
  }

  /** A manutenção vista pela primeira vez: guarda o dia dela, para depois saber se quem mudou foi a pessoa. */
  viu({ cal, uid, start }) {
    const dias = this.store.data.carros_dia;
    if (!this.ligado() || dias[`${cal}|${uid}`]) return;
    dias[`${cal}|${uid}`] = String(start).slice(0, 10);
    this.store.save();
  }

  /** O calendário ainda conta o dia de antes do que o app acabou de mudar. */
  atrasado(chave, start) {
    const m = this.movi.get(chave);
    if (m && m.era === String(start).slice(0, 10) && Date.now() - m.em < ESPERA) return true;
    this.movi.delete(chave);
    return false;
  }

  /** Espera o calendário contar o que mudou, no máximo 3 segundos: a leitura seguinte já parte do dia certo. */
  async _contou() {
    for (let i = 0; i < 30; i++) {
      if (![...this.home.occurrences()].some(({ cal, raw }) => this.atrasado(`${cal}|${raw.uid}`, raw.start))) return;
      await new Promise((ok) => setTimeout(ok, 100));
    }
  }

  /** Uma de cada vez: leva cada manutenção com quilômetros para o dia certo; devolve as que mudaram: [{nome, dia}]. */
  acerta(agora = Date.now()) {
    const vez = this.fila.then(() => this._acerta(agora));
    this.fila = vez.catch(() => {});
    return vez;
  }

  async _acerta(agora) {
    const { home, store } = this;
    if (!this.ligado() || home.quieto || home.trocas.pendente) return [];
    const hoje = ymdOf(new Date(agora));
    const mudaram = [];
    const postos = { ...store.data.carros_dia };
    for (const { cal, raw, k } of [...home.occurrences()]) {
      if (k.kind !== "manutencao" || !k.km || raw.rrule) continue;
      const chave = `${cal}|${raw.uid}`;
      if (this.atrasado(chave, raw.start)) continue;
      const { dia, posto } = ondePor(k, this.todos, raw.start, store.data.carros_dia[chave] || "", hoje);
      postos[chave] = posto;
      if (!dia || !(home.features(cal) & F_UPDATE)) continue;
      const [y, m, d] = dia.split("-").map(Number);
      try {
        home.lastMove = Date.now();
        const era = String(raw.start).slice(0, 10);
        await home.moveRaw(cal, raw, movedTo(raw, new Date(y, m - 1, d), raw.description || ""));
        this.movi.set(chave, { era, em: Date.now() });
        home.refreshCalendar(cal);
        mudaram.push({ nome: raw.summary || "", dia });
        this.log.info(`Manutenção pelos quilômetros: ${raw.summary} passou para ${dia}`);
      } catch (err) {
        delete postos[chave];
        this.log.warn(`Manutenção pelos quilômetros: ${raw.summary}: ${err.message}`);
      }
    }
    if (JSON.stringify(postos) !== JSON.stringify(store.data.carros_dia)) {
      store.data.carros_dia = postos;
      store.save();
    }
    if (mudaram.length) {
      home.changed();
      await this._contou();
    }
    return mudaram;
  }

  // ---------------------------------------------------------------- o que sai daqui

  /** O pedaço do índice da casa; null com a opção desligada. pede: a leitura é velha e uma manutenção conta com ela. */
  indice(maint = [], agora = Date.now()) {
    if (!this.ligado()) return null;
    const hoje = ymdOf(new Date(agora));
    const usados = new Set(maint.map((m) => m.carro && acharCarro(this.todos, m.carro)).filter(Boolean).map((c) => c.id));
    return this.todos.map((c) => {
      const u = ultimaLeitura(c);
      const r = ritmo(c);
      const idade = idadeDaLeitura(c, hoje);
      return {
        ...c,
        leituras: c.leituras.slice(-60),
        km: u ? u.km : null,
        em: u ? u.em : null,
        porMes: r.porMes,
        medido: r.medido,
        pede: usados.has(c.id) && (idade === null || idade >= VELHA),
      };
    });
  }

  /** Para os outros apps (integracao.json): cada carro e as manutenções dele. */
  publico(maint = []) {
    if (!this.ligado()) return [];
    return this.todos.map((c) => {
      const u = ultimaLeitura(c);
      const dele = maint.filter((m) => m.km && (acharCarro(this.todos, m.carro) || {}).id === c.id);
      return {
        nome: c.nome,
        nomes: [c.nome, ...(c.antes || [])],
        km: u ? u.km : null,
        em: u ? u.em : null,
        por_mes: ritmo(c).porMes,
        medido: ritmo(c).medido,
        manutencoes: dele.map((m) => ({ nome: m.summary, data: m.due, por: m.por || "tempo", cada_km: m.km, limite_km: m.limite ?? null, cada: cadaLabel(m) })),
      };
    });
  }
}


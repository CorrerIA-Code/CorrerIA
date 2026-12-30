// Os calendários e os eventos deles, para todas as ferramentas (achar, ler e reconhecer um evento), e as ferramentas dos calendários e das férias.
import { parseKind, occurrenceKey, KINDS, foldText, everyLabel, eachLabel, isoWithOffset, cleanAway, personCalendar } from "../services/kinds.js";
import { beforeText, jaAvisa } from "../services/notify-before.js";
import { arriveText } from "../services/leave-time.js";
import { timeText } from "../helpers/event-weather.js";
import { COLORS } from "../data/store.js";
import { DAY, WEEKDAY, F, error, ymd, startOfDay, addDays, isDay, msOf, hm, dm, row, money, plural, parseDay, repeatText, partsId, whenMs, model } from "./tool-values.js";

export const CalendarTools = (Base) => class extends Base {
  /** O como_se_faz de um item, para as leituras: {} sem nenhuma folha. */
  _como(x) {
    const f = this.home.como && x.uid ? this.home.como.ofEvent(x.cal, x.uid) : null;
    return f ? { como_se_faz: f.titulo } : {};
  }

  /** Every calendar of Home Assistant: name (as renamed here), what it allows, hidden or out. */
  calendarios() {
    const prefs = this.store.data.calendars || {};
    return [...this.calStates()]
      .filter(([, st]) => st)
      .map(([id, st]) => {
        const p = prefs[id] || {};
        const f = Number((st.attributes && st.attributes.supported_features) || 0);
        return { id, nome: p.name || (st.attributes && st.attributes.friendly_name) || id, cria: !!(f & F.CREATE), apaga: !!(f & F.DELETE), edita: !!(f & F.UPDATE), oculto: !!p.hidden, fora: st.state === "unavailable" };
      })
      .sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
  }

  /** The calendar of Novo: the one chosen in Opções, else one that lets edit and delete later (the same rule as the screen). */
  padrao() {
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const pref = this.store.data.app.default_calendar;
    const vis = w.filter((c) => !c.oculto);
    return w.find((c) => c.id === pref) || vis.find((c) => c.edita && c.apaga) || vis.find((c) => c.apaga) || vis[0] || w[0] || null;
  }

  /** The calendar of a person (chosen in Mais › Avisos › Pessoas e pets, or the one with the name). */
  ofPerson(name) {
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const pc = personCalendar(name, this.store.data.app.people || {}, w.map((c) => ({ id: c.id, name: c.nome })));
    if (!pc) throw error(`${name} não tem calendário (escolha em Mais › Família › Pessoas e pets) ou mande calendario. Os que aceitam compromissos novos: ${w.map((c) => `${c.nome} (${c.id})`).join(", ") || "nenhum"}.`);
    return w.find((c) => c.id === pc.id);
  }

  /** A calendar for a model: one named like it (Remédios, Casa…), else the default one. */
  ofModel(kind) {
    const w = this.calendarios().filter((c) => c.cria && !c.fora);
    const re = { remedio: /rem[eé]dio|medica|sa[uú]de/i, conta: /conta|finan|pagar|boleto/i, rotina: /casa|lar|rotina|tarefa/i, manutencao: /manuten|casa|lar/i }[kind];
    return w.find((c) => re.test(c.nome) && c.edita) || this.padrao();
  }

  /** A calendar by id or name; `cria`: it must take new events. */
  calendario(v, creates = false) {
    const all = this.calendarios().filter((c) => !c.fora);
    const n = foldText(v);
    const c = all.find((x) => x.id === String(v).trim()) || all.find((x) => foldText(x.nome) === n) || all.find((x) => n && foldText(x.nome).includes(n));
    const ok = all.filter((x) => x.cria);
    const names = (creates ? ok : all).map((x) => `${x.nome} (${x.id})`).join(", ") || "nenhum";
    if (!c) throw error(`Calendário não encontrado: ${v}. ${creates ? "Os que aceitam compromissos novos" : "Os calendários"}: ${names}.`);
    if (creates && !c.cria) throw error(`O calendário ${c.nome} não aceita compromissos novos. Os que aceitam: ${ok.map((x) => `${x.nome} (${x.id})`).join(", ") || "nenhum"}.`);
    return c;
  }

  /** The events of the calendars (the visible ones, or one) overlapping [de, ate], sorted. */
  async eventos(src, until, cal = null) {
    const seenItems = cal ? [cal] : this.calendarios().filter((c) => !c.oculto);
    const cals = cal ? seenItems : seenItems.filter((c) => !c.fora);
    const t0 = startOfDay(src).getTime();
    const t1 = addDays(until, 1).getTime();
    const start = isoWithOffset(new Date(t0));
    const end = isoWithOffset(new Date(t1));
    // O calendário fora do ar no Home Assistant também é dito: sem os eventos dele, a resposta parecia completa
    const failures = seenItems.filter((c) => !cals.includes(c)).map((c) => c.nome);
    const out = [];
    await Promise.all(
      cals.map(async (c) => {
        try {
          for (const e of await this.fetchEvents(c.id, start, end)) {
            const s = msOf(e.start);
            const f = msOf(e.end) || s;
            if (Number.isFinite(s) && s < t1 && Math.max(f, s + 1) > t0) out.push({ cal: c, e, s, f });
          }
        } catch {
          failures.push(c.nome);
        }
      }),
    );
    out.sort((a, b) => a.s - b.s || String(a.e.summary).localeCompare(String(b.e.summary), "pt-BR"));
    return { lista: out, falhas: failures.sort() };
  }

  /** One event as the AI reads it. */
  /** De quem é cada calendário (a pessoa dele, como no De quem do Adicionar): {calendar.x → nome}. */
  donos(now = new Date()) {
    const prefs = this.store.data.app.people || {};
    const w = this.calendarios().filter((c) => c.cria && !c.fora).map((c) => ({ id: c.id, name: c.nome }));
    const m = new Map();
    for (const p of this.index(now).people || []) {
      if (p.pet) continue;
      const pc = personCalendar(p.name, prefs, w);
      if (pc && !m.has(pc.id)) m.set(pc.id, p.name);
    }
    return m;
  }

  evento({ cal, e, s, f }, withCalendar = true, owners = null) {
    const k = parseKind(e.description);
    const out = { id: occurrenceKey(cal.id, e), titulo: e.summary || "(sem título)", data: ymd(new Date(s)) };
    // De quem é (a pessoa do calendário); sem pessoa, da casa
    if (owners) out.de = owners.get(cal.id) || "casa";
    if (isDay(e.start)) {
      out.dia_todo = true;
      const last = ymd(addDays(new Date(f), -1));
      if (last > out.data) out.ate = last;
    } else {
      out.inicio = hm(new Date(s));
      out.fim = hm(new Date(f));
      if (ymd(new Date(f - 1)) > out.data) out.termina = ymd(new Date(f - 1));
    }
    if (withCalendar) out.calendario = cal.nome;
    if (e.location) out.local = row(e.location, 200);
    if (k) {
      out.modelo = model(k);
      Object.assign(out, this._whoDoes(k.reveza ? this.home.quemFaz(cal.id, e, k) : k.who, k.reveza));
      if (k.dose) out.dose = k.dose;
      if (k.alto) out.tocar_no_silencioso = true;
      if (k.value != null) out.valor = k.value;
      if (k.points) out.pontos = k.points;
      if (k.kind === "manutencao") out.a_cada = eachLabel(k).replace("\u00a0", " ");
      if (k.after) out.volta = `${everyLabel(k.after)} depois de feita`;
      Object.assign(out, this._como({ cal: cal.id, uid: e.uid }));
      if (k.notes) out.notas = row(k.notes, 300);
    } else {
      if (e.description) out.notas = row(e.description, 300);
      const a = this.home.agenda && e.uid ? this.home.agenda.ofEvent(cal.id, e) : null;
      if (a) out.avisa = beforeText(a.min);
      const leaves = this.home.sair && e.uid && this.home.sair.isEnabled() ? this.home.sair.ofEvent(cal.id, e) : null;
      if (leaves) out.avisa_hora_de_sair = `para chegar ${arriveText(leaves.min)}`;
      const duration = this.home.tempo && this.home.tempo.opcoes().mostrar ? timeText(this.home.tempo.ofEvent(e)) : ""; // o aviso de chuva também lê a previsão, e a tela não a mostra
      if (duration) out.tempo = duration;
    }
    if (e.rrule) out.repete = repeatText(e.rrule);
    return out;
  }

  /** "Dentista · 13/11/2026 (sexta) 15:00–16:00 · Pessoal · toda semana". */
  eventRow(cal, ev) {
    const s = new Date(msOf(ev.start));
    const f = new Date(msOf(ev.end));
    const when = isDay(ev.start)
      ? `${dm(ev.start)} (${WEEKDAY[s.getDay()]})${f - s > DAY ? ` a ${dm(ymd(addDays(f, -1)))}` : ""}, dia todo`
      : `${dm(ymd(s))} (${WEEKDAY[s.getDay()]}) ${hm(s)}–${hm(f)}`;
    const k = parseKind(ev.description);
    const extra = k ? [k.dose, k.value != null ? money(k.value) : "", k.reveza ? `${k.reveza.join(", ")} se revezam` : k.who, k.kind === "manutencao" ? `a cada ${everyLabel(k.every)}` : "", k.points ? plural(k.points, "ponto", "pontos") : ""].filter(Boolean).join(", ") : "";
    const kind = k ? `${KINDS[k.kind].label.toLowerCase()}${extra ? ` (${extra})` : ""}` : "";
    return [ev.summary, when, cal.nome, kind, repeatText(ev.rrule)].filter(Boolean).join(" · ");
  }

  /**
   * The event of an id, read again from Home Assistant: {cal, raw}. O id é o de quando ele foi criado, e o dia, a hora ou o calendário podem ter
   * mudado depois (o Tirar de um e-mail do CorrerIA dizia que o compromisso já não estava lá).
   */
  async findEvent(id) {
    const p = partsId(this.home.trocas.chave(String(id || "").trim()));
    if (!p) throw error(`Id inválido: ${id || "(vazio)"}. Use o id de cronologia_agenda ou de cronologia_resumo.`);
    if (p.cal === "gerencia") throw error("Essa é uma conta do GerencIA: mude pelo GerencIA.");
    const cal = this.calendarios().find((c) => c.id === p.cal);
    if (!cal) throw error(`Calendário não encontrado: ${p.cal}. Busque o compromisso de novo com cronologia_agenda.`);
    const t = whenMs(p.quando);
    if (!Number.isFinite(t)) throw error(`Id inválido: ${id}. Use o id de cronologia_agenda.`);
    const d0 = startOfDay(new Date(t));
    const evs = await this.fetchEvents(cal.id, isoWithOffset(addDays(d0, -1)), isoWithOffset(addDays(d0, 2)));
    const same = (e) => (e.uid || e.summary) === p.uid;
    let raw = evs.find((e) => same(e) && (e.recurrence_id || e.start) === p.quando) || evs.find((e) => same(e) && msOf(e.start) === t);
    if (!raw) {
      // o mesmo uid noutro dia, quando é um só e não se repete: de uma série não dá para saber qual das vezes é
      const dele = (await this.fetchEvents(cal.id, isoWithOffset(addDays(d0, -60)), isoWithOffset(addDays(d0, 400)))).filter((e) => e.uid && e.uid === p.uid);
      if (dele.length === 1 && !dele[0].recurrence_id && !dele[0].rrule) raw = dele[0];
    }
    if (!raw) throw error(`Compromisso não encontrado: ${id}. Busque de novo com cronologia_agenda.`);
    return { cal, raw };
  }

  /** Os ids dos eventos com o mesmo título (ou o uid) e o mesmo começo; null quando o calendário não responde. */
  async iguais(cal, ev, uid = "") {
    try {
      const s = msOf(ev.start);
      const d0 = startOfDay(new Date(s));
      const evs = await this.fetchEvents(cal.id, isoWithOffset(d0), isoWithOffset(addDays(d0, 2)));
      return evs.filter((x) => (uid ? x.uid === uid : x.summary === ev.summary) && msOf(x.start) === s).map((x) => occurrenceKey(cal.id, x));
    } catch {
      return null;
    }
  }

  /**
   * The id of an event just created (Home Assistant doesn't say it): read that day again. uid: the one it has, when known. antes: os iguais de antes
   * de criar (o que outra pessoa já tinha com o mesmo título e hora); o novo é o que não estava. null quando não deu para ler antes: só vale se há
   * um só.
   */
  async createdId(cal, ev, uid = "", before = []) {
    const now = (await this.iguais(cal, ev, uid)) || [];
    if (!before) return now.length === 1 ? now[0] : null;
    return now.find((k) => !before.includes(k)) || null;
  }

  /** A model occurrence followed by the app (dose, routine, bill, maintenance) by its id. */
  instance(id) {
    const o = this.home.findOccurrence(id);
    if (o) return o;
    const p = partsId(id);
    if (!p) return null;
    const t = whenMs(p.quando);
    for (const x of this.home.occurrences()) if (x.cal === p.cal && (x.raw.uid || x.raw.summary) === p.uid && (x.raw.recurrence_id === p.quando || x.start === t)) return x;
    return null;
  }

  async _ferias(a, ctx, now) {
    const current = cleanAway(this.store.data.app.away);
    if (a.cancelar === true) {
      if (!current) throw error("Não há férias marcadas.");
      this.setApp({ away: null });
      return `Férias canceladas (eram de ${dm(current.from)} a ${dm(current.to)}): as rotinas, as tarefas e a manutenção voltam.`;
    }
    if (!a.de || !a.ate) throw error("Diga de e ate (as datas das férias), ou cancelar.");
    const today = startOfDay(now);
    const src = parseDay(a.de, today, "de");
    const v = cleanAway({ from: ymd(src), to: ymd(parseDay(a.ate, today, "ate", { desde: src })) });
    if (!v) throw error("As datas das férias não valem: ate vem depois de de, em até um ano.");
    if (v.to < ymd(today)) throw error("Essas férias já passaram.");
    this.setApp({ away: v });
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} marcou as férias de ${v.from} a ${v.to}`);
    return `Férias de ${dm(v.from)} a ${dm(v.to)}: as rotinas, as tarefas e a manutenção pausam; os remédios continuam.${current ? ` Antes: de ${dm(current.from)} a ${dm(current.to)}.` : ""}`;
  }

  /** A lista dos deméritos (Mais › Recompensas › Deméritos), pelo store.setApp da tela. */
  /** Os calendários, com o de cada pessoa. */
  _donos() {
    const cals = this.calendarios();
    const w = cals.filter((c) => c.cria && !c.fora).map((c) => ({ id: c.id, name: c.nome }));
    const people = this.store.data.app.people || {};
    const names = [...new Set([...Object.keys(people).filter((n) => !people[n].pet), ...[...(this.home.persons ? this.home.persons.values() : [])].map((p) => p.name).filter(Boolean)])];
    const owner = new Map();
    for (const n of names) {
      const pc = personCalendar(n, people, w);
      if (pc && !owner.has(pc.id)) owner.set(pc.id, n);
    }
    return { cals, dono: owner, nomes: names };
  }

  async _calendarios() {
    const { cals, dono: owner } = this._donos();
    const prefs = this.store.data.calendars || {};
    if (!cals.length) return "Nenhum calendário no Home Assistant.";
    return JSON.stringify({
      calendarios: cals.map((c) => ({
        id: c.id, nome: c.nome, ...((prefs[c.id] || {}).color ? { cor: prefs[c.id].color } : {}), ...(c.oculto ? { oculto: true } : {}), ...(typeof jaAvisa(prefs, c.id) === "boolean" ? { ja_avisa_no_celular: jaAvisa(prefs, c.id) } : {}),
        ...(c.fora ? { fora_do_ar: true } : {}), aceita_novos: c.cria, ...(owner.has(c.id) ? { de_quem: owner.get(c.id) } : {}),
      })),
      padrao: (this.padrao() || {}).id || null,
    });
  }

  async _mudar_calendario(a) {
    const { cals, nomes: names } = this._donos();
    const v = row(a.calendario, 120);
    const n = foldText(v);
    const findings = cals.filter((c) => c.id === v);
    const byThe = findings.length ? findings : cals.filter((c) => foldText(c.nome) === n);
    const cal = byThe.length ? byThe : cals.filter((c) => n && foldText(c.nome).includes(n));
    if (!cal.length) throw error(`Calendário não encontrado: ${v || "(vazio)"}. Os calendários: ${cals.map((c) => `${c.nome} (${c.id})`).join(", ") || "nenhum"}.`);
    if (cal.length > 1) throw error(`Mais de um calendário com esse nome: ${cal.map((c) => `${c.nome} (${c.id})`).join(", ")}. Mande o id.`);
    const c = cal[0];
    const changed = [];
    const prefs = {};
    if (typeof a.oculto === "boolean") {
      prefs.hidden = a.oculto;
      changed.push(a.oculto ? "oculto" : "à vista");
    }
    if (a.nome != null) {
      prefs.name = row(a.nome, 80) || null;
      changed.push(prefs.name ? `nome ${prefs.name}` : "o nome do Home Assistant");
    }
    if (a.cor != null) {
      if (!COLORS.includes(a.cor)) throw error(`cor: ${COLORS.join(", ")}.`);
      prefs.color = a.cor;
      changed.push(`cor ${a.cor}`);
    }
    if (typeof a.ja_avisa_no_celular === "boolean") {
      prefs.avisa = a.ja_avisa_no_celular;
      changed.push(`${prefs.avisa ? "já" : "não"} avisa no celular por outro aplicativo`);
    }
    let people = null;
    if (a.de_quem != null) {
      const q = foldText(row(a.de_quem, 40));
      people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
      if (["ninguem", "nenhum", "nenhuma", ""].includes(q)) {
        const w = cals.filter((x) => x.cria && !x.fora).map((x) => ({ id: x.id, name: x.nome }));
        const were = names.filter((p) => (personCalendar(p, people, w) || {}).id === c.id);
        if (!were.length) throw error(`${c.nome} já não é o calendário de ninguém.`);
        for (const p of were) people[Object.keys(people).find((k) => foldText(k) === foldText(p)) || p] = { ...(people[p] || {}), cal: false };
        changed.push(`não é mais o calendário de ${were.join(" e ")}`);
      } else {
        const person = names.find((p) => foldText(p) === q) || names.find((p) => foldText(p).split(" ")[0] === q);
        if (!person) throw error(`Pessoa não encontrada: ${a.de_quem}. As pessoas: ${names.join(", ") || "nenhuma"}.`);
        if (!c.cria) throw error(`${c.nome} não aceita compromissos novos: não serve de calendário de uma pessoa.`);
        const k = Object.keys(people).find((x) => foldText(x) === foldText(person)) || person;
        people[k] = { ...(people[k] || {}), cal: c.id };
        changed.push(`é o calendário de ${person}`);
      }
    }
    if (!changed.length) throw error("Diga o que muda: oculto, nome, cor ou de_quem.");
    if (Object.keys(prefs).length) this.store.setCalendar(c.id, prefs);
    if (people) this.store.setApp({ people });
    this.prefsChanged();
    this.home.changed();
    return `${prefs.name || c.nome}: ${changed.join(", ")}.`;
  }
};

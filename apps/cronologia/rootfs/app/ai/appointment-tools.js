// As ferramentas dos compromissos: a agenda de um período, criar, editar, apagar, trazer de volta, o horário livre, os anexos e os feriados.
import { parseKind, buildDescription, occurrenceKey, KINDS, foldText, parseMoney, addEvery, isoWithOffset, periodInfo, cleanAway, PERIODS, eachValid, ruleEach, rruleOf, nextTurn } from "../services/kinds.js";
import { onRightDay, endDay, monthEnd, withMonthEnd, atMonthEnd } from "../helpers/recurrence.js";
import { requestedBefore, jaAvisa } from "../services/notify-before.js";
import { arriveOrder, canLeave } from "../services/leave-time.js";
import { DO_NOT_LEAVE } from "../services/leave-notice.js";
import { zapLink } from "../services/cleaner-rules.js";
import { keyOf as chaveDaContagem, missingText, figure as figuraDe } from "../services/countdown.js";
import { DUR_MAX as LIVRE_MAX, schedules, MAX_DAYS as LIVRE_DIAS, PARTS } from "../services/free-time.js";
import { message as mensagemDoEvento } from "../services/send-invite.js";
import { between as feriadosEntre, upcoming as proximosFeriados } from "../shared/holidays.js";
import { LABELS } from "../data/attached-files.js";
import { withoutDetailsOff } from "./event-details.js";
import { fromIsoDay } from "../shared/dates.js";
import { DAY, WEEKDAY, error, ymd, startOfDay, addDays, isDay, msOf, hm, json, row, text, plural, utcStamp, parseDay, parseTime, at, askedInterval } from "./tool-values.js";
import { MAX_DAYS, MAX_LIST, KIND_LIST, REPEATS, IN_MONTH, MAXIMUMS } from "./definitions.js";
import { POINTS_MAX } from "../helpers/plenty.js";

const inRequestedMonth = (v) => {
  if (v == null || v === "") return "";
  if (!Object.hasOwn(IN_MONTH, v)) throw error(`no_mes: ${Object.keys(IN_MONTH).join(", ")}.`);
  return IN_MONTH[v];
};
const MONTHLY_ONLY = "no_mes vale só na repetição de todo mês (repete mensal, ou a_cada em meses).";

export const AppointmentTools = (Base) => class extends Base {
  /** Os horários em que ninguém tem nada (services/free-time.js), como o Achar um horário livre da tela. */
  async _horario_livre(a, ctx, now) {
    if (this.store.data.app.horario_livre !== true) throw error("O Achar um horário livre está desligado no CronologIA (ligue com cronologia_mudar_opcoes, achar_horario_livre true).");
    const owners = this.donos(now);
    const allItems = [...owners.values()];
    if (!allItems.length) throw error("Nenhuma pessoa tem calendário. Diga de quem é cada um em Mais › Família, no CronologIA.");
    const who = Array.isArray(a.pessoas) && a.pessoas.length ? a.pessoas.map((n) => {
      const p = allItems.find((x) => foldText(x) === foldText(n));
      if (!p) throw error(`${row(n, 40)} não tem calendário no CronologIA. Têm: ${allItems.join(", ")}.`);
      return p;
    }) : allItems;
    const minutesCount = a.minutos === undefined ? 60 : Number(a.minutos);
    if (!(Number.isInteger(minutesCount) && minutesCount >= 15 && minutesCount <= LIVRE_MAX.minutos)) throw error(`minutos: de 15 a ${LIVRE_MAX.minutos}.`);
    if (a.parte !== undefined && !PARTS.some((p) => p.id && p.id === a.parte)) throw error("parte: manha, tarde ou noite.");
    const today = startOfDay(now);
    const request = a.de ? parseDay(a.de, today, "de") : today;
    const src = request < today ? today : request;
    const until = a.ate ? parseDay(a.ate, today, "ate", { desde: src }) : addDays(src, 6);
    if (until < src) throw error("O fim do período (ate) vem antes do começo (de).");
    if ((until - src) / DAY > LIVRE_DIAS) throw error(`Período grande demais (até ${LIVRE_DIAS} dias).`);
    const { lista: itemList, falhas: failures } = await this.eventos(src, until);
    const account = (c) => (owners.has(c.id) ? who.includes(owners.get(c.id)) : c.cria);
    const events = itemList.filter((x) => account(x.cal) && !parseKind(x.e.description)).map((x) => ({ inicio: new Date(x.s), fim: new Date(x.f), diaTodo: isDay(x.e.start), titulo: x.e.summary || "" }));
    const away = cleanAway(this.store.data.app.away);
    const outside = (d) => !!away && ymd(d) >= away.from && ymd(d) <= away.to;
    const l = schedules({ eventos: events, de: src, ate: addDays(until, 1), minutos: minutesCount, parte: a.parte || "", agora: now, fora: outside }).slice(0, Math.max(1, Math.min(10, Number(a.quantos) || 3)));
    return json({
      pessoas: who, minutos: minutesCount,
      horarios: l.map((x) => ({ data: ymd(x.inicio), dia: WEEKDAY[x.inicio.getDay()], inicio: hm(x.inicio), fim: hm(x.fim), ...(x.junto.length ? { no_dia: x.junto } : {}) })),
      ...(l.length ? {} : { aviso: "Nenhum horário livre desse tamanho no período. Tente outro período, outra parte do dia ou menos tempo." }),
      ...(failures.length ? { calendarios_sem_resposta: failures } : {}),
    });
  }

  /** A mensagem do Mandar (services/send-invite.js). */
  async _mandar_compromisso(a, ctx, now) {
    if (this.store.data.app.mandar_on !== true) throw error("O Mandar para quem é de fora está desligado no CronologIA (ligue com cronologia_mudar_opcoes, mandar_para_fora true).");
    const { raw } = await this.findEvent(a.id);
    if (parseKind(raw.description)) throw error("Só um compromisso vai para quem é de fora: este é um remédio, uma rotina, uma conta ou uma manutenção.");
    const [s, f] = [msOf(raw.start), msOf(raw.end)];
    const text = mensagemDoEvento({ titulo: raw.summary, inicio: new Date(s), fim: new Date(f || s), diaTodo: isDay(raw.start), local: raw.location, notas: a.com_observacoes === true ? raw.description : "" }, now);
    return json({ mensagem: text, abrir_whatsapp: zapLink("", text), ...(raw.description && a.com_observacoes !== true ? { aviso: "O compromisso tem observações, que não estão na mensagem." } : {}) });
  }

  /** Os dias que faltam (services/countdown.js). */
  async _contar_os_dias(a) {
    if (this.store.data.app.contagem_on !== true) throw error("O Contar os dias está desligado no CronologIA (ligue com cronologia_mudar_opcoes, contar_os_dias true).");
    const { cal, raw } = await this.findEvent(a.id);
    const c = this.home.contagem;
    if (a.parar === true) {
      const k = chaveDaContagem(cal.id, raw.uid, raw.recurrence_id);
      if (!c.todas[k]) return `${raw.summary} já não estava contando os dias.`;
      c.tira(k);
      return `Parou de contar os dias para ${raw.summary}.`;
    }
    const { data, figura: figure } = c.todas[c.put(raw, { cal: cal.id, fig: a.figura || "" })];
    return `Contando os dias para ${raw.summary} (${data}, ${figuraDe(figure).nome}): ${missingText(data, c.hoje())}`;
  }

  /** A folha do MemorIA pedida em como_se_faz: {id, titulo}; null tira; undefined: não veio. */
  async _requestedSheet(a) {
    if (a.como_se_faz == null) return undefined;
    if (!this.home.como.ligado()) throw error("O Como se faz está desligado no CronologIA (ligue com cronologia_mudar_opcoes, como_se_faz true).");
    try {
      return await this.acharFolha(String(a.como_se_faz));
    } catch (err) {
      throw error(`como_se_faz: ${err.message}`);
    }
  }

  async _agenda(a, ctx, now) {
    const today = startOfDay(now);
    const src = a.de ? parseDay(a.de, today, "de") : today;
    const until = a.ate ? parseDay(a.ate, today, "ate", { desde: src }) : addDays(src, 7);
    if (until < src) throw error("O fim do período (ate) vem antes do começo (de).");
    if ((until - src) / DAY > MAX_DAYS) throw error(`Período grande demais (até ${MAX_DAYS} dias).`);
    const cal = a.calendario ? this.calendario(a.calendario) : null;
    const limit = Math.max(1, Math.min(MAX_LIST, Math.round(Number(a.limite) || 200)));
    const skip = Math.max(1, Math.round(Number(a.a_partir_de) || 1)) - 1; // quantos já vieram na resposta de antes
    const search = foldText(a.busca);
    const { lista: itemList, falhas: failures } = await this.eventos(src, until, cal);
    // Como no Calendário, sem a cópia antiga de uma rotina que já está na próxima data
    const backups = new Set((this.home.index || {}).copias || []);
    const evs = itemList.filter((x) => !backups.has(occurrenceKey(x.cal.id, x.e)));
    const findings = search ? evs.filter((x) => [x.e.summary, x.e.location, x.e.description].some((t) => foldText(t).includes(search))) : evs;
    const owners = this.donos(now);
    const out = { periodo: { de: ymd(src), ate: ymd(until) }, encontrados: findings.length, mostrando: Math.max(0, Math.min(limit, findings.length - skip)), eventos: findings.slice(skip, skip + limit).map((x) => this.evento(x, true, owners)) };
    if (skip + limit < findings.length) out.proximo = skip + limit + 1; // o a_partir_de para pedir o resto, como no shared/python/paging.py
    if (failures.length) out.calendarios_sem_resposta = failures;
    return json(out);
  }

  /** Os anexos (os nomes e quantos; o conteúdo nunca sai por aqui). */
  async _anexos(a, ctx, now) {
    const items = Object.values(this.arquivos ? this.arquivos.ler().itens : {}).filter((it) => it.tipo !== "documento"); // A foto de um documento não aparece aqui
    if (!items.length) return "Nenhum anexo no CronologIA.";
    const ix = this.index(now);
    const cad = new Map((ix.catalog || []).map((c) => [`${c.cal}|${c.uid || c.summary}`, c]));
    const nameOf = (it) => (cad.get(it.chave) ? cad.get(it.chave).summary : it.titulo || "(fora da agenda)");
    const base = (it) => ({ item: nameOf(it), tipo: KINDS[it.tipo].label, ...(cad.get(it.chave) ? { id: cad.get(it.chave).key } : {}) });
    const q = row(a.item, 300);
    if (!q) return json(items.map((it) => ({ ...base(it), anexos: it.arquivos.length })));
    const n = foldText(q);
    const findings = items.filter((it) => q === it.chave || q.startsWith(`${it.chave}|`) || (n && foldText(nameOf(it)).includes(n)));
    if (!findings.length) return `Nenhum item com anexos parecido com «${q}».`;
    const fmtKind = (m) => (m === "application/pdf" ? "PDF" : m.split("/")[1].replace("jpeg", "jpg").toUpperCase());
    return json(
      findings.map((it) => ({
        ...base(it),
        anexos: it.arquivos.map((f) => ({ nome: f.nome, ...(f.rotulo ? { rotulo: LABELS[it.tipo][f.rotulo] } : {}), formato: fmtKind(f.mime), tamanho_kb: Math.max(1, Math.round(f.tamanho / 1024)), em: ymd(new Date(f.em)) })),
      })),
    );
  }

  async _feriados(a, ctx, now) {
    if (this.store.data.app.feriados === false) throw error("Os feriados estão desligados no CronologIA (ligue com cronologia_mudar_opcoes, feriados true).");
    const today = startOfDay(now);
    let itemList;
    if (a.de || a.ate) {
      const src = a.de ? parseDay(a.de, today, "de") : today;
      const until = a.ate ? parseDay(a.ate, today, "ate", { desde: src }) : addDays(src, 365);
      if (until < src) throw error("ate antes de de.");
      if ((until - src) / DAY > MAX_DAYS) throw error(`Período grande demais: até ${MAX_DAYS} dias.`);
      itemList = feriadosEntre(ymd(src), ymd(until));
    } else itemList = proximosFeriados(today, Math.max(1, Math.min(50, Math.round(Number(a.quantos) || 5))));
    if (!itemList.length) return "Nenhum feriado nacional nesse período.";
    return itemList.map((f) => `${f.data} (${WEEKDAY[fromIsoDay(f.data).getDay()]}): ${f.nome}`).join("\n");
  }

  async _criar_compromisso(asked, ctx, now) {
    const kind = asked.tipo == null || asked.tipo === "" ? "compromisso" : String(asked.tipo);
    if (!KIND_LIST.includes(kind)) throw error(`tipo inválido: ${asked.tipo}. Use: ${KIND_LIST.join(", ")}.`);
    const a = withoutDetailsOff(asked, kind, this.enabled(), error);
    const title = row(a.titulo, 200);
    if (!title) throw error("Falta o titulo.");
    // fields of other models: a wrong call says so instead of losing them
    const so = { dose: ["remedio"], quem: ["compromisso", "remedio", "rotina", "manutencao"], pontos: ["rotina", "manutencao"], periodo: ["rotina"], volta_dias: ["rotina"], pular_feriados: ["rotina"], tocar_no_silencioso: ["remedio"], como_se_faz: ["remedio", "rotina", "manutencao"], avisar_antes: ["compromisso"], chegar: ["compromisso"], valor: ["conta"], ultima_vez: ["manutencao"], a_cada_km: ["manutencao"], carro: ["manutencao"], km_ultima_vez: ["manutencao"] };
    for (const [field, kinds] of Object.entries(so)) if (a[field] != null && a[field] !== "" && !kinds.includes(kind)) throw error(`${field} só vale para tipo ${kinds.join(" ou ")}.`);
    const today = startOfDay(now);
    const inMonth = inRequestedMonth(a.no_mes);
    const day = fromIsoDay(atMonthEnd(ymd(parseDay(a.data, today, "data", { desde: addDays(today, -60) })), inMonth, ymd(today)));
    const start = a.inicio ? parseTime(a.inicio, "inicio") : null;
    const end = a.fim ? parseTime(a.fim, "fim") : null;
    if (end && !start) throw error("fim sem inicio: mande o inicio também (ou nenhum dos dois, para o dia todo).");
    if (a.data_fim && start) throw error("data_fim é só para o dia todo; com horário, use fim (passando da meia-noite, termina no dia seguinte).");
    // The appointment of a person goes to the calendar of the person
    const cal = a.calendario ? this.calendario(a.calendario, true) : kind === "compromisso" ? (row(a.quem) ? this.ofPerson(row(a.quem, 40)) : this.padrao()) : this.ofModel(kind);
    if (!cal) throw error("Nenhum calendário do Home Assistant aceita compromissos novos.");
    let k = null;
    if (a.revezam != null && kind !== "rotina") throw error("revezam só vale para rotina.");
    if (kind !== "compromisso") {
      k = { kind: kind, notes: text(a.notas) };
      const who = row(a.quem, 40);
      const pointList = Math.max(0, Math.min(POINTS_MAX, Math.round(Number(a.pontos) || 0)));
      if (kind === "remedio") {
        if (!start) throw error("Remédio precisa do horário (inicio). Em mais de um horário, chame uma vez para cada um.");
        Object.assign(k, { dose: row(a.dose, 80), who, alert: true, ...(a.tocar_no_silencioso === true ? { alto: true } : {}) });
      } else if (kind === "rotina") {
        Object.assign(k, { who, points: pointList, period: "", rooms: [], equips: [] });
        if (a.periodo) {
          if (start) throw error("periodo é para a rotina sem horário (sem inicio).");
          if (!periodInfo(a.periodo)) throw error(`periodo inválido: ${a.periodo}. Use: ${PERIODS.map((p) => p.id).join(", ")}.`);
          k.period = a.periodo;
        }
        if (a.volta_dias != null && a.volta_dias !== "") {
          const n = Math.round(Number(a.volta_dias));
          if (!(n >= 1 && n <= 365)) throw error("volta_dias: de 1 a 365.");
          Object.assign(k, { after: { n, unit: "dias" }, history: [] });
        }
        if (a.pular_feriados === true) k.skipHolidays = true;
        const order = a.revezam == null ? [] : this._revezam(a.revezam);
        if (order.length) {
          if (who) throw error("Mande quem ou revezam, um dos dois.");
          if (a.repete === "nao" && !k.after) throw error("Só reveza a rotina que se repete.");
          k.reveza = order;
        }
      } else if (kind === "conta") {
        if (start) throw error("Conta fica no dia todo do vencimento (sem inicio).");
        k.value = typeof a.valor === "number" ? Math.round(a.valor * 100) / 100 : parseMoney(a.valor);
        if (!(k.value > 0)) throw error("Conta precisa do valor (em reais).");
      } else {
        if (start || a.data_fim) throw error("Manutenção fica no dia todo (sem inicio nem data_fim).");
        const every = a.a_cada ? this.eachMaintenance(a.a_cada) : { n: 6, unit: "meses" };
        const last = a.ultima_vez ? parseDay(a.ultima_vez, today, "ultima_vez", { limite: today }) : today;
        if (last > today) throw error("ultima_vez não pode ser depois de hoje.");
        Object.assign(k, { who, every, warn: 7, history: a.data && !a.ultima_vez ? [] : [ymd(last)], points: pointList, rooms: [], equips: [] });
        Object.assign(k, this._kmRequest(a, {}, ymd(last)));
      }
    }
    // the repetition: the defaults of the screen's forms
    const moves = kind === "manutencao" || !!(k && k.after);
    const defaultValue = moves ? "nao" : kind === "remedio" || kind === "rotina" ? "diario" : kind === "conta" ? "mensal" : "nao";
    const repeats = a.repete == null || a.repete === "" ? (inMonth ? "mensal" : defaultValue) : String(a.repete);
    if (!(repeats in REPEATS)) throw error(`repete inválido: ${a.repete}. Use: ${Object.keys(REPEATS).join(", ")}.`);
    if (moves && repeats !== "nao") throw error(kind === "manutencao" ? "Manutenção se repete pelo a_cada (sem repete)." : "Rotina com volta_dias não usa repete.");
    if (moves && kind === "rotina" && a.a_cada) throw error("Rotina com volta_dias não usa a_cada.");
    if (kind === "conta" && !["nao", "mensal", "anual"].includes(repeats)) throw error("Conta: repete nao, mensal ou anual (ou a_cada).");
    // A regra da agenda: a do a_cada ou a do repete (o repete de início não conta contra o a_cada)
    const each = moves ? null : this.eachRequest(a) || ruleEach(REPEATS[repeats]);
    if (a.repete_ate && !each) throw error("repete_ate sem repete.");
    if (inMonth && !(each && each.unit === "meses")) throw error(MONTHLY_ONLY);

    const ev = { summary: title };
    const description = k ? buildDescription(k) : text(a.notas, 8000);
    if (description) ev.description = description;
    if (row(a.local)) ev.location = row(a.local, 500);
    let allDay = !start;
    let first = day;
    if (kind === "manutencao") {
      // the next one: the date asked or the last time plus the interval (as Nova manutenção does)
      first = a.data ? day : addEvery(fromIsoDay(k.history[0]), k.every);
      if (k.km) first = fromIsoDay(this.home.carros.proxima(k, ymd(first), +now));
      ev.start = ymd(first);
      ev.end = ymd(addDays(first, 1));
      allDay = true;
    } else if (allDay) {
      const last = a.data_fim ? parseDay(a.data_fim, today, "data_fim", { desde: day }) : day;
      if (last < day) throw error("data_fim vem antes da data.");
      ev.start = ymd(day);
      ev.end = ymd(addDays(last, 1));
    } else {
      let s = at(day, start);
      // a dose or chore starting today at a time already gone starts at the next one (no late dose this morning)
      if ((kind === "remedio" || kind === "rotina") && each && s < now && ymd(day) === ymd(today)) {
        s = at(fromIsoDay(atMonthEnd(ymd(nextTurn(s, each)), inMonth)), start);
        first = startOfDay(s);
      }
      let e = end ? at(startOfDay(s), end) : new Date(s.getTime() + (kind === "remedio" ? 15 : kind === "rotina" ? 30 : 60) * 60000);
      if (e <= s) e = new Date(e.getFullYear(), e.getMonth(), e.getDate() + 1, e.getHours(), e.getMinutes()); // ends after midnight
      ev.start = isoWithOffset(s);
      ev.end = isoWithOffset(e);
    }
    if (each) {
      let r = withMonthEnd(rruleOf(each), inMonth);
      if (a.repete_ate) {
        const end = parseDay(a.repete_ate, today, "repete_ate", { desde: startOfDay(first) });
        if (end < first) throw error("repete_ate vem antes do começo.");
        r += allDay ? `;UNTIL=${ymd(end).replace(/-/g, "")}` : `;UNTIL=${utcStamp(new Date(end.getFullYear(), end.getMonth(), end.getDate(), 23, 59, 59))}`;
      }
      ev.rrule = onRightDay(r, ymd(day)); // a data pedida: a dose do dia 31 pode começar no último do mês seguinte
    }
    const notify = this._notifyBefore(a, cal, allDay);
    const leave = this._chegar(a, ev.location, allDay);
    const sheet = await this._requestedSheet(a);
    const before = await this.iguais(cal, ev);
    await this.createEvent(cal.id, ev, { ...(notify == null ? {} : { avisar: notify }), ...(leave == null ? {} : { sair: leave }), ...(sheet ? { folha: sheet } : {}) });
    const id = await this.createdId(cal, ev, "", before);
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} criou ${title} em ${cal.id}`);
    return `Criado: ${this.eventRow(cal, ev)}.${sheet ? ` Como se faz: ${sheet.titulo}.` : ""} ${id ? `id: ${id}` : "O id aparece em cronologia_agenda."}`;
  }

  /** O avisar_antes pedido, em minutos; null tira; undefined: não veio. */
  _notifyBefore(a, cal, allDay) {
    if (a.avisar_antes == null || a.avisar_antes === "") return undefined;
    const min = requestedBefore(a.avisar_antes);
    if (min === undefined) throw error(`avisar_antes inválido: ${a.avisar_antes}. Exemplos: 10 minutos, 1 hora, 2 dias, no dia, nao.`);
    if (min == null) return null;
    if (jaAvisa(this.store.data.calendars, cal.id) === true) throw error(`O calendário ${cal.nome} já avisa no celular por outro aplicativo: mande sem avisar_antes (muda em cronologia_mudar_calendario).`);
    if (allDay ? min % 1440 : !min) throw error(allDay ? "Num compromisso de dia todo, avisar_antes é em dias, ou no dia." : "avisar_antes no dia só vale num compromisso de dia todo.");
    return min;
  }

  /** O chegar pedido, em minutos antes do começo; null tira; undefined: não veio. */
  _chegar(a, location, allDay) {
    if (a.chegar == null || a.chegar === "") return undefined;
    const min = arriveOrder(a.chegar);
    if (min === undefined) throw error(`chegar inválido: ${a.chegar}. Exemplos: na hora, 10 minutos antes, 2 horas antes, nao.`);
    if (min == null) return null;
    if (!canLeave({ location, allDay })) throw error("chegar só vale num compromisso com horário e com o local de verdade (não pela internet).");
    if (!this.home.sair.tem()) throw error(DO_NOT_LEAVE);
    if (this.store.data.app.sair_on !== true) throw error("A Hora de sair está desligada: ligue com cronologia_mudar_opcoes, hora_de_sair.");
    return min;
  }

  /** O a_cada de uma manutenção ("6 meses") em {n, unit}. */
  eachMaintenance(v) {
    const every = askedInterval(v);
    if (!every) throw error(`a_cada inválido: ${v}. Exemplos: 15 dias, 2 semanas, 6 meses, 1 ano.`);
    return every;
  }

  /** O a_cada pedido ("2 semanas") em {n, unit}; sem ele, null. Com o repete junto, os dois têm de dizer o mesmo (semanal com 2 semanas). */
  eachRequest(a) {
    if (a.a_cada == null || a.a_cada === "") return null;
    const e = eachValid(askedInterval(a.a_cada));
    if (!e) throw error(`a_cada inválido: ${a.a_cada}. Exemplos: 10 dias, 2 semanas, 3 meses, 1 ano (${MAXIMUMS}).`);
    const r = a.repete ? ruleEach(REPEATS[a.repete]) : null;
    if (a.repete && (!r || r.unit !== e.unit)) throw error("Mande a_cada ou repete, não os dois.");
    return e;
  }

  async _editar_compromisso(asked, ctx, now) {
    const fields = ["titulo", "data", "inicio", "fim", "dia_todo", "local", "notas", "quem", "revezam", "dose", "pontos", "comodos", "pular_feriados", "tocar_no_silencioso", "avisar_antes", "chegar", "valor", "repete", "no_mes", "a_cada", "repete_ate", ...(this.home.carros.ligado() ? ["a_cada_km", "carro", "km_ultima_vez"] : []), ...(this.home.como.ligado() || asked.como_se_faz != null ? ["como_se_faz"] : [])];
    if (!fields.some((c) => c in asked)) throw error(`Diga o que muda: ${fields.join(", ")}.`);
    const scope = asked.escopo || "este";
    if (!["este", "este_e_proximos"].includes(scope)) throw error("escopo: este ou este_e_proximos.");
    const { cal, raw } = await this.findEvent(asked.id);
    if (!raw.uid) throw error("Esse compromisso não muda por aqui: o calendário não dá um identificador para ele.");
    if (!(cal.edita || (cal.cria && cal.apaga))) throw error(`O calendário ${cal.nome} não deixa mudar compromissos.`);
    const k = parseKind(raw.description);
    const kind = k ? k.kind : "compromisso";
    const a = withoutDetailsOff(asked, kind, this.enabled(), error, fields);
    const so = { quem: ["remedio", "rotina", "manutencao"], dose: ["remedio"], pontos: ["rotina", "manutencao"], comodos: ["rotina", "manutencao"], como_se_faz: ["remedio", "rotina", "manutencao"], valor: ["conta"], revezam: ["rotina"] };
    for (const [field, kinds] of Object.entries(so)) if (field in a && !kinds.includes(kind)) throw error(`${field} só vale em ${kinds.map((t) => KINDS[t].label.toLowerCase()).join(" ou ")}${k ? `; este é ${KINDS[kind].label.toLowerCase()}` : ""}.`);
    // Estas duas não têm regra na agenda: a manutenção se repete pelo a_cada (o A cada da janela), e a rotina que volta depois de feita, pelo
    // volta_dias (com uma regra junto, ela aparecia duas vezes)
    const maintenance = kind === "manutencao";
    if (maintenance && ("repete" in a || "repete_ate" in a || "no_mes" in a)) throw error("Manutenção se repete pelo a_cada (sem repete).");
    if (k && k.after) for (const field of ["repete", "no_mes", "a_cada", "repete_ate"]) if (field in a) throw error(`Rotina com volta_dias não usa ${field}.`);
    const sheet = await this._requestedSheet(a);
    const how = sheet === undefined ? "" : sheet ? ` Como se faz: ${sheet.titulo}.` : " Sem o Como se faz.";
    if (sheet !== undefined && fields.every((c) => c === "como_se_faz" || !(c in a))) {
      // Só a folha, que é da rotina inteira: a agenda fica como está
      this.home.como.guarda(cal.id, raw.uid, sheet);
      this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} mudou o Como se faz de ${raw.summary} em ${cal.id}`);
      return `Alterado: ${this.eventRow(cal, raw)}.${how} id: ${occurrenceKey(cal.id, raw)}`;
    }
    const today = startOfDay(now);
    const wasAllDay = isDay(raw.start);
    const s0 = new Date(msOf(raw.start));
    const e0 = new Date(msOf(raw.end));
    // Numa série no fim do mês (a de agora ou a pedida), a data nova vai para o dia certo do mês dela; num dia só, não
    const inMonth = inRequestedMonth(a.no_mes);
    const ofSeries = "repete_ate" in a || scope === "este_e_proximos" || !raw.recurrence_id;
    const atEnd = inMonth || (a.repete === undefined && !a.a_cada && ofSeries ? monthEnd(raw.rrule) : "");
    const day = fromIsoDay(atMonthEnd(ymd("data" in a ? parseDay(a.data, today, "data", { desde: addDays(today, -60) }) : s0), atEnd));
    if (a.dia_todo === true && (a.inicio || a.fim)) throw error("dia_todo com inicio ou fim: escolha um.");
    const allDay = a.dia_todo === true || (!a.inicio && wasAllDay);
    if (allDay && a.dia_todo === false) throw error("Para tirar do dia todo, mande o inicio.");
    if (allDay && a.fim) throw error("Para pôr horário num compromisso de dia todo, mande o inicio.");
    const ev = { summary: "titulo" in a ? row(a.titulo, 200) || raw.summary : raw.summary };
    if (allDay) {
      const len = wasAllDay ? Math.max(1, Math.round((startOfDay(e0) - startOfDay(s0)) / DAY)) : 1;
      ev.start = ymd(day);
      ev.end = ymd(addDays(day, len));
    } else {
      const s = at(day, a.inicio ? parseTime(a.inicio, "inicio") : hm(s0));
      let e;
      if (a.fim) e = at(day, parseTime(a.fim, "fim"));
      else if (!wasAllDay) e = new Date(s.getTime() + (e0 - s0)); // the same length
      else e = new Date(s.getTime() + (kind === "remedio" ? 15 : kind === "rotina" ? 30 : 60) * 60000);
      if (e <= s) e = new Date(e.getFullYear(), e.getMonth(), e.getDate() + 1, e.getHours(), e.getMinutes());
      ev.start = isoWithOffset(s);
      ev.end = isoWithOffset(e);
    }
    let description;
    if (k) {
      const nk = { ...k };
      if ("notas" in a) nk.notes = text(a.notas);
      if ("quem" in a) [nk.who, nk.reveza] = [row(a.quem, 40), null];
      if ("revezam" in a) {
        const order = this._revezam(a.revezam);
        if (order.length && row(a.quem)) throw error("Mande quem ou revezam, um dos dois.");
        if (order.length && !raw.rrule && !nk.after) throw error("Só reveza a rotina que se repete.");
        nk.reveza = order;
        if (order.length) nk.who = "";
      }
      if ("dose" in a) nk.dose = row(a.dose, 80);
      if ("pontos" in a) nk.points = Math.max(0, Math.min(POINTS_MAX, Math.round(Number(a.pontos) || 0)));
      if ("pular_feriados" in a) {
        if (nk.kind !== "rotina") throw error("pular_feriados só vale para rotina.");
        nk.skipHolidays = a.pular_feriados === true;
      }
      if ("tocar_no_silencioso" in a) {
        if (nk.kind !== "remedio") throw error("tocar_no_silencioso só vale para remédio.");
        nk.alto = a.tocar_no_silencioso === true;
      }
      // Os cômodos (o Selecionar de Mais › Rotinas e a IA), pelo nome; uma lista ou "A; B"
      if ("comodos" in a) {
        const itemList = (Array.isArray(a.comodos) ? a.comodos : String(a.comodos || "").split(";")).map((s) => row(String(s || "").replace(/;/g, ","), 60)).filter(Boolean);
        const ones = itemList.filter((s, i) => itemList.findIndex((x) => foldText(x) === foldText(s)) === i).slice(0, 40);
        nk.rooms = ones;
        nk.room = ones[0] || "";
      }
      if ("valor" in a) {
        nk.value = typeof a.valor === "number" ? Math.round(a.valor * 100) / 100 : parseMoney(a.valor);
        if (!(nk.value > 0)) throw error(`valor inválido: ${a.valor}.`);
      }
      if (maintenance && a.a_cada) nk.every = this.eachMaintenance(a.a_cada);
      if (["a_cada_km", "carro", "km_ultima_vez"].some((c) => c in a)) {
        if (!maintenance) throw error("a_cada_km, carro e km_ultima_vez só valem para manutenção.");
        const was = [nk.km, nk.carro, nk.kmFeita].join("|");
        if (a.a_cada_km === 0) Object.assign(nk, { km: 0, carro: "", kmFeita: null });
        else Object.assign(nk, this._kmRequest(a, nk, (nk.history || [])[0] || ymd(today)));
        // sem uma data pedida, a próxima vai para o dia da conta nova
        if (!("data" in a) && was !== [nk.km, nk.carro, nk.kmFeita].join("|")) {
          const day = fromIsoDay(this.home.carros.proxima(nk, nk.history && nk.history[0] ? ymd(addEvery(fromIsoDay(nk.history[0]), nk.every)) : ev.start.slice(0, 10), +now));
          Object.assign(ev, allDay ? { start: ymd(day), end: ymd(addDays(day, 1)) } : {});
        }
      }
      description = buildDescription(nk);
    } else description = "notas" in a ? text(a.notas, 8000) : raw.description || "";
    if (description) ev.description = description;
    const loc = "local" in a ? row(a.local, 500) : raw.location || "";
    if (loc) ev.location = loc;
    const before = this.eventRow(cal, raw);
    for (const field of ["avisar_antes", "chegar"]) if (k && field in a) throw error(`${field} só vale num compromisso; este é ${KINDS[kind].label.toLowerCase()}.`);
    const notify = this._notifyBefore(a, cal, allDay);
    const leave = this._chegar(a, ev.location, allDay);
    const notices = { ...(notify === undefined ? {} : { avisar: notify }), ...(leave === undefined ? {} : { sair: leave }), ...(sheet === undefined ? {} : { folha: sheet }) };
    // A repetição nova, deste dia em diante (nao: a série acaba neste dia)
    let ruleDef = null;
    // A conta do dia 31, aberta em 28 de fevereiro, continua do dia 31; em outra data, é do dia dela
    const dayChanged = ymd(day) !== ymd(s0);
    const right = (r) => onRightDay(r, ymd(day), dayChanged ? 0 : endDay(raw.rrule));
    const each = maintenance ? null : this.eachRequest(a);
    if ("repete" in a || "repete_ate" in a || each || inMonth) {
      // Só com o repete_ate, a regra de agora inteira (os dias da semana e o «a cada 2»), sem o fim dela
      const now = String(raw.rrule || "").replace(/^RRULE:/, "").split(";").filter((x) => x && !/^(UNTIL|COUNT)=/.test(x)).join(";");
      const freq = now.split(";").find((x) => x.startsWith("FREQ=")) || "";
      const r = a.repete !== undefined ? a.repete : each ? Object.keys(REPEATS).find((k) => REPEATS[k] && ruleEach(REPEATS[k]).unit === each.unit) : inMonth && inMonth !== "dia" && freq !== REPEATS.mensal ? "mensal" : freq ? "igual" : null;
      if (r === null) throw error("Diga a repetição: repete.");
      if (r !== "igual" && !(r in REPEATS)) throw error(`repete: ${Object.keys(REPEATS).join(", ")}.`);
      const end = r === "nao" ? (raw.rrule ? day : null) : a.repete_ate ? parseDay(a.repete_ate, today, "repete_ate", { desde: startOfDay(day) }) : null;
      if (r === "nao" && !raw.rrule) throw error("Esse compromisso não se repete.");
      if (end && end < day) throw error("repete_ate vem antes deste dia.");
      let base = r === "nao" ? freq : each ? rruleOf(each) : r === "igual" ? now : REPEATS[r];
      if (!base) throw error("Diga a repetição: repete.");
      if (inMonth && (r === "nao" || (ruleEach(base) || {}).unit !== "meses")) throw error(MONTHLY_ONLY);
      if (inMonth) base = withMonthEnd(base, inMonth);
      ruleDef = right(base + (!end ? "" : allDay ? `;UNTIL=${ymd(end).replace(/-/g, "")}` : `;UNTIL=${utcStamp(new Date(end.getFullYear(), end.getMonth(), end.getDate(), 23, 59, 59))}`));
    }
    // one day of a series (as the screen asks Só este / Este e os próximos)
    const repeats = !!raw.recurrence_id;
    let note = "";
    let newIdFor = null;
    if (cal.edita) {
      const opts = { ...notices };
      if (repeats) {
        opts.recurrence_id = raw.recurrence_id;
        if (scope === "este_e_proximos") {
          opts.recurrence_range = "THISANDFUTURE";
          ev.rrule = right(raw.rrule);
          note = " (este e os próximos)";
        } else note = " (só este dia)";
      } else if (raw.rrule) ev.rrule = dayChanged ? right(raw.rrule) : raw.rrule; // a série toda: no mesmo dia, as vezes que já foram ficam
      if (ruleDef !== null) {
        ev.rrule = ruleDef;
        if (repeats) {
          opts.recurrence_id = raw.recurrence_id;
          opts.recurrence_range = "THISANDFUTURE";
          note = " (este e os próximos)";
        }
      }
      // «este e os próximos» pode virar uma série nova: outra que já havia com o mesmo título e hora não é ela
      const existed = opts.recurrence_range ? await this.iguais(cal, ev) : [];
      await this.updateEvent(cal.id, raw.uid, ev, opts);
      // Read again (a calendar may give "este e os próximos" another uid): the Desfazer of the Selecionar uses it
      newIdFor = (await this.createdId(cal, ev, raw.uid)) || (await this.createdId(cal, ev, "", existed)) || (repeats ? occurrenceKey(cal.id, raw) : occurrenceKey(cal.id, { uid: raw.uid, start: ev.start }));
    } else {
      // a calendar that can't change events (the Google one in Home Assistant): a new one and the old one out, like
      // the screen does (data/swap-event.js); a repeating one is the whole series, starting on the day that was edited
      if (raw.rrule || ruleDef !== null) {
        ev.rrule = ruleDef !== null ? ruleDef : right(raw.rrule);
        note = " (a série recomeça neste dia)";
      }
      const newItem = await this.updateEvent(cal.id, raw.uid, ev, { antes: raw, ...notices });
      newIdFor = await this.createdId(cal, ev, newItem && newItem.uid);
    }
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} mudou ${raw.summary} em ${cal.id}`);
    return `Alterado${note}: ${this.eventRow(cal, ev)}. Antes: ${before}.${how}${newIdFor ? ` id: ${newIdFor}` : ""}`;
  }

  async _apagar_compromisso(a, ctx) {
    const scope = a.escopo || "este";
    if (!["este", "este_e_proximos", "todos"].includes(scope)) throw error("escopo: este, este_e_proximos ou todos.");
    const { cal, raw } = await this.findEvent(a.id);
    if (!raw.uid) throw error("Esse compromisso não sai por aqui: o calendário não dá um identificador para ele.");
    if (!cal.apaga) throw error(`O calendário ${cal.nome} não deixa apagar compromissos.`);
    const repeats = !!raw.recurrence_id;
    const opts = {};
    if (repeats && scope !== "todos") {
      opts.recurrence_id = raw.recurrence_id;
      if (scope === "este_e_proximos") opts.recurrence_range = "THISANDFUTURE";
    }
    const { apagado: deleted = "" } = (await this.deleteEvent(cal.id, raw.uid, { ...opts, antes: raw })) || {};
    if (ctx.apagados && deleted) ctx.apagados.push(deleted); // O Desfazer do Selecionar
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} apagou ${raw.summary} de ${cal.id}`);
    const note = !repeats ? "" : scope === "todos" ? " (a série toda)" : scope === "este_e_proximos" ? " (este e os próximos)" : " (só este dia)";
    const orphans = Object.entries(this.home.preparos ? this.home.preparos.indice().feitos || {} : {}).find(([k, x]) => x.sumiu && `${k}|`.startsWith(`${cal.id}|${raw.uid}|`));
    const leftover = orphans ? orphans[1].tarefas.filter((t) => !t.feita && !t.saiu).length : 0;
    return `Apagado${note}: ${this.eventRow(cal, raw)}.${deleted ? ` Para desfazer: cronologia_trazer_de_volta, id ${deleted}.` : ""}${leftover ? ` ${leftover === 1 ? "1 tarefa dos preparativos continua" : `${leftover} tarefas dos preparativos continuam`} no ResolvIA: pergunte se saem também (cronologia_apagar_preparativos, id ${orphans[0]}).` : ""}`;
  }

  /** Dados › Apagados. */
  async _apagados() {
    const LEFT = { vez: "só este dia", proximos: "este e os próximos" };
    const itemList = this.apagados();
    if (!itemList.length) return "Nada apagado.";
    return json({
      apagados: itemList.map((x) => ({
        id: x.id,
        evento: this.eventRow({ nome: x.calendario }, x),
        tipo: x.tipo === "evento" ? "compromisso" : x.tipo,
        ...(x.rrule || x.escopo ? { saiu: LEFT[x.escopo] || "a série toda" } : {}),
        apagado_em: `${ymd(new Date(x.em))} ${hm(new Date(x.em))}`,
        ...(x.sem ? { sem_calendario: "O calendário não existe mais: diga outro em calendario." } : {}),
      })),
    });
  }

  async _trazer_de_volta(a, ctx) {
    const x = this.apagados().find((i) => i.id === row(a.id, 40));
    if (!x) throw error("Não está nos Apagados: já voltou, ou passou do prazo. Veja cronologia_apagados.");
    if (x.sem && !row(a.calendario)) throw error(`O calendário ${x.calendario} não existe mais. Diga outro em calendario: ${this.calendarios().filter((c) => c.cria && !c.fora).map((c) => c.nome).join(", ")}.`);
    const cal = row(a.calendario) ? this.calendario(a.calendario, true) : null;
    const r = await this.trazerDeVolta([x.id], cal ? cal.id : "");
    if (r.falhas.length) throw error(r.falhas[0].erro);
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} trouxe ${x.summary} de volta em ${cal ? cal.id : x.cal}`);
    const days = (reason) => r.faltou.filter((f) => f.motivo === reason).flatMap((f) => f.quais).join(", ");
    const [isEqual, extra] = [days("dia_igual"), days("dia_a_mais")];
    return `${r.haviam ? "Já estava lá" : "De volta"}: ${this.eventRow({ nome: r.calendario }, x)}.${isEqual ? ` Ficou como nos outros dias: ${isEqual}.` : ""}${extra ? ` Ficou a mais, e pode ser apagado: ${extra}.` : ""}`;
  }

  /** As cópias que ficaram no Google (data/old-copies.js). */
  async _copias_antigas(a, ctx) {
    const itemList = this.copias();
    if (!itemList.length) return "Nenhuma cópia antiga de rotina no calendário.";
    if (a.tirar !== true) return json({ copias: itemList.map((x) => ({ rotina: x.summary, dia: x.dia, calendario: this.calendario(x.cal).nome })) });
    const r = await this.tirarCopias(itemList.map((x) => x.key));
    if (!r.sairam && r.erro) throw error(r.erro);
    this.log.info(`CorrerIA: ${ctx.cliente}${ctx.nome ? ` (${ctx.nome})` : ""} tirou ${r.sairam} cópias antigas`);
    return `${plural(r.sairam, "cópia saiu", "cópias saíram")} do calendário${r.faltam ? ` e ${plural(r.faltam, "falta", "faltam")}. ${r.erro}` : "."}`;
  }
};

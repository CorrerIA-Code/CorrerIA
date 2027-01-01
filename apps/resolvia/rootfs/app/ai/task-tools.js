// As ferramentas das tarefas: ver, criar, editar, concluir, apagar, trazer de volta e lembrar alguém.
import { externalValue, stepsList } from "../data/store.js";
import { dueText } from "../reports/report.js";
import { label, pinned, first, following, firstMonth, comesBackLater } from "../services/repeat-types.js";
import { holiday } from "../shared/holidays.js";
import { TIME_MAX } from "../services/per-task.js";
import { WEEK } from "./task-fields.js";
import { taskKey } from "../helpers/task-key.js";
import { NAME_MAX, splitLong } from "../helpers/long-name.js";
import { toIsoDay } from "../shared/dates.js";
import { F, has, fold, line, json, stripMark, markOf, keyOf, specOf, sameSpec, repeats, empty, ToolError, err, parseDate, parseTime, dueParts, dueFields } from "./tool-values.js";
import { MAX_LIMIT, NO_NOTES, toolList } from "./definitions.js";
import { NAME, TEXT } from "../shared/text-sizes.js";
import { personWritten } from "../shared/people-colors.js";

const NOBODY = new Set(["ninguem", "ninguem do placar", "nenhum", "sem pontos"]);
// what editar_tarefa can change
const EDITS = ["texto", "prazo", "horario", "notas", "passos", "minutos", "de_quem", "como_se_faz", "chegar_em", "repetir_dias", "repetir_semana", "repetir_dia_mes", "repetir_ano", "repetir_meses", "repetir_dias_uteis", "pontos", "comodos", "equipamentos", "externo", "mover_para"];

export const TaskTools = (Base) => class extends Base {
  /** O Alterar do Selecionar: a mesma mudança em várias tarefas, uma por uma, pelo editar (as mesmas regras). */
  async updateSeveral(a, on) {
    const ids = Array.isArray(a.ids) ? [...new Set(a.ids.filter((x) => typeof x === "string" && x.trim()))] : [];
    if (!ids.length) throw err("ids: a lista dos ids das tarefas (de resolvia_tarefas).");
    const fields = {};
    for (const k of EDITS) if (k !== "texto" && k !== "notas" && a[k] !== undefined && a[k] !== null) fields[k] = a[k];
    if (!Object.keys(fields).length) throw err(`Diga o que muda: ${EDITS.filter((k) => k !== "texto" && k !== "notas").join(", ")}.`);
    const failures = [];
    let doneList = 0;
    for (const id of ids) {
      try {
        await this.editar({ id, ...fields }, on);
        doneList += 1;
      } catch (e) {
        if (!(e instanceof ToolError)) throw e;
        failures.push(`${id}: ${e.message}`);
      }
    }
    if (!doneList) throw err(`Nenhuma mudou. ${failures.join(" ")}`);
    return `${doneList} ${doneList === 1 ? "tarefa alterada" : "tarefas alteradas"}.${failures.length ? ` Não deu em ${failures.length}: ${failures.join(" ")}` : ""}`;
  }

  /** O Apagar do Selecionar: cada tarefa pelo apagar (as mesmas regras); o que não dá vem dito. */
  async deleteSeveral(a) {
    const ids = Array.isArray(a.ids) ? [...new Set(a.ids.filter((x) => typeof x === "string" && x.trim()))] : [];
    if (!ids.length) throw err("ids: a lista dos ids das tarefas (de resolvia_tarefas).");
    const failures = [];
    let doneList = 0;
    for (const id of ids) {
      try {
        await this.apagar({ id });
        doneList += 1;
      } catch (e) {
        if (!(e instanceof ToolError)) throw e;
        failures.push(`${id}: ${e.message}`);
      }
    }
    if (!doneList) throw err(`Nenhuma foi apagada. ${failures.join(" ")}`);
    return `${doneList} ${doneList === 1 ? "tarefa apagada" : "tarefas apagadas"}.${failures.length ? ` Não deu em ${failures.length}: ${failures.join(" ")}` : ""}`;
  }

  /** O tempo de uma tarefa; o palpite da IA, só com ela ligada, como na tela. */
  timeOf(listId, summary, on) {
    const t = this.c.store.ofTask("tempos", listId, summary);
    return t && t.ia && on.ia === false ? null : t;
  }

  /**
   * A task by its id ("todo.casa:u3") or its name (in the list given, or in all of them; the pending one first).
   * Returns {list, item}.
   */
  async findTask(lists, a) {
    const id = line(a.id, 600);
    if (!id) throw err("Falta o id da tarefa.");
    const m = /^(todo\.[a-z0-9_]+):(.+)$/.exec(id);
    if (m) {
      const list = lists.find((l) => l.id === m[1]);
      const item = list && (await this.items(list)).find((i) => keyOf(i) === m[2]);
      if (!item) throw err(`Tarefa não encontrada: ${id}. Busque com resolvia_tarefas.`);
      return { list, item };
    }
    const where = a.lista ? [this.findList(lists, a.lista)] : lists.filter((l) => !l.unavailable);
    const n = taskKey(id);
    const all = [];
    for (const list of where) for (const item of await this.items(list)) all.push({ list, item });
    const same = all.filter((x) => taskKey(x.item.summary) === n);
    let hit = same.length ? same : all.filter((x) => taskKey(x.item.summary).includes(n));
    if (hit.length > 1) {
      const pending = hit.filter((x) => x.item.status !== "completed");
      if (pending.length) hit = pending;
    }
    if (hit.length === 1) return hit[0];
    if (!hit.length) throw err(`Tarefa não encontrada: ${id}. Busque com resolvia_tarefas.`);
    throw err(`Mais de uma tarefa com esse nome: ${hit.slice(0, 10).map((x) => `${x.item.summary} (${x.list.name}, id ${x.list.id}:${keyOf(x.item)})`).join("; ")}. Use o id.`);
  }

  /** A task as the AI reads it: id, list, name, situation, deadline and what is on in the app. */
  view(list, item, on, now = this.now()) {
    const out = { id: `${list.id}:${keyOf(item)}`, lista: list.name, texto: line(item.summary, 255), situacao: item.status === "completed" ? "concluída" : "pendente" };
    const due = dueParts(item.due);
    if (due) {
      const when = due.time ? `${due.date} ${due.time}` : due.date;
      if (list.due) {
        out.prazo = when;
        if (holiday(due.date)) out.prazo_feriado = holiday(due.date);
        if (item.status !== "completed" && dueText(item.due, now.getTime()).late) out.atrasada = true;
      } else out.data = when; // the dates of this list are information, not deadlines
    }
    const notes = stripMark(item.description);
    if (notes) out.notas = notes.slice(0, 300);
    const st = this.c.store;
    const mirrored = this.c.placar.mirrored(list.id, item.uid);
    if (mirrored) out.cronologia = mirrored.tipo === "rotina" ? "rotina (vem do CronologIA)" : "manutenção (vem do CronologIA)";
    const rule = on.repeat ? this.ruleOf(list.id, item) : null;
    if (rule) {
      out.repete = label(rule);
      if (rule.reopen_at) out.volta_em = toIsoDay(new Date(rule.reopen_at));
      if (rule.reopen_at && rule.next_due) out.proximo_prazo = rule.next_due;
    }
    const pts = on.points ? (mirrored ? mirrored.pontos : st.pointsFor(list.id, item.summary)) : 0;
    if (pts) out.pontos = pts;
    if (on.rooms) {
      const rooms = st.roomsFor(list.id, item.summary).map((id) => this.c.inventaria.nameOf(id)).filter(Boolean);
      if (rooms.length) out.comodos = rooms;
    }
    if (on.equips) {
      const eq = st.equipsFor(list.id, item.summary).map((id) => (this.c.inventaria.state.itens.find((i) => i.id === id) || {}).nome).filter(Boolean);
      if (eq.length) out.equipamentos = eq;
    }
    const ext = on.ext ? st.externalFor(list.id, item.summary) : null;
    if (ext) out.externo = ext === true ? "sim" : ext;
    // The photos of the task (taken or chosen on the screen): how many
    const photos = st.photosFor ? st.photosFor(list.id, item.summary).length : 0;
    if (photos) out.fotos = photos;
    const steps = st.stepsFor(list.id, item.summary);
    if (steps.length) out.passos = steps.map((p) => ({ passo: p.t, feito: p.f }));
    const duration = on.tempo ? this.timeOf(list.id, item.summary, on) : null;
    if (duration) Object.assign(out, { minutos: duration.m, ...(duration.ia ? { minutos_palpite: true } : {}) });
    const owner = on.dividir ? st.ofTask("quem", list.id, item.summary) : null;
    if (owner) out.de_quem = owner;
    const sheet = on.folha ? st.ofTask("folhas", list.id, item.summary) : null;
    if (sheet) out.como_se_faz = sheet.titulo;
    const arrive = this.placeNames(st.arriveFor(list.id, item.summary));
    if (arrive.length) out.chegar_em = arrive;
    return out;
  }

  /** What the person said about a task, checked against the list and what is on (before anything is done). */
  fields(a, on, list, { edit = false, item = null } = {}) {
    const f = {};
    // something for what is off in the app: refused (an empty value is as if nothing came)
    const off = (k, why) => {
      if (!empty(a[k])) throw err(`${why} desligado no ResolvIA.`);
    };
    if (on.due) {
      if (a.prazo !== undefined && a.prazo !== null) {
        const clear = edit && ["", "sem", "sem prazo", "nenhum"].includes(fold(a.prazo));
        if (!clear && !has(list.features, F.DUE_DATE) && !has(list.features, F.DUE_DATETIME)) throw err(`A lista ${list.name} não aceita prazo.`);
        f.date = clear ? null : parseDate(a.prazo, this.now());
      }
      if (a.horario !== undefined && a.horario !== null) {
        f.time = fold(a.horario) === "" || fold(a.horario) === "dia todo" ? null : parseTime(a.horario);
        if (f.time && !has(list.features, F.DUE_DATETIME)) throw err(`A lista ${list.name} não aceita horário, só a data.`);
        const date = "date" in f ? f.date : (dueParts(item && item.due) || {}).date;
        if (f.time && !date) throw err("Diga também o prazo (o horário é do dia do prazo).");
      }
    } else off("prazo", "Controlar prazos está"), off("horario", "Controlar prazos está");
    // desligada, a tarefa que já tem uma observação fica com ela: nada aqui a muda
    if (!on.notes) {
      if (!empty(a.notas)) throw err(NO_NOTES);
    } else if (a.notas !== undefined && a.notas !== null) {
      if (!has(list.features, F.DESCRIPTION)) throw err(`A lista ${list.name} não aceita notas.`);
      f.notes = String(a.notas).replace(/\r/g, "").trim();
      if (f.notes.length > TEXT) throw err(`notas: até ${TEXT} letras (o texto tem ${f.notes.length}).`);
    }
    if (a.passos !== undefined && a.passos !== null) f.passos = stepsList(Array.isArray(a.passos) ? a.passos : String(a.passos).split(/\r?\n/));
    if (on.tempo) {
      if (a.minutos !== undefined && a.minutos !== null) {
        const n = Number(a.minutos);
        if (!Number.isInteger(n) || n < (edit ? 0 : 1) || n > TIME_MAX) throw err(`minutos: de ${edit ? 0 : 1} a ${TIME_MAX}.`);
        f.tempo = n ? { m: n } : null;
      }
    } else off("minutos", "Tenho um tempinho está");
    if (on.dividir) {
      if (a.de_quem !== undefined && a.de_quem !== null) f.dono = String(a.de_quem).trim() || null;
    } else off("de_quem", "Dividir as tarefas está");
    if (!on.folha) off("como_se_faz", "Como se faz está");
    if (a.chegar_em !== undefined && a.chegar_em !== null) f.chegar = this.placeIds(a.chegar_em);
    if (on.repeat) {
      const given = ["repetir_dias", "repetir_semana", "repetir_dia_mes", "repetir_ano", "repetir_meses"].filter((k) => a[k] !== undefined && a[k] !== null);
      if (given.length > 1) throw err("Use um só: repetir_dias, repetir_semana, repetir_dia_mes, repetir_ano ou repetir_meses.");
      if (given[0] === "repetir_dias") {
        const n = Number(a.repetir_dias);
        if (!Number.isInteger(n) || n < (edit ? 0 : 1) || n > 365) throw err(`repetir_dias: de ${edit ? 0 : 1} a 365.`);
        f.repeat = { days: n };
      } else if (given[0] === "repetir_semana") {
        const days = (Array.isArray(a.repetir_semana) ? a.repetir_semana : String(a.repetir_semana).split(",")).map((x) => String(x).trim()).filter(Boolean);
        if (!days.length && !edit) throw err('repetir_semana: os dias da semana, como ["segunda"].');
        try {
          f.repeat = days.length ? pinned("semana", days) : { days: 0 };
        } catch {
          throw err(`repetir_semana: os dias da semana (${WEEK.join(", ")}).`);
        }
      } else if (given[0] === "repetir_dia_mes") {
        const n = Number(a.repetir_dia_mes);
        if (!Number.isInteger(n) || n < (edit ? 0 : 1) || n > 31) throw err(`repetir_dia_mes: de ${edit ? 0 : 1} a 31.`);
        f.repeat = n ? { tipo: "mes", dia: n } : { days: 0 };
      } else if (given[0] === "repetir_ano") {
        const v = String(a.repetir_ano).trim();
        const [, day, month] = /^(\d{1,2})\/(\d{1,2})$/.exec(v) || [];
        if (!v && !edit) throw err("repetir_ano: o dia e o mês, DD/MM (10/01).");
        try {
          f.repeat = v ? pinned("ano", null, day, { mes: month }) : { days: 0 };
        } catch {
          throw err("repetir_ano: o dia e o mês, DD/MM (10/01).");
        }
      } else if (given[0] === "repetir_meses") {
        const n = Number(a.repetir_meses);
        if (!Number.isInteger(n) || n > 120 || (n < 2 && !(edit && n === 0))) throw err(`repetir_meses: ${edit ? "0 ou " : ""}de 2 a 120.`);
        const today = toIsoDay(this.now());
        const dueDate = ("date" in f ? f.date : ((item && dueParts(item.due)) || {}).date) || null;
        const day = Number((dueDate || today).slice(8));
        f.repeat = n ? { tipo: "meses", cada: n, dia: day, desde: dueDate ? dueDate.slice(0, 7) : firstMonth(day, today) } : { days: 0 };
      }
      if (a.repetir_dias_uteis !== undefined && a.repetir_dias_uteis !== null) {
        const base = f.repeat || (edit && item ? specOf(this.ruleOf(list.id, item)) : null);
        if (!repeats(base)) throw err("repetir_dias_uteis vale com uma repetição (repetir_dias, repetir_semana, repetir_dia_mes, repetir_ano ou repetir_meses).");
        const { uteis: workdays, ...rest } = base;
        f.repeat = { ...rest, uteis: a.repetir_dias_uteis === true };
      }
      if (repeats(f.repeat) && !has(list.features, F.UPDATE) && !has(list.features, F.CREATE)) throw err(`A lista ${list.name} não deixa repetir.`);
      // a fixed one on a task without a deadline starts on its first day (as on the screen)
      const canDue = has(list.features, F.DUE_DATE) || has(list.features, F.DUE_DATETIME);
      if (f.repeat && f.repeat.tipo && on.due && canDue && !("date" in f) && !(item && item.due)) f.date = first(f.repeat, toIsoDay(this.now()));
    } else for (const k of ["repetir_dias", "repetir_semana", "repetir_dia_mes", "repetir_ano", "repetir_meses", "repetir_dias_uteis"]) off(k, "Repetir tarefas está");
    if (on.points) {
      if (a.pontos !== undefined && a.pontos !== null) {
        const n = Number(a.pontos);
        if (!Number.isInteger(n) || n < 0 || n > 1000) throw err("pontos: de 0 a 1000.");
        f.points = n;
      }
    } else off("pontos", "Usar recompensas está");
    if (on.rooms) {
      if (a.comodos !== undefined && a.comodos !== null) f.rooms = this.roomIds(a.comodos);
    } else off("comodos", "Usar cômodos está");
    if (on.equips) {
      if (a.equipamentos !== undefined && a.equipamentos !== null) f.equips = this.equipIds(a.equipamentos);
    } else off("equipamentos", "Usar equipamentos está");
    if (on.ext) {
      if (a.externo !== undefined && a.externo !== null) f.ext = ["sim", "true"].includes(fold(a.externo)) ? true : externalValue(String(a.externo));
    } else off("externo", "Serviços externos está");
    return f;
  }

  /** A folha dita em como_se_faz, para os extras ({} sem dizer; null tira). */
  async spokenSheet(a, on) {
    if (!on.folha || a.como_se_faz === undefined || a.como_se_faz === null) return {};
    try {
      return { folha: await this.c.folha(String(a.como_se_faz)) };
    } catch (e) {
      throw err(`como_se_faz: ${e.message}`);
    }
  }

  /** The new items of a list after an add (by uid, in order), matched to the names added. */
  async newItems(list, before, names) {
    const fresh = (await this.items(list)).filter((i) => !before.has(keyOf(i)));
    return names.map((name) => {
      const k = fresh.findIndex((i) => i.summary === name);
      return k >= 0 ? fresh.splice(k, 1)[0] : null;
    });
  }

  /** What the app keeps for a task (repeat, points, rooms, equipment, Serviço externo), as the screen saves it. */
  saveExtras(list, summary, uid, f, previous = null) {
    const st = this.c.store;
    if (repeats(f.repeat)) this.c.recurring.setRule({ entity_id: list.id, uid, summary, ...f.repeat });
    if (f.points !== undefined) st.setPoints(list.id, summary, f.points, previous);
    if (f.rooms !== undefined) st.setRoom(list.id, summary, f.rooms, previous);
    if (f.equips !== undefined) {
      st.setEquip(list.id, summary, f.equips, previous);
      this.c.roomsFromEquips(list.id, summary);
    }
    if (f.ext !== undefined) st.setExternal(list.id, summary, f.ext, previous);
    if (f.passos !== undefined) st.setSteps(list.id, summary, f.passos, previous);
    if (f.tempo !== undefined) st.putInTasks("tempos", [{ entity_id: list.id, summary, valor: f.tempo, previous_summary: previous }]);
    if (f.dono !== undefined) st.putInTasks("quem", [{ entity_id: list.id, summary, valor: f.dono, previous_summary: previous }]);
    if (f.nao !== undefined) st.putInTasks("nao_faz", [{ entity_id: list.id, summary, valor: f.nao, previous_summary: previous }]);
    if (f.folha !== undefined) st.putInTasks("folhas", [{ entity_id: list.id, summary, valor: f.folha, previous_summary: previous }]);
    if (f.chegar !== undefined) st.setArrive(list.id, summary, f.chegar, previous);
    // The photos go along with a rename or a move (the tools don't add or take photos: that is on the screen)
    if (f.photos !== undefined && st.setPhotos) st.setPhotos(list.id, summary, f.photos, previous);
  }

  /** The extras as words, for the confirmation ("prazo 2026-11-09 · repete toda semana · 10 pontos"). */
  extrasText(list, item, on) {
    const v = this.view(list, item, on);
    return [
      v.prazo || v.data ? `prazo ${v.prazo || v.data}` : "",
      v.repete ? `repete ${v.repete}` : "",
      v.pontos ? `${v.pontos} pontos` : "",
      ...(v.comodos || []),
      ...(v.equipamentos || []),
      v.externo ? (v.externo === "sim" ? "serviço externo" : `serviço externo: ${v.externo}`) : "",
      v.passos ? `passos: ${v.passos.filter((p) => p.feito).length} de ${v.passos.length} feitos` : "",
      v.minutos ? `${v.minutos} min` : "",
      v.chegar_em ? `lembrar ao chegar em ${v.chegar_em.join(" ou ")}` : "",
      v.como_se_faz ? `como se faz: ${v.como_se_faz}` : "",
    ].filter(Boolean);
  }

  writable(list, flag, what) {
    if (list.unavailable) throw err(`A lista ${list.name} está indisponível no Home Assistant agora.`);
    if (!has(list.features, flag)) throw err(`A lista ${list.name} não deixa ${what}.`);
  }

  async tarefas(a, on) {
    const now = this.now();
    const lists = await this.lists();
    const pick = a.lista ? [this.findList(lists, a.lista)] : lists.filter((l) => !l.hidden && !l.unavailable);
    const status = a.situacao === "concluidas" || a.situacao === "todas" ? a.situacao : "pendentes";
    if (a.quando && !on.due) throw err("Controlar prazos está desligado no ResolvIA.");
    const when = a.quando ? String(a.quando) : "";
    if (when && !["atrasadas", "hoje", "proximos_7_dias", "sem_prazo", "com_prazo"].includes(when)) throw err("quando: atrasadas, hoje, proximos_7_dias, sem_prazo ou com_prazo.");
    if (a.comodo && !on.rooms) throw err("Usar cômodos está desligado no ResolvIA.");
    const room = a.comodo ? this.roomIds(a.comodo)[0] : null;
    if (a.equipamento && !on.equips) throw err("Usar equipamentos está desligado no ResolvIA.");
    const equip = a.equipamento ? this.spokenEquip(a.equipamento) : null;
    const search = fold(a.busca);
    const limit = Math.max(1, Math.min(MAX_LIMIT, Math.round(Number(a.limite)) || 200));
    const skip = Math.max(1, Math.round(Number(a.a_partir_de)) || 1) - 1; // quantas já vieram na resposta de antes
    let stopPoint = 0;
    if (a.na_lista_ha_dias != null) {
      stopPoint = Math.round(Number(a.na_lista_ha_dias));
      if (!(stopPoint >= 1 && stopPoint <= 3650)) throw err("na_lista_ha_dias: um número de 1 a 3650.");
      if (status !== "pendentes") throw err("na_lista_ha_dias vale só para as pendentes.");
    }
    const ages = stopPoint && this.c.ages ? this.c.ages() : {};
    const found = [];
    for (const l of pick) {
      for (const i of await this.items(l)) {
        if (!String(i.summary).trim()) continue;
        const done = i.status === "completed";
        if ((status === "pendentes" && done) || (status === "concluidas" && !done)) continue;
        if (search && !fold(i.summary).includes(search) && !fold(stripMark(i.description)).includes(search)) continue;
        if (room && !this.c.store.roomsFor(l.id, i.summary).includes(room)) continue;
        if (equip && !this.c.store.equipsFor(l.id, i.summary).includes(equip)) continue;
        const d = l.due && i.due ? dueText(i.due, now.getTime()) : null;
        if (when) {
          const ok = { atrasadas: d && d.late && !done, hoje: d && !d.late && d.days === 0, proximos_7_dias: d && !d.late && d.days >= 0 && d.days < 7, sem_prazo: !d, com_prazo: !!d }[when];
          if (!ok) continue;
        }
        let seen = 0;
        if (stopPoint) {
          seen = Number((ages[l.id] || {})[i.uid]) || 0;
          const days = seen ? Math.floor((now.getTime() - seen) / 86400000) : 0;
          if (days < stopPoint) continue;
          found.push({ done, at: seen, v: { ...this.view(l, i, on, now), na_lista_ha_dias: days } });
          continue;
        }
        found.push({ done, at: d ? Date.parse(i.due.length > 10 ? i.due : `${i.due}T00:00:00`) : Infinity, v: this.view(l, i, on, now) });
      }
    }
    // the pending ones first (late first, then by deadline; the ones without a deadline in the order of their list)
    found.sort((x, y) => Number(x.done) - Number(y.done) || x.at - y.at);
    // Os sinais ruins da casa (as rondas do CorrerIA leem as tarefas), sem lista escolhida
    const s = a.lista ? [] : this.signalsText();
    const silentList = this.noResponse(a.lista ? pick : lists, !!a.lista);
    return json({ encontradas: found.length, mostrando: Math.max(0, Math.min(limit, found.length - skip)), ...(skip + limit < found.length ? { proximo: skip + limit + 1 } : {}), ...(silentList.length ? { listas_sem_resposta: silentList } : {}), ...(s.length ? { sinais: s } : {}), tarefas: found.slice(skip, skip + limit).map((x) => x.v) });
  }

  async criar(a, on, photos = []) {
    const lists = await this.lists();
    if (!line(a.lista)) throw err(`Falta a lista. As listas: ${lists.map((l) => `${l.name} (${l.id})`).join(", ") || "nenhuma"}.`);
    const list = this.findList(lists, a.lista);
    this.writable(list, F.CREATE, "criar tarefas");
    // A linha com mais de 255 letras: o nome até ali, e o resto nas notas dela
    const rows = [...new Set(String(a.texto ?? "").split(/\r?\n/).map((s) => line(s, Infinity)).filter(Boolean))].map(splitLong);
    const names = rows.map((r) => r.name);
    if (!names.length) throw err("Falta o texto da tarefa.");
    const f = { ...this.fields(a, on, list), ...(await this.spokenSheet(a, on)) };
    const items = await this.items(list);
    const before = new Set(items.map(keyOf));
    const twins = names.map((n) => items.find((i) => i.status !== "completed" && taskKey(i.summary) === taskKey(n))).filter(Boolean);
    const data = dueFields(list.features, f.date, f.time, false);
    const notes = rows.map((r) => [r.rest, f.notes].filter(Boolean).join("\n\n"));
    const tooLong = notes.find((n) => n.length > TEXT);
    if (tooLong) throw err(`texto: a linha é comprida demais (as notas vão até ${TEXT} letras, e sobraram ${tooLong.length}). Divida em mais de uma tarefa.`);
    for (const [k, name] of names.entries()) await this.c.call("add_item", { item: name, ...data, ...(notes[k] ? { description: notes[k] } : {}) }, list.id);
    const made = await this.newItems(list, before, names);
    names.forEach((name, k) => this.saveExtras(list, name, made[k] && made[k].uid, f));
    this.c.changed();
    const shown = names.map((name, k) => made[k] || { summary: name, status: "needs_action" });
    let txt;
    if (names.length === 1) {
      const extras = this.extrasText(list, shown[0], on);
      txt = `Criada em ${list.name}: ${names[0]}${extras.length ? ` · ${extras.join(" · ")}` : ""}.${made[0] ? ` id: ${list.id}:${keyOf(made[0])}` : ""}`;
    } else {
      const extras = this.extrasText(list, shown[0], on);
      txt = `Criadas ${names.length} tarefas em ${list.name}${extras.length ? ` (${extras.join(" · ")})` : ""}: ${names.map((n, k) => (made[k] ? `${n} (id ${list.id}:${keyOf(made[k])})` : n)).join(", ")}.`;
    }
    if (rows.some((r) => r.rest)) txt += `\nO nome vai até ${NAME_MAX} letras: o resto ficou nas notas.`;
    if (twins.length) txt += `\nAtenção: já havia ${twins.length === 1 ? "uma tarefa pendente igual" : "tarefas pendentes iguais"} (${twins.map((t) => `${t.summary}, id ${list.id}:${keyOf(t)}`).join("; ")}). Se foi engano, apague uma delas.`;
    if (photos.length) txt += `\n${this.storePhotos(list, names[0], photos)}`;
    return txt;
  }

  async editar(a, on, photos = []) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    if (this.c.placar.mirrored(list.id, item.uid)) throw err(`${item.summary} vem do CronologIA: para editar, use o CronologIA. Aqui dá para concluir ou apagar.`);
    // Só as fotos (a tarefa não muda): guarda e pronto
    if (photos.length && !EDITS.some((k) => a[k] !== undefined && a[k] !== null)) return this.storePhotos(list, item.summary, photos);
    if (!EDITS.some((k) => a[k] !== undefined && a[k] !== null)) {
      const can = Object.keys(toolList(on).find((t) => t.nome === "editar_tarefa").entrada.properties).filter((k) => k !== "id" && k !== "lista");
      throw err(`Diga o que muda: ${can.join(", ")}.`);
    }
    if (!on.notes && !EDITS.some((k) => k !== "notas" && a[k] !== undefined && a[k] !== null)) throw err(NO_NOTES);
    const target = a.mover_para ? this.findList(lists, a.mover_para, "Lista de destino") : list;
    const f = { ...this.fields(a, on, target, { edit: true, item }), ...(await this.spokenSheet(a, on)) };
    if (on.equips && f.equips === undefined) this.itemRoom(f.rooms, this.c.store.equipsFor(list.id, item.summary));
    if (line(a.texto, Infinity).length > NAME_MAX) throw err(`texto: até ${NAME_MAX} letras. Ponha o resto em notas.`);
    const summary = line(a.texto) || item.summary;
    const due = dueParts(item.due) || {};
    const date = "date" in f ? f.date : due.date;
    const time = date ? ("time" in f ? f.time : due.time) : null;
    const notes = f.notes !== undefined ? f.notes : stripMark(item.description);
    const st = this.c.store;
    const rule = this.ruleOf(list.id, item);
    // what the app keeps by the name of the task: it goes along with a rename or a move, with its option on or off (as on
    // the screen)
    const had = {
      points: st.pointsFor(list.id, item.summary),
      rooms: st.roomsFor(list.id, item.summary),
      equips: st.equipsFor(list.id, item.summary),
      ext: st.externalFor(list.id, item.summary),
      photos: st.photosFor ? st.photosFor(list.id, item.summary) : undefined,
      passos: st.stepsFor(list.id, item.summary),
      tempo: st.ofTask("tempos", list.id, item.summary),
      dono: st.ofTask("quem", list.id, item.summary),
      nao: st.ofTask("nao_faz", list.id, item.summary),
      folha: st.ofTask("folhas", list.id, item.summary),
      chegar: st.arriveFor(list.id, item.summary),
    };
    // outra com o mesmo nome fica com o que é dela
    const stays = (await this.items(list)).some((i) => keyOf(i) !== keyOf(item) && taskKey(i.summary) === taskKey(item.summary));
    if (f.passos) f.passos = f.passos.map((p) => had.passos.find((x) => taskKey(x.t) === taskKey(p.t)) || p); // o que já estava feito continua feito
    const was = this.extrasText(list, item, on);
    if (target.id !== list.id) {
      this.writable(list, F.DELETE, "tirar tarefas (para mover)");
      this.writable(target, F.CREATE, "receber tarefas");
      const dropped = [];
      if (date && !has(target.features, F.DUE_DATE) && !has(target.features, F.DUE_DATETIME)) dropped.push("o prazo");
      if (notes && !has(target.features, F.DESCRIPTION)) dropped.push("as notas");
      const beforeIds = new Set((await this.items(target)).map(keyOf));
      const data = { item: summary, ...dueFields(target.features, date, time, false) };
      if (notes && has(target.features, F.DESCRIPTION)) data.description = notes;
      const done = item.status === "completed";
      await this.c.call("add_item", data, target.id, done ? { feita: { entity_id: list.id, uid: item.uid } } : {}); // a concluída chega concluída
      const [made] = await this.newItems(target, beforeIds, [summary]);
      this.saveExtras(target, summary, made && made.uid, {
        repeat: f.repeat !== undefined ? f.repeat : rule ? specOf(rule) : undefined,
        points: f.points ?? had.points,
        rooms: f.rooms ?? had.rooms,
        equips: f.equips ?? had.equips,
        ext: f.ext !== undefined ? f.ext : had.ext,
        photos: had.photos && had.photos.length ? had.photos : undefined,
        passos: f.passos ?? had.passos,
        tempo: f.tempo !== undefined ? f.tempo : had.tempo,
        dono: f.dono !== undefined ? f.dono : had.dono,
        nao: had.nao,
        folha: f.folha !== undefined ? f.folha : had.folha,
        chegar: f.chegar ?? had.chegar,
      });
      // what the task had here goes away with it
      if (rule) this.c.recurring.setRule({ entity_id: list.id, uid: rule.uid, summary: rule.match || rule.summary, days: 0 });
      if (!stays) this.saveExtras(list, item.summary, null, { points: 0, rooms: [], equips: [], ext: null, photos: had.photos && had.photos.length ? [] : undefined, passos: [], tempo: null, dono: null, nao: null, folha: null, chegar: [] });
      await this.c.call("remove_item", { item: [keyOf(item)] }, list.id, { fica: true });
      this.c.changed();
      const now = this.extrasText(target, made || { summary, status: "needs_action" }, on);
      return `Movida de ${list.name} para ${target.name}: ${summary}${now.length ? ` · ${now.join(" · ")}` : ""}.${made ? ` id: ${target.id}:${keyOf(made)}` : ""}${dropped.length ? `\nA lista ${target.name} não aceita ${dropped.join(" nem ")}: ficou de fora.` : ""}${done && made && made.status !== "completed" ? `\nEla estava concluída, mas ficou pendente em ${target.name}.` : ""}${photos.length ? `\n${this.storePhotos(target, summary, photos)}` : ""}`;
    }
    const data = { item: keyOf(item) };
    if (summary !== item.summary) data.rename = summary;
    if (notes !== stripMark(item.description)) data.description = [notes, markOf(item.description)].filter(Boolean).join(" ") || null;
    if ((due.date || null) !== (date || null) || (due.time || null) !== (time || null)) Object.assign(data, dueFields(list.features, date, time, true));
    if (Object.keys(data).length > 1) {
      this.writable(list, F.UPDATE, "editar tarefas");
      await this.c.call("update_item", data, list.id);
    }
    const prev = data.rename ? item.summary : null;
    this.saveExtras(list, summary, item.uid, { ...(prev ? had : {}), ...f, repeat: undefined }, stays ? null : prev);
    if (f.repeat !== undefined && !sameSpec(f.repeat, rule)) this.c.recurring.setRule({ entity_id: list.id, uid: item.uid, summary, ...f.repeat });
    this.c.changed();
    const now = this.extrasText(list, { ...item, summary, due: date ? (time ? `${date}T${time}:00` : date) : undefined }, on);
    return `Alterada em ${list.name}: ${summary}${now.length ? ` · ${now.join(" · ")}` : ""}. Antes: ${[item.summary, ...was].join(" · ")}. id: ${list.id}:${keyOf(item)}${photos.length ? `\n${this.storePhotos(list, summary, photos)}` : ""}`;
  }

  /** Lembrar alguém: quem recebe, pelo nome; quem pediu vai no aviso. */
  async remindSomeone(a, person) {
    const { list, item } = await this.findTask(await this.lists(), a);
    const allItems = await this.c.recipients();
    const to = personWritten(allItems, line(a.pessoa, NAME)); // o primeiro nome só vale quando é de uma pessoa
    if (!to) throw err(`Não achei essa pessoa no Home Assistant: ${line(a.pessoa, 40) || "(sem nome)"}. Há: ${allItems.map((r) => r.name).join(", ")}.`);
    try {
      const r = await this.c.lembrar(`${list.id}:${keyOf(item)}`, to.id, line(person && person.nome, 40));
      return `Lembrete enviado para o celular de ${r.para}: ${r.nome}.`;
    } catch (e) {
      throw e.code ? err(e.message) : e;
    }
  }

  /** O Concluir do lembrete no celular: por quem recebeu; fora do placar, conclui sem os pontos. */
  async completeViaPhone(id, person) {
    const on = this.c.on();
    try {
      return await this.concluir({ id }, on, person);
    } catch (e) {
      if (!on.points || !(e instanceof ToolError)) throw e;
      return this.concluir({ id, quem: "ninguém" }, on, person);
    }
  }

  /** Um passo da tarefa, pelo texto dele (inteiro, ou um trecho que só um deles tem). */
  setStepMark(list, item, text, done) {
    const steps = this.c.store.stepsFor(list.id, item.summary);
    if (!steps.length) throw err(`${item.summary} não tem passos.`);
    const n = fold(text);
    const similars = steps.filter((x) => fold(x.t).includes(n));
    const p = steps.find((x) => fold(x.t) === n) || (similars.length === 1 ? similars[0] : null);
    if (!p) throw err(`Não achei esse passo em ${item.summary}: ${text}. Os passos: ${steps.map((x) => x.t).join("; ")}.`);
    const now = this.c.store.markStep(list.id, item.summary, p.t, done);
    this.c.changed();
    return `${done ? "Passo feito" : "Passo por fazer"} em ${item.summary}: ${p.t}. ${now.filter((x) => x.f).length} de ${now.length} feitos.`;
  }

  async concluir(a, on, person) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    const done = a.concluida !== false && fold(a.concluida) !== "false";
    if (line(a.passo, 200)) return this.setStepMark(list, item, line(a.passo, 200), done);
    this.writable(list, F.UPDATE, "concluir tarefas");
    const isDone = item.status === "completed";
    const msg = { entity_id: list.id, uid: String(keyOf(item)), summary: item.summary };
    const mirrored = this.c.placar.mirrored(list.id, item.uid);
    if (done === isDone) {
      const already = `${done ? "Já estava concluída" : "Já estava pendente"}: ${item.summary} (${list.name}).`;
      if (done || !mirrored) return already;
      // Segundos depois de concluída, a do CronologIA já está de volta na lista, com a data nova: é ele que desfaz, como no Desfazer da tela
      await this.c.pointsDone({ ...msg, done: false });
      return `${already} Vem do CronologIA: se foi concluída há menos de 30 minutos, foi desfeita${on.points ? ", com os pontos" : ""}.`;
    }
    let plan = { points: 0 };
    if (done && on.points) {
      const who = line(a.quem, 40);
      if (who && !NOBODY.has(fold(who))) {
        try {
          plan = this.c.pointsPlan({ ...msg, done: true, quem: who });
        } catch {
          const p = this.c.placar.read();
          throw err(`Essa pessoa não está no placar: ${who}. No placar: ${p.participantes.join(", ")}.`);
        }
      } else if (!who) {
        plan = this.c.pointsPlan({ ...msg, done: true, userId: person ? await this.c.userOf(person) : null });
        const byName = plan.ask && person && this.c.placar.participant(line(person.nome, 40));
        if (byName) plan = this.c.pointsPlan({ ...msg, done: true, quem: byName });
        if (plan.ask) throw err(`${item.summary} vale ${plan.points} pontos no placar: diga quem fez em quem (${plan.participantes.join(", ")}), ou quem "ninguém" para concluir sem pontos.`);
      }
    }
    await this.c.call("update_item", { item: keyOf(item), status: done ? "completed" : "needs_action" }, list.id);
    const tail = [];
    if (done && this.c.quemFez) {
      // Quem concluiu, para o Concluídas por pessoa: o do placar, o quem dito ou quem pediu
      const spoken = line(a.quem, 40);
      const name = plan.who || (spoken && !NOBODY.has(fold(spoken)) ? spoken : "");
      if (name) await this.c.quemFez(list.id, String(item.uid), name);
      else if (person && line(person.nome, 40)) await this.c.quemFez(list.id, String(item.uid), line(person.nome, 40), person);
    }
    if (done) {
      if (plan.who) {
        const r = await this.c.pointsDone({ ...msg, done: true, quem: plan.who });
        if (r.points) tail.push(`+${r.points} pontos para ${r.who}.`);
      }
      const rule = on.repeat ? this.ruleOf(list.id, item) : null;
      if (rule && !rule.tipo) tail.push(`Repete ${label(rule)}: volta sozinha em ${comesBackLater(rule, toIsoDay(this.now()))}.`);
      // a fixed one: the next day of it after the deadline (or after today), as the Recurring does
      if (rule && rule.tipo) tail.push(`Repete ${label(rule)}: volta sozinha para ${following(rule, (dueParts(item.due) || {}).date || null, toIsoDay(new Date(this.c.now())))}.`);
      if (mirrored) tail.push("Vem do CronologIA: fica feita lá também.");
      return `Concluída: ${item.summary} (${list.name}).${tail.length ? ` ${tail.join(" ")}` : ""}`;
    }
    if (mirrored || (on.points && this.c.store.pointsFor(list.id, item.summary))) {
      await this.c.pointsDone({ ...msg, done: false });
      if (on.points) tail.push("Os pontos de hoje saíram.");
    }
    return `Voltou para pendente: ${item.summary} (${list.name}).${tail.length ? ` ${tail.join(" ")}` : ""}`;
  }

  async apagar(a) {
    const lists = await this.lists();
    const { list, item } = await this.findTask(lists, a);
    this.writable(list, F.DELETE, "apagar tarefas");
    const rule = this.ruleOf(list.id, item);
    await this.c.call("remove_item", { item: [keyOf(item)] }, list.id);
    if (rule) this.c.recurring.setRule({ entity_id: list.id, uid: rule.uid, summary: rule.match || rule.summary, days: 0 });
    this.c.changed();
    const g = this.c.guardado ? this.c.guardado(list.id, item.summary) : null;
    return `Apagada: ${item.summary} (${list.name}).${rule ? " Não se repete mais." : ""}${g ? ` Para desfazer: resolvia_trazer_de_volta, id ${g.id}.` : ""}`;
  }

  apagados() {
    const l = this.c.apagados();
    if (!l.length) return "Nenhuma tarefa apagada.";
    return json({ apagados: l.map((x) => ({ id: x.id, tarefa: x.item.summary, lista: x.nome, apagada_em: toIsoDay(new Date(x.em)), ...(x.item.due ? { prazo: x.item.due.slice(0, 10) } : {}) })) });
  }

  /** Como o Trazer de volta da tela: a tarefa, a repetição e tudo o que o app guardava dela. */
  async bringBack(a) {
    const x = this.c.apagados().find((i) => i.id === String(a.id || "").trim());
    if (!x) throw err("Não está nos Apagados: já voltou, ou passou do prazo. Veja resolvia_apagados.");
    const list = (await this.lists()).find((l) => l.id === x.lista);
    if (!list) throw err(`A lista ${x.nome} não existe mais. Crie a tarefa de novo em outra lista (resolvia_criar_tarefa).`);
    this.writable(list, F.CREATE, "criar tarefas");
    const { item, tinha: had } = x;
    const due = dueParts(item.due) || {};
    const before = new Set((await this.items(list)).map(keyOf));
    const data = { item: item.summary, ...dueFields(list.features, due.date, due.time, false) };
    if (item.description && has(list.features, F.DESCRIPTION)) data.description = item.description;
    await this.c.call("add_item", data, list.id, { volta: x.id });
    const [made] = await this.newItems(list, before, [item.summary]);
    const { regra: ruleDef, ext, ...rest } = had;
    if (ruleDef) this.c.recurring.setRule({ entity_id: list.id, uid: made && made.uid, summary: item.summary, ...ruleDef });
    this.saveExtras(list, item.summary, made && made.uid, { ...rest, ext: ext || undefined, tempo: rest.tempo || undefined, dono: rest.dono || undefined, nao: rest.nao || undefined, folha: rest.folha || undefined });
    if (item.status === "completed" && made && has(list.features, F.UPDATE)) await this.c.call("update_item", { item: keyOf(made), status: "completed" }, list.id);
    this.c.changed();
    return `De volta em ${list.name}: ${item.summary}.${made ? ` id: ${list.id}:${keyOf(made)}` : ""}`;
  }
};

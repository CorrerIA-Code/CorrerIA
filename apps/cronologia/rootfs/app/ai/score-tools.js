// As ferramentas do placar: os pontos, os prêmios, o extrato, os deméritos e as opções das recompensas.
import { foldText, everyLabel, formatMoney } from "../services/kinds.js";
import { scoreSettings, scoreEvery } from "../services/score.js";
import { fromIsoDay } from "../shared/dates.js";
import { error, ymd, startOfDay, addDays, hm, dm, json, row, plural, parseDay } from "./tool-values.js";

export const ScoreTools = (Base) => class extends Base {
  async _recompensas(a) {
    const app = this.store.data.app || {};
    const sc = { ...scoreSettings(app), ...(app.score || {}) };
    const newItem = { enabled: !!sc.enabled, participants: [...(sc.participants || [])], period: sc.period || "semana", ...(sc.every ? { every: sc.every } : {}), anchor: sc.anchor || null, notify: sc.notify !== false, manual: !!sc.manual, remind: sc.remind || null, remind_to: sc.remind_to || null, mesada: sc.mesada || null };
    const changed = [];
    const key = (field, key, yes, no) => {
      if (a[field] === undefined) return;
      if (typeof a[field] !== "boolean") throw error(`${field}: true ou false.`);
      newItem[key] = a[field];
      changed.push(a[field] ? yes : no);
    };
    if (a.participantes !== undefined) {
      if (!Array.isArray(a.participantes)) throw error("participantes: a lista das pessoas.");
      const people = app.people || {};
      const names = [...new Set(a.participantes.map((v) => this._pessoa(v, "participantes")))];
      const pet = names.find((n) => people[n] && people[n].pet);
      if (pet) throw error(`${pet} é um pet: não entra no placar.`);
      if (names.length > 10) throw error("participantes: até 10 pessoas.");
      newItem.participants = names;
      changed.push(names.length ? `participam ${names.join(", ")}` : "ninguém participa");
    }
    key("ligado", "enabled", "placar ligado", "placar desligado");
    if (a.periodo !== undefined || a.cada !== undefined || a.unidade !== undefined) {
      // Cada (e unidade) sem o periodo é o Outro
      const kind = a.periodo === undefined ? "outro" : a.periodo;
      if (!["semana", "quinzena", "mes", "outro"].includes(kind)) throw error("periodo: semana, quinzena, mes ou outro.");
      if (kind !== "outro" && (a.cada !== undefined || a.unidade !== undefined)) throw error("cada e unidade são do periodo outro.");
      newItem.period = kind;
      delete newItem.every;
      if (kind === "outro") {
        const every = scoreEvery({ n: a.cada === undefined ? (sc.every || {}).n : a.cada, unit: a.unidade || (a.cada === undefined && sc.every ? sc.every.unit : "dias") });
        if (!every) throw error("periodo outro: mande cada (1 a 365 dias, 1 a 52 semanas, 1 a 24 meses ou 1 a 2 anos) e a unidade (dias, semanas, meses ou anos).");
        newItem.every = every;
        // conta do começo do período de agora: os pontos dele ficam
        newItem.anchor = ((this.store.data.score || {}).current || {}).start || newItem.anchor;
        changed.push(`período: a cada ${everyLabel(every)}`);
      } else changed.push(`período: ${{ semana: "a semana", quinzena: "a quinzena", mes: "o mês" }[kind]}`);
    }
    key("avisar_resultado", "notify", "o resultado vai para os celulares", "o resultado não vai para os celulares");
    key("pontuar_a_mao", "manual", "dá para pontuar à mão em Recompensas", "sem pontuar à mão");
    if (a.lembrete !== undefined) {
      const h = row(a.lembrete, 8);
      if (["nao", ""].includes(foldText(h))) {
        newItem.remind = null;
        changed.push("sem lembrete do placar");
      } else if (/^([01]\d|2[0-3]):[0-5]\d$/.test(h)) {
        newItem.remind = h;
        changed.push(`lembrete do placar às ${h}`);
      } else throw error("lembrete: HH:MM, ou nao.");
    }
    if (a.lembrete_para !== undefined) {
      if (!Array.isArray(a.lembrete_para)) throw error("lembrete_para: a lista de quem recebe (vazia: todos).");
      const names = [...new Set(a.lembrete_para.map((v) => this._pessoa(v, "lembrete_para")))];
      const outside = names.find((n) => !newItem.participants.includes(n));
      if (outside) throw error(`${outside} não participa do placar. Participam: ${newItem.participants.join(", ") || "ninguém"}.`);
      newItem.remind_to = names.length ? names : null;
      changed.push(names.length ? `o lembrete vai para ${names.join(", ")}` : "o lembrete vai para todos");
    }
    if (a.mesada !== undefined || a.valores !== undefined) {
      // A mesada pelos pontos (services/allowance.js): só com o GerencIA que tem os cofrinhos; os valores ligam
      if (a.mesada !== undefined && typeof a.mesada !== "boolean") throw error("mesada: true ou false.");
      const on = a.mesada === undefined ? true : a.mesada;
      if (on && !this.gerenciaOn()) throw error("A mesada precisa do GerencIA: ligue a integração em Mais › Configurações › Integrações.");
      if (on && !this.home.mesada.cofrinhos()) throw error("A mesada precisa do GerencIA 1.209.0 ou mais novo, aberto.");
      const peopleList = { ...((newItem.mesada || {}).pessoas || {}) };
      for (const v of Array.isArray(a.valores) ? a.valores : []) {
        const name = this._pessoa(v && v.pessoa, "valores");
        if (!newItem.participants.includes(name)) throw error(`${name} não participa do placar. Participam: ${newItem.participants.join(", ") || "ninguém"}.`);
        const src = peopleList[name] || { fixo: 0, ponto: 0 };
        for (const [k, field] of [["por_periodo", "fixo"], ["por_ponto", "ponto"]]) {
          if (v[k] === undefined) continue;
          if (!Number.isFinite(v[k]) || v[k] < 0) throw error(`${k}: um valor em reais, de zero para cima.`);
          src[field] = v[k];
        }
        peopleList[name] = src;
        changed.push(`a mesada de ${name}: ${formatMoney(src.fixo)} por período e ${formatMoney(src.ponto)} por ponto`);
      }
      if (a.mesada !== undefined) changed.push(on ? "mesada pelos pontos ligada" : "mesada pelos pontos desligada");
      newItem.mesada = { on, pessoas: peopleList };
    }
    if (!changed.length) throw error("Nada a mudar: mande ligado, participantes, periodo, cada, avisar_resultado, pontuar_a_mao, lembrete, lembrete_para, mesada ou valores.");
    if (newItem.enabled && !newItem.participants.length) throw error("Para ligar o placar, diga quem participa (participantes).");
    if (newItem.remind_to) newItem.remind_to = newItem.remind_to.filter((n) => newItem.participants.includes(n));
    this.setApp({ score: newItem });
    return `Recompensas: ${changed.join("; ")}.`;
  }

  placarOn() {
    const st = scoreSettings(this.store.data.app);
    return st.enabled && st.participants.length > 0 ? st : null;
  }

  async _placar(a, ctx, now) {
    const st = this.placarOn();
    if (!st) return "O placar está desligado no CronologIA (Mais › Configurações › Placar).";
    const s = this.home.scoreIndex(now.getTime());
    const limit = Math.max(1, Math.min(100, Math.round(Number(a.limite) || 30)));
    const last = (end) => ymd(addDays(fromIsoDay(end), -1));
    const when = (iso) => {
      const d = new Date(iso);
      return `${dm(ymd(d))} ${hm(d)}`;
    };
    const integer = (v, name, min, max, defaultValue) => {
      if (v == null || v === "") return defaultValue;
      const n = Number(v);
      if (!Number.isInteger(n) || n < min || n > max) throw error(`${name}: um número inteiro de ${min} a ${max}.`);
      return n;
    };
    const before = integer(a.antes, "antes", 0, 104, 0);
    const nPrevious = integer(a.anteriores, "anteriores", 1, 104, 5);
    const hist = this.store.data.score.history || [];
    const rowDo = (l) => {
      const r = { quando: when(l.at), tipo: l.type, pessoa: l.who, pontos: l.points, o_que: l.title || "" };
      if (l.from) r.de = l.from;
      if (l.by) r.por = l.by;
      if (l.via) r.via = l.via;
      // O id da linha que ainda vale no placar (para cronologia_mudar_extrato)
      if (l.key && this.store.pointsByKey(l.key)) r.id = l.key;
      return r;
    };
    const prize = (p) => p.reward || Object.entries(p.prizes || {}).map(([n, t]) => `${n}: ${t}`).join(" · ") || null;
    // Um período que já fechou, com o extrato dele
    if (before > 0) {
      const h = hist[before - 1];
      if (!h) throw error(hist.length ? `Há ${plural(hist.length, "período anterior", "períodos anteriores")}: antes vai de 1 a ${hist.length}.` : "Ainda não há período anterior: o placar começou neste.");
      const ms = (d) => new Date(`${d}T00:00:00`).getTime();
      const pointList = h.totals || {};
      const r = { periodo: { de: h.start, ate: last(h.end), antes: before }, pontos: pointList, vencedor: h.winner || (Object.values(pointList).some((p) => p) ? "empate" : "ninguém pontuou") };
      if (h.reward) r.premio = h.reward;
      if (h.winner) r.entregue = !!h.delivered;
      r.extrato = this.home.scoreLog(0, limit, h.start, h.end).map(rowDo);
      r.extrato_total = this.store.logCount(ms(h.start), ms(h.end));
      return json(r);
    }
    const bankStatement = this.home.scoreLog(0, limit, s.current.start, s.current.end).map(rowDo);
    const out = {
      periodo: { nome: s.current.label, de: s.current.start, ate: last(s.current.end) },
      pontos: Object.fromEntries(s.rows.map((r) => [r.name, r.points])),
      lider: s.leader || (s.rows.some((r) => r.points) ? "empate" : "ninguém pontuou"),
    };
    if (prize(s.current)) out.premio = prize(s.current);
    if (prize(s.next)) out.premio_do_proximo = prize(s.next);
    out.extrato = bankStatement;
    out.extrato_total = s.log_count;
    if (s.mesada_agora && s.mesada_agora.length) out.mesada = s.mesada_agora.map((m) => ({ pessoa: m.nome, ate_agora: m.valor, ...(m.saldo === undefined ? {} : { no_cofrinho: m.saldo }), ...(m.quer ? { quer_comprar: m.quer, custa: m.custa, falta: m.falta } : {}) }));
    out.anteriores = hist.slice(0, nPrevious).map((h, i) => ({ antes: i + 1, de: h.start, ate: last(h.end), vencedor: h.winner || "empate", pontos: h.totals, ...(h.mesada ? { mesada: h.mesada } : {}), ...(h.reward ? { premio: h.reward } : {}), ...(h.winner ? { entregue: !!h.delivered } : {}) }));
    if (hist.length > nPrevious) out.anteriores_total = hist.length;
    out.demeritos = (this.store.data.app.demerits || []).map((d) => ({ nome: d.title, pontos: d.points }));
    return json(out);
  }

  /** "+10 pontos para Ana" when the action gave points (a key of the placar). */
  pointsOfPerson(key) {
    const e = key && this.store.pointsByKey(key);
    if (!e) return "";
    // Feito por Todos, cada um com os pontos (as outras entradas: key|+N)
    const otherItems = this.store.data.score.entries.filter((x) => x.key.startsWith(`${key}|+`)).map((x) => x.who);
    return `; ${e.points > 0 ? "+" : ""}${plural(e.points, "ponto", "pontos")} para ${otherItems.length ? `cada um: ${[e.who, ...otherItems].join(", ")}` : e.who}`;
  }

  /** O Prêmio de Recompensas (o mesmo para todos, ou um para cada pessoa), pelo store.setPrizes da tela. */
  async _definir_premio(a, ctx, now) {
    const st = this.placarOn();
    if (!st) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    const which = a.periodo == null || a.periodo === "" ? "este" : String(a.periodo);
    if (!["este", "proximo"].includes(which)) throw error("periodo: este ou proximo.");
    const s = this.home.scoreIndex(now.getTime());
    const p = which === "proximo" ? s.next : s.current;
    const shared = row(a.premio, 200);
    const itemList = Array.isArray(a.por_pessoa) ? a.por_pessoa : a.por_pessoa == null ? [] : null;
    if (!itemList) throw error("por_pessoa: uma lista de {pessoa, premio}.");
    const per = {};
    for (const x of itemList) {
      const who = this.home.participant(row(x && x.pessoa, 40));
      if (!who) throw error(`${(x && x.pessoa) || "(vazio)"} não está no placar. No placar: ${st.participants.join(", ")}.`);
      const t = row(x.premio, 200);
      if (t) per[who] = t;
    }
    if (a.tirar === true) {
      if (shared || Object.keys(per).length) throw error("Com tirar, sem premio nem por_pessoa.");
      this.store.setPrizes(p.key, "", {});
    } else {
      if (!shared && !Object.keys(per).length) throw error("Mande o premio (o mesmo para quem vencer) ou por_pessoa (um para cada), ou tirar: true.");
      if (shared && Object.keys(per).length) throw error("Um dos dois: premio (o mesmo para todos) ou por_pessoa (um para cada).");
      this.store.setPrizes(p.key, shared, per);
    }
    this.home.changed();
    const name = which === "proximo" ? "do próximo período" : "deste período";
    if (a.tirar === true) return `Prêmio ${name} (${p.label}) tirado.`;
    return shared ? `Prêmio ${name} (${p.label}): ${shared}. Quem vencer ganha; empate, ninguém leva.` : `Prêmios ${name} (${p.label}): ${Object.entries(per).map(([n, t]) => `${n}: ${t}`).join("; ")}. Quem vencer ganha o seu; empate, ninguém leva.`;
  }

  async _premio_entregue(a, ctx, now) {
    if (!this.placarOn()) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    const hist = this.store.data.score.history || [];
    let h;
    if (a.periodo) {
      const day = ymd(parseDay(a.periodo, startOfDay(now), "periodo"));
      h = hist.find((x) => x.key === day || x.start === day) || hist.find((x) => x.start <= day && day < x.end);
      if (!h) throw error(`Nenhum período fechado em ${dm(day)}. Os de cronologia_placar, em anteriores (de).`);
    } else {
      h = hist.find((x) => x.winner && x.reward && !x.delivered);
      if (!h) throw error("Nenhum prêmio esperando a entrega.");
    }
    if (!h.winner) throw error(`O período de ${dm(h.start)} acabou empatado: ninguém leva o prêmio.`);
    const isDelivered = a.entregue !== false;
    this.store.setDelivered(h.key, isDelivered);
    this.home.changed();
    return `${isDelivered ? "Entregue" : "Ainda não entregue"}: o prêmio de ${h.winner}${h.reward ? ` (${h.reward})` : ""}, do período de ${dm(h.start)} a ${dm(ymd(addDays(fromIsoDay(h.end), -1)))}.`;
  }

  /** O Tirar e o trocar de pessoa de uma linha do Extrato (home.removePoints e home.reassign, os da tela). */
  async _mudar_extrato(a, ctx, now) {
    const st = this.placarOn();
    if (!st) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    if (a.acao === "devolver") {
      this.home.restorePoints(String(a.id || "")); // o Desfazer da tela: só o que saiu há pouco
      const v = this.store.pointsByKey(String(a.id || ""));
      return v ? `De volta no placar: ${v.title} (${v.who}, ${v.points > 0 ? "+" : ""}${v.points}).` : "De volta no placar.";
    }
    const e = this.store.pointsByKey(String(a.id || ""));
    if (!e) throw error("Essa linha não está mais no placar. Veja os ids em cronologia_placar (extrato).");
    const pts = `${e.points > 0 ? "+" : ""}${e.points}`;
    if (a.acao === "tirar") {
      this.home.removePoints(e.key);
      return `Tirado do placar: ${e.title} (${e.who}, ${pts}).`;
    }
    if (a.acao !== "trocar") throw error("acao: tirar, devolver ou trocar.");
    const who = this.home.participant(row(a.quem, 40));
    if (!who) throw error(`${a.quem || "(vazio)"} não está no placar. No placar: ${st.participants.join(", ")}.`);
    if (who === e.who) return `${e.title} já é de ${who}.`;
    this.home.reassign(e.key, who);
    return `${e.title} (${pts}) passou de ${e.who} para ${who}.`;
  }

  async _demeritos(a, ctx, now) {
    if (!this.placarOn()) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    const list = (this.store.data.app.demerits || []).map((d) => ({ ...d }));
    const name = row(a.nome, 80);
    if (!name) throw error("Falta o nome.");
    const n = foldText(name);
    const d = list.find((x) => x.id === a.nome || foldText(x.title) === n);
    const pointList = a.pontos == null || a.pontos === "" ? null : Math.round(Number(a.pontos));
    if (pointList !== null && !(pointList >= 1 && pointList <= 1000)) throw error("pontos: de 1 a 1000 (quantos o demérito tira).");
    const writes = (l) => {
      this.setApp({ demerits: l });
      this.home.changed();
    };
    if (a.acao === "novo") {
      if (d) throw error(`Já existe o demérito ${d.title} (${plural(d.points, "ponto", "pontos")}). Para mudar, acao mudar.`);
      if (pointList === null) throw error("Faltam os pontos que o demérito tira.");
      if (list.length >= 40) throw error("Já são 40 deméritos: apague um antes.");
      writes([...list, { title: name, points: pointList }]);
      return `Demérito criado: ${name} (${plural(pointList, "ponto", "pontos")}).`;
    }
    if (!d) throw error(list.length ? `Demérito não encontrado: ${name}. Os deméritos: ${list.map((x) => x.title).join(", ")}.` : "Nenhum demérito cadastrado.");
    if (a.acao === "apagar") {
      writes(list.filter((x) => x.id !== d.id));
      return `Demérito apagado: ${d.title}. O que já foi descontado continua no placar.`;
    }
    if (a.acao !== "mudar") throw error("acao: novo, mudar ou apagar.");
    const newItem = row(a.novo_nome, 80);
    if (!newItem && pointList === null) throw error("Diga o que muda: novo_nome ou pontos.");
    if (newItem && list.some((x) => x.id !== d.id && foldText(x.title) === foldText(newItem))) throw error(`Já existe o demérito ${newItem}.`);
    writes(list.map((x) => (x.id === d.id ? { ...x, title: newItem || x.title, points: pointList === null ? x.points : pointList } : x)));
    return `Demérito mudado: ${newItem || d.title} (${plural(pointList === null ? d.points : pointList, "ponto", "pontos")}).`;
  }

  async _dar_pontos(a, ctx, now) {
    const st = this.placarOn();
    if (!st) throw error("O placar está desligado no CronologIA (Mais › Configurações › Placar).");
    // O demérito também para todos («todos»: cada pessoa do placar perde os pontos) 1.166.0: e os pontos avulsos (cada pessoa do placar ganha os
    // pontos inteiros)
    const allItems = foldText(row(a.quem, 40)) === "todos";
    const who = allItems ? "todos" : this.home.participant(row(a.quem, 40));
    if (!who) throw error(`${a.quem || "(vazio)"} não está no placar. No placar: ${st.participants.join(", ")}.`);
    const hasPoints = a.pontos != null && a.pontos !== "";
    if (hasPoints === !!row(a.demerito)) throw error("Mande pontos (com o motivo) ou um demerito, um dos dois.");
    if (a.demerito) {
      const list = this.store.data.app.demerits || [];
      const n = foldText(a.demerito);
      const d = list.find((x) => x.id === a.demerito || foldText(x.title) === n) || list.find((x) => n && foldText(x.title).includes(n));
      if (!d) throw error(list.length ? `Demérito não encontrado: ${a.demerito}. Os deméritos: ${list.map((x) => `${x.title} (${plural(x.points, "ponto", "pontos")})`).join(", ")}.` : "Nenhum demérito cadastrado (Recompensas › Deméritos).");
      this.home.demerit(d.id, who);
      if (allItems) return `Demérito para todos (${st.participants.join(", ")}): ${d.title} (−${plural(d.points, "ponto", "pontos")} cada).`;
      return `Demérito para ${who}: ${d.title} (−${plural(d.points, "ponto", "pontos")}).`;
    }
    const n = Math.round(Number(a.pontos));
    if (!n || Math.abs(n) > 1000) throw error("pontos: um número inteiro de -1000 a 1000, sem ser zero.");
    const reason = row(a.motivo, 120);
    if (!reason) throw error("Diga o motivo (o que foi feito).");
    this.home.extraPoints(who, n, reason);
    if (allItems) return `${n > 0 ? "+" : "−"}${plural(Math.abs(n), "ponto", "pontos")} para cada um (${st.participants.join(", ")}): ${reason}.`;
    return `${n > 0 ? "+" : "−"}${plural(Math.abs(n), "ponto", "pontos")} para ${who}: ${reason}.`;
  }
};

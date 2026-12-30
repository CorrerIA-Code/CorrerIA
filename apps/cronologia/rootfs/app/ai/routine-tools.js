// As ferramentas das rotinas: marcar feito, pular, mudar o dia, mudar várias de uma vez, as esquecidas, quem se reveza, lembrar alguém e a diarista.
import { KINDS, foldText, namesOf, MAX_TAKE_TURNS } from "../services/kinds.js";
import { routineDevice } from "./device-tools.js";
import { doneText, DIALOG, MIN_RATE } from "../services/forgotten.js";
import { payWith } from "../integrations/gerencia.js";
import { error, ymd, startOfDay, addDays, dm, json, timesText, row, money, plural, parseDay, partsId } from "./tool-values.js";

export const leftOf = (ix) => ix.esquecidas || { puladas: [], esquecidas: [] };

export const RoutineTools = (Base) => class extends Base {
  /** Quem se reveza numa rotina, na ordem da vez, pessoas da casa; vazio: ninguém. */
  _revezam(v) {
    if (!Array.isArray(v)) throw error("revezam: a lista das pessoas, na ordem da vez.");
    const names = [...new Set(v.map((n) => this._pessoa(n, "revezam")))].slice(0, MAX_TAKE_TURNS);
    if (names.length === 1) throw error("revezam: duas pessoas ou mais.");
    return names;
  }

  /** Quem faz a rotina, nas respostas: quem, ou de quem é a vez e quem se reveza. */
  _whoDoes(who, takesTurns) {
    return takesTurns ? { ...(who ? { vez_de: who } : {}), revezam: takesTurns } : who ? { quem: who } : {};
  }

  /** O cartão do Agora, com a mensagem e o link. */
  async _diarista() {
    const di = this.store.data.app.diarista;
    if (!di || !di.on) throw error("O Dia da diarista está desligado no CronologIA (ligue com cronologia_mudar_opcoes, dia_da_diarista true).");
    const { visita: v, guia: guide } = (this.home.index || {}).diarista || {};
    if (!v && !guide) return `Nenhum compromisso «${di.palavra}» hoje nem amanhã.`;
    return json({
      ...(v ? { compromisso: v.titulo, quando: v.quando, comecar_por: v.comodos.map((c) => ({ comodo: c.nome, atrasado: c.itens })), falta_comprar: v.falta, mensagem: v.texto, abrir_no_whatsapp: v.link } : {}),
      ...(guide ? { guia_do_esocial: { mes: guide.mes, vence: guide.vence } } : {}),
    });
  }

  /** As Mais puladas e as Esquecidas do fim de Mais › Rotinas (o mesmo cálculo, o services/forgotten.js). */
  async _rotinas_esquecidas(a, ctx, now) {
    const ix = this.index(now);
    const { puladas: skipped, esquecidas: forgotten } = leftOf(ix);
    if (!skipped.length && !forgotten.length) return `Nenhuma rotina esquecida, nem pulada em ${MIN_RATE}% ou mais das vezes nos últimos ${DIALOG} dias.`;
    return json({
      janela_dias: DIALOG,
      // Com a taxa, como na tela («pulada 18 de 20 vezes (90%)»)
      mais_puladas: skipped.map((x) => ({ ...this.forgottenItem(ix, x), puladas: x.puladas, vezes: x.vezes, taxa: `${x.taxa}%` })),
      esquecidas: forgotten.map((x) => ({ ...this.forgottenItem(ix, x), atraso: timesText(x), [`feitas_nos_ultimos_${DIALOG}_dias`]: `${x.feitas} de ${x.esperadas}` })),
    });
  }

  /** Runs a tool: {texto, grava}. A wrong argument throws ToolError (400); an unknown name, status 404. */
  /**
   * O Selecionar de Mais › Rotinas: muda (quem, pontos, comodos) ou apaga vários cadastros de uma vez, deste em diante, com as mesmas regras do
   * editar_compromisso e do apagar_compromisso. itens: [{id, campos}] para alterar (cada um com os seus campos: o Desfazer manda os de antes) ou
   * [id] para apagar. -> {feitos, falhas: [{nome, erro}], desfazer: [{id, campos}], apagados: [os ids nos Apagados]}
   */
  async lote(action, items, { nome: name = "", cliente: client = "CronologIA" } = {}, now = new Date()) {
    if (!["alterar", "apagar"].includes(action)) throw error("acao: alterar ou apagar.");
    if (!Array.isArray(items) || !items.length) throw error("Nada selecionado.");
    const ctx = { cliente: row(client, 20) || "CronologIA", nome: row(name, 40), apagados: [] };
    const cat = new Map((this.index(now).catalog || []).map((c) => [c.key, c]));
    const out = { feitos: 0, falhas: [], desfazer: [], apagados: ctx.apagados };
    for (const it of items.slice(0, 200)) {
      const id = action === "apagar" ? it : it && it.id;
      if (typeof id !== "string" || !id) {
        out.falhas.push({ nome: "?", erro: "Item inválido." });
        continue;
      }
      const row = cat.get(id);
      try {
        if (action === "apagar") await this._apagar_compromisso({ id, escopo: "este_e_proximos" }, ctx, now);
        else {
          const c = it.campos && typeof it.campos === "object" ? it.campos : {};
          const fields = {};
          for (const k of ["quem", "revezam", "pontos", "comodos"]) if (k in c) fields[k] = c[k];
          if (!Object.keys(fields).length) throw error("Nada para mudar.");
          const t = await this._editar_compromisso({ id, ...fields, escopo: "este_e_proximos" }, ctx, now);
          const newItem = / id: (\S+)$/.exec(t);
          if (row) {
            const before = {};
            if ("quem" in fields || "revezam" in fields) Object.assign(before, row.reveza ? { revezam: row.reveza } : { quem: row.who || "" });
            if ("pontos" in fields) before.pontos = row.points || 0;
            if ("comodos" in fields) before.comodos = namesOf(row.rooms, row.room);
            out.desfazer.push({ id: newItem ? newItem[1] : id, campos: before });
          }
        }
        out.feitos += 1;
      } catch (err) {
        out.falhas.push({ nome: row ? row.summary : id, erro: err.message });
      }
    }
    return out;
  }

  /**
   * Uma rotina das Mais puladas ou das Esquecidas (services/forgotten.js), com o id da próxima vez dela (o de Mais › Rotinas, para mudar_dia e
   * editar_compromisso) e quando foi feita pela última vez.
   */
  forgottenItem(ix, x) {
    const c = ix.catalog.find((r) => r.kind === "rotina" && r.cal === x.cal && foldText(r.summary) === foldText(x.nome));
    const r = { ...(c ? { id: c.key } : {}), nome: x.nome };
    if (x.quem) r.quem = x.quem;
    r.frequencia = x.freq;
    r.ultima_vez = doneText(x);
    if (x.feita) r.feita_em = x.feita;
    return r;
  }

  /** A conta do GerencIA com este id (gerencia|…). */
  gerenciaAccount(id) {
    if (!this.gerenciaOn()) throw error("As contas do GerencIA estão desligadas no CronologIA (Mais › Configurações › Integrações).");
    const cid = id.slice(9);
    const c = ((this.gerencia.state && this.gerencia.state.contas) || []).find((x) => x.id === cid);
    if (!c) throw error(`Conta do GerencIA não encontrada: ${cid}. Veja as contas em cronologia_resumo.`);
    return c;
  }

  /** Lembrar alguém: quem recebe, pelo nome (o inteiro ou o primeiro); quem pediu vai no aviso. */
  async _lembrar_alguem(a, ctx) {
    const o = this.instance(row(a.id, 600));
    if (!o || !["rotina", "manutencao"].includes(o.k.kind)) throw error(`Não achei essa rotina ou manutenção: ${row(a.id, 600)}. Os ids estão em cronologia_resumo.`);
    const name = foldText(row(a.pessoa, 40));
    const allItems = [...this.home.persons.values()];
    const to = allItems.find((p) => foldText(p.name) === name) || allItems.find((p) => name && foldText(p.name).split(" ")[0] === name);
    if (!to) throw error(`Não achei essa pessoa no Home Assistant: ${row(a.pessoa, 40) || "(sem nome)"}. Há: ${allItems.map((p) => p.name).join(", ")}.`);
    try {
      const r = await this.lembrar(o.key, to.id, ctx.nome);
      return `Lembrete enviado para o celular de ${r.para}: ${r.nome}.`;
    } catch (e) {
      throw e.code ? error(e.message) : e;
    }
  }

  async _marcar_feito(a, ctx, now) {
    const id = row(a.id, 600);
    if (!id) throw error("Falta o id.");
    const done = a.feito !== false;
    const by = ctx.nome || ctx.cliente;
    const who = row(a.quem, 40) || ctx.nome;
    const withDate = a.data != null && a.data !== "";
    if (withDate && !id.startsWith("gerencia|")) throw error("data: só numa conta do GerencIA.");
    if (id.startsWith("gerencia|")) {
      const c = this.gerenciaAccount(id);
      if (withDate && !done) throw error("Para desfazer, use feito false sem data.");
      const day = withDate ? ymd(parseDay(a.data, startOfDay(now))) : "";
      await this.gerencia.act(done ? "pagar" : "desfazer", done ? payWith(this.gerencia.state, { id: c.id, data: day }, now) : { id: c.id });
      return `${done ? "Paga no GerencIA" : "Voltou para a pagar no GerencIA"}: ${c.descricao} · ${money(c.valor)} · vence ${dm(c.vencimento)}${day ? ` · paga em ${dm(day)}` : ""}.`;
    }
    const o = this.instance(id);
    const c = o ? this.home.marcaDe(o) : this.store.data.checks[id];
    if (!o) {
      const p = partsId(id);
      if (!done && p && this.home.undo.has(`${p.cal}|${p.uid}`)) {
        await this.home.maintUndo(p.cal, p.uid);
        return "Desfeito: a manutenção voltou para a data de antes.";
      }
      // a routine that already moved to its next date (done today): Desfazer brings it back
      if (c && c.moved) {
        if (done) return `Já estava ${c.skipped ? "pulada" : "feita"}: ${c.moved.summary || ""}.`;
        await this.home.check(id, false, by, c.kind);
        return `Desfeito: ${c.moved.summary || "a rotina"} volta para ${dm(String(c.moved.start).slice(0, 10))}.`;
      }
      throw error(`Não achei: ${id}. Os ids de remédios, rotinas, contas e manutenção estão em cronologia_resumo.`);
    }
    const kind = o.k.kind;
    const name = o.raw.summary || "";
    const doneTxt = { remedio: "tomado", conta: "paga", rotina: "feita", manutencao: "feita" }[kind];
    // who did it gets the points: someone out of the placar is a mistake worth saying
    const st = this.placarOn();
    if (done && row(a.quem) && st && (kind === "rotina" || kind === "manutencao") && o.k.points > 0 && !this.home.whoWins(who).length) throw error(`${a.quem} não está no placar. No placar: ${st.participants.join(", ")} (ou todos).`);
    if (kind === "manutencao" && !o.raw.rrule) {
      if (done) {
        if (a.km != null && (!o.k.km || !this.home.carros.ligado())) throw error(`${name} não conta os quilômetros: marque sem o km.`);
        const r = await this.home.maintDone(o.cal, o.raw.uid, by, who, 0, a.km ?? null).catch((err) => {
          throw a.km != null ? error(err.message) : err;
        });
        return `Feita: ${name} (manutenção); a próxima ficou para ${dm(r.next)}${this.pointsOfPerson(r.key)}.`;
      }
      if (this.home.undo.has(`${o.cal}|${o.raw.uid}`)) {
        await this.home.maintUndo(o.cal, o.raw.uid);
        return `Desfeito: ${name} voltou para a data de antes.`;
      }
      throw error(`${name} não foi feita agora há pouco: só dá para desfazer até 30 minutos depois. Para mudar a data, use cronologia_editar_compromisso.`);
    }
    // Feito em parte: 25, 50 or 75% of a routine; the rest goes to the next day
    if (a.parte != null) {
      if (![25, 50, 75].includes(a.parte)) throw error("parte: 25, 50 ou 75.");
      if (kind !== "rotina") throw error(`Só rotina se faz em parte; este é ${KINDS[kind].label.toLowerCase()}.`);
      if (!done) throw error("Para desfazer, use feito false sem parte.");
      if (c && !c.skipped && !c.part) return `Já estava feita: ${name}.`;
      const r = await this.home.part(o.key, a.parte / 100, by, who);
      if (r && r.ja) return `Já estava feita hoje: ${name}.`;
      // what was left or less: the rest, done
      if (!r || r.moved !== undefined) return `Feita por ${(this.store.data.checks[o.key] || {}).by || who || by}: ${name} (era o que faltava)${r && r.next ? `; volta em ${dm(r.next)}` : ""}${this.pointsOfPerson(o.key)}.`;
      return `Feita em parte (${a.parte}%) por ${who || by}: ${name}${r.points > 0 ? ` · +${r.points}` : ""}; o resto (${Math.round((1 - r.done) * 100)}%) fica para amanhã.`;
    }
    if (done && c && !c.skipped && !c.part) return `Já estava ${doneTxt}: ${name}.`;
    if (!done && !c) return `${name} já estava ${kind === "remedio" ? "por tomar" : kind === "conta" ? "a pagar" : "a fazer"}.`;
    const r = await this.home.check(o.key, done, by, kind, who);
    if (r && r.ja) return `Já estava feita hoje: ${name}.`;
    if (!done) return `Desfeito: ${name} voltou para ${kind === "remedio" ? "por tomar" : kind === "conta" ? "a pagar" : "a fazer"}.`;
    // a dose: whose it is; a chore: who did it
    const whoTxt = kind === "remedio" ? "" : kind === "conta" ? "" : ` por ${(this.store.data.checks[o.key] || {}).by || who || by}`;
    const src = kind === "remedio" && o.k.who ? ` (${o.k.who})` : "";
    return `${doneTxt[0].toUpperCase()}${doneTxt.slice(1)}${whoTxt}: ${name}${src}${r && r.next ? `; volta em ${dm(r.next)}` : ""}${this.pointsOfPerson(o.key)}.`;
  }

  async _pular(a, ctx) {
    const id = row(a.id, 600);
    if (!id) throw error("Falta o id.");
    const o = this.instance(id);
    if (!o) throw error(`Não achei: ${id}. Os ids das rotinas e dos remédios de hoje estão em cronologia_resumo.`);
    if (!["remedio", "rotina", "manutencao"].includes(o.k.kind)) throw error(`Só rotina, manutenção ou remédio se pula; este é ${KINDS[o.k.kind].label.toLowerCase()}.`);
    const c = this.home.marcaDe(o);
    if (c) throw error(`Já está ${c.skipped ? (o.k.kind === "remedio" ? "pulado" : "pulada") : o.k.kind === "remedio" ? "tomado" : "feita"}: ${o.raw.summary}. Para desfazer, use cronologia_marcar_feito com feito false.`);
    const r = await this.home.skip(o.key, ctx.nome || ctx.cliente);
    return `Pulado: ${o.raw.summary}${r && r.next ? `; volta em ${dm(r.next)}` : ""}.`;
  }

  /** O Hoje (num atrasado; O Fazer hoje, numa futura) e o Amanhã da ficha, pelo home.toTomorrow da tela. */
  async _mudar_dia(a, ctx, now) {
    const id = row(a.id, 600);
    if (!id) throw error("Falta o id.");
    if (id.startsWith("gerencia|")) return this.payIn(this.gerenciaAccount(id), a.para, now);
    if (!["hoje", "amanha"].includes(a.para)) throw error("para: hoje ou amanha.");
    const o = this.instance(id);
    if (!o) throw error(`Não achei: ${id}. Os ids das rotinas de hoje e das atrasadas estão em cronologia_resumo.`);
    if (!["rotina", "manutencao"].includes(o.k.kind)) throw error(`Só uma rotina ou uma manutenção muda de dia assim; este é ${KINDS[o.k.kind].label.toLowerCase()}.`);
    if (this.home.marcaDe(o)) throw error(`Já está feita ou pulada: ${o.raw.summary}.`);
    let r;
    try {
      r = await this.home.toTomorrow(o.cal, o.raw.uid, a.para === "hoje", (a.para === "hoje" || !o.raw.rrule) && o.raw.recurrence_id ? o.raw.recurrence_id : null);
    } catch (e) {
      if (e && ["not_supported", "invalid_format", "not_found"].includes(e.code)) throw error(`${e.message}.`);
      throw e;
    }
    return `${o.raw.summary}: fica para ${a.para === "hoje" ? "hoje" : "amanhã"} (${dm(r.next)}).`;
  }

  /** O Pagar hoje, o Pagar amanhã e o Outro dia da conta do GerencIA (o pagar_em da tela); os que já passaram saem junto. */
  payIn(c, to, now) {
    if (c.pago) throw error(`Já está paga: ${c.descricao}.`);
    const today = ymd(now);
    const strip = foldText(to) === "nenhum";
    const day = strip ? "" : ymd(parseDay(to || "?", startOfDay(now), "para"));
    if (day && day < today) throw error("para: de hoje em diante. Uma conta que já foi paga: cronologia_marcar_feito, com data.");
    if (day > ymd(addDays(now, 364))) throw error("para: até um ano na frente.");
    const mapData = Object.fromEntries(Object.entries(this.store.data.app.pagar_em || {}).filter(([k, d]) => d >= today && k !== c.id));
    if (day) mapData[c.id] = day;
    this.setApp({ pagar_em: Object.keys(mapData).length ? mapData : null });
    return `${c.descricao}: ${day ? `a pagar em ${dm(day)}` : "sem dia para pagar"} (vence ${dm(c.vencimento)}).`;
  }

  async _alterar_rotinas(a, ctx, now) {
    const ids = Array.isArray(a.ids) ? a.ids.filter((x) => typeof x === "string" && x) : [];
    if (!ids.length) throw error("ids: a lista dos ids (de cronologia_cadastros).");
    const fields = {};
    for (const k of ["quem", "revezam", "pontos", "comodos"]) if (a[k] !== undefined) fields[k] = a[k];
    if (!Object.keys(fields).length) throw error("Mande o que mudar: quem, revezam, pontos ou comodos.");
    const r = await this.lote("alterar", ids.map((id) => ({ id, campos: fields })), { nome: ctx.nome, cliente: ctx.cliente }, now);
    const out = [`${plural(r.feitos, "cadastro mudado", "cadastros mudados")}.`];
    if (r.falhas.length) out.push(`Não deu em ${r.falhas.length}: ${r.falhas.map((f) => `${f.nome}: ${f.erro}`).join("; ")}`);
    return out.join(" ");
  }

  _aparelho_da_rotina(a) {
    return routineDevice(a, { devices: this.home.aparelhos, find: (id) => this.findEvent(id), fail: error });
  }
};

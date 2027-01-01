// As ferramentas dos remédios: as informações médicas, quanto resta em casa e os da viagem.
import { foldText } from "../services/kinds.js";
import { homeText, missingTextList, takeText, buildPacking, BOOKING_MAX } from "../services/travel-medicine.js";
import { medKey, PROFILES, PET_PROFILES } from "./medicine-info.js";
import { runsOutText, howMuchText, numberOf, HAS_MAX, LEAVE_MAX } from "../services/medicine-stock.js";
import { error, lowercase, ymd, startOfDay, addDays, isDay, hm, json, row, parseDay } from "./tool-values.js";

export const MedicineTools = (Base) => class extends Base {
  /** O que a janela Remédios da viagem mostra (services/travel-medicine.js). Só lê: quem vai e a reserva guardados não mudam. */
  async _remedios_da_viagem(a, ctx, now) {
    const { malas: packings } = this.home;
    if (!packings.ligado()) throw error("Os Remédios da viagem estão desligados no CronologIA (ligue com cronologia_mudar_opcoes, remedios_da_viagem true).");
    let journey = packings.fora();
    let owner = "";
    if (a.id) {
      const { cal, raw } = await this.findEvent(a.id);
      journey = packings.ofEvent(cal.id, raw);
      owner = this.donos(now).get(cal.id) || "";
    } else if (a.de || a.ate) {
      if (!a.de || !a.ate) throw error("Diga de e ate: o dia da saída e o da volta.");
      const today = startOfDay(now);
      const src = parseDay(a.de, today, "de");
      const until = parseDay(a.ate, today, "ate", { desde: src });
      if (until < src) throw error("A volta (ate) vem antes da saída (de).");
      journey = { nome: "Viagem", start: ymd(src), end: ymd(addDays(until, 1)) };
    } else if (!journey) throw error("Diga a viagem: o id do compromisso, ou de e ate. Não há Dias fora marcados.");
    if (a.reserva !== undefined && !(Number.isInteger(a.reserva) && a.reserva >= 0 && a.reserva <= BOOKING_MAX)) throw error(`reserva: de 0 a ${BOOKING_MAX} dias.`);
    let v;
    try {
      v = packings.ver(journey);
    } catch (err) {
      throw err.code ? error(err.message) : err;
    }
    if (a.reserva !== undefined) v.mala.reserva = a.reserva;
    if (a.pessoas !== undefined) {
      if (!Array.isArray(a.pessoas) || !a.pessoas.length) throw error("pessoas: os nomes de quem vai.");
      v.mala.quem = a.pessoas.map((n) => {
        const name = [...v.pessoas.map((x) => x.nome), ...this._pessoas(true)].find((x) => foldText(x) === foldText(row(n)));
        return name || this._pessoa(n, "pessoas");
      });
    }
    const m = buildPacking(v, owner);
    // com uma pessoa só tomando remédio, a tela não pergunta quem vai (buildPacking a leva sempre); aqui vale quem foi pedido
    const requested = (n) => a.pessoas === undefined || v.mala.quem.includes(n);
    const peopleList = m.pessoas.filter((p) => requested(p.nome) && p.itens.length);
    const spoken = a.pessoas === undefined ? [] : v.mala.quem.filter((n) => !peopleList.some((p) => p.nome === n));
    const looseItems = m.avulsos.filter((x) => requested((v.pessoas.find((p) => foldText(p.nome) === foldText(x.quem)) || {}).nome));
    const inPacking = (x) => (x.na ? { na_mala: true } : {});
    return json({
      viagem: v.nome, saida: isDay(journey.start) ? journey.start : `${ymd(new Date(v.de))} ${hm(new Date(v.de))}`, volta: isDay(journey.start) ? v.ultimo : `${ymd(new Date(v.ate))} ${hm(new Date(v.ate))}`,
      dias: v.dias, dias_de_reserva: v.mala.reserva,
      pessoas: peopleList.map((p) => ({
        nome: p.nome || "Sem pessoa",
        remedios: p.itens.map((x) => ({ remedio: x.nome, leve: takeText(x.conta), doses: x.conta.doses, doses_de_reserva: x.conta.dosesReserva, ...(x.conta.naSaida == null ? {} : { em_casa: homeText(x.conta), faltam: x.conta.falta, ...(x.conta.falta ? { aviso: missingTextList(x.conta) } : {}) }), ...inPacking(x) })),
      })),
      ...(spoken.length ? { sem_dose_na_viagem: spoken } : {}),
      ...(looseItems.length ? { de_vez_em_quando: looseItems.map((x) => ({ remedio: x.nome, ...(x.quem ? { quem: x.quem } : {}), ...inPacking(x) })) } : {}),
      ...(v.sem_resposta.length ? { calendarios_sem_resposta: v.sem_resposta } : {}),
    });
  }

  /**
   * As informações médicas de um remédio para quem toma, como na tela: as dele ou, para uma pessoa, as guardadas sem dizer de quem são (semDono).
   * Um pet nunca recebe as sem dono.
   */
  _medInfoFrom(ix, name, who = "") {
    if (!this.store || typeof this.store.allMedInfo !== "function" || !name) return null;
    const map = this.store.allMedInfo();
    const own = map[medKey(name, who)];
    if (own) return { chave: medKey(name, who), info: own, semDono: false };
    const any = who && !this._takesAsPet(ix, who) ? map[medKey(name, "")] : null;
    return any ? { chave: medKey(name, ""), info: any, semDono: true } : null;
  }

  /** Quem toma é um pet, pela Família. */
  _takesAsPet(ix, who) {
    const p = (ix.people || []).find((x) => foldText(x.name) === foldText(who));
    return !!p && (!!p.pet || PET_PROFILES.includes(p.perfil));
  }

  async _informacoes_medicas(a, ctx, now) {
    const map = this.store && typeof this.store.allMedInfo === "function" ? this.store.allMedInfo() : {};
    const inputs = Object.entries(map).map(([key, v]) => {
      const [cn, cq] = key.split("|");
      const item = {
        remedio: v.nome || cn,
        ...(v.quem || cq ? { quem: v.quem || cq } : { sem_dono: true }),
        ...(v.perfil && PROFILES[v.perfil] ? { perfil: PROFILES[v.perfil] } : {}),
        ...(this._ageOf(v.quem || cq, now) ? { idade: this._ageOf(v.quem || cq, now) } : {}),
        resumo: v.resumo,
        ...(v.como_tomar && v.como_tomar.length ? { como_tomar: v.como_tomar } : {}),
        ...(v.efeitos_colaterais && v.efeitos_colaterais.length ? { efeitos_colaterais: v.efeitos_colaterais } : {}),
        ...(v.cuidados && v.cuidados.length ? { cuidados: v.cuidados } : {}),
        ...(v.interacoes && v.interacoes.length ? { interacoes: v.interacoes } : {}),
        confere: v.confere !== false,
        ...(v.confere === false && v.aviso_dose ? { aviso_dose: v.aviso_dose } : {}),
        ...(v.em ? { atualizado_em: String(v.em).slice(0, 10) } : {}),
      };
      return { chave: key, cn, cq, item };
    });
    if (!inputs.length) {
      return "Nenhuma informação médica salva nos remédios ainda (busque ao cadastrar ou editar o remédio no CronologIA).";
    }
    const qRem = foldText(row(a.remedio));
    const qWho = foldText(row(a.quem));
    // As sem dono que valem para quem foi pedido: as dos remédios que a pessoa toma e ainda não têm as dela
    const ix = this.index(now);
    const taken = qWho ? (ix.catalog || []).filter((c) => c.kind === "remedio" && foldText(c.who || "").includes(qWho)) : [];
    const unowned = new Set(taken.map((c) => this._medInfoFrom(ix, c.summary, c.who)).filter((x) => x && x.semDono).map((x) => x.chave));
    const findings = inputs.filter((e) => {
      if (qRem && !foldText(e.item.remedio).includes(qRem) && !e.cn.includes(qRem)) return false;
      if (qWho && !unowned.has(e.chave) && !foldText(e.item.quem || "").includes(qWho) && !e.cq.includes(qWho)) return false;
      return true;
    });
    if (!findings.length) {
      const disp = inputs.map((e) => `${e.item.remedio} (${e.item.quem || "não diz para quem"})`).join(", ");
      const filterSel = [a.remedio ? `remédio «${row(a.remedio)}»` : "", a.quem ? `quem «${row(a.quem)}»` : ""].filter(Boolean).join(" e ");
      return `Nenhuma informação médica encontrada para ${filterSel}. Com informações salvas: ${disp}.`;
    }
    return json({
      remedios: findings.map((e) => e.item),
      nota: `Informações de apoio; não substituem médico ou veterinário.${findings.some((e) => e.item.sem_dono) ? " As com sem_dono não dizem para quem foram feitas: diga isso à pessoa, e não use para um pet. Para ter as dela, ela busca na ficha do remédio." : ""}`,
    });
  }

  /** «12 comprimidos, acaba em 12 dias»; "" quando a pessoa não conta este remédio. */
  atHome(ix, name, who = "") {
    const key = medKey(name, who);
    const e = (ix.estoque || []).find((x) => x.chave === key);
    return e ? [howMuchText(e.tem, e), lowercase(runsOutText(e)) || "dá para todas as doses", e.na_lista ? "na lista de compras" : ""].filter(Boolean).join(", ") : "";
  }

  async _remedio_em_casa(a, ctx, now) {
    const [qRem, qWho] = [foldText(row(a.remedio)), foldText(row(a.quem))];
    if (!qRem) throw error("Falta o nome do remédio.");
    const allItems = new Map();
    for (const c of this.index(now).catalog || []) if (c.kind === "remedio") allItems.set(medKey(c.summary, c.who), { nome: c.summary, quem: c.who || "" });
    const dele = [...allItems].filter(([, r]) => foldText(r.nome).includes(qRem) && (!qWho || foldText(r.quem).includes(qWho)));
    const exact = dele.filter(([, r]) => foldText(r.nome) === qRem);
    const findings = exact.length ? exact : dele;
    const spoken = (r) => `${r.nome}${r.quem ? ` (${r.quem})` : ""}`;
    if (!findings.length) throw error(`Não achei o remédio ${row(a.remedio)}. Os remédios estão em cronologia_cadastros.`);
    if (findings.length > 1) throw error(`Mais de um remédio com esse nome: ${findings.map(([, r]) => spoken(r)).join(", ")}. Diga o nome inteiro e quem toma.`);
    const [key, r] = findings[0];
    const done = [];
    if (a.parar === true) {
      this.store.setStock(key, null);
      this.home.changed();
      return `${spoken(r)}: o CronologIA não conta mais quanto resta.`;
    }
    const before = this.store.allStock()[key];
    if (a.tem != null || (a.sai != null && before)) {
      if (a.tem != null && numberOf(a.tem) == null) throw error("tem: um número, de 0 para cima.");
      if (a.sai != null && !numberOf(a.sai, LEAVE_MAX, 0.01)) throw error("sai: um número maior que 0.");
      this.store.setStock(key, { ...r, tem: a.tem != null ? a.tem : before.tem, sai: a.sai != null ? a.sai : before && before.sai });
      done.push("Gravado");
    }
    if (a.comprei != null) {
      const n = numberOf(a.comprei, HAS_MAX, 0.01);
      if (n == null) throw error("comprei: um número maior que 0.");
      if (!this.store.sumStock(key, n)) throw error(`O CronologIA não conta quanto há em casa de ${spoken(r)}. Mande tem com quantos há agora, já com a compra.`);
      done.push("Somado");
    }
    if (a.na_lista != null) {
      const purchases = this.home.compras;
      try {
        if (!purchases) throw error("A lista de compras do EconomIA não está disponível.");
        const out = await purchases.muda(r.nome, a.na_lista === true);
        done.push(out.texto || (out.na_lista ? "Na lista de compras do EconomIA." : "Tirado da lista de compras."));
      } catch (err) {
        // O que já foi gravado é dito: com o erro sozinho, a IA pede tudo de novo e a compra é somada duas vezes
        if (!done.length) throw err;
        done.push(`A lista de compras não mudou: ${err.message}`);
      }
    }
    const home = this.atHome(this.index(now), r.nome, r.quem);
    return `${done.length ? `${done.join(". ").replace(/\.$/, "")}. ` : ""}${spoken(r)}: ${home || "o CronologIA não conta quanto há em casa. Mande tem com o número"}.`;
  }
};

// As ferramentas das vacinas da família: ver a carteira e marcar uma dose.
import { ymdOf } from "../services/kinds.js";
import { finds, calendarVersion, brDate, dosesOf, ageText, brand, repeats } from "../services/vaccine-rules.js";
import { error, json, row } from "./tool-values.js";

export const VaccineTools = (Base) => class extends Base {
  _vaccinesEnabled() {
    const v = this.store.data.app.vacinas;
    if (!v || !v.on) throw error("As Vacinas estão desligadas no CronologIA (ligue com cronologia_mudar_opcoes, vacinas true).");
  }

  /** As vacinas de cada um, pela conta do services/vaccine-rules.js. */
  async _vacinas(a, ctx, now) {
    this._vaccinesEnabled();
    const people = this.store.data.app.people || {};
    const today = ymdOf(now);
    const names = row(a.pessoa, 40) ? [this._fromHome(a.pessoa)] : this._pessoas(true);
    const text = (d) => ({ id: d.id, vacina: d.nome, ...(d.dose ? { dose: d.dose } : {}) });
    return json({
      calendario: `SUS, ${calendarVersion()}`,
      pessoas: names.map((name) => {
        const p = people[name] || {};
        const l = dosesOf(p, today);
        const src = (group) => l.filter((d) => d.grupo === group);
        return {
          nome: name,
          ...(p.pet ? { pet: true } : p.nasc ? { nascimento: p.nasc } : { falta: "a data de nascimento" }),
          falta_marcar: src("conferir").map((d) => ({ ...text(d), ...(d.idade == null ? { desde: d.quando } : { idade: ageText(d.idade) }) })),
          proximas: src("proximas").slice(0, 12).map((d) => ({ ...text(d), data: d.quando })),
          tomadas: src("feitas").map((d) => ({ ...text(d), ...(d.feita === "nao" ? { nao_precisa: true } : d.feita === "sim" ? {} : { data: d.feita }) })),
        };
      }),
    });
  }

  async _marcar_vacina(a, ctx, now) {
    this._vaccinesEnabled();
    const name = this._fromHome(a.pessoa);
    const people = JSON.parse(JSON.stringify(this.store.data.app.people || {}));
    const today = ymdOf(now);
    const p = people[name] || {};
    const did = [];
    const dayOf = (v, field) => {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(v) || Number.isNaN(Date.parse(v)) || v > today) throw error(`${field}: AAAA-MM-DD, até hoje.`);
      return v;
    };
    if (a.nascimento !== undefined) {
      if (p.pet) throw error("Num pet, a data de nascimento não muda as vacinas.");
      p.nasc = dayOf(row(a.nascimento), "nascimento");
      did.push(`nascimento em ${brDate(p.nasc)}`);
    }
    if (a.vacina !== undefined) {
      const situation = a.situacao || "tomou";
      if (!["tomou", "nao_precisa", "desmarcar"].includes(situation)) throw error("situacao: tomou, nao_precisa ou desmarcar.");
      const value = situation === "desmarcar" ? "" : situation === "nao_precisa" ? "nao" : a.data === "nao_sei" ? "sim" : a.data ? dayOf(row(a.data), "data") : today;
      if (a.nova === true) {
        const n = a.cada_meses === undefined ? 0 : a.cada_meses;
        if (!Number.isInteger(n) || n < 0 || n > 240) throw error("cada_meses: de 1 a 240.");
        const vacx = p.vacx || [];
        const id = `x${1 + Math.max(0, ...vacx.map((x) => Number(x.id.slice(1))))}`;
        const newOne = row(a.vacina, 60);
        if (!newOne) throw error("Falta o nome da vacina.");
        if (situation !== "tomou") throw error("Com nova, a situacao é tomou.");
        p.vacx = [...vacx, { id, nome: newOne, datas: [value], ...(n ? { cada: { n, unit: "meses" } } : {}) }];
        did.push(`${newOne}: ${value === "sim" ? "tomada" : `tomada em ${brDate(value)}`}`);
      } else {
        const l = dosesOf(p, today);
        // o que falta vem antes; para desmarcar, só as tomadas
        const d = finds(l.filter((x) => (situation === "desmarcar" ? x.grupo === "feitas" : x.grupo !== "feitas")), a.vacina);
        if (!d) throw error(`Não achei ${row(a.vacina, 60) || "a vacina"} entre as ${situation === "desmarcar" ? "tomadas" : "que faltam"} de ${name}. Veja os nomes com cronologia_vacinas${!p.pet && !p.nasc ? "; falta a data de nascimento" : ""}.`);
        Object.assign(p, brand(p, d.id, value));
        did.push(`${d.nome}${d.dose && !repeats(d.id) ? ` (${d.dose})` : ""}: ${value === "" ? "desmarcada" : value === "nao" ? "não precisa" : value === "sim" ? "tomada, sem o dia" : `tomada em ${brDate(value)}`}`);
      }
    }
    if (!did.length) throw error("Diga a vacina ou o nascimento.");
    people[name] = p;
    this.setApp({ people });
    return `${name}: ${did.join("; ")}.`;
  }
};

// Os Apagados da prévia (Dados › Apagados): o que o data/deleted.js faz no servidor, só na memória, com alguns de início.
import { seriesOf, ownerOf, msFrom } from "../../rootfs/app/data/series.js";
import { parseKind } from "../../rootfs/app/services/kinds.js";

const DAY = 86400000;

export class MockDeleted {
  constructor(model) {
    this.model = model;
    this.n = 0;
    const as = (days, h, m = 0) => {
      const d = new Date(new Date().setHours(h, m, 0, 0));
      d.setDate(d.getDate() + days);
      return d.toISOString();
    };
    const day = (n) => as(n, 12).slice(0, 10);
    const src = (days, cal, name, series, more = {}) => ({ id: `ap${++this.n}`, em: Date.now() - days * DAY, cal, nome: name, series: [series], ...more });
    this.itens = [
      src(1, "calendar.casa", "Casa", { summary: "Tirar o lixo", start: as(-20, 20), end: as(-20, 20, 15), rrule: "FREQ=WEEKLY;BYDAY=MO,TH", description: "#rotina\nQuem faz: Davi\nPontos: 10" }),
      src(3, "calendar.casa", "Casa", { summary: "Regar as plantas", start: as(2, 7), end: as(2, 7, 15), description: "#rotina\nQuem faz: Aurora" }, { escopo: "vez" }),
      src(9, "calendar.clube", "Clube", { summary: "Mensalidade do clube", start: day(4), end: day(5), rrule: "FREQ=MONTHLY", description: "#conta\nValor: 92,40" }),
      src(16, "calendar.casa", "Casa", { summary: "Almoço na casa da vó", start: as(-6, 12), end: as(-6, 15), description: "Levar a sobremesa", location: "Rua das Flores, 100" }),
    ];
  }

  /** Antes de apagar, como no servidor. */
  guarda(cal, uid, rid, upcoming) {
    let times = this.model.occurrences(cal, Date.now() - 365 * DAY, Date.now() + 400 * DAY).filter((e) => ownerOf(e) === uid);
    const cutoff = rid && times.find((e) => e.recurrence_id === rid);
    if (cutoff) times = upcoming ? times.filter((e) => msFrom(e.start) >= msFrom(cutoff.start)) : [{ ...cutoff, rrule: "" }];
    const [series] = seriesOf(times);
    if (!series) return "";
    const x = { id: `ap${++this.n}`, em: Date.now(), cal, nome: this.model.calendars[cal].name, series: [series], ...(cutoff ? { escopo: upcoming ? "proximos" : "vez" } : {}) };
    this.itens.unshift(x);
    return x.id;
  }

  lista() {
    return this.itens.map(({ series: [s], nome: name, ...x }) => ({
      ...x,
      calendario: name,
      ...(this.model.calendars[x.cal] ? {} : { sem: true }),
      tipo: (parseKind(s.description) || {}).kind || "evento",
      summary: s.summary,
      start: s.start,
      end: s.end,
      ...(s.rrule ? { rrule: s.rrule } : {}),
    }));
  }

  goBack(ids, to) {
    const whichOnes = this.itens.filter((x) => ids.includes(x.id));
    for (const x of whichOnes) for (const { uid: _uid, ...s } of x.series) this.model.create(to || x.cal, s);
    this.itens = this.itens.filter((x) => !whichOnes.includes(x));
    const cals = [...new Set(whichOnes.map((x) => to || x.cal))];
    return { voltaram: whichOnes.length, haviam: 0, calendario: this.model.calendars[cals[0]].name, cals, falhas: [], faltou: [] };
  }
}

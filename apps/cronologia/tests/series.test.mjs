// data/series.js: o que se repete num calendário vira uma série só (a regra, os dias tirados e os mudados), e o que já está no calendário é
// reconhecido na volta. Tudo inventado.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { seriesOf, doApp, timesOf, compare, similar, followKey, turnDay, dayOf, onDay, inUTC } from "../rootfs/app/data/series.js";
import { seriesDays } from "../rootfs/app/helpers/recurrence.js";
import { isoWithOffset } from "../rootfs/app/services/kinds.js";

const as = (day, h = 19, m = 0) => isoWithOffset(new Date(+day.slice(0, 4), +day.slice(5, 7) - 1, +day.slice(8), h, m));
/** O fim da vez de um dia: o do dia todo é o dia seguinte. */
const endsAt = (s, day) => (s.end.length === 10 ? isoWithOffset(new Date(+day.slice(0, 4), +day.slice(5, 7) - 1, +day.slice(8) + 1)).slice(0, 10) : onDay(s.end, day));
/** As vezes de uma série como o Home Assistant devolve: uma linha por dia, com a regra e o id da vez. */
const readItems = (s, { ate: until, tira: strip = [], rid = (day, e) => (e.start.length === 10 ? day.replace(/-/g, "") : `${day.replace(/-/g, "")}T${e.start.slice(11, 19).replace(/:/g, "")}`) }) =>
  seriesDays(s.start, s.rrule, { ate: until }).filter((d) => !strip.includes(d)).map((day) => {
    const e = { ...s, start: onDay(s.start, day), end: endsAt(s, day) };
    return { ...e, recurrence_id: rid(day, e) };
  });
const dishes = { uid: "u-louca", summary: "Lavar a louça", start: "2026-12-01", end: "2026-12-02", description: "#rotina\nPontos: 10", rrule: "FREQ=DAILY" };
const calcium = (who, uid = `u-${who}`) => ({ uid, summary: "Cálcio", start: as("2026-12-01", 8), end: as("2026-12-01", 8, 15), description: `#remedio\nQuem toma: ${who}`, rrule: "FREQ=DAILY" });

describe("seriesDe: o que se repete, uma vez só", () => {
  it("a rotina de todo dia é uma entrada, e não uma por dia", () => {
    const s = seriesOf(readItems(dishes, { ate: "2026-12-30" }), { ate: "2026-12-30" });
    assert.deepEqual(s, [dishes]);
  });
  it("a resposta fora de ordem dá a mesma série", () => {
    assert.deepEqual(seriesOf(readItems(dishes, { ate: "2026-12-06", tira: ["2026-12-03"] }).reverse()), [{ ...dishes, fora: ["2026-12-03"] }]);
  });
  it("os dias tirados e o dia mudado vão com ela", () => {
    const wasChanged = { uid: "u-louca", summary: "Lavar a louça da festa", start: as("2026-12-11", 22), end: as("2026-12-11", 23), description: "#rotina", location: "Salão", recurrence_id: "20261210" };
    const s = seriesOf([wasChanged, ...readItems(dishes, { ate: "2026-12-20", tira: ["2026-12-05", "2026-12-10"] })], { ate: "2026-12-20" });
    assert.equal(s.length, 1);
    assert.deepEqual(s[0].fora, ["2026-12-05"]);
    assert.deepEqual(s[0].mudadas, [{ de: "2026-12-10", summary: "Lavar a louça da festa", start: wasChanged.start, end: wasChanged.end, description: "#rotina", location: "Salão" }]);
  });
  it("sem o último dia lido, só o que falta até a última vez conta como tirado", () => {
    assert.deepEqual(seriesOf(readItems(dishes, { ate: "2026-12-06", tira: ["2026-12-03"] }))[0].fora, ["2026-12-03"]);
    assert.deepEqual(seriesOf(readItems(dishes, { ate: "2026-12-06" }), { ate: "2026-12-08" })[0].fora, ["2026-12-07", "2026-12-08"]);
  });
  it("os que não se repetem e os sem uid são um cada; o que não tem começo ou fim fica de fora", () => {
    const loose = { uid: "a", summary: "Dentista", start: as("2026-12-08", 15), end: as("2026-12-08", 16), location: "Clínica" };
    const noUid = [{ summary: "Feira", start: "2026-12-05", end: "2026-12-06" }, { summary: "Feira", start: "2026-12-12", end: "2026-12-13" }];
    assert.deepEqual(seriesOf([null, { summary: "Sem fim", start: "2026-12-01" }, ...noUid, loose]), [...noUid, loose]);
    assert.deepEqual(seriesOf(null), []);
    assert.deepEqual(seriesOf([{ start: "2026-12-05", end: "2026-12-06" }]), [{ summary: "", start: "2026-12-05", end: "2026-12-06" }]);
  });
  it("a regra que o app não sabe contar, ou que não bate com o que veio, vai como está", () => {
    const e = [{ ...dishes, rrule: "FREQ=YEARLY;BYWEEKNO=50" }, { ...dishes, start: "2026-12-05", end: "2026-12-06", rrule: "FREQ=YEARLY;BYWEEKNO=50" }];
    assert.deepEqual(seriesOf(e, { ate: "2026-12-30" }), [{ ...dishes, rrule: "FREQ=YEARLY;BYWEEKNO=50" }]);
    const another = [{ ...dishes, rrule: "RRULE:FREQ=WEEKLY" }, { ...dishes, start: "2026-12-05", end: "2026-12-06", rrule: "RRULE:FREQ=WEEKLY" }];
    assert.deepEqual(seriesOf(another, { ate: "2026-12-30" }), [{ ...dishes, rrule: "FREQ=WEEKLY" }]);
  });
  it("contada (10 vezes) e começada antes do que foi lido: até a última vez; inteira, continua contada", () => {
    const ten = { ...dishes, rrule: "FREQ=DAILY;COUNT=10" };
    const everyOne = readItems(ten, { ate: "2026-12-31" });
    assert.equal(seriesOf(everyOne, { ate: "2026-12-31" })[0].rrule, "FREQ=DAILY;COUNT=10");
    const end = seriesOf(everyOne.slice(6), { ate: "2026-12-31" })[0];
    assert.equal(end.rrule, "FREQ=DAILY;UNTIL=20261210");
    assert.equal(end.fora, undefined);
    const time = { ...calcium("Ana"), rrule: "FREQ=DAILY;COUNT=5" };
    assert.equal(seriesOf(readItems(time, { ate: "2026-12-31" }).slice(2), { ate: "2026-12-31" })[0].rrule, `FREQ=DAILY;UNTIL=${inUTC(as("2026-12-05", 8))}`);
  });
  it("só as do app, e o id de cada vez por dia", () => {
    const evs = [...readItems(dishes, { ate: "2026-12-03" }), { uid: "b", summary: "Reunião", start: as("2026-12-02", 9), end: as("2026-12-02", 10) }];
    assert.deepEqual(doApp(seriesOf(evs)).map((s) => s.uid), ["u-louca"]);
    assert.deepEqual([...timesOf(evs, "u-louca")], [["2026-12-01", "20261201"], ["2026-12-02", "20261202"], ["2026-12-03", "20261203"]]);
    assert.deepEqual([...timesOf(evs, "b")], [["2026-12-02", as("2026-12-02", 9)]]);
    assert.deepEqual([...timesOf(null, "b")], []);
  });
  it("o dia da vez, do jeito de cada calendário", () => {
    const z = new Date(2026, 11, 24, 19).toISOString().replace(/[-:]/g, "").replace(".000", "");
    for (const rid of ["20261224", "20261224T190000", z, `abc_9d2_${z}`, "2026-12-24", as("2026-12-24")]) assert.equal(turnDay(rid), "2026-12-24", rid);
    for (const rid of ["", null, "fake-12", "abc_R", "2026-99-99T10:00:00"]) assert.equal(turnDay(rid), "", String(rid));
    assert.equal(dayOf(as("2026-12-24", 23)), "2026-12-24");
    // a das 22h daqui já é o dia seguinte em Londres
    const late = new Date(2026, 11, 24, 22, 30).toISOString().replace(/[-:]/g, "").replace(".000", "");
    assert.deepEqual([turnDay(late), turnDay(`abc_${late}`)], ["2026-12-24", "2026-12-24"]);
  });
});

describe("parecidos: a mesma, em outro dia ou horário, para a pessoa decidir", () => {
  const near = (newList, current) => [...similar(newList.map((serie) => ({ serie, la: null })), current)].map(([s, x]) => [s.uid, x.uid]);
  const dose = (uid, h, m = 0) => ({ ...calcium("Ana", uid), start: as("2026-12-01", h, m), end: as("2026-12-01", h, m + 5) });
  it("o remédio, pelo horário mais perto, e cada uma do calendário por uma só", () => {
    assert.deepEqual(near([dose("a", 8, 10)], [dose("x", 12, 20), dose("y", 8, 50)]), [["a", "y"]]);
    assert.deepEqual(near([dose("a", 8, 10)], [dose("x", 8, 55), dose("y", 7, 30)]), [["a", "y"]], "40 minutos antes é mais perto que 45 depois");
    assert.deepEqual(near([dose("a", 8), dose("b", 9)], [dose("x", 9, 10)]), [["b", "x"]], "a das 8 não tem outra: volta");
  });
  it("a conta solta, pelo dia mais perto; a que se repete vem antes, quando a do arquivo se repete", () => {
    const bill = (uid, day) => ({ uid, summary: "Internet", start: day, end: onDay("2026-01-01", day), description: "#conta" });
    assert.deepEqual(near([bill("a", "2026-12-10")], [bill("x", "2026-11-10"), bill("y", "2026-12-20")]), [["a", "y"]]);
    assert.deepEqual(near([dose("a", 8)], [{ ...dose("x", 8, 5), rrule: undefined }, dose("y", 20)]), [["a", "y"]]);
  });
  it("de outro tipo ou de outro equipamento, não; sem dizer onde, pode ser", () => {
    const one = (uid, description) => ({ uid, summary: "Filtro", start: "2026-12-10", end: "2026-12-11", description });
    assert.deepEqual(near([one("a", "#rotina")], [one("x", "#conta")]), []);
    assert.deepEqual(near([one("a", "#manutencao\nEquipamento: Geladeira")], [one("x", "#manutencao\nEquipamento: Purificador")]), []);
    assert.deepEqual(near([one("a", "#manutencao\nEquipamento: Geladeira")], [one("x", "#manutencao")]), [["a", "x"]]);
    assert.deepEqual(near([one("a", "#manutencao")], [one("x", "#manutencao\nEquipamento: Geladeira")]), [["a", "x"]]);
  });
});

describe("comparar: o que já está no calendário não volta em dobro", () => {
  const la = (newList, current) => compare(newList, current).map((x) => (x.la ? x.la.uid : null));
  it("pelo uid, mesmo com o nome e a hora mudados depois", () => {
    assert.deepEqual(la([dishes], [{ ...dishes, summary: "Louça e pia", rrule: "FREQ=WEEKLY" }]), ["u-louca"]);
  });
  it("vários com o mesmo uid (o calendário que não diz a repetição): cada um com o do seu dia", () => {
    const day = (d) => ({ uid: "x", summary: "Feira", start: d, end: onDay("2026-12-01", d) });
    assert.deepEqual(compare([day("2026-12-05"), day("2026-12-12")], [day("2026-12-12")]).map((x) => !!x.la), [false, true]);
    assert.deepEqual(compare([day("2026-12-05")], [day("2026-12-12"), day("2026-12-05")]).map((x) => x.la.start), ["2026-12-05"]);
    assert.deepEqual(compare([{ ...dishes, uid: "x" }], [day("2026-12-05"), { ...dishes, uid: "x", summary: "Pia" }]).map((x) => x.la.summary), ["Pia"]);
  });
  it("sem o uid, pelo nome, a hora, o tipo, a pessoa e os dias, mesmo com a primeira vez já fora da janela lida", () => {
    const after = { ...dishes, uid: "novo", start: "2027-01-10", end: "2027-01-11" };
    assert.deepEqual(la([dishes], [after]), ["novo"]);
    assert.deepEqual(la([{ ...dishes, summary: "LAVAR A LOUCA " }], [after]), ["novo"]);
    assert.deepEqual(la([dishes], [{ ...after, rrule: "FREQ=DAILY;INTERVAL=1;WKST=SU" }]), ["novo"], "a mesma regra escrita de outro jeito");
    assert.deepEqual(la([dishes], [{ ...after, rrule: "FREQ=WEEKLY" }]), [null], "outra frequência é outra");
    assert.deepEqual(la([dishes], [{ ...after, rrule: undefined }]), [null], "um dia só não é a série");
    assert.deepEqual(la([dishes], [{ ...dishes, uid: "novo", rrule: undefined }]), [null], "nem começando no mesmo dia");
    assert.deepEqual(la([calcium("Ana")], [{ ...calcium("Beto"), uid: "x" }, { ...calcium("Ana"), uid: "y" }]), ["y"], "cada remédio com quem toma");
    assert.deepEqual(la([calcium("Ana")], [{ ...calcium("Ana"), uid: "z", start: as("2026-12-01", 20), end: as("2026-12-01", 20, 15) }]), [null], "outro horário é outra dose");
    assert.deepEqual(la([calcium("Ana")], [{ ...calcium("Ana"), uid: "z", start: as("2026-12-01", 18), end: as("2026-12-01", 18, 15) }]), [null], "a das 18h não é a das 8h");
  });
  it("uma do calendário vale por uma só do arquivo; os dias soltos de um .ics de antes valem todos pela série deles", () => {
    const another = { ...dishes, uid: "novo" };
    assert.deepEqual(la([{ ...dishes, uid: "a" }, { ...dishes, uid: "b" }], [another]), ["novo", null]);
    const loose = ["2026-12-03", "2026-12-04"].map((d) => ({ uid: `u-louca-${d}`, summary: dishes.summary, description: dishes.description, start: d, end: onDay("2026-12-01", d) }));
    assert.deepEqual(la(loose, [another]), ["novo", "novo"]);
    assert.deepEqual(la([{ ...loose[0], start: "2026-11-20", end: "2026-11-21" }], [another]), [null], "antes da série começar, não");
  });
  it("as duas partes de uma série cortada pelas férias não se confundem", () => {
    const before = { ...dishes, uid: "1", rrule: "FREQ=DAILY;UNTIL=20261210" };
    const after = { ...dishes, uid: "2", start: "2026-12-20", end: "2026-12-21" };
    assert.deepEqual(la([{ ...after, uid: "d" }, { ...before, uid: "a" }], [before, after]), ["2", "1"]);
  });
  it("a manutenção e a rotina que volta depois de feita mudam de dia: valem o nome e onde é", () => {
    const man = (uid, day, where = "") => ({ uid, summary: "Trocar o filtro", start: day, end: onDay("2026-01-01", day), description: `#manutencao\nA cada: 6 meses${where ? `\nEquipamento: ${where}` : ""}` });
    assert.deepEqual(la([man("a", "2026-12-10")], [man("b", "2027-06-10")]), ["b"]);
    assert.deepEqual(la([man("a", "2026-12-10", "Geladeira")], [man("b", "2027-06-10", "Purificador")]), [null]);
    const watering = (uid, day) => ({ uid, summary: "Regar", start: day, end: onDay("2026-01-01", day), description: "#rotina\nVolta: 3 dias depois de feita" });
    assert.deepEqual(la([watering("a", "2026-12-10")], [watering("b", "2026-12-13")]), ["b"]);
    const account = (uid, day) => ({ uid, summary: "IPVA", start: day, end: onDay("2026-01-01", day), description: "#conta\nValor: R$ 900,00" });
    assert.deepEqual(la([account("a", "2027-01-10")], [account("b", "2026-01-10")]), [null], "a conta de outro ano é outra");
    assert.deepEqual(la([account("a", "2027-01-10")], [account("b", "2027-01-10")]), ["b"]);
  });
  it("a regra que o app não sabe contar: só a igual, no mesmo começo", () => {
    const e = { ...dishes, rrule: "FREQ=YEARLY;BYWEEKNO=50" };
    assert.deepEqual(la([e], [{ ...e, uid: "n" }]), ["n"]);
    assert.deepEqual(la([e], [{ ...e, uid: "n", start: "2026-12-02", end: "2026-12-03" }]), [null]);
  });
});

describe("chaveSegue: as marcações e os pontos seguem o evento que voltou com outro uid", () => {
  const swaps = new Map([["calendar.casa|velho", { para: "calendar.casa|novo", vezes: new Map([["2026-12-24", "calendar.casa|novo|novo_20261224"]]) }]]);
  it("troca o uid e o id da vez, onde a chave tiver", () => {
    assert.equal(followKey("calendar.casa|velho|20261224", swaps), "calendar.casa|novo|novo_20261224");
    assert.equal(followKey("calendar.casa|velho|velho_20261224|+1", swaps), "calendar.casa|novo|novo_20261224|+1");
    assert.equal(followKey("calendar.casa|velho|20251224|parte|17", swaps), "calendar.casa|novo|20251224|parte|17", "um dia que não veio fica com o id de antes");
    assert.equal(followKey("calendar.casa|velho|2026-12-20|2026-12-17", swaps), "calendar.casa|novo|2026-12-20|2026-12-17", "a marca de outra vez (1.220.1): o dia em que foi feita e a vez ficam");
    assert.equal(followKey("maint|calendar.casa|velho|2026-12-24", swaps), "maint|calendar.casa|novo|2026-12-24");
    assert.equal(followKey("calendar.casa|velho", swaps), "calendar.casa|novo");
  });
  it("as outras ficam como estão", () => {
    for (const k of ["calendar.casa|outro|20261224", "extra|abc", "demerito|d1|x", "todo|todo.casa|velho", "calendar.casa|name:Regar", "", undefined]) assert.equal(followKey(k, swaps), k);
  });
});

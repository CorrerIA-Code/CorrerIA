// Os horários do Agora (rootfs/app/services/schedule.js), os casos de canto: o que é um horário, os períodos que não
// valem, uma casa sem nada, blocos e folhas sem a lista de horários e o mesmo horário duas vezes.
import { test } from "node:test";
import assert from "node:assert/strict";
import { ahead, buildSchedule, currentAt, fmtMin, nextAfter, normTime, occurrence, openNow, periodAt, toMin } from "../rootfs/app/services/schedule.js";

test("o que é um horário: HH:MM de 00:00 a 23:59 (a hora com um dígito também), só em texto", () => {
  assert.equal(normTime("07:30"), "07:30");
  for (const bad of ["24:00", "07:60", 730]) assert.equal(normTime(bad), null, String(bad));
  assert.equal(normTime("7:05"), "07:05");
  assert.equal(normTime(null), null);
  assert.equal(toMin("23:59"), 1439);
  assert.equal(toMin(undefined), null);
});

test("sem nenhum período que valha, é de manhã", () => {
  assert.equal(periodAt(600, {}), "manha");
  assert.equal(periodAt(600, { manha: "x", tarde: null }), "manha");
});

test("o período de uma hora: antes do primeiro do dia ainda é o último de ontem, também com os horários fora da ordem", () => {
  const at = (periods) => ["00:30", "02:00", "09:59", "10:00", "16:00", "23:59"].map((t) => periodAt(toMin(t), periods));
  assert.deepEqual(at({ manha: "05:00", tarde: "12:00", noite: "18:00" }), ["noite", "noite", "manha", "manha", "tarde", "noite"]);
  assert.deepEqual(at({ manha: "10:00", tarde: "15:00", noite: "01:00" }), ["tarde", "noite", "noite", "manha", "tarde", "tarde"]);
});

test("no mesmo minuto: a folha vem antes do horário do bloco, e ele antes do período, qualquer que seja a ordem dos blocos", () => {
  const blocks = [{ id: "b1", periods: ["noite"] }, { id: "b2", times: ["18:00"] }, { id: "b3" }];
  const house = (list) => ({ periods: { noite: "18:00" }, blocks: list, pages: [{ id: "p3", block: "b3", times: ["18:00"] }] });
  for (const list of [blocks, [...blocks].reverse()]) assert.deepEqual(buildSchedule(house(list)).map((e) => e.page || e.block), ["p3", "b2", "b1"]);
});

test("uma casa sem nada; blocos e folhas sem a lista de horários; o mesmo horário duas vezes vale uma", () => {
  assert.deepEqual(buildSchedule(null), []);
  assert.deepEqual(buildSchedule({}), []);
  const data = {
    blocks: [
      { id: "b1", name: "Remédios da Ana", periods: ["manha"], times: ["07:00", "7:00"], order: 0 },
      { id: "b2", name: "Recados do Beto", order: 1 },
    ],
    pages: [
      { id: "p1", block: "b1", text: "Vitamina" },
      { id: "p2", block: "b2", text: "Pão", times: ["08:00", "08:00"] },
    ],
  };
  const e = buildSchedule(data);
  assert.deepEqual(e.map((x) => [x.min, x.block, x.page, x.kind]), [
    [300, "b1", null, "period"],
    [420, "b1", null, "time"],
    [480, "b2", "p2", "page"],
  ]);
});

/** Números ao acaso que se repetem: a mesma casa em toda rodada. */
function dice(seed) {
  let t = seed;
  return (n) => {
    t = (t * 1103515245 + 12345) % 2147483648;
    return Math.floor((t / 2147483648) * n);
  };
}

test("o que abre, até quando e o que vem depois, contra um relógio que anda de minuto em minuto", () => {
  const any = dice(11);
  const time = () => fmtMin(any(24) * 60 + [0, 0, 30, 59][any(4)]);
  const holds = () => [0, 0, 5, 60, 480, 1440][any(6)];
  for (let n = 0; n < 250; n++) {
    const periods = { manha: time(), tarde: time(), noite: time() };
    const blocks = Array.from({ length: 1 + any(3) }, (_, i) => ({ id: `b${i}`, periods: any(2) ? [["manha", "tarde", "noite"][any(3)]] : [], times: any(2) ? [time()] : [], dur: holds() }));
    const pages = Array.from({ length: any(4) }, (_, i) => ({ id: `p${i}`, block: `b${any(blocks.length)}`, times: [time()], dur: holds() }));
    // cada coisa que abre: {at: o minuto, id, dur}; o bloco com o período e o horário iguais conta uma vez
    const opens = new Map();
    for (const b of blocks) for (const t of [...b.periods.map((p) => periods[p]), ...b.times]) opens.set(`${t}${b.id}`, { at: Number(t.slice(0, 2)) * 60 + Number(t.slice(3)), id: b.id, dur: b.dur });
    for (const p of pages) opens.set(p.id, { at: Number(p.times[0].slice(0, 2)) * 60 + Number(p.times[0].slice(3)), id: p.id, dur: p.dur });
    const startsAt = (min) => [...opens.values()].filter((x) => x.at === (min + 1440) % 1440);
    const entries = buildSchedule({ blocks, pages, periods });
    const ids = (g) => (g ? g.entries.map((e) => e.page || e.block).sort() : []);
    assert.equal(entries.length, opens.size);

    for (let k = 0; k < 6; k++) {
      const now = any(1440);
      const why = `${fmtMin(now)} ${JSON.stringify({ blocks, pages, periods })}`;
      let back = 0;
      while (back < 1440 && !startsAt(now - back).length) back++;
      const on = back < 1440 ? startsAt(now - back).filter((x) => !x.dur || back < x.dur) : [];
      const cur = currentAt(entries, now);
      assert.deepEqual(ids(cur), on.map((x) => x.id).sort(), why);
      assert.equal(openNow(entries, now), on.length, why);
      if (on.length) {
        // o fim: quando o tempo de todos passa ou outro horário começa; com um sem tempo, só o próximo horário
        let end = 1;
        while (end < 1440 - back && !startsAt(now + end).length && on.some((x) => back + end < x.dur)) end++;
        assert.equal(cur.end, on.some((x) => !x.dur) ? null : (now + end) % 1440, why);
      }
      const starts = [...new Set([...opens.values()].map((x) => x.at))];
      const later = Array.from({ length: 1440 }, (_, i) => now + 1 + i).filter((m) => startsAt(m).length);
      const next = nextAfter(entries, now);
      if (!starts.length || (starts.length === 1 && on.length)) assert.equal(next, null, why);
      else assert.deepEqual([next.min, next.tomorrow], [later[0] % 1440, later[0] >= 1440], why);
      const line = ahead(entries, now, 3).map((g) => [g.min, g.now, g.yesterday, g.tomorrow]);
      const first = on.length ? [[(now - back + 1440) % 1440, true, now < back, false]] : [];
      const others = later.filter((m) => !on.length || m % 1440 !== first[0][0]).map((m) => [m % 1440, false, false, m >= 1440]);
      assert.deepEqual(line, [...first, ...others].slice(0, 3), why);
    }
  }
});

test("o dia de um horário: o de agora começou hoje ou ontem; outro qualquer é a próxima vez, também na virada do ano", () => {
  const at = new Date(2026, 11, 31, 0, 30);
  assert.deepEqual([[1380, true], [30, true], [0, true], [30, false], [31, false]].map(([min, now]) => occurrence(min, at, now)), ["2026-12-30T23:00", "2026-12-31T00:30", "2026-12-31T00:00", "2027-01-01T00:30", "2026-12-31T00:31"]);
});

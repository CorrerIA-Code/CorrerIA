// O que as ferramentas leem do que a pessoa escreve, e os sensores de saúde do celular, nas beiradas.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { at, ymd } from "./helpers.mjs";
import { dm, parseDay, parseTime, partsId, pastDay } from "../rootfs/app/ai/tool-values.js";
import { IN_MINUTES, cleanOptions, serve, sugere } from "../rootfs/app/services/health-sensors.js";
import { cleanBlock, cleanSnippet, nextChange } from "../rootfs/app/integrations/memoria.js";
import { onDay, window } from "../rootfs/app/integrations/away-calendar.js";
import { dayWanted } from "../rootfs/app/services/away-plan.js";

describe("Os dias e as horas que se escrevem", () => {
  const today = at(2026, 12, 20, 10);
  it("a dose de hoje vale como dia passado, a de amanhã não", () => {
    assert.equal(pastDay("2026-12-20", "tomada", "2026-12-20"), "2026-12-20");
    assert.throws(() => pastDay("2026-12-21", "tomada", "2026-12-20"), /até hoje/);
  });
  it("dia e mês sem o ano: o mais perto, para a frente e para trás", () => {
    assert.equal(ymd(parseDay("05/01", today)), "2027-01-05");
    assert.equal(ymd(parseDay("30/12", at(2027, 1, 4, 10))), "2026-12-30");
    assert.equal(ymd(parseDay("20/12", today, "feito", { limite: at(2026, 12, 20) })), "2026-12-20", "o próprio limite vale");
    assert.equal(ymd(parseDay("21/12", today, "feito", { limite: at(2026, 12, 20) })), "2025-12-21");
    assert.equal(ymd(parseDay("20/12", today, "de", { desde: at(2026, 12, 20) })), "2026-12-20");
  });
  it("o dia que não existe é recusado, e não vira outro", () => {
    for (const bad of ["2026-02-30", "2026-13-05", "31/04/2026", "2026-00-10", "2026-11-31"]) assert.throws(() => parseDay(bad, today), /data inválida/, bad);
  });
  it("as horas vão até 23:59", () => {
    assert.deepEqual(["23:59", "9h", "0:00"].map((t) => parseTime(t)), ["23:59", "09:00", "00:00"]);
    for (const bad of ["24:00", "10:60"]) assert.throws(() => parseTime(bad), /horário inválido/, bad);
  });
  it("sem dia nenhum, o texto sai vazio; e o id precisa das três partes", () => {
    assert.deepEqual([dm(""), dm("2026-11-08")], ["", "08/11/2026"]);
    assert.deepEqual(partsId("c|u|2026-11-08"), { cal: "c", uid: "u", quando: "2026-11-08" });
    for (const bad of ["|u|2026-11-08", "cal||2026-11-08", "cal|u|", "cal|u"]) assert.equal(partsId(bad), null, bad);
  });
});

describe("Os sensores de saúde", () => {
  const st = (id, state, a = {}) => ({ entity_id: `sensor.${id}`, state: String(state), attributes: a });
  const kg = (id, n) => ({ st: st(id, n, { unit_of_measurement: "kg" }), nome: id });
  it("um minuto tem 60 mil milésimos", () => {
    assert.equal(60000 * IN_MINUTES.ms, 1);
    assert.equal(60 * IN_MINUTES.s, 1);
  });
  it("o sono cabe em um dia: 24 horas servem, mais do que isso não", () => {
    const sleep = (n, unit) => serve("dormiu", st("sono", n, { unit_of_measurement: unit, device_class: "duration" }));
    assert.deepEqual([sleep(24, "h"), sleep(24.1, "h"), sleep(1440, "min"), sleep(1441, "min"), sleep(86400, "s"), sleep(86460, "s")], [true, false, true, false, true, false]);
  });
  it("a pressão e a temperatura, dos dois limites para dentro", () => {
    const mmHg = (n) => serve("maxima", st("p", n, { unit_of_measurement: "mmHg" }));
    assert.deepEqual([39, 40, 300, 301].map(mmHg), [false, true, true, false]);
    const heat = (n) => serve("temperatura", st("t", n, { unit_of_measurement: "°C" }));
    assert.deepEqual([24.9, 25, 45, 45.1].map(heat), [false, true, true, false]);
  });
  it("de dois pesos iguais, o primeiro; do sono, o total e não uma fase dele", () => {
    assert.equal(sugere("medidas", [kg("peso_um", 82), kg("peso_dois", 82), kg("ossos", 3)]).peso, "sensor.peso_um");
    const duration = (id) => ({ st: st(id, 60, { unit_of_measurement: "min", device_class: "duration" }), nome: id });
    const got = sugere("sono", [duration("deep_sleep_duration"), duration("sleep_duration")]);
    assert.equal(got.dormiu, "sensor.sleep_duration");
    assert.equal(sugere("sono", [duration("deep_sleep_duration")]).dormiu, undefined, "só a fase não é o total");
  });
  it("dormir e acordar: dois horários em ordem; com um sem valor, pelo nome", () => {
    const length = { st: st("sleep_duration", 400, { unit_of_measurement: "min", device_class: "duration" }), nome: "sleep duration" };
    const hour = (id, state) => ({ st: st(id, state, { device_class: "timestamp" }), nome: id.replaceAll("_", " ") });
    const two = sugere("sono", [length, hour("sleep_b", "2026-11-02T09:00:00Z"), hour("sleep_a", "2026-11-02T02:00:00Z")]);
    assert.deepEqual([two.inicio, two.fim], ["sensor.sleep_a", "sensor.sleep_b"]);
    const named = sugere("sono", [length, hour("sleep_end", "unknown"), hour("sleep_start", "2026-11-02T02:00:00Z")]);
    assert.deepEqual([named.inicio, named.fim], ["sensor.sleep_start", "sensor.sleep_end"]);
    const three = sugere("sono", [length, hour("sleep_end", "2026-11-02T09:00:00Z"), hour("sleep_middle", "2026-11-02T05:00:00Z"), hour("sleep_start", "2026-11-02T02:00:00Z")]);
    assert.deepEqual([three.inicio, three.fim], ["sensor.sleep_start", "sensor.sleep_end"]);
  });
  it("as medidas sem sensor escolhido, ou com isso vazio", () => {
    assert.deepEqual(cleanOptions({ on: true, sensores: null }), { on: true, celular: false });
    assert.equal(cleanOptions({ on: false }), null);
  });
});

describe("O que o MemorIA manda", () => {
  const snippet = (more) => cleanSnippet({ inicio: "08:00", bloco: "Casa", texto: "oi", ...more });
  it("o de ontem é de ontem, um a mais já conta, e a cor que não veio fica vazia", () => {
    assert.deepEqual([snippet({ ontem: true }).ontem, snippet({}).ontem], [true, false]);
    assert.deepEqual([1, 0, -1, 150].map((outros) => snippet({ outros }).outros), [1, 0, 0, 99]);
    assert.deepEqual([snippet({}).cor, snippet({ cor: "azul" }).cor], ["", "azul"]);
  });
  it("o texto com letra colorida até o tamanho de uma folha inteira", () => {
    const [fits, tooLong] = ["a".repeat(200000), "a".repeat(200001)];
    assert.equal(snippet({ texto_formatado: fits }).texto_formatado.length, 200000);
    assert.equal(snippet({ texto_formatado: tooLong }).texto_formatado, undefined);
    const block = (texto_formatado) => cleanBlock({ id: "b1", nome: "Casa", bloco_id: "b1", bloco: "Casa", folha_id: "f1", titulo: "T", texto: "oi", texto_formatado });
    assert.equal(block(fits).texto_formatado.length, 200000);
    assert.equal(block(tooLong).texto_formatado, undefined);
  });
  it("o que começa agora troca só amanhã; o que começa daqui a um minuto, hoje", () => {
    const now = at(2026, 11, 2, 8, 0);
    const next = (inicio) => nextChange([{ inicio, agora: false }], now);
    assert.equal(next("08:00"), at(2026, 11, 3, 8, 0).getTime());
    assert.equal(next("08:01"), at(2026, 11, 2, 8, 1).getTime());
  });
});

describe("As férias e o dia que volta", () => {
  it("as férias que acabam hoje ainda são férias", () => {
    assert.ok(window({ from: "2026-11-01", to: "2026-11-10" }, "2026-11-10"));
    assert.equal(window({ from: "2026-11-01", to: "2026-11-10" }, "2026-11-11"), null);
  });
  it("o evento do dia todo de um dia continua de um dia, e o de três, de três; o sem fim certo, de um", () => {
    assert.deepEqual(onDay("2026-11-02", "2026-11-03", "2026-11-20"), { start: "2026-11-20", end: "2026-11-21" });
    assert.deepEqual(onDay("2026-11-02", "2026-11-05", "2026-11-20"), { start: "2026-11-20", end: "2026-11-23" });
    assert.deepEqual(onDay("2026-11-02", "", "2026-11-20"), { start: "2026-11-20", end: "2026-11-21" });
  });
  it("o que é do dia da volta não muda de dia; e canceladas as férias no dia da volta, ele fica lá", () => {
    const away = { from: "2026-11-08", to: "2026-11-11" };
    assert.deepEqual(dayWanted({ dia: "2026-11-12", volta: "" }, away, "2026-11-08"), { dia: "2026-11-12", volta: "" });
    assert.deepEqual(dayWanted({ dia: "2026-11-09", volta: "" }, away, "2026-11-08"), { dia: "2026-11-09", volta: "2026-11-12" });
    assert.deepEqual(dayWanted({ dia: "2026-11-09", volta: "2026-11-12" }, null, "2026-11-12"), { dia: "2026-11-12", volta: "" });
    assert.deepEqual(dayWanted({ dia: "2026-11-09", volta: "2026-11-12" }, null, "2026-11-08"), { dia: "2026-11-09", volta: "" });
  });
});

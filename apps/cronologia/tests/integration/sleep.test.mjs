// Integration, «A noite»: os sensores do sono no índice da casa, no servidor de verdade contra o Home Assistant de mentira
// (FAKE_SONO=1: a pulseira de Davi e o relógio de Aurora, com a noite de hoje inventada).
import { startStack } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";

const poe = (c, prefs) => c.call("cronologia/prefs/set_app", { prefs });

describe("CR-R49: a noite de cada pessoa", () => {
  let stack;
  let c;
  let h;
  const muda = (tk, state) => fetch(`${stack.ha}/dev/sono`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ entity_id: `sensor.dev_sono_davi_${tk}`, state }) });
  const noite = (ix, quem) => ((ix.sono || {}).noites || []).find((n) => n.quem === quem);
  before(async () => {
    stack = await startStack({ fakeEnv: { FAKE_SONO: "1" } });
    c = await stack.client();
    h = await stack.home(c);
  });
  after(async () => {
    if (stack) await stack.stop();
  });

  it("desligado de início: nada de ninguém", async () => {
    const ix = await h.wait((x) => x.sono && x.tracked.length, "o índice");
    assert.deepEqual(ix.sono, { ligado: false });
  });
  it("a lista dos sensores que servem, com a sugestão de cada pessoa, sem olhar o nome da integração", async () => {
    const r = await c.call("cronologia/sensores/lista", { grupo: "sono" });
    assert.deepEqual([r.sugestoes.Davi.dormiu, r.sugestoes.Davi.fim, r.sugestoes.Davi.variacao, r.sugestoes.Aurora.acordado], ["sensor.dev_sono_davi_sleep_asleep", "sensor.dev_sono_davi_sleep_end_time", "sensor.dev_sono_davi_heart_rate_variability", "sensor.dev_sono_aurora_sleep_awake"]);
    assert.ok(r.opcoes.dormiu.some((x) => x.id === "sensor.dev_sono_davi_sleep_deep" && x.agora === "70 min"));
    await assert.rejects(c.call("cronologia/sensores/lista", { grupo: "outro" }));
  });
  it("ligado e com os sensores escolhidos, a noite de hoje na hora", async () => {
    await poe(c, { sono_on: true });
    assert.deepEqual((await c.call("cronologia/bootstrap")).prefs.app.sono_sensores, {}, "ligar agora não escolhe por ninguém");
    await poe(c, { sono_sensores: (await c.call("cronologia/sensores/lista", { grupo: "sono" })).sugestoes });
    const ix = await h.wait((x) => noite(x, "Davi") && noite(x, "Aurora"), "as duas noites");
    const davi = noite(ix, "Davi");
    assert.deepEqual([davi.dormiu, davi.profundo, davi.leve, davi.rem, davi.acordado, davi.cama, davi.batimentos, davi.variacao, davi.oxigenio, "respiracao" in davi], [440, 70, 260, 110, 15, 455, 58, 42.5, 96, false]);
    assert.match(`${davi.inicio} ${davi.fim}`, /^\d\d:\d\d \d\d:\d\d$/);
    assert.equal(noite(ix, "Aurora").dormiu, 480, "sem o total, o tempo entre as duas horas");
  });
  it("um sensor que muda chega à tela; sem a hora de acordar, a noite sai", async () => {
    await muda("sleep_asleep", "6.5");
    assert.equal(noite(await h.wait((x) => (noite(x, "Davi") || {}).dormiu === 390, "a leitura nova"), "Davi").dormiu, 390);
    await muda("sleep_end_time", "unavailable");
    await h.wait((x) => x.sono.noites.length === 1, "só a noite de Aurora");
  });
  it("cada pessoa escolhe os sensores ou nenhum; o que não é id de sensor não entra", async () => {
    const aurora = { inicio: "sensor.dev_sono_aurora_sleep_start_time", fim: "sensor.dev_sono_aurora_sleep_end_time", acordado: "sensor.dev_sono_aurora_sleep_awake" };
    const r = await poe(c, { sono_sensores: { Aurora: {}, Davi: { ...aurora, rem: "../nada" }, "": { fim: "sensor.x" }, Mimi: 3 } });
    assert.deepEqual(r.app.sono_sensores, { Aurora: {}, Davi: aurora });
    const ix = await h.wait((x) => noite(x, "Davi") && !noite(x, "Aurora"), "a escolha de cada um");
    assert.equal(noite(ix, "Davi").dormiu, 480);
    await poe(c, { sono_sensores: { Aurora: aurora } });
    await h.wait((x) => noite(x, "Aurora"), "de volta");
  });
  it("reaberto, lê de novo; desligado, nenhum número fica", async () => {
    await stack.reabrirApp();
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => noite(x, "Aurora"), "a noite depois de reabrir");
    await poe(c, { sono_on: false });
    const ix = await h.wait((x) => x.sono && !x.sono.ligado, "desligado");
    assert.deepEqual(ix.sono, { ligado: false });
    assert.equal("sono_on" in (await c.call("cronologia/bootstrap")).prefs.app, false);
  });
});

describe("CR-R49: quem já usava", () => {
  it("o aparelho com o nome da pessoa vira a escolha dos sensores dela, e quem não mostrava continua sem", async () => {
    const stack = await startStack({ fakeEnv: { FAKE_SONO: "1" } });
    try {
      let c = await stack.client();
      await (await stack.home(c)).wait((x) => x.tracked.length, "o índice");
      await poe(c, { sono_de: { Aurora: false } });
      await poe(c, { sono_on: true });
      await stack.reabrirApp();
      c = await stack.client();
      const ix = await (await stack.home(c)).wait((x) => (x.sono.noites || []).length, "a noite de Davi");
      assert.deepEqual(ix.sono.noites.map((n) => n.quem), ["Davi"]);
      const { sono_sensores } = (await c.call("cronologia/bootstrap")).prefs.app;
      assert.deepEqual([Object.keys(sono_sensores), sono_sensores.Davi.dormiu], [["Davi"], "sensor.dev_sono_davi_sleep_asleep"]);
    } finally {
      await stack.stop();
    }
  });
});

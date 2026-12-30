// O Continuar da Nova folha (a última folha que a pessoa escreveu hoje) e o Limpar marcados. Uma casa inventada (Ana e Beto).
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import { History } from "../rootfs/app/data/history.js";
import { withoutMarked } from "../rootfs/app/helpers/writing.js";
import { home } from "./fixtures/home.mjs";
import { appDatabase } from "../rootfs/app/data/tables.js";
import { fakeLog, tmpDir } from "./_helpers.mjs";
import { until, close, enable } from "./_server.mjs";

after(close);

describe("as folhas que a pessoa escreveu hoje", () => {
  it("da última para a primeira, só as dela, e recomeça no dia seguinte", () => {
    let t = new Date(2026, 11, 25, 9, 0).getTime();
    const h = new History(appDatabase(tmpDir(), fakeLog()), fakeLog(), { agora: () => t });
    const writesText = (id, who) => h.wroteOut({ id, block: "b1", text: `Folha ${id}` }, null, who);
    assert.deepEqual(h.todays("Ana"), []);
    writesText("p1", "Ana");
    writesText("p2", "Ana");
    writesText("p3", "Beto");
    assert.deepEqual(h.todays("Ana"), ["p2", "p1"]);
    writesText("p1", "Ana"); // volta à primeira: ela passa a ser a última escrita, sem contar duas vezes nos Gráficos
    assert.deepEqual(h.todays("Ana"), ["p1", "p2"]);
    assert.deepEqual(h.todays("Beto"), ["p3"]);
    assert.deepEqual(h.todays(), []);
    assert.deepEqual(h.estado().edicoes.map((e) => e.slice(1)), [["b1", "Ana", 2], ["b1", "Beto", 1]]);
    t += 86400000;
    assert.deepEqual(h.todays("Ana"), []);
  });

  it("o servidor diz ao abrir a tela e a cada folha escrita; mudar só o horário não conta", async () => {
    const s = await enable(home(Date.now()));
    const ana = await s.tela("u-ana");
    assert.deepEqual((await ana("bootstrap")).escritas, []);
    await ana("page/save", { page: { id: "pg000000003", text: "Orçamentos\n\nPiso: loja da praça." } });
    await ana("page/save", { page: { id: "pg000000001", times: ["08:00"] } });
    const [text, time] = await until(() => (ana.avisos.length > 1 ? ana.avisos : null));
    assert.equal(text.quem, "Ana");
    assert.ok(!("quem" in time), "só o horário mudou");
    assert.deepEqual((await ana("bootstrap")).escritas, ["pg000000003"]);
    const beto = await s.tela("u-beto");
    assert.deepEqual((await beto("bootstrap")).escritas, []);
    await beto("page/check", { page_id: "pg000000003", n: 0, text: "x" }).then(assert.fail, (e) => assert.equal(e.code, "changed"));
  });
});

describe("Limpar marcados", () => {
  it("tira só as linhas marcadas, de qualquer jeito de marcar, e conta", () => {
    assert.deepEqual(withoutMarked("Mercado\n☑ Arroz\n☐ Café\n  [x] Pão\n[X] Leite\n[ ] Sal\nPagar no débito"), { text: "Mercado\n☐ Café\n[ ] Sal\nPagar no débito", n: 3 });
    assert.deepEqual(withoutMarked("Mercado\n☐ Café"), { text: "Mercado\n☐ Café", n: 0 });
    assert.deepEqual(withoutMarked(null), { text: "", n: 0 });
  });
});

// O nome cabe inteiro (o NAME do shared/text-sizes.js, 200 letras, o mesmo do campo da tela): nada fica cortado calado, e a ferramenta da IA acha
// pelo nome inteiro o que a tela guardou.
import { makeLog, tmpDir } from "./helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { Store } from "../rootfs/app/data/store.js";
import { cleanVaccines } from "../rootfs/app/services/vaccine-rules.js";
import { cleanDocs } from "../rootfs/app/services/document-rules.js";
import { cleanModels, cleanPreps } from "../rootfs/app/services/preparation-rules.js";
import { cleanCleaner, isHers } from "../rootfs/app/services/cleaner-rules.js";
import { limpaSensores } from "../rootfs/app/services/health-sensors.js";
import { Tools } from "../rootfs/app/ai/tools.js";

const long = (start) => `${start} ${"com um nome bem comprido, ".repeat(9)}`.slice(0, 199).trim();

describe("os nomes compridos", () => {
  it("a vacina, o documento, o modelo de preparativos e o sensor da pessoa ficam com o nome inteiro", () => {
    const name = long("Reforço");
    assert.equal(cleanVaccines({ vacx: [{ id: "x1", nome: name }] }).vacx[0].nome, name);
    assert.equal(cleanDocs([{ id: "dseguro", t: "seguro", nome: name, vence: "" }])[0].nome, name);
    const tasks = [{ nome: "Bolo", dias: 1 }];
    assert.equal(cleanModels({ m1: { nome: name, tarefas: tasks } }).m1.nome, name);
    assert.equal(cleanPreps({ feitos: { "calendar.casa|f1": { data: "2027-03-20", lista: "todo.casa", modelo: name, tarefas: tasks } } }).feitos["calendar.casa|f1"].modelo, name);
    assert.deepEqual(limpaSensores({ [name]: { peso: "sensor.balanca" } }, "medidas"), { [name]: { peso: "sensor.balanca" } });
  });
  it("a diarista é achada na agenda pelo nome que a pessoa escreveu", () => {
    const { palavra: word } = cleanCleaner({ on: true, palavra: "Limpeza da casa inteira com a Maria Aparecida" });
    assert.ok(isHers("Limpeza da casa inteira com a Maria Aparecida", word));
  });
  it("no placar: o que rendeu os pontos e o prêmio de cada pessoa, também depois de reabrir", () => {
    const dir = tmpDir();
    const [store, name, who] = [new Store(dir, makeLog()), long("Mutirão"), long("Ana")];
    store.addPoints({ key: "extra|1", who, points: 5, title: name, kind: "extra" });
    store.setPrizes("2026-11-02", "", { [who]: "Cinema" });
    store.flush();
    const { data } = new Store(dir, makeLog());
    assert.equal(data.score.entries[0].title, name);
    assert.deepEqual(data.score.prizes["2026-11-02"], { [who]: "Cinema" });
  });
  it("a ferramenta da IA acha o demérito pelo nome inteiro", async () => {
    const [store, name] = [new Store(tmpDir(), makeLog()), long("Toalha")];
    store.setApp({ score: { enabled: true, participants: ["Ana"], period: "semana" }, demerits: [{ id: "toalha", title: name, points: 5 }] });
    const tools = new Tools({ store, home: { index: {}, changed() {}, participant: () => "" }, log: makeLog(), calStates: () => new Map() });
    await tools.callFn("demeritos", { acao: "mudar", nome: name, pontos: 8 }, {}, new Date());
    assert.deepEqual(store.data.app.demerits.map((d) => [d.title, d.points]), [[name, 8]]);
  });
});

// Os alertas da Defesa Civil: a lista lida aos pedaços, o que vale para a cidade, o nome de todo dia e o ponto dentro do desenho.
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import bundled from "../rootfs/app/tables/disaster-names.json" with { type: "json" };
import { checkNames, eventName, isInside, readAlerts, useNames } from "../rootfs/app/integrations/civil-defense.js";
import { UnknownFormat } from "../rootfs/app/integrations/inmet.js";
import { feed } from "./_civil-defense.mjs";

const TOWN = { ibge: "5200050", points: [{ lat: -16.7, lon: -49.4 }] };
const SQUARE = "-17,-50 -17,-49 -16,-49 -16,-50 -17,-50";
const bytes = (text, size = 1e9) => {
  const all = new TextEncoder().encode(text);
  return Array.from({ length: Math.ceil(all.length / size) }, (_, i) => all.subarray(i * size, (i + 1) * size));
};
const read = (alertList, size) => readAlerts(bytes(feed(alertList), size), TOWN);

describe("os alertas da Defesa Civil", () => {
  it("lê o de quem tem o código da cidade, com o nome de todo dia, a hora, o texto e o que fazer", async () => {
    const [alert, ...rest] = await read([{ codes: ["5200050", "5208707"] }]);
    assert.deepEqual(rest, []);
    assert.deepEqual(alert, {
      id: "101-2026", fonte: "defesa", evento: "Chuva forte", grau: 2, inicio: Date.parse("2026-12-28T17:00:00Z"), fim: Date.parse("2026-12-29T02:00:00Z"),
      texto: "Risco de alagamento & queda de árvores.", fazer: "Ligue 199.", quem: "Defesa Civil Estadual de Goiás", link: "https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/saiba-como-agir",
    });
  });
  it("o que traz o código de outra cidade não vale, mesmo com o desenho em cima da casa", async () => {
    assert.deepEqual(await read([{ codes: ["5208707"], shapes: [SQUARE] }]), []);
  });
  it("o do estado todo, sem código, vale pelo desenho; sem o meio da cidade, não dá para saber", async () => {
    const alertList = [{ id: "1", shapes: ["0,0 0,1 1,1 1,0 0,0", SQUARE] }, { id: "2", shapes: ["0,0 0,1 1,1 1,0 0,0"] }, { id: "3" }];
    assert.deepEqual((await read(alertList)).map((a) => a.id), ["1"]);
    assert.deepEqual(await readAlerts(bytes(feed(alertList)), { ibge: "5200050", points: [] }), []);
  });
  it("de teste, cancelado, sem nome ou sem hora: fora; a gravidade que o módulo não conhece aparece como alta", async () => {
    const codes = ["5200050"];
    assert.deepEqual(await read([{ codes, status: "Test" }, { codes, type: "Cancel" }, { codes, event: "" }, { codes, expires: "" }, { codes, expires: "2026-12-28T13:00:00-03:00" }]), []);
  });
  it("o link do alerta só vale num site do governo", async () => {
    const links = ["https://www.gov.br/x", "http://www.gov.br/x", "https://gov.br.exemplo.com/x", "javascript:alert(1)", ""];
    const found = await read(links.map((web, i) => ({ id: String(i), codes: ["5200050"], web })));
    assert.deepEqual(found.map((a) => a.link), ["https://www.gov.br/x", undefined, undefined, undefined, undefined]);
  });
  it("a lista em outro formato é dita, e não vira «nenhum alerta»", async () => {
    const good = feed([{ codes: ["5200050"] }, { codes: ["1"] }]);
    for (const changed of [good.replaceAll("event>", "evento>"), good.replaceAll("<expires>", "<ate>").replaceAll("</expires>", "</ate>"), good.replace("</feed>", "</rss>"), "<alerts></alerts>"]) await assert.rejects(readAlerts(bytes(changed), TOWN), UnknownFormat);
    assert.deepEqual(await readAlerts(bytes(feed([])), TOWN), [], "sem nenhum alerta, a lista vazia vale");
    await assert.rejects(readAlerts(bytes("<html>Fora do ar</html>"), TOWN), (e) => !(e instanceof UnknownFormat));
  });
  it("sem a descrição, vale o título, sem o «Defesa Civil:» do começo; sem quem mandou, Defesa Civil", async () => {
    assert.deepEqual((await read([{ codes: ["5200050"], severity: "Unknown" }])).map((a) => a.grau), [2]);
    const [alert] = await read([{ codes: ["5200050"], description: "", sender: "" }]);
    assert.deepEqual([alert.texto, alert.quem], ["Chuva intensa. Cuidado.", "Defesa Civil"]);
  });
  it("em pedaços de qualquer tamanho dá o mesmo, também com o acento e o fim do alerta partidos", async () => {
    const alertList = [{ id: "1", codes: ["5200050"] }, { id: "2", codes: ["1"] }, { id: "3", codes: ["5200050"] }];
    const whole = await read(alertList);
    assert.deepEqual(whole.map((a) => a.id), ["1", "3"]);
    for (const size of [1, 7, 64, 1000]) assert.deepEqual(await read(alertList, size), whole, `pedaços de ${size}`);
  });
  it("a lista cortada ou que não é a lista dá erro, e a de antes continua valendo", async () => {
    await assert.rejects(readAlerts(bytes(feed([{ codes: ["5200050"] }]).slice(0, -20)), TOWN), /pela metade/);
    await assert.rejects(readAlerts(bytes("<html>Fora do ar</html>"), TOWN), /pela metade/);
    await assert.rejects(readAlerts([], TOWN), /pela metade/);
    const huge = { length: 200 * 1024 * 1024 };
    const decode = TextDecoder.prototype.decode;
    TextDecoder.prototype.decode = () => "";
    try {
      await assert.rejects(readAlerts([huge], TOWN), /grande demais/);
    } finally {
      TextDecoder.prototype.decode = decode;
    }
  });
  it("o nome técnico vira o de todo dia; o que não está na lista fica só com o fim, em minúsculas", () => {
    for (const [raw, name] of [["TEMPESTADE LOCAL/CONVECTIVA - CHUVAS INTENSAS", "Chuva forte"], ["TEMPESTADE LOCAL/CONVECTIVA - GRANIZO", "Granizo"], ["CORRIDAS DE MASSA - SOLO/LAMA", "Deslizamento de terra"], ["INCÊNDIO FLORESTAL - INCÊNDIOS EM ÁREAS NÃO PROTEGIDAS", "Incêndio florestal"], ["ONDA DE CALOR", "Onda de calor"], ["DOENÇAS INFECCIOSAS - DENGUE", "Dengue"]])
      assert.equal(eventName(raw), name);
  });
  it("os nomes vêm da tabela: a boa entra na hora, e a ruim é recusada", () => {
    checkNames(bundled.data);
    for (const wrong of [null, {}, { nomes: [] }, { nomes: [["Granizo", "Granizo"]] }, { nomes: [["granizo"]] }, { nomes: [["granizo", 3]] }, { nomes: [["a", "Granizo"]] }]) assert.throws(() => checkNames(wrong), /nomes dos desastres/, JSON.stringify(wrong));
    try {
      useNames({ nomes: [["queda de meteoro", "Meteoro"]] });
      assert.deepEqual([eventName("QUEDA DE METEORO"), eventName("GRANIZO")], ["Meteoro", "Granizo"]);
    } finally {
      useNames(bundled.data);
    }
  });
  it("o ponto dentro e fora do desenho, também o que não fecha", () => {
    assert.equal(isInside(SQUARE, { lat: -16.5, lon: -49.5 }), true);
    assert.equal(isInside("-17,-50 -17,-49 -16,-49 -16,-50", { lat: -16.5, lon: -49.5 }), true);
    for (const point of [{ lat: -15, lon: -49.5 }, { lat: -16.5, lon: -48 }, { lat: -16.5, lon: -51 }]) assert.equal(isInside(SQUARE, point), false);
    assert.equal(isInside("", { lat: 0, lon: 0 }), false);
  });
});

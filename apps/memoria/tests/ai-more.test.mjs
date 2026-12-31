// Ler com IA e a Conversa (rootfs/app/ai/ai.js) pelo que vai ao Home Assistant: a instrução de uma mensagem
// colada ou de fotos, as fotos na pasta media só enquanto a IA lê, o texto que volta limpo e o que a tela ouve quando
// falta algo. Um Home Assistant de mentira, duas IAs (uma lê fotos). Uma casa inventada (Ana e Beto).
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { AI, cleanText, MATERIAL_ONLY } from "../rootfs/app/ai/ai.js";
import { tmpDir, fakeLog } from "./_helpers.mjs";

const STATES = [
  { entity_id: "light.sala", state: "on", attributes: {} },
  { entity_id: "ai_task.zeta", state: "unknown", attributes: { friendly_name: "Zeta", supported_features: 1 } },
  { entity_id: "ai_task.alfa", state: "unknown", attributes: { friendly_name: "Alfa", supported_features: 1 } },
  { entity_id: "ai_task.sem_nome", state: "unknown", attributes: { supported_features: "3" } },
  { entity_id: "ai_task.so_anexos", state: "unknown", attributes: { friendly_name: "Só anexos", supported_features: 2 } },
  { entity_id: "ai_task.velha", state: "unknown", attributes: { friendly_name: "Velha" } },
];

/** Um Home Assistant que guarda o que recebeu e responde `resposta` à tarefa de IA; vê os arquivos na hora. */
function homeHA(response, { ready = true, mediaDir } = {}) {
  const ha = {
    ready,
    pedidos: [],
    send: async (m) => {
      ha.pedidos.push(m);
      if (m.type === "get_states") return STATES;
      if (m.type === "ai_task/preferences/get") return {};
      if (m.type === "call_service") {
        ha.naHora = (m.service_data.attachments || []).map((a) => {
          const name = a.media_content_id.split("/").pop();
          return fs.existsSync(path.join(mediaDir, "memoria", "ia-temp", name));
        });
        return typeof response === "function" ? response(m) : response;
      }
      return null;
    },
  };
  return ha;
}
const newOne = (ha, mediaDir, o = {}) => new AI({ ha, log: fakeLog(), mediaDir, ...o });
/** O que sobra na pasta das fotos da IA (o app apaga sem esperar: até 3 s para sair). */
async function emptied(media) {
  const dir = path.join(media, "memoria", "ia-temp");
  for (let i = 0; i < 60 && fs.readdirSync(dir).length; i++) await new Promise((r) => setTimeout(r, 50));
  return fs.readdirSync(dir);
}

describe("as IAs do Home Assistant: as que leem fotos primeiro, depois pelo nome", () => {
  it("sem nome, o id; sem os recursos, fora; a escolhida no app vazia é a padrão", async () => {
    const media = tmpDir();
    const ai = newOne(homeHA(null, { mediaDir: media }), media);
    const ents = await ai.entities();
    assert.deepEqual(ents.map((e) => [e.id, e.name, e.images]), [
      ["ai_task.sem_nome", "ai_task.sem_nome", true],
      ["ai_task.alfa", "Alfa", false],
      ["ai_task.zeta", "Zeta", false],
    ]);
    // sem selected nem selectedPhotos: o padrão do Home Assistant (nenhum preferido: o primeiro que pode)
    assert.equal(ai.selected(), "");
    assert.equal(ai.selectedPhotos(), "");
    assert.equal((await ai.resolve(false)).id, "ai_task.sem_nome");
  });

  it("a escolhida que sumiu, a indisponível e a que não lê fotos", async () => {
    const media = tmpDir();
    const ha = homeHA(null, { mediaDir: media });
    const itemList = [
      { id: "ai_task.alfa", name: "Alfa", images: false, available: true },
      { id: "ai_task.zeta", name: "Zeta", images: true, available: false },
    ];
    await assert.rejects(newOne(ha, media, { selected: () => "ai_task.outra" }).resolve(false, itemList), { code: "gone", message: /não está mais no Home Assistant/ });
    await assert.rejects(newOne(ha, media, { selected: () => "ai_task.zeta" }).resolve(false, itemList), { code: "unavailable", message: "Zeta está indisponível no Home Assistant." });
    await assert.rejects(newOne(ha, media, { selected: () => "ai_task.alfa" }).resolve(true, itemList), { code: "no_vision", message: /^Alfa não lê fotos/ });
  });
});

describe("Ler com IA: uma mensagem colada", () => {
  it("vai a instrução de transformar a mensagem, com a guarda na frente, e volta o texto limpo", async () => {
    const media = tmpDir();
    const ha = homeHA({ response: { data: { text: "Feira\r\n\r\n\r\n\r\n- banana\n- maçã  " } } }, { mediaDir: media });
    const ai = newOne(ha, media, { selected: () => "ai_task.alfa" });
    const out = await ai.extract({ text: "  [10:02] Ana: compra banana e maçã na feira  " });
    assert.deepEqual(out, { text: "Feira\n\n- banana\n- maçã", provider: "Alfa", entity: "ai_task.alfa" });
    const call = ha.pedidos.find((m) => m.type === "call_service");
    assert.equal(call.service_data.entity_id, "ai_task.alfa");
    assert.equal(call.service_data.task_name, "MemorIA: Ler mensagem colada"); // O nome do Uso da IA
    assert.ok(call.service_data.instructions.startsWith(MATERIAL_ONLY));
    assert.match(call.service_data.instructions, /Transforme a mensagem abaixo/);
    assert.match(call.service_data.instructions, /Mensagem:\n"""\n\[10:02\] Ana: compra banana e maçã na feira\n"""/);
    assert.equal(call.service_data.attachments, undefined);
    assert.equal(call.service_data.structure.text.required, true);
  });

  it("nada para ler: nada vai à IA; sem conexão, a tela ouve isso", async () => {
    const media = tmpDir();
    const ha = homeHA(null, { mediaDir: media });
    assert.deepEqual(await newOne(ha, media).extract({ text: "   ", images: "não é lista" }), { text: "", provider: null });
    assert.deepEqual(await newOne(ha, media).extract({ text: 42 }), { text: "", provider: null });
    assert.equal(ha.pedidos.length, 0);
    await assert.rejects(newOne(homeHA(null, { ready: false, mediaDir: media }), media).extract({ text: "oi" }), { code: "no_ai", message: "Sem conexão com o Home Assistant." });
  });

  it("uma mensagem maior que a IA lê de uma vez vai em partes, até a última linha; parada no meio, diz o que falta", async () => {
    const media = tmpDir();
    const ha = homeHA({ response: { data: { text: "Resumo" } } }, { mediaDir: media });
    const sent = () => ha.pedidos.filter((m) => m.type === "call_service").map((m) => m.service_data.instructions);
    const rows = (n) => Array.from({ length: n }, (_, i) => `linha ${i}`).join("\n");
    const long = rows(3000); // umas 32 mil letras
    assert.ok(long.length > 30000);
    const out = await newOne(ha, media).extract({ text: long });
    assert.deepEqual([out.text.split("\n\n").length, out.partes.length, "resto" in out], [sent().length, sent().length, false]);
    for (const i of [0, 1, 1499, 2998, 2999]) assert.equal(sent().filter((t) => new RegExp(`(^|\\n)linha ${i}(\\n|$)`, "m").test(t)).length, 1, `a linha ${i}, uma vez só`);
    // com treze fotos: três pedidos; o segundo falha, e o que já foi lido vale
    const ai = newOne(ha, media), read = ai._read.bind(ai);
    let n = 0;
    ai._read = (...a) => (++n === 2 ? Promise.reject(new Error("caiu")) : read(...a));
    const half = await ai.extract({ text: long, images: Array.from({ length: 13 }, () => ({ mime: "image/png", data: "iVBORw0KGgo=" })) });
    assert.deepEqual([half.text, half.fotos_resto, half.resto.startsWith("linha "), half.resto.endsWith("linha 2999")], ["Resumo", 7, true, true]);
  });

  it("a IA que não devolve nada: o texto vazio", async () => {
    const media = tmpDir();
    for (const response of [null, {}, { response: null }, { response: { data: 7 } }]) {
      const out = await newOne(homeHA(response, { mediaDir: media }), media).extract({ text: "Beto: pão" });
      assert.equal(out.text, "");
    }
  });
});

describe("Ler com IA: fotos e PDF", () => {
  const png = Buffer.from("png de mentira").toString("base64");

  it("as fotos vão como anexos da pasta media, só enquanto a IA lê; uma foto ou várias páginas", async () => {
    const media = tmpDir();
    const ha = homeHA({ response: { data: { body: ["Página 1", "Página 2"] } } }, { mediaDir: media });
    const ai = newOne(ha, media, { selected: () => "ai_task.alfa", selectedPhotos: () => "ai_task.sem_nome" });
    const out = await ai.extract({ text: "", images: [{ data: png, mime: "image/png" }, { data: png, mime: "application/pdf" }, { data: `data:image/jpeg;base64,${png}`, mime: "image/jpeg" }] });
    assert.deepEqual(out, { text: "Página 1\nPágina 2", provider: "ai_task.sem_nome", entity: "ai_task.sem_nome" });
    const call = ha.pedidos.find((m) => m.type === "call_service");
    assert.match(call.service_data.instructions, /Transcreva estas fotos de páginas de caderno/);
    assert.deepEqual(call.service_data.attachments.map((a) => [a.media_content_id.replace(/arq-[0-9a-f]{12}/, "arq-X"), a.media_content_type]), [
      ["media-source://media_source/local/memoria/ia-temp/arq-X.png", "image/png"],
      ["media-source://media_source/local/memoria/ia-temp/arq-X.pdf", "application/pdf"],
      ["media-source://media_source/local/memoria/ia-temp/arq-X.jpg", "image/jpeg"],
    ]);
    assert.deepEqual(ha.naHora, [true, true, true], "os arquivos estavam lá quando a IA leu");
    assert.deepEqual(await emptied(media), [], "e saíram depois");

    // o que a pessoa disse da foto vai junto (a dica do ler_arquivo)
    assert.doesNotMatch(call.service_data.instructions, /O que a pessoa disse/);
    const hinted = homeHA({ response: { data: { body: "Ata" } } }, { mediaDir: media });
    await newOne(hinted, media).extract({ text: "só a página da direita", images: [{ data: png, mime: "image/jpeg" }] });
    assert.match(hinted.pedidos.find((m) => m.type === "call_service").service_data.instructions, /O que a pessoa disse ao mandar .*:\n"""\nsó a página da direita\n"""/);

    // uma foto só; quantas forem
    const one = homeHA({ response: { data: { content: "Recado da Ana" } } }, { mediaDir: media });
    const photos = Array.from({ length: 8 }, () => ({ data: png, mime: "image/jpeg" }));
    assert.equal((await newOne(one, media).extract({ images: photos.slice(0, 1) })).text, "Recado da Ana");
    assert.match(one.pedidos.find((m) => m.type === "call_service").service_data.instructions, /Transcreva esta foto de uma página/);
    const many = homeHA({ response: { data: "ok" } }, { mediaDir: media });
    await newOne(many, media).extract({ images: photos });
    assert.deepEqual(many.pedidos.filter((m) => m.type === "call_service").map((m) => m.service_data.attachments.length), [6, 2], "em partes, e vão todas");
  });

  it("revisão: um arquivo que não é foto nem PDF (ou sem o tipo) é recusado antes de ir à IA, como na Conversa", async () => {
    const media = tmpDir();
    const ha = homeHA({ response: { data: "x" } }, { mediaDir: media });
    for (const bad of [{ data: png, mime: "text/plain" }, { data: png, mime: "image/heic" }, { data: png }, { data: "não é base64!", mime: "image/png" }]) {
      await assert.rejects(newOne(ha, media).extract({ images: [{ data: png, mime: "image/png" }, bad] }), { code: "invalid_format", message: /Use uma foto \(JPG ou PNG\) ou um PDF/ });
    }
    assert.equal(ha.pedidos.filter((m) => m.type === "call_service").length, 0, "nada foi à IA");
    const temp = path.join(media, "memoria", "ia-temp");
    assert.deepEqual(fs.existsSync(temp) ? fs.readdirSync(temp) : [], [], "nem para a pasta media");
  });

  it("a pasta media fora do alcance: nada vai, e a tela ouve por quê", async () => {
    const root = tmpDir();
    const file = path.join(root, "media");
    fs.writeFileSync(file, "um arquivo no lugar da pasta");
    const ha = homeHA({ response: { data: "x" } }, { mediaDir: file });
    await assert.rejects(newOne(ha, file).extract({ images: [{ data: png, mime: "image/png" }] }), { code: "no_media", message: /Não consegui preparar o arquivo para a IA/ });
    assert.equal(ha.pedidos.filter((m) => m.type === "call_service").length, 0);
  });

  it("a IA que falha: as fotos saem da pasta assim mesmo", async () => {
    const media = tmpDir();
    const ha = homeHA(() => {
      throw new Error("Unsupported file type");
    }, { mediaDir: media });
    await assert.rejects(newOne(ha, media).extract({ images: [{ data: png, mime: "image/png" }] }), { code: "ha_error", message: "A IA recusou o pedido. Resposta dela: «Unsupported file type»." });
    assert.deepEqual(await emptied(media), []);
  });
});

describe("o texto que volta da IA", () => {
  it("de um objeto (também uma lista dentro dele) ou de um texto; o resto vira vazio; inteiro, por mais comprido", () => {
    assert.equal(cleanText({ text: "a" }), "a");
    assert.equal(cleanText({ body: "b" }), "b");
    assert.equal(cleanText({ content: "c" }), "c");
    assert.equal(cleanText({ outro: "d" }), "");
    assert.equal(cleanText({ text: ["Feira", "- pão"] }), "Feira\n- pão");
    assert.equal(cleanText({ content: ["x", "y"] }), "x\ny");
    assert.equal(cleanText(null), "");
    assert.equal(cleanText(12), "");
    assert.equal(cleanText("  um\r\ndois\n\n\n\ntrês  "), "um\ndois\n\ntrês");
    assert.equal(cleanText("x".repeat(60000)).length, 60000); // Não corta: o que passa de uma folha segue na outra
  });
});

describe("a Conversa: o que a tela ouve", () => {
  const ctx = { blocos: [{ id: "b1", nome: "Mercado", folhas: [] }] };
  const msgs = (text) => ({ messages: [{ role: "user", text: text }], context: ctx });

  it("sem uma mensagem da pessoa por último: Escreva alguma coisa", async () => {
    const media = tmpDir();
    const ai = newOne(homeHA(null, { mediaDir: media }), media);
    await assert.rejects(ai.chat({ messages: [] }), { code: "invalid_format", message: "Escreva alguma coisa." });
    await assert.rejects(ai.chat({ messages: [{ role: "user", text: "oi" }, { role: "ia", text: "Olá, Ana" }] }), { code: "invalid_format" });
    await assert.rejects(ai.chat(null), { code: "invalid_format" });
  });

  it("sem conexão; a pasta media fora do alcance com um arquivo", async () => {
    const media = tmpDir();
    await assert.rejects(newOne(homeHA(null, { ready: false, mediaDir: media }), media).chat(msgs("oi")), { code: "no_ai" });
    const file = path.join(tmpDir(), "media");
    fs.writeFileSync(file, "x");
    const ha = homeHA({ response: { data: { resposta: "ok" } } }, { mediaDir: file });
    const photo = [{ data: Buffer.from("jpg").toString("base64"), mime: "image/jpeg", nome: "nota.jpg" }];
    await assert.rejects(newOne(ha, file).chat(msgs("o que diz?"), new Date(), photo), { code: "no_media" });
    assert.equal(ha.pedidos.filter((m) => m.type === "call_service").length, 0);
  });

  it("a IA que não responde nada: tente de novo; com a resposta em texto, ela volta", async () => {
    const media = tmpDir();
    for (const response of [null, { response: null }, { response: { data: { resposta: "", acoes: [] } } }, { response: { data: 5 } }]) {
      await assert.rejects(newOne(homeHA(response, { mediaDir: media }), media).chat(msgs("oi")), { code: "formato", message: "A IA não respondeu. Tente de novo." });
    }
    const ok = await newOne(homeHA({ response: { data: "Oi, Ana!" } }, { mediaDir: media }), media, { selected: () => "ai_task.zeta" }).chat(msgs("oi"));
    assert.deepEqual(ok, { reply: "Oi, Ana!", actions: [], provider: "Zeta", entity: "ai_task.zeta" });
  });

  it("com uma foto: vai como anexo, o nome dela fica na mensagem, e sai da pasta depois", async () => {
    const media = tmpDir();
    const ha = homeHA({ response: { data: { resposta: "É a lista do Beto." } } }, { mediaDir: media });
    const photo = [{ data: Buffer.from("jpg").toString("base64"), mime: "image/jpeg", nome: "lista.jpg" }];
    const out = await newOne(ha, media, { selectedPhotos: () => "ai_task.sem_nome" }).chat(msgs("o que diz?"), new Date(), photo);
    assert.equal(out.reply, "É a lista do Beto.");
    assert.equal(out.entity, "ai_task.sem_nome");
    const call = ha.pedidos.find((m) => m.type === "call_service");
    assert.equal(call.service_data.task_name, "MemorIA: Conversa por chat");
    assert.equal(call.service_data.attachments.length, 1);
    assert.deepEqual(ha.naHora, [true]);
    assert.match(call.service_data.instructions, /lista\.jpg/);
    assert.deepEqual(await emptied(media), []);
  });
});

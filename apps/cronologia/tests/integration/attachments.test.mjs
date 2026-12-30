// Integration: os arquivos das contas, das manutenções e dos remédios pela tela (/api/anexos, só com o ingress): guardar (o item novo achado pelo
// calendário, o título e o início), o tipo pelos bytes, os limites, baixar, apagar, a série apagada leva os arquivos, Ler com a IA (sugestões, sem o
// número de série nem o IMEI), o Mandar ao Gemini Notebook pelo estado.json do CorrerIA, o .zip do backup de ida e volta e a ferramenta do CorrerIA
// (só os nomes). Só arquivos inventados (um PDF de poucos bytes).
import { startStack, day, waitFor } from "./harness.mjs";
import { describe, it, before, after } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const PDF = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n");
const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(24)]);
const STATE = "correria/notebook/estado.json";

describe("1.193.0: os Anexos", () => {
  let stack;
  let c;
  let h;
  let lightPower = "";
  let filterSel = "";
  const q = (o) => new URLSearchParams(o).toString();
  const submit = (o, buf, name = "arquivo.pdf") => fetch(`${stack.url}/api/anexos?${q(o)}`, { method: "POST", body: buf, headers: { "x-file-name": encodeURIComponent(name) } });
  const itemList = async (key) => (await fetch(`${stack.url}/api/anexos?${q({ chave: key })}`)).json();
  const uidOf = async (cal, title) => {
    const evs = await (await fetch(`${stack.ha}/api/calendars/${cal}?start=${day(-30)}&end=${day(60)}`, { headers: { authorization: "Bearer dev" } })).json();
    return evs.find((e) => e.summary === title).uid;
  };
  const state = (o) => {
    fs.mkdirSync(path.join(stack.dirs.share, "correria", "notebook"), { recursive: true });
    fs.writeFileSync(path.join(stack.dirs.share, STATE), JSON.stringify(o));
  };

  before(async () => {
    stack = await startStack();
    c = await stack.client();
    h = await stack.home(c);
    await h.wait((x) => x.tracked.length >= 2 && x.bills.length >= 1, "the fake calendars in the index");
    lightPower = `calendar.casa|${await uidOf("calendar.casa", "Conta de luz")}`;
    filterSel = `calendar.casa|${await uidOf("calendar.casa", "Trocar o filtro de água")}`;
  });
  after(async () => {
    if (stack) await stack.stop();
  });

  it("guardar, listar e baixar; o tipo pelos bytes; a pasta não tem o nome do arquivo", async () => {
    const res = await submit({ chave: lightPower, tipo: "conta", rotulo: "boleto", dia: day(3), titulo: "Conta de luz" }, PDF, "Boleto de dezembro.pdf");
    assert.equal(res.status, 200);
    const { anexo: attachment } = await res.json();
    assert.deepEqual([attachment.nome, attachment.mime, attachment.rotulo, attachment.dia, attachment.tamanho], ["Boleto de dezembro.pdf", "application/pdf", "boleto", day(3), PDF.length]);
    assert.equal(attachment.arquivo, undefined, "o caminho no disco não sai");
    const l = await itemList(lightPower);
    assert.deepEqual(l.anexos.map((a) => a.id), [attachment.id]);
    assert.equal(l.notebook, false);
    assert.equal(l.receitas, false);
    assert.deepEqual(fs.readdirSync(path.join(stack.dirs.data, "anexos", attachment.hash)), [`${attachment.id}.pdf`]);
    const b = await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}`);
    assert.equal(b.status, 200);
    assert.equal(b.headers.get("content-type"), "application/pdf");
    assert.match(b.headers.get("content-disposition"), /^attachment; filename="Boleto de dezembro\.pdf"; filename\*=UTF-8''Boleto%20de%20dezembro\.pdf$/);
    assert.ok(Buffer.from(await b.arrayBuffer()).equals(PDF));
    // um .pdf que não é PDF, um tipo sem anexos, um item inválido
    const docx = await submit({ chave: lightPower, tipo: "conta" }, Buffer.from("PK\u0003\u0004 um docx de mentira, nada de PDF"), "nota.pdf");
    assert.equal(docx.status, 400);
    assert.match((await docx.json()).error, /Só PDF, JPG, PNG ou WebP/);
    assert.equal((await submit({ chave: lightPower, tipo: "rotina" }, PDF)).status, 400);
    assert.equal((await submit({ chave: "../../etc", tipo: "conta" }, PDF)).status, 400);
    assert.equal((await fetch(`${stack.url}/api/anexos/0123456789abcdef/0123456789ab`)).status, 404);
    assert.equal((await fetch(`${stack.url}/api/anexos/nada`)).status, 404);
    assert.equal((await fetch(`${stack.url}/api/anexos`, { method: "PUT" })).status, 405);
  });

  it("1.245.0: a foto de um documento da pessoa: guarda e baixa; a IA e o Gemini Notebook não a recebem", async () => {
    const { anexo: attachment } = await (await submit({ chave: "documento|dteste1", tipo: "documento" }, PDF, "passaporte.pdf")).json();
    assert.deepEqual((await itemList("documento|dteste1")).anexos.map((a) => a.id), [attachment.id]);
    assert.equal((await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}`)).status, 200);
    for (const action of ["ler", "notebook"]) {
      const r = await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}/${action}`, { method: "POST" });
      assert.deepEqual([r.status, (await r.json()).code], [403, "so_aqui"], action);
    }
    assert.equal((await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}`, { method: "DELETE" })).status, 200);
  });

  it("os limites: 15 MB (413) e 6 por item", async () => {
    const big = await submit({ chave: filterSel, tipo: "manutencao" }, Buffer.concat([PDF, Buffer.alloc(15 * 1024 * 1024)]));
    assert.equal(big.status, 413);
    assert.match((await big.json()).error, /até 15 MB/);
    const ids = [];
    for (let i = 0; i < 6; i++) {
      const r = await submit({ chave: filterSel, tipo: "manutencao", rotulo: "nota", titulo: "Trocar o filtro de água" }, i % 2 ? PNG : PDF, `nota ${i}.pdf`);
      assert.equal(r.status, 200);
      ids.push((await r.json()).anexo);
    }
    const seventh = await submit({ chave: filterSel, tipo: "manutencao" }, PDF);
    assert.equal(seventh.status, 400);
    assert.match((await seventh.json()).error, /Até 6 anexos por item/);
    // apagar um abre lugar
    for (const a of ids.slice(1)) assert.equal((await fetch(`${stack.url}/api/anexos/${a.hash}/${a.id}`, { method: "DELETE" })).status, 200);
    assert.equal((await itemList(filterSel)).anexos.length, 1);
    assert.equal((await fetch(`${stack.url}/api/anexos/${ids[1].hash}/${ids[1].id}`, { method: "DELETE" })).status, 404);
  });

  it("Ler com a IA: só sugestões, sem o número de série nem o IMEI; com o Usar IA desligado, 409", async () => {
    const [a] = (await itemList(filterSel)).anexos;
    const res = await fetch(`${stack.url}/api/anexos/${a.hash}/${a.id}/ler`, { method: "POST" });
    assert.equal(res.status, 200);
    const out = await res.json();
    assert.equal(out.tipo, "manutencao");
    assert.equal(out.item.notes, "Refil modelo X");
    assert.doesNotMatch(JSON.stringify(out), /SN4821377|356938035643809/);
    assert.deepEqual([out.item.every_n, out.item.every_unit, out.item.last], [6, "meses", day(-30)]);
    assert.match(out.item.warranty_until, /^\d{4}-\d{2}-\d{2}$/);
    assert.ok(stack.app.lines.some((l) => /fake AI call/.test(l) || /Anexo lido por IA/.test(l)));
    // No Uso da IA, o anexo à parte das fotos
    const usage = await c.call("cronologia/ai/usage");
    assert.equal(usage.hoje.tipos.anexo, 1, "Ler anexo, não Fotos");
    // nada mudou no item: a manutenção é a mesma
    const ix = h.latest.maint.find((m) => m.summary === "Trocar o filtro de água");
    assert.ok(ix && !/Refil/.test(ix.notes || ""));
    await c.call("cronologia/prefs/set_app", { prefs: { ai_off: true } });
    const off = await fetch(`${stack.url}/api/anexos/${a.hash}/${a.id}/ler`, { method: "POST" });
    assert.equal(off.status, 409);
    assert.equal((await off.json()).code, "ai_off");
    await c.call("cronologia/prefs/set_app", { prefs: { ai_off: false } });
  });

  it("Mandar ao Gemini Notebook: só com o CorrerIA conectado; a receita só com a chave das receitas", async () => {
    const [account] = (await itemList(lightPower)).anexos;
    const doSend = (a) => fetch(`${stack.url}/api/anexos/${a.hash}/${a.id}/notebook`, { method: "POST" });
    assert.equal((await doSend(account)).status, 409, "sem o estado.json");
    state({ conectado: false });
    assert.equal((await itemList(lightPower)).notebook, false);
    state({ conectado: true, ultimo: {} });
    assert.equal((await itemList(lightPower)).notebook, true);
    const r = await doSend(account);
    assert.equal(r.status, 200);
    const { slug } = await r.json();
    const inputData = path.join(stack.dirs.share, "cronologia", "notebook", "entrada");
    assert.deepEqual(fs.readdirSync(inputData).sort(), [`${slug}.json`, `${slug}.pdf`]);
    const meta = JSON.parse(fs.readFileSync(path.join(inputData, `${slug}.json`), "utf8"));
    assert.deepEqual([meta.titulo, meta.app], ["Conta de luz · Boleto de dezembro.pdf", "cronologia"]);
    assert.ok(fs.readFileSync(path.join(inputData, `${slug}.pdf`)).equals(PDF));
    assert.deepEqual((await itemList(lightPower)).anexos[0].notebook, { estado: "na_fila" });
    // o CorrerIA mandou e apagou: o estado vem do estado.json
    fs.rmSync(inputData, { recursive: true });
    state({ conectado: true, ultimo: { [`cronologia/${slug}`]: { estado: "enviado", em: "2026-12-13T21:40:00-03:00", fonte_id: "f1" } } });
    assert.deepEqual((await itemList(lightPower)).anexos[0].notebook, { estado: "enviado", em: "2026-12-13T21:40:00-03:00" });
    // a receita: desligado de início (dado de saúde)
    const medicine = `calendar.remedios|${await uidOf("calendar.remedios", "Cálcio")}`;
    const rec = await (await submit({ chave: medicine, tipo: "remedio", rotulo: "receita", titulo: "Cálcio" }, PNG, "receita.png")).json();
    const denied = await doSend(rec.anexo);
    assert.equal(denied.status, 403);
    assert.equal((await denied.json()).code, "receitas_off");
    await c.call("cronologia/prefs/set_app", { prefs: { notebook_receitas: true } });
    assert.equal((await itemList(medicine)).receitas, true);
    assert.equal((await doSend(rec.anexo)).status, 200);
    await c.call("cronologia/prefs/set_app", { prefs: { notebook_receitas: false } });
    assert.equal((await itemList(medicine)).receitas, false);
  });

  it("o item novo do formulário (achado pelo título e o início) e a série apagada leva os arquivos", async () => {
    await c.call("calendar/event/create", { entity_id: "calendar.casa", event: { summary: "IPTU", start: day(20), end: day(21), description: "#conta\nValor: R$ 300,00" } });
    const res = await submit({ cal: "calendar.casa", titulo: "IPTU", inicio: day(20), tipo: "conta", rotulo: "boleto", dia: day(20) }, PDF, "iptu.pdf");
    assert.equal(res.status, 200);
    const { chave: key, anexo: attachment } = await res.json();
    assert.equal(key, `calendar.casa|${await uidOf("calendar.casa", "IPTU")}`);
    assert.equal((await itemList(key)).anexos.length, 1);
    // um que não existe
    const nothingVal = await submit({ cal: "calendar.casa", titulo: "Não existe", inicio: day(20), tipo: "conta" }, PDF);
    assert.equal(nothingVal.status, 404);
    // apagar um dia só não leva; apagar a série toda, leva
    await c.call("calendar/event/delete", { entity_id: "calendar.casa", uid: key.split("|")[1] });
    assert.deepEqual((await itemList(key)).anexos, []);
    assert.equal(fs.existsSync(path.join(stack.dirs.data, "anexos", attachment.hash)), false);
  });

  it("os cantos: sem rótulo, o nome mal escrito, o horário com hora, o erro do Gemini Notebook, nada a mover", async () => {
    await c.call("calendar/event/create", { entity_id: "calendar.casa", event: { summary: "Vacina do Rex", start: `${day(12)}T09:30:00`, end: `${day(12)}T10:00:00`, description: "#remédio\nDose: 1 dose\nQuem toma: Rex" } });
    // o nome com um % solto: fica o nome do formato; sem rótulo nem dia
    const res = await fetch(`${stack.url}/api/anexos?${q({ cal: "calendar.casa", titulo: "Vacina do Rex", inicio: `${day(12)}T09:30:00`, tipo: "remedio" })}`, { method: "POST", body: PNG, headers: { "x-file-name": "%E0%A4%A" } });
    assert.equal(res.status, 200);
    const { chave: key, anexo: attachment } = await res.json();
    assert.equal(attachment.rotulo, undefined);
    assert.match(attachment.nome, /\.png$/);
    assert.equal((await submit({ cal: "calendar.casa", titulo: "Vacina do Rex", inicio: "ontem", tipo: "remedio" }, PNG)).status, 400);
    assert.equal((await submit({ cal: "calendar.casa", titulo: "Vacina do Rex", inicio: `${day(12)}T11:30:00`, tipo: "remedio" }, PNG)).status, 404, "outra hora: não é ele");
    // o Gemini Notebook com o erro do CorrerIA (o arquivo de um remédio: só com a chave das receitas)
    state({ conectado: true, ultimo: {} });
    assert.equal((await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}/notebook`, { method: "POST" })).status, 403);
    await c.call("cronologia/prefs/set_app", { prefs: { notebook_receitas: true } });
    const nb = await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}/notebook`, { method: "POST" });
    assert.equal(nb.status, 200);
    const slug = (await nb.json()).slug;
    fs.rmSync(path.join(stack.dirs.share, "cronologia", "notebook", "entrada"), { recursive: true, force: true });
    state({ conectado: true, ultimo: { [`cronologia/${slug}`]: { estado: "erro", em: "2026-12-13T10:00:00-03:00", motivo: "limite de fontes" } } });
    assert.deepEqual((await itemList(key)).anexos[0].notebook, { estado: "erro", em: "2026-12-13T10:00:00-03:00", motivo: "limite de fontes" });
    // apagar sem rótulo
    assert.equal((await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}`, { method: "DELETE" })).status, 200);
    assert.equal((await fetch(`${stack.url}/api/anexos?${q({ chave: "x" })}`)).status, 200);
  });

  it("mudou de calendário: os anexos vão junto", async () => {
    await c.call("calendar/event/create", { entity_id: "calendar.casa", event: { summary: "Revisar o aquecedor", start: day(30), end: day(31), description: "#manutenção\nA cada: 1 ano" } });
    const { chave: src } = await (await submit({ cal: "calendar.casa", titulo: "Revisar o aquecedor", inicio: day(30), tipo: "manutencao", rotulo: "manual" }, PDF, "manual.pdf")).json();
    // Numa ordem só, com a mudança
    const r = await c.call("calendar/event/update", { entity_id: "calendar.casa", uid: src.split("|")[1], para: "calendar.pessoal", event: { summary: "Revisar o aquecedor", start: day(30), end: day(31), description: "#manutenção\nA cada: 1 ano" } });
    const to = `calendar.pessoal|${await uidOf("calendar.pessoal", "Revisar o aquecedor")}`;
    assert.equal(`${r.entity_id}|${r.uid}`, to);
    assert.deepEqual((await itemList(to)).anexos.map((a) => a.nome), ["manual.pdf"]);
  });

  it("o .zip do backup leva os anexos e o Importar traz de volta", async () => {
    const zip = Buffer.from(await (await fetch(`${stack.url}/api/export/zip`)).arrayBuffer());
    assert.ok(zip.includes(Buffer.from("anexos/indice.json")));
    const [before] = (await itemList(lightPower)).anexos;
    await fetch(`${stack.url}/api/anexos/${before.hash}/${before.id}`, { method: "DELETE" });
    assert.deepEqual((await itemList(lightPower)).anexos, []);
    const imp = await fetch(`${stack.url}/api/import`, { method: "POST", body: zip, headers: { "x-file-name": "cronologia.zip" } });
    assert.equal(imp.status, 200);
    const [back] = (await itemList(lightPower)).anexos;
    assert.deepEqual([back.id, back.nome, back.rotulo], [before.id, "Boleto de dezembro.pdf", "boleto"]);
    const b = await fetch(`${stack.url}/api/anexos/${back.hash}/${back.id}`);
    assert.ok(Buffer.from(await b.arrayBuffer()).equals(PDF));
  });

  it("a ferramenta do CorrerIA: só os nomes e quantos; e o recursos.anexos", async () => {
    await c.call("cronologia/prefs/set_app", { prefs: { correria_on: true } });
    const file = path.join(stack.dirs.share, "cronologia", "correria.json");
    await waitFor(() => fs.existsSync(file) && JSON.parse(fs.readFileSync(file, "utf8")).recursos, { what: "correria.json" });
    const j = JSON.parse(fs.readFileSync(file, "utf8"));
    assert.equal(j.recursos.anexos, true);
    const tool = async (arguments_) => {
      const res = await fetch(`${stack.url}/api/integracao/ferramentas`, { method: "POST", headers: { authorization: `Bearer ${j.chave}`, "x-app": "CorrerIA", "content-type": "application/json" }, body: JSON.stringify({ nome: "anexos", argumentos: arguments_, pessoa: { id: "person.ana", nome: "Ana" }, cliente: "Claude" }) });
      return res.json();
    };
    const allItems = JSON.parse((await tool({})).texto);
    assert.ok(allItems.some((x) => x.item === "Conta de luz" && x.tipo === "Conta a pagar" && x.anexos === 1));
    const one = JSON.parse((await tool({ item: "luz" })).texto);
    assert.deepEqual(one[0].anexos.map((a) => [a.nome, a.rotulo, a.formato]), [["Boleto de dezembro.pdf", "Boleto", "PDF"]]);
    assert.doesNotMatch(JSON.stringify(one), /%PDF|base64/);
    assert.match((await tool({ item: "nada disso" })).texto, /Nenhum item com anexos/);
  });

  // Os caminhos que faltavam
  it("os caminhos que faltavam: a lista sem chave, dois de uma vez para outro calendário, o item sem título no Gemini Notebook", async () => {
    assert.deepEqual((await (await fetch(`${stack.url}/api/anexos`)).json()).anexos, [], "sem a chave: nada");
    await c.call("calendar/event/create", { entity_id: "calendar.casa", event: { summary: "Limpar a calha", start: day(40), end: day(41), description: "#manutenção\nA cada: 6 meses" } });
    const src = `calendar.casa|${await uidOf("calendar.casa", "Limpar a calha")}`;
    // sem o título: no Gemini Notebook vai o nome do tipo
    const { anexo: attachment } = await (await submit({ chave: src, tipo: "manutencao" }, PDF, "nota.pdf")).json();
    await submit({ chave: src, tipo: "manutencao" }, PNG, "foto.png");
    state({ conectado: true, ultimo: {} });
    const nb = await fetch(`${stack.url}/api/anexos/${attachment.hash}/${attachment.id}/notebook`, { method: "POST" });
    const { slug } = await nb.json();
    const inputData = path.join(stack.dirs.share, "cronologia", "notebook", "entrada");
    assert.equal(JSON.parse(fs.readFileSync(path.join(inputData, `${slug}.json`), "utf8")).titulo, "Manutenção · nota.pdf");
    // o CorrerIA respondeu sem o estado nem a data: fica vazio, sem o motivo
    fs.rmSync(inputData, { recursive: true, force: true });
    state({ conectado: true, ultimo: { [`cronologia/${slug}`]: {} } });
    assert.deepEqual((await itemList(src)).anexos.find((a) => a.id === attachment.id).notebook, { estado: "", em: "" });
    // os dois de uma vez
    await c.call("calendar/event/update", { entity_id: "calendar.casa", uid: src.split("|")[1], para: "calendar.pessoal", event: { summary: "Limpar a calha", start: day(40), end: day(41), description: "#manutenção\nA cada: 6 meses" } });
    assert.deepEqual((await itemList(`calendar.pessoal|${await uidOf("calendar.pessoal", "Limpar a calha")}`)).anexos.map((a) => a.nome).sort(), ["foto.png", "nota.pdf"]);
  });
});

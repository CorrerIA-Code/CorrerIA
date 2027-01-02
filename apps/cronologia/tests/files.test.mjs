// Os Anexos das contas, das manutenções e dos remédios (data/attached-files.js): o tipo pelos bytes, os limites, apagar, a faxina dos órfãos, o .zip e o
// Mandar ao Gemini Notebook. Só arquivos inventados (um PDF de poucos bytes feito aqui).
import { describe, it, beforeEach } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { Files, fileKind, hashOf, cleanName, notebookStatus, leaveOnNotebook, slugOf, MAX_BYTES, MAX_PER_ITEM, LABELS } from "../rootfs/app/data/attached-files.js";
import { tmpDir } from "./helpers.mjs";

const PDF = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n");
const JPG = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.alloc(20)]);
const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(20)]);
const WEBP = Buffer.concat([Buffer.from("RIFF"), Buffer.alloc(4), Buffer.from("WEBPVP8 "), Buffer.alloc(8)]);
const ACCOUNT = "calendar.casa|conta-luz";
const DAY = 86400000;

let dir;
let file;
beforeEach(() => {
  dir = tmpDir("cronologia-anexos-");
  file = new Files({ dir: path.join(dir, "anexos") });
});

describe("os anexos: guardar e ler", () => {
  it("o tipo vem dos bytes, nunca do nome; o nome no disco não tem o texto de quem mandou", () => {
    assert.deepEqual([PDF, JPG, PNG, WEBP].map(fileKind), ["application/pdf", "image/jpeg", "image/png", "image/webp"]);
    assert.equal(fileKind(Buffer.from("PK\u0003\u0004 um docx qualquer")), null);
    assert.equal(fileKind(Buffer.from("%PDF")), null, "curto demais");
    assert.equal(fileKind("texto"), null);
    const a = file.adicionar(ACCOUNT, { tipo: "conta", rotulo: "boleto", dia: "2026-12-10", nome: "../../Boleto dezembro.pdf", buf: PDF });
    assert.match(a.id, /^[a-f0-9]{12}$/);
    assert.equal(a.hash, hashOf(ACCOUNT));
    assert.equal(a.arquivo, `${a.id}.pdf`);
    assert.deepEqual([a.nome, a.mime, a.tamanho, a.rotulo, a.dia], ["Boleto dezembro.pdf", "application/pdf", PDF.length, "boleto", "2026-12-10"]);
    assert.deepEqual(fs.readdirSync(path.join(dir, "anexos", a.hash)), [a.arquivo]);
    if (process.platform !== "win32") assert.equal(fs.statSync(path.join(dir, "anexos", a.hash, a.arquivo)).mode & 0o777, 0o600);
    // um .pdf que é um docx: recusado
    assert.throws(() => file.adicionar(ACCOUNT, { tipo: "conta", nome: "nota.pdf", buf: Buffer.from("PK\u0003\u0004 docx docx docx") }), /Só PDF, JPG, PNG ou WebP/);
    const { a: readData, buf } = file.abrir(a.hash, a.id);
    assert.equal(readData.nome, "Boleto dezembro.pdf");
    assert.ok(buf.equals(PDF));
    assert.deepEqual(file.lista(ACCOUNT).map((x) => x.id), [a.id]);
    assert.deepEqual(file.contagens(), { [ACCOUNT]: 1 });
    assert.equal(cleanName("", "image/png"), "arquivo.png");
    assert.equal(cleanName('a:b*"c"<d>.jpg', "image/jpeg"), "abcd.jpg");
  });
  it("os limites: 15 MB, 6 por item, só contas, manutenções e remédios, os rótulos de cada um", () => {
    assert.deepEqual(Object.keys(LABELS), ["conta", "manutencao", "remedio", "documento"]);
    const big = Buffer.concat([PDF, Buffer.alloc(MAX_BYTES)]);
    assert.throws(() => file.adicionar(ACCOUNT, { tipo: "conta", buf: big }), (e) => e.code === "too_big");
    assert.throws(() => file.adicionar(ACCOUNT, { tipo: "rotina", buf: PDF }), /Esse tipo não tem anexos/);
    assert.throws(() => file.adicionar(ACCOUNT, { tipo: "conta", rotulo: "bula", buf: PDF }), /Rótulo inválido: boleto, fatura, comprovante/);
    assert.throws(() => file.adicionar("nada", { tipo: "conta", buf: PDF }), /Item inválido/);
    assert.throws(() => file.adicionar(ACCOUNT, { tipo: "conta", dia: "ontem", buf: PDF }), /Dia inválido/);
    assert.throws(() => file.adicionar(ACCOUNT, { tipo: "conta", buf: Buffer.alloc(0) }), /Arquivo vazio/);
    for (let i = 0; i < MAX_PER_ITEM; i++) file.adicionar(ACCOUNT, { tipo: "conta", buf: i % 2 ? PNG : JPG });
    assert.throws(() => file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF }), (e) => e.code === "limit" && /Até 6 anexos/.test(e.message));
  });
  it("apagar um, apagar a série inteira; o que não existe", () => {
    const a = file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF });
    const b = file.adicionar(ACCOUNT, { tipo: "conta", buf: PNG });
    file.apagar(a.hash, a.id);
    assert.deepEqual(file.lista(ACCOUNT).map((x) => x.id), [b.id]);
    assert.throws(() => file.abrir(a.hash, a.id), (e) => e.code === "not_found");
    assert.throws(() => file.abrir("../..", "x"), (e) => e.code === "not_found");
    file.apagar(b.hash, b.id);
    assert.equal(fs.existsSync(path.join(dir, "anexos", a.hash)), false, "a pasta vazia sai");
    file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF });
    file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF });
    assert.equal(file.deleteItem(ACCOUNT), 2);
    assert.equal(file.deleteItem(ACCOUNT), 0);
    assert.deepEqual(file.lista(ACCOUNT), []);
    // o arquivo que sumiu do disco
    const c = file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF });
    fs.rmSync(path.join(dir, "anexos", c.hash, c.arquivo));
    assert.throws(() => file.abrir(c.hash, c.id), /sumiu/);
  });
});

describe("a faxina dos órfãos (30 dias, como o sweepPhotos do ResolvIA)", () => {
  it("a série apagada fora do app sai depois de 30 dias; a que voltou fica; a que envelheceu fica; sem o calendário lido, nada", () => {
    const now = Date.parse("2026-12-13T12:00:00Z");
    file.adicionar(ACCOUNT, { tipo: "conta", titulo: "Conta de luz", buf: PDF });
    file.adicionar("calendar.casa|filtro", { tipo: "manutencao", titulo: "Trocar o filtro", buf: PDF });
    file.adicionar("calendar.fora|receita", { tipo: "remedio", buf: PDF });
    const readSet = (cal) => cal === "calendar.casa";
    const lightPower = (day) => ({ [ACCOUNT]: { dia: day, tipo: "conta", titulo: "Conta de luz" } });
    // a conta ainda está lá; o filtro não; o calendário fora não foi lido
    assert.equal(file.varrer({ vistas: lightPower("2026-12-10"), lidos: readSet, desde: "2026-05-27", now }), 0);
    const idx = file.ler().itens;
    assert.equal(idx[hashOf(ACCOUNT)].ultimo_dia, "2026-12-10");
    assert.ok(idx[hashOf("calendar.casa|filtro")].sumiu_em);
    assert.equal(idx[hashOf("calendar.fora|receita")].sumiu_em, undefined);
    assert.equal(file.varrer({ vistas: lightPower("2026-12-10"), lidos: readSet, desde: "2026-05-27", now: now + 29 * DAY }), 0, "29 dias: ainda não");
    assert.equal(file.varrer({ vistas: lightPower("2026-12-10"), lidos: readSet, desde: "2026-05-27", now: now + 31 * DAY }), 1);
    assert.deepEqual(file.lista("calendar.casa|filtro"), []);
    // a que voltou antes dos 30 dias fica; a que só tinha dias antes do começo da janela envelheceu: fica
    file.varrer({ vistas: {}, lidos: readSet, desde: "2026-05-27", now });
    assert.equal(file.varrer({ vistas: { [ACCOUNT]: { dia: "2026-12-11", tipo: "conta", titulo: "Luz" } }, lidos: readSet, desde: "2026-05-27", now: now + DAY }), 0);
    assert.equal(file.ler().itens[hashOf(ACCOUNT)].titulo, "Luz", "o nome segue o da agenda");
    assert.equal(file.ler().itens[hashOf(ACCOUNT)].sumiu_em, undefined);
    assert.equal(file.varrer({ vistas: {}, lidos: readSet, desde: "2027-01-01", now: now + 60 * DAY }), 0, "envelheceu");
    assert.equal(file.lista(ACCOUNT).length, 1);
    // uma pasta sem índice (uma gravação que caiu no meio) sai
    fs.mkdirSync(path.join(dir, "anexos", "0123456789abcdef"));
    file.varrer({ lidos: readSet, now });
    assert.equal(fs.existsSync(path.join(dir, "anexos", "0123456789abcdef")), false);
  });
});

describe("revisão: o índice dos anexos que estraga (antes, a faxina apagava todos os arquivos)", () => {
  const now = Date.parse("2026-12-13T12:00:00Z");
  const lightPower = { [ACCOUNT]: { dia: "2026-12-10", tipo: "conta", titulo: "Conta de luz" } };
  const index = () => path.join(dir, "anexos", "indice.json");
  it("as séries que estão no calendário voltam para o índice; de quem não se sabe, a pasta fica", () => {
    const a = file.adicionar(ACCOUNT, { tipo: "conta", rotulo: "boleto", titulo: "Conta de luz", nome: "boleto.pdf", buf: PDF });
    const b = file.adicionar("calendar.fora|receita", { tipo: "remedio", nome: "receita.png", buf: PNG });
    fs.writeFileSync(path.join(dir, "anexos", a.hash, "leia.txt"), "outra coisa, que não é um anexo");
    const notices = [];
    file.log = { info() {}, warn: (m) => notices.push(m) };
    for (const bad of ['{"versao": 1, "itens": {"cort', "null"]) {
      fs.writeFileSync(index(), bad);
      assert.equal(file.varrer({ vistas: lightPower, lidos: (cal) => cal === "calendar.casa", desde: "2026-05-27", now }), 0);
      const [back, ...more] = file.lista(ACCOUNT);
      assert.deepEqual([back.id, back.nome, back.mime, back.tamanho, more.length], [a.id, "arquivo.pdf", "application/pdf", PDF.length, 0]);
      assert.ok(file.abrir(a.hash, a.id).buf.equals(PDF));
      assert.ok(fs.existsSync(path.join(dir, "anexos", b.hash, b.arquivo)), "o calendário dela não foi lido");
    }
    assert.equal(notices.length, 2);
    assert.match(notices[0], /^Anexos: o índice não abre e ficou guardado em indice\.json\.ilegivel-\d+\. Os arquivos continuam lá\.$/);
    // o calendário de fora voltou, dois meses depois: a série dele também
    const recipe = { "calendar.fora|receita": { dia: "2026-12-11", tipo: "remedio", titulo: "Receita" } };
    assert.equal(file.varrer({ vistas: { ...lightPower, ...recipe }, lidos: () => true, desde: "2026-05-27", now: now + 60 * DAY }), 0);
    assert.deepEqual(file.contagens(), { [ACCOUNT]: 1, "calendar.fora|receita": 1 });
  });
  it("o índice está lá e não dá para ler: nada sai", () => {
    const a = file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF });
    fs.rmSync(index());
    fs.mkdirSync(index());
    assert.throws(() => file.varrer({ vistas: {}, lidos: () => true, desde: "2026-05-27", now }));
    assert.ok(fs.existsSync(path.join(dir, "anexos", a.hash, a.arquivo)));
  });
});

describe("o evento recriado e a mudança de calendário", () => {
  it("o Feito no Google apaga e cria: os anexos seguem a série nova do mesmo tipo e nome, no mesmo calendário", () => {
    const now = Date.parse("2026-12-13T12:00:00Z");
    const readSet = () => true;
    const a = file.adicionar("calendar.google|velho", { tipo: "manutencao", titulo: "Trocar o filtro", dia: "2026-12-01", buf: PDF });
    file.adicionar("calendar.google|outro", { tipo: "manutencao", titulo: "Limpar o ar", buf: PNG });
    const sights = {
      "calendar.google|novo": { dia: "2027-06-01", tipo: "manutencao", titulo: "Trocar o Filtro" },
      "calendar.google|outro": { dia: "2027-01-01", tipo: "manutencao", titulo: "Limpar o ar" },
      "calendar.casa|novo2": { dia: "2027-06-01", tipo: "manutencao", titulo: "Trocar o filtro" },
    };
    assert.equal(file.varrer({ vistas: sights, lidos: readSet, desde: "2026-05-27", now }), 0);
    const [b] = file.lista("calendar.google|novo");
    assert.equal(b.id, a.id);
    assert.equal(b.hash, hashOf("calendar.google|novo"));
    assert.ok(file.abrir(b.hash, b.id).buf.equals(PDF));
    assert.deepEqual(file.lista("calendar.google|velho"), []);
    assert.deepEqual(file.lista("calendar.casa|novo2"), [], "outro calendário: não");
    assert.equal(file.ler().itens[b.hash].ultimo_dia, "2027-06-01");
  });
  it("os anexos nunca vão para outro compromisso: nem o de outro nome, nem o de outro tipo, nem o que já tem os dele", () => {
    const now = Date.parse("2026-12-13T12:00:00Z");
    const filter = (uid, more = {}) => ({ [`calendar.google|${uid}`]: { dia: "2027-06-01", tipo: "manutencao", titulo: "Trocar o filtro", ...more } });
    file.adicionar("calendar.google|velho", { tipo: "manutencao", titulo: "Trocar o filtro", buf: PDF });
    file.adicionar("calendar.google|velho2", { tipo: "manutencao", titulo: "Trocar o filtro", buf: JPG });
    file.adicionar("calendar.google|com-os-dele", { tipo: "manutencao", titulo: "Trocar o filtro", buf: PNG });
    const others = { ...filter("nome", { titulo: "Limpar o filtro" }), ...filter("tipo", { tipo: "conta" }), ...filter("com-os-dele") };
    const sweep = (sights) => file.varrer({ vistas: sights, lidos: () => true, desde: "2026-05-27", now });
    sweep(others);
    assert.deepEqual(Object.keys(file.contagens()).sort(), ["calendar.google|com-os-dele", "calendar.google|velho", "calendar.google|velho2"]);
    // um só voltou: leva os de um, e os do outro continuam esperando
    sweep({ ...others, ...filter("novo") });
    assert.deepEqual(file.contagens(), { "calendar.google|novo": 1, "calendar.google|com-os-dele": 1, "calendar.google|velho2": 1 });
    const { itens } = new Files({ dir: path.join(dir, "anexos") }).ler();
    assert.deepEqual([itens[hashOf("calendar.google|novo")].sumiu_em, !!itens[hashOf("calendar.google|velho2")].sumiu_em], [undefined, true], "e ficou gravado");
  });
  it("a faxina grava o último dia e o nome que mudaram, também quando é só um deles", () => {
    const now = Date.parse("2026-12-13T12:00:00Z");
    const kept = () => {
      const it = new Files({ dir: path.join(dir, "anexos") }).ler().itens[hashOf(ACCOUNT)];
      return [it.ultimo_dia, it.titulo, !!it.sumiu_em];
    };
    file.adicionar(ACCOUNT, { tipo: "conta", titulo: "Conta de luz", dia: "2026-12-10", buf: PDF });
    file.adicionar(ACCOUNT, { tipo: "conta", dia: "2026-11-10", buf: PDF });
    assert.deepEqual(kept(), ["2026-12-10", "Conta de luz", false], "um comprovante de um mês antigo não volta o dia");
    for (const [seen, after] of [
      [{ dia: "2027-01-10", titulo: "Conta de luz" }, ["2027-01-10", "Conta de luz", false]],
      [{ dia: "2027-01-10", titulo: "Luz da casa" }, ["2027-01-10", "Luz da casa", false]],
      [null, ["2027-01-10", "Luz da casa", true]],
      [{ dia: "2027-01-10", titulo: "Luz da casa" }, ["2027-01-10", "Luz da casa", false]],
    ]) {
      file.varrer({ vistas: seen ? { [ACCOUNT]: { tipo: "conta", ...seen } } : {}, lidos: () => true, desde: "2026-05-27", now });
      assert.deepEqual(kept(), after);
    }
  });
  it("a foto de um documento apagado sai um dia depois; a do que voltou, fica; e as dos compromissos não entram nisso", () => {
    const now = Date.parse("2026-12-13T12:00:00Z");
    for (const key of ["documento|dabcd1", "documento|dabcd2"]) file.adicionar(key, { tipo: "documento", buf: JPG });
    file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF });
    const left = (ids, when) => (file.scanDocuments(new Set(ids), when), Object.keys(file.contagens()).sort());
    const everyOne = [ACCOUNT, "documento|dabcd1", "documento|dabcd2"];
    assert.deepEqual(left(["dabcd1"], now), everyOne);
    assert.deepEqual(left(["dabcd1"], now + DAY - 1), everyOne, "ainda dá para desfazer");
    assert.deepEqual(left(["dabcd1", "dabcd2"], now + DAY + 1), everyOne, "voltou");
    assert.deepEqual(left(["dabcd1"], now + 5 * DAY), everyOne, "apagado de novo: a conta recomeça");
    assert.deepEqual(left(["dabcd1"], now + 6 * DAY + 1), [ACCOUNT, "documento|dabcd1"]);
  });
  it("mover: o item foi para outro calendário, e nenhum arquivo fica pelo caminho", () => {
    const src = "calendar.casa|a";
    const to = "calendar.ana|b";
    for (let i = 0; i < 4; i++) file.adicionar(src, { tipo: "remedio", titulo: "Lecitina", buf: PDF });
    for (let i = 0; i < 3; i++) file.adicionar(to, { tipo: "remedio", buf: JPG });
    // Antes iam até completar 6, e o resto saía do disco
    assert.equal(file.mover(src, to), 4);
    assert.equal(file.lista(to).length, 7);
    assert.deepEqual(file.lista(src), []);
    assert.equal(file.ler().itens[hashOf(to)].titulo, "Lecitina");
    assert.equal(file.mover(src, to), 0, "nada mais lá");
    assert.equal(file.mover(to, to), 0);
    assert.equal(file.mover(to, "nada"), 0);
  });
});

describe("o .zip do backup", () => {
  it("vão os anexos em uso e voltam no Importar e no Restaurar; os de fora do índice ou com outro tipo, não", () => {
    assert.deepEqual(file.toZip(), [], "sem anexos, nada no .zip");
    const a = file.adicionar(ACCOUNT, { tipo: "conta", rotulo: "comprovante", dia: "2026-12-10", nome: "pago.pdf", buf: PDF });
    const b = file.adicionar("calendar.casa|filtro", { tipo: "manutencao", rotulo: "garantia", buf: JPG });
    const zip = file.toZip();
    assert.deepEqual(zip.map((f) => f.name).sort(), ["anexos/indice.json", `anexos/${a.hash}/${a.arquivo}`, `anexos/${b.hash}/${b.arquivo}`].sort());
    /** O Importar: o que o servidor faz com os arquivos do .zip. */
    const brings = (fileList, where) => {
      const byName = new Map(fileList.map((f) => [f.name, Buffer.isBuffer(f.data) ? f.data : Buffer.from(f.data)]));
      where.preparar((name) => byName.get(`anexos/${name}`));
      return where.entrar();
    };
    const other = new Files({ dir: path.join(dir, "outro") });
    other.adicionar("calendar.casa|velho", { tipo: "conta", buf: PNG });
    // um arquivo trocado (outro tipo) e um que não está no índice
    const touched = zip.map((e) => (e.name.endsWith(b.arquivo) ? { ...e, data: PDF } : e)).concat([{ name: "anexos/0123456789abcdef/aaaaaaaaaaaa.pdf", data: PDF }]);
    assert.equal(brings(touched, other), 1);
    assert.deepEqual(other.lista("calendar.casa|velho"), [], "o de antes sai: o backup manda");
    const [r] = other.lista(ACCOUNT);
    assert.deepEqual([r.nome, r.rotulo, r.dia], ["pago.pdf", "comprovante", "2026-12-10"]);
    assert.deepEqual(other.lista("calendar.casa|filtro"), [], "o JPG trocado por um PDF não entra");
    assert.equal(brings([{ name: "cronologia.json", data: "{}" }], other), 0, "um backup de antes: nada muda");
    assert.equal(other.lista(ACCOUNT).length, 1);
    assert.equal(brings([{ name: "anexos/indice.json", data: "não é json" }], other), 0);
    assert.equal(brings([{ name: "anexos/indice.json", data: "{}" }], other), 0);
    assert.equal(other.lista(ACCOUNT).length, 1);
  });

  it("1.222.0: voltam todos (o que mudou de item pode ter mais de 6), com o nome e o último dia, que a faxina usa", () => {
    for (let n = 0; n < 6; n++) file.adicionar(ACCOUNT, { tipo: "conta", titulo: "Luz", dia: "2025-01-10", buf: PDF });
    file.adicionar("calendar.casa|outra", { tipo: "conta", buf: PNG });
    file.mover("calendar.casa|outra", ACCOUNT);
    const read = (name) => fs.readFileSync(path.join(dir, "anexos", name));
    const other = new Files({ dir: path.join(dir, "outro") });
    other.preparar(read);
    assert.deepEqual([other.entrar(), other.lista(ACCOUNT).length], [7, 7]);
    const [it] = Object.values(other.ler().itens);
    assert.deepEqual([it.titulo, it.ultimo_dia], ["Luz", "2025-01-10"]);
  });

  it("1.222.0: sem espaço para os do backup, os de agora ficam e a pessoa lê o que fazer; parado no meio da troca, o app acaba ao abrir", () => {
    file.adicionar(ACCOUNT, { tipo: "conta", nome: "luz.pdf", buf: PDF });
    const read = (name) => fs.readFileSync(path.join(dir, "anexos", name));
    const home = path.join(dir, "casa");
    const other = new Files({ dir: home });
    other.adicionar("calendar.casa|agua", { tipo: "conta", nome: "agua.pdf", buf: PDF });
    fs.mkdirSync(`${home}.novos`, { recursive: true });
    const { writeFileSync } = fs;
    fs.writeFileSync = () => { throw Object.assign(new Error("ENOSPC: no space left on device"), { code: "ENOSPC" }); };
    try {
      assert.throws(() => other.preparar(read), { code: "no_space", message: "Não consegui guardar os anexos do backup. Confira se há espaço livre e tente de novo." });
    } finally {
      fs.writeFileSync = writeFileSync;
    }
    assert.deepEqual([other.entrar(), other.lista("calendar.casa|agua").length, fs.existsSync(`${home}.novos`)], [0, 1, false]);
    other.preparar(read);
    fs.rmSync(home, { recursive: true });
    assert.deepEqual(new Files({ dir: home }).lista(ACCOUNT).map((a) => a.nome), ["luz.pdf"]);
  });

  it("1.222.0: a cópia de antes leva os arquivos sem ocupar o dobro, e eles não dependem mais dos de agora", () => {
    const folder = path.join(dir, "copia");
    file.copiarPara(folder);
    assert.equal(fs.existsSync(folder), false, "sem anexos, sem pasta");
    const a = file.adicionar(ACCOUNT, { tipo: "conta", nome: "luz.pdf", buf: PDF });
    const some = file.adicionar(ACCOUNT, { tipo: "conta", nome: "sumiu.pdf", buf: PDF });
    fs.rmSync(path.join(dir, "anexos", some.hash, some.arquivo));
    file.copiarPara(folder);
    file.copiarPara(folder); // outra vez: só o que faltar
    assert.equal(fs.statSync(path.join(folder, a.hash, a.arquivo)).nlink, 2, "o mesmo arquivo do disco");
    file.apagar(a.hash, a.id);
    assert.ok(fs.readFileSync(path.join(folder, a.hash, a.arquivo)).equals(PDF));
    // onde o disco não faz o link, uma cópia
    const { linkSync } = fs;
    fs.linkSync = () => { throw new Error("EPERM"); };
    try {
      const b = file.adicionar(ACCOUNT, { tipo: "conta", nome: "agosto.pdf", buf: PDF });
      file.copiarPara(folder);
      assert.equal(fs.statSync(path.join(folder, b.hash, b.arquivo)).nlink, 1);
    } finally {
      fs.linkSync = linkSync;
    }
  });
});

describe("Mandar ao Gemini Notebook (a pasta de entrada daqui; o CorrerIA manda)", () => {
  it("o estado.json diz se está conectado e o que aconteceu com cada um; deixar escreve o arquivo e o <slug>.json", () => {
    const share = path.join(dir, "share");
    assert.deepEqual(notebookStatus(share), { conectado: false, ultimo: {} });
    fs.mkdirSync(path.join(share, "correria", "notebook"), { recursive: true });
    fs.writeFileSync(path.join(share, "correria", "notebook", "estado.json"), JSON.stringify({ conectado: true, ultimo: { "cronologia/x": { estado: "enviado" } } }));
    assert.deepEqual(notebookStatus(share), { conectado: true, ultimo: { "cronologia/x": { estado: "enviado" } } });
    fs.writeFileSync(path.join(share, "correria", "notebook", "estado.json"), JSON.stringify({ conectado: "sim" }));
    assert.deepEqual(notebookStatus(share), { conectado: false, ultimo: {} });
    const a = file.adicionar(ACCOUNT, { tipo: "conta", nome: "fatura.pdf", buf: PDF });
    const { buf } = file.abrir(a.hash, a.id);
    const slug = leaveOnNotebook(share, { hash: a.hash, a, buf, titulo: "Conta de luz · fatura.pdf", agora: new Date("2026-12-13T21:40:00-03:00") });
    assert.equal(slug, slugOf(a.hash, a.id));
    const inputData = path.join(share, "cronologia", "notebook", "entrada");
    assert.deepEqual(fs.readdirSync(inputData).sort(), [`${slug}.json`, `${slug}.pdf`]);
    assert.ok(fs.readFileSync(path.join(inputData, `${slug}.pdf`)).equals(PDF));
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(inputData, `${slug}.json`), "utf8")), { titulo: "Conta de luz · fatura.pdf", app: "cronologia", pedido_em: "2026-12-14T00:40:00.000Z" });
  });
});

describe("os anexos: os cantos", () => {
  it("sem chave, mover para nada, o índice com lixo, o arquivo que sumiu, o Notebook sem título", () => {
    assert.throws(() => file.adicionar(undefined, { tipo: "conta", buf: PDF }), /Item inválido/);
    const a = file.adicionar(ACCOUNT, { tipo: "conta", buf: PDF });
    assert.equal(file.mover(ACCOUNT, undefined), 0);
    assert.equal(file.mover(ACCOUNT, ACCOUNT), 0);
    // o arquivo sumiu do disco: o .zip vai sem ele
    fs.rmSync(path.join(dir, "anexos", a.hash, a.arquivo));
    assert.deepEqual(file.toZip().map((f) => f.name), ["anexos/indice.json"]);
    // o índice do backup com um item sem a lista, um com o hash de outro e um arquivo sem data
    const b = new Files({ dir: path.join(dir, "b") });
    const h = hashOf(ACCOUNT);
    const index = { versao: 1, itens: { [h]: { chave: ACCOUNT, tipo: "conta", arquivos: [{ id: "aaaaaaaaaaaa", arquivo: "aaaaaaaaaaaa.pdf", nome: "x.pdf", mime: "application/pdf" }] }, ["0".repeat(16)]: { chave: ACCOUNT, tipo: "conta", arquivos: [] }, [hashOf("calendar.casa|y")]: { chave: "calendar.casa|y", tipo: "conta" } } };
    b.preparar((name) => ({ "indice.json": Buffer.from(JSON.stringify(index)), [`${h}/aaaaaaaaaaaa.pdf`]: PDF })[name]);
    assert.equal(b.entrar(), 1);
    assert.match(b.lista(ACCOUNT)[0].em, /^\d{4}-\d{2}-\d{2}T/);
    // o Notebook sem título: o nome do arquivo
    const share = path.join(dir, "share");
    const [x] = b.lista(ACCOUNT);
    const slug = leaveOnNotebook(share, { hash: h, a: x, buf: PDF, agora: new Date("2026-12-13T12:00:00Z") });
    assert.equal(JSON.parse(fs.readFileSync(path.join(share, "cronologia", "notebook", "entrada", `${slug}.json`), "utf8")).titulo, "x.pdf");
  });
});

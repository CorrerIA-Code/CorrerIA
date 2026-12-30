// A foto dentro da folha. A marca no texto (links.js, writing.js), os arquivos (photos.js), o backup e o Importar com elas, o relatório e o PDF, e as
// rotas do servidor. Uma casa inventada (Ana e Beto) e fotos de mentira.
import { after, describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "./_source.mjs";
import path from "node:path";
import { Photos, MAX_PHOTO, jpegSize } from "../rootfs/app/data/photos.js";
import { photosOf, hasLinks, linksToText, photoMark, parseLinks, noPhotos } from "../rootfs/app/helpers/links.js";
import { putPhotos, takePhoto } from "../rootfs/app/helpers/writing.js";
import { Backups, backupZip, parseImport, toMarkdown } from "../rootfs/app/data/data.js";
import { annotations, lineHtml, reportHtml, reportPdf, sheetParts } from "../rootfs/app/reports/report.js";
import { readText } from "../rootfs/app/services/text-files.js";
import { readZip } from "../rootfs/app/shared/zip.js";
import { home } from "./fixtures/home.mjs";
import { bytes, fakeLog, tmpDir } from "./_helpers.mjs";
import { until, close, enable } from "./_server.mjs";

after(close);
const DAY = 86400000;
const [H, V, Q] = ["ab12cd3h", "ab12cd3v", "ab12cd3q"];
const [h, v, q] = [H, V, Q].map(photoMark);

/** Um JPEG de mentira: só o cabeçalho, com o tamanho, e uns bytes. */
function jpeg(w, a, { cores: colors = 3, sof = 0xc0, extra = "" } = {}) {
  const n = (x) => [x >> 8, x & 255];
  return Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0, 0, 4, 1, 2, 0xff, 0xff, sof, 0, 8 + colors * 3, 8, ...n(a), ...n(w), colors]), Buffer.alloc(colors * 3), Buffer.from(extra), Buffer.from([0xff, 0xd9])]);
}
/** A casa inventada com uma folha de fotos. */
function withPhotos(text) {
  const data = home(Date.now());
  Object.assign(data.pages[0], { text: text });
  return data;
}

describe("a marca no texto", () => {
  it("só a marca certa é foto; o texto sem ela perde a linha que só tinha fotos", () => {
    assert.deepEqual(photosOf(`Sol ${h} e ${v}\n${q}`), [H, V, Q]);
    assert.deepEqual(photosOf("[Foto ab12cd3x] [Foto AB12CD3h] [foto ab12cd3h] [Foto da praia]"), []);
    assert.deepEqual(photosOf("[Foto ab12cd3h](https://exemplo.com.br)"), [], "um link com esse nome continua link");
    assert.deepEqual(photosOf(null), []);
    assert.equal(noPhotos(`Bolo ${h}\n${v} ${q}\n\nfim`), "Bolo\n\nfim");
    assert.equal(noPhotos("[Foto da praia] fica"), "[Foto da praia] fica");
  });

  it("na folha, a foto é um pedaço dela, no meio do texto e dos links", () => {
    const t = `Bolo ${h} de www.exemplo.com.br`;
    assert.deepEqual(parseLinks(t).map((p) => [p.type, p.id || p.text || p.label]).slice(0, 3), [["text", "Bolo "], ["foto", H], ["text", " de "]]);
    const photo = parseLinks(t)[1];
    assert.equal(t.slice(photo.start, photo.end), h);
    assert.equal(hasLinks(h), true);
    assert.deepEqual([linksToText(`${h}\nBolo`), linksToText(h), linksToText("")], ["Bolo", "Foto", ""]);
  });

  it("entra embaixo da linha do cursor, no lugar da linha em branco ou ao lado das outras", () => {
    assert.equal(putPhotos("Bolo\nfim", 2, [H]), `Bolo\n${h}\nfim`);
    assert.equal(putPhotos("Bolo\n\nfim", 5, [H, V]), `Bolo\n${h} ${v}\nfim`);
    assert.equal(putPhotos(`Bolo\n${h}\nfim`, 7, [V]), `Bolo\n${h} ${v}\nfim`);
    assert.equal(putPhotos("", 0, [Q]), q);
    assert.equal(putPhotos("Bolo", Infinity, [Q]), `Bolo\n${q}`);
    assert.equal(putPhotos("Bolo", -3, [Q]), `Bolo\n${q}`);
  });

  it("tirar uma foto deixa o resto como estava", () => {
    assert.equal(takePhoto(`Bolo\n${h}\nfim`, H), "Bolo\nfim");
    assert.equal(takePhoto(`${h} ${v}`, H), v);
    assert.equal(takePhoto(`${h} ${v}`, V), h);
    assert.equal(takePhoto(`Bolo ${h}`, H), "Bolo");
    assert.equal(takePhoto("Bolo", H), "Bolo");
  });
});

describe("os arquivos", () => {
  it("o tamanho e as cores vêm do cabeçalho; o que não é uma foto fica de fora", () => {
    assert.deepEqual(jpegSize(jpeg(1600, 1200)), { w: 1600, h: 1200, cores: 3 });
    assert.deepEqual(jpegSize(jpeg(8, 9, { cores: 1, sof: 0xc2 })), { w: 8, h: 9, cores: 1 });
    for (const d of [null, "texto", Buffer.alloc(40), jpeg(0, 9), jpeg(9, 9, { cores: 4 }), jpeg(9, 9, { sof: 0xd9 }), jpeg(9, 9).subarray(0, 12)]) assert.equal(jpegSize(d), null);
  });

  it("cada foto guardada ganha um id com a forma dela; ler, para o PDF e a que não existe", () => {
    const f = new Photos(path.join(tmpDir(), "fotos"), fakeLog());
    const [a, b, c] = [f.guardar(jpeg(1600, 1200)), f.guardar(jpeg(900, 1600)), f.guardar(jpeg(1000, 1000))];
    assert.deepEqual([a, b, c].map((x) => x.at(-1)), ["h", "v", "q"]);
    for (const x of [a, b, c]) assert.deepEqual(photosOf(photoMark(x)), [x]);
    assert.deepEqual(f.ler(a), jpeg(1600, 1200));
    assert.deepEqual(f.toPdf(c), { w: 1000, h: 1000, cores: 3, data: jpeg(1000, 1000) });
    assert.deepEqual([f.ler("../../etc"), f.ler(H), f.toPdf(H)], [null, null, null]);
    assert.throws(() => f.guardar(Buffer.from("isto é um PNG, não")), (e) => e.code === "invalid_format" && /^O MemorIA não abre esse arquivo como foto\. /.test(e.message));
    assert.deepEqual(fs.readdirSync(f.dir).sort(), [a, b, c].map((x) => `${x}.jpg`).sort(), "nada pela metade");
  });

  it("sem lugar para gravar, nada pela metade fica na pasta", () => {
    const f = new Photos(path.join(tmpDir(), "fotos"), fakeLog());
    fs.mkdirSync(f.dir);
    f.caminho = (id) => (fs.mkdirSync(path.join(f.dir, `${id}.jpg`, "x"), { recursive: true }), path.join(f.dir, `${id}.jpg`));
    assert.throws(() => f._writes(H, jpeg(9, 9)));
    assert.deepEqual(fs.readdirSync(f.dir), [`${H}.jpg`]);
  });

  it("a que nenhum texto usa sai um dia depois; as usadas e as de agora ficam", () => {
    const log = fakeLog();
    let advances = 0;
    const f = new Photos(path.join(tmpDir(), "fotos"), log, { agora: () => Date.now() + advances });
    f.limpa(() => assert.fail("sem fotos, nem lê os textos"));
    const [a, b] = [f.guardar(jpeg(16, 9)), f.guardar(jpeg(9, 16))];
    fs.writeFileSync(path.join(f.dir, `${H}.jpg.tmp`), "meia foto");
    f.limpa(() => []);
    assert.equal(fs.readdirSync(f.dir).length, 3, "ainda é o dia delas");
    advances = 2 * DAY;
    f.limpa(() => [`Desenho\n${photoMark(a)}`]);
    assert.deepEqual(fs.readdirSync(f.dir), [`${a}.jpg`]);
    assert.equal(f.ler(b), null);
    f.limpa(() => {
      throw new Error("um arquivo de versão sumiu");
    });
    assert.deepEqual(log.of("warn"), ["Fotos: um arquivo de versão sumiu"]);
    assert.ok(f.ler(a), "na dúvida, nada sai");
  });
});

describe("o backup e o Importar", () => {
  it("o .zip leva as fotos das folhas, uma vez cada, e elas voltam na casa nova", async () => {
    const f = new Photos(path.join(tmpDir(), "fotos"), fakeLog());
    const [a, release] = [f.guardar(jpeg(1600, 1200)), f.guardar(jpeg(10, 10))];
    const data = withPhotos(`Desenho\n${photoMark(a)} ${h}`);
    data.pages[1].text = `De novo ${photoMark(a)}`;
    const dir = path.join(tmpDir(), "memoria");
    const b = new Backups({ dir });
    b.list();
    fs.writeFileSync(path.join(dir, ".backup-0a1b2c3d.parte"), "cortado no meio");
    b.limpar();
    const { name } = await b.create(data, "1.132.0", f.doZip(data));
    assert.deepEqual(fs.readdirSync(dir), [name]);
    const names = readZip(fs.readFileSync(path.join(dir, name))).map((e) => e.name);
    assert.deepEqual(names.filter((n) => n.startsWith("fotos/")), [`fotos/${a}.jpg`], "a que não está em folha nenhuma e a que sumiu ficam de fora");
    const raw = b.read(name);
    assert.deepEqual(raw.fotos_do_zip.map((x) => x.id), [a]);
    assert.equal(JSON.stringify(raw).includes("fotos_do_zip"), false, "não entra no que se grava");
    const newOne = new Photos(path.join(tmpDir(), "fotos"), fakeLog());
    newOne.bring(raw.fotos_do_zip);
    assert.deepEqual(newOne.ler(a), jpeg(1600, 1200));
    newOne.bring([{ id: a, ler: () => assert.fail("a que já está lá não se lê") }, { id: Q, ler: () => Buffer.from("não é foto") }]);
    newOne.bring(undefined);
    assert.deepEqual(fs.readdirSync(newOne.dir), [`${a}.jpg`]);
    assert.ok(f.ler(release));
  });

  it("no arquivo de texto de cada bloco, a foto aponta para a pasta das fotos; trazido de volta, vira a marca", () => {
    const data = withPhotos(`Desenho\n${h} ${v}`);
    const block = data.blocks.find((b) => b.id === data.pages[0].block);
    const md = toMarkdown(data, block, data.periods || {});
    assert.ok(md.includes(`![Foto](../fotos/${H}.jpg) ![Foto](../fotos/${V}.jpg)`), md);
    assert.match(JSON.stringify(readText("Escola.md", `# Desenho\n\n![Foto](../fotos/${H}.jpg)\n`)), new RegExp(`\\[Foto ${H}\\]`));
  });

  it("um .zip sem fotos continua como sempre", async () => {
    const raw = parseImport(await bytes(backupZip(home(), "1.0.0")), "casa.zip");
    assert.deepEqual(raw.fotos_do_zip || [], []);
  });
});

describe("o relatório", () => {
  it("o título é a primeira linha com texto; as fotos de antes dele descem; só fotos, «Foto»", () => {
    assert.deepEqual(sheetParts(`${h}\n\nReceita ${v}\nfarinha`), { title: "Receita", body: [h, v, "farinha"] });
    assert.deepEqual(sheetParts(`${h}\n${v}`), { title: "Foto", body: [h, v] });
    assert.deepEqual(sheetParts("\n"), { title: "", body: [] });
  });

  it("na página, a foto no lugar dela; no PDF, os bytes dela uma vez só, e a que falta não aparece", () => {
    assert.equal(lineHtml(`Bolo ${v}`), `Bolo <img class="ft ft-v" src="foto/${V}" alt="Foto" loading="lazy">`);
    const manyList = Array.from({ length: 14 }, () => `${h} ${v} ${q} ${h}`).join("\n");
    const rep = annotations(withPhotos(`Desenhos\n${manyList}\nfim`), {});
    assert.ok(reportHtml(rep, {}).includes(`src="foto/${H}"`));
    const photos = { [H]: { w: 1600, h: 1200, cores: 3, data: jpeg(1600, 1200, { extra: "o desenho" }) }, [V]: { w: 900, h: 1600, cores: 1, data: jpeg(900, 1600, { cores: 1 }) } };
    const pdf = (photo) => reportPdf(rep, { foto: photo }).toString("latin1");
    const with_ = pdf((id) => photos[id] || null);
    assert.equal(with_.split("o desenho").length, 2, "uma vez no arquivo");
    assert.ok(with_.includes("/Filter /DCTDecode") && with_.includes("/ColorSpace /DeviceRGB") && with_.includes("/ColorSpace /DeviceGray"));
    const sheets = (x) => x.split("/Type /Page ").length;
    assert.ok(sheets(with_) > sheets(reportPdf(rep, {}).toString("latin1")), "as que não cabem passam para outra folha do PDF");
    assert.equal(reportPdf(rep, {}).includes("DCTDecode"), false);
  });
});

describe("no servidor", () => {
  const who = (id) => ({ "x-remote-user-id": id });
  const send = (s, body, user = "u-ana") => fetch(`${s.url}/api/foto`, { method: "POST", headers: who(user), body: body });

  it("guarda, mostra, vai no Exportar e volta no Importar de outra casa", async () => {
    const s = await enable(home(Date.now()));
    const ana = await s.tela("u-ana");
    const r = await send(s, jpeg(1600, 1200));
    assert.equal(r.status, 200);
    const { id } = await r.json();
    const photo = await fetch(`${s.url}/foto/${id}`, { headers: who("u-beto") });
    assert.deepEqual([photo.status, photo.headers.get("content-type"), photo.headers.get("x-content-type-options"), /immutable/.test(photo.headers.get("cache-control"))], [200, "image/jpeg", "nosniff", true]);
    assert.deepEqual(Buffer.from(await photo.arrayBuffer()), jpeg(1600, 1200));
    const head = await fetch(`${s.url}/foto/${id}`, { method: "HEAD", headers: who("u-ana") });
    assert.deepEqual([head.status, Number(head.headers.get("content-length"))], [200, jpeg(1600, 1200).length]);
    assert.equal((await fetch(`${s.url}/foto/${H}`, { headers: who("u-ana") })).status, 404);
    const bad = await send(s, "isto não é uma foto");
    assert.deepEqual([bad.status, (await bad.json()).code], [400, "invalid_format"]);
    const big = await send(s, Buffer.alloc(MAX_PHOTO + 10)).catch(() => null);
    assert.ok(!big || big.status === 413);
    // o Exportar .zip e o Importar dele noutra casa
    const page = (await ana("bootstrap")).data?.pages?.[0] || home(Date.now()).pages[0];
    await ana("page/save", { page: { id: page.id, text: `Desenho\n${photoMark(id)}` } });
    const zip = Buffer.from(await (await fetch(`${s.url}/api/export/zip`, { headers: who("u-ana") })).arrayBuffer());
    assert.ok(readZip(zip).some((e) => e.name === `fotos/${id}.jpg`));
    const pdf = await fetch(`${s.url}/relatorio.pdf`, { headers: who("u-ana") });
    assert.ok(Buffer.from(await pdf.arrayBuffer()).includes("DCTDecode"));
    const another = await enable(home(Date.now()));
    await another.tela("u-ana");
    const back = await fetch(`${another.url}/api/import`, { method: "POST", headers: { ...who("u-ana"), "x-file-name": "casa.zip" }, body: zip });
    assert.equal(back.status, 200, JSON.stringify(await back.clone().json()));
    assert.equal((await fetch(`${another.url}/foto/${id}`, { headers: who("u-ana") })).status, 200);
    assert.deepEqual(fs.readdirSync(another.dir).filter((n) => n.startsWith("importar-")), [], "nada do arquivo mandado fica");
    // o backup criado e restaurado
    const { name } = await ana("backups/create");
    fs.rmSync(path.join(s.dir, "fotos", `${id}.jpg`));
    await ana("backups/restore", { name });
    assert.equal((await fetch(`${s.url}/foto/${id}`, { headers: who("u-ana") })).status, 200);
  });

  it("o arquivo maior que o máximo para importar diz o que fazer; o que ficou cortado no meio sai ao abrir, e a foto sem folha também", async () => {
    const dir = tmpDir();
    const f = new Photos(path.join(dir, "fotos"), fakeLog());
    const [used, stale, wasDeleted] = [f.guardar(jpeg(16, 9)), f.guardar(jpeg(16, 9)), f.guardar(jpeg(16, 9))];
    for (const x of [used, stale, wasDeleted]) fs.utimesSync(f.caminho(x), new Date(Date.now() - 3 * DAY), new Date(Date.now() - 3 * DAY));
    fs.mkdirSync(path.join(dir, "versoes"), { recursive: true });
    fs.writeFileSync(path.join(dir, "importar-0123456789ab.tmp"), "metade");
    fs.writeFileSync(path.join(dir, "memoria.json"), JSON.stringify(withPhotos(`Desenho ${photoMark(used)}`)));
    const s = await enable(null, { dir, env: { MEMORIA_MAX_IMPORT: String(2 * 1048576) } });
    await until(() => !fs.existsSync(f.caminho(stale)));
    assert.deepEqual([fs.existsSync(f.caminho(used)), fs.existsSync(path.join(dir, "importar-0123456789ab.tmp"))], [true, false]);
    await s.tela("u-ana");
    const r = await fetch(`${s.url}/api/import`, { method: "POST", headers: { ...who("u-ana"), "x-file-name": "casa.zip" }, body: Buffer.alloc(3 * 1048576) });
    assert.deepEqual([r.status, (await r.json()).error], [413, "O arquivo passa de 2 MB, o máximo para importar. Copie o .zip para a pasta share/memoria do Home Assistant e use Ver backups."]);
  });
});

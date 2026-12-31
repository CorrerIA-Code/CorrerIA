// A câmera dentro do app e as fotos que vão para a IA (shared/lit/camera.js), com o que cada app põe a mais (components/camera.js): o que aparece
// quando ela abre, não abre ou é recusada, o Fotografar, o Pronto e o Escolher foto, e para onde as fotos vão. O mesmo teste nos três apps.
import { describe, it, before, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, labels } from "./_lit.mjs";
import { with_, historyLog, device } from "./_screen.mjs";
import { APP_NAME } from "./_source.mjs";

const { APP } = await import("../frontend/src/core/app.js");
const { CameraMixin } = await import("../frontend/src/components/camera.js");

const waits = () => new Promise((ok) => setImmediate(ok));
const looseItems = []; // os endereços das fotos que a tela devolveu ao navegador
let drawn = []; // o tamanho de cada foto desenhada

before(() => {
  document.createElement = () => {
    const c = { width: 0, height: 0, getContext: () => ({ drawImage: () => drawn.push([c.width, c.height]), fillRect() {} }), toBlob: (ok) => ok(new Blob(["foto"], { type: "image/jpeg" })) };
    return c;
  };
  globalThis.createImageBitmap = async (b) => {
    if (b.ruim) throw new Error("não é uma foto");
    return { width: 1000, height: 500, close() {} };
  };
  globalThis.FileReader = class {
    async readAsDataURL(b) {
      if (b.sumiu) return this.onerror();
      this.result = `data:${b.type};base64,${Buffer.from(await b.arrayBuffer()).toString("base64")}`;
      this.onload();
    }
  };
  let n = 0;
  URL.createObjectURL = () => `blob:${++n}`;
  URL.revokeObjectURL = (u) => looseItems.push(u);
});
beforeEach(() => {
  drawn = [];
  looseItems.length = 0;
  globalThis.isSecureContext = true;
  historyLog();
});

/** A câmera do celular: a lanterna, quando tem, obedece ou não. */
function camera({ lanterna: flashlight = false, teimosa: stubborn = false } = {}) {
  const trackPath = {
    parada: false,
    luz: false,
    stop: () => (trackPath.parada = true),
    getCapabilities: () => (flashlight ? { torch: true } : {}),
    applyConstraints: async (c) => {
      if (stubborn) throw new Error("não acende");
      trackPath.luz = c.advanced[0].torch;
    },
  };
  const requests = [];
  return { trilha: trackPath, pedidos: requests, getUserMedia: async (o) => (requests.push(o), { getTracks: () => [trackPath], getVideoTracks: () => [trackPath] }) };
}

/** A tela do app, com o que é de outros arquivos anotado em foi. */
class Phone extends with_(CameraMixin) {
  constructor() {
    super();
    this.foi = [];
    this._form = null;
    this.campos[".cam video"] = this.video = { videoWidth: 3000, videoHeight: 2000, srcObject: null, play: async () => {} };
    const notesDown = (name) => (...args) => void this.foi.push([name, ...args]);
    for (const n of ["_chatAddShots", "_chatAttach", "_runExtract", "_stepEnter", "_leftoverGoes", "_addTaskShots", "_taskPhotoInput", "_putPhotosOnSheet", "_chooseSheetPhoto"]) this[n] = notesDown(n);
    this._popEntry = (brand) => (this.foi.push(["_popEntry", brand]), Promise.resolve());
    // abrir a janela da IA: do zero (o Adicionar) ou no lugar da de um item novo
    const opens = (name) => async (...args) => {
      this.foi.push([name, ...args]);
      this._openSheet(APP.janelaIa, { step: "pick", images: [] });
    };
    Object.assign(this, { _openImport: opens("abriu"), _openNew: opens("abriu"), _importFromHere: opens("daqui") });
  }
  _brings() {
    return !!this.itemNovo;
  }
  get tela() {
    return text(this._renderCamera());
  }
  /** O que o app anotou com esse nome. */
  de(name) {
    return this.foi.filter(([n]) => n === name).map(([, ...args]) => args);
  }
}
/** Com a câmera aberta. */
async function opened(md = camera(), opts) {
  device({ mediaDevices: md });
  const c = new Phone();
  await c._openCamera(opts);
  return c;
}
/** Na janela em que a IA lê. */
const inAi = (c, form = {}) => (c._openSheet(APP.janelaIa, { step: "pick", images: [], ...form }), c);
const file = (name, type, extra = {}) => Object.assign(new Blob([name], { type }), { name: name }, extra);
const chooses = (c, ...files) => {
  const target = { files, value: "C:\\fakepath\\foto.jpg" };
  return c._onFiles({ target }).then(() => target);
};

describe("abrir a câmera", () => {
  it("pede a de trás; enquanto abre, diz; aberta, mostra o que enquadrar, e o Fotografar vale", async () => {
    const md = camera();
    device({ mediaDevices: md });
    const c = new Phone();
    assert.equal(c._renderCamera().strings, undefined, "fechada, não há nada na tela");
    const goes = c._openCamera();
    assert.match(c.tela, /^Digitalizar com IA Abrindo a câmera…/);
    assert.match(render(c._renderCamera()).html, /aria-label="Fotografar" disabled/);
    await goes;
    assert.deepEqual(md.pedidos[0].video.facingMode, { ideal: "environment" });
    assert.equal(md.pedidos[0].audio, false);
    assert.match(c.tela, { resolvia: /Enquadre a lista e toque no botão/, cronologia: /Enquadre o convite ou o cartão e toque no botão/, memoria: /Enquadre a anotação e toque no botão/ }[APP_NAME]);
    assert.doesNotMatch(render(c._renderCamera()).html, /aria-label="Fotografar" disabled/);
    assert.ok(c.video.srcObject, "a imagem da câmera vai para a tela");
    assert.equal(history.state.rvCam, true, "o Voltar do celular fecha a câmera");
    assert.ok(!labels(c._renderCamera()).includes("Lanterna"), "sem lanterna no aparelho, sem o botão");
  });

  it("a Lanterna acende e apaga; a que não obedece sai da tela", async () => {
    const md = camera({ lanterna: true });
    const c = await opened(md);
    await click(c._renderCamera(), "Lanterna");
    assert.equal(md.trilha.luz, true);
    assert.match(render(c._renderCamera()).html, /class="cam-btn on" aria-label="Lanterna"/);
    await click(c._renderCamera(), "Lanterna");
    assert.equal(md.trilha.luz, false);
    const another = await opened(camera({ lanterna: true, teimosa: true }));
    await click(another._renderCamera(), "Lanterna");
    assert.ok(!labels(another._renderCamera()).includes("Lanterna"));
    another._stream = null;
    await another._toggleTorch(); // a câmera já saiu: nada a acender
    assert.equal(another._cam.torch, false);
  });

  it("recusada, diz onde liberar; quebrada, que não abriu; e o Escolher foto fica no lugar", async () => {
    const deny = (name) => ({ getUserMedia: async () => Promise.reject(Object.assign(new Error("x"), { name })) });
    for (const name of ["NotAllowedError", "SecurityError"]) assert.match((await opened(deny(name))).tela, /Sem permissão para usar a câmera\..+ou escolha uma foto\./);
    const c = await opened(deny("NotReadableError"));
    assert.match(c.tela, /Não consegui abrir a câmera\. Você pode escolher uma foto da galeria\. Escolher foto/);
    assert.match(render(c._renderCamera()).html, /aria-label="Fotografar" disabled/);
  });

  it("fechada enquanto abria: a câmera é solta e nada volta à tela", async () => {
    const md = camera();
    device({ mediaDevices: md });
    const c = new Phone();
    const goes = c._openCamera();
    click(c._renderCamera(), "Fechar");
    await goes;
    assert.equal(md.trilha.parada, true);
    assert.equal(c._cam, null);
    device({ mediaDevices: { getUserMedia: async () => Promise.reject(new Error("tarde")) } });
    const error = c._openCamera();
    c._closeCamera(true);
    await error;
    assert.equal(c._cam, null, "o erro que chega depois não abre a câmera de novo");
  });

  it("fechada enquanto abria e aberta de novo: a primeira é solta, e ao fechar nenhuma fica ligada", async () => {
    const [first, second] = [camera(), camera()];
    const c = new Phone();
    device({ mediaDevices: first });
    const slow = c._openCamera();
    c._closeCamera(true);
    device({ mediaDevices: second });
    await Promise.all([slow, c._openCamera()]);
    assert.deepEqual([first.trilha.parada, second.trilha.parada, c._cam.status], [true, false, "live"]);
    c._closeCamera(true);
    assert.deepEqual([first.trilha.parada, second.trilha.parada], [true, true]);
  });

  it("o navegador sem câmera: o porquê e o Escolher foto (no MemorIA, direto a escolha)", async () => {
    device();
    const c = new Phone();
    const chose = [];
    c.campos[`#${APP.prefixo}-scan`] = { value: "x", click: () => chose.push("scan") };
    globalThis.isSecureContext = false;
    await c._openCamera();
    if (APP_NAME === "memoria") {
      assert.deepEqual([c._cam, chose], [undefined, ["scan"]]);
      await c._openCamera({ chat: true });
      assert.deepEqual(c.de("_chatAttach"), [["fotos"]], "da Conversa, a escolha dela");
      return;
    }
    assert.match(c.tela, /A câmera não abre aqui\. Escolha uma foto\./);
    globalThis.isSecureContext = true;
    await c._openCamera();
    assert.match(c.tela, new RegExp(`Este navegador não deixa o ${APP.nome} usar a câmera`));
    assert.equal(c._camOk(), false);
  });
});

describe("fotografar", () => {
  it("cada foto entra na conta, no tamanho que a IA lê, quantas forem", async () => {
    const c = await opened();
    assert.match(render(c._renderCamera()).html, /class="cam-done" disabled/, "sem foto, sem Pronto");
    await click(c._renderCamera(), "Fotografar");
    assert.deepEqual(drawn[0], [1800, 1200], "3000 × 2000 vira 1800 no lado maior");
    assert.match(c.tela, /1 (página|foto)\. Fotografe outra ou toque em Pronto\..*Pronto \(1\)$/);
    assert.deepEqual(c.haptics, ["light"]);
    for (let i = 0; i < 11; i++) await c._shoot();
    assert.equal(c._cam.shots.length, 12);
    assert.match(c.tela, /12 (páginas|fotos)\..*\+9 Pronto \(12\)$/, "as três últimas à vista e quantas mais");
    assert.doesNotMatch(render(c._renderCamera()).html, /aria-label="Fotografar" disabled/);
  });

  it("sem a imagem ainda, ou com a câmera fechada no meio, nada entra", async () => {
    const c = await opened();
    c.video.videoWidth = 0;
    await c._shoot();
    assert.equal(c._cam.shots.length, 0);
    c.video.videoWidth = 900;
    const goes = c._shoot();
    c._closeCamera();
    await goes;
    assert.equal(c._cam, null);
    assert.deepEqual(c.haptics, []);
  });

  it("Fechar solta a câmera e as fotos, e tira a entrada do Voltar", async () => {
    const md = camera();
    const c = await opened(md);
    await c._shoot();
    const { url } = c._cam.shots[0];
    click(c._renderCamera(), "Fechar");
    assert.equal(md.trilha.parada, true);
    assert.deepEqual(looseItems, [url]);
    assert.deepEqual(c.de("_popEntry"), [["rvCam"]]);
    c._closeCamera();
    assert.equal(c.de("_popEntry").length, 1, "fechada de novo, nada");
  });
});

describe("Pronto: para onde as fotos vão", () => {
  const isReady = async (c) => (await click(c._renderCamera(), /^Pronto/), await waits());

  it("da janela da IA, a entrada da câmera vira a do passo, e a leitura começa", async () => {
    const c = inAi(await opened());
    await c._shoot();
    await isReady(c);
    assert.deepEqual(c.de("_stepEnter")[0], [true]);
    assert.deepEqual(c.de("_popEntry"), [], "sem voltar e pôr outra");
    assert.equal(c._form.loadingText, "Lendo a foto com IA…");
    const [{ images, appending }] = c.de("_runExtract")[0];
    assert.deepEqual([images.length, images[0].mime, appending], [1, "image/jpeg", false]);
    assert.deepEqual(looseItems, [], "as fotos usadas ficam na tela");
  });

  it("de qualquer tela, abre a janela da IA antes", async () => {
    const c = await opened();
    await c._shoot();
    await c._shoot();
    await isReady(c);
    assert.equal(c.de("abriu").length, 1);
    assert.equal(c._form.loadingText, "Lendo 2 fotos com IA…");
    assert.equal(c.de("_runExtract").length, 1);
  });

  it("na revisão, o Digitalizar mais junta com o que já foi lido", async () => {
    device({ mediaDevices: camera() });
    const c = inAi(new Phone(), { step: "review", images: [{ url: "blob:antes" }] });
    await c._openCamera();
    await c._shoot();
    await isReady(c);
    assert.equal(c._form.images.length, 2);
    assert.equal(c._form.prevStep, "review");
    assert.equal(c.de("_runExtract")[0][0].appending, true);
    assert.equal(c.de("_runExtract")[0][0].images.length, 1, "só a nova vai para a IA");
  });

  it("da Conversa, «Tirar foto»: elas vão com a mensagem", async () => {
    const c = await opened(camera(), { chat: true });
    assert.match(c.tela, /^Tirar foto/);
    await c._shoot();
    await isReady(c);
    assert.equal(c.de("_chatAddShots")[0][0].length, 1);
    assert.deepEqual(c.de("_runExtract"), []);
  });

  it("de um item novo (ResolvIA e CronologIA), a janela dele vira a da IA, sem voltar", { skip: APP_NAME === "memoria" }, async () => {
    device({ mediaDevices: camera() });
    const c = new Phone();
    c.itemNovo = true;
    c._openSheet("item", { mode: "add" });
    await c._openCamera();
    await c._shoot();
    await isReady(c);
    assert.deepEqual(c.de("daqui"), [[true]]);
    assert.deepEqual(c.de("_popEntry"), []);
    assert.equal(c.de("_runExtract").length, 1);
  });

  it("as que não são para a IA: as da tarefa (ResolvIA) e as da folha (MemorIA)", { skip: APP_NAME === "cronologia" }, async () => {
    const opts = { resolvia: { fotos: true }, memoria: { folha: "p1" } }[APP_NAME];
    const uses = { resolvia: "_addTaskShots", memoria: "_putPhotosOnSheet" }[APP_NAME];
    const c = await opened(camera(), opts);
    assert.match(c.tela, /^Tirar foto Enquadre e toque no botão/);
    await c._shoot();
    assert.match(c.tela, /1 foto\. Fotografe outra/);
    await isReady(c);
    assert.equal(c.de(uses)[0][0].length, 1);
    if (APP_NAME === "memoria") assert.equal(c.de(uses)[0][1], "p1", "na folha de onde a câmera abriu");
    assert.deepEqual(c.de("_runExtract"), []);
    // e o Escolher foto, com a câmera recusada, abre a escolha delas
    const deny = { getUserMedia: async () => Promise.reject(new Error("x")) };
    const d = await opened(deny, opts);
    click(d._renderCamera(), "Escolher foto");
    assert.equal(d.de({ resolvia: "_taskPhotoInput", memoria: "_chooseSheetPhoto" }[APP_NAME]).length, 1);
    assert.equal(d._cam, null);
    if (APP_NAME !== "memoria") return;
    device();
    await d._openCamera(opts);
    assert.equal(d.de("_chooseSheetPhoto").length, 2, "sem câmera no navegador, direto a escolha");
  });

  it("fechada ou sem foto, o Pronto não faz nada", async () => {
    const c = await opened();
    await c._useShots();
    assert.ok(c._cam, "continua aberta");
    c._closeCamera();
    await c._useShots();
    assert.deepEqual(c.de("_runExtract"), []);
  });
});

describe("Escolher foto, quando a câmera não abriu", () => {
  const refused = async (c, opts) => {
    device({ mediaDevices: { getUserMedia: async () => Promise.reject(new Error("x")) } });
    c.abertas = [];
    c.campos[`#${APP.prefixo}-scan`] = { value: "velha", click: () => c.abertas.push(c.campos[`#${APP.prefixo}-scan`].value) };
    await c._openCamera(opts);
    click(c._renderCamera(), "Escolher foto");
    return c;
  };

  it("da janela da IA, a entrada da câmera fica para a escolha", async () => {
    const c = await refused(inAi(new Phone()));
    assert.deepEqual(c.abertas, [""], "a escolha abre vazia: a mesma foto de novo também conta");
    assert.equal(history.state.rvCam, false);
    assert.equal(c._leftover, true);
    assert.deepEqual(c.de("_popEntry"), []);
  });

  it("da Conversa, abre a escolha dela; na revisão, volta para a revisão", async () => {
    const c = await refused(new Phone(), { chat: true });
    assert.deepEqual(c.de("_chatAttach"), [["fotos"]]);
    assert.deepEqual(c.abertas, []);
    const r = await refused(inAi(new Phone(), { step: "review" }));
    assert.equal(r._form.step, "review");
    assert.deepEqual(r.abertas, [""]);
    assert.deepEqual(r.de("_popEntry"), [["rvCam"]]);
  });

  it("o campo que não está na tela não derruba nada", () => {
    const c = new Phone();
    c._pickFiles("photos");
    c.campos[`#${APP.prefixo}-photos`] = { value: "x", click: () => c.foi.push(["photos"]) };
    c._pickFiles("photos");
    assert.deepEqual(c.foi, [["photos"]]);
  });
});

describe("as fotos escolhidas", () => {
  it("as fotos são preparadas e vão para a IA; o que não é foto nem PDF fica de fora", async () => {
    const c = inAi(new Phone());
    const field = await chooses(c, file("a.jpg", "image/jpeg"), file("lista.docx", "application/msword"), file("b.png", "image/png"));
    assert.equal(field.value, "", "a mesma foto pode ser escolhida de novo");
    assert.deepEqual(c.de("_runExtract")[0][0].images.map((i) => i.mime), ["image/jpeg", "image/jpeg"]);
    assert.equal(c._form.loadingText, "Lendo 2 fotos com IA…");
    assert.equal(c.de("_stepEnter").length, 1, "o Voltar volta para as opções");
  });

  it("todas as escolhidas; a que o navegador não abre vai como veio", async () => {
    const c = inAi(new Phone());
    await chooses(c, file("a.heic", "image/heic", { ruim: true }), ...Array.from({ length: 7 }, (_, i) => file(`${i}.jpg`, "image/jpeg")));
    const { images } = c.de("_runExtract")[0][0];
    assert.equal(images.length, 8);
    assert.deepEqual([images[0].mime, Buffer.from(images[0].data, "base64").toString()], ["image/heic", "a.heic"]);
  });

  it("um PDF vai sozinho, inteiro", async () => {
    const c = inAi(new Phone());
    await chooses(c, file("a.jpg", "image/jpeg"), file("Convite.PDF", ""));
    assert.equal(c._form.loadingText, "Lendo o PDF com IA…");
    assert.deepEqual(c.de("_runExtract")[0][0].images.map((i) => [i.pdf, i.nome, i.mime]), [[true, "Convite.PDF", "application/pdf"]]);
    assert.deepEqual(c.toasts, ["Lendo só Convite.PDF: um PDF de cada vez."], "e a tela diz que os outros ficaram de fora");
    const d = inAi(new Phone());
    await chooses(d, file("Convite.pdf", "application/pdf"));
    assert.deepEqual(d.toasts, []);
  });

  it("o PDF grande demais: a janela diz o limite, em vez de ficar preparando", async () => {
    const big = file("livro.pdf", "application/pdf");
    Object.defineProperty(big, "size", { value: 16 * 1024 * 1024 });
    const c = inAi(new Phone());
    await chooses(c, big);
    assert.deepEqual([c._form.step, c._form.error], ["pick", "Arquivo grande demais (até 15 MB)."]);
    const r = inAi(new Phone(), { step: "review", images: [{ url: "" }] });
    await chooses(r, big);
    assert.deepEqual([r._form.step, r._form.note, r._form.images.length], ["review", "Arquivo grande demais (até 15 MB).", 1]);
    assert.deepEqual([...c.de("_runExtract"), ...r.de("_runExtract")], []);
  });

  it("a foto que o aparelho não entrega (só na nuvem): a janela diz, em vez de ficar preparando; as outras são lidas", async () => {
    const lost = (name, type) => file(name, type, { ruim: true, sumiu: true });
    const c = inAi(new Phone());
    await chooses(c, lost("a.jpg", "image/jpeg"));
    assert.deepEqual([c._form.step, c._form.error, c.de("_runExtract")], ["pick", "Não consegui abrir 1 foto. Se está só na nuvem, baixe no aparelho antes.", []]);
    const r = inAi(new Phone(), { step: "review", images: [] });
    await chooses(r, lost("conta.pdf", "application/pdf"));
    assert.deepEqual([r._form.step, r._form.note], ["review", "Não consegui abrir esse arquivo. Se está só na nuvem, baixe no aparelho antes."]);
    const d = inAi(new Phone());
    await chooses(d, lost("a.jpg", "image/jpeg"), file("b.jpg", "image/jpeg"));
    assert.equal(d.de("_runExtract")[0][0].images.length, 1);
    assert.deepEqual(d.toasts, ["Não consegui abrir 1 foto. Se está só na nuvem, baixe no aparelho antes."]);
  });

  it("de fora da janela da IA, ela abre antes; desistindo da escolha, a sobra da câmera sai", async () => {
    const c = new Phone();
    await chooses(c, file("a.jpg", "image/jpeg"));
    assert.equal(c.de("daqui").length + c.de("abriu").length, 1);
    assert.equal(c.de("_runExtract").length, 1);
    const d = inAi(new Phone());
    await chooses(d);
    assert.equal(d.de("_leftoverGoes").length, 1);
    assert.equal(d._form.step, "pick");
  });

  it("a janela fechada enquanto as fotos eram preparadas: nada vai para a IA", async () => {
    const c = inAi(new Phone());
    const goes = chooses(c, file("a.jpg", "image/jpeg"));
    c._sheet = null;
    await goes;
    assert.deepEqual(c.de("_runExtract"), []);
  });

  it("ler outras fotos solta as de antes", async () => {
    const c = inAi(new Phone(), { images: [{ url: "blob:x" }, { url: "" }], foto: { url: "blob:capa" } });
    await chooses(c, file("a.jpg", "image/jpeg"));
    assert.deepEqual(looseItems, ["blob:x", "blob:capa"]);
  });
});

describe("Colar o que foi copiado", { skip: APP_NAME === "memoria" && "o MemorIA tem o dele (screens/add.js)" }, () => {
  const withBackup = (readText) => {
    device(readText ? { clipboard: { readText } } : {});
    const c = inAi(new Phone(), { step: "text", error: "x" });
    c._focusSheetText = () => c.foi.push(["foco"]);
    return c;
  };

  it("o texto entra no campo", async () => {
    const c = withBackup(async () => "Dentista quinta às 15h");
    assert.equal(c._clipOk(), true);
    await c._pasteClipboard();
    assert.deepEqual([c._form.text, c._form.error], ["Dentista quinta às 15h", null]);
  });

  it("nada copiado: diz; o aparelho que não deixa: diz como colar, e o Colar some", async () => {
    const empty = withBackup(async () => "");
    await empty._pasteClipboard();
    assert.deepEqual([empty.toasts, empty.foi], [["Não há nada copiado."], [["foco"]]]);
    const deny = withBackup(async () => Promise.reject(new Error("não")));
    await deny._pasteClipboard();
    assert.match(deny.toasts[0], new RegExp(`^Este aparelho não deixa o ${APP.nome} ler o que foi copiado\\. Toque e segure no campo`));
    assert.equal(deny._clipOk(), false);
    assert.equal(withBackup(null)._clipOk(), false, "sem a área de transferência, nem aparece");
  });
});

it("o app do Home Assistant no Android é reconhecido: ele só aceita uma foto por vez", () => {
  const c = new Phone();
  device({ userAgent: "Home Assistant/2026.10 (Android 15; Pixel)" });
  assert.equal(c._isHaAndroid(), true);
  device({ userAgent: "Mozilla/5.0 (Android 15) Chrome/140" });
  assert.equal(c._isHaAndroid(), false);
});

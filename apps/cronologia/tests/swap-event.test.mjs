// data/swap-event.js: num calendário que só cria e apaga (o do Google), mudar um evento é criar o novo e só depois apagar o de antes. O Home Assistant
// cai, demora ou recusa em cada ponto: nada some, nada dobra, e o Feito, os pontos, os anexos e o aviso do celular seguem para o uid novo. A casa é
// a inventada (tests/live-house.mjs).
import { ymd, addDaysYmd } from "./helpers.mjs";
import { describe, it, mock } from "node:test";
import assert from "node:assert/strict";
import { liveHome } from "./live-house.mjs";
import { parseKind } from "../rootfs/app/services/kinds.js";

const HOME = "calendar.casa";
const today = ymd(new Date());
const day = (n) => addDaysYmd(today, n);
const as = (d, h) => new Date(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10), h).toISOString();
const bed = (extra = {}) => ({ summary: "Arrumar a cama", start: today, end: day(1), description: `#rotina\nQuem faz: Ana\nPontos: 10\nVolta: 2 dias depois de feita\nFeito em: ${day(-2).split("-").reverse().join("/")}`, ...extra });
const lightPower = (extra = {}) => ({ summary: "Luz", start: day(3), end: day(4), description: "#conta\nValor: 187,40", ...extra });
const PDF = Buffer.concat([Buffer.from("%PDF-1.4\n"), Buffer.alloc(64)]);
const attach = (home, e, kind = "conta") => home.arquivos.adicionar(`${HOME}|${e.uid}`, { tipo: kind, nome: "boleto.pdf", titulo: e.summary, buf: PDF }).id;
const pointList = (home) => home.store.data.score.entries.map((e) => [e.key, e.who, e.points]);
/** Alguém muda o calendário por fora do app (o do Google, no app do Google). */
function fromOutside(home, args) {
  const cal = home.modelo.calendars[HOME];
  const can = cal.features;
  cal.features = 7;
  home.modelo.update(HOME, args);
  cal.features = can;
  home.sincroniza();
}
/** Um só no calendário, um só no app, e nada pela metade. */
function singleOnly(home, name, id = HOME) {
  const la = home.eventos(id).filter((e) => e.summary === name);
  assert.equal(la.length, 1, `${la.length} de «${name}» no calendário`);
  assert.deepEqual(home.store.data.trocas, [], "nada pela metade");
  return la[0];
}

describe("a troca no Google: o novo entra antes de o de antes sair", () => {
  const HOW = [
    ["o Home Assistant cai antes de criar", 1, "cai"],
    ["cria, e cai sem responder", 1, "cai_depois"],
    ["cria, e a resposta não vem", 1, "demora"],
    ["cai antes de apagar o de antes", 2, "cai"],
    ["apaga, e cai sem responder", 2, "cai_depois"],
    ["apaga, e a resposta não vem", 2, "demora"],
  ];
  for (const reopens of [false, true]) {
    for (const [name, which, how] of HOW) {
      it(`Feito: ${name}${reopens ? ", e o app também reinicia" : ""}`, async () => {
        const home = liveHome();
        const before = home.criar(bed());
        const key = home.chave(home.vez("Arrumar a cama"));
        home.falhar = (_, n) => n === which && how;
        const error = await home.home.check(key, true, "App", "rotina", "Ana").then(() => null, (e) => e);
        // em nenhum instante o evento sai do calendário sem outro no lugar
        assert.ok(home.eventos().some((e) => e.summary === "Arrumar a cama"));
        if (error) assert.equal(error.message, "O Home Assistant não respondeu. Quando ele voltar, o CronologIA termina a mudança.");
        home.falhar = () => {};
        if (reopens) home.abre();
        await home.volta();
        const e = singleOnly(home, "Arrumar a cama");
        assert.notEqual(e.uid, before.uid);
        assert.deepEqual([ymd(new Date(e.start)), parseKind(e.description).history[0]], [day(2), today]);
        const newOne = `${HOME}|${e.uid}|${today}`;
        assert.deepEqual(Object.keys(home.store.data.checks), [newOne]);
        assert.deepEqual([home.store.data.checks[newOne].by, home.store.data.checks[newOne].moved.uid, home.store.data.checks[newOne].moved.certo], ["Ana", e.uid, true]);
        assert.deepEqual(pointList(home), [[newOne, "Ana", 10]]);
        // o Desfazer e o Refazer, com a chave de quando a pessoa tocou
        await home.home.check(key, false, "App", "rotina");
        assert.equal(ymd(new Date(singleOnly(home, "Arrumar a cama").start)), today);
        assert.deepEqual([home.store.data.checks, pointList(home)], [{}, []]);
        await home.home.check(key, true, "App", "rotina", "Beto");
        const another = singleOnly(home, "Arrumar a cama");
        assert.deepEqual([ymd(new Date(another.start)), pointList(home)], [day(2), [[`${HOME}|${another.uid}|${today}`, "Beto", 10]]]);
      });
    }
  }
});

describe("a troca no Google: o Salvar da janela", () => {
  const HOW = ["cai", "cai_depois", "demora"].flatMap((how) => [1, 2].map((which) => [how, which]));
  for (const [how, which] of HOW) {
    it(`uma conta com o boleto, já paga: ${how} na ${which}ª, e o segundo Salvar da mesma janela não repete`, async () => {
      const home = liveHome();
      const before = home.criar(lightPower());
      const boleto = attach(home, before);
      const raw = home.vez("Luz");
      await home.home.check(home.chave(raw), true, "App", "conta", "Ana");
      const request = { cal: HOME, uid: raw.uid, raw, event: lightPower({ summary: "Luz da casa", start: day(4), end: day(5) }) };
      home.falhar = (_, n) => n === which && how;
      await home.home.trocas.mudar(request).catch((e) => assert.equal(e.code, "termina"));
      assert.ok(home.eventos().length, "em nenhum instante o evento está só na memória");
      home.falhar = () => {};
      home.abre();
      await home.volta();
      const e = singleOnly(home, "Luz da casa");
      assert.equal(home.eventos().length, 1);
      assert.deepEqual(home.arquivos.lista(`${HOME}|${e.uid}`).map((a) => a.id), [boleto], "o boleto foi junto");
      assert.deepEqual(Object.entries(home.store.data.checks).map(([k, c]) => [k, c.by]), [[`${HOME}|${e.uid}|${day(4)}`, "Ana"]], "e o Paguei também");
      // a pessoa toca de novo no Salvar da mesma janela, que só sabe do uid de antes
      const doneList = home.mandadas.length;
      assert.deepEqual(await home.home.trocas.mudar(request), { entity_id: HOME, uid: e.uid });
      assert.equal(home.mandadas.length, doneList, "já está assim");
      const other = await home.home.trocas.mudar({ ...request, event: lightPower({ summary: "Luz da casa", start: day(4), end: day(5), location: "Banco" }) });
      assert.deepEqual([singleOnly(home, "Luz da casa").uid, home.arquivos.lista(`${HOME}|${other.uid}`).length], [other.uid, 1]);
    });
  }
  it("o calendário recusa o novo: o de antes nem saiu; recusa apagar o de antes: o novo sai, e nada foi marcado", async () => {
    for (const which of [1, 2]) {
      const home = liveHome();
      const before = home.criar(bed());
      const key = home.chave(home.vez("Arrumar a cama"));
      home.falhar = (_, n) => n === which && "recusa";
      await assert.rejects(home.home.check(key, true, "App", "rotina", "Ana"), { code: "failed" });
      assert.equal(singleOnly(home, "Arrumar a cama").uid, before.uid);
      assert.deepEqual([home.store.data.checks, pointList(home)], [{}, []]);
      home.falhar = () => {};
      await home.home.check(key, true, "App", "rotina", "Ana");
      assert.equal(pointList(home).length, 1);
    }
  });
  it("1.222.1: Feito na tela que ainda não mostrou o Desfazer (o evento já é outro, no dia de antes): fica feito, e a resposta diz a chave", async () => {
    const home = liveHome();
    home.criar(bed());
    const occasion = () => home.chave(home.vez("Arrumar a cama"));
    await home.home.check(occasion(), true, "App", "rotina", "Beto");
    const fromScreen = occasion(); // no dia para onde ela tinha ido
    await home.home.check(Object.keys(home.store.data.checks)[0], false, "App", "rotina");
    const now = occasion();
    assert.notEqual(now.split("|")[1], fromScreen.split("|")[1]);
    assert.equal(home.home.findOccurrence(fromScreen), null);
    const r = await home.home.check(fromScreen, true, "App", "rotina", "Ana");
    assert.deepEqual(r, { key: now, moved: true, next: day(2) });
    const e = singleOnly(home, "Arrumar a cama");
    assert.equal(ymd(new Date(e.start)), day(2));
    assert.deepEqual(pointList(home).map(([, ...p]) => p), [["Ana", 10]]);
    // o Desfazer do aviso vai com a chave da resposta
    await home.home.check(r.key, false, "App", "rotina");
    assert.deepEqual([ymd(new Date(singleOnly(home, "Arrumar a cama").start)), pointList(home)], [today, []]);
  });
  it("dois aparelhos: o mesmo Feito e o mesmo Salvar ao mesmo tempo contam uma vez, e nada dobra", async () => {
    const home = liveHome();
    home.criar(bed());
    const key = home.chave(home.vez("Arrumar a cama"));
    await Promise.all(["Ana", "Beto"].map((who) => home.home.check(key, true, "App", "rotina", who)));
    assert.equal(ymd(new Date(singleOnly(home, "Arrumar a cama").start)), day(2));
    assert.equal(pointList(home).length, 1);
    home.criar(lightPower());
    const raw = home.vez("Luz");
    await Promise.all(["Banco", "Lotérica"].map((location) => home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: lightPower({ location }) })));
    assert.equal(singleOnly(home, "Luz").location, "Lotérica", "um depois do outro, e o último vale");
  });
  it("outro aparelho muda o evento com a troca pela metade: ela acaba primeiro, e a mudança dele vale por cima", async () => {
    const home = liveHome();
    home.criar(lightPower());
    const raw = home.vez("Luz");
    home.falhar = (_, n) => n === 2 && "cai";
    await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: lightPower({ location: "Banco" }) });
    assert.equal(home.eventos().length, 2, "o novo entrou, e o de antes ainda não saiu");
    home.ligado = home.ha.ready = true;
    home.falhar = () => {};
    home.sincroniza();
    await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: lightPower({ location: "Lotérica" }) });
    assert.equal(singleOnly(home, "Luz").location, "Lotérica");
    // e apagar um que ficou pela metade não deixa nenhum
    const now = home.vez("Luz");
    home.falhar = (msg) => msg.type.endsWith("delete") && "cai";
    await home.home.trocas.mudar({ cal: HOME, uid: now.uid, raw: now, event: lightPower({ location: "Banco" }) });
    assert.equal(home.eventos().length, 2);
    home.ligado = home.ha.ready = true;
    home.falhar = () => {};
    await home.home.trocas.mudar({ cal: HOME, uid: raw.uid });
    assert.deepEqual([home.eventos(), home.store.data.trocas], [[], []]);
  });
  it("com a troca pela metade, a tela e os avisos mostram um só: o de antes, até ele sair", async () => {
    const home = liveHome();
    home.criar(bed());
    const raw = home.vez("Arrumar a cama");
    home.falhar = (_, n) => n === 2 && "cai";
    const names = () => [...home.home.occurrences()].filter((o) => o.raw.summary === "Arrumar a cama").map((o) => o.raw.uid);
    await home.home.check(home.chave(raw), true, "App", "rotina", "Ana");
    home.sincroniza();
    assert.equal(home.eventos().length, 2);
    assert.deepEqual(names(), [raw.uid]);
    home.falhar = () => {};
    await home.volta();
    assert.deepEqual(names(), [singleOnly(home, "Arrumar a cama").uid]);
  });
});

describe("a troca no Google: a cópia que uma tentativa de antes deixou no dia novo", () => {
  const vegGarden = (days, more = {}) => ({ summary: "Regar a horta", start: today, end: day(1), description: ["#rotina", "Quem faz: Ana", "Pontos: 10", "Volta: 2 dias depois de feita", ...(days ? [`Feito em: ${days}`] : [])].join("\n"), ...more });
  const onNewDay = { start: day(2), end: day(3) };
  const br = (n) => day(n).split("-").reverse().join("/");
  const does = async (home) => {
    const { uid } = home.eventos()[0];
    await home.home.check(home.chave(home.home.tracked.get(HOME).events.find((e) => e.uid === uid)), true, "App", "rotina", "Ana");
    return home.eventos().map((e) => [ymd(new Date(e.start)), e.uid]);
  };

  it("com o «Feito em» atrasado, ela sai: fica uma só, com o dia de hoje, e o anexo dela vem junto", async () => {
    const home = liveHome();
    home.criar(vegGarden(br(-2)));
    home.criar(vegGarden("", onNewDay));
    const [before, backup] = home.eventos();
    const photo = attach(home, backup, "manutencao");
    const stayed = await does(home);
    assert.deepEqual(stayed.map(([d]) => d), [day(2)]);
    const [e] = home.eventos();
    assert.ok(![before.uid, backup.uid].includes(e.uid));
    assert.match(e.description, new RegExp(`Feito em: ${br(0)}, ${br(-2)}`));
    assert.deepEqual(home.arquivos.lista(`${HOME}|${e.uid}`).map((a) => a.id), [photo]);
    for (const uid of [before.uid, backup.uid]) assert.equal(home.home.trocas.atual(HOME, uid).uid, e.uid);
    assert.deepEqual([pointList(home).map((p) => p.slice(1)), home.store.data.trocas], [[["Ana", 10]], []]);
  });

  it("outra rotina (os pontos, ou um dia feito que a primeira não tem) não sai", async () => {
    for (const another of [{ ...vegGarden("", onNewDay), description: vegGarden("").description.replace("10", "20") }, vegGarden(br(-5), onNewDay)]) {
      const home = liveHome();
      home.criar(vegGarden(br(-2)));
      home.criar(another);
      const { uid } = home.eventos()[1];
      const stayed = await does(home);
      assert.deepEqual([stayed.map(([d]) => d), stayed.some(([, u]) => u === uid)], [[day(2), day(2)], true]);
    }
  });

  it("se o calendário não deixar tirar a cópia, ela fica como estava, e o Feito vale", async () => {
    const home = liveHome();
    home.criar(vegGarden(""));
    home.criar(vegGarden("", onNewDay));
    const { uid } = home.eventos()[1];
    const { send } = home.home.ha;
    home.home.ha.send = async (m) => {
      if (m.type === "calendar/event/delete" && m.uid === uid) throw Object.assign(new Error("não deixa"), { code: "home_assistant_error" });
      return send.call(home.home.ha, m);
    };
    const stayed = await does(home);
    assert.deepEqual([stayed.map(([d]) => d), home.store.data.trocas, pointList(home).length], [[day(2), day(2)], [], 1]);
  });
});

describe("a troca no Google: a rotina que volta a um dia em que já foi feita", () => {
  it("as duas marcações ficam, cada uma com os pontos dela, e a rotina está por fazer", async () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 2, 10).getTime() });
    try {
      const home = liveHome();
      home.criar({ summary: "Regar a horta", start: "2026-11-05", end: "2026-11-06", description: "#rotina\nQuem faz: Ana\nPontos: 10\nVolta: 2 dias depois de feita" });
      const occasion = () => home.home.tracked.get(HOME).events.find((e) => e.summary === "Regar a horta");
      const passes = (n) => mock.timers.setTime(Date.now() + n * 86400000);
      const brands = () => Object.entries(home.store.data.checks).map(([k, c]) => [k.split("|").slice(2).join("|"), c.by, !!c.skipped]).sort();
      await home.home.skip(home.chave(occasion()), "Beto"); // no dia 2, a do dia 5: vai para o dia 7
      passes(1);
      await home.home.check(home.chave(occasion()), true, "App", "rotina", "Ana"); // no dia 3, a do dia 7: volta para o dia 5
      assert.deepEqual([occasion().start, brands()], ["2026-11-05", [["2026-11-05", "Beto", true], ["2026-11-07", "Ana", false]]]);
      passes(1);
      const { uid } = occasion();
      await home.home.trocas.mudar({ cal: HOME, uid, raw: occasion(), event: { summary: "Regar a horta", start: "2026-11-07", end: "2026-11-08", description: occasion().description } });
      assert.equal(occasion().start, "2026-11-07");
      assert.deepEqual(brands().map(([, who, hasSkipped]) => [who, hasSkipped]), [["Beto", true], ["Ana", false]]);
      assert.ok(Object.keys(home.store.data.checks).every((k) => k.startsWith(`${HOME}|${occasion().uid}|`)));
      assert.deepEqual(pointList(home).map((p) => p.slice(1)), [["Ana", 10]]);
      // e feita de novo no dia 7: três marcações, e os pontos das duas
      passes(3);
      await home.home.check(home.chave(occasion()), true, "App", "rotina", "Ana");
      assert.deepEqual([brands().length, pointList(home).map((p) => p.slice(1))], [3, [["Ana", 10], ["Ana", 10]]]);
    } finally {
      mock.timers.reset();
    }
  });

  it("a pulada e a feita no mesmo dia também não se perdem", async () => {
    mock.timers.enable({ apis: ["Date"], now: new Date(2026, 10, 3, 10).getTime() });
    try {
      const home = liveHome();
      home.criar({ summary: "Regar a horta", start: "2026-11-05", end: "2026-11-06", description: "#rotina\nQuem faz: Ana\nPontos: 10\nVolta: 2 dias depois de feita" });
      const occasion = () => home.home.tracked.get(HOME).events.find((e) => e.summary === "Regar a horta");
      await home.home.skip(home.chave(occasion()), "Beto");
      const day = occasion().start;
      mock.timers.setTime(Date.now() + 60000);
      await home.home.check(home.chave(occasion()), true, "App", "rotina", "Ana");
      assert.equal(occasion().start, "2026-11-05");
      const { uid } = occasion();
      await home.home.trocas.mudar({ cal: HOME, uid, raw: occasion(), event: { summary: "Regar a horta", start: day, end: "2026-11-08", description: occasion().description } });
      assert.deepEqual(Object.values(home.store.data.checks).map((c) => [c.by, !!c.skipped]).sort(), [["Ana", false], ["Beto", true]]);
      assert.deepEqual(pointList(home).map((p) => p.slice(1)), [["Ana", 10]]);
    } finally {
      mock.timers.reset();
    }
  });
});

describe("a troca no Google: a série", () => {
  const dose = (extra = {}) => ({ summary: "Lecitina", start: as(today, 8), end: as(today, 9), rrule: "FREQ=DAILY", description: "#remédio\nDose: 1 comprimido\nQuem toma: Ana\nAvisar: sim", ...extra });
  /** A série com um dia tirado, um dia mudado, a receita e a dose de hoje tomada e avisada no celular. */
  async function withDose() {
    const home = liveHome();
    home.criar(dose());
    const occasion = (n) => home.vez("Lecitina", ymd(new Date(`${day(n)}T12:00:00`)));
    const uid = occasion(0).uid;
    home.modelo.remove(HOME, { uid, recurrence_id: occasion(2).recurrence_id });
    fromOutside(home, { uid, recurrence_id: occasion(4).recurrence_id, event: { ...dose({ summary: "Lecitina com água", start: as(day(4), 10), end: as(day(4), 11) }), rrule: undefined } });
    const recipe = attach(home, { uid, summary: "Lecitina" }, "remedio");
    const key = home.chave(occasion(0));
    await home.home.check(key, true, "App", "remedio", "Ana");
    home.store.data.sent[key] = { targets: ["mobile_app_ana"], on: new Date().toISOString() };
    return { casa: home, vez: occasion, uid, key, receita: recipe };
  }
  const days = (home) => home.home.tracked.get(HOME).events.filter((e) => e.summary.startsWith("Lecitina")).slice(0, 5).map((e) => [ymd(new Date(e.start)), new Date(e.start).getHours()]);

  it("o dia tirado e o dia mudado continuam assim, e o Tomei, a receita e o aviso do celular seguem para ela", async () => {
    for (const [which, how] of [[0, ""], [1, "cai_depois"], [2, "cai"], [3, "cai"], [4, "cai_depois"], [5, "cai"]]) {
      const { casa: home, vez: occasion, uid, key, receita: recipe } = await withDose();
      const before = days(home);
      const doneList = home.mandadas.length;
      home.falhar = (_, n) => n === doneList + which && how;
      await home.home.trocas.mudar({ cal: HOME, uid, raw: occasion(0), event: dose({ description: dose().description.replace("1 comprimido", "2 comprimidos") }) }).catch((e) => assert.equal(e.code, "termina"));
      home.falhar = () => {};
      home.abre();
      await home.volta();
      const e = singleOnly(home, "Lecitina");
      assert.equal(parseKind(e.description).dose, "2 comprimidos");
      assert.deepEqual(days(home), before, `${how} na ${which}ª`);
      const newOne = home.chave(occasion(0));
      assert.deepEqual(Object.entries(home.store.data.checks).map(([k, c]) => [k, c.by]), [[newOne, "Ana"]]);
      assert.deepEqual(home.arquivos.lista(`${HOME}|${e.uid}`).map((a) => a.id), [recipe]);
      assert.deepEqual(home.store.data.sent[newOne].era, [key], "o botão do aviso que já está no celular ainda acha a dose");
      home.home.rebuild();
      assert.equal([...home.home.byHash.values()].filter((x) => x.key === newOne).length, 2);
    }
  });
  it("a dose que muda de hora avisa de novo; a que fica na mesma hora, não", async () => {
    const { casa: home, vez: occasion, uid } = await withDose();
    await home.home.trocas.mudar({ cal: HOME, uid, raw: occasion(0), event: dose({ start: as(today, 9), end: as(today, 10) }) });
    const [s] = Object.values(home.store.data.sent);
    assert.deepEqual([s.targets, "on" in s, !!s.mudou], [["mobile_app_ana"], false, true]);
  });
  it("um solto da mesma pessoa, com o mesmo nome e a mesma hora, no mesmo dia: a série muda e continua lá", async () => {
    const home = liveHome();
    home.criar(dose({ rrule: undefined }));
    const { uid: loose } = home.eventos()[0];
    home.criar(dose());
    const raw = home.home.tracked.get(HOME).events.find((e) => e.rrule);
    await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: dose({ location: "Farmácia" }) });
    await home.home.moveRaw(HOME, home.home.tracked.get(HOME).events.find((e) => e.rrule), dose({ location: "Cozinha" }));
    assert.deepEqual(home.eventos().map((e) => [e.uid === loose, !!e.rrule, e.location || ""]), [[true, false, ""], [false, true, "Cozinha"]]);
  });
  it("só esta vez vai para amanhã: a série fica com o uid dela, e o dia que saiu leva uma cópia dos anexos", async () => {
    const home = liveHome();
    home.criar({ summary: "Regar as plantas", start: day(-1), end: today, rrule: "FREQ=WEEKLY", description: "#rotina\nPontos: 5" });
    const series = home.eventos()[0].uid;
    const photo = attach(home, home.eventos()[0], "manutencao");
    const raw = home.vez("Regar as plantas", day(-1));
    await home.home.moveOccurrence(HOME, raw, { summary: raw.summary, start: day(1), end: day(2), description: raw.description }, raw.recurrence_id);
    const release = home.eventos().find((e) => e.uid !== series);
    assert.deepEqual([release.start, release.rrule || ""].map((x) => (x ? ymd(new Date(x)) : x)), [day(1), ""]);
    for (const uid of [series, release.uid]) assert.equal(home.arquivos.lista(`${HOME}|${uid}`).length, 1, "o arquivo está nos dois");
    assert.equal(home.arquivos.lista(`${HOME}|${series}`)[0].id, photo);
    // quem ainda tem a chave daquele dia acha o que foi para amanhã; as outras vezes são da série
    assert.equal(home.home.trocas.atual(HOME, series, raw.recurrence_id).uid, release.uid);
    assert.equal(home.home.trocas.atual(HOME, series, home.vez("Regar as plantas", day(6)).recurrence_id).uid, series);
  });
  it("este e os próximos viram a rotina que volta depois de feita: a série acaba no dia de antes", async () => {
    for (const google of [true, false]) {
      const home = liveHome({ google });
      home.criar({ summary: "Varrer", start: day(-3), end: day(-2), rrule: "FREQ=DAILY", description: "#rotina" });
      const raw = home.vez("Varrer", today);
      await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, rid: raw.recurrence_id, proximos: true, outro: true, raw, event: { summary: "Varrer", start: today, end: day(1), description: "#rotina\nVolta: 3 dias depois de feita" } });
      assert.deepEqual(home.home.tracked.get(HOME).events.map((e) => ymd(new Date(`${e.start}T00:00:00`))), [day(-3), day(-2), day(-1), today]);
      assert.deepEqual(home.store.data.trocas, []);
    }
  });
});

describe("1.229.0: a hora nova da série leva o que já estava marcado, nos dois tipos de calendário", () => {
  const dose = (h = 8, extra = {}) => ({ summary: "Lecitina", start: as(day(-2), h), end: as(day(-2), h + 1), rrule: "FREQ=DAILY", description: "#remédio\nDose: 1 comprimido\nQuem toma: Ana\nAvisar: sim", ...extra });
  const brands = (home) => Object.entries(home.store.data.checks).map(([k, c]) => [k, c.by]);
  /** A série que começou anteontem, com a dose de cada um destes dias tomada, e a de hoje avisada no celular. */
  async function outlet(google, days) {
    const home = liveHome({ google });
    home.criar(dose());
    const keys = days.map((n) => home.chave(home.vez("Lecitina", day(n))));
    for (const key of keys) await home.home.check(key, true, "App", "remedio", "Ana");
    home.store.data.sent[keys.at(-1)] = { targets: ["mobile_app_ana"], on: new Date().toISOString() };
    return { casa: home, chaves: keys };
  }
  for (const google of [false, true]) {
    const where = google ? "no Google" : "onde o calendário deixa mudar";
    it(`a série toda, duas vezes, ${where}: a dose de hoje continua tomada, o aviso sai de novo, e o botão de antes ainda a acha`, async () => {
      const { casa: home, chaves: keys } = await outlet(google, [-1, 0]);
      for (const h of [9, 11]) {
        const raw = home.vez("Lecitina", today);
        await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: dose(h) });
        const now = [-1, 0].map((n) => home.chave(home.vez("Lecitina", day(n))));
        assert.deepEqual(brands(home), now.map((k) => [k, "Ana"]), `às ${h}h`);
        assert.deepEqual(keys.map((k) => home.home.trocas.chave(k)), now, "a chave da primeira hora");
        const [[k, s]] = Object.entries(home.store.data.sent);
        assert.deepEqual([k, "on" in s, !!s.mudou, s.era.includes(keys[1])], [now[1], false, true, true]);
      }
      await home.home.check(keys[1], false, "App", "remedio");
      assert.equal(brands(home).length, 1, "o Desfazer de uma janela aberta antes das duas mudanças");
    });
    it(`este e os próximos, ${where}: ontem fica na parte de antes, hoje vai para a nova, com a receita nas duas`, async () => {
      const { casa: home, chaves: keys } = await outlet(google, [-1, 0]);
      const raw = home.vez("Lecitina", today);
      const recipe = attach(home, { uid: raw.uid, summary: "Lecitina" }, "remedio");
      await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, rid: raw.recurrence_id, proximos: true, raw, event: { ...dose(), start: as(today, 9), end: as(today, 10) } });
      const [yesterday, now] = [-1, 0].map((n) => home.vez("Lecitina", day(n)));
      assert.notEqual(yesterday.uid, now.uid);
      assert.deepEqual(brands(home).map(([k]) => k).sort(), [home.chave(yesterday), home.chave(now)].sort());
      assert.equal(home.home.trocas.chave(keys[1]), home.chave(now));
      assert.deepEqual([yesterday, now].map((x) => home.arquivos.lista(`${HOME}|${x.uid}`).length), [1, 1]);
      assert.equal(home.arquivos.lista(`${HOME}|${yesterday.uid}`)[0].id, recipe);
    });
    it(`a conta que não se repete muda de dia, ${where}: continua paga`, async () => {
      const home = liveHome({ google });
      home.criar(lightPower());
      const raw = home.vez("Luz");
      await home.home.check(home.chave(raw), true, "App", "conta", "Ana");
      await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: lightPower({ start: day(5), end: day(6) }) });
      assert.deepEqual(brands(home), [[home.chave(home.vez("Luz", day(5))), "Ana"]]);
    });
    it(`Amanhã noutro aparelho, depois de Feito e Desfazer, ${where}: o Refazer do primeiro conta os pontos uma vez`, async () => {
      for (const ev of [bed(), { summary: "Louça", start: day(-3), end: day(-2), rrule: "FREQ=DAILY", description: "#rotina\nQuem faz: Ana\nPontos: 10" }]) {
        const home = liveHome({ google });
        home.criar(ev);
        const raw = home.vez(ev.summary, today);
        const key = home.chave(raw);
        await home.home.check(key, true, "App", "rotina", "Ana");
        await home.home.check(key, false, "App", "rotina");
        assert.deepEqual(pointList(home), []);
        const la = home.vez(ev.summary, today);
        await home.home.toTomorrow(HOME, la.uid, false, la.rrule ? la.recurrence_id : null);
        await home.home.check(key, true, "App", "rotina", "Ana");
        assert.deepEqual([brands(home).map(([, by]) => by), pointList(home).map(([, ...x]) => x)], [["Ana"], [["Ana", 10]]], ev.summary);
      }
    });
  }
  it("sem nada marcado, e quando o calendário não deixa ler: a mudança entra, sem leitura a mais nem erro", async () => {
    const home = liveHome({ google: false });
    home.criar(dose());
    let readItems = 0;
    const { ler: read } = home.home.trocas;
    home.home.trocas.ler = (...a) => (readItems++, read.apply(home.home.trocas, a));
    const change = (h) => {
      const raw = home.vez("Lecitina", today);
      return home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: dose(h) });
    };
    await change(9);
    assert.equal(readItems, 0);
    const key = home.chave(home.vez("Lecitina", today));
    await home.home.check(key, true, "App", "remedio", "Ana");
    home.home.trocas.ler = async () => {
      throw new Error("HTTP 502");
    };
    await change(10);
    assert.deepEqual([new Date(home.vez("Lecitina", today).start).getHours(), brands(home)], [10, [[key, "Ana"]]]);
  });
  it("Amanhã de novo na vez que já foi para amanhã: só ela muda de dia, mesmo se a tela não disser qual é", async () => {
    for (const google of [false, true]) {
      for (const which of [true, false]) {
        const home = liveHome({ google });
        home.criar({ summary: "Varrer", start: today, end: day(1), rrule: "FREQ=WEEKLY", description: "#rotina\nPontos: 5" });
        const raw = home.vez("Varrer", today);
        await home.home.toTomorrow(HOME, raw.uid, false, raw.recurrence_id);
        const release = home.vez("Varrer", day(1));
        mock.timers.enable({ apis: ["Date"], now: +new Date(`${day(1)}T12:00:00`) });
        try {
          await home.home.toTomorrow(HOME, release.uid, false, which ? release.recurrence_id : null);
        } finally {
          mock.timers.reset();
        }
        assert.deepEqual(home.home.tracked.get(HOME).events.slice(0, 3).map((e) => e.start), [day(2), day(7), day(14)], `${google ? "Google" : "edita"}, ${which ? "com" : "sem"} o rid`);
      }
    }
  });
  it("a rotina com um dia mudado continua uma linha só na lista, com a repetição dela e o dia mais perto", async () => {
    const home = liveHome({ google: false });
    home.criar({ summary: "Varrer", start: day(-7), end: day(-6), rrule: "FREQ=WEEKLY", description: "#rotina\nPontos: 5" });
    const raw = home.vez("Varrer", today);
    await home.home.toTomorrow(HOME, raw.uid, false, raw.recurrence_id);
    const rows = () => {
      home.home.rebuild();
      return home.home.index.catalog.map((c) => [c.rrule, c.start, c.next, c.late]);
    };
    assert.deepEqual(rows(), [["FREQ=WEEKLY", day(7), day(1), false]]);
    // a série acabou, e só falta a vez que mudou de dia
    home.modelo.remove(HOME, { uid: raw.uid, recurrence_id: home.vez("Varrer", day(7)).recurrence_id, recurrence_range: "THISANDFUTURE" });
    home.sincroniza();
    assert.deepEqual(rows(), [[null, day(1), day(1), false]]);
  });
  it("a mudança que não troca a hora deixa a marcação onde está", async () => {
    const { casa: home, chaves: keys } = await outlet(false, [0]);
    const raw = home.vez("Lecitina", today);
    await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: dose(8, { location: "Farmácia" }) });
    assert.deepEqual([brands(home), home.store.data.caminho], [[[keys[0], "Ana"]], []]);
  });
});

describe("a troca: mudar de calendário", () => {
  it("para outro calendário, também onde o de antes deixa mudar: os anexos e o Paguei vão junto, e a janela velha acha o novo", async () => {
    for (const google of [true, false]) {
      for (const [which, how] of [[0, ""], [1, "cai_depois"], [2, "cai"], [2, "cai_depois"]]) {
        const home = liveHome({ google });
        const before = home.criar(lightPower());
        const boleto = attach(home, before);
        const raw = home.vez("Luz");
        await home.home.check(home.chave(raw), true, "App", "conta", "Ana");
        home.falhar = (_, n) => n === which && how;
        await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, para: "calendar.remedios", raw, event: lightPower() }).catch((e) => assert.equal(e.code, "termina"));
        home.falhar = () => {};
        await home.volta();
        const e = singleOnly(home, "Luz", "calendar.remedios");
        assert.deepEqual(home.eventos(), []);
        assert.deepEqual(home.arquivos.lista(`calendar.remedios|${e.uid}`).map((a) => a.id), [boleto]);
        assert.deepEqual(Object.keys(home.store.data.checks), [`calendar.remedios|${e.uid}|${day(3)}`]);
        assert.deepEqual(home.home.trocas.atual(HOME, raw.uid), { cal: "calendar.remedios", uid: e.uid, vez: "", rid: "" });
        // a janela de antes, que ainda diz o calendário de antes, muda o que está lá
        await home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: lightPower({ location: "Banco" }) });
        assert.equal(singleOnly(home, "Luz", "calendar.remedios").location, "Banco");
      }
    }
  });
  it("um calendário que não cria, ou que não apaga: nada é pedido, e a pessoa lê por quê", async () => {
    const home = liveHome();
    home.criar(lightPower());
    const raw = home.vez("Luz");
    home.modelo.calendars["calendar.remedios"].features = 0;
    await assert.rejects(home.home.trocas.mudar({ cal: HOME, uid: raw.uid, para: "calendar.remedios", raw, event: lightPower() }), { code: "not_supported", message: "Esse calendário não deixa mudar compromissos" });
    await assert.rejects(home.home.trocas.trocar({ cal: HOME, uid: "", raw, event: lightPower() }), { code: "not_supported" });
    home.modelo.remove(HOME, { uid: raw.uid });
    await assert.rejects(home.home.trocas.mudar({ cal: HOME, uid: raw.uid, raw, event: lightPower() }), { code: "not_found", message: "Esse compromisso não está mais no calendário." });
    assert.deepEqual([home.mandadas, home.store.data.trocas], [[], []]);
  });
});

describe("o Feito onde o calendário deixa mudar: também acaba sozinho", () => {
  for (const [how, reopens] of [["cai", true], ["cai_depois", true], ["demora", false]]) {
    it(`${how}${reopens ? ", e o app também reinicia" : ""}`, async () => {
      const home = liveHome({ google: false });
      const { uid } = home.criar(bed());
      const key = home.chave(home.vez("Arrumar a cama"));
      home.falhar = () => how;
      const error = await home.home.check(key, true, "App", "rotina", "Ana").then(() => null, (e) => e);
      assert.equal(error && error.code, how === "demora" ? null : "termina");
      home.falhar = () => {};
      if (reopens) home.abre();
      await home.volta();
      const e = singleOnly(home, "Arrumar a cama");
      assert.deepEqual([e.uid, ymd(new Date(e.start))], [uid, day(2)]);
      assert.deepEqual(pointList(home), [[key, "Ana", 10]]);
      await home.home.check(key, false, "App", "rotina");
      assert.deepEqual([ymd(new Date(singleOnly(home, "Arrumar a cama").start)), pointList(home)], [today, []]);
    });
  }
  it("o calendário recusa quando volta: o evento fica como estava, o app não insiste, e outro do mesmo nome nunca se esconde", async () => {
    const home = liveHome({ google: false });
    home.criar(bed({ description: "#rotina\nQuem faz: Beto\nVolta: 3 dias depois de feita" }));
    home.criar(bed());
    const [dele, myOwn] = home.home.tracked.get(HOME).events;
    home.falhar = () => "cai";
    await assert.rejects(home.home.check(home.chave(myOwn), true, "App", "rotina", "Ana"), { code: "termina" });
    assert.equal(home.home.trocas.isSwapping(HOME, dele), false);
    home.falhar = (msg) => (msg.type === "calendar/event/update" ? "recusa" : "");
    await home.volta();
    assert.deepEqual([home.store.data.trocas, home.store.data.checks], [[], {}]);
    assert.deepEqual(home.home.tracked.get(HOME).events.map((e) => e.start), [today, today]);
  });

  it("outra pessoa mudou o evento enquanto isso: a mudança dela fica", async () => {
    const home = liveHome({ google: false });
    const { uid } = home.criar(bed());
    home.falhar = () => "cai";
    await assert.rejects(home.home.check(home.chave(home.vez("Arrumar a cama")), true, "App", "rotina", "Ana"), { code: "termina" });
    home.falhar = () => {};
    fromOutside(home, { uid, event: bed({ start: day(5), end: day(6) }) });
    await home.volta();
    assert.equal(ymd(new Date(singleOnly(home, "Arrumar a cama").start)), day(5));
  });
});

describe("a troca: o calendário que demora a mostrar", () => {
  it("criado e apagado, e o Google ainda não sincronizou: o Feito já vale, e o uid novo vem depois", async () => {
    const home = liveHome();
    home.criar(bed());
    const key = home.chave(home.vez("Arrumar a cama"));
    home.quieto = true;
    await home.home.check(key, true, "App", "rotina", "Ana");
    assert.equal(home.store.data.trocas[0].passo, "seguir");
    assert.deepEqual(pointList(home), [[key, "Ana", 10]]);
    home.quieto = false;
    await home.volta();
    const e = singleOnly(home, "Arrumar a cama");
    assert.deepEqual(pointList(home), [[`${HOME}|${e.uid}|${today}`, "Ana", 10]]);
  });
  it("parado há dias, o app desiste e avisa no registro: o calendário já é outro", async () => {
    const home = liveHome();
    home.criar(bed());
    home.falhar = () => "cai";
    await assert.rejects(home.home.check(home.chave(home.vez("Arrumar a cama")), true, "App", "rotina", "Ana"), { code: "termina" });
    home.falhar = () => {};
    const [t] = home.store.data.trocas;
    t.em = new Date(Date.now() - 8 * 86400000).toISOString();
    home.ligado = home.ha.ready = true;
    await home.home.trocas.finish(true);
    assert.deepEqual([home.store.data.trocas, home.mandadas.length, home.eventos().length], [[], 1, 1]);
  });
  it("de tempos em tempos, sem ninguém pedir, só olha depois de dois minutos", async () => {
    const home = liveHome();
    home.criar(bed());
    home.quieto = true;
    await home.home.check(home.chave(home.vez("Arrumar a cama")), true, "App", "rotina", "Ana");
    home.quieto = false;
    const [t] = home.store.data.trocas;
    t.olha = Date.now() + 60000;
    await home.home.trocas.finish();
    assert.equal(home.store.data.trocas.length, 1);
    t.olha = Date.now() - 1;
    await home.home.trocas.finish();
    assert.equal(home.store.data.trocas.length, 0);
  });
  it("de qual uid veio qual: guarda até 500, por 30 dias, e o arquivo de uma versão de antes abre", () => {
    const home = liveHome();
    const { trocas: swaps } = home.home;
    for (let n = 0; n < 510; n++) swaps.guarda(`${HOME}|a${n}`, { para: `${HOME}|b${n}`, vezes: new Map() });
    assert.deepEqual([home.store.data.caminho.length, swaps.chave(`${HOME}|a509|x`), swaps.chave(`${HOME}|a1|x`)], [500, `${HOME}|b509|x`, `${HOME}|a1|x`]);
    home.store.data.caminho[499].em = new Date(Date.now() - 31 * 86400000).toISOString();
    swaps.guarda(`${HOME}|c`, { para: `${HOME}|d`, vezes: new Map() });
    assert.equal(swaps.chave(`${HOME}|a509|x`), `${HOME}|a509|x`);
    delete home.store.data.caminho;
    delete home.store.data.trocas;
    home.abre();
    assert.deepEqual([home.store.data.trocas, home.store.data.caminho], [[], []]);
  });
});

describe("duas rotinas de mesmo nome: cada uma com o que é dela", () => {
  const BATH = "Limpar o banheiro";
  const bath = (room, extra = {}) => ({ summary: BATH, start: today, end: day(1), description: `#rotina\nQuem faz: Ana\nPontos: 20\nCômodo: ${room}\nVolta: 7 dias depois de feita`, ...extra });
  const ofRoom = (home, room) => home.home.tracked.get(HOME).events.find((e) => parseKind(e.description).rooms[0] === room);
  const when = (home) => ["Suíte", "Lavabo"].map((c) => [c, ofRoom(home, c).start.slice(0, 10)]);
  const rows = (home) => (home.home.rebuild(), home.home.index.routines.map((r) => [parseKind(r.description).rooms[0] || r.who, r.done ? "feita" : r.part ? r.part.done : "a fazer"]).sort());

  for (const google of [true, false]) {
    const where = google ? "no Google" : "onde o calendário deixa mudar";
    it(`em dois cômodos, ${where}: o Desfazer de um não mexe no outro`, async () => {
      const home = liveHome({ google });
      for (const c of ["Suíte", "Lavabo"]) home.criar(bath(c));
      const [suite, powderRoom] = ["Suíte", "Lavabo"].map((c) => home.chave(ofRoom(home, c)));
      for (const k of [suite, powderRoom]) await home.home.check(k, true, "App", "rotina", "Ana");
      assert.deepEqual([when(home), rows(home)], [[["Suíte", day(7)], ["Lavabo", day(7)]], [["Lavabo", "feita"], ["Suíte", "feita"]]]);
      await home.home.check(powderRoom, false, "App", "rotina");
      assert.deepEqual([when(home), rows(home)], [[["Suíte", day(7)], ["Lavabo", today]], [["Lavabo", "a fazer"], ["Suíte", "feita"]]]);
      assert.deepEqual(pointList(home).map((p) => p[2]), [20]);
    });

    it(`em dois cômodos, ${where}: a do Lavabo já está no dia para onde a da Suíte vai, e também conta quando é feita hoje`, async () => {
      const home = liveHome({ google });
      home.criar(bath("Suíte"));
      home.criar(bath("Lavabo", { start: day(7), end: day(8) }));
      const [suite, powderRoom] = ["Suíte", "Lavabo"].map((c) => home.chave(ofRoom(home, c)));
      await home.home.check(suite, true, "App", "rotina", "Ana");
      const r = await home.home.check(powderRoom, true, "App", "rotina", "Ana");
      assert.equal(!!(r && r.ja), false, "não é a que já foi feita hoje");
      assert.deepEqual(pointList(home).map((p) => p[2]), [20, 20]);
      assert.deepEqual(home.eventos().map((e) => parseKind(e.description).history), [[today], [today]]);
    });

    it(`Feito em parte, de duas pessoas, ${where}: cada uma com a dela, até acabar, no Desfazer e depois de o app reiniciar`, async () => {
      const home = liveHome({ google });
      const dishes = (who) => ({ summary: "Lavar a louça", start: today, end: day(1), description: `#rotina\nQuem faz: ${who}\nPontos: 20\nVolta: 2 dias depois de feita` });
      home.criar(dishes("Ana"));
      home.criar(dishes("Beto"));
      const its = (who) => home.chave(home.home.tracked.get(HOME).events.find((e) => parseKind(e.description).who === who));
      const parts = () => (home.home.rebuild(), Object.fromEntries([...home.home.occurrences()].map((o) => [o.k.who, (home.store.data.parts[home.home.partId(o)] || { done: 0 }).done])));
      await home.home.part(its("Ana"), 0.25, "App", "Ana");
      assert.deepEqual(parts(), { Ana: 0.25, Beto: 0 });
      await home.home.part(its("Beto"), 0.5, "App", "Beto");
      assert.deepEqual(parts(), { Ana: 0.25, Beto: 0.5 });
      home.abre();
      const done = its("Ana");
      await home.home.check(done, true, "App", "rotina", "Ana");
      assert.deepEqual(parts(), { Ana: 0, Beto: 0.5 });
      assert.deepEqual(pointList(home).map((p) => p.slice(1)), [["Ana", 5], ["Beto", 10], ["Ana", 15]]);
      // a do Beto faz mais uma parte; o Desfazer da Ana traz a parte dela de volta, e a dele fica
      await home.home.part(its("Beto"), 0.25, "App", "Beto");
      await home.home.check(done, false, "App", "rotina");
      assert.deepEqual(parts(), { Ana: 0.25, Beto: 0.75 });
      await home.home.check(its("Beto"), true, "App", "rotina", "Beto");
      assert.deepEqual(parts(), { Ana: 0.25, Beto: 0 });
      assert.deepEqual(pointList(home).map((p) => p.slice(1)), [["Ana", 5], ["Beto", 10], ["Beto", 5], ["Beto", 5]]);
    });
  }

  it("o lugar do nome já é de outra rotina: a parte que volta com o Desfazer fica pelo evento dela, e sai com ele", async () => {
    const home = liveHome();
    const housekeeping = (who) => ({ summary: "Faxina", start: today, end: day(1), description: `#rotina\nQuem faz: ${who}\nPontos: 20\nVolta: 2 dias depois de feita` });
    home.criar(housekeeping("Ana"));
    home.criar(housekeeping("Beto"));
    const its = (who) => home.chave(home.home.tracked.get(HOME).events.find((e) => parseKind(e.description).who === who));
    await home.home.part(its("Ana"), 0.5, "App", "Ana");
    const done = its("Ana");
    await home.home.check(done, true, "App", "rotina", "Ana");
    await home.home.part(its("Beto"), 0.25, "App", "Beto"); // o lugar do nome estava livre
    await home.home.check(done, false, "App", "rotina");
    const parts = () => Object.values(home.store.data.parts).map((p) => [p.quem, p.done]).sort();
    assert.deepEqual(parts(), [["ana|", 0.5], ["beto|", 0.25]]);
    // o Desfazer da própria parte tira a dela, e não a do Beto
    const [part] = Object.entries(home.store.data.checks).find(([, c]) => c.part && c.by === "Ana");
    await home.home.check(part, false, "App", "rotina");
    assert.deepEqual([parts(), pointList(home).map((p) => p.slice(1))], [[["beto|", 0.25]], [["Beto", 5]]]);
  });

  it("a parte guardada por uma versão de antes (sem dona) é de quem pedir, e o nome mudado não perde a parte", async () => {
    const home = liveHome();
    home.criar(bed());
    const now = new Date().toISOString();
    home.store.setParts(`${HOME}|name:Arrumar a cama`, { list: [{ frac: 0.5, entry: "x", by: "Ana", points: 5, at: now }] });
    const [o] = home.home.occurrences();
    assert.equal(home.home.partId(o), `${HOME}|name:Arrumar a cama`);
    await home.home.part(o.key, 0.25, "App", "Ana");
    const [{ raw: e }] = home.home.occurrences();
    assert.equal(home.store.data.parts[`${HOME}|name:Arrumar a cama`].de, `${HOME}|${e.uid}`);
    await home.home.trocas.mudar({ cal: HOME, uid: e.uid, raw: e, event: { summary: "Arrumar as camas", start: e.start, end: e.end, description: e.description.replace("Ana", "Beto") } });
    const [newOne] = home.home.occurrences();
    assert.deepEqual([newOne.raw.summary, newOne.k.who, home.store.data.parts[home.home.partId(newOne)].done], ["Arrumar as camas", "Beto", 0.75]);
  });
});

describe("o Adicionar: a resposta que se perde não cria em dobro", () => {
  const query = (extra = {}) => ({ summary: "Consulta", start: as(day(2), 15), end: as(day(2), 16), ...extra });
  it("criou e ninguém respondeu: o app olha o dia e vê que entrou", async () => {
    const home = liveHome();
    home.falhar = () => "demora";
    await home.home.trocas.criar(HOME, query(), "janela-1");
    await home.home.trocas.criar(HOME, query(), "janela-1", true);
    assert.equal(singleOnly(home, "Consulta").summary, "Consulta");
    // outra janela, com o mesmo texto: é outro evento, e a pessoa quis
    await home.home.trocas.criar(HOME, query(), "janela-2");
    assert.equal(home.eventos().length, 2);
  });
  it("criou, e o Home Assistant caiu: o segundo toque acha o que entrou, também com o app reaberto; com outro texto, muda o que entrou", async () => {
    for (const reopens of [false, true]) {
      const home = liveHome();
      home.falhar = (_, n) => n === 1 && "cai_depois";
      await assert.rejects(home.home.trocas.criar(HOME, query(), "janela-1"));
      if (reopens) home.abre();
      await home.volta();
      await home.home.trocas.criar(HOME, query(), "janela-1", true);
      assert.equal(home.eventos().length, 1);
    }
    for (const google of [true, false]) {
      const home = liveHome({ google });
      home.falhar = (_, n) => n === 1 && "cai_depois";
      await assert.rejects(home.home.trocas.criar(HOME, query(), "janela-1"));
      await home.volta();
      await home.home.trocas.criar("calendar.remedios", query({ location: "Clínica" }), "janela-1", true);
      assert.deepEqual([home.eventos().length, singleOnly(home, "Consulta", "calendar.remedios").location], [0, "Clínica"]);
    }
  });
  it("sem a janela (a IA, ou fechada e aberta de novo): vale o próprio evento, enquanto ninguém respondeu", async () => {
    const home = liveHome();
    home.falhar = (_, n) => n === 1 && "cai_depois";
    await assert.rejects(home.home.trocas.criar(HOME, query()));
    await home.volta();
    await home.home.trocas.criar(HOME, query());
    assert.equal(home.eventos().length, 1);
    await home.home.trocas.criar(HOME, query());
    assert.equal(home.eventos().length, 2, "respondido, o mesmo pedido de novo é outro");
  });
  it("não tinha entrado, ou o calendário recusou: o segundo toque cria", async () => {
    for (const how of ["cai", "recusa"]) {
      const home = liveHome();
      home.falhar = (_, n) => n === 1 && how;
      await assert.rejects(home.home.trocas.criar(HOME, query(), "janela-1"));
      await home.volta();
      await home.home.trocas.criar(HOME, query(), "janela-1", true);
      assert.equal(home.eventos().length, 1, how);
    }
  });
  it("a série de um .ics, com o dia tirado e o mudado: o segundo toque acaba o que faltou dela", async () => {
    const fair = { summary: "Feira", start: day(1), end: day(2), rrule: "FREQ=DAILY;COUNT=6", fora: [day(2)], mudadas: [{ de: day(3), summary: "Feira", start: day(9), end: day(10) }] };
    for (const [which, how] of [[0, ""], [1, "cai_depois"], [2, "cai"], [3, "cai"], [3, "cai_depois"], [4, "cai"], [4, "cai_depois"]]) {
      const home = liveHome();
      home.falhar = (_, n) => n === which && how;
      await home.home.trocas.criar(HOME, fair, "arquivo|0").catch(() => {});
      home.falhar = () => {};
      await home.volta();
      await home.home.trocas.criar(HOME, fair, "arquivo|0", true);
      home.sincroniza();
      assert.deepEqual(home.home.tracked.get(HOME).events.map((e) => e.start.slice(0, 10)), [day(1), day(4), day(5), day(6), day(9)], `${how} na ${which}ª`);
    }
  });
});

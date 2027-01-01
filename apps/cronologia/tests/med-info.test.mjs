// Informações médicas nos remédios (pela IA, com perfil/dose/horários) e contador vermelho no Agora.
import "./_lit.mjs";
import { text, render, click } from "./_lit.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { medKey, askedMedicine, cleanMedCtx, whoTakes, medInfoInstructions, cleanMedInfo, cleanSaved, MAX_MED_INFO } from "../rootfs/app/ai/medicine-info.js";
import { Store } from "../rootfs/app/data/store.js";
import { AI } from "../rootfs/app/ai/ai.js";
import { Home } from "../rootfs/app/services/home.js";
import { AiUsage } from "../rootfs/app/shared/usage.js";
import { nowAttention } from "../frontend/src/screens/routines/labels.js";
import { profileOpts, medInfoKey, MedInfoMixin, PERSON_PROFILE, PET_PROFILE } from "../frontend/src/screens/routines/medicine-info-ui.js";

const silent = { info() {}, warn() {}, error() {} };
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "cr-medinfo-"));

describe("lib/medinfo", () => {
  it("gera chave normalizada por nome e quem toma", () => {
    assert.equal(medKey("Dipirona  500 mg", "Ána"), "dipirona 500 mg|ana");
    assert.equal(medKey("Ômega 3"), "omega 3|");
    assert.equal(medInfoKey("Vitamina D", "Beto"), "vitamina d|beto");
  });

  it("valida o contexto e recusa sem nome", () => {
    assert.throws(() => cleanMedCtx({}), { code: "invalid_format" });
    const c = cleanMedCtx({
      nome: "Fenobarbital 50 mg",
      quem: "Rex",
      dose: "1 comprimido",
      horarios: ["20:00", "08:00", "08:00", "invalido"],
      frequencia: "Todo dia",
      perfil: "cachorro",
      observacoes: "Dar com comida",
    });
    assert.deepEqual(c.horarios, ["08:00", "20:00"]);
    assert.equal(c.perfil, "cachorro");
    assert.equal(c.pet, true);
    assert.equal(whoTakes(c), "cachorro");

    const p = cleanMedCtx({ nome: "Vitamina D", pet: false });
    assert.equal(whoTakes(p), "uma pessoa (sexo e idade não informados)");
    const petWithout = cleanMedCtx({ nome: "Antipulgas", pet: true });
    assert.equal(whoTakes(petWithout), "um animal de estimação (espécie não informada)");
  });

  it("monta instruções com perfil, dose e horários mas sem o nome da pessoa", () => {
    const c = cleanMedCtx({
      nome: "Vitamina D 2000 UI",
      quem: "Ana Clara",
      dose: "1 gota",
      horarios: ["08:00"],
      frequencia: "Todo dia",
      perfil: "mulher",
      observacoes: "Após o café",
    });
    const txt = medInfoInstructions(c);
    assert.match(txt, /\nRepete: Todo dia\.\n/, "1.221.0: o nome do campo da janela, também para a IA");
    assert.match(txt, /Vitamina D 2000 UI/);
    assert.match(txt, /mulher adulta/);
    assert.match(txt, /1 gota/);
    assert.match(txt, /1 vez por dia \(08:00\)/);
    assert.match(txt, /gravidez/);
    assert.doesNotMatch(txt, /Ana Clara/);

    const petTxt = medInfoInstructions(cleanMedCtx({ nome: "Antipulgas", quem: "Rex", perfil: "cachorro", horarios: ["08:00", "20:00"] }));
    assert.match(petTxt, /uso veterinário/);
    assert.match(petTxt, /2 vezes por dia \(08:00, 20:00\)/);
    assert.doesNotMatch(petTxt, /Rex/);
  });

  it("limpa resposta da IA e descarta quando sem resumo ou inválida", () => {
    assert.equal(cleanMedInfo("nada"), null);
    assert.equal(cleanMedInfo('{"resumo":""}'), null);
    const ok = cleanMedInfo(JSON.stringify({
      resumo: "Ajuda a reduzir febre e dor. CPF 123.456.789-01.",
      como_tomar: ["Tomar com água", "Tomar com água"],
      efeitos_colaterais: "Sonolência leve",
      cuidados: ["Procurar médico se houver alergia"],
      interacoes: ["Evitar álcool"],
      confere: false,
      aviso_dose: "Dose acima do habitual para criança.",
    }));
    assert.ok(ok);
    assert.doesNotMatch(ok.resumo, /123\.456\.789-01/);
    assert.deepEqual(ok.como_tomar, ["Tomar com água"]);
    assert.deepEqual(ok.efeitos_colaterais, ["Sonolência leve"]);
    assert.equal(ok.confere, false);
    assert.match(ok.aviso_dose, /criança/);

    const wrapped = cleanMedInfo({ info: { resumo: "Suplemento.", confere: true, aviso_dose: "ignorado" } });
    assert.equal(wrapped.confere, true);
    assert.equal(wrapped.aviso_dose, "");

    assert.equal(cleanSaved(null), null);
    const sv = cleanSaved({ ...wrapped, nome: "Vitamina C", quem: "Beto", perfil: "homem", em: "2026-12-16T10:00:00Z" });
    assert.equal(sv.perfil, "homem");
    assert.equal(sv.nome, "Vitamina C");
  });
});

describe("a idade de quem toma, no pedido à IA", () => {
  const TODAY = "2026-12-18";
  const PEOPLE = {
    "Ana Clara": { perfil: "mulher", nasc: "1954-03-07" },
    Davi: { perfil: "crianca", nasc: "2026-02-20" },
    Lia: { perfil: "mulher", nasc: "2018-12-19" },
    Caio: { perfil: "crianca", nasc: "2005-01-10" },
    Tio: { nasc: "1980-05-02" },
    Rex: { pet: true, perfil: "cachorro", nasc: "2026-08-18" },
    Mimi: { pet: true, nasc: "2012-01-01" },
    Beto: { perfil: "homem" },
  };
  const asks = (who, more = {}) => medInfoInstructions(askedMedicine({ nome: "Vitamina D", quem: who, dose: "1 gota", horarios: ["08:00"], ...more }, PEOPLE, TODAY));
  const taker = (who, more) => /\nQuem toma: (.*)\.\n/.exec(asks(who, more))[1];

  it("em anos e, abaixo de 2 anos, em meses; o perfil não contradiz a idade", () => {
    assert.deepEqual(
      ["ana clara", "Davi", "Lia", "Caio", "Tio", "Rex", "Mimi"].map((n) => taker(n)),
      ["mulher adulta, 72 anos", "criança, 9 meses", "pessoa do sexo feminino, 7 anos", "uma pessoa (sexo não informado), 21 anos", "uma pessoa (sexo não informado), 46 anos", "cachorro, 4 meses", "um animal de estimação (espécie não informada), 14 anos"],
    );
  });

  it("manda levar a idade em conta: criança e idoso; no pet, filhote e animal idoso", () => {
    assert.match(asks("Davi"), /Leve em conta também a idade: a dose, os cuidados e os riscos mudam para uma criança e para um idoso\..*uso comum para esse perfil e essa idade;/s);
    assert.match(asks("Rex"), /Leve em conta também a idade: a dose, os cuidados e os riscos mudam para um filhote e para um animal idoso\./);
  });

  it("nem a data nem o nome saem no pedido", () => {
    for (const who of Object.keys(PEOPLE)) {
      const text = asks(who);
      const [year, month, day] = (PEOPLE[who].nasc || "1954-03-07").split("-");
      for (const part of [who, PEOPLE[who].nasc || "-", `${day}/${month}`, `${month}-${day}`, year]) if (part !== "-") assert.ok(!text.includes(part), `${who}: ${part}`);
      assert.doesNotMatch(text, /nasc/i);
    }
  });

  it("sem a data, ou com uma que não vale, o pedido é o de sempre; a idade que a tela mandar não conta", () => {
    const today = asks("Beto");
    assert.equal(today, medInfoInstructions(cleanMedCtx({ nome: "Vitamina D", perfil: "homem", dose: "1 gota", horarios: ["08:00"] })));
    assert.doesNotMatch(today, /idade/);
    assert.equal(asks("Beto", { idade_meses: 30, nasc: "1954-03-07" }), today);
    assert.equal(taker("Ninguém"), "uma pessoa (sexo e idade não informados)");
    assert.equal(medInfoInstructions(askedMedicine({ nome: "Vitamina D", quem: "Beto", dose: "1 gota", horarios: ["08:00"] }, { Beto: { perfil: "homem", nasc: "2027-01-01" } }, TODAY)), today, "depois de hoje");
  });
});

describe("Store + Home: perfil e med_info", () => {
  it("salva perfil em people e persiste med_info no disco (com limite e resetAll preservando)", () => {
    const dir = tmp();
    const s = new Store(dir, silent);
    s.setApp({ people: { Ana: { perfil: "mulher" }, Rex: { pet: true, perfil: "cachorro" }, Bob: { perfil: "invalido" } } });
    assert.equal(s.data.app.people.Ana.perfil, "mulher");
    assert.equal(s.data.app.people.Rex.perfil, "cachorro");
    assert.equal(s.data.app.people.Bob.perfil, undefined);

    const k = medKey("Dipirona", "Ana");
    const saved = s.setMedInfo(k, { resumo: "Analgésico e antitérmico.", como_tomar: ["Com água"], nome: "Dipirona", quem: "Ana", perfil: "mulher" });
    assert.equal(saved.resumo, "Analgésico e antitérmico.");
    assert.equal(s.getMedInfo(k).resumo, "Analgésico e antitérmico.");
    assert.ok(s.allMedInfo()[k]);

    assert.throws(() => s.setMedInfo("sem-pipe", saved), { code: "invalid_format" });
    assert.throws(() => s.setMedInfo(k, {}), { code: "invalid_format" });

    s.flush({ version: false });
    const s2 = new Store(dir, silent);
    assert.equal(s2.getMedInfo(k).resumo, "Analgésico e antitérmico.");
    assert.equal(s2.data.app.people.Rex.perfil, "cachorro");

    // resetAll mantém med_info e perfil
    s2.resetAll();
    assert.equal(s2.getMedInfo(k).resumo, "Analgésico e antitérmico.");
    assert.equal(s2.deleteMedInfo(k), true);
    assert.equal(s2.deleteMedInfo(k), false);
    assert.equal(s2.getMedInfo(k), null);

    // limite MAX_MED_INFO remove os mais antigos
    for (let i = 0; i < MAX_MED_INFO + 3; i++) {
      s2.setMedInfo(`med${i}|ana`, { resumo: `Info ${i}`, em: new Date(Date.UTC(2026, 0, 1) + i * 60000).toISOString() });
    }
    assert.equal(Object.keys(s2.allMedInfo()).length, MAX_MED_INFO);
    assert.equal(s2.getMedInfo("med0|ana"), null);
    assert.ok(s2.getMedInfo(`med${MAX_MED_INFO + 2}|ana`));

    // Home.profileOf e peopleInfo expõem perfil
    const h = new Home({ ha: { ready: false, send: async () => [] }, store: s2, log: silent });
    assert.equal(h.profileOf("rex"), "cachorro");
    assert.equal(h.profileOf("ninguem"), "");
    const list = h.peopleInfo([]);
    assert.equal(list.find((p) => p.name === "Rex").perfil, "cachorro");
    assert.equal(list.find((p) => p.name === "Ana").perfil, "mulher");
  });
});

describe("AI.medInfo", () => {
  it("chama a IA configurada, devolve dados limpos e registra uso como sugestao", async () => {
    const dir = tmp();
    const usage = new AiUsage({ dir, sensor: "sensor.x", label: "CronologIA", rest: "", token: "", log: silent, enabled: () => false });
    let capturedPrompt = "";
    const ha = {
      ready: true,
      async send(msg) {
        if (msg.type === "get_states") return [{ entity_id: "ai_task.teste", state: "idle", attributes: { friendly_name: "IA Teste", supported_features: 1 } }];
        if (msg.type === "ai_task/preferences/get") return { gen_data_entity_id: "ai_task.teste" };
        if (msg.type === "call_service") {
          capturedPrompt = msg.service_data.instructions;
          return { response: { data: JSON.stringify({ resumo: "Controla convulsões.", como_tomar: ["No mesmo horário"], efeitos_colaterais: ["Sonolência"], cuidados: ["Não parar de repente"], interacoes: ["Álcool"], confere: true, aviso_dose: "" }) } };
        }
        return {};
      },
    };
    const ai = new AI({ ha, log: silent, mediaDir: dir, usage });
    const res = await ai.medInfo({ nome: "Fenobarbital", quem: "Rex", perfil: "cachorro", dose: "1 comprimido", horarios: ["08:00", "20:00"] });
    assert.equal(res.provider, "IA Teste");
    assert.equal(res.info.resumo, "Controla convulsões.");
    assert.match(capturedPrompt, /cachorro/);
    assert.doesNotMatch(capturedPrompt, /Rex/);
    assert.equal(usage.summary().hoje.chamadas, 1);
    assert.equal(usage.summary().semana.tipos.sugestao, 1);
  });

  it("falha com formato quando a IA devolve vazio ou sem conexão", async () => {
    const dir = tmp();
    const offline = new AI({ ha: { ready: false }, log: silent, mediaDir: dir });
    await assert.rejects(() => offline.medInfo({ nome: "Dipirona" }), { code: "no_ai" });

    const ha = {
      ready: true,
      async send(msg) {
        if (msg.type === "get_states") return [{ entity_id: "ai_task.teste", state: "idle", attributes: { friendly_name: "IA Teste", supported_features: 1 } }];
        if (msg.type === "ai_task/preferences/get") return {};
        return { response: { data: '{"resumo":""}' } };
      },
    };
    const ai = new AI({ ha, log: silent, mediaDir: dir });
    await assert.rejects(() => ai.medInfo({ nome: "Desconhecido" }), { code: "formato" });
  });
});

describe("agoraAtencao (contador vermelho no Agora)", () => {
  const now = new Date(2026, 11, 16, 15, 0); // 2026-12-16 15:00 (tarde)

  it("soma remédios atrasados, contas vencidas/hoje/planejadas para hoje, rotinas atrasadas e manutenções vencidas", () => {
    const n = nowAttention({
      now,
      meds: [
        { state: "atrasado", taken: null }, // +1
        { state: "agora", taken: null },
        { state: "tomado", taken: { at: "2026-12-16T08:00:00Z" } },
      ],
      bills: [
        { paid: false, overdue: true, due: "2026-12-10" }, // +1
        { paid: false, overdue: false, due: "2026-12-16" }, // +1 (vence hoje)
        { paid: false, overdue: false, due: "2026-12-20", plan: "2026-12-16" }, // +1 (pagar hoje)
        { paid: false, overdue: false, due: "2026-12-20" }, // futura: não conta
        { paid: true, overdue: false, due: "2026-12-16" }, // paga: não conta
      ],
      routines: [
        { done: null, yesterday: true }, // +1
        { done: null, period: "manha" }, // +1 (manhã já passou às 15h)
        { done: null, period: "tarde" }, // ainda na hora: não conta
        { done: { at: "2026-12-16T10:00:00Z" }, yesterday: true }, // feita: não conta
      ],
      maint: [
        { state: "vencida" }, // +1
        { state: "proxima" },
      ],
    });
    assert.equal(n, 7);
  });

  it("nas férias ignora rotinas e manutenções mas mantém remédios e contas", () => {
    const n = nowAttention({
      now,
      away: true,
      meds: [{ state: "atrasado" }],
      bills: [{ paid: false, overdue: true, due: "2026-12-15" }],
      routines: [{ done: null, yesterday: true }],
      maint: [{ state: "vencida" }],
    });
    assert.equal(n, 2);
  });

  it("retorna 0 quando nada precisa de atenção", () => {
    assert.equal(nowAttention({ now }), 0);
  });
});

describe("frontend/src/medinfo-ui", () => {
  it("as opções de perfil da pessoa e do pet", () => {
    assert.equal(profileOpts(false), PERSON_PROFILE);
    assert.equal(profileOpts(true), PET_PROFILE);
  });

  it("executa busca, salvamento, remoção, erros e renderização completa no MedInfoMixin", async () => {
    const calls = [];
    let failFetch = false;
    let failSave = false;
    let failDelete = false;
    const INFO_WARN = {
      resumo: "Controla convulsões.",
      como_tomar: ["No mesmo horário"],
      efeitos_colaterais: ["Sonolência"],
      cuidados: ["Não suspender de repente"],
      interacoes: ["Álcool"],
      confere: false,
      aviso_dose: "Confira a dose com o veterinário.",
      em: "2026-12-16T10:00:00Z",
    };
    class Base {
      constructor() {
        this._medInfo = {};
        this._medBusy = false;
        this._medErr = "";
        this._now = Date.parse("2026-12-16T12:00:00Z");
        this._sheet = "form";
        this._aiFlag = true;
        this._people = [{ name: "Ana", pet: false, perfil: null }, { name: "Rex", pet: true, perfil: "cachorro" }];
        this._manual = {};
        this._form = { kind: "remedio", mode: "add", title: "Dipirona", who: "Ana", dose: "1 cp", times: ["08:00", "20:00"], freq: "diario", perfil: "mulher", notes: "", medInfo: null };
        this.api = {
          async medInfoFetch(p) {
            calls.push(["fetch", p]);
            if (failFetch) throw new Error("sem rede");
            return { key: medInfoKey(p.nome, p.quem), info: { ...INFO_WARN, perfil: p.perfil || "" } };
          },
          async medInfoSave(p) {
            calls.push(["save", p]);
            if (failSave) throw new Error("erro salvar");
            return { key: medInfoKey(p.nome, p.quem), info: p.info };
          },
          async medInfoDelete(p) {
            calls.push(["delete", p]);
            if (failDelete) throw new Error("erro apagar");
            return { ok: true };
          },
        };
      }
      _ix() { return { people: this._people, catalog: [{ kind: "remedio", summary: "Dipirona", who: "Ana", time: "08:00" }, { kind: "remedio", summary: "Dipirona", who: "Ana", time: "20:00" }] }; }
      _app(k) { return k === "people" ? this._manual : {}; }
      _aiOn() { return this._aiFlag; }
      _setForm(ch) { this._form = { ...this._form, ...ch }; }
      async _saveAppPrefs(ch) {
        calls.push(["prefs", ch]);
        if (ch.people) this._manual = ch.people;
      }
      _showToast(m) { calls.push(["toast", m]); }
      _haptic() {}
      _refuse(c) { calls.push(["recusar", c]); }
      requestUpdate() {}
    }
    const M = MedInfoMixin(Base);
    const app = new M();

    // _personMeta e _savePersonProfile (sem who, igual, limpar, mudar)
    assert.deepEqual(app._personMeta(""), { pet: false, perfil: "" });
    assert.deepEqual(app._personMeta("Rex"), { pet: true, perfil: "cachorro" });
    await app._savePersonProfile("", "mulher");
    await app._savePersonProfile("Ana", "");
    await app._savePersonProfile("Ana", "mulher");
    await app._savePersonProfile("Ana", "mulher"); // igual: não grava de novo
    await app._savePersonProfile("Ana", ""); // limpa perfil

    // formulário: sem nome recusa; sem chips de perfil nem linha repetitiva; busca ok; erro; salvar falha silenciosamente
    app._form.title = "  ";
    assert.doesNotMatch(text(app._renderMedInfoForm(app._form)), /Perfil de quem toma|1x por dia/);
    await app._fetchMedInfoForForm();
    assert.ok(calls.some(([k, v]) => k === "recusar" && v === "title"));

    app._form = { ...app._form, title: "Dipirona", freq: "intervalo", interval: 3, perfil: "mulher" };
    await click(app._renderMedInfoForm(app._form), "Buscar com a IA");
    assert.equal(app._form.medInfo.resumo, "Controla convulsões.");
    assert.equal(calls.filter(([k]) => k === "fetch").at(-1)[1].frequencia, "A cada 3 dias");
    // Na unidade escolhida (o Outro da frequência)
    app._form = { ...app._form, interval: "1", intervalU: "meses" };
    await app._fetchMedInfoForForm();
    assert.equal(calls.filter(([k]) => k === "fetch").at(-1)[1].frequencia, "A cada 1 mês");

    // renderização com resultado (alerta confere=false, Atualizar e Apagar)
    const vFormRes = app._renderMedInfoForm(app._form);
    assert.match(text(vFormRes), /Confira a dose com o veterinário/);
    assert.match(text(vFormRes), /Como tomar/);
    assert.match(text(vFormRes), /Efeitos colaterais/);
    assert.match(text(vFormRes), /Cuidados/);
    assert.match(text(vFormRes), /Não misturar com/);
    await app._saveMedInfoFromForm(app._form);
    assert.ok(calls.some(([k]) => k === "save"));
    assert.equal(app._medInfoOf("Dipirona", "Ana").resumo, "Controla convulsões.");

    // modo edit: busca já salva no _medInfo; apagar no form chama delete
    app._form.mode = "edit";
    await click(app._renderMedInfoForm(app._form), "Atualizar com a IA");
    click(app._renderMedInfoForm(app._form), "Apagar informações médicas");
    assert.equal(app._form.medInfo, null);

    // _saveMedInfoFromForm: não-remedio ignorado; erro no save não quebra
    await app._saveMedInfoFromForm({ kind: "rotina" });
    failSave = true;
    await app._saveMedInfoFromForm({ kind: "remedio", title: "Dipirona", medInfoFor: "Dipirona", medInfoWho: "Ana", who: "Ana", perfil: "mulher", medInfo: INFO_WARN });
    failSave = false;

    // erro no fetch do form e no delete
    failFetch = true;
    await app._fetchMedInfoForForm();
    assert.equal(app._form.medErr, "sem rede");
    assert.match(text(app._renderMedInfoForm(app._form)), /sem rede/);
    failDelete = true;
    await app._deleteMedInfo("Dipirona", "Ana");
    assert.ok(calls.some(([k, m]) => k === "toast" && /Não consegui apagar/.test(m)));
    failDelete = false;
    failFetch = false;

    // ficha do evento: somente leitura (sem info não mostra nada; com info exibe só o conteúdo sem Buscar/Apagar/Perfil)
    app._medInfo = {};
    app._form = { ev: null };
    const evPet = { summary: "Fenobarbital", kind: { kind: "remedio", who: "Rex", dose: "1 cp", notes: "com comida" }, rrule: "FREQ=DAILY", start: new Date(2026, 11, 16, 8, 0), allDay: false };
    assert.deepEqual(app._medSchedulesOf(evPet), ["08:00"]);
    assert.equal(render(app._renderMedInfoSection(evPet)).html, "");
    await app._fetchMedInfoForEvent(evPet);
    assert.equal(app._medInfoOf("Fenobarbital", "Rex").resumo, "Controla convulsões.");
    const vEvFull = app._renderMedInfoSection(evPet);
    assert.match(text(vEvFull), /Como dar/);
    assert.match(text(vEvFull), /veterinário/);
    assert.doesNotMatch(text(vEvFull), /Buscar com a IA|Atualizar com a IA|Perfil de quem toma/);
    await app._deleteMedInfo("Fenobarbital", "Rex");
    assert.equal(app._medInfoOf("Fenobarbital", "Rex"), null);

    // IA desligada sem info salva -> não renderiza
    const evAnon = { summary: "Vitamina", kind: { kind: "remedio", who: "", dose: "" }, start: new Date(2026, 11, 16, 8, 0), allDay: true };
    app._aiFlag = false;
    assert.equal(render(app._renderMedInfoSection(evAnon)).html, "");
    assert.equal(render(app._renderMedInfoForm({ kind: "remedio", title: "X", medInfo: null })).html, "");
  });
});

describe("frontend/src/medinfo-ui: os casos de borda", () => {
  it("sem os dados de sempre: sem kind, sem pessoa, sem horários, sem o mapa, erros sem mensagem e fora da janela", async () => {
    const calls = [];
    let failure = null;
    class Base {
      constructor() {
        this._sheet = "outra";
        this._form = null;
        this.api = {
          async medInfoFetch(p) {
            calls.push(["fetch", p]);
            if (failure) throw failure;
            return { key: medInfoKey(p.nome, p.quem), info: { resumo: "Ajuda no sono.", perfil: p.perfil || "" } };
          },
          async medInfoSave(p) { calls.push(["save", p]); return { key: medInfoKey(p.nome, p.quem), info: p.info }; },
          async medInfoDelete() { return { ok: true }; },
        };
      }
      _ix() { return { catalog: [{ kind: "remedio", summary: "Melatonina", time: "22:00" }, { kind: "remedio", summary: "Melatonina", time: "tarde" }] }; }
      _app() { return null; }
      _setForm(ch) { this._form = { ...this._form, ...ch }; }
      async _saveAppPrefs(ch) { calls.push(["prefs", ch]); throw new Error("sem gravar"); }
      _showToast(m) { calls.push(["toast", m]); }
      _haptic() {}
      _refuse(c) { calls.push(["recusar", c]); }
      requestUpdate() {}
    }
    const app = new (MedInfoMixin(Base))();
    // sem o mapa ainda; com quem toma, cai no salvo sem pessoa
    assert.equal(app._medInfoOf("Melatonina", "Beto"), null);
    app._medInfo = { [medInfoKey("Melatonina", "")]: { resumo: "Geral" } };
    assert.equal(app._medInfoOf("Melatonina", "Beto").resumo, "Geral", "a de todos, quando não há a da pessoa");
    app._medInfo = undefined;
    // sem pessoas no índice nem em Família
    assert.deepEqual(app._personMeta("Beto"), { pet: false, perfil: "" });
    // sem kind e o dia todo: só os horários válidos do catálogo
    assert.deepEqual(app._medSchedulesOf({ summary: "Melatonina", allDay: true }), ["22:00"]);
    // o perfil novo de quem não está em Família (a gravação que falha não quebra)
    await assert.rejects(app._savePersonProfile("Beto", "homem"), /sem gravar/);
    assert.deepEqual(calls.at(-1), ["prefs", { people: { Beto: { perfil: "homem" } } }]);

    // a ficha: sem kind, o perfil escolhido no formulário (um pet), sem dose, repetição nem notas
    app._form = { medPerfil: "gato" };
    await app._fetchMedInfoForEvent({ summary: "Melatonina", allDay: true });
    const request = calls.find(([k]) => k === "fetch")[1];
    assert.deepEqual([request.quem, request.dose, request.frequencia, request.perfil, request.pet, request.observacoes], ["", "", "", "gato", true, ""]);
    assert.equal(app._medInfoOf("Melatonina").resumo, "Ajuda no sono.");
    // o perfil novo de quem toma vai para Família (e a falha fica quieta)
    app._form = { medPerfil: "cachorro" };
    await app._fetchMedInfoForEvent({ summary: "Melatonina", kind: { who: "Rex" }, start: new Date(2026, 11, 16, 9, 30), allDay: false });
    await new Promise((r) => setTimeout(r, 0));
    assert.ok(calls.some(([k, v]) => k === "prefs" && v.people && v.people.Rex), "o perfil do Rex");
    // erro sem mensagem: a frase de sempre
    failure = new Error("");
    await app._fetchMedInfoForEvent({ summary: "Melatonina", kind: { who: "" } });
    assert.equal(app._medErr, "Não consegui buscar as informações.");

    // apagar sem o mapa
    app._medInfo = undefined;
    await app._deleteMedInfo("Melatonina");
    assert.deepEqual(app._medInfo, {});

    // o formulário: sem formulário, nada; fora da janela do formulário, a resposta não muda o formulário
    app._form = null;
    await app._fetchMedInfoForForm();
    failure = null;
    app._form = { title: "Melatonina", freq: "intervalo", times: "22:00", mode: "edit" };
    app._medInfo = undefined;
    await app._fetchMedInfoForForm();
    const p2 = calls.filter(([k]) => k === "fetch").at(-1)[1];
    assert.deepEqual([p2.frequencia, p2.quem, p2.dose, p2.horarios, p2.observacoes, p2.salvar], ["A cada 2 dias", "", "", [], "", true]);
    assert.equal(app._form.medInfo, undefined, "outra janela: o formulário fica como estava");
    assert.equal(app._medInfoOf("Melatonina").resumo, "Ajuda no sono.", "na edição, já salva");
    app._form = { title: "Melatonina", freq: "outra" };
    failure = new Error("");
    await app._fetchMedInfoForForm();
    assert.equal(calls.filter(([k]) => k === "fetch").at(-1)[1].frequencia, "");
    assert.equal(calls.at(-1)[1], "Não consegui buscar as informações.");
    failure = null;

    // salvar do formulário: sem formulário; sem nome e sem quem toma; o perfil da própria informação
    await app._saveMedInfoFromForm(null);
    await app._saveMedInfoFromForm({ kind: "remedio", medInfo: { resumo: "x" } });
    app._medInfo = undefined;
    await app._saveMedInfoFromForm({ kind: "remedio", title: "Melatonina", medInfoFor: "Melatonina", medInfo: { resumo: "x", perfil: "gato" } });
    assert.equal(calls.filter(([k]) => k === "save").at(-1)[1].info.perfil, "gato");
    await app._saveMedInfoFromForm({ kind: "remedio", title: "Melatonina", medInfoFor: "Melatonina", medInfo: { resumo: "x" } });
    assert.equal(calls.filter(([k]) => k === "save").at(-1)[1].info.perfil, "");
    await app._saveMedInfoFromForm({ kind: "remedio", title: "Melatonina", who: "Rex", perfil: "cachorro" });

    // o corpo: data que não é data, listas vazias, sem o aviso de dose
    const body = text(app._renderMedInfoBody({ resumo: "Ajuda no sono.", em: "ontem", como_tomar: [], confere: true, aviso_dose: "x" }, {}));
    assert.match(body, /Gerado pela IA\. Não substitui o médico/);
    assert.doesNotMatch(body, /Como tomar|Confira/);
    // a ficha: o perfil da própria informação vale mais que o de Família
    app._medInfo = { [medInfoKey("Melatonina", "")]: { resumo: "Ajuda no sono.", perfil: "gato" } };
    assert.match(text(app._renderMedInfoSection({ summary: "Melatonina" })), /veterinário/);
    app._medInfo = { [medInfoKey("Melatonina", "")]: { resumo: "Ajuda no sono." } };
    assert.match(text(app._renderMedInfoSection({ summary: "Melatonina" })), /médico/);
  });
});

describe("a busca da IA demora, e a pessoa segue", () => {
  /** O formulário aberto num remédio, com a busca à espera do `chega`. */
  const waiting = (form = {}) => {
    const answers = [];
    const said = [];
    class Base {
      _sheet = "form";
      _form = { kind: "remedio", mode: "add", title: "Dipirona", who: "Ana", dose: "", times: ["08:00"], freq: "diario", perfil: "", notes: "", medInfo: null, medBusy: false, medErr: "", ...form };
      api = { medInfoFetch: () => new Promise((resolve, reject) => answers.push({ resolve, reject })) };
      _ix() { return { people: [], catalog: [] }; }
      _app() { return null; }
      _setForm(ch) { this._form = { ...this._form, ...ch }; }
      _showToast(m) { said.push(m); }
      _haptic() {}
      requestUpdate() {}
    }
    const app = new (MedInfoMixin(Base))();
    return { app, said, asks: app._fetchMedInfoForForm(), chega: () => answers[0].resolve({ key: "dipirona|ana", info: { resumo: "Para dor e febre." } }), cai: () => answers[0].reject(new Error("sem rede")) };
  };
  const other = { kind: "remedio", mode: "add", title: "Losartana", who: "Beto", medInfo: null, medBusy: false, medErr: "" };

  it("a janela de outro remédio, aberta no meio, não recebe a informação do primeiro", async () => {
    const w = waiting();
    assert.equal(w.app._form.medBusy, true);
    w.app._form = { ...other };
    w.chega();
    await w.asks;
    assert.deepEqual(w.app._form, other);
  });
  it("nem o erro dele", async () => {
    const w = waiting();
    w.app._form = { ...other };
    w.cai();
    await w.asks;
    assert.deepEqual(w.app._form, other);
  });
  it("o nome ou a pessoa trocados na mesma janela: pede para buscar de novo", async () => {
    for (const ch of [{ title: "Losartana" }, { who: "Beto" }]) {
      const w = waiting();
      w.app._setForm(ch);
      w.chega();
      await w.asks;
      assert.deepEqual([w.app._form.medInfo, w.app._form.medBusy, w.app._form.medErr], [null, false, "O remédio mudou enquanto a IA buscava. Busque de novo."]);
      assert.deepEqual(w.said, ["O remédio mudou enquanto a IA buscava. Busque de novo."]);
    }
  });
  it("a dose ou a letra maiúscula trocadas não mudam o remédio", async () => {
    const w = waiting();
    w.app._setForm({ title: "dipirona ", dose: "1 comprimido" });
    w.chega();
    await w.asks;
    assert.equal(w.app._form.medInfo.resumo, "Para dor e febre.");
  });
});

describe("Ferramentas do CorrerIA: informacoes_medicas, resumo e cadastros", () => {
  it("expõe informações médicas salvas com filtro por remédio/quem e enriquece resumo e cadastros", async () => {
    const { Tools } = await import("../rootfs/app/ai/tools.js");
    const { TOOLS } = await import("../rootfs/app/ai/definitions.js");
    assert.ok(TOOLS.some((f) => f.nome === "informacoes_medicas" && !f.grava));
    const dir = tmp();
    const store = new Store(path.join(dir, "dados"), silent);
    try {
      const now = new Date("2026-12-17T10:00:00-03:00");
      const home = {
        index: {
          meds: [
            { key: "calendar.saude|u1|20261217T080000", summary: "Fenobarbital", time: "08:00", dose: "1 cp", who: "Rex", state: "atrasado", late_min: 120 },
            { key: "calendar.saude|u2|20261217T090000", summary: "Vitamina D", time: "09:00", dose: "1 gota", who: "Ana", state: "tomado" },
          ],
          routines: [], bills: [], maint: [],
          catalog: [
            { key: "calendar.saude|u1", kind: "remedio", summary: "Fenobarbital", time: "08:00", dose: "1 cp", who: "Rex", rrule: "FREQ=DAILY", next: "2026-12-17", cal: "calendar.saude" },
          ],
          people: [{ name: "Ana", pet: false }, { name: "Rex", pet: true }],
          checks: {},
          esquecidas: { puladas: [], esquecidas: [] },
        },
        calendars: [{ id: "calendar.saude", name: "Saúde", canCreate: true, canUpdate: true, canDelete: true }],
        rawEvents: async () => [],
        participant: () => null,
        rebuild: () => home.index,
        scoreIndex: () => ({ current: { label: "", start: "2026-12-01", end: "2026-12-31" }, next: {}, rows: [], leader: null, log_count: 0 }),
      };
      const toolDef = new Tools({
        store,
        home,
        log: silent,
        calStates: () => new Map([["calendar.saude", { entity_id: "calendar.saude", state: "off", attributes: { friendly_name: "Saúde", supported_features: 7 } }]]),
        ha: { callService: async () => ({}), rest: async () => [] },
      });

      // Sem informações salvas ainda
      const empty = await toolDef.callFn("informacoes_medicas", {}, {}, now);
      assert.match(empty.texto, /Nenhuma informação médica salva/);

      // Salva informações médicas de 2 remédios
      store.setMedInfo(medKey("Fenobarbital", "Rex"), {
        nome: "Fenobarbital",
        quem: "Rex",
        perfil: "cachorro",
        resumo: "Anticonvulsivante de uso contínuo.",
        como_tomar: ["Dar no mesmo horário"],
        efeitos_colaterais: ["Sonolência"],
        cuidados: ["Acompanhamento veterinário"],
        interacoes: ["Álcool"],
        confere: false,
        aviso_dose: "Dose acima do habitual; confirme com o veterinário.",
        em: "2026-12-17T10:00:00Z",
      });
      store.setMedInfo(medKey("Dipirona", "Ana"), {
        nome: "Dipirona",
        quem: "Ana",
        perfil: "mulher",
        resumo: "Analgésico e antitérmico.",
        efeitos_colaterais: ["Queda de pressão"],
        confere: true,
        em: "2026-12-17T10:00:00Z",
      });

      // Lista todos
      const allItems = JSON.parse((await toolDef.callFn("informacoes_medicas", {}, {}, now)).texto);
      assert.equal(allItems.remedios.length, 2);
      assert.match(allItems.nota, /médico ou veterinário/);

      // Filtra por remédio
      const hay = JSON.parse((await toolDef.callFn("informacoes_medicas", { remedio: "fenobarb" }, {}, now)).texto);
      assert.equal(hay.remedios.length, 1);
      assert.equal(hay.remedios[0].quem, "Rex");
      assert.equal(hay.remedios[0].perfil, "cachorro");
      assert.equal(hay.remedios[0].confere, false);
      assert.match(hay.remedios[0].aviso_dose, /veterinário/);

      // Filtra por pessoa
      const ana = JSON.parse((await toolDef.callFn("informacoes_medicas", { quem: "ana" }, {}, now)).texto);
      assert.equal(ana.remedios.length, 1);
      assert.equal(ana.remedios[0].remedio, "Dipirona");

      // Filtro sem resultado lista os disponíveis
      const nothingVal = await toolDef.callFn("informacoes_medicas", { remedio: "Ibuprofeno" }, {}, now);
      assert.match(nothingVal.texto, /Nenhuma informação médica encontrada/);
      assert.match(nothingVal.texto, /Fenobarbital \(Rex\)/);

      // Resumo e cadastros enriquecidos
      const res = JSON.parse((await toolDef.callFn("resumo", {}, {}, now)).texto);
      const mFeno = res.remedios_hoje.find((m) => m.nome === "Fenobarbital");
      const mVit = res.remedios_hoje.find((m) => m.nome === "Vitamina D");
      assert.equal(mFeno.tem_info_medica, true);
      assert.match(mFeno.aviso_dose, /veterinário/);
      assert.equal(mVit.tem_info_medica, undefined);

      const cad = JSON.parse((await toolDef.callFn("cadastros", {}, {}, now)).texto);
      const cPheno = cad.cadastrados.find((c) => c.nome === "Fenobarbital");
      assert.equal(cPheno.info_medica, "Anticonvulsivante de uso contínuo.");
      assert.match(cPheno.aviso_dose, /veterinário/);

      // Guardada sem dizer de quem é: para uma pessoa, diz que não tem dono; para um pet, não vem; com a da própria pessoa, vale a dela
      const call = async (name, args = {}) => (await toolDef.callFn(name, args, {}, now)).texto;
      const unowned = { resumo: "Para os ossos.", confere: false, aviso_dose: "Dose alta.", em: "2026-12-17T10:00:00Z" };
      for (const name of ["Vitamina D", "Fenobarbital", "Cálcio"]) store.setMedInfo(medKey(name), { ...unowned, nome: name, quem: "" });
      store.deleteMedInfo(medKey("Fenobarbital", "Rex"));
      home.index.catalog.push({ key: "calendar.saude|u2", kind: "remedio", summary: "Vitamina D", time: "09:00", dose: "1 gota", who: "Ana", rrule: "FREQ=DAILY", next: "2026-12-17", cal: "calendar.saude" });
      const ofAna = JSON.parse(await call("informacoes_medicas", { quem: "Ana" }));
      assert.deepEqual(ofAna.remedios.map((x) => [x.remedio, x.sem_dono, x.quem]), [["Dipirona", undefined, "Ana"], ["Vitamina D", true, undefined]], "só a do remédio que ela toma");
      assert.match(ofAna.nota, /não dizem para quem foram feitas/);
      assert.match(await call("informacoes_medicas", { quem: "Rex" }), /^Nenhuma informação médica encontrada.*Fenobarbital \(não diz para quem\)/);
      const today = JSON.parse(await call("resumo")).remedios_hoje;
      assert.deepEqual(today.map((m) => [m.nome, m.tem_info_medica, m.info_medica_sem_dono, m.aviso_dose]), [["Fenobarbital", undefined, undefined, undefined], ["Vitamina D", true, true, "Dose alta."]]);
      const listed = JSON.parse(await call("cadastros")).cadastrados;
      assert.deepEqual(listed.map((c) => [c.nome, c.info_medica, c.info_medica_sem_dono]), [["Fenobarbital", undefined, undefined], ["Vitamina D", "Para os ossos.", true]]);
      store.setMedInfo(medKey("Vitamina D", "Ana"), { resumo: "A da Ana.", nome: "Vitamina D", quem: "Ana" });
      assert.deepEqual(JSON.parse(await call("informacoes_medicas", { quem: "Ana", remedio: "Vitamina D" })).remedios.map((x) => [x.resumo, x.sem_dono]), [["A da Ana.", undefined]]);
      assert.equal(JSON.parse(await call("resumo")).remedios_hoje[1].info_medica_sem_dono, undefined);
    } finally {
      if (typeof store.flush === "function") store.flush();
      fs.rmSync(dir, { recursive: true, force: true });
    }
  });
});

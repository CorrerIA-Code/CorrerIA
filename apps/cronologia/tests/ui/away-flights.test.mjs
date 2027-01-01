// tests/ui: os dias fora e os voos (frontend/src/screens/family/away.js): o cartão do Agora, a chave e as datas em Pessoas e férias, a janela Dias
// fora, os voos acompanhados e a chave da AirLabs nas Integrações; o que é guardado e o que a pessoa lê quando algo falha. Uma casa inventada.
import { at } from "../helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, controls, labels, fakeApi, hostOf } from "../_lit.mjs";
import { AwayMixin } from "../../frontend/src/screens/family/away.js";

const NOW = at(2026, 11, 18, 10).getTime();
const FLIGHT = { id: "v1", codigo: "LA3021", data: "2026-11-20", nota: "Ida", status: { situacao: "scheduled", situacao_txt: "Programado", origem: "TST", destino: "EXM", partida_prev: "2026-11-20 14:30", chegada_est: "2026-11-20 16:05", terminal_partida: "2", portao_partida: "14", atraso_min: 0 } };
const state = (more = {}) => ({ tem_chave: true, cota: { usadas: 12, limite: 1000, restam: 988 }, voos: [FLIGHT], ...more });

class Screen extends hostOf(AwayMixin) {
  constructor(responses = {}, away = null, flights = null) {
    super(fakeApi(responses));
    this._now = NOW;
    if (away) this._app_.away = away;
    this._voos = flights;
    this.recusados = [];
  }
  _manages() {
    return !this.visita;
  }
  _renderSuitcaseOutside() {
    return "";
  }
  _renderTripDocs() {
    return "";
  }
  _didNotArrive(_id, _head, sentence, again) {
    this.tenta = again;
    return sentence;
  }
}
const OUT_MARK = { from: "2026-11-16", to: "2026-11-20" };
/** Escolhe um dia num campo de data, pelo nome dele. */
const chooseDay = (view, name, value) => controls(view).find((c) => c.tag === "date-pick" && c.attrs.includes(`label="${name}"`)).on.pick({ detail: { value } });

describe("o cartão do Agora", () => {
  const card = (away) => text(new Screen({}, away)._renderAwayBanner());
  it("em que dia está, até quando, e o que pausou; no último dia, diz", () => {
    assert.match(card(OUT_MARK), /^Ninguém em casa até .* Dia 3 de 5 Rotinas, tarefas e manutenção pausadas Encerrar$/);
    assert.match(card({ ...OUT_MARK, ferias: true }), /^De férias .* Encerrar férias$/);
    assert.match(card({ from: "2026-11-16", to: "2026-11-18" }), /Último dia/);
    assert.match(render(new Screen({}, OUT_MARK)._renderAwayBanner()).html, /aria-valuenow="3".*style="width:60%"/s);
  });
  it("o que ficou em dois dias, porque o calendário não deixou tirar: diz qual apagar, só a quem vê o calendário", () => {
    const t = new Screen({}, OUT_MARK);
    t._index_ = { ferias_sobras: [{ cal: "calendar.familia", nome: "Trocar o filtro", sai: "2026-11-17", fica: "2026-11-21" }] };
    t._ix = () => t._index_;
    t._cal = (id) => ({ id, name: "Família" });
    t._visible = () => [{ id: "calendar.familia" }];
    const said = t._renderAwayLeft().map(text).join(" ");
    assert.match(said, /Trocar o filtro ficou em dois dias/);
    assert.match(said, /17 nov e 21 nov · Família/);
    assert.match(said, /O CronologIA continua tentando\. .*apague o de 17 nov no próprio calendário/);
    // sem certeza de qual é o do módulo: ele não apaga, e a tela não diz que continua tentando
    const inDoubt = (duvida) => {
      t._index_.ferias_sobras[0].duvida = duvida;
      return t._renderAwayLeft().map(text).join(" ");
    };
    assert.match(inDoubt("dois"), /ficou em dois dias 17 nov e 21 nov · Família .* não apaga nenhum\. .* apague o que sobra\. O dia certo é 21 nov\./);
    assert.match(inDoubt("um"), /ficou em 17 nov O dia certo é 21 nov · Família .* qual compromisso de 17 nov é o dele, e não mexe em nenhum\. .* mude o certo para 21 nov/);
    for (const d of ["dois", "um"]) assert.doesNotMatch(inDoubt(d), /continua tentando/);
    t._visible = () => [{ id: "calendar.outro" }];
    assert.deepEqual(t._renderAwayLeft(), []);
    t._index_ = {};
    assert.deepEqual(t._renderAwayLeft(), []);
  });
  it("marcado para depois: a partir de quando e por quanto tempo; o que já passou não aparece", () => {
    assert.match(card({ from: "2026-11-25", to: "2026-11-28" }), /^Ninguém em casa a partir de a partir de .* 4 dias, até .* Cancelar$/);
    assert.match(card({ from: "2026-11-25", to: "2026-11-28", ferias: true }), /^Férias marcadas .* Cancelar férias$/);
    assert.equal(card({ from: "2026-11-01", to: "2026-11-17" }), "");
    assert.equal(card(null), "");
  });
  it("Encerrar tira os dias fora", () => {
    const t = new Screen({}, OUT_MARK);
    click(t._renderAwayBanner(), "Encerrar");
    assert.deepEqual(t.prefs, [{ away: null }]);
  });
  it("os voos: a rota com as horas, o portão, o atraso em destaque e o que ainda não tem dados", () => {
    const src = (status, more) => text(new Screen({}, OUT_MARK, state({ voos: [{ ...FLIGHT, status }], ...more }))._renderFlightsBanner());
    assert.match(src(FLIGHT.status), /^LA3021 Ida Programado 20 nov TST 14:30 EXM 16:05 Terminal 2 Portão 14$/);
    assert.match(src({ ...FLIGHT.status, atraso_min: 25 }), /Atrasado 25 min/);
    assert.match(src({ situacao: "active", situacao_txt: "Em voo", partida_est: "2026-11-20 14:40" }), /Em voo 20 nov 14:40$/);
    assert.match(src({ situacao: "cancelled", situacao_txt: "Cancelado" }), /Cancelado 20 nov Cancelado$/);
    assert.match(src(null), /Atualiza sozinho na véspera e no dia do voo$/);
    assert.match(src(null, { tem_chave: false }), /Configure a AirLabs em Integrações para acompanhar$/);
  });
});

describe("Pessoas e férias › Ninguém em casa", () => {
  it("ligar põe cinco dias a partir de hoje; desligar tira", () => {
    const t = new Screen();
    const key = (checked) => fire(t._renderAwayOptions(), "Ninguém em casa", "change", { target: { checked } });
    key(true);
    assert.deepEqual(t.prefs, [{ away: { from: "2026-11-18", to: "2026-11-22" } }]);
    assert.match(text(t._renderAwayOptions("tela")), /^Dias fora .*As rotinas e as manutenções voltam em 23 nov\./);
    key(false);
    assert.deepEqual(t.prefs[1], { away: null });
    assert.doesNotMatch(text(t._renderAwayOptions(false)), /De férias/);
  });
  it("o Até nunca fica antes do De; a chave De férias muda só o nome", () => {
    const t = new Screen({}, OUT_MARK);
    chooseDay(t._renderAwayOptions(), "De", "2026-11-25");
    chooseDay(t._renderAwayOptions(), "Até", "2026-11-30");
    chooseDay(t._renderAwayOptions(), "Até", "");
    assert.deepEqual(t.prefs.map((p) => p.away), [{ from: "2026-11-25", to: "2026-11-25" }, { from: "2026-11-25", to: "2026-11-30" }]);
    fire(t._renderAwayOptions(), "De férias", "change", { target: { checked: true } });
    assert.deepEqual(t.prefs[2].away, { from: "2026-11-25", to: "2026-11-30", ferias: true });
    chooseDay(t._renderAwayOptions(), "Até", "2026-12-02");
    assert.deepEqual(t.prefs[3].away, { from: "2026-11-25", to: "2026-12-02", ferias: true }, "mudar as datas não desliga o De férias");
  });
  it("sem dias fora, os voos acompanhados continuam à vista", () => {
    assert.match(text(new Screen({}, null, state())._renderAwayOptions()), /Voos acompanhados Atualizar LA3021/);
  });
});

describe("a janela Dias fora", () => {
  it("abre com cinco dias, ou com os que já havia e o Tirar; salvar guarda e diz", async () => {
    const t = new Screen();
    t._openOutside();
    assert.deepEqual(t._form, { from: "2026-11-18", to: "2026-11-22", tinha: false });
    assert.deepEqual(labels(t._renderOutsideSheet()), ["Fechar", "Salvar"]);
    chooseDay(t._renderOutsideSheet(), "De", "2026-11-26");
    chooseDay(t._renderOutsideSheet(), "Até", "2026-11-20");
    assert.deepEqual([t._form.from, t._form.to], ["2026-11-26", "2026-11-26"]);
    await click(t._renderOutsideSheet(), "Salvar");
    assert.deepEqual([t.prefs, t._sheet, t.toasts], [[{ away: { from: "2026-11-26", to: "2026-11-26" } }], null, ["Dias fora salvos"]]);
    const vacation = new Screen({}, { from: "2026-11-16", to: "2026-11-20", ferias: true });
    vacation._openOutside();
    await click(vacation._renderOutsideSheet(), "Salvar");
    assert.deepEqual(vacation.prefs, [{ away: { from: "2026-11-16", to: "2026-11-20", ferias: true } }], "nem salvar esta janela");
    t._openOutside();
    await click(t._renderOutsideSheet(), "Tirar os dias fora");
    assert.deepEqual([t.prefs[1], t.toasts[1]], [{ away: null }, "Dias fora tirados"]);
  });
  it("não guardou: a janela continua aberta", async () => {
    const t = new Screen();
    t._saveAppPrefs = async () => false;
    t._openOutside();
    await click(t._renderOutsideSheet(), "Salvar");
    assert.deepEqual([t._sheet, t.toasts], ["fora", []]);
  });
});

describe("os voos acompanhados", () => {
  it("cada um com a rota, a hora, o portão e o atraso; atualizar um ou todos, e apagar", async () => {
    const t = new Screen({ voosAtualizar: state(), voosRemover: state({ voos: [] }) }, OUT_MARK, state({ voos: [{ ...FLIGHT, status: { ...FLIGHT.status, atraso_min: 40 } }] }));
    assert.match(text(t._renderFlightsBox()), /LA3021 TST → EXM Ida · 20 nov · Programado · 14:30 · Terminal 2 · Portão 14 Atrasado 40 min$/);
    const goes = click(t._renderFlightsBox(), "Atualizar");
    assert.match(render(t._renderFlightsBox()).html, /aria-label="Apagar voo LA3021" disabled/, "enquanto pergunta, os botões esperam");
    await goes;
    await click(t._renderFlightsBox(), "Atualizar voo LA3021");
    await click(t._renderFlightsBox(), "Apagar voo LA3021");
    assert.deepEqual(t.api.calls, [["voosAtualizar", ""], ["voosAtualizar", "v1"], ["voosRemover", "v1"]]);
    assert.deepEqual(t.toasts, ["Voos atualizados.", "Voos atualizados.", "Voo apagado."]);
    assert.match(text(t._renderFlightsBox()), /Nenhum voo acompanhado\. Toque em Adicionar e escolha Voo\./);
  });
  it("sem a chave, só apagar, e onde ligar; o que falhou é dito, e a lista fica", async () => {
    const t = new Screen({ voosAtualizar: new Error("O limite acabou."), voosRemover: new Error("Esse voo já saiu.") }, OUT_MARK, state({ tem_chave: false, voos: [{ ...FLIGHT, status: null }] }));
    assert.deepEqual(labels(t._renderFlightsBox()), ["Apagar voo LA3021"]);
    assert.match(text(t._renderFlightsBox()), /Aguardando dados do voo .*ligue Voos \(AirLabs\) em Mais › Configurações › Integrações\./);
    await t._refreshFlights();
    await t._removeFlight("v1");
    assert.deepEqual([t.toasts, t._voosBusy, t._voos.voos.length], [["O limite acabou.", "Esse voo já saiu."], false, 1]);
  });
  it("o formulário do voo: sem o código, o campo fica vermelho; o que falhou não fecha; Adicionar e abrir outro abre limpo", async () => {
    const t = new Screen({ voosAdicionar: new Error("Informe a data do voo.") });
    t._openPerson = (o) => t._openSheet("pessoa", o);
    t._openOther = (opens) => opens();
    t._openFlightForm({ date: at(2026, 11, 20, 0) });
    assert.deepEqual(t._form, { fromAvisos: true, aba: "voo", date: "2026-11-20" });
    await t._saveFlightForm();
    assert.deepEqual([t.recusados, t.api.calls], [["codigo"], []]);
    t._setForm({ codigo: " la3021 ", nota: " Ida " });
    await t._saveFlightForm();
    assert.deepEqual([t._sheet, t._form.saving, t.toasts.at(-1)], ["pessoa", false, "Informe a data do voo."]);
    t.api = fakeApi({ voosAdicionar: state() });
    await t._saveFlightForm(true);
    assert.deepEqual(t.api.calls, [["voosAdicionar", { codigo: "la3021", data: "2026-11-20", nota: "Ida" }]]);
    assert.deepEqual([t._sheet, t._form.codigo], ["pessoa", undefined]);
  });
});

describe("a chave da AirLabs", () => {
  it("salvar guarda e testa; o uso do mês aparece, com aviso perto do fim", async () => {
    const t = new Screen({ voosChave: state({ cota: null }), voosTestar: { ok: true, msg: "Pronta.", cota: { usadas: 950, limite: 1000, restam: 50 } } });
    fire(t._renderAirLabsPanel(), "", "input", { target: { value: " inventada " } });
    await click(t._renderAirLabsPanel(), "Salvar e testar");
    assert.deepEqual(t.api.calls, [["voosChave", "inventada"], ["voosTestar"]]);
    assert.deepEqual([t.toasts, t._airlabsKey], [["Chave da AirLabs salva e testada."], ""]);
    assert.match(text(t._renderAirLabsPanel()), /Pronta\. Usado neste mês 950 de 1\.000 consultas restam 50 Chave Guardada/);
    assert.match(render(t._renderAirLabsPanel()).html, /class="airlabs-quota error"/);
    t._voos = state({ cota: { usadas: 700, limite: 1000 } });
    assert.match(render(t._renderAirLabsPanel()).html, /class="airlabs-quota notice"/);
  });
  it("Testar e Apagar; o que falhou é dito e os botões voltam", async () => {
    const t = new Screen({ voosTestar: { ok: false, msg: "A AirLabs recusou a chave." }, voosChave: state({ tem_chave: false, cota: null }) }, null, state());
    await click(t._renderAirLabsPanel(), "Testar");
    assert.match(text(t._renderAirLabsPanel()), /A AirLabs recusou a chave\./);
    await click(t._renderAirLabsPanel(), "Apagar");
    assert.deepEqual([t.api.calls.at(-1), t.toasts.at(-1), t._airlabsMsg], [["voosChave", null], "Chave da AirLabs apagada.", ""]);
    const f = new Screen({ voosTestar: new Error("Sem rede."), voosChave: new Error("O disco está cheio.") }, null, state());
    await f._testAirLabs();
    await f._deleteAirLabs();
    f._airlabsKey = "x";
    await f._saveAirLabsKey();
    assert.deepEqual([f.toasts, f._airlabsBusy], [["Sem rede.", "Não consegui apagar: O disco está cheio.", "Não consegui salvar: O disco está cheio."], false]);
  });
  it("quem não administra vê o uso e o Testar; sem resposta do app, o motivo; e o que já tinha chegado fica", async () => {
    const t = new Screen({ voosTestar: { ok: true } }, null, state());
    t.visita = true;
    assert.deepEqual(labels(t._renderAirLabsPanel()), ["Testar"]);
    await click(t._renderAirLabsPanel(), "Testar");
    assert.deepEqual(t.toasts, ["AirLabs pronta."]);
    const f = new Screen({ voosEstado: new Error("502") });
    await f._loadFlights();
    assert.equal(text(f._renderAirLabsPanel()), "O CronologIA não respondeu.");
    f.api = fakeApi({ voosEstado: state() });
    await f.tenta();
    assert.match(text(f._renderAirLabsPanel()), /12 de 1\.000 consultas/);
    f.api = fakeApi({ voosEstado: new Error("502") });
    await f._loadFlights();
    assert.match(text(f._renderAirLabsPanel()), /12 de 1\.000 consultas/);
  });
});

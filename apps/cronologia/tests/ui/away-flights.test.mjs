// tests/ui: os dias fora e os voos (frontend/src/screens/family/away.js): o cartão do Agora, a chave e as datas em Pessoas e férias, a janela Dias
// fora, os voos acompanhados e a chave da AirLabs nas Integrações; o que é guardado e o que a pessoa lê quando algo falha. Uma casa inventada.
import { at } from "../helpers.mjs";
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { render, text, click, fire, controls, labels, fakeApi, hostOf } from "../_lit.mjs";
import { AwayMixin } from "../../frontend/src/screens/family/away.js";

const NOW = at(2026, 11, 18, 10).getTime();
const VOO = { id: "v1", codigo: "LA3021", data: "2026-11-20", nota: "Ida", status: { situacao: "scheduled", situacao_txt: "Programado", origem: "TST", destino: "EXM", partida_prev: "2026-11-20 14:30", chegada_est: "2026-11-20 16:05", terminal_partida: "2", portao_partida: "14", atraso_min: 0 } };
const estado = (mais = {}) => ({ tem_chave: true, cota: { usadas: 12, limite: 1000, restam: 988 }, voos: [VOO], ...mais });

class Tela extends hostOf(AwayMixin) {
  constructor(respostas = {}, away = null, voos = null) {
    super(fakeApi(respostas));
    this._now = NOW;
    if (away) this._app_.away = away;
    this._voos = voos;
    this.recusados = [];
  }
  _administra() {
    return !this.visita;
  }
  _renderMalaFora() {
    return "";
  }
  _renderDocsViagem() {
    return "";
  }
  _naoChegou(_id, _head, frase, deNovo) {
    this.tenta = deNovo;
    return frase;
  }
}
const FORA = { from: "2026-11-16", to: "2026-11-20" };
/** Escolhe um dia num campo de data, pelo nome dele. */
const escolheDia = (view, nome, value) => controls(view).find((c) => c.tag === "date-pick" && c.attrs.includes(`label="${nome}"`)).on.pick({ detail: { value } });

describe("o cartão do Agora", () => {
  const cartao = (away) => text(new Tela({}, away)._renderAwayBanner());
  it("em que dia está, até quando, e o que pausou; no último dia, diz", () => {
    assert.match(cartao(FORA), /^Ninguém em casa até .* Dia 3 de 5 Rotinas, tarefas e manutenção pausadas Encerrar$/);
    assert.match(cartao({ ...FORA, ferias: true }), /^De férias .* Encerrar férias$/);
    assert.match(cartao({ from: "2026-11-16", to: "2026-11-18" }), /Último dia/);
    assert.match(render(new Tela({}, FORA)._renderAwayBanner()).html, /aria-valuenow="3".*style="width:60%"/s);
  });
  it("marcado para depois: a partir de quando e por quanto tempo; o que já passou não aparece", () => {
    assert.match(cartao({ from: "2026-11-25", to: "2026-11-28" }), /^Ninguém em casa a partir de a partir de .* 4 dias, até .* Cancelar$/);
    assert.match(cartao({ from: "2026-11-25", to: "2026-11-28", ferias: true }), /^Férias marcadas .* Cancelar férias$/);
    assert.equal(cartao({ from: "2026-11-01", to: "2026-11-17" }), "");
    assert.equal(cartao(null), "");
  });
  it("Encerrar tira os dias fora", () => {
    const t = new Tela({}, FORA);
    click(t._renderAwayBanner(), "Encerrar");
    assert.deepEqual(t.prefs, [{ away: null }]);
  });
  it("os voos: a rota com as horas, o portão, o atraso em destaque e o que ainda não tem dados", () => {
    const de = (status, mais) => text(new Tela({}, FORA, estado({ voos: [{ ...VOO, status }], ...mais }))._renderVoosBanner());
    assert.match(de(VOO.status), /^LA3021 Ida Programado 20 nov TST 14:30 EXM 16:05 Terminal 2 Portão 14$/);
    assert.match(de({ ...VOO.status, atraso_min: 25 }), /Atrasado 25 min/);
    assert.match(de({ situacao: "active", situacao_txt: "Em voo", partida_est: "2026-11-20 14:40" }), /Em voo 20 nov 14:40$/);
    assert.match(de({ situacao: "cancelled", situacao_txt: "Cancelado" }), /Cancelado 20 nov Cancelado$/);
    assert.match(de(null), /Atualiza sozinho na véspera e no dia do voo$/);
    assert.match(de(null, { tem_chave: false }), /Configure a AirLabs em Integrações para acompanhar$/);
  });
});

describe("Pessoas e férias › Ninguém em casa", () => {
  it("ligar põe cinco dias a partir de hoje; desligar tira", () => {
    const t = new Tela();
    const chave = (checked) => fire(t._renderAwayOptions(), "Ninguém em casa", "change", { target: { checked } });
    chave(true);
    assert.deepEqual(t.prefs, [{ away: { from: "2026-11-18", to: "2026-11-22" } }]);
    assert.match(text(t._renderAwayOptions("tela")), /^Dias fora .*As rotinas e as manutenções voltam em 23 nov\./);
    chave(false);
    assert.deepEqual(t.prefs[1], { away: null });
    assert.doesNotMatch(text(t._renderAwayOptions(false)), /De férias/);
  });
  it("o Até nunca fica antes do De; a chave De férias muda só o nome", () => {
    const t = new Tela({}, FORA);
    escolheDia(t._renderAwayOptions(), "De", "2026-11-25");
    escolheDia(t._renderAwayOptions(), "Até", "2026-11-30");
    escolheDia(t._renderAwayOptions(), "Até", "");
    assert.deepEqual(t.prefs.map((p) => p.away), [{ from: "2026-11-25", to: "2026-11-25" }, { from: "2026-11-25", to: "2026-11-30" }]);
    fire(t._renderAwayOptions(), "De férias", "change", { target: { checked: true } });
    assert.deepEqual(t.prefs[2].away, { from: "2026-11-25", to: "2026-11-30", ferias: true });
  });
  it("sem dias fora, os voos acompanhados continuam à vista", () => {
    assert.match(text(new Tela({}, null, estado())._renderAwayOptions()), /Voos acompanhados Atualizar LA3021/);
  });
});

describe("a janela Dias fora", () => {
  it("abre com cinco dias, ou com os que já havia e o Tirar; salvar guarda e diz", async () => {
    const t = new Tela();
    t._openFora();
    assert.deepEqual(t._form, { from: "2026-11-18", to: "2026-11-22", tinha: false });
    assert.deepEqual(labels(t._renderForaSheet()), ["Fechar", "Salvar"]);
    escolheDia(t._renderForaSheet(), "De", "2026-11-26");
    escolheDia(t._renderForaSheet(), "Até", "2026-11-20");
    assert.deepEqual([t._form.from, t._form.to], ["2026-11-26", "2026-11-26"]);
    await click(t._renderForaSheet(), "Salvar");
    assert.deepEqual([t.prefs, t._sheet, t.toasts], [[{ away: { from: "2026-11-26", to: "2026-11-26" } }], null, ["Dias fora salvos"]]);
    t._openFora();
    await click(t._renderForaSheet(), "Tirar os dias fora");
    assert.deepEqual([t.prefs[1], t.toasts[1]], [{ away: null }, "Dias fora tirados"]);
  });
  it("não guardou: a janela continua aberta", async () => {
    const t = new Tela();
    t._saveAppPrefs = async () => false;
    t._openFora();
    await click(t._renderForaSheet(), "Salvar");
    assert.deepEqual([t._sheet, t.toasts], ["fora", []]);
  });
});

describe("os voos acompanhados", () => {
  it("cada um com a rota, a hora, o portão e o atraso; atualizar um ou todos, e apagar", async () => {
    const t = new Tela({ voosAtualizar: estado(), voosRemover: estado({ voos: [] }) }, FORA, estado({ voos: [{ ...VOO, status: { ...VOO.status, atraso_min: 40 } }] }));
    assert.match(text(t._renderVoosBox()), /LA3021 TST → EXM Ida · 20 nov · Programado · 14:30 · Terminal 2 · Portão 14 Atrasado 40 min$/);
    const vai = click(t._renderVoosBox(), "Atualizar");
    assert.match(render(t._renderVoosBox()).html, /aria-label="Apagar voo LA3021" disabled/, "enquanto pergunta, os botões esperam");
    await vai;
    await click(t._renderVoosBox(), "Atualizar voo LA3021");
    await click(t._renderVoosBox(), "Apagar voo LA3021");
    assert.deepEqual(t.api.calls, [["voosAtualizar", ""], ["voosAtualizar", "v1"], ["voosRemover", "v1"]]);
    assert.deepEqual(t.toasts, ["Voos atualizados.", "Voos atualizados.", "Voo apagado."]);
    assert.match(text(t._renderVoosBox()), /Nenhum voo acompanhado\. Toque em Adicionar e escolha Voo\./);
  });
  it("sem a chave, só apagar, e onde ligar; o que falhou é dito, e a lista fica", async () => {
    const t = new Tela({ voosAtualizar: new Error("O limite acabou."), voosRemover: new Error("Esse voo já saiu.") }, FORA, estado({ tem_chave: false, voos: [{ ...VOO, status: null }] }));
    assert.deepEqual(labels(t._renderVoosBox()), ["Apagar voo LA3021"]);
    assert.match(text(t._renderVoosBox()), /Aguardando dados do voo .*ligue Voos \(AirLabs\) em Mais › Configurações › Integrações\./);
    await t._atualizarVoos();
    await t._removerVoo("v1");
    assert.deepEqual([t.toasts, t._voosBusy, t._voos.voos.length], [["O limite acabou.", "Esse voo já saiu."], false, 1]);
  });
  it("o formulário do voo: sem o código, o campo fica vermelho; o que falhou não fecha; Adicionar e abrir outro abre limpo", async () => {
    const t = new Tela({ voosAdicionar: new Error("Informe a data do voo.") });
    t._openPessoa = (o) => t._openSheet("pessoa", o);
    t._abrirOutro = (abre) => abre();
    t._openVooForm({ date: at(2026, 11, 20, 0) });
    assert.deepEqual(t._form, { fromAvisos: true, aba: "voo", date: "2026-11-20" });
    await t._saveVooForm();
    assert.deepEqual([t.recusados, t.api.calls], [["codigo"], []]);
    t._setForm({ codigo: " la3021 ", nota: " Ida " });
    await t._saveVooForm();
    assert.deepEqual([t._sheet, t._form.saving, t.toasts.at(-1)], ["pessoa", false, "Informe a data do voo."]);
    t.api = fakeApi({ voosAdicionar: estado() });
    await t._saveVooForm(true);
    assert.deepEqual(t.api.calls, [["voosAdicionar", { codigo: "la3021", data: "2026-11-20", nota: "Ida" }]]);
    assert.deepEqual([t._sheet, t._form.codigo], ["pessoa", undefined]);
  });
});

describe("a chave da AirLabs", () => {
  it("salvar guarda e testa; o uso do mês aparece, com aviso perto do fim", async () => {
    const t = new Tela({ voosChave: estado({ cota: null }), voosTestar: { ok: true, msg: "Pronta.", cota: { usadas: 950, limite: 1000, restam: 50 } } });
    fire(t._renderAirLabsPanel(), "", "input", { target: { value: " inventada " } });
    await click(t._renderAirLabsPanel(), "Salvar e testar");
    assert.deepEqual(t.api.calls, [["voosChave", "inventada"], ["voosTestar"]]);
    assert.deepEqual([t.toasts, t._airlabsKey], [["Chave da AirLabs salva e testada."], ""]);
    assert.match(text(t._renderAirLabsPanel()), /Pronta\. Usado neste mês 950 de 1\.000 consultas restam 50 Chave Guardada/);
    assert.match(render(t._renderAirLabsPanel()).html, /class="airlabs-cota erro"/);
    t._voos = estado({ cota: { usadas: 700, limite: 1000 } });
    assert.match(render(t._renderAirLabsPanel()).html, /class="airlabs-cota aviso"/);
  });
  it("Testar e Apagar; o que falhou é dito e os botões voltam", async () => {
    const t = new Tela({ voosTestar: { ok: false, msg: "A AirLabs recusou a chave." }, voosChave: estado({ tem_chave: false, cota: null }) }, null, estado());
    await click(t._renderAirLabsPanel(), "Testar");
    assert.match(text(t._renderAirLabsPanel()), /A AirLabs recusou a chave\./);
    await click(t._renderAirLabsPanel(), "Apagar");
    assert.deepEqual([t.api.calls.at(-1), t.toasts.at(-1), t._airlabsMsg], [["voosChave", null], "Chave da AirLabs apagada.", ""]);
    const f = new Tela({ voosTestar: new Error("Sem rede."), voosChave: new Error("O disco está cheio.") }, null, estado());
    await f._testarAirLabs();
    await f._apagarAirLabs();
    f._airlabsKey = "x";
    await f._salvarChaveAirLabs();
    assert.deepEqual([f.toasts, f._airlabsBusy], [["Sem rede.", "Não consegui apagar: O disco está cheio.", "Não consegui salvar: O disco está cheio."], false]);
  });
  it("quem não administra vê o uso e o Testar; sem resposta do app, o motivo; e o que já tinha chegado fica", async () => {
    const t = new Tela({ voosTestar: { ok: true } }, null, estado());
    t.visita = true;
    assert.deepEqual(labels(t._renderAirLabsPanel()), ["Testar"]);
    await click(t._renderAirLabsPanel(), "Testar");
    assert.deepEqual(t.toasts, ["AirLabs pronta."]);
    const f = new Tela({ voosEstado: new Error("502") });
    await f._loadVoos();
    assert.equal(text(f._renderAirLabsPanel()), "O CronologIA não respondeu.");
    f.api = fakeApi({ voosEstado: estado() });
    await f.tenta();
    assert.match(text(f._renderAirLabsPanel()), /12 de 1\.000 consultas/);
    f.api = fakeApi({ voosEstado: new Error("502") });
    await f._loadVoos();
    assert.match(text(f._renderAirLabsPanel()), /12 de 1\.000 consultas/);
  });
});

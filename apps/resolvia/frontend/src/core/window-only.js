// O Adicionar do CorrerIA abre a janela do próprio app por cima dele. O contrato é o mesmo nos 8 apps (o AGENTS.md do CorrerIA):
// - <tela>/?novo=<tipo>&janela=1: a página é só a janela de cadastro daquele tipo, a mesma do + do app, dentro do quadro
//   (iframe) do CorrerIA; sem a barra de baixo, a barra lateral e o alto.
// - Os avisos vão só para a página em volta (window.parent, a mesma origem): {novo: "pronto", tipo} com a janela desenhada,
//   {novo: "salvo", tipo, nome?} depois de salvar e {novo: "fechou", tipo} quando ela fecha sem salvar ({erro: "tipo"}: um
//   tipo que o app não tem). A ordem {novo: "fechar"} vem só dela, e é o Voltar do app: fecha o que abriu por último (a
//   caixa de seleção, a câmera, a janela de dentro); na janela, com mudança, a pergunta «Salvar as mudanças?», e com a
//   pergunta aberta, fecha sem salvar (com fora: true, o toque fora ou o Esc de lá, a pessoa continua editando). Com link: true, um link espera lá: a janela fecha inteira, ou vai o {novo: "continua"}
//   quando a pessoa fica nela.
// - Nenhuma entrada no histórico do navegador (o Voltar é do CorrerIA, que tem a entrada dele): o histórico do app (as
//   janelas de dentro, as caixas do select-sheet.js, a câmera) fica na memória da página (historyInMemory).
// - /novo/<tipo> (o caminho que o painel do Home Assistant passa, o deep-link.js): o app abre normal, com a janela de
//   cadastro já aberta (com a entrada no histórico de sempre).
// Quem usa (o DialogMixin) tem o _sheet, o _requestClose() e diz em _newOpen(tipo) como abrir a janela de cada tipo e em
// _newReady() quando a tela já tem o que precisa para abrir (as listas, as preferências).

/** O que o + daqui cria pela janela de cadastro, na ordem do menu + (o servidor publica a mesma lista em «novos»). */
import { historyInMemory } from "../shared/memory-history.js";
export { historyInMemory } from "../shared/memory-history.js";

export const KINDS = ["item", "lista"]; // A Lista (a Nova lista)

/** {tipo, janela} do endereço (?novo=item&janela=1), ou null. */
export function newDialogRequest(href) {
  let u;
  try {
    u = new URL(href);
  } catch {
    return null;
  }
  const kind = String(u.searchParams.get("novo") || "").trim().slice(0, 40);
  // &equipamento=<id do item do InventarIA> (a Nova tarefa da ficha de um item de lá): o item já escolhido
  const equip = String(u.searchParams.get("equipamento") || "").trim();
  // &editar=<o uid ou o nome da tarefa>&lista=<todo.x> (o toque numa tarefa da ficha de um item do InventarIA): a janela da tarefa, para mudar,
  // resolver ou apagar
  const edit = String(u.searchParams.get("editar") || "").trim().slice(0, 255);
  const itemList = String(u.searchParams.get("lista") || "").trim();
  // &nome=, &data=AAAA-MM-DD e &hora=HH:MM (o O que fazer de uma conversa gravada no MemorIA): já escritos na Nova tarefa
  const name = String(u.searchParams.get("nome") || "").replace(/\s+/g, " ").trim().slice(0, 200);
  const data = String(u.searchParams.get("data") || "");
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(data);
  const day = d && new Date(+d[1], +d[2] - 1, +d[3], 12);
  const isValid = day && day.getMonth() === +d[2] - 1 && day.getDate() === +d[3];
  const time = String(u.searchParams.get("hora") || "");
  return kind
    ? {
        tipo: kind,
        janela: u.searchParams.get("janela") === "1",
        ...(/^[A-Za-z0-9_.:-]{1,80}$/.test(equip) ? { equip } : {}),
        ...(edit && /^todo\.[a-z0-9_]{1,80}$/.test(itemList) ? { editar: edit, lista: itemList } : {}),
        ...(name ? { nome: name } : {}),
        ...(isValid ? { data, ...(/^([01]\d|2[0-3]):[0-5]\d$/.test(time) ? { hora: time } : {}) } : {}),
      }
    : null;
}

/** Um aviso para a página em volta: só a de cima, só com a mesma origem. False fora de um quadro. */
export function notify(data, win = window) {
  if (!win || !win.parent || win.parent === win) return false;
  try {
    win.parent.postMessage(data, win.location.origin);
    return true;
  } catch {
    return false;
  }
}

/** As ordens da página em volta ({novo: "fechar"}), só da de cima e da mesma origem. Devolve a função que para. */
export function listenCommands(fn, win = window) {
  const on = (e) => {
    if (e.source !== win.parent || e.origin !== win.location.origin || !e.data || e.data.novo !== "fechar") return;
    fn(e.data);
  };
  win.addEventListener("message", on);
  return () => win.removeEventListener("message", on);
}

/**
 * A janela de cadastro sozinha (?novo=<tipo>&janela=1) e a aberta pelo caminho (/novo/<tipo>). O app chama
 * _dialogRead() no construtor (antes de qualquer entrada no histórico), _dialogStart() quando a tela aparece,
 * _dialogView() a cada desenho (o updated), _dialogSave() antes de fechar a janela para salvar e _janelaSalvou() depois.
 */
export const DialogMixin = (Base) =>
  class extends Base {
    /** O pedido do endereço; na janela, o histórico na memória. */
    _dialogRead(win = window) {
      const p = newDialogRequest(win.location.href);
      this._janelaWin = win;
      this._dialog = p && p.janela ? { tipo: p.tipo, fase: "abrindo", ultimo: null, salvando: false, equip: p.equip || "", editar: p.editar || "", lista: p.lista || "", nome: p.nome || "", data: p.data || "", hora: p.hora || "" } : null;
      if (!this._dialog) return;
      this._dialog.hist = historyInMemory(win);
    }

    _dialogNotify(data) {
      if (this._dialog) this._dialog.ultimo = data;
      notify(data, this._janelaWin);
    }

    /** A tela apareceu: as ordens da página em volta e a janela do tipo. */
    async _dialogStart() {
      const j = this._dialog;
      if (!j) return;
      this._paraOrdens = listenCommands((order) => this._dialogOrder(order), this._janelaWin);
      if (!KINDS.includes(j.tipo)) {
        j.fase = "fim";
        this._dialogNotify({ novo: "fechou", tipo: j.tipo, erro: "tipo" });
        return;
      }
      await this._newReady();
      if (j.fase !== "abrindo") return; // a ordem de fechar chegou antes
      this._newOpen(j.tipo);
      if (!this._sheet) j.fase = "vazia"; // o app não tem onde criar (nenhuma lista deixa adicionar)
      this.requestUpdate();
    }

    /** /novo/<tipo> (o painel do Home Assistant): o app normal, com a janela aberta. False: um tipo que o app não tem. */
    async _newByPath(kind) {
      if (!KINDS.includes(kind)) return false;
      await this._newReady();
      this._newOpen(kind);
      return true;
    }

    /** A cada desenho: o pronto com a janela à vista; o fechou quando ela fecha sem salvar. */
    _dialogView() {
      const j = this._dialog;
      if (!j) return;
      if ((j.fase === "abrindo" && this._sheet) || (j.fase === "vazia" && !j.ultimo)) {
        if (j.fase === "abrindo") j.fase = "aberta";
        this._dialogNotify({ novo: "pronto", tipo: j.tipo });
      } else if (j.fase === "aberta" && !this._sheet && !j.salvando) {
        j.fase = "fim";
        this._dialogNotify({ novo: "fechou", tipo: j.tipo });
      }
    }

    /**
     * {novo: "fechar"}: o Voltar do app; sem nada aberto, o fechou (de novo, o último aviso). link: lá, um link espera esta janela, que fecha inteira ou diz
     * que a pessoa ficou nela ({novo: "continua"}).
     */
    _dialogOrder({ link = false, fora: outside = false } = {}) {
      const j = this._dialog;
      const isOpen = j.fase === "aberta" && !!this._sheet;
      if (link === true && isOpen && !this._cam) return void this._fromOutside(() => this._closeSheet()); // com um Salvar a meio, depois dele
      j.link = link === true;
      if (j.salvando) return; // o salvo vem logo
      if (j.fase === "fim") return this._dialogNotify(j.ultimo);
      if (isOpen) {
        if (j.link) this._dialogStays(); // a câmera fecha antes, e a janela fica
        if (outside === true && this._asking()) return this._staysEditing();
        if (j.hist.pos > 0) this._janelaWin.history.back();
        else this._requestClose();
        return;
      }
      j.fase = "fim";
      this._dialogNotify({ novo: "fechou", tipo: j.tipo });
      this.requestUpdate();
    }

    /** A pessoa fica nesta janela: quem espera ela fechar esquece o link. O último aviso continua a ser o do fim. */
    _dialogStays() {
      notify({ novo: "continua", tipo: this._dialog.tipo }, this._janelaWin);
    }

    /** O Adicionar e abrir outro também na janela do CorrerIA: cada um gravado avisa adicionado, e a janela fica aberta, limpa. */
    _dialogAdded(name) {
      const j = this._dialog;
      if (!j) return;
      this._dialogNotify(name ? { novo: "adicionado", tipo: j.tipo, nome: name } : { novo: "adicionado", tipo: j.tipo });
    }

    /** Antes de fechar a janela para salvar: o fechou não vai (o salvo vem depois). */
    _dialogSave() {
      if (this._dialog) this._dialog.salvando = true;
    }

    /** Depois de salvar: na janela, o salvo (com o nome do que foi criado); sem dar certo, a janela de novo (deNovo).
     *  True na janela: o resto (o aviso «Adicionado em…») não precisa. */
    _dialogSaved(ok, name, again) {
      const j = this._dialog;
      if (!j) return false;
      j.salvando = false;
      if (ok) {
        j.fase = "fim";
        this._dialogNotify(name ? { novo: "salvo", tipo: j.tipo, nome: name } : { novo: "salvo", tipo: j.tipo });
      } else {
        again();
        if (j.link) this._dialogStays();
      }
      this.requestUpdate();
      return true;
    }
  };

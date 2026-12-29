// O Adicionar do CorrerIA abre a janela do próprio app por cima dele. O contrato é o mesmo nos 8 apps (o AGENTS.md do CorrerIA):
// - <tela>/?novo=<tipo>&janela=1: a página é só a janela de cadastro daquele tipo, a mesma do + do app, dentro do quadro
//   (iframe) do CorrerIA; sem a barra de baixo, a barra lateral e o alto.
// - Os avisos vão só para a página em volta (window.parent, a mesma origem): {novo: "pronto", tipo} com a janela desenhada,
//   {novo: "salvo", tipo, nome?} depois de salvar e {novo: "fechou", tipo} quando ela fecha sem salvar ({erro: "tipo"}: um
//   tipo que o app não tem). A ordem {novo: "fechar"} vem só dela, e é o Voltar do app: fecha o que abriu por último (a
//   caixa de seleção, a câmera, a janela de dentro); na janela, com mudança, a pergunta «Salvar as mudanças?», e com a
//   pergunta aberta, fecha sem salvar.
// - Nenhuma entrada no histórico do navegador (o Voltar é do CorrerIA, que tem a entrada dele): o histórico do app (as
//   janelas de dentro, as caixas do select-sheet.js, a câmera) fica na memória da página (historicoNaMemoria).
// - /novo/<tipo> (o caminho que o painel do Home Assistant passa, o deep-link.js): o app abre normal, com a janela de
//   cadastro já aberta (com a entrada no histórico de sempre).
// Quem usa (o JanelaMixin) tem o _sheet, o _fechar() e diz em _novoAbre(tipo) como abrir a janela de cada tipo e em
// _novoPronto() quando a tela já tem o que precisa para abrir (as listas, as preferências).

/** O que o + daqui cria pela janela de cadastro, na ordem do menu + (o servidor publica a mesma lista em «novos»). */
import { historicoNaMemoria } from "../shared/memory-history.js";
export { historicoNaMemoria } from "../shared/memory-history.js";

export const TIPOS = ["item", "lista"]; // A Lista (a Nova lista)

/** {tipo, janela} do endereço (?novo=item&janela=1), ou null. */
export function novoPedido(href) {
  let u;
  try {
    u = new URL(href);
  } catch {
    return null;
  }
  const tipo = String(u.searchParams.get("novo") || "").trim().slice(0, 40);
  // &equipamento=<id do item do InventarIA> (a Nova tarefa da ficha de um item de lá): o item já escolhido
  const equip = String(u.searchParams.get("equipamento") || "").trim();
  // &editar=<o uid ou o nome da tarefa>&lista=<todo.x> (o toque numa tarefa da ficha de um item do InventarIA): a janela da tarefa, para mudar,
  // resolver ou apagar
  const editar = String(u.searchParams.get("editar") || "").trim().slice(0, 255);
  const lista = String(u.searchParams.get("lista") || "").trim();
  // &nome=, &data=AAAA-MM-DD e &hora=HH:MM (o O que fazer de uma conversa gravada no MemorIA): já escritos na Nova tarefa
  const nome = String(u.searchParams.get("nome") || "").replace(/\s+/g, " ").trim().slice(0, 200);
  const data = String(u.searchParams.get("data") || "");
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(data);
  const dia = d && new Date(+d[1], +d[2] - 1, +d[3], 12);
  const vale = dia && dia.getMonth() === +d[2] - 1 && dia.getDate() === +d[3];
  const hora = String(u.searchParams.get("hora") || "");
  return tipo
    ? {
        tipo,
        janela: u.searchParams.get("janela") === "1",
        ...(/^[A-Za-z0-9_.:-]{1,80}$/.test(equip) ? { equip } : {}),
        ...(editar && /^todo\.[a-z0-9_]{1,80}$/.test(lista) ? { editar, lista } : {}),
        ...(nome ? { nome } : {}),
        ...(vale ? { data, ...(/^([01]\d|2[0-3]):[0-5]\d$/.test(hora) ? { hora } : {}) } : {}),
      }
    : null;
}

/** Um aviso para a página em volta: só a de cima, só com a mesma origem. False fora de um quadro. */
export function avisar(dados, win = window) {
  if (!win || !win.parent || win.parent === win) return false;
  try {
    win.parent.postMessage(dados, win.location.origin);
    return true;
  } catch {
    return false;
  }
}

/** As ordens da página em volta ({novo: "fechar"}), só da de cima e da mesma origem. Devolve a função que para. */
export function ouvirOrdens(fn, win = window) {
  const on = (e) => {
    if (e.source !== win.parent || e.origin !== win.location.origin || !e.data || e.data.novo !== "fechar") return;
    fn(e.data);
  };
  win.addEventListener("message", on);
  return () => win.removeEventListener("message", on);
}

/**
 * A janela de cadastro sozinha (?novo=<tipo>&janela=1) e a aberta pelo caminho (/novo/<tipo>). O app chama
 * _janelaLer() no construtor (antes de qualquer entrada no histórico), _janelaComeca() quando a tela aparece,
 * _janelaVer() a cada desenho (o updated), _janelaSalva() antes de fechar a janela para salvar e _janelaSalvou() depois.
 */
export const JanelaMixin = (Base) =>
  class extends Base {
    /** O pedido do endereço; na janela, o histórico na memória. */
    _janelaLer(win = window) {
      const p = novoPedido(win.location.href);
      this._janelaWin = win;
      this._janela = p && p.janela ? { tipo: p.tipo, fase: "abrindo", ultimo: null, salvando: false, equip: p.equip || "", editar: p.editar || "", lista: p.lista || "", nome: p.nome || "", data: p.data || "", hora: p.hora || "" } : null;
      if (!this._janela) return;
      this._janela.hist = historicoNaMemoria(win);
      // Sem a barra lateral, as caixas de escolha ficam no meio da página (o estilo é o do www/index.html)
      if (win.document) win.document.documentElement.setAttribute("data-janela", "");
    }

    _janelaAvisa(dados) {
      if (this._janela) this._janela.ultimo = dados;
      avisar(dados, this._janelaWin);
    }

    /** A tela apareceu: as ordens da página em volta e a janela do tipo. */
    async _janelaComeca() {
      const j = this._janela;
      if (!j) return;
      this._paraOrdens = ouvirOrdens(() => this._janelaOrdem(), this._janelaWin);
      if (!TIPOS.includes(j.tipo)) {
        j.fase = "fim";
        this._janelaAvisa({ novo: "fechou", tipo: j.tipo, erro: "tipo" });
        return;
      }
      await this._novoPronto();
      if (j.fase !== "abrindo") return; // a ordem de fechar chegou antes
      this._novoAbre(j.tipo);
      if (!this._sheet) j.fase = "vazia"; // o app não tem onde criar (nenhuma lista aceita itens novos)
      this.requestUpdate();
    }

    /** /novo/<tipo> (o painel do Home Assistant): o app normal, com a janela aberta. False: um tipo que o app não tem. */
    async _novoPeloCaminho(tipo) {
      if (!TIPOS.includes(tipo)) return false;
      await this._novoPronto();
      this._novoAbre(tipo);
      return true;
    }

    /** A cada desenho: o pronto com a janela à vista; o fechou quando ela fecha sem salvar. */
    _janelaVer() {
      const j = this._janela;
      if (!j) return;
      if ((j.fase === "abrindo" && this._sheet) || (j.fase === "vazia" && !j.ultimo)) {
        if (j.fase === "abrindo") j.fase = "aberta";
        this._janelaAvisa({ novo: "pronto", tipo: j.tipo });
      } else if (j.fase === "aberta" && !this._sheet && !j.salvando) {
        j.fase = "fim";
        this._janelaAvisa({ novo: "fechou", tipo: j.tipo });
      }
    }

    /** {novo: "fechar"}: o Voltar do app; sem nada aberto, o fechou (de novo, o último aviso). */
    _janelaOrdem() {
      const j = this._janela;
      if (j.salvando) return; // o salvo vem logo
      if (j.fase === "fim") return this._janelaAvisa(j.ultimo);
      if (j.fase === "aberta" && this._sheet) {
        if (j.hist.pos > 0) this._janelaWin.history.back();
        else this._fechar();
        return;
      }
      j.fase = "fim";
      this._janelaAvisa({ novo: "fechou", tipo: j.tipo });
      this.requestUpdate();
    }

    /** O Adicionar e abrir outro também na janela do CorrerIA: cada um gravado avisa adicionado, e a janela fica aberta, limpa. */
    _janelaAdicionou(nome) {
      const j = this._janela;
      if (!j) return;
      this._janelaAvisa(nome ? { novo: "adicionado", tipo: j.tipo, nome } : { novo: "adicionado", tipo: j.tipo });
    }

    /** Antes de fechar a janela para salvar: o fechou não vai (o salvo vem depois). */
    _janelaSalva() {
      if (this._janela) this._janela.salvando = true;
    }

    /** Depois de salvar: na janela, o salvo (com o nome do que foi criado); sem dar certo, a janela de novo (deNovo).
     *  True na janela: o resto (o aviso «Adicionado em…») não precisa. */
    _janelaSalvou(ok, nome, deNovo) {
      const j = this._janela;
      if (!j) return false;
      j.salvando = false;
      if (ok) {
        j.fase = "fim";
        this._janelaAvisa(nome ? { novo: "salvo", tipo: j.tipo, nome } : { novo: "salvo", tipo: j.tipo });
      } else deNovo();
      this.requestUpdate();
      return true;
    }
  };

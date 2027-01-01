// O que abre de fora: o endereço do Home Assistant, a janela pedida por outro app e a folha de um equipamento. Mixed into <memoria-app>.
import { notify } from "./window-only.js";
import { newId, firstLine, failedMsg } from "../helpers/util.js";
import { linksToText } from "../../../rootfs/app/helpers/links.js";
import { splitText } from "../../../rootfs/app/helpers/writing.js";

const decoded = (t) => {
  try {
    return decodeURIComponent(t);
  } catch {
    return t; // como veio
  }
};

export const OtherAppsMixin = (Base) => class extends Base {
  /**
   * Dentro do Home Assistant, o painel do app (/app/<slug>/<o resto>) passa o resto do endereço por mensagem (home-assistant/properties), no começo
   * e quando muda: a aba nova do botão do meio do mouse abre a tela dele.
   */
  _lookHaPath() {
    if (window.parent === window) return;
    let seen = null;
    window.addEventListener("message", (e) => {
      if (e.source !== window.parent || (e.origin && e.origin !== location.origin) || !e.data || e.data.type !== "home-assistant/properties") return;
      const p = String((e.data.route && e.data.route.path) || "").replace(/\/+$/, "");
      if (p === seen) return;
      seen = p;
      if (!p) return;
      const opens = this._linkOpener(p);
      if (opens) this._fromOutside(opens);
    });
    try {
      window.parent.postMessage({ type: "home-assistant/subscribe-properties" }, "*");
    } catch {
      /* fora do Home Assistant */
    }
  }

  /** O que abre o endereço que veio, ou null (nada a trocar: a janela aberta fica). */
  _linkOpener(p) {
    const m = /^\/bloco\/([a-z0-9]+)$/i.exec(p);
    if (m) return () => this._ofBlock(m[1]);
    // /novo/<tipo> (o Adicionar do CorrerIA sem o endereço da tela): o app, com a janela daquele tipo aberta
    const nv = /^\/novo\/([a-z_]{1,20})$/.exec(p);
    if (nv) return () => this._openNewKind(nv[1]);
    // /folha/<id>, o Como se faz do ResolvIA e do CronologIA
    const fl = /^\/folha\/([a-z0-9]+)$/i.exec(p);
    if (fl) return () => this._fromSheet(fl[1]);
    // /ir/<nome>/<nome>…, o caminho de uma tela pelos nomes (o «Como faço para…?» do CorrerIA), cada um com o encodeURIComponent
    const cam = /^\/ir\/(.+)$/.exec(p);
    if (cam) return () => void window.abreCaminho.ir(cam[1].split("/").map(decoded).filter(Boolean).slice(0, 8), this._screenMap());
    const goTo = p === "/agora" ? "" : /^\/(blocos|buscar|mais|categorias|graficos|relatorio|sobre|config(\/(integracoes|dados|aparencia|opcoes))?)$/.test(p) ? p : null;
    return goTo !== null && goTo !== this._path ? () => this._go(goTo) : null;
  }

  /**
   * O que o + daqui cria, pelo tipo do contrato do CorrerIA (os novos do correria.json): a janela de cada um, ou null (um tipo que não há, ou a
   * categoria sem as categorias).
   */
  _openerOf(kind) {
    switch (kind) {
      case "folha":
        // A Nova folha de um equipamento (a ficha do item no InventarIA)
        if (this.janela && this.janela.equipamento) return () => this._equipSheet(this.janela.equipamento, this.janela.nome);
        return () => this._openNew();
      case "bloco":
        return () => this._openBlockSheet(null);
      case "categoria":
        return this._catsOn() ? () => this._openCategorySheet(null) : null;
      default:
        return null;
    }
  }

  /**
   * A Nova folha de um equipamento. Ela vai para o bloco ligado a ele (o de folha mais recente, fora dos arquivados); sem nenhum, abre o Novo bloco
   * com o nome do item e o equipamento escolhido, e o Adicionar dele segue para a Nova folha no bloco novo.
   */
  _equipSheet(eq, name = "") {
    const enabled = (this._data.blocks || []).filter((b) => !b.archived && (b.equips || []).includes(eq));
    const when = (b) => Math.max(0, ...this._data.pages.filter((p) => p.block === b.id).map((p) => p.updated || p.created || 0));
    const target = enabled.sort((a, b) => when(b) - when(a))[0];
    if (target) return this._openNew("pick", target.id);
    if (this._janelaEst) this._janelaEst.depois = "folha";
    return this._openBlockSheet(null, { name: name, equips: [eq] });
  }

  /** /novo/<tipo> (o painel do Home Assistant passa o caminho): a janela daquele tipo, no app de sempre. */
  _openNewKind(kind) {
    if (!this._ready) {
      this._novoDepois = kind;
      return;
    }
    const open = this._openerOf(kind);
    if (!open) return;
    this._closeSheet();
    open();
  }

  /** O modo janela, depois de carregar: a janela do tipo pedido e o aviso pronto (um tipo que não há: fechou). */
  async _dialogOpen() {
    if (!this._janelaEst) this._janelaEst = { tipo: this.janela.tipo, aberta: false, fim: false };
    const j = this._janelaEst;
    if (j.aberta || j.fim) return;
    const open = this._openerOf(j.tipo);
    if (!open) return this._dialogEnd({ novo: "fechou", tipo: j.tipo, erro: "tipo" });
    j.aberta = true;
    // Um item cadastrado agora no InventarIA não está na última leitura: lê de novo (até 4 s), para ele vir com o nome
    const eq = this.janela.equipamento;
    if (eq && this._equipsOn() && !this._invItems().some((i) => i.id === eq)) await Promise.race([this._refreshRooms(), new Promise((r) => setTimeout(r, 4000))]);
    await open();
    await this.updateComplete;
    if (!j.fim) notify({ novo: "pronto", tipo: j.tipo });
  }

  /** O último aviso da janela (salvo ou fechou): um só. */
  _dialogEnd(msg) {
    const j = this._janelaEst || (this._janelaEst = { tipo: this.janela.tipo, aberta: false, fim: false });
    if (j.fim) return;
    j.fim = true;
    notify(msg);
    this.requestUpdate();
  }

  /**
   * O Adicionar e abrir outro também na janela que outro app abre (o CorrerIA): cada um gravado avisa adicionado (a janela fica aberta, limpa);
   * fechada depois, o fechou de sempre.
   */
  _dialogAdded(name) {
    if (!this.janela) return;
    notify({ novo: "adicionado", tipo: this.janela.tipo, ...(name ? { nome: String(name).slice(0, 80) } : {}) });
  }

  /** A janela limpa para o próximo, sem entrada nova no histórico, com o aviso de sempre. */
  _openedOther(name) {
    this._haptic("success");
    this._dialogAdded(name);
    this._storeOpened();
    this.updateComplete.then(() => {
      const sh = this.renderRoot && this.renderRoot.querySelector(".sheet");
      if (sh) sh.scrollTop = 0;
    });
    this._showToast("Adicionado. Pode adicionar o próximo.");
  }

  /** Salvou de verdade (o bloco, a categoria, a folha): no modo janela, o aviso salvo com o nome. */
  _dialogSaved(name) {
    if (!this.janela) return;
    this._dialogEnd({ novo: "salvo", tipo: this.janela.tipo, ...(name ? { nome: String(name).slice(0, 80) } : {}) });
  }

  /** A folha escrita (ou lida) no modo janela: gravada já (sem esperar o caderno), e então o aviso salvo e a janela fecha. */
  /**
   * O Adicionar e abrir outro do Escrever e do Revisar folha: a folha gravada e a janela de novo no começo, limpa, no mesmo bloco (o Escrever
   * continua no Escrever; o que a IA leu volta às opções, pelo Voltar da entrada do passo, como a seta).
   */
  _otherSheet(text) {
    const writeOut = this._form.step === "escrever";
    this._releaseImages();
    this._importToken = 0;
    const cleaned = { text: "", url: "", foto: null, images: [], result: "", provider: null, heard: null, error: null, note: null, busy: false };
    if (!writeOut && history.state && history.state.rvStep && this._step) {
      this._setForm(cleaned);
      history.go(history.state.rvOver ? -2 : -1);
    } else this._setForm({ ...cleaned, step: writeOut ? "escrever" : "pick" });
    this._openedOther(firstLine(linksToText(text)) || "Folha");
  }

  async _dialogCreateSheet(target, text, other = false) {
    if (this._form.busy) return;
    this._setForm({ busy: true });
    const now = Date.now();
    try {
      // O que passa do tamanho de uma folha segue em outras (como no caderno: save.js)
      for (const [i, { texto: message }] of splitText(text.trim()).entries()) {
        const saved = await this.api.savePage({ id: newId(), block: target, text: message, created: now + i });
        this._confirms(saved);
        this._putPage(saved);
      }
      if (other) return this._otherSheet(text.trim());
      this._haptic("success");
      this._dialogSaved(firstLine(linksToText(text.trim())) || "Folha");
      this._closeSheet();
    } catch (err) {
      if (this._sheet === "new") this._setForm({ busy: false });
      this._showToast(failedMsg("Não consegui salvar a folha", err));
    }
  }

  /** A ordem fechar do CorrerIA: o mesmo que o X (com mudança, a pergunta; com a pergunta aberta, fecha sem salvar). */
  async _dialogDoClose() {
    const j = this._janelaEst;
    if (!this.janela || (j && j.fim)) return;
    if (!j || !j.aberta || !this._sheet) return this._dialogEnd({ novo: "fechou", tipo: this.janela.tipo }); // ainda carregando
    if (this._leaving && this._hasChanged()) return this._leaveDiscard();
    if (this._cam) this._closeCamera();
    if (this._parentSheet && !this._hasChanged()) await this._popEntry("rvSub"); // uma confirmação aberta: volta para a janela dela
    this._requestClose();
  }

  /** A folha que outro app pediu (antes dos dados, espera por eles): o bloco dela, nela. */
  _fromSheet(id) {
    if (!this._ready) {
      this._folhaDepois = id;
      return;
    }
    this._folhaDepois = null;
    const p = this._page(id);
    if (p) return this._openPage(p.block, p.id);
    this._go("/blocos");
    this._showToast("Essa folha não existe mais.");
  }

  /** /bloco/<id>, o caminho do Home Assistant (a aba nova, o Procurar do CorrerIA). */
  _ofBlock(id) {
    this._blocoDepois = this._ready ? null : id;
    if (!this._ready || this._block(id)) return this._sideOpen(id);
    this._go("/blocos");
    this._showToast("Esse bloco não existe mais.");
  }
};

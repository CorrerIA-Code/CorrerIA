// As folhas: escrever, salvar e não perder nada (antes, no memoria-app.js). O que a pessoa escreve vai ao servidor 0,6 s depois da última letra, com
// o texto de onde ela partiu: se outra pessoa mudou outras linhas, o servidor junta (data/merge.js); se mudou a mesma linha, a versão daqui vira
// uma folha nova, e quem está escrevendo continua nela. Marcar uma caixa manda só a linha. Sem conexão, o texto fica guardado neste aparelho e vai
// quando ela volta ou quando o app abre de novo. Uma folha ou um bloco apagado em outro aparelho não leva junto o que foi escrito aqui.
import { doMerge, moveCursor } from "../../../rootfs/app/data/merge.js";
import { MAX_TEXT, checkOf, splitText, toggleCheck, uncheckAll } from "../../../rootfs/app/helpers/writing.js";
import { byCreated, failedMsg, newId } from "../helpers/util.js";

const SAVE_DELAY = 600;
const SHEET_LEFT = "Esta folha foi apagada em outro aparelho.";
const LEFT_BLOCK = "Este bloco foi apagado em outro aparelho.";
const BECAME = "O que você escreveu virou uma folha nova.";
const CHANGED = "Esta folha mudou em outro aparelho. Sua versão virou uma folha nova.";
const DID_NOT_DELETE = "Sem conexão: a folha não foi apagada";
/** Importar, restaurar ou começar do zero em outro aparelho, com algo escrito aqui e não salvo. */
export const ALL_SWAPPED = `Os dados do MemorIA foram trocados em outro aparelho. ${BECAME}`;

/** O que falta salvar, neste aparelho: {id da folha: {block, text, times, dur, created, base, antes, foi}}. Com login, um de cada pessoa (com «:id» no fim). */
export const UNSAVED_KEY = "memoria.nao-salvo";

function storedList(key) {
  try {
    const v = JSON.parse(localStorage.getItem(key) || "{}");
    return v && typeof v === "object" ? v : {};
  } catch {
    return {};
  }
}

function writeStored(key, everyOne) {
  try {
    if (Object.keys(everyOne).length) localStorage.setItem(key, JSON.stringify(everyOne));
    else localStorage.removeItem(key);
  } catch {
    /* navegação anônima ou sem espaço */
  }
}

export const SaveMixin = (Base) =>
  class extends Base {
    constructor() {
      super();
      this._saving = new Map(); // id da folha -> {timer, inflight: quantos pedidos no ar, dirty, sentText, caixas: são só caixas}
      this._base = new Map(); // id da folha -> o `updated` que o servidor confirmou por último
      this._before = new Map(); // id da folha -> o texto que ele confirmou: de onde a escrita daqui partiu
      this._dropped = new Set(); // as folhas apagadas aqui: um eco atrasado não as traz de volta
      this._gone = new Set(); // e, destas, as que o servidor já apagou: se voltarem numa leitura, alguém as trouxe dos Apagados
      this._aReler = false; // a conexão caiu, e os dados do servidor não foram lidos de novo
    }

    /** O que o servidor tem desta folha: é daí que o próximo salvar parte. */
    _confirms(p) {
      this._base.set(p.id, p.updated);
      this._before.set(p.id, p.text);
    }

    /** Nada mais a salvar desta folha. */
    _release(id) {
      const s = this._saving.get(id);
      if (s) clearTimeout(s.timer);
      this._saving.delete(id);
      this._base.delete(id);
      this._before.delete(id);
      this._forgetsHere(id);
    }

    _isDirty(id) {
      const s = this._saving.get(id);
      return !!(s && (s.dirty || s.inflight || s.timer));
    }

    /** As folhas com algo escrito aqui que o servidor não tem (uma caixa marcada não conta como escrito). */
    _unsaved(isValid = () => true) {
      return [...this._saving.keys()]
        .map((id) => this._page(id))
        .filter((p) => p && isValid(p) && this._isDirty(p.id) && p.text.trim() && uncheckAll(p.text) !== uncheckAll(this._before.get(p.id)));
    }

    /** Com conexão e com os dados do servidor já lidos: o que foi antes de ela cair pode ter chegado, e só a leitura diz. */
    _canSend() {
      return this._online && !this._aReler;
    }

    // ------------------------------------------------------------ guardado neste aparelho

    /** Onde fica o de quem está usando o app: num tablet da casa, cada pessoa envia só o que ela escreveu. */
    _keyHere() {
      const { id } = this._user || {};
      return id ? `${UNSAVED_KEY}:${id}` : UNSAVED_KEY;
    }

    /** O que uma versão de antes guardou sem dizer de quem é: vem para cá o das folhas e dos blocos desta pessoa; o resto espera quem os vê. */
    _takesOlder() {
      const key = this._keyHere();
      if (key === UNSAVED_KEY) return;
      const all = Object.entries(storedList(UNSAVED_KEY)).filter(([, g]) => g);
      const mine = all.filter(([id, g]) => this._page(id) || this._block(g.block));
      if (mine.length) writeStored(key, { ...Object.fromEntries(mine), ...storedList(key) });
      writeStored(UNSAVED_KEY, Object.fromEntries(all.filter((x) => !mine.includes(x))));
    }

    _storesHere(id) {
      const p = this._page(id);
      if (!p) return;
      const s = this._saving.get(id);
      const fromHere = { block: p.block, text: p.text, times: p.times || [], dur: p.dur || 0, created: p.created };
      if (this._base.has(id)) Object.assign(fromHere, { base: this._base.get(id), antes: this._before.get(id) });
      if (s && s.sentText != null) fromHere.foi = s.sentText;
      this._keepsHere(id, fromHere);
    }

    _keepsHere(id, sheet) {
      const key = this._keyHere();
      writeStored(key, { ...storedList(key), [id]: sheet });
    }

    _forgetsHere(id) {
      const key = this._keyHere();
      const everyOne = storedList(key);
      if (!(id in everyOne)) return;
      delete everyOne[id];
      writeStored(key, everyOne);
    }

    /** A conexão caiu: o que não foi (ou foi e não teve resposta) fica guardado aqui. */
    _noServer() {
      this._aReler = true;
      for (const id of this._saving.keys()) if (this._isDirty(id)) this._storesHere(id);
    }

    /** Ao abrir o app: o que ficou guardado neste aparelho (sem conexão, ou o app fechou antes) volta para a tela e vai ao servidor. */
    _sendStored() {
      this._takesOlder();
      for (const [id, g] of Object.entries(storedList(this._keyHere()))) {
        if (this._saving.has(id)) continue; // já está sendo salva
        const p = this._page(id);
        if (!g || typeof g.text !== "string" || (p ? p.text === g.text : !g.text.trim())) {
          this._forgetsHere(id);
          continue;
        }
        if (p) {
          // o último que foi chegou, e só a resposta se perdeu: parte dele (o _receives já o confirmou); senão, do texto de antes
          if (p.text !== g.foi) {
            this._base.set(id, g.base || 0);
            this._before.set(id, g.antes != null ? g.antes : g.foi);
          }
          this._putPage({ ...p, text: g.text });
          this._queueSave(id, 0);
          continue;
        }
        const myOwn = { id, block: g.block, text: g.text, times: g.times || [], created: g.created, updated: Date.now(), ...(g.dur ? { dur: g.dur } : {}) };
        if (g.base == null && this._block(g.block)) {
          this._putPage(myOwn); // escrita sem conexão: nunca chegou ao servidor
          this._queueSave(id, 0);
        } else {
          this._forgetsHere(id);
          this._becomesNew(myOwn, `${this._why(myOwn)} ${BECAME}`);
        }
      }
    }

    // ------------------------------------------------------------ o que vem do servidor

    /** O editor com o foco (null: ninguém está escrevendo). */
    _inkFocused() {
      const ta = this.renderRoot && this.renderRoot.activeElement;
      return ta && ta.matches && ta.matches("textarea.ink") ? ta : null;
    }

    /** Põe na tela a folha que veio do servidor; quem está escrevendo nela continua com o cursor na mesma palavra. */
    _putSheet(p) {
      const before = this._page(p.id);
      const ta = before && before.text !== p.text && this._pad && this._pad.page === p.id ? this._inkFocused() : null;
      const [src, until] = ta ? [ta.selectionStart, ta.selectionEnd].map((n) => moveCursor(before.text, p.text, this._absOf(ta, n))) : [];
      this._putPage(p);
      if (!ta) return;
      if (this._spread()) {
        this._caretAbs = src; // o caderno aberto em duas páginas: o _measureSplit põe
        return;
      }
      const top = ta.scrollTop;
      this.updateComplete.then(() => {
        if (this._inkFocused() !== ta) return;
        ta.setSelectionRange(src, until);
        ta.scrollTop = top;
      });
    }

    /**
     * Os dados inteiros do servidor (ao abrir e a cada volta da conexão), com o que falta salvar daqui por cima. gone: as que já estavam apagadas lá
     * quando eles foram pedidos (o _gone de antes); uma delas nos dados voltou por outro aparelho, com este sem conexão.
     */
    _receives(data, gone = []) {
      this._aReler = false;
      for (const id of gone) this._dropped.delete(id), this._gone.delete(id);
      const pages = data.pages.filter((p) => !this._dropped.has(p.id));
      const place = new Map(pages.map((p, i) => [p.id, i]));
      const blocks = new Set(data.blocks.map((b) => b.id));
      const myList = [...this._saving.keys()].map((id) => this._page(id)).filter((p) => p && this._isDirty(p.id));
      const writings = this._unsaved();
      const opened = this._pad && this._page(this._pad.page);
      const theyLeft = [];
      for (const p of pages) if (!this._isDirty(p.id)) this._confirms(p);
      for (const myOwn of myList) {
        const i = place.get(myOwn.id);
        if (i == null) {
          if (this._base.has(myOwn.id) || !blocks.has(myOwn.block)) theyLeft.push(myOwn);
          else pages.push(myOwn);
          continue;
        }
        // o último que foi chegou, e só a resposta se perdeu com a conexão (antes, a folha virava duas): parte dele
        const la = pages[i];
        if (la.text === myOwn.text || la.text === this._saving.get(myOwn.id).sentText) this._confirms(la);
        pages[i] = { ...la, text: myOwn.text };
      }
      this._data = { ...data, pages };
      if (opened && !theyLeft.includes(opened) && !this._page(opened.id)) theyLeft.push(opened);
      for (const p of theyLeft) this._left(p, writings.includes(p));
    }

    /** Tudo trocado (importar, restaurar, começar do zero, em qualquer aparelho): devolve o que falta salvar daqui. */
    _swapAll(data) {
      const writings = this._unsaved();
      for (const id of [...this._saving.keys()]) this._release(id);
      this._dropped.clear();
      this._gone.clear();
      this._base.clear();
      this._before.clear();
      for (const p of data.pages) this._confirms(p);
      this._data = data;
      return writings.filter((p) => (this._page(p.id) || {}).text !== p.text);
    }

    /** Por que a folha saiu daqui: foi ela, ou o bloco inteiro. */
    _why(p) {
      return this._block(p.block) ? SHEET_LEFT : LEFT_BLOCK;
    }

    /** A folha apagada em outro aparelho. O que foi escrito aqui e não tinha ido vira uma folha nova. */
    _sheetLeft(id) {
      const p = this._page(id);
      if (p && this._base.has(id)) this._left(p, this._unsaved().includes(p));
    }

    _left(p, writing) {
      const opened = this._padOpen(p.id);
      const pos = opened ? this._whereToWrite() : null;
      const newOne = writing ? this._becomesNew(p, `${this._why(p)} ${BECAME}`, opened ? { acao: null } : {}) : null;
      this._dropPageLocally(p.id);
      if (newOne && opened) this._continuesAt(newOne, pos);
      else if (!writing && opened && p.text.trim()) this._showToast(this._why(p));
    }

    /** O bloco apagado sai da tela com as folhas dele; apagado em outro aparelho, o que foi escrito aqui fica (`daqui`: por mim). */
    _removeBlock(id, fromHere = false) {
      const block = this._block(id);
      if (!block) return;
      const pad = this._pad && this._pad.block === id ? this._pad : null;
      const pos = this._whereToWrite();
      const writings = fromHere ? [] : this._unsaved((p) => p.block === id);
      const theyLeave = this._data.pages.filter((p) => p.block === id);
      this._data = { ...this._data, blocks: this._data.blocks.filter((b) => b.id !== id), pages: this._data.pages.filter((p) => p.block !== id) };
      for (const p of theyLeave) this._putWifi(p.id, null);
      if (this._sheet === "block" && this._form && this._form.id === id) this._closeSheet(); // os ajustes dele, abertos aqui
      let follows = null;
      for (const p of writings) {
        const opened = !!pad && pad.page === p.id;
        const newOne = this._becomesNew(p, `${LEFT_BLOCK} ${BECAME}`, { bloco: block, ...(opened ? { acao: null } : {}) });
        if (opened) follows = newOne;
      }
      for (const p of theyLeave) this._release(p.id);
      if (!pad) return;
      if (follows) return this._continuesAt(follows, pos);
      const screen = this._view().name;
      if (screen === "block") this._go("/blocos", true);
      else this._enterView();
      if (!fromHere && !writings.length && (screen === "block" || screen === "now")) this._showToast(LEFT_BLOCK);
    }

    /** O Desfazer do Apagar bloco, aqui ou em outro aparelho: ele volta com as folhas e o que estava marcado no Agora. */
    _restoreBlock({ block, pages, marks, wifi }) {
      const ids = new Set(pages.map((p) => p.id));
      for (const p of pages) {
        this._dropped.delete(p.id);
        this._gone.delete(p.id);
        this._confirms(p);
      }
      this._data = { ...this._data, pages: [...this._data.pages.filter((p) => !ids.has(p.id)), ...pages], marks: { ...(this._data.marks || {}), ...(marks || {}) }, wifi: { ...(this._data.wifi || {}), ...(wifi || {}) } };
      this._putBlock(block);
    }

    // ------------------------------------------------------------ escrever e salvar

    _onInkText(text) {
      const pad = this._pad;
      if (!pad) return;
      this._lastTyped = Date.now();
      let page = pad.page !== "new" ? this._page(pad.page) : null;
      if (!page) {
        if (!text.trim()) return;
        const now = Date.now();
        page = { id: newId(), block: pad.block, text, times: [], created: now, updated: now };
        this._putPage(page);
        pad.virou = page.id; // a foto pedida nesta folha nova, que ainda não chegou, entra nela (photos.js)
        this._pad = { ...pad, page: page.id };
        // quem escreve continua no editor, e não na vista das caixas; a folha virada com o teclado aberto ainda dizia a de antes
        if (this._editing != null) this._editing = page.id;
      } else {
        this._putPage({ ...page, text });
      }
      this._queueSave(page.id);
    }

    _queueSave(id, delay = SAVE_DELAY) {
      const p = this._page(id);
      if (p && p.text.length > MAX_TEXT) this._distributes(p);
      const s = this._saving.get(id) || { timer: null, inflight: 0, dirty: false };
      s.dirty = true;
      clearTimeout(s.timer);
      s.timer = setTimeout(() => this._flushSave(id), delay);
      this._saving.set(id, s);
      if (!this._canSend()) this._storesHere(id);
    }

    /**
     * O que passa do tamanho de uma folha segue em folhas novas, logo depois dela, cortado no fim de uma linha. Antes, um texto
     * comprido colado aparecia inteiro e o servidor recusava: parecia salvo.
     */
    _distributes(page) {
      const pos = this._padOpen(page.id) ? this._whereToWrite() : null;
      const cutoffs = splitText(page.text);
      // o lugar no bloco é a hora em que a folha nasceu: as partes, 1 ms depois uma da outra, e sempre antes da seguinte
      const following = this._pagesOf(page.block).find((p) => byCreated(page, p) < 0);
      const step = following ? Math.min(1, (following.created - page.created) / cutoffs.length) : 1;
      const parts = cutoffs.map(({ de: src, texto: text }, i) => ({
        de: src,
        folha: i ? { id: newId(), block: page.block, text: text, times: [], created: page.created + i * step, updated: Date.now() } : { ...page, text: text },
      }));
      for (const x of parts) this._putPage(x.folha);
      for (const x of parts.slice(1)) this._queueSave(x.folha.id, 0);
      if (parts.length > 1) this._showToast(`O texto não cabe numa folha só: ficou em ${parts.length} folhas seguidas.`);
      if (pos == null) return;
      const where = parts.findLast((x) => x.de <= pos);
      this._continuesAt(where.folha, pos - where.de);
    }

    async _flushSave(id) {
      const s = this._saving.get(id);
      if (!s) return;
      clearTimeout(s.timer);
      s.timer = null;
      if (!s.dirty) return;
      const page = this._page(id);
      if (!page) return this._release(id);
      this._storesHere(id); // guardado aqui antes de ir: a conexão pode cair no caminho, e o app, fechar
      if (s.inflight || !this._canSend()) return;
      s.dirty = false;
      s.caixas = false;
      const sheet = { id, text: page.text };
      if (this._base.has(id)) Object.assign(sheet, { base: this._base.get(id), antes: this._before.get(id) });
      else Object.assign(sheet, { block: page.block, created: page.created, times: page.times || [], ...(page.dur ? { dur: page.dur } : {}), ...(page.fotos ? { fotos: page.fotos } : {}) }); // nova, ou de volta pelo Desfazer: inteira
      await this._submit(id, s, () => this.api.savePage(sheet));
    }

    /** Um pedido que muda o texto da folha (o texto inteiro, ou só uma caixa), e o que fazer com a resposta. */
    async _submit(id, s, request) {
      s.sentText = this._page(id).text;
      s.inflight++;
      let saves = null;
      let error = null;
      try {
        saves = await request();
      } catch (err) {
        error = err;
      }
      s.inflight--;
      if (this._saving.get(id) !== s) return; // a folha saiu, ou tudo foi trocado, enquanto a resposta vinha
      if (s.deleteAfter && !s.inflight) return this._deletesThere(id, s.deleteAfter, error);
      if (error && error.code === "gone") {
        s.dirty = true; // não entrou
        return this._sheetLeft(id);
      }
      if (error && error.code === "changed" && error.page) {
        this._showToast(error.message);
        saves = error.page;
        error = null;
      }
      if (s.inflight) return; // outra caixa no ar: a última resposta traz as duas
      if (error && error.code === "conflict" && error.page) return this._resolveConflict(id, error.page);
      if (error) {
        s.dirty = true; // continua guardado aqui: vai com a próxima letra ou quando a conexão voltar
        this._storesHere(id);
        if (error.code !== "disconnected") this._showToast(failedMsg("Não consegui salvar a folha", error));
        return;
      }
      // o que foi escrito enquanto a resposta vinha se junta com ela (nela pode vir o que outra pessoa escreveu)
      const cur = this._page(id);
      const text = cur.text === s.sentText ? saves.text : doMerge(s.sentText, cur.text, saves.text);
      if (text == null) return this._resolveConflict(id, saves);
      this._confirms(saves);
      s.sentText = null;
      this._putSheet({ ...saves, text, times: cur.times, block: cur.block });
      if (text !== saves.text) {
        if (!s.timer) this._queueSave(id, 200);
        return;
      }
      clearTimeout(s.timer);
      this._saving.delete(id);
      this._forgetsHere(id);
    }

    /** Ticks (or unticks) the box of a line, out of the editor: só a linha vai (duas pessoas na mesma lista não se atropelam). */
    async _tickLine(id, n) {
      const page = this._page(id);
      const row = page ? page.text.split("\n")[n] : null;
      const c = row == null ? null : checkOf(row);
      if (!c) return;
      this._haptic("light");
      this._putPage({ ...page, text: toggleCheck(page.text, n) });
      const s = this._saving.get(id) || { timer: null, inflight: 0, dirty: false };
      // com texto daqui a salvar, a caixa vai com ele
      if (!this._canSend() || !this._base.has(id) || s.dirty || s.timer || (s.inflight && !s.caixas)) return this._queueSave(id, 300);
      s.caixas = true;
      this._saving.set(id, s);
      this._storesHere(id);
      await this._submit(id, s, () => this.api.checkLine(id, n, row.slice(c.len), !c.done));
    }

    // ------------------------------------------------------------ nada se perde

    /** A folha está aberta no caderno à vista. */
    _padOpen(id) {
      return !!(this._pad && this._pad.page === id && ["block", "now"].includes(this._view().name));
    }

    /** A letra da folha em que está o cursor de quem escreve (null: ninguém está escrevendo). */
    _whereToWrite() {
      const ta = this._inkFocused();
      return ta ? this._absOf(ta, ta.selectionStart) : null;
    }

    /** O caderno passa para a folha, e quem estava escrevendo continua nela, com o cursor na letra `pos`. */
    async _continuesAt(page, pos) {
      if (this._pad && this._pad.block === page.block) this._pad = { ...this._pad, page: page.id };
      else await this._openPage(page.block, page.id);
      if (pos == null) return;
      this._editing = page.id;
      if (this._spread()) this._caretAbs = pos; // o caderno aberto em duas páginas: o _measureSplit põe
      await this.updateComplete;
      const ta = this._inkFocused() || this.renderRoot.querySelector(".pad textarea.ink");
      if (!ta || this._spread()) return;
      if (ta !== this._inkFocused()) ta.focus({ preventScroll: true });
      ta.setSelectionRange(pos, pos);
      this._scrollToCaret(ta, pos);
    }

    /**
     * O texto de uma folha que não dá mais para salvar nela vira uma folha nova, no fim do mesmo bloco ou, se ele saiu, do
     * primeiro. acao: o botão do aviso (o de sempre abre a folha nova; null, nenhum); bloco: o que saiu.
     */
    _becomesNew(p, notice, { acao: action, bloco: block } = {}) {
      const home = this._block(p.block) || this._blocks().find((b) => this._mine(b)) || this._blocks()[0];
      if (!home) {
        // não sobrou bloco nenhum: um novo, com o nome e a cor do que saiu
        const { name = "Novo bloco", color, paper } = block || {};
        this.api
          .saveBlock({ name, color, paper })
          .then((b) => (this._putBlock(b), this._becomesNew(p, notice)))
          .catch(() => this._keepsHere(p.id, { block: "", text: p.text, created: p.created })); // fica para a próxima vez que o app abrir
        return null;
      }
      const now = Date.now();
      const newOne = { id: newId(), block: home.id, text: p.text, times: [], ...(p.fotos ? { fotos: p.fotos } : {}), created: now, updated: now };
      this._putPage(newOne);
      this._queueSave(newOne.id, 0);
      this._showToast(notice, action === undefined ? { label: "Ver", run: () => this._openPage(newOne.block, newOne.id) } : action);
      return newOne;
    }

    /** Outra pessoa mudou a mesma linha: ficam as duas versões, a de lá na folha e a daqui numa folha nova. */
    _resolveConflict(id, server) {
      const myOwn = this._page(id);
      const opened = this._padOpen(id);
      const pos = opened ? this._whereToWrite() : null;
      this._release(id);
      this._confirms(server);
      if (!myOwn.text.trim() || myOwn.text === server.text) return this._putSheet(server);
      // quem está escrevendo continua na versão dele: as próximas letras não fazem outra cópia
      const action = opened ? { label: "Ver a outra", run: () => this._openPage(server.block, id) } : undefined;
      const newOne = this._becomesNew({ ...myOwn, block: server.block }, CHANGED, { acao: action });
      this._putPage(server);
      if (newOne && opened) this._continuesAt(newOne, pos);
    }

    // ------------------------------------------------------------ os horários, o bloco e apagar

    /** Save page fields other than the text (times, block) right away. */
    async _savePageMeta(id, changes) {
      const page = this._page(id);
      if (!page) return null;
      const back = Object.fromEntries(Object.keys(changes).map((k) => [k, page[k]]));
      this._putPage({ ...page, ...changes });
      if (!this._base.has(id) && !this._canSend()) {
        this._queueSave(id); // não chegou ao servidor: vai inteira, com isto
        return this._page(id);
      }
      const s = this._saving.get(id);
      if (s && (s.timer || s.dirty)) await this._flushSave(id);
      try {
        const saved = await this.api.savePage({ id, ...(this._base.has(id) ? {} : { block: page.block, text: page.text, created: page.created }), ...changes });
        const cur = this._page(id);
        if (cur && this._isDirty(id)) this._putPage({ ...saved, text: cur.text });
        else if (cur) {
          this._confirms(saved);
          this._putSheet(saved);
        }
        return saved;
      } catch (err) {
        const cur = this._page(id);
        if (cur) this._putPage({ ...cur, ...back });
        this._showToast(`Não consegui salvar: ${err.message}`);
        return null;
      }
    }

    /** Tira a folha da tela; o caderno aberto nela vai para a de antes (ou a primeira, ou uma em branco). */
    _dropPageLocally(id) {
      const page = this._page(id);
      this._release(id);
      if (page) this._removePage(id);
      this._putWifi(id, null);
      if (!this._pad || this._pad.page !== id) return;
      const list = this._pagesOf(this._pad.block);
      const before = page ? list.filter((p) => byCreated(p, page) < 0) : list;
      this._pad = { ...this._pad, page: before.length ? before[before.length - 1].id : list.length ? list[0].id : "new" };
    }

    /** Apaga a folha (calada: a em branco, ao sair dela). Sem conexão, ela fica na tela, e devolve false. */
    _deletePage(id, silent = false) {
      const s = this._saving.get(id);
      const back = { page: this._page(id), base: this._base.get(id), antes: this._before.get(id), calada: silent, wifi: this._wifiOf(id) };
      const known = this._base.has(id);
      if (known && !this._online) {
        if (!silent) this._showToast(DID_NOT_DELETE);
        return false;
      }
      this._dropped.add(id);
      this._dropPageLocally(id);
      if (s && s.inflight) {
        s.deleteAfter = back;
        this._saving.set(id, s);
      } else if (known) this._deletesThere(id, back);
      return true;
    }

    /** Apaga no servidor. Não deu: a folha volta para a tela (antes, sumia daqui e aparecia de novo depois). */
    async _deletesThere(id, back, saveFailed = null) {
      this._saving.delete(id);
      if (saveFailed && back.base == null) return; // nunca chegou lá
      try {
        await this.api.deletePage(id);
        this._gone.add(id);
      } catch (err) {
        if (!this._dropped.delete(id)) return; // o Desfazer já a trouxe
        this._putPage(back.page);
        if (back.wifi) this._putWifi(id, back.wifi);
        if (back.base != null) this._confirms({ id, updated: back.base, text: back.antes });
        if (back.page.text !== back.antes) this._queueSave(id);
        if (!back.calada) this._showToast(err.code === "disconnected" ? DID_NOT_DELETE : `Não consegui apagar a folha: ${err.message}`);
      }
    }

    /** O Desfazer do Apagar folha: ela volta inteira (o texto, os horários, o Fica no Agora, o lugar no bloco, o que estava marcado e o Wi-Fi). */
    async _undoDelete(page, wifi = null) {
      const s = this._saving.get(page.id);
      if (s) s.deleteAfter = null;
      const brands = (this._data.marks || {})[page.id];
      this._dropped.delete(page.id);
      this._gone.delete(page.id);
      this._putPage(page);
      this._queueSave(page.id, 0);
      if (wifi) this._putWifi(page.id, wifi); // antes de abrir: só com o Wi-Fi, a folha não é uma em branco
      // na tela dela, ou no Agora que mostra o bloco dela; de outro bloco, a folha volta para o lugar sem trocar a que está à vista
      const v = this._view();
      if (v.name === "block" ? v.id === page.block : v.name !== "now" || (this._pad && this._pad.block === page.block)) this._setPad({ block: page.block, page: page.id });
      if (!brands && !wifi) return;
      await this._flushSave(page.id);
      if (!this._base.has(page.id)) return;
      if (wifi) this._restoreWifi({ [page.id]: wifi });
      if (brands) for (const row of brands.lines) this.api.markLine(page.id, brands.at, row, true).catch(() => {});
    }

    /** O Wi-Fi da visita de uma folha, ou undefined. */
    _wifiOf(id) {
      return ((this._data && this._data.wifi) || {})[id];
    }

    /** Põe (ou tira, sem `wifi`) na tela. Quando volta, a senha volta escondida. */
    _putWifi(id, wifi) {
      if (!wifi && this._senhaVista === id) this._senhaVista = "";
      const { [id]: before, ...otherItems } = (this._data && this._data.wifi) || {};
      if (wifi || before) this._data = { ...this._data, wifi: wifi ? { ...otherItems, [id]: wifi } : otherItems };
    }

    /** Uma folha sem texto, sem horário e sem Wi-Fi: não fica guardada. */
    _isBlank(p) {
      return !p.text.trim() && !(p.times || []).length && !this._wifiOf(p.id);
    }

    /** Leaving a page: save it now, and throw away blank pages. */
    _leave(pad) {
      if (!pad || !pad.page || pad.page === "new") return;
      const p = this._page(pad.page);
      if (!p) return;
      if (this._isBlank(p)) this._deletePage(p.id, true);
      else if (this._saving.has(p.id)) this._flushSave(p.id);
    }
  };

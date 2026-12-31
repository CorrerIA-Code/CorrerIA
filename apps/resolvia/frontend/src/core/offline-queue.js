// 2.184.0 (RE-R03; a ideia dizia: "No mercado o sinal cai. A tarefa anotada ou
// marcada não pode se perder"): a fila de quem está sem conexão. O item novo e o que foi marcado ficam guardados no aparelho
// (o localStorage, resolvia-fila), aparecem no cartão «Vai quando a conexão voltar» e são mandados uma vez só:
// - o item novo leva o número do pedido (services/only-once.js, no servidor) e o que a lista tinha antes (o tentou do save.js): a
//   resposta que se perdeu no caminho não põe em dobro;
// - o marcado só vai se o item continua na lista e do jeito que estava: o que repete e já voltou com outro prazo não é
//   concluído outra vez;
// - o que não foi aceito (a lista saiu, o Home Assistant recusou) fica no cartão, com o motivo, até a pessoa resolver.
// Com o app aberto em duas telas do aparelho, uma só manda (resolvia-fila-vez). A janela aberta por outro app (window-only.js) não
// usa a fila: quem a abriu espera a resposta. O Editar, o Apagar e o Mover continuam esperando com a janela aberta.
// Mixed into <resolvia-panel>.
import { html, nothing, repeat } from "../../vendor/lit-all.min.js";
import { F, has, clip, dueInfo, colorVars, keyOf, isDone, why, withWhy, fromNet, number, FAILED_MSG, taskOrItem } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { stepsOk } from "../components/steps.js";


const QUEUE_KEY = "resolvia-fila";
const TURN_KEY = "resolvia-fila-vez";
/** Quem está mandando avisa a cada item; parado por este tempo (a tela fechou no meio), a outra tela pode mandar. */
const PER_TURN_MS = 60000;
const AGAIN_MS = 15000;
/** A lista que não aparece (o Home Assistant acabou de voltar e a integração dela ainda abre): 5 minutos até dizer. */
const TIMES = 20;

const le = (key) => {
  try {
    return JSON.parse(globalThis.localStorage.getItem(key));
  } catch {
    return null;
  }
};
const writes = (key, v) => {
  try {
    globalThis.localStorage.setItem(key, JSON.stringify(v));
    return true;
  } catch {
    return false; // a aba anônima, ou o aparelho cheio: a tela faz como antes, e diz que não foi
  }
};
const stored = () => {
  const xs = le(QUEUE_KEY);
  return Array.isArray(xs) ? xs.filter((e) => e && e.id && e.lista) : [];
};

export const QueueMixin = (Base) =>
  class extends Base {
    connectedCallback() {
      super.connectedCallback();
      this._filaOuve = (ev) => {
        if (ev.type === "online") return this._queueLater(1000);
        if (ev.key !== QUEUE_KEY) return;
        this._fila = null; // a outra tela do aparelho mexeu
        this.requestUpdate();
      };
      for (const t of ["storage", "online"]) window.addEventListener(t, this._filaOuve);
      if (this.hass) this._queueLater(1500);
    }

    disconnectedCallback() {
      super.disconnectedCallback();
      for (const t of ["storage", "online"]) window.removeEventListener(t, this._filaOuve);
      clearTimeout(this._filaT);
      clearTimeout(this._perguntaT);
    }

    // ------------------------------------------------------------ o que está guardado no aparelho

    _usesQueue() {
      return !this._dialog;
    }

    /** O app ou o Home Assistant fora, como a tela sabe. */
    _noNetwork() {
      return !!this.hass && (this.hass.connected === false || this.hass.ha === false);
    }

    /** O celular sem sinal: a conexão leva um tempo para cair, e o aparelho já sabe (não espera a resposta que não vem). */
    _noSignal() {
      return this._noNetwork() || (typeof navigator !== "undefined" && navigator.onLine === false);
    }

    /** De quem é: num tablet da casa, o que a Ana marcou não vai com o nome do Beto. */
    _queueOf() {
      const u = this.hass && this.hass.user;
      return (u && (u.id || u.name)) || "";
    }

    /** O que espera, de quem está usando o app. */
    _theQueue() {
      if (!this._fila) this._fila = stored();
      const me = this._queueOf();
      return this._fila.filter((e) => e.quem === me);
    }

    _inQueue(id) {
      return this._theQueue().find((e) => e.id === id) || null;
    }

    /** Muda a fila a partir do que está guardado agora. False: o aparelho não guarda. */
    _touchQueue(fn) {
      const xs = fn(stored());
      if (!writes(QUEUE_KEY, xs)) return false;
      this._fila = xs;
      this.requestUpdate();
      return true;
    }

    /** Põe na fila; null: este aparelho não guarda. */
    _enqueue(data) {
      const e = { id: number(), quem: this._queueOf(), ...data };
      if (!this._touchQueue((xs) => [...xs.filter((x) => x.id !== e.id), e])) return null;
      this._queueLater(1000); // o aparelho pode ter dito «sem sinal» com a casa ao alcance
      return e;
    }

    _changeInQueue(id, more) {
      return this._touchQueue((xs) => xs.map((x) => (x.id === id ? { ...x, ...more } : x)));
    }

    _leaveQueue(id) {
      return this._touchQueue((xs) => xs.filter((x) => x.id !== id));
    }

    // ------------------------------------------------------------ o item novo

    /**
     * O Adicionar sem conexão: o item fica na fila com tudo o que a pessoa escolheu, e a janela segue como se tivesse ido (outro:
     * limpa, para o próximo). False: não é caso de fila, e a janela fica aberta com o motivo.
     */
    _storesNew(s, f, list, newItem, t, other) {
      if (!this._usesQueue() || f.photosBusy > 0 || s.faltou.some((x) => !x.rede)) return false;
      const rooms = this._formRooms(f);
      const data = { points: f.points || 0, room: rooms[0] || null, rooms, equips: this._equipsOn() ? f.equips || [] : [], ext: f.ext || null, photos: f.photos || [], passos: stepsOk(f.passos), chegar: f.chegar || [] };
      for (const k of ["tempo", "dono", "folha"]) if (f[k]) data[k] = f[k]; // quanto tempo leva, de quem é e como se faz
      const e = this._enqueue({ tipo: "novo", lista: list.id, nomeLista: list.name, nome: newItem.summary, novo: newItem, tentou: t.tentou, pedido: t.pedido, regra: this._repSpec(f), dados: data });
      if (!e) return false;
      if (f.daFila) this._leaveQueue(f.daFila);
      this._saveEnd(s);
      this._lastList(list.id);
      const here = this._saveHere(s);
      if (here && other) this._opensOther(() => this._openAdd(list.id, { room: f.room || null, rooms: this._pickedRooms(f), equips: f.equips || [] }));
      else if (here) this._closeSheet();
      this._showToast(`Vai quando a conexão voltar${here && other ? ". Pode adicionar o próximo." : ""}`);
      return true;
    }

    /** O toque num item novo da fila: a janela dele, para mudar antes de ir ou, no recusado, escolher outra lista. */
    _openFromQueue(e) {
      if (this._mandandoId === e.id) return;
      const { summary, description, date, time } = e.novo;
      this._openAdd(e.lista, { summary, description, date, time, ...this._repForm(e.regra), ...e.dados, tentou: e.tentou, pedido: e.pedido, daFila: e.id });
    }

    // ------------------------------------------------------------ o que foi marcado

    /** Antes de marcar ou desmarcar: o que esperava deste item dá lugar ao toque de agora. Devolve o que havia. */
    _removeMark(listId, key) {
      const e = this._theQueue().find((x) => x.tipo === "feito" && x.lista === listId && x.key === key);
      if (e) this._leaveQueue(e.id);
      return e || null;
    }

    /** Marcado sem conexão (antes: o que o _removeMark devolveu; tentou: foi mandado, e a resposta não veio). */
    _markInQueue(list, item, status, before = null, didTry = false) {
      if (!this._usesQueue()) return false;
      const was = before && !before.posto ? before.era : isDone(item) ? "completed" : "needs_action";
      if (was === status && !didTry && !(before && before.tentou)) return true; // desmarcou o que não tinha ido: nada a mandar
      const e = this._enqueue({
        tipo: "feito",
        lista: list.id,
        nomeLista: list.name,
        nome: item.summary || "",
        key: keyOf(item),
        uid: item.uid || null,
        due: item.due || null,
        volta: !!(this._ruleFor(list.id, item) || this._mirrored(list.id, item.uid)),
        status,
        era: was,
        tentou: didTry || !!(before && before.tentou),
      });
      if (!e) return false;
      this._showToast("Vai quando a conexão voltar", status === "completed" ? { label: "Desfazer", run: () => this._unmarks(e, list, item) } : null);
      return true;
    }

    /** O Desfazer de uma marca: o que não foi sai da fila; o que já foi é desmarcado como sempre. */
    _unmarks(e, list, item) {
      const still = this._inQueue(e.id);
      if (!still || still.posto || still.tentou || this._mandandoId === e.id) return this._toggle(list, { ...item, status: e.status });
      this._leaveQueue(e.id);
      this._patchItem(e.lista, e.key, { status: e.era });
    }

    /** O que repete e já voltou com o próximo prazo: alguém fez, e o de agora é outra vez. */
    _alreadyBack(e, item) {
      return !!e.volta && (item.due || null) !== e.due;
    }

    /** O que a pessoa marcou e não foi continua marcado por cima do que o servidor manda. */
    _paintQueue(listId, items) {
      const mineList = this._theQueue().filter((e) => e.tipo === "feito" && e.lista === listId && !e.erro);
      if (!mineList.length) return items;
      return items.map((i) => {
        const e = mineList.find((x) => x.key === keyOf(i));
        return e && !this._alreadyBack(e, i) ? { ...i, status: e.status } : i;
      });
    }

    // ------------------------------------------------------------ mandar

    /** Daqui a ms, manda o que espera (nada esperando: nada). */
    _queueLater(ms = AGAIN_MS) {
      clearTimeout(this._filaT);
      if (this._usesQueue() && this._theQueue().some((e) => !e.erro)) this._filaT = setTimeout(() => this._sendQueue(), ms);
    }

    /** Com o app aberto em duas telas deste aparelho, uma só manda. */
    async _takesTurn() {
      this._filaEu = this._filaEu || number();
      const v = le(TURN_KEY);
      if (v && v.p !== this._filaEu && v.ate > Date.now()) return false;
      this._storesTurn();
      await new Promise((r) => setTimeout(r, 60)); // as duas pegaram juntas: vale a última que gravou
      return (le(TURN_KEY) || {}).p === this._filaEu;
    }

    _storesTurn() {
      writes(TURN_KEY, { p: this._filaEu, ate: Date.now() + PER_TURN_MS });
    }

    async _sendQueue() {
      if (this._mandando || !this._usesQueue() || this._noNetwork()) return; // de volta, o _voltou chama de novo
      this._mandando = true;
      const were = [];
      const refusedItems = [];
      const seenItems = new Set();
      try {
        while (await this._takesTurn()) {
          this._fila = null; // a outra tela pode ter mexido
          const isOpen = this._sheet && this._form ? this._form.daFila : ""; // o que a pessoa está mudando não vai
          const e = this._theQueue().find((x) => !x.erro && !seenItems.has(x.id) && x.id !== isOpen);
          if (!e) break;
          seenItems.add(e.id);
          this._mandandoId = e.id;
          const r = await this._sendOne(e);
          if (r.rede) break; // caiu de novo: o resto espera
          if (r.erro) refusedItems.push({ ...e, erro: r.erro });
          else if (r.texto) were.push(r.texto);
        }
      } catch (err) {
        // eslint-disable-next-line no-console
        console.error("ResolvIA:", err);
      } finally {
        this._mandando = false;
        this._mandandoId = "";
        if ((le(TURN_KEY) || {}).p === this._filaEu) writes(TURN_KEY, null);
        this.requestUpdate();
      }
      this._queueSays(were, refusedItems);
      this._askQueue();
      this._queueLater();
    }

    /** Um só. {texto}: foi, e o que dizer; {}: não havia nada a mandar, ou fica para a próxima; {rede}: caiu; {erro}: recusado. */
    async _sendOne(e) {
      const l = this._list(e.lista);
      if (!l || l.unavailable) {
        const times = (e.vezes || 0) + 1;
        if (times >= TIMES) return this._refused(e, l ? "A lista não está disponível agora." : "A lista não existe mais.");
        this._changeInQueue(e.id, { vezes: times });
        return {};
      }
      if (!l.items && !e.posto) return {}; // os itens dela ainda estão chegando
      return e.tipo === "novo" ? this._sendNew(e, l) : this._sendDone(e, l);
    }

    /** Recusado: fica no cartão com o motivo, e o marcado volta a ser como o servidor diz. */
    _refused(e, error) {
      this._changeInQueue(e.id, { erro: error, vezes: 0 });
      if (e.tipo === "feito") this._fetchItems(e.lista);
      return { erro: error };
    }

    /**
     * Os pedidos da fila têm a conta deles (s): o que não for não entra na da janela que a pessoa estiver salvando ao mesmo
     * tempo, nem vira um aviso solto. O resto é o próprio painel.
     */
    _withAccount(s) {
      return new Proxy(this, {
        get: (me, k) => (k === "_salvando" ? s : k === "requestUpdate" ? () => me.requestUpdate() : me[k]),
        set: (me, k, v) => {
          if (k !== "_salvando") me[k] = v;
          return true;
        },
      });
    }

    _didNotGo(e, s) {
      return s.faltou.some((x) => x.rede) ? { rede: true } : this._refused(e, (s.faltou[0] || {}).porque || FAILED_MSG);
    }

    async _sendNew(e, l) {
      const s = { faltou: [] };
      const me = this._withAccount(s);
      if (!e.posto) {
        if (!has(l.features, F.CREATE)) return this._refused(e, taskOrItem(l, "Esta lista não aceita tarefas novas.", "Esta lista não aceita itens novos."));
        const t = { tentou: e.tentou, pedido: e.pedido, guarda: () => this._changeInQueue(e.id, { tentou: t.tentou, pedido: t.pedido }) };
        if (!(await me._put(t, l, e.novo))) return this._didNotGo(e, s);
        this._changeInQueue(e.id, { posto: true }); // o item já está na lista: a próxima vez manda só o que faltar
      }
      const d = e.dados;
      if (e.regra) await me._setRule(l.id, { summary: e.nome, ...e.regra });
      if (d.points) await me._setTaskPoints(l.id, e.nome, d.points);
      if (d.rooms.length) await me._setTaskRoom(l.id, e.nome, d.rooms);
      if (d.equips.length) await me._setTaskEquip(l.id, e.nome, d.equips);
      if (d.ext) await me._setTaskExternal(l.id, e.nome, d.ext);
      if ((d.passos || []).length) await me._setTaskSteps(l.id, e.nome, d.passos);
      if ((d.chegar || []).length) await me._setTaskArrive(l.id, e.nome, d.chegar);
      if (d.photos.length) await me._setTaskPhotos(l.id, e.nome, d.photos);
      if (d.tempo) await me._saveTaskTime(l.id, e.nome, { tempo: d.tempo });
      if (d.dono) await me._saveTaskOwner(l.id, e.nome, { dono: d.dono });
      if (d.folha) await me._saveTaskSheet(l.id, e.nome, { folha: d.folha });
      if (s.faltou.some((x) => x.rede)) return { rede: true };
      this._leaveQueue(e.id);
      const missing = s.faltou.map((x) => x.oque).filter(Boolean).join(", ");
      return { texto: missing ? `“${clip(e.nome, 28)}” foi adicionado. Faltou salvar ${missing}. ${s.faltou[0].porque}` : `Adicionado em ${clip(l.name, 28)}` };
    }

    async _sendDone(e, l) {
      const s = { faltou: [] };
      if (!e.posto) {
        let items;
        try {
          items = ((await this.hass.callWS({ type: "todo/item/list", entity_id: l.id })) || {}).items || [];
        } catch (err) {
          return fromNet(err) ? { rede: true } : this._refused(e, why(err));
        }
        const i = items.find((x) => keyOf(x) === e.key);
        const isReady = !i || (isDone(i) ? "completed" : "needs_action") === e.status || this._alreadyBack(e, i);
        if (isReady && !(i && e.tentou)) {
          // apagado, ou outra pessoa fez antes: nada a mandar
          this._leaveQueue(e.id);
          this._setItems(l.id, items);
          return {};
        }
        if (!isReady) {
          this._changeInQueue(e.id, { tentou: true }); // sem a resposta, da outra vez se sabe que foi daqui
          if (!(await this._withAccount(s)._call("update_item", { item: e.key, status: e.status }, l.id))) return this._didNotGo(e, s);
        }
        if (!this._inQueue(e.id)) return {}; // a pessoa desmarcou no meio
        this._changeInQueue(e.id, { posto: true });
      }
      return this._sendPoints(e, l);
    }

    /** Os pontos do que foi concluído sem conexão, como no toque (o _toggle). */
    async _sendPoints(e, l) {
      const item = { uid: e.uid, summary: e.nome };
      const before = this._pts;
      await this._loadPoints();
      if (!this._pts) this._pts = before;
      const pointList = this._pointsOf(l.id, e.nome, e.uid);
      if (e.status !== "completed") {
        if (pointList || this._mirrored(l.id, e.uid)) this._takePoints(l, item);
        this._leaveQueue(e.id);
        return { texto: `Pendente: ${clip(e.nome, 30)}` };
      }
      let text = `Concluído: ${clip(e.nome, 30)}`;
      if (pointList) {
        try {
          const r = await this.hass.callWS({ type: "resolvia/points/done", entity_id: l.id, uid: e.uid, summary: e.nome, done: true });
          if (r && r.ask) (this._perguntas = this._perguntas || []).push({ l, item, texto: text });
          else if (r && r.points) text = `Concluído por ${r.who} · +${r.points}`;
        } catch (err) {
          if (fromNet(err)) return { rede: true };
          text = `${text}. ${withWhy("Os pontos não foram.", err)}`;
        }
      }
      this._leaveQueue(e.id);
      return { texto: text };
    }

    /** Um aviso só para tudo o que foi e o que não foi. */
    _queueSays(were, refusedItems) {
      const wasDone = were.length > 1 ? `${were.length} enviados` : were[0] || "";
      const no = !refusedItems.length ? "" : refusedItems.length > 1 ? `Não deu para mandar ${refusedItems.length}: o motivo está no Agora.` : `Não deu para mandar “${clip(refusedItems[0].nome, 28)}”. ${refusedItems[0].erro}`;
      const text = [wasDone && no ? `${wasDone}.` : wasDone, no].filter(Boolean).join(" ");
      if (text) this._showToast(text);
    }

    /** O «Quem fez?» do que foi concluído sem conexão: um por vez, e nunca por cima de uma janela aberta. */
    _askQueue() {
      clearTimeout(this._perguntaT);
      const ps = this._perguntas || [];
      if (ps.length && !this._sheet) {
        const { l, item, texto: text } = ps.shift();
        this._givePoints(l, item, text, null);
      }
      if (ps.length) this._perguntaT = setTimeout(() => this._askQueue(), 1500);
    }

    // ------------------------------------------------------------ o cartão

    /** Quantos pedem uma ação da pessoa (o número em vermelho do Agora). */
    _stuckQueue() {
      return this._usesQueue() ? this._theQueue().filter((e) => e.erro).length : 0;
    }

    /** O Tentar de novo do cartão. */
    _queueAgain() {
      this._haptic("light");
      const me = this._queueOf();
      const allLists = new Set(this._theQueue().filter((e) => e.erro && e.tipo === "feito").map((e) => e.lista));
      this._touchQueue((xs) => xs.map((x) => (x.quem === me && x.erro ? { ...x, erro: "" } : x)));
      for (const id of allLists) this._setItems(id, this._items.get(id) || []); // marcado de novo na tela
      this._queueLater(0);
    }

    /** O X da linha: o item novo não vai (com o Desfazer); o marcado volta a ser como era. */
    _deletesFromQueue(e) {
      if (this._mandandoId === e.id) return;
      this._haptic("light");
      this._leaveQueue(e.id);
      if (e.tipo === "novo") return this._showToast(taskOrItem(this._list(e.lista), "Tarefa apagada", "Item apagado"), { label: "Desfazer", run: () => this._enqueue(e) });
      if (!e.erro) this._patchItem(e.lista, e.key, { status: e.era });
    }

    /** O que espera a conexão: no Agora e em Tarefas, tudo; na tela de uma lista, o dela. */
    _renderQueue(listId = "") {
      const xs = this._usesQueue() ? this._theQueue().filter((e) => !e.posto && (!listId || e.lista === listId)) : [];
      if (!xs.length) return nothing;
      const idle = xs.filter((e) => e.erro).length;
      const so = idle === xs.length;
      return html`<div class="panel items queue" data-card="fila">
        <div class="more-head"><span class="more-ic ${so ? "late" : ""}" aria-hidden="true">${icon(so ? "circle-alert" : "wifi-off")}</span><h2>${so ? "Não deu para mandar" : "Vai quando a conexão voltar"}</h2><small class="mh-count">${xs.length}</small></div>
        ${repeat(xs, (e) => e.id, (e) => this._renderFromQueue(e, !listId))}
        ${idle ? html`<div class="btn-row sec-actions"><button class="btn outline sm" @click=${() => this._queueAgain()}>${icon("rotate-cw")}Tentar de novo</button></div>` : nothing}
      </div>`;
    }

    _renderFromQueue(e, withList) {
      const l = this._list(e.lista);
      const newItem = e.tipo === "novo";
      const done = e.status === "completed";
      const due = newItem && e.novo.date && this._dueOn() ? dueInfo(e.novo.time ? `${e.novo.date}T${e.novo.time}:00` : e.novo.date) : null;
      const opens = newItem ? () => this._openFromQueue(e) : null;
      return html`<div class="item" data-key=${e.id} style=${withList && l ? colorVars(l.color, this._dark) : ""}>
        <span class="queue-ic" aria-hidden="true">${icon(newItem ? "plus" : done ? "check" : "rotate-ccw")}</span>
        <div class="it-body" @click=${() => opens && opens()}>
          <div class="it-text" ?data-abre=${newItem} role=${newItem ? "button" : nothing} tabindex=${newItem ? "0" : nothing} @keydown=${(ev) => opens && this._key(ev, opens)}>${e.nome}</div>
          ${e.erro ? html`<div class="it-why">${icon("circle-alert")}<span>${e.erro}</span></div>` : nothing}
          <div class="chips">
            ${withList ? html`<span class="tag ${l ? "list" : ""}">${icon((l && l.icon) || "list-checks")}${l ? l.name : e.nomeLista}</span>` : nothing}
            <span class="tag">${icon(newItem ? "list-plus" : done ? "circle-check" : "rotate-ccw")}${newItem ? "Novo" : done ? "Concluído" : "Pendente"}</span>
            ${due ? html`<span class="tag ${due.tone === "late" || due.tone === "today" ? due.tone : ""}">${icon(due.time ? "clock" : "calendar")}${due.text}</span>` : nothing}
          </div>
        </div>
        <button type="button" class="icon-btn" ?disabled=${this._mandandoId === e.id} aria-label=${newItem ? `Apagar ${e.nome}` : `Não mandar ${e.nome}`} @click=${() => this._deletesFromQueue(e)}>${icon("x")}</button>
      </div>`;
    }
  };

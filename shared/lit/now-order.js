// Agora › Ordem dos cartões, no ResolvIA e no CronologIA: arrastar, subir, descer, tirar e pôr de volta.

export const NowOrderBase = (Base) =>
  class extends Base {
    /**
     * Ordem dos cartões pela alça, como os itens de uma lista (o _dragStart). Também como nos itens, perto da borda (aqui, o título e o pé, que
     * ficam presos) a janela rola sozinha: com as listas do Relatório na ordem, a última linha não chegava ao alto. O «row-move» é o Alt com as
     * setas (accessibility.js): uma posição, sem arrastar.
     */
    _cardDragStart(ev, drop = (id, to) => this._dropNowCard(id, to)) {
      if (ev.button > 0) return;
      const handle = ev.currentTarget;
      const row = handle.closest(".nc-row");
      const rows = [...row.parentElement.querySelectorAll(":scope > .nc-row")];
      const index = rows.indexOf(row);
      if (index < 0 || rows.length < 2) return;
      if (ev.type === "row-move") {
        const next = rows[index + ev.detail.step];
        if (next) drop(row.dataset.card, next.dataset.card);
        return;
      }
      ev.preventDefault();
      const sheet = row.closest(".sheet");
      const [head, foot] = [".sheet-head", ".sheet-actions"].map((q) => sheet.querySelector(`:scope > ${q}`));
      const from = sheet.scrollTop;
      const max = sheet.scrollHeight - sheet.clientHeight; // medido antes: a linha que passa do pé faria a janela crescer
      const rects = rows.map((r) => r.getBoundingClientRect());
      const mids = rects.map((r) => r.top + r.height / 2);
      const st = { y: ev.clientY, lastY: ev.clientY, target: index, raf: 0 };
      try {
        handle.setPointerCapture(ev.pointerId);
      } catch {
        /* sem captura */
      }
      row.classList.add("dragging");
      rows.forEach((r, i) => i !== index && r.classList.add("shifting"));
      const layout = () => {
        const d = st.lastY - st.y + (sheet.scrollTop - from);
        row.style.transform = `translateY(${d}px)`;
        let t = 0;
        for (let i = 0; i < rows.length; i++) if (i !== index && mids[i] < mids[index] + d) t++;
        st.target = t;
        rows.forEach((r, i) => {
          if (i === index) return;
          const vai = index < t && i > index && i <= t ? -1 : t < index && i >= t && i < index ? 1 : 0;
          // Pela altura da linha levada (era a do vizinho: um nome de duas linhas encostava no de baixo)
          r.style.transform = vai ? `translateY(${vai * rects[index].height}px)` : "";
        });
      };
      const autoScroll = () => {
        const box = sheet.getBoundingClientRect();
        const edge = 48; // meia linha das mais altas: rola quando ela encosta no título ou no pé
        const top = Math.max(box.top, head.getBoundingClientRect().bottom) + edge;
        const bottom = Math.min(box.bottom, foot.getBoundingClientRect().top) - edge;
        // só para o lado em que a linha foi: pegar a que já está na borda não rola nada
        const over = st.lastY < Math.min(st.y, top) ? st.lastY - top : st.lastY > Math.max(st.y, bottom) ? st.lastY - bottom : 0;
        const to = Math.max(0, Math.min(max, sheet.scrollTop + Math.sign(over) * Math.min(10, Math.ceil(Math.abs(over) / 6))));
        if (over && to !== sheet.scrollTop) {
          sheet.scrollTop = to;
          layout();
        }
        st.raf = requestAnimationFrame(autoScroll);
      };
      st.raf = requestAnimationFrame(autoScroll);
      const move = (e) => {
        st.lastY = e.clientY;
        layout();
      };
      const end = () => {
        cancelAnimationFrame(st.raf);
        handle.removeEventListener("pointermove", move);
        handle.removeEventListener("pointerup", end);
        handle.removeEventListener("pointercancel", end);
        rows.forEach((r) => {
          r.style.transform = "";
          r.classList.remove("dragging", "shifting");
        });
        if (st.target !== index) drop(row.dataset.card, rows[st.target].dataset.card);
      };
      handle.addEventListener("pointermove", move);
      handle.addEventListener("pointerup", end);
      handle.addEventListener("pointercancel", end);
    }

    /** A card dropped where another one was (dragging): it goes to that place in the whole order. */
    _dropNowCard(id, to) {
      const ids = this._nowOrder();
      const i = ids.indexOf(id);
      const j = ids.indexOf(to);
      if (i < 0 || j < 0 || i === j) return;
      ids.splice(i, 1);
      ids.splice(j, 0, id);
      this._saveNowOrder(ids);
    }

    /** Swaps the card with the one next to it in the list on the screen (`to`: its id; a number, how many places). */
    _moveNowCard(id, to) {
      const ids = this._nowOrder();
      const i = ids.indexOf(id);
      const j = typeof to === "number" ? i + to : ids.indexOf(to);
      if (i < 0 || j < 0 || j >= ids.length) return;
      [ids[i], ids[j]] = [ids[j], ids[i]];
      this._saveNowOrder(ids);
    }

    _showNowCard(id, on) {
      const h = [...this._nowHidden()].filter((x) => x !== id);
      if (!on) h.push(id);
      const all = { ...(this._app("now_hidden", null) || {}) };
      if (h.length) all[this._nowKey()] = h;
      else delete all[this._nowKey()];
      this._saveAppPrefs({ now_hidden: Object.keys(all).length ? all : null });
    }

    // Os cartões que a pessoa escondeu (app.now_hidden, como o now_order: {usuário ou "": [ids]}). Saem do Agora e ficam na Ordem dos cartões com a
    // chave Mostrar desligada.
    _nowHidden() {
      const ids = (this._app("now_hidden", null) || {})[this._nowKey()];
      return new Set(Array.isArray(ids) ? ids.filter((id) => this._cartoesDoAgora().includes(id)) : []);
    }

    _saveNowOrder(ids) {
      const all = { ...(this._app("now_order", null) || {}) };
      if (ids && ids.join() !== this._cartoesDoAgora().join()) all[this._nowKey()] = ids;
      else delete all[this._nowKey()];
      this._saveAppPrefs({ now_order: Object.keys(all).length ? all : null });
    }

    _nowOrder() {
      return this._ordemDoAgora((this._app("now_order", null) || {})[this._nowKey()]);
    }
  };

// O adicionar, o salvar, o mover e o apagar dos itens, e as janelas que salvam. Antes, a
// janela fechava no toque e o pedido ia depois: sem conexão, o que a pessoa escreveu se perdia; com o mesmo item aberto em
// dois celulares, o último apagava o que o outro escreveu; o Salvar de um item já apagado fechava como se tivesse dado certo;
// e o Desfazer do Apagar trazia o item sem a repetição, os pontos, o cômodo e os anexos. Agora:
// - a janela espera o sim do servidor, com o botão girando (f.busy); sem dar certo, fica como estava, com o motivo em cima
//   dos botões (f.erro), e outro toque tenta de novo sem pôr em dobro o que já entrou (f.tentou); o item que entrou sem o
//   resto (os pontos, os anexos) vira o Editar dele, e o Salvar manda o que faltou;
// - o Salvar manda só o que a pessoa mudou; o que também mudou em outro aparelho é dito antes de ir por cima (f.aviso);
// - o item apagado em outro aparelho deixa a janela aberta, com o Adicionar de novo (f.sumiu);
// - quem apaga guarda tudo o que o item tinha, e o Desfazer põe de volta.
// Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { F, has, clip, parseDue, dueInfo, why, didNotSave, keyOf, isDone, number, FAILED_MSG, NO_CONNECTION, taskOrItem, countOf } from "../helpers/util.js";
import { stripMark, markOf } from "../screens/points.js";
import { label } from "../../../rootfs/app/services/repeat-types.js";
import { mergeSteps, stepsOk } from "../components/steps.js";
import { timeTxt } from "../screens/now-extras.js";
import { taskKey } from "../../../rootfs/app/helpers/task-key.js";
import { splitLong } from "../../../rootfs/app/helpers/long-name.js";
import { TEXT } from "../../../rootfs/app/shared/text-sizes.js";
import { icon } from "../helpers/icon.js";


const isEqual = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
/** «a, b e c» */
const merge = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} e ${xs.at(-1)}`);
const day = (date, time) => (date ? `${date}${time ? ` ${time}` : ""}` : "");
/** Um item que acabou de entrar não tem nada guardado: tudo o que o formulário diz é novo. */
/** O prazo como o Home Assistant o guarda: o dia, ou o dia e a hora. */
export const dueOf = ({ date, time }) => (time ? `${date}T${time}:00` : date);
const NEW = { pointsOrig: 0, roomsOrig: [], equipsOrig: [], extOrig: null, photosOrig: [], passosOrig: [], tempoOrig: null, donoOrig: null, chegarOrig: [], folhaOrig: null, naoOrig: [] };
const OTHER_LIST = "Escolha uma lista que deixe adicionar.";
const GONE_LIST = "Essa lista não existe mais.";
const goneFrom = (list) => taskOrItem(list, "Essa tarefa foi apagada em outro aparelho.", "Esse item foi apagado em outro aparelho.");

export const SaveMixin = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ a janela que espera o sim

    /** Começa a salvar: o botão tocado (qual) gira, os outros esperam. Devolve a conta deste salvar: o que não foi fica nela. */
    _saveStarts(which = "", outside = "") {
      const s = { faltou: [], fora: outside, vez: (this._salvaVez = (this._salvaVez || 0) + 1) };
      this._salvando = s;
      if (which) this._setForm({ busy: which, vez: s.vez, erro: "", aviso: "" });
      return s;
    }

    /** A janela deste salvar ainda é a que está aberta (a pessoa não fechou nem abriu outra no meio). */
    _saveHere(s) {
      return !!(this._sheet && this._form && this._form.vez === s.vez);
    }

    /** Um erro do próprio app no meio de um salvar: o botão não fica girando para sempre. */
    async _saveRight(fn) {
      try {
        return await fn();
      } catch (e) {
        // eslint-disable-next-line no-console
        console.error("ResolvIA:", e);
        if (this._salvando) this._saveStopped(this._salvando, FAILED_MSG);
      }
    }

    /** Acabou: null, ou o que faltou («os pontos e os anexos») e o porquê. */
    _saveEnd(s) {
      if (this._salvando === s) this._salvando = null;
      if (!s.faltou.length) return null;
      return { oque: merge([...new Set(s.faltou.map((x) => x.oque).filter(Boolean))]), porque: s.faltou[0].porque };
    }

    /** Não foi: a janela continua aberta, com tudo o que a pessoa escreveu e o motivo. Quem já fechou ouve pelo aviso de baixo. */
    _saveStopped(s, text = "", more = {}) {
      const missing = this._saveEnd(s) || { oque: "", porque: "" };
      const reason = [text, missing.oque && `Faltou salvar ${missing.oque}.`, missing.porque].filter(Boolean).join(" ") || FAILED_MSG;
      this._saveOnReturn(s, { ...more, erro: reason }, reason);
    }

    /** O botão para de girar e a janela mostra o que há a dizer (mais: o que muda no formulário). */
    _saveOnReturn(s, more, text = "") {
      this._saveEnd(s);
      if (this._saveHere(s)) {
        this._setForm({ ...more, busy: "" });
        this._showNotice();
      } else this._showToast([s.fora, text].filter(Boolean).join(" "));
      this._dialogSaved(false, "", () => {}); // na janela aberta por outro app: ela continua
    }

    /** Antes de mandar, o que falta escolher ou saber (o próximo toque resolve). */
    _saveSays(more) {
      this._setForm({ erro: "", aviso: "", ...more });
      this._showNotice();
    }

    /** O aviso à vista, com os botões (que ele empurra para baixo): quem salvou pelo Enter, no alto da janela, não os via. */
    _showNotice() {
      if (!this.updateComplete) return;
      this.updateComplete.then(() => {
        const el = this.renderRoot && this.renderRoot.querySelector(".sheet .saved-notice");
        if (el) for (const x of [el.nextElementSibling, el]) x.scrollIntoView({ block: "nearest" });
      });
    }

    /** Em cima dos botões da janela: o que não deu certo, ou o que a pessoa precisa saber antes de salvar. */
    _noticeSave(f) {
      const text = f.erro || f.aviso || (f.sumiu ? `${f.sumiu === "lista" ? GONE_LIST : goneFrom(this._list(f.listId))} O que você escreveu está aqui.` : "");
      return text ? html`<div class="imp-error saved-notice ${f.erro ? "" : "soft"}" role="alert">${icon("circle-alert")}<span>${text}</span></div>` : nothing;
    }

    /** O ícone de um botão que salva: girando enquanto o servidor não responde. */
    _icSave(f, which, ic) {
      return f.busy === which ? icon("loader-circle", "ai-spin") : icon(ic);
    }

    // ------------------------------------------------------------ os pedidos

    /**
     * solta: um toque da lista (concluir), que não é do salvar que estiver andando: o que não deu certo é dito na hora. Uma função recebe o erro
     * antes, e o true dela diz que o toque foi guardado (a fila do offline-queue.js), sem aviso.
     */
    async _call(service, data, entityId, release = false, more = null) {
      try {
        await this.hass.callService("todo", service, data, { entity_id: entityId }, ...(more ? [more] : []));
        return true;
      } catch (err) {
        // eslint-disable-next-line no-console
        console.error("ResolvIA:", service, err);
        if (typeof release === "function" && release(err)) return false;
        if (this._salvando && !release) didNotSave(this, err);
        else if (!this._inHA()) this._showToast(why(err)); // dentro do Home Assistant, quem diz é o aviso dele
        return false;
      }
    }

    _dueFields(list, date, time, clearing) {
      const f = list.features;
      if (!date) {
        if (!clearing) return {};
        if (has(f, F.DUE_DATE)) return { due_date: null };
        if (has(f, F.DUE_DATETIME)) return { due_datetime: null };
        return {};
      }
      if (time && has(f, F.DUE_DATETIME)) return { due_datetime: `${date} ${time}:00` };
      if (has(f, F.DUE_DATE)) return { due_date: date };
      if (has(f, F.DUE_DATETIME)) return { due_datetime: `${date} ${time || "09:00"}:00` };
      return {};
    }

    async _addFull(list, { summary, description, date, time, feita: from, volta: deletedId }, request = "") {
      const data = { item: summary, ...this._dueFields(list, date, time, false) };
      if (description && has(list.features, F.DESCRIPTION)) data.description = description;
      const more = { ...(request ? { pedido: request } : {}), ...(from ? { feita: from } : {}), ...(deletedId ? { volta: deletedId } : {}) };
      return this._call("add_item", data, list.id, false, Object.keys(more).length ? more : null);
    }

    /**
     * O mesmo item ainda está indo (quem fechou a janela no meio do salvar e o pôs de novo): a resposta dele vale para os dois, e ele entra uma vez
     * só.
     */
    async _put(t, list, newItem) {
      const k = JSON.stringify([list.id, newItem]);
      const isGoing = (this._indo = this._indo || new Map());
      if (!isGoing.has(k)) isGoing.set(k, this._putOne(t, list, newItem).finally(() => isGoing.delete(k)));
      return isGoing.get(k);
    }

    /**
     * Põe um item na lista. t.tentou: as chaves que ela tinha antes da primeira tentativa ({"todo.casa|Comprar gás": [...]}). Sem resposta da outra
     * vez, o item pode ter entrado assim mesmo: a lista é perguntada antes de mandar de novo, e o que já está lá não vai em dobro. T.pedido, o
     * número de cada um, também para o servidor (services/only-once.js); t.guarda: quem guarda os dois fora da tela (a fila do offline-queue.js), antes de
     * mandar.
     */
    async _putOne(t, list, newItem) {
      const k = `${list.id}|${newItem.summary}`;
      const before = (t.tentou || {})[k];
      if (before) {
        try {
          const r = await this.hass.callWS({ type: "todo/item/list", entity_id: list.id });
          if (((r && r.items) || []).some((i) => (newItem.feita || !isDone(i)) && i.summary === newItem.summary && !before.includes(keyOf(i)))) return true;
        } catch (e) {
          didNotSave(this, e);
          return false;
        }
      }
      t.tentou = { ...t.tentou, [k]: before || (((this._list(list.id) || list).items || []).map(keyOf)) };
      const n = JSON.stringify([list.id, newItem]);
      t.pedido = { ...t.pedido, [n]: (t.pedido || {})[n] || number() };
      if (t.guarda) t.guarda();
      const wasDone = await this._addFull(list, newItem, t.pedido[n]);
      if (wasDone) {
        delete t.tentou[k];
        delete t.pedido[n];
      }
      return wasDone;
    }

    /** Os anexos que ainda estão indo para o servidor vão junto (o que não tinha chegado se perdia). False: algum não foi. */
    async _waitsPhotos(s) {
      while (this._saveHere(s) && this._form.photosBusy > 0 && this.hass.connected !== false) await new Promise((r) => setTimeout(r, 120));
      return !s.faltou.length;
    }

    // ------------------------------------------------------------ o que o app guarda pelo nome do item

    /** Lê de novo os pontos, os cômodos, quem faz, os passos, os lugares e os anexos: outro aparelho pode ter mudado. */
    async _rereadData() {
      if (this.hass && this.hass.connected === false) return;
      const pts = this._pts;
      await Promise.all([this._loadPoints(), this._loadRooms(), this._loadExternal(), this._loadSteps(), this._loadFromTask(), this._loadArrive(), this._loadPhotos()]);
      if (!this._pts) this._pts = pts; // sem resposta: os de antes
    }

    /** O que o app guarda de um item, na forma do formulário (o que é e o que era). */
    _dataFor(listId, summary) {
      const points = this._rawPoints(listId, summary);
      const rooms = this._roomIdsOf(listId, summary);
      const equips = this._equipIdsOf(listId, summary);
      const ext = this._externalRaw(listId, summary);
      const photos = this._photosOf(listId, summary);
      const steps = this._stepsOf(listId, summary);
      const duration = this._timeRaw(listId, summary);
      const owner = this._taskOwner(listId, summary) || null;
      const arrive = this._arriveOf(listId, summary);
      const sheet = this._stored("folhas", listId, summary);
      const not = this._stored("nao_faz", listId, summary) || [];
      return { nao: not, naoOrig: not, folha: sheet, folhaOrig: sheet, points, pointsOrig: points, room: rooms[0] || null, rooms, roomsOrig: rooms, equips, equipsOrig: equips, ext, extOrig: ext, photos, photosOrig: photos, passos: steps, passosOrig: steps, tempo: duration, tempoOrig: duration, dono: owner, donoOrig: owner, chegar: arrive, chegarOrig: arrive };
    }

    /** Tudo o que se perde com o item apagado: a repetição e o que o app guarda dele. */
    _whatItHad(listId, item) {
      const rule = this._ruleFor(listId, item);
      return { ...this._dataFor(listId, item.summary), regra: rule ? this._ruleSpec(rule) : null };
    }

    /** De onde sai o que o app guarda do item pelo nome; stays: outro na lista tem o mesmo nome, e o que é dele fica lá. */
    _leavesFrom(list, item, summary) {
      return { list: list.id, summary, stays: (list.items || []).some((i) => keyOf(i) !== keyOf(item) && taskKey(i.summary) === taskKey(summary)) };
    }

    /** Grava o que mudou (g: o que é e o que era); de: o _leavesFrom, onde estava: com outro nome ou em outra lista, tudo vai junto. */
    async _writesData(listId, summary, g, src = null) {
      const before = src && src.list === listId && !src.stays ? src.summary : null; // só o nome mudou: o servidor leva
      const another = !!src && before == null;
      const was = another ? { ...g, extOrig: null, photosOrig: [], passosOrig: [], tempoOrig: null, donoOrig: null, folhaOrig: null, chegarOrig: [], naoOrig: [], pointsOrig: 0 } : g;
      if ((was.points || 0) !== (was.pointsOrig || 0) || (before != null && was.points)) await this._setTaskPoints(listId, summary, was.points || 0, before);
      await this._saveTaskPlace(listId, summary, g, src);
      await this._saveTaskExternal(listId, summary, was, before);
      await this._saveTaskSteps(listId, summary, was, before);
      await this._saveTaskTime(listId, summary, was, before);
      await this._saveTaskOwner(listId, summary, was, before);
      await this._saveTaskNot(listId, summary, was, before);
      await this._saveTaskSheet(listId, summary, was, before);
      await this._saveTaskArrive(listId, summary, was, before);
      await this._saveTaskPhotos(listId, summary, was, before);
    }

    /** A folha do MemorIA que explica a tarefa (how-to.js). */
    async _saveTaskSheet(listId, summary, g, previous = null) {
      const now = g.folha || null;
      const before = g.folhaOrig || null;
      if ((now && now.id) === (before && before.id) && !(previous && before)) return;
      await this._storesInTasks("folhas", [{ entity_id: listId, summary, valor: now, ...(previous != null ? { previous_summary: previous } : {}) }], "a folha");
    }

    // ------------------------------------------------------------ Nova tarefa

    /**
     * Outro adiciona e deixa a mesma janela aberta, limpa, na mesma lista, no mesmo cômodo e com os mesmos equipamentos (sem fechar: o Voltar
     * continua certo).
     */
    async _saveItem(other = false) {
      const f = this._form;
      if (!f || f.busy) return; // o segundo toque não manda de novo
      // A data escrita no nome já é o prazo, e sai do nome (date-in-name.js)
      const sentence = this._sentenceFor(f);
      const summary = (sentence ? sentence.nome : f.summary || "").trim();
      if (!summary) return this._refuse("summary");
      if (this._repLacks(f)) return this._refuse("repete");
      return this._saveRight(() => (f.mode === "add" || f.sumiu ? this._addsItem(f, summary, other) : this._storeItem(f, summary)));
    }

    /**
     * Uma lista que não guarda prazo nem notas (a Alexa, a Lista de compras): o app guarda os dois pelo nome, e dois itens com
     * o mesmo nome dividem o que está escrito. Dito antes, uma vez: true quando é preciso esperar o outro toque (no botão).
     * chave: a do próprio item, no Editar.
     */
    _repeatedName(list, summary, f, button, key = "") {
      if (!list.appDue && !list.appNotas) return false;
      const k = taskKey(summary);
      const other = (list.items || []).find((i) => !isDone(i) && taskKey(i.summary) === k && keyOf(i) !== key);
      const divide = !other ? [] : [list.appDue && (f.date || other.due) && "o prazo", list.appNotas && ((f.description || "").trim() || stripMark(other.description).trim()) && "as observações"].filter(Boolean);
      const signal = `${list.id}|${k}`;
      if (!divide.length || f.passouNome === signal) return false;
      this._saveSays({ passouNome: signal, aviso: `Já há “${clip(other.summary, 40)}” em ${clip(list.name, 28)}. Com o mesmo nome, mudar ${merge(divide)} de um muda também o outro. Mude o nome ou toque em ${button} de novo.` });
      return true;
    }

    async _addsItem(f, summary, other) {
      const target = this._list(f.target);
      if (!target || !has(target.features, F.CREATE)) return this._saveSays({ erro: OTHER_LIST });
      if (this._repeatedName(target, summary, f, f.sumiu ? "Adicionar de novo" : "Adicionar")) return;
      const s = this._saveStarts(other ? "outro" : "salvar", `“${clip(summary, 28)}” não foi adicionado.`);
      if (!other) this._dialogSave(); // Na janela do CorrerIA, o salvo vem depois (sem o fechou)
      this._haptic("light");
      if (!(await this._waitsPhotos(s))) return this._saveStopped(s);
      if (this._saveHere(s)) f = this._form;
      const newItem = { summary, description: (f.description || "").trim(), date: f.date || null, time: f.time || null };
      const t = { tentou: f.tentou, pedido: f.pedido };
      const equal = (t.tentou || {})[`${target.id}|${summary}`] || (target.items || []).map(keyOf);
      // Sem conexão, o item fica guardado no aparelho e vai quando ela voltar (offline-queue.js)
      const wasDone = !(this._usesQueue() && this._noSignal()) && (await this._put(t, target, newItem));
      if (!wasDone) return this._storesNew(s, f, target, newItem, t, other) || this._saveStopped(s, s.faltou.length ? "" : NO_CONNECTION, t);
      if (f.daFila) this._leaveQueue(f.daFila); // o que esperava a conexão, mudado na janela
      this._lastList(target.id);
      const rep = this._repSpec(f);
      if (rep) await this._setRule(target.id, { summary, ...rep });
      await this._writesData(target.id, summary, { ...f, ...NEW });
      if (s.faltou.length) {
        // o item já está na lista, sem o resto: a janela passa a ser a dele, e o Salvar manda só o que faltou
        s.fora = "";
        const src = { ...newItem, iguais: equal };
        return this._saveStopped(s, `“${clip(summary, 28)}” foi adicionado.`, { ...NEW, mode: "edit", sumiu: "", listId: target.id, target: target.id, key: "", de: src, repeatOrig: "null", hadNotes: !!newItem.description, tentou: null, pedido: null, daFila: "", passou: "*" });
      }
      this._saveEnd(s);
      const here = this._saveHere(s);
      if (here && other) this._opensOther(() => this._openAdd(target.id, { room: f.room || null, rooms: this._pickedRooms(f), equips: f.equips || [] }));
      else if (here) this._closeSheet();
      if (other) this._dialogAdded(summary); // Na janela do CorrerIA, o adicionado (a janela fica)
      else if (this._dialogSaved(true, summary, () => {})) return;
      if (here && other) this._showToast("Adicionado. Pode adicionar o próximo.");
      else if (!here || this._view().id !== target.id) this._showToast(`Adicionado em ${clip(target.name, 28)}`);
    }

    /** Adicionar e abrir outro: a mesma janela, limpa e no alto. */
    _opensOther(opens) {
      opens();
      const sh = this.renderRoot && this.renderRoot.querySelector(".sheet");
      if (sh) sh.scrollTop = 0;
    }

    // ------------------------------------------------------------ Editar tarefa

    /** O item da janela: pela chave. Apagado e posto de volta em outro aparelho (o Desfazer), a chave é outra: pelo nome. */
    _oItem(f, list) {
      const items = (list && list.items) || [];
      const src = f.de;
      return items.find((i) => keyOf(i) === f.key) || (src && items.find((i) => !isDone(i) && i.summary === src.summary && !(src.iguais || []).includes(keyOf(i)))) || null;
    }

    /**
     * Campo por campo: o que a pessoa mudou (mudei), o que também mudou em outro aparelho (outro: agora está diferente dos
     * dois) e o que fica: o da pessoa, onde ela mudou; o de agora, no resto.
     */
    _changes(f, list, item, summary) {
      const src = f.de || {};
      const where = f.dadosEm || item.summary; // onde está o que o app guarda pelo nome
      const due = parseDue(item.due);
      const rule = this._ruleFor(list.id, item);
      const now = this._dataFor(list.id, where);
      const field = (what, before, myOne, current, says) => {
        const iChanged = !isEqual(myOne, before);
        return { oque: what, mudei: iChanged, outro: iChanged && !isEqual(current, before) && !isEqual(current, myOne), fica: iChanged ? myOne : current, agora: current, diz: says };
      };
      const names = (ids, src) => ids.map(src).filter(Boolean).join(", ");
      const myPlace = { rooms: this._formRooms(f), equips: this._equipsOn() ? f.equips || [] : [] };
      const place = { rooms: now.rooms, equips: now.equips };
      const byEquip = !isEqual(place.equips, f.equipsOrig || []);
      const notesList = stripMark(item.description).trim();
      // os anexos de cada lado se somam: o que chegou depois fica, o que saiu lá não volta
      const were = f.photosOrig || [];
      const mineList = f.photos || [];
      const photos = [...mineList.filter((x) => !were.includes(x) || now.photos.includes(x)), ...now.photos.filter((x) => !were.includes(x) && !mineList.includes(x))];
      return {
        nome: field(taskOrItem(list, "Tarefa", "Item"), src.summary, summary, item.summary, `“${clip(item.summary || "", 60)}”`),
        notas: field("Observações", (src.description || "").trim(), (f.description || "").trim(), notesList, notesList ? `“${clip(notesList, 120)}”` : "nenhuma"),
        prazo: field("Prazo", day(src.date, src.time), day(f.date, f.time), due ? day(due.date, due.time) : "", due ? dueInfo(item.due).text : "sem prazo"),
        repetir: field("Repete", f.repeatOrig || "null", this._repKey(f), rule ? this._repKey(this._repForm(rule)) : "null", rule ? label(rule) : "não"),
        pontos: field("Pontos", f.pointsOrig || 0, f.points || 0, now.points, String(now.points || "nenhum")),
        lugar: field(byEquip ? "Equipamento" : "Cômodo", { rooms: f.roomsOrig || [], equips: f.equipsOrig || [] }, myPlace, place, (byEquip ? names(place.equips, (id) => (this._equipOf(id) || {}).nome) : names(place.rooms, (id) => this._roomName(id))) || "nenhum"),
        quem: field("Quem faz", f.extOrig, f.ext, now.ext, now.ext ? (now.ext === true ? "Serviço externo" : now.ext) : "Nós mesmos"),
        chegar: field("Quando chegar em", f.chegarOrig || [], f.chegar || [], now.chegar, this._placesSay(now.chegar) || "nenhum lugar"),
        tempo: field("Quanto tempo leva", f.tempoOrig, f.tempo, now.tempo, now.tempo ? timeTxt(now.tempo.m) : "não diz"),
        dono: field("De quem é", f.donoOrig || null, f.dono || null, now.dono, now.dono || "Todos"),
        folha: field("Como se faz", f.folhaOrig || null, f.folha || null, now.folha, now.folha ? now.folha.titulo : "nenhuma folha"),
        anexos: { mudei: !isEqual(mineList, were), outro: false, fica: photos, agora: now.photos },
        // Passo por passo, com o que outro aparelho riscou, pôs ou tirou enquanto a janela estava aberta
        passos: { mudei: !isEqual(stepsOk(f.passos), stepsOk(f.passosOrig)), outro: false, fica: mergeSteps(stepsOk(f.passosOrig), stepsOk(f.passos), now.passos), agora: now.passos },
      };
    }

    async _storeItem(f, summary) {
      const s = this._saveStarts("salvar", `“${clip(summary, 28)}” não foi salvo.`);
      this._dialogSave(); // Na janela do InventarIA, o salvo vem depois de gravar (sem o fechou)
      if (!(await this._waitsPhotos(s))) return this._saveStopped(s);
      if (this._saveHere(s)) f = this._form;
      let list = this._list(f.listId);
      let item = this._oItem(f, list);
      if (!item) return this._disappeared(s, f, list);
      let m = this._changes(f, list, item, summary);
      const target = this._list(f.target) || list;
      const leaves = target.id !== list.id;
      const divide = leaves || m.nome.mudei || m.prazo.mudei || m.notas.mudei;
      if (divide && this._repeatedName(target, m.nome.fica, f, leaves ? "Mover" : "Salvar", leaves ? "" : keyOf(item))) return this._saveOnReturn(s, {});
      if (leaves || m.nome.mudei || m.pontos.mudei || m.lugar.mudei || m.quem.mudei || m.anexos.mudei || m.passos.mudei || m.tempo.mudei || m.dono.mudei || m.folha.mudei || m.chegar.mudei) {
        await this._rereadData();
        list = this._list(f.listId) || list;
        item = this._oItem(f, list);
        if (!item) return this._disappeared(s, f, list);
        m = this._changes(f, list, item, summary);
      }
      // o mesmo campo mudou dos dois lados: dito uma vez, antes de gravar por cima
      const two = Object.values(m).filter((x) => x.outro);
      const signal = JSON.stringify(two.map((x) => [x.oque, x.agora]));
      if (two.length && f.passou !== signal && f.passou !== "*") {
        const text = `Também mudou em outro aparelho. ${two.map((x) => `${x.oque}: ${x.diz}`).join("; ")}. Para ficar com o seu, salve de novo.`;
        return this._saveOnReturn(s, { passou: signal, erro: "", aviso: text }, text);
      }
      const name = m.nome.fica;
      const where = f.dadosEm || item.summary;
      const not = this._dataFor(list.id, where).nao; // muda só no Dividir: aqui, vai junto
      const g = {
        nao: not, naoOrig: not,
        points: m.pontos.fica, pointsOrig: m.pontos.agora,
        room: m.lugar.fica.rooms[0] || null, rooms: m.lugar.fica.rooms, roomsOrig: m.lugar.agora.rooms,
        equips: m.lugar.fica.equips, equipsOrig: m.lugar.agora.equips,
        ext: m.quem.fica, extOrig: m.quem.agora, photos: m.anexos.fica, photosOrig: m.anexos.agora,
        passos: m.passos.fica, passosOrig: m.passos.agora,
        tempo: m.tempo.fica, tempoOrig: m.tempo.agora,
        dono: m.dono.fica, donoOrig: m.dono.agora,
        folha: m.folha.fica, folhaOrig: m.folha.agora,
        chegar: m.chegar.fica, chegarOrig: m.chegar.agora,
      };
      const rule = this._ruleFor(list.id, item);
      const ruleDef = m.repetir.mudei ? this._repSpec(f) : rule ? this._ruleSpec(rule) : null;
      if (leaves) {
        const due = m.prazo.mudei ? f : parseDue(item.due) || {};
        const t = { tentou: f.tentou, movidos: f.movidos };
        const wasDone = await this._take(list, item, target, { summary: name, description: m.notas.fica, date: due.date || null, time: due.time || null, regra: ruleDef, dados: g, onde: where }, t);
        // o que o app guarda dele não foi inteiro: não sai daqui, e o Mover de novo completa
        if (!wasDone || s.faltou.length || !(await this._removeFromList(list, [item], true))) return this._saveStopped(s, wasDone ? `Já está em ${clip(target.name, 28)}, mas não saiu daqui.` : "", { ...t, passou: "*" });
      } else {
        const data = { item: keyOf(item) };
        if (name !== item.summary) data.rename = name;
        if (has(list.features, F.DESCRIPTION) && m.notas.mudei) {
          // keep the CronologIA marker on its tasks
          const mark = markOf(item.description);
          data.description = mark ? `${m.notas.fica}${m.notas.fica ? " " : ""}${mark}` : m.notas.fica || null;
        }
        if (m.prazo.mudei) Object.assign(data, this._dueFields(list, f.date, f.time, true));
        if (Object.keys(data).length > 1) {
          if (!(await this._call("update_item", data, list.id))) {
            // recusado: o item pode ter saído da lista sem a tela saber ainda
            const hasLeft = !s.faltou.some((x) => x.rede) && (await this._leftList(f, list));
            return hasLeft ? this._disappeared(s, f, list) : this._saveStopped(s);
          }
          if (data.rename) this._patchItem(list.id, keyOf(item), { summary: name });
        }
        await this._writesData(list.id, name, g, where !== name ? this._leavesFrom(list, item, where) : null);
        if (m.repetir.mudei) await this._setRule(list.id, { uid: item.uid, summary: name, ...(ruleDef || { days: null }) });
        // o nome, as notas e o prazo já foram: outro Salvar manda só o resto
        if (s.faltou.length) return this._saveStopped(s, "", { key: item.uid || name, dadosEm: where, passou: "*", de: { ...f.de, summary, description: (f.description || "").trim(), date: f.date, time: f.time } });
      }
      this._saveEnd(s);
      const here = this._saveHere(s);
      if (here) this._closeSheet();
      if (this._dialogSaved(true, name, () => {})) return;
      if (leaves) this._showToast(`Movido para ${clip(target.name, 28)}`);
      else if (m.repetir.mudei && ruleDef) this._showToast(`Repete ${label(ruleDef)}${ruleDef.tipo ? "" : " depois de concluir"}`);
      else if (!here) this._showToast(`Salvo: ${clip(name, 28)}`);
    }

    async _leftList(f, list) {
      try {
        const r = await this.hass.callWS({ type: "todo/item/list", entity_id: list.id });
        return !!(r && r.items) && !this._oItem(f, r);
      } catch {
        return false;
      }
    }

    /** O item saiu da lista em outro aparelho: a janela fica, com tudo o que foi escrito, e o botão passa a ser Adicionar de novo. */
    _disappeared(s, f, list) {
      // a lista que não respondeu (ou que ainda não mostra o que acabou de entrar) não é um item apagado
      if (!f.key || (list && (list.unavailable || !list.items))) return this._saveStopped(s, "Essa lista não respondeu. Espere um pouco e tente de novo.");
      this._saveOnReturn(s, { ...NEW, photosAt: null, sumiu: list ? "item" : "lista", target: this._listForNew(f.target) || f.target }, list ? goneFrom(list) : GONE_LIST);
    }

    // ------------------------------------------------------------ mover e apagar

    /**
     * Um item para outra lista (n: como ele fica lá), com a repetição e tudo o que o app guarda dele. Daqui quem tira é o
     * _removeFromList, depois. t ({tentou, movidos}): o que já foi, para o outro toque não pôr em dobro. A concluída chega concluída (feita, a de antes:
     * o services/moved-done.js do servidor).
     */
    async _take(list, item, target, n, t = {}) {
      const me = `${list.id}|${keyOf(item)}|${target.id}|${n.summary}`;
      const la = ((this._list(target.id) || target).items || []).some((i) => (isDone(item) || !isDone(i)) && i.summary === n.summary);
      if (!la || !(t.movidos || []).includes(me)) {
        if (!(await this._put(t, target, isDone(item) && item.uid ? { ...n, feita: { entity_id: list.id, uid: item.uid } } : n))) return false;
        t.movidos = [...(t.movidos || []), me];
      }
      if (n.regra) await this._setRule(target.id, { summary: n.summary, ...n.regra });
      await this._writesData(target.id, n.summary, n.dados, this._leavesFrom(list, item, n.onde || item.summary));
      return true;
    }

    /** One item to another list as it is, with its repetition and all the app keeps of it. newDue: the deadline chosen in
     *  Alterar ({date, time}; date null = Sem prazo), or null to keep it. It is removed from here by the caller. */
    async _moveItem(list, item, target, newDue = null, t = {}) {
      const due = (newDue ? (newDue.date ? newDue : null) : parseDue(item.due)) || {};
      const { regra: ruleDef, ...data } = this._whatItHad(list.id, item);
      return this._take(list, item, target, { summary: item.summary || "", description: stripMark(item.description), date: due.date || null, time: due.time || null, regra: ruleDef, dados: data }, t);
    }

    /**
     * Tira os itens da lista (num pedido só), com a repetição de cada um (a de um concluído ficava, e o apagado voltava). fica: já estão em outra
     * lista, e não vão para os Apagados.
     */
    async _removeFromList(list, items, stays = false) {
      const ruleList = items.map((i) => this._ruleFor(list.id, i)).filter(Boolean);
      if (!(await this._call("remove_item", { item: items.map(keyOf) }, list.id, false, stays ? { fica: stays } : null))) return false;
      for (const r of ruleList) await this._setRule(list.id, { uid: r.uid, summary: r.match || r.summary, days: null });
      return true;
    }

    /** Mover: every selected item to the list chosen, then out of this one (in one go). */
    async _moveSelected(targetId) {
      const list = this._list(this._sel.listId);
      const target = this._list(targetId);
      if (!list || !target) return;
      const items = this._bulkRows().map((r) => r.i); // sem as que vêm do CronologIA, como no Apagar e no Alterar
      this._closeSheet();
      this._endSelect();
      const s = this._saveStarts();
      await this._rereadData();
      const t = this._movendo || {}; // o que já foi da outra vez e não saiu daqui
      const were = [];
      for (const it of items) {
        const before = s.faltou.length;
        if ((await this._moveItem(list, it, target, null, t)) && s.faltou.length === before) were.push(it);
        else if (s.faltou.some((x) => x.rede)) break; // sem conexão: os outros também não vão
      }
      const n = were.length;
      const hasLeft = !n || (await this._removeFromList(list, were, true));
      this._movendo = hasLeft && n === items.length ? null : t;
      const missing = this._saveEnd(s) || { porque: "" };
      this._haptic("light");
      const place = clip(target.name, 28);
      if (!hasLeft) this._showToast(`${n === 1 ? "Já está" : "Já estão"} em ${place}, mas não ${n === 1 ? "saiu" : "saíram"} daqui. ${missing.porque}`);
      else if (n < items.length) this._showToast(`${n ? `${n} de ${countOf(list, items.length, "movido")} para ${place}. ` : ""}${missing.porque || FAILED_MSG}`);
      else this._showToast(`${countOf(list, n, "movido")} para ${place}`);
    }

    async _deleteItem() {
      const f = this._form;
      if (f.busy) return;
      const list = this._list(f.listId);
      const item = this._oItem(f, list);
      if (list && item) this._dialogSave(); // Na janela do InventarIA, o salvo depois de apagar
      this._closeSheet();
      if (!list || !item) return;
      this._haptic("warning");
      const [had] = await this._deletes(list, [item]);
      if (!had) return this._dialogSaved(false, "", () => this._openEdit(list, item));
      if (this._dialogSaved(true, item.summary)) return;
      // Desfazer adds it again: only where the list takes new items
      this._showToast(taskOrItem(list, "Tarefa apagada", "Item apagado"), has(list.features, F.CREATE) ? this._undo([{ l: list, item, tinha: had }]) : null);
    }

    /** Some da tela já e sai da lista; sem dar certo, volta. Devolve o que cada um tinha, para o Desfazer ([] quando não foi). */
    async _deletes(list, items) {
      const keys = new Set(items.map(keyOf));
      this._setItems(list.id, (list.items || []).filter((i) => !keys.has(keyOf(i))));
      await this._rereadData();
      const theyHad = items.map((i) => this._whatItHad(list.id, i));
      if (await this._removeFromList(list, items)) return theyHad;
      this._setItems(list.id, list.items);
      return [];
    }

    /** Each list once, the repetition of each goes too; the Desfazer adds them again with all they had. */
    async _deleteSel(rows) {
      this._closeSheet();
      if (this._bsel) this._endBulk();
      else this._endSelect();
      this._haptic("warning");
      const byList = new Map();
      for (const { l, i } of rows) {
        const g = byList.get(l.id) || { l, itens: [] };
        g.itens.push(i);
        byList.set(l.id, g);
      }
      const done = [];
      for (const { l, itens: items } of byList.values()) {
        const theyHad = await this._deletes(l, items);
        theyHad.forEach((had, k) => done.push({ l, item: items[k], tinha: had }));
      }
      if (!done.length) return;
      const comeBack = done.filter(({ l }) => has(l.features, F.CREATE));
      this._showToast(done.length === rows.length ? countOf(done.map((x) => x.l), done.length, "apagado") : `Apagados ${done.length} de ${rows.length}`, comeBack.length ? this._undo(comeBack) : null);
    }

    /** O Desfazer do Apagar: cada item volta com a repetição, os pontos, o cômodo, o equipamento, quem faz e os anexos. */
    _undo(whichOnes) {
      return {
        label: "Desfazer",
        run: async () => {
          const s = this._saveStarts();
          const stayedList = [];
          for (const x of whichOnes) if (stayedList.length || !(await this._givesBack(x))) stayedList.push(x);
          const missing = this._saveEnd(s);
          if (!missing) return;
          if (!stayedList.length) return this._showToast(`${whichOnes.length === 1 ? `“${clip(whichOnes[0].item.summary, 28)}” voltou` : "Tudo voltou"}, mas faltou salvar ${missing.oque}.`);
          const n = whichOnes.length - stayedList.length;
          // o que não voltou, no mesmo botão
          this._showToast(`${n ? `Voltaram ${n} de ${whichOnes.length}. ` : ""}${missing.porque}`, this._undo(stayedList));
        },
      };
    }

    async _givesBack(x) {
      const { l, item, tinha: had } = x;
      const list = this._list(l.id) || l;
      const due = parseDue(item.due) || {};
      const same = (l.items || []).filter((i) => i !== item && i.summary === item.summary).map(keyOf);
      if (!(await this._put(x, list, { summary: item.summary, description: item.description, date: due.date || null, time: due.time || null, ...(x.id ? { volta: x.id } : {}) }))) return false; // o id é o dos Apagados
      if (had.regra) await this._setRule(list.id, { summary: item.summary, ...had.regra });
      await this._writesData(list.id, item.summary, { ...had, ...NEW });
      if (isDone(item) && has(list.features, F.UPDATE)) await this._doneAgain(list.id, item.summary, same);
      return true;
    }

    /** O concluído volta concluído. same: os outros com o mesmo nome na lista; com eles, o que acabou de entrar é o que não estava lá. */
    async _doneAgain(id, summary, same) {
      try {
        const { items } = same.length ? await this.hass.callWS({ type: "todo/item/list", entity_id: id }) : {};
        const made = same.length ? (items || []).find((i) => i.summary === summary && !same.includes(keyOf(i))) : { summary };
        if (made) await this.hass.callService("todo", "update_item", { item: keyOf(made), status: "completed" }, { entity_id: id });
      } catch {
        /* ele voltou, pendente */
      }
    }

    // ------------------------------------------------------------ Agora › Atrasados › Adiar

    /** O prazo é daqui e a lista deixa mudar (o das tarefas da CronologIA muda lá). */
    _canSnooze(l, item) {
      return this._dueOn() && has(l.features, F.UPDATE) && (has(l.features, F.DUE_DATE) || has(l.features, F.DUE_DATETIME)) && !this._mirrored(l.id, item.uid);
    }

    _openSnooze(l, item) {
      this._openSheet("adiar", { listId: l.id, key: keyOf(item), nome: item.summary, date: null, cal: null });
    }

    /** Só o prazo muda, na hora; o horário do item continua. */
    async _postpone(date) {
      const { listId, key } = this._form;
      const list = this._list(listId);
      const item = ((list && list.items) || []).find((i) => keyOf(i) === key);
      this._closeSheet();
      if (!item) return this._showToast(taskOrItem(list, "Essa tarefa não está mais na lista.", "Esse item não está mais na lista."));
      const was = parseDue(item.due) || {};
      const newItem = { date, time: was.time || null };
      this._haptic("light");
      if (!(await this._putDueDate(list, key, newItem, item.due))) return;
      const says = dueInfo(dueOf(newItem)).text;
      this._showToast(`Adiado para ${says.charAt(0).toLowerCase()}${says.slice(1)}`, { label: "Desfazer", run: () => this._putDueDate(list, key, was, dueOf(newItem)) });
    }

    /** Já na tela; sem dar certo, volta o de antes. */
    async _putDueDate(list, key, when, before) {
      this._patchItem(list.id, key, { due: dueOf(when) });
      const wasDone = await this._call("update_item", { item: key, ...this._dueFields(list, when.date, when.time, true) }, list.id, true);
      if (!wasDone) this._patchItem(list.id, key, { due: before });
      return wasDone;
    }

    // ------------------------------------------------------------ Revisar a lista, Alterar N itens, Nova lista e Personalizar

    /**
     * O outro também no que a IA leu: adiciona e volta para as opções, limpo, na mesma lista (pelo Voltar da entrada do passo, como a seta); a
     * janela não fecha.
     */
    async _importAdd(other = false) {
      if (this._form.busy) return;
      return this._saveRight(() => this._addsItems(other && !this._parentSheet));
    }

    /**
     * Por que uma linha comprida não pode entrar assim, ou "": o resto dela não cabe nas observações ou, numa lista em que o app as guarda pelo
     * nome, ficaria com as de outra com o mesmo começo. tried: as que já foram mandadas, sem resposta.
     */
    _longLineStops(items, tried = {}) {
      for (const it of items.filter((x) => x.rest)) {
        const list = this._list(it.dest);
        if (it.rest.length > TEXT) return `“${clip(it.name, 40)}” é comprida demais. Divida em duas linhas.`;
        if (!list.appNotas || (tried || {})[`${it.dest}|${it.name}`]) continue;
        const k = taskKey(it.name);
        if ([...(list.items || []).map((i) => i.summary), ...items.filter((x) => x !== it && x.dest === it.dest).map((x) => x.name)].some((n) => taskKey(n) === k))
          return `Já há “${clip(it.name, 40)}” em ${clip(list.name, 28)}. Mude o começo da linha, para uma não ficar com as observações da outra.`;
      }
      return "";
    }

    async _addsItems(other) {
      this._setForm({ items: this._form.items.map((i, k) => ({ ...i, k })) }); // para achar cada um depois
      const f = this._form;
      const items = f.items.filter((i) => i.on && i.text.trim()).map((i) => ({ ...i, ...splitLong(i.text), dest: this._importListOf(i) }));
      const target = this._list(f.target);
      if (!items.length) return;
      if (!target || items.some((i) => !this._list(i.dest))) return this._saveSays({ erro: OTHER_LIST });
      const stops = this._longLineStops(items, f.tentou);
      if (stops) return this._saveSays({ erro: stops });
      const s = this._saveStarts(other ? "outro" : "salvar", taskOrItem(items.map((i) => this._list(i.dest)), "As tarefas não foram adicionadas.", "Os itens não foram adicionados.", "O que você marcou não foi adicionado."));
      if (!other) this._dialogSave();
      this._lastList(target.id);
      const t = { tentou: f.tentou };
      const were = new Set();
      const used = new Set();
      for (const it of items) {
        if (!(await this._put(t, this._list(it.dest), { summary: it.name, ...(it.rest ? { description: it.rest } : {}) }))) break;
        were.add(it.k);
        used.add(it.dest);
        if (it.room && this._roomsOn()) await this._setTaskRoom(it.dest, it.name, it.room === "*" ? this._houseRooms().map((c) => c.id) : it.room);
        if (it.equip && this._equipsOn()) await this._setTaskEquip(it.dest, it.name, it.equip);
      }
      const n = were.size;
      if (n < items.length) {
        // os que já foram saem da revisão; os outros ficam, com o que a pessoa escreveu
        const items2 = ((this._saveHere(s) && this._form.items) || f.items).filter((i) => !were.has(i.k));
        return this._saveStopped(s, n ? `${n} de ${items.length} já ${n === 1 ? "foi adicionado" : "foram adicionados"}.` : "", { ...t, items: items2, step: "review" });
      }
      const missing = this._saveEnd(s);
      this._haptic("success");
      this._releaseImages();
      const here = this._saveHere(s);
      if (here && other) {
        this._importToken = 0;
        this._opensOther(() => this._setForm({ step: "pick", rec: "off", text: "", images: [], items: [], provider: null, error: null, note: null, tentou: null, busy: "" }));
        if (this._step && history.state && history.state.rvStep) history.go(history.state.rvOver ? -2 : -1);
      } else if (here) this._closeSheet();
      const into = [...used].map((id) => this._list(id));
      const name = n === 1 ? items[0].name : countOf(into, n, "", "novo");
      if (other) this._dialogAdded(name);
      else if (this._dialogSaved(true, name, () => {})) return;
      const one = into.length === 1 ? into[0] : null;
      if (missing) this._showToast(`${countOf(into, n, "adicionado")}, mas faltou salvar ${missing.oque}. Abra e salve de novo.`);
      else if (here && other) this._showToast("Adicionado. Pode adicionar o próximo.");
      else this._showToast(`${countOf(into, n, "adicionado")} ${one ? `em ${clip(one.name, 24)}` : `em ${used.size} listas`}`);
    }

    /**
     * Aplicar: what was chosen goes to every selected item, with the same functions as the item sheet. What a list
     * can't take is left as it was: no deadline on a list without dates, no move out of a list that doesn't delete,
     * and, with equipment, the room stays the equipment's (as in the item sheet, where it is locked).
     */
    async _applyBulk() {
      if (this._form.busy) return;
      return this._saveRight(() => this._alterItems(this._form));
    }

    async _alterItems(f) {
      const rows = this._bulkRows();
      const ofList = !this._bsel && !!this._sel;
      const closes = () => {
        this._closeSheet();
        if (ofList) this._endSelect();
        else this._endBulk();
      };
      if (!rows.length) return closes();
      const s = this._saveStarts("salvar", taskOrItem(rows.map((r) => r.l), "As tarefas não foram alteradas.", "Os itens não foram alterados.", "O que você marcou não foi alterado."));
      const pts = f.setPts && this._ptsActive() ? Math.max(0, Math.min(1000, f.pts || 0)) : null;
      const target = f.target ? this._list(f.target) : null;
      const due = f.setDue && this._dueOn() ? { date: f.date || null, time: f.date ? f.time || null : null } : null;
      const eqOn = this._equipsOn();
      const equips = eqOn && f.setEquips ? f.equips || [] : null;
      const rooms = this._roomsOn() ? (equips && equips.length ? this._roomsOfEquips(equips) : f.setRooms ? f.rooms || [] : null) : null;
      const moved = new Map();
      const t = { tentou: f.tentou, movidos: f.movidos };
      const n = rows.length;
      let whole = 0;
      this._haptic("light");
      if (target) await this._rereadData();
      for (const { l, i } of rows) {
        const summary = i.summary || "";
        const before = s.faltou.length;
        let skip = false;
        if (equips) await this._setTaskEquip(l.id, summary, equips);
        if (rooms) {
          const own = equips ? [] : this._equipIdsOf(l.id, summary);
          const theirs = this._roomsOfEquips(own);
          if (own.length && theirs.join("|") !== [...rooms].join("|")) skip = true;
          else await this._setTaskRoom(l.id, summary, rooms);
        }
        if (f.setExt && this._extOn()) await this._setTaskExternal(l.id, summary, f.ext || null);
        const canDue = has(l.features, F.DUE_DATE) || has(l.features, F.DUE_DATETIME);
        if (due && !canDue) skip = true;
        if (target && target.id !== l.id) {
          if (has(l.features, F.DELETE) && (await this._moveItem(l, i, target, due && canDue ? due : null, t)) && s.faltou.length === before) {
            if (pts != null) await this._setTaskPoints(target.id, summary, pts);
            if (!moved.has(l.id)) moved.set(l.id, { l, itens: [] });
            moved.get(l.id).itens.push(i);
          } else skip = true;
        } else {
          if (pts != null && pts !== this._rawPoints(l.id, summary)) await this._setTaskPoints(l.id, summary, pts);
          if (due && canDue && has(l.features, F.UPDATE)) {
            const before = parseDue(i.due);
            const fields = day(before && before.date, before && before.time) !== day(due.date, due.time) ? this._dueFields(l, due.date, due.time, true) : {};
            if (Object.keys(fields).length) await this._call("update_item", { item: keyOf(i), ...fields }, l.id);
          }
        }
        if (s.faltou.length > before) {
          skip = true;
          if (s.faltou.some((x) => x.rede)) break; // sem conexão: os outros também não vão
        }
        if (!skip) whole++;
      }
      for (const { l, itens: items } of moved.values()) if (!(await this._removeFromList(l, items, true))) whole -= items.length;
      // sem conexão no meio, ou algo que o servidor recusou: a janela fica com as escolhas e o motivo, e o Aplicar de novo completa
      if (s.faltou.length) return this._saveStopped(s, whole > 0 ? `${whole} de ${countOf(rows.map((r) => r.l), n, "alterado")}.` : "", t);
      this._saveEnd(s);
      if (this._saveHere(s)) closes();
      this._showToast(whole === n ? countOf(rows.map((r) => r.l), n, "alterado") : `${whole} de ${countOf(rows.map((r) => r.l), n, "alterado")}: o resto não aceita a mudança`);
    }

    async _saveNewList(other = false) {
      const f = this._form;
      if (f.busy) return;
      const name = (f.name || "").trim();
      if (!name) return this._refuse("name");
      return this._saveRight(() => this._createList(f, name, other));
    }

    async _createList(f, name, other) {
      const s = this._saveStarts(other ? "outro" : "salvar", `A lista “${clip(name, 28)}” não foi criada.`);
      if (!other) this._dialogSave(); // na janela do CorrerIA, o salvo vem depois (sem o fechou)
      // sem resposta da outra vez, a lista pode ter sido criada assim mesmo
      const t = f.tentou && f.tentou.name === name ? f.tentou : { name, antes: this._L.map((l) => l.id) };
      const created = t === f.tentou && this._L.some((l) => l.origName === name && !t.antes.includes(l.id));
      try {
        if (!created) await this.hass.callWS({ type: "resolvia/lists/create", name, color: f.color || null });
      } catch (e) {
        didNotSave(this, e);
        return this._saveStopped(s, "", { tentou: t });
      }
      await this._loadPrefs(); // a cor da lista nova, que o servidor guardou
      this._saveEnd(s);
      const here = this._saveHere(s);
      if (other) {
        // A janela fica, limpa, com a cor que menos listas usam
        if (here) this._opensOther(() => this._openSheet("lista", { name: "", color: this._leastUsedColor() }));
        this._dialogAdded(name);
        this._showToast(here ? "Adicionado. Pode adicionar o próximo." : `Lista criada: ${clip(name, 28)}`);
        return;
      }
      if (here) this._closeSheet();
      if (this._dialogSaved(true, name, () => {})) return; // na janela do CorrerIA: o salvo com o nome
      this._showToast(`Lista criada: ${clip(name, 28)}`);
    }

    async _saveCustomize() {
      if (this._form.busy) return;
      return this._saveRight(() => this._customize(this._form));
    }

    async _customize(f) {
      const l = this._list(f.listId);
      const s = this._saveStarts("salvar", "A personalização não foi salva.");
      const prefs = (x) => ({
        name: (x.name || "").trim() || null,
        color: x.color || null,
        icon: x.icon || null,
        hidden: x.hidden ? true : null,
        dates_info: l && l.canDue && !x.deadlines ? true : null,
        // De quem é off: what was chosen before is kept as it was
        ...(this._ownersOn() ? { owner: (x.owner || "").trim() || null } : {}),
      });
      // só o que mudou desde que a janela abriu: o que outro aparelho mudou na mesma lista enquanto isso fica
      const was = f.de ? prefs(f.de) : {};
      const changes = Object.fromEntries(Object.entries(prefs(f)).filter(([k, v]) => v !== was[k]));
      const wasDone = !Object.keys(changes).length || (await this._saveListPrefs(f.listId, changes));
      if (!wasDone) return this._saveStopped(s);
      this._saveEnd(s);
      if (this._saveHere(s)) this._closeSheet();
    }
  };

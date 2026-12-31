/* Catalogar um cômodo por foto. */
import { API } from "../api/server.js";
import { needAi } from "../components/ai-card.js";
import { confirmBox, openDialog, ovSync, requestClose } from "../components/dialog.js";
import { optionsField, foldFields, fieldIcons } from "../components/fields.js";
import { dlgT } from "../components/item-row.js";
import { nav } from "../components/nav.js";
import { camera, imageFiles, pickFiles, roomPhotoPicker, uploadPhoto, wireDrop } from "../components/photos.js";
import { fail, toast } from "../components/toast.js";
import { clock, splitSpoken } from "../components/voice.js";
import { refreshAll } from "../core/render.js";
import { houseNumber, D, S, aiOn, derive, setRev, upsertItem, zonesOf, zonesOn } from "../core/state.js";
import { roomPk } from "../helpers/colors.js";
import { $, CAMERA, PREVIEW, ic, moneyInput, parseMoney, plural, src } from "../helpers/format.js";
import { attrs, draw, html, live, markBusy, nothing, chunks, valorVivo } from "../shared/lit.js";
import { Recorder, talkFor, VOICE_MAX_S, VOICE_RATE, micError } from "../shared/voice-recorder.js";
import { openRoomNew } from "./room-forms.js";
import { homeCats } from "./search.js";
import { aiStatus } from "./settings.js";
import { TEXT } from "../shared/text-sizes.js";

// ------------------------------------------------------------------ catalogar foto com IA (vários itens); também a revisão do Falar
export async function openCatalog({ room = null, zone = "", file = null, voice = false } = {}) {
  if (!D.rooms.length) { toast("Crie um cômodo antes."); openRoomNew(); return; }
  if (!aiOn()) { toast("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações."); return; }
  if (!voice && !(await needAi())) return;
  const zonesUse = zonesOn();
  const useAi = voice ? !!(await aiStatus()).ready : true; // IA ligada mas sem entidade que responda: o app separa sozinho
  const house = (rid) => D.rooms.some((r) => r.id === rid); // a área Bens não é cômodo
  // o cômodo de onde abriu; sem ele, a IA escolhe
  const C = { step: voice ? "voice" : file ? "ready" : "photo", room: room && house(room) ? room : "", zone: room && house(room) ? zone || "" : "", hint: "", file, uploading: false, results: [], keep: true, entity: "", error: null, raw: "", busy: false, token: 0,
    voice, heard: "", rec: "off", secs: 0, level: 0, note: "" };
  let rec = null, recTimer = null;
  const stopRec = () => { clearInterval(recTimer); if (rec) rec.cancel(); rec = null; };
  const title = voice ? "Falar" : "Catalogar itens com IA";
  const entry = openDialog({
    cls: "modal wide", label: title,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(voice ? "mic" : "scan", `${title}`)}</h2><button type="button" class="btn ghost icon" data-ct="cancel" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b drop" data-slot="body"></div><div class="dlg-f" data-slot="foot"></div></div>`,
    over: () => !!rec, // ouvindo, o Voltar só para o microfone (ovSync)
    backOver: () => { stopRec(); C.rec = "off"; render(); },
    guard: async () => C.step !== "review" || !C.results.some((r) => r.on) || confirmBox({ title: "Descartar os itens encontrados?", body: voice ? "Os itens do que você falou ainda não foram adicionados." : "Os itens lidos pela IA ainda não foram adicionados.", ok: "Descartar", cancel: "Voltar", danger: true }),
    onClose: () => { C.token++; stopRec(); },
  });
  const dlg = entry.dlg;
  const body = $('[data-slot="body"]', dlg), foot = $('[data-slot="foot"]', dlg);
  const roomName = (rid = C.room) => D.roomById.get(rid)?.name || "";
  const roomOpts = (sel, first) => chunks([first ? html`<option value="${first[0]}" .selected=${live(sel === first[0])}>${first[1]}</option>` : "", D.rooms.map((r) => html`<option value="${r.id}" .selected=${live(r.id === sel)}>${r.name}</option>`)]);
  // Um botão por cômodo, como no Novo item; a caixa de seleção fica no formulário, fora da vista, e é quem guarda o valor (o botão muda e avisa,
  // como se ela tivesse mudado)
  const roomField = (sel, first, need = false) => html`<div class="field"><span class="lbl" id="c-room-l">Cômodo</span>
      <select id="c-room" class="select outside${need ? " need" : ""}" data-ct-in="room" tabindex="-1" aria-hidden="true" aria-label="Cômodo">${roomOpts(sel, first)}</select>
      <div class="pick-grid" role="group" aria-labelledby="c-room-l">${[...(first && first[0] !== "" || (first && first[1] === "A IA escolhe") ? [[first[0], first[1], first[0] === "*" ? "layers" : "spark"]] : []), ...D.rooms.map((r) => [r.id, r.name, "rooms"])]
      .map(([v, t, i]) => { const p = i === "rooms" ? roomPk(v) : { cls: "", attr: null, ico: ic(i, "sm") }; return html`<button type="button" class="pk${v === sel ? " on" : ""}${p.cls}" data-ct-pick="${v}" aria-pressed="${v === sel}" ${attrs(p.attr)}>${p.ico}<span>${t}</span></button>`; })}</div></div>`;
  // na revisão, o cômodo de todos (com "Cada item no seu" quando a IA pôs em cômodos diferentes)
  const shared = () => { const set = new Set(C.results.map((r) => r.room || "")); return set.size === 1 ? [...set][0] : "*"; };
  const reviewRoom = () => {
    const sel = shared();
    return roomField(sel, sel === "*" ? ["*", "Cada item no seu"] : sel === "" ? ["", "Escolha o cômodo"] : null, sel === "");
  };
  const perItem = () => C.voice && C.results.length > 1; // quem fala pode citar um cômodo para cada item
  const heardBox = () => (C.heard ? html`<p class="heard">${ic("mic", "sm")}<span>“${C.heard}”</span></p>` : "");

  function render() {
    // O Falar e o Transcrevendo… depois dele, passos da janela larga de catalogar, até 440 px no computador (o .speak); nos outros passos, a largura
    // de sempre
    dlg.classList.toggle("speak", C.voice && (C.step === "voice" || C.step === "transcribing"));
    if (C.step === "voice") {
      const on = C.rec === "on";
      draw(html`<div class="voice${on ? " on" : ""}">
            <button type="button" class="voice-mic" data-ct="mic" style="--lvl:${on ? C.level.toFixed(2) : 0}" aria-label="${on ? "Pronto: enviar o que falei" : "Começar a falar"}"><span class="voice-ring"></span>${ic(on ? "check" : "mic")}</button>
            <div class="voice-state" aria-live="polite">${on ? html`<b>Ouvindo…</b> <span class="voice-time" .textContent=${live(clock(C.secs))}></span>` : C.rec === "starting" ? "Abrindo o microfone…" : "Toque no microfone e fale"}</div>
            <p class="voice-hint">${on ? "Toque de novo quando terminar." : "Ex.: “Sofá cinza, dois mil reais. TV preta de 55 polegadas, três mil.”"}</p>
          </div>
          ${C.error ? html`<div class="formerr cat-err">${C.error}</div>` : ""}
          <p class="voice-note">${useAi ? "" : "Sem IA, o InventarIA separa pelas vírgulas. "}Até ${plural(houseNumber("falar_minutos"), "minuto", "minutos")}.${PREVIEW ? " Na prévia, o microfone não grava: entra um exemplo." : ""}</p>`, body);
      // Só o Pronto; o X e o Voltar fecham
      draw(html`<button type="button" class="btn primary" data-ct="done" ?disabled=${!on}>${ic("check")}Pronto</button>`, foot);
    } else if (C.step === "transcribing") {
      draw(html`<div class="ai-wait voice-wait"><span class="spin lg"></span><b>Transcrevendo…</b></div>`, body);
      draw(html`<button type="button" class="btn" data-ct="stop">${ic("close")}Cancelar</button>`, foot);
    } else if (C.step === "photo" || C.step === "ready") {
      const hasRoomPhotos = (D.roomById.get(C.room)?.photos || []).length > 0;
      draw(html`<div class="form">
          <p class="muted" style="margin:0">A IA lista os objetos da foto.</p>
          ${C.file ? html`<div class="cat-photo"><img src="${src(C.file, "photos")}" alt="Foto escolhida" decoding="async" fetchpriority="high"></div>
              <div class="ct-actions"><button type="button" class="btn sm" data-ct="change">${ic("image", "sm")}Trocar foto</button></div>`
          : html`<div class="phs phs-large">
                ${C.uploading ? html`<div class="ph loading" style="aspect-ratio:4/3"><span class="spin lg"></span></div>` : html`
                ${CAMERA ? html`<button type="button" class="add" style="aspect-ratio:4/3" data-ct="camera">${ic("camera", "lg")}Tirar foto</button>` : ""}
                <button type="button" class="add" style="aspect-ratio:4/3" data-ct="upload">${ic("image", "lg")}Escolher fotos</button>
                ${hasRoomPhotos ? html`<button type="button" class="add" style="aspect-ratio:4/3" data-ct="roomphoto">${ic("images", "lg")}Foto do cômodo</button>` : ""}`}
              </div>`}
          ${/* Um campo embaixo do outro; a Zona, filho do .form, fecha pelo título como os outros (o fieldIcons) */ ""}
          ${roomField(C.room, ["", "A IA escolhe"])}
          ${zonesUse ? html`<div class="field"><label for="c-zone">Zona</label><input id="c-zone" class="input" data-ct-in="zone" data-sug="c-zones" .value=${valorVivo(C.zone)} placeholder="Deixe vazio para a IA sugerir" autocomplete="off">
            <datalist id="c-zones">${zonesOf(C.room).map((z) => html`<option value="${z}">`)}</datalist></div>` : ""}
          <div class="field"><label for="c-hint">Dica para a IA</label><textarea id="c-hint" class="input grow" rows="1" data-ct-in="hint" maxlength="${TEXT}" placeholder="Ex.: são taças de cristal; o vaso é de cerâmica" autocomplete="off" .value=${valorVivo(C.hint)}></textarea></div>
        </div>`, body);
      draw(html`<button type="button" class="btn primary" data-ct="read" ?disabled=${!C.file}>${ic("scan")}Catalogar</button>`, foot);
    } else if (C.step === "reading") {
      draw(C.voice ? html`${heardBox()}<div class="ai-wait voice-wait"><span class="spin lg"></span><b>Separando os itens…</b></div>`
        : html`<div class="cat-photo"><img src="${src(C.file, "photos")}" alt="" decoding="async" fetchpriority="high"><div class="scan"></div></div>
          <div class="ai-wait"><b>Lendo a foto…</b><span>Pode levar até um minuto.</span></div>`, body);
      draw(html`<button type="button" class="btn" data-ct="stop">${ic("close")}${C.voice ? "Cancelar" : "Cancelar leitura"}</button>`, foot);
    } else if (C.step === "error") {
      draw(html`${C.voice ? heardBox() : html`<div class="cat-photo"><img src="${src(C.file, "thumbs")}" alt="" class="cat-prev" loading="lazy" decoding="async"></div>`}
          <div class="formerr cat-err">${C.error}</div>
          ${C.raw ? html`<details class="ai-raw"><summary class="muted">Ver resposta da IA</summary><pre>${C.raw}</pre></details>` : ""}`, body);
      draw(html`<button type="button" class="btn" data-ct="back">${ic(C.voice ? "mic" : "back", "sm")}${C.voice ? "Falar de novo" : "Voltar"}</button><button type="button" class="btn primary" data-ct="read">${ic("refresh")}Tentar de novo</button>`, foot);
    } else if (C.step === "review") {
      const on = C.results.filter((r) => r.on).length;
      const all = shared(), each = perItem();
      const zl = [...new Set(C.results.map((r) => r.room).filter(Boolean))]; // uma lista de zonas para cada cômodo
      draw(html`${C.voice ? heardBox() : ""}<div class="cat-top">
            ${C.file ? html`<img src="${src(C.file)}" alt="" width="72" height="72" loading="lazy" decoding="async">` : ""}
            <b>${C.results.length ? plural(C.results.length, "item encontrado", "itens encontrados") : "Nenhum item encontrado"}</b></div>
          ${C.more ? html`<p class="inote on-top">${ic("info")}<span>${C.voice ? "Faltaram uns itens. Adicione estes e fale os outros." : "Faltaram uns itens. Adicione estes e mande outra foto, mais de perto."}</span></p>` : ""}
          ${C.results.length ? html`<div class="form cat-form">${reviewRoom()}</div>` : ""}
          ${C.note ? html`<p class="inote on-top">${ic("info")}<span>${C.note}</span></p>` : ""}
          ${C.example ? html`<p class="inote on-top">${ic("info")}<span>Exemplo simulado da prévia.</span></p>` : ""}
          ${C.results.length ? html`${zonesUse ? zl.map((rid, k) => html`<datalist id="cr-zones-${k}">${zonesOf(rid).map((z) => html`<option value="${z}">`)}</datalist>`) : ""}<ul class="found">${C.results.map((r, i) => html`<li class="${r.on ? "" : "off"}">
            <label class="nfce-ck"><input type="checkbox" class="fcheck nfce-chk" data-ri="${i}" data-rf="on" .checked=${live(!!r.on)} aria-label="Adicionar ${r.name}"><span class="pk" aria-hidden="true">${ic("check", "sm")}</span></label>
            <div class="fbody">
              <div class="frow"><textarea class="input grow fname" rows="1" data-ri="${i}" data-rf="name" aria-label="Nome" data-size="cat-nome" .value=${valorVivo(r.name)}></textarea>
                <input class="input" data-ri="${i}" data-rf="qty" .value=${valorVivo(r.qty)} aria-label="Quantidade">
                <div class="money"><input class="input" data-ri="${i}" data-rf="value" .value=${valorVivo(moneyInput(r.value))} inputmode="decimal" aria-label="Valor total"></div></div>
              <div class="frow2">${each ? html`<select class="select${r.room ? "" : " need"}" data-ri="${i}" data-rf="room" aria-label="Cômodo">${roomOpts(r.room || "", r.room ? null : ["", "Qual cômodo?"])}</select>` : ""}
                <select class="select" data-ri="${i}" data-rf="cat" aria-label="Categoria">${homeCats(r.cat).map(([k, v]) => html`<option value="${k}" .selected=${live(k === r.cat)}>${v}</option>`)}</select>
                ${zonesUse ? html`<input class="input" data-ri="${i}" data-rf="zone" .value=${valorVivo(r.zone)} data-sug=${r.room ? `cr-zones-${zl.indexOf(r.room)}` : nothing} placeholder="Zona" aria-label="Zona" autocomplete="off">` : ""}</div>
              ${r.details ? html`<p class="fdet">${r.details}</p>` : ""}
              ${r.existing || r.confidence === "baixa" ? html`<div class="fflag">${r.existing ? html`<span class="pill warn">Parece já cadastrado: ${r.existing}</span>` : ""}${r.confidence === "baixa" ? html`<span class="pill">IA pouco segura, confira</span>` : ""}</div>` : ""}
            </div></li>`)}</ul>
          ${!C.file || !house(all) || (D.roomById.get(all)?.photos || []).some((p) => p.file === C.file) ? "" : html`<div class="form cat-options">${optionsField(html`<label class="id-opt"><span><b>Guardar esta foto</b><small>Nas fotos de ${roomName(all)}.</small></span><span class="switch"><input type="checkbox" role="switch" switch data-ct-in="keep" .checked=${live(!!C.keep)}><span class="track" aria-hidden="true"></span></span></label>`)}</div>`}`
        : html`<p class="muted">${C.voice ? "Não achei itens no que você falou." : "Nenhum objeto encontrado. Tente uma foto mais próxima ou uma dica."}</p>`}`, body);
      // Na revisão do Catalogar com itens, só Adicionar e abrir outro e Adicionar. Sem nada para adicionar, só o que resolve: falar de novo
      // ou escolher outra foto
      draw(!C.results.length ? html`<button type="button" class="btn primary" data-ct="back">${C.voice ? html`${ic("mic")}Falar de novo` : html`${ic("image")}Outra foto`}</button>`
        : html`${C.voice ? html`<button type="button" class="btn only-ic" data-ct="back" aria-label="Falar de novo" title="Falar de novo">${ic("mic", "sm")}</button>` : ""}
          <button type="button" class="btn other" data-ct="outro" ?disabled=${!on}>${ic("plus")}Adicionar e abrir outro</button>
          <button type="button" class="btn primary" data-ct="add" ?disabled=${!on}>${ic("plus")}${on > 1 ? `Adicionar ${on} itens` : on === 1 ? "Adicionar 1 item" : "Adicionar"}</button>`, foot);
    }
    // O corpo é desenhado depois de a janela abrir, então os campos ganham aqui o ícone e o fecha-e-abre (e, com dois ou mais, o Abrir tudo)
    fieldIcons(body);
    foldFields(dlg);
    ovSync();
  }
  const setFile = async (files) => {
    const f = imageFiles(files)[0];
    if (!f) { if ((files || []).length) toast("Escolha uma foto em JPG ou PNG.", { error: true }); return; }
    C.uploading = true; C.file = null; C.step = "photo"; render();
    try { C.file = await uploadPhoto(f); C.step = "ready"; } catch (e) { fail(e); }
    finally { C.uploading = false; if (document.contains(dlg)) render(); }
  };
  if (!voice) wireDrop(entry, body, setFile);
  async function startRec() {
    if (rec) return;
    talkFor(houseNumber("falar_minutos"));
    C.error = null; C.rec = "starting"; C.secs = 0; C.level = 0; render();
    const r = new (window.INV_RECORDER || Recorder)((lvl) => { C.level = lvl; });
    rec = r;
    try { await r.start(); }
    catch (err) { r.cancel(); if (rec === r) rec = null; C.rec = "off"; C.error = micError(err); if (document.contains(dlg)) render(); return; }
    if (rec !== r || !document.contains(dlg) || C.step !== "voice") { r.cancel(); return; }
    C.rec = "on"; render();
    clearInterval(recTimer);
    recTimer = setInterval(() => { // só o anel e o relógio mudam: a tela não é redesenhada a cada volta
      if (rec !== r) { clearInterval(recTimer); return; }
      C.secs = r.seconds();
      $(".voice-mic", dlg)?.style.setProperty("--lvl", C.level.toFixed(2));
      const t = $(".voice-time", dlg);
      if (t) t.textContent = clock(C.secs);
      if (C.secs >= VOICE_MAX_S) finishRec();
    }, 120);
  }
  async function finishRec() {
    const r = rec;
    if (!r) return;
    clearInterval(recTimer); rec = null;
    const pcm = r.stop();
    C.rec = "off";
    if (pcm.length < VOICE_RATE * 0.4) { C.error = "Não ouvi nada. Toque no microfone e fale."; render(); return; }
    const my = ++C.token;
    C.step = "transcribing"; C.error = null; render();
    try {
      const res = await API.raw("POST", "api/voice", pcm);
      if (my !== C.token) return;
      C.heard = res.text || "";
      await readSpoken(my);
    } catch (e) {
      if (my !== C.token) return;
      C.step = "voice"; C.error = e.message;
      if (document.contains(dlg)) render();
    }
  }
  const pickRoom = (r, res) => [r.room, res.room, C.room].find((x) => x && house(x)) || "";
  // A zona da tela de onde o Falar abriu é só do item que fica no cômodo dela
  const voiced = (r, room) => ({ ...r, room, zone: zonesUse ? r.zone || (room && room === C.room ? C.zone : "") : "" });
  async function readSpoken(my = ++C.token) {
    C.note = "";
    if (!useAi) {
      C.more = false;
      C.results = splitSpoken(C.heard).map((r) => voiced(r, C.room));
      C.note = "Sem IA: separado pelas vírgulas. Confira nomes e valores.";
      C.step = "review"; render();
      return;
    }
    C.step = "reading"; C.error = null; C.raw = ""; render();
    try {
      const res = await API.post("api/ai/text", { text: C.heard, room: C.room });
      if (my !== C.token) return;
      C.more = res.more === true;
      C.results = (res.items || []).map((r) => ({ ...voiced(r, pickRoom(r, res)), on: !r.existing }));
      C.step = "review";
    } catch (e) {
      if (my !== C.token) return;
      C.step = "error"; C.error = e.message; C.raw = (e.data && e.data.raw) || "";
    }
    if (document.contains(dlg)) render();
  }
  async function read() {
    if (C.voice) { if (C.heard) readSpoken(); return; }
    if (!C.file) return;
    const my = ++C.token;
    C.step = "reading"; C.error = null; C.raw = ""; render();
    try {
      const res = await API.post("api/ai/identify", { file: C.file, mode: "multi", room: C.room, hint: C.hint });
      if (my !== C.token) return;
      C.entity = res.entity || "";
      C.example = !!res.example;
      C.more = res.more === true;
      C.results = (res.items || []).map((r) => ({ ...r, room: pickRoom(r, res), zone: zonesUse ? C.zone || r.zone || "" : "", on: !r.existing }));
      C.step = "review";
    } catch (e) {
      if (my !== C.token) return;
      C.step = "error"; C.error = e.message; C.raw = (e.data && e.data.raw) || "";
    }
    if (document.contains(dlg)) render();
  }
  async function add(other = false) {
    const chosen = C.results.filter((r) => r.on);
    if (!chosen.length || C.busy) return;
    const bad = chosen.find((r) => !String(r.name).trim() || Number.isNaN(parseMoney(r.value)));
    if (bad) { toast(!String(bad.name).trim() ? "Um dos itens está sem nome." : `Valor inválido em ${bad.name}.`, { error: true }); return; }
    const lost = chosen.find((r) => !house(r.room));
    if (lost) {
      toast(perItem() ? `Escolha o cômodo de ${String(lost.name).trim()}.` : "Escolha o cômodo.", { error: true });
      $(perItem() ? `[data-ri="${C.results.indexOf(lost)}"][data-rf="room"]` : "#c-room", dlg)?.focus();
      return;
    }
    const one = new Set(chosen.map((r) => r.room)).size === 1 ? chosen[0].room : "";
    C.busy = true;
    const btn = $(other ? '[data-ct="outro"]' : '[data-ct="add"]', dlg);
    markBusy(btn, html`<span class="spin"></span>Adicionando`);
    try {
      const res = await API.post("api/items/batch", {
        items: chosen.map((r) => ({ room: r.room, zone: zonesUse ? (r.zone || "").trim() : "", name: String(r.name).trim(), details: r.details || "", cat: r.cat, qty: String(r.qty || "1").trim() || "1", value: parseMoney(r.value), photos: C.file ? [C.file] : [], source: C.voice ? "voz" : "ia" })),
        roomPhoto: C.file && C.keep && one ? { room: one, file: C.file, label: (C.hint || chosen.slice(0, 3).map((r) => String(r.name).trim()).join(", ")).slice(0, 160) } : null,
      });
      setRev(res.rev);
      res.items.forEach(upsertItem);
      if (res.rooms) S.rooms = res.rooms;
      derive();
      C.results = [];
      if (other) {
        // a janela fica, de novo na foto (ou no Falar), com o mesmo cômodo e a mesma zona
        C.busy = false; C.file = null; C.hint = ""; C.heard = ""; C.raw = ""; C.error = null; C.note = ""; C.keep = true;
        C.step = C.voice ? "voice" : "photo"; C.rec = "off";
        refreshAll();
        if (document.contains(dlg)) render();
        toast("Adicionado. Pode adicionar o próximo.");
        return;
      }
      requestClose(entry, { force: true });
      refreshAll();
      const n = plural(res.items.length, "item adicionado", "itens adicionados");
      if (one) toast(`${n} em ${roomName(one)}`, { action: "Ver", onAction: () => nav(`#/c/${encodeURIComponent(one)}`) });
      else toast(`${n} em ${new Set(chosen.map((r) => r.room)).size} cômodos`);
    } catch (e) { fail(e); C.busy = false; if (document.contains(dlg)) render(); }
  }
  dlg.addEventListener("click", async (e) => {
    const pk = e.target.closest("[data-ct-pick]");
    if (pk) {
      const s = $("#c-room", dlg);
      if (s && s.value !== pk.dataset.ctPick) { s.value = pk.dataset.ctPick; s.dispatchEvent(new Event("change", { bubbles: true })); }
      return;
    }
    const b = e.target.closest("[data-ct]");
    if (!b) return;
    const act = b.dataset.ct;
    if (act === "cancel") requestClose(entry);
    else if (act === "mic") { if (C.rec === "on") finishRec(); else if (C.rec === "off") startRec(); }
    else if (act === "done") finishRec();
    else if (act === "upload") pickFiles(setFile, { multiple: false });
    else if (act === "camera") camera(setFile, { title: "Catalogar itens" });
    else if (act === "change") { C.file = null; C.step = "photo"; render(); }
    else if (act === "roomphoto") { const [f] = await roomPhotoPicker(C.room); if (f) { C.file = f; C.keep = false; C.step = "ready"; render(); } }
    else if (act === "read") read();
    else if (act === "stop" || act === "back") {
      C.token++;
      if (C.voice) { stopRec(); C.step = "voice"; C.rec = "off"; C.results = []; C.error = null; render(); if (act === "back") startRec(); }
      else { C.step = C.file ? "ready" : "photo"; render(); }
    }
    else if (act === "add") add();
    else if (act === "outro") add(true);
  });
  dlg.addEventListener("input", (e) => {
    const t = e.target;
    if (t.dataset.ctIn === "zone") C.zone = t.value;
    else if (t.dataset.ctIn === "hint") C.hint = t.value;
    else if (t.dataset.ri != null && t.dataset.rf !== "on") C.results[+t.dataset.ri][t.dataset.rf] = t.value;
  });
  dlg.addEventListener("change", (e) => {
    const t = e.target;
    if (t.dataset.ctIn === "room") {
      if (C.step === "review") { if (house(t.value)) C.results.forEach((r) => { r.room = t.value; }); } // o de todos
      else C.room = t.value;
      render();
    }
    else if (t.dataset.rf === "room") { C.results[+t.dataset.ri].room = t.value; render(); }
    else if (t.dataset.ctIn === "keep") C.keep = t.checked;
    else if (t.dataset.rf === "on") { C.results[+t.dataset.ri].on = t.checked; render(); }
    else if (t.dataset.rf === "cat") C.results[+t.dataset.ri].cat = t.value;
  });
  dlg.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.keyCode !== 229 && e.target.dataset.ctIn === "hint" && C.file) { e.preventDefault(); read(); } });
  render();
  if (voice) startRec();
}

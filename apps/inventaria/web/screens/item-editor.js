/* A janela de editar um item. */
import { API } from "../api/server.js";
import { needAi } from "../components/ai-card.js";
import { ATT_MAX, ATT_MB, attachmentSend, attachmentsBody, attSize } from "../components/attachments.js";
import { readCode } from "../components/barcode.js";
import { calendarCal, dayPlus, inMonths } from "../components/calendar.js";
import { kindButton, choiceField, bindChoices, renderChoices } from "../components/choices.js";
import { confirmBox, storeBy, openDialog, requestClose } from "../components/dialog.js";
import { toggleField, cardOn, warBr, warIso, fieldIcons, fieldValues } from "../components/fields.js";
import { dlgT, oti, noYear } from "../components/item-row.js";
import { nav } from "../components/nav.js";
import { pasteMessage } from "../components/paste-message.js";
import { camera, imageFiles, pickFiles, roomPhotoPicker, uploadPhoto, wireDrop } from "../components/photos.js";
import { fail, dialogScroll, toast } from "../components/toast.js";
import { finalizeSwap } from "../components/viewer.js";
import { siteOf, webFills, webPhotoSearch } from "../components/web-photos.js";
import { CAT, CCAT, CCATS, DURS, durNum, durParts } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { dialogAdded } from "../core/add-window.js";
import { ASSETS_GROUPS, ASSETS_NEW, CONS_NEW, D, BATTERIES, S, aiOn, attOn, apOn, assetsGroup, assetsId, assetsOn, consRoomOn, consId, derive, warOn, isAssets, isCons, itemsOn, lastRoom, partsOn, pillTxt, realRoom, roomOptions, serpPhotosOn, setRev, upsertItem, usedIds, zonesOf, zonesOn } from "../core/state.js";
import { roomPk } from "../helpers/colors.js";
import { $, $$, CAMERA, COARSE, LS, MULTI_PICK, cursorNo, ic, icTxt, money, moneyInput, norm, parseMoney, plural, qtyClean, qtyNum, src } from "../helpers/format.js";
import { attrs, clearBusy, draw, html, live, markBusy, chunks, renderInto, travar, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { cardsOf, metersOf, monthsTxt } from "./home.js";
import { searchOn } from "./item-research.js";
import { deleteItem } from "./item-sheet.js";
import { ARRIVED, WARRANTIES, VALIDITIES } from "./item-shopping.js";
import { openManual } from "./research-manuals.js";
import { openRoomNew } from "./room-forms.js";
import { homeCats } from "./search.js";

// ------------------------------------------------------------------ editor de item lido: o código de barras já lido, {ean, validade, lote}; foco
// "validade": abre com o campo à vista
export function openEditor({ item = null, dup = null, room = null, zone = null, photos = null, cat = "", lido: readData = null, foco: focus = "" } = {}) {
  const from = item || dup || {};
  // sem os itens da casa, o que se adiciona é um bem (ou um consumível)
  const rid = from.room || (room && (D.roomById.has(room) || room === ASSETS_NEW || room === CONS_NEW) ? room : itemsOn() ? lastRoom() : assetsOn() ? assetsId() : consId());
  if (!rid) { toast("Crie um cômodo antes de adicionar itens."); openRoomNew(); return; }
  const usedButtons = () => {
    const bt = (v, iconName, name, on) => { const p = iconName === "rooms" ? roomPk(v) : { cls: "", attr: null, ico: ic(iconName, "sm") }; return html`<button type="button" class="pk${on ? " on" : ""}${p.cls}" data-usado="${v}" aria-pressed="${on}" ${attrs(p.attr)}>${p.ico}<span>${name}</span></button>`; };
    return chunks([bt("", "close", "Nenhum", !F.usedIn.length), D.rooms.length > 1 ? bt("*", "home", "Todos", D.rooms.every((r) => F.usedIn.includes(r.id))) : "", D.rooms.map((r) => bt(r.id, "rooms", r.name, F.usedIn.includes(r.id)))]);
  };
  const F = {
    id: item ? item.id : null, base: item ? item.updatedAt : null,
    name: from.name || "", details: from.details || "", room: rid,
    // sem zonas, item novo nasce sem zona; um item existente guarda a dele, escondida
    zone: item ? item.zone || "" : !zonesOn() ? "" : from.zone != null ? from.zone : zone != null ? zone : LS.get("lastZone:" + rid, "") || "",
    cat: from.cat || cat || "", qty: from.qty ? qtyClean(from.qty) : "1", value: from.value ? moneyInput(from.value) : "", // `cat`, a do filtro da tela
    dur: durNum(from.dur) ? String(durNum(from.dur)) : "", // Só num consumível
    usedIn: usedIds(from), // Onde se usa (Consumíveis por cômodo); Um ou vários
    flag: from.flag || "", photos: [...(from.photos || photos || [])], photoSrc: { ...(from.photoSrc || {}) },
    warranty: warBr(from.warranty), // A Garantia até, DD/MM/AAAA
    arrived: (item && item.arrived) || "", // Comprei pela internet, AAAA-MM-DD (a cópia não leva)
    validade: item ? warBr(item.validade) : "", lote: (item && item.lote) || "", // Os da embalagem (o Duplicar não leva)
    brand: from.brand || "", model: from.model || "", // A marca e o modelo (o Manual e recall)
    lentTo: (item && item.lentTo) || "", lentAt: (item && item.lentAt) || "", // Emprestado (a cópia nasce em casa)
    card: ((item && item.card) || {}).id || "", cardEm: ((item && item.card) || {}).em || "", // Comprei no cartão (a cópia não leva)
    medidor: (item && item.medidor) || "", // O Medidor de luz (a cópia não leva)
    pecas: (dup && dup.pecas) || [], // O que ele usa: a cópia leva
    pilTipo: (from.pilha || {}).tipo || "", pilN: String((from.pilha || {}).n || 1), pilOutro: false,
    fipe: from.fipe ? `${from.fipe} ${from.fipeYear || ""}`.trim() : "", // O código da Tabela FIPE e o ano (um veículo)
    source: item ? item.source || "manual" : dup ? dup.source || "manual" : "manual",
    dirty: !!(dup || (photos && photos.length)), busy: false, uploading: 0, hint: "",
    aiBusy: "", message: "", // O que a IA está lendo («a foto», «a mensagem»), e a mensagem colada que ela não conseguiu ler
    anxNovos: [], // Os anexos de um item novo, que vão depois de ele ser salvo
  };
  // um bem (casa, terreno, carro) não tem cômodo, zona nem a lista de categorias da casa: só o tipo (Imóvel, Veículo ou Outro, os grupos de Mais >
  // Bens). Para levar um bem a um cômodo, Mover. Um consumível (sabão em pó, filtro de café) também não tem cômodo nem zona: tem a categoria, a
  // quantidade e, no lugar dos detalhes, o que é e para que serve (é por aí que se acha depois)
  const well = isAssets(rid), cons = isCons(rid), what = well ? "bem" : cons ? "consumível" : "item";
  const newAttHtml = () => html`${F.anxNovos.length ? html`<ul class="attachment-l">${F.anxNovos.map((f, i) => html`<li class="attachment-row"><div class="attachment-t">${ic(f.type === "application/pdf" ? "file" : "image")}<span class="attachment-n"><b>${f.name || "arquivo"}</b>
        <span>${attSize(f.size)} · vai junto ao salvar</span></span></div><div class="attachment-b" data-choice-grid><button type="button" class="btn sm" data-ed="anx-tirar" data-i="${i}">${ic("close", "sm")}Tirar</button></div></li>`)}</ul>`
      : html`<p class="muted attachment-empty">${well ? "A escritura, o IPVA, o seguro, o CRLV: em PDF ou foto." : "A nota fiscal, a garantia, o manual: em PDF ou foto."}</p>`}
      ${F.anxNovos.length < ATT_MAX ? html`<div class="attachment-add"><button type="button" class="btn" data-ed="anx-add">${ic("plus")}Adicionar arquivo</button>
        ${CAMERA ? html`<button type="button" class="btn" data-ed="anx-cam">${ic("camera")}Tirar foto</button>` : ""}</div>` : ""}`;
  const title = item ? `Editar ${what}` : dup ? `Duplicar ${what}` : `Novo ${what}`;
  // O novo e o duplicado com o Adicionar; o que já existe, com o Salvar (o ícone volta junto depois do Salvando)
  const saveLbl = F.id ? html`${ic("check")}Salvar` : html`${ic("plus")}Adicionar`;
  // No item novo (não no Duplicar nem na janela de outro app, que fecha ao salvar), o botão com contorno ao lado do Adicionar; o save(true) adiciona
  // e deixa a janela limpa, no mesmo cômodo, na mesma zona e na mesma categoria: também na janela do CorrerIA, que fica aberta e recebe o adicionado
  // (o dialogAdded)
  const other = !item && !dup;
  // no novo, embaixo do nome (o código preenche o produto); nos outros, na Validade
  const lerBt = html`<button type="button" class="btn f-man-btn" data-ed="codigo">${ic("scan-barcode")}Ler código de barras</button>`;
  const otherCat = ASSETS_GROUPS.some(([k]) => k && k === F.cat) ? "outros" : F.cat || "outros"; // Outro guarda a categoria de um item que veio de um cômodo
  const kindBtns = () => chunks(ASSETS_GROUPS.map(([k]) => kindButton(k, (k || "") === assetsGroup(F), { 'data-ed': 'tipo' })));
  // A duração estimada de um consumível: os atalhos (e a de agora, se for outra, como a que veio do CorrerIA). E a Outra, com o número e a
  // unidade num quadro logo abaixo (a duração que não é um atalho abre nela)
  if (F.durOutra === undefined) F.durOutra = !!durNum(F.dur) && !DURS.some(([k]) => k === durNum(F.dur));
  const durChips = () => chunks([["", "Sem duração"], ...DURS, ["outra", "Outra"]]
    .map(([k, t]) => html`<label class="chip"><input type="radio" name="dur" value="${k}" .checked=${live(!!(F.durOutra ? k === "outra" : String(k) === String(F.dur || "")))}>${icTxt(k === "" ? "close" : k === "outra" ? "edit" : "calendar", t)}</label>`));
  const durOther = () => {
    if (!F.durOutra) return "";
    const [n, unit] = durParts(F.dur);
    return html`<div class="sub-box duration-other"><div class="row2">
        <div class="field"><label for="f-dur-n">Quanto</label><input id="f-dur-n" class="input" name="durN" inputmode="numeric" maxlength="4" .value=${valorVivo(F.durN ?? n)} placeholder="Ex.: 2"></div>
        <div class="field"><label for="f-dur-u">Unidade</label><select id="f-dur-u" class="select" name="durU">${[[1, "dias"], [7, "semanas"], [30, "meses"], [365, "anos"]]
        .map(([k, t]) => html`<option value="${k}" .selected=${live(!!(k === +(F.durU ?? unit)))}>${t}</option>`)}</select></div></div>
        <p class="err" data-err="dur" ?hidden=${live(true)}></p></div>`;
  };
  const durCount = () => { const n = Math.trunc(+String(F.durN ?? "").replace(",", ".")), unit = +(F.durU ?? 30); F.dur = n > 0 ? String(n * unit) : ""; };
  const roomField = choiceField("f-room", "room", "Cômodo", roomOptions(F.room));
  const zoneField = html`<div class="field"><label for="f-zone">Zona</label><input id="f-zone" class="input" name="zone" data-sug="f-zones" maxlength="120" autocomplete="off" .value=${valorVivo(F.zone)} placeholder="Ex.: Estante, Bancada"><datalist id="f-zones"></datalist></div>`;
  const entry = openDialog({
    cls: "modal", label: title,
    html: html`<div class="dlg">
        <div class="dlg-h"><h2>${dlgT(well ? "home" : cons ? "drop" : "package", `${title}`)}</h2><button type="button" class="btn ghost icon" data-ed="cancel" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b drop" data-ed-form novalidate autocomplete="off">
          <div class="form">
            ${/* O Nome e, logo depois, as Fotos e IA */ ""}
            <div class="field"><label for="f-name">Nome</label><textarea id="f-name" class="input grow" rows="1" name="name" aria-required="true" maxlength="200" placeholder="${well ? "Ex.: Apartamento na praia" : cons ? "Ex.: Filtro de café" : "Ex.: Cafeteira elétrica"}" enterkeyhint="next" .value=${valorVivo(F.name)}></textarea>
              <p id="err-f-name" class="err" data-err="name" hidden></p>${cons && other ? lerBt : ""}</div>
            <div class="field"><span class="lbl">${aiOn() ? "Fotos e IA" : "Fotos"}</span><div class="phs" data-slot="photos"></div>
              ${aiOn() && !F.id ? html`<div class="aibox" data-slot="ai"></div>` : ""}</div>
            <div class="field"><label for="f-details">${cons ? "O que é e para que serve" : "Detalhes"}</label><textarea id="f-details" class="textarea" name="details" rows="3" maxlength="4000" placeholder="${well ? "Endereço, modelo, ano e estado" : cons ? "Ex.: Para o café da manhã, uma folha por vez" : "Marca, modelo, cor, tamanho e estado"}" .value=${valorVivo(F.details)}></textarea></div>
            ${well ? html`<div class="field"><span class="lbl" id="f-kind-l">Tipo</span><div class="seg kind" role="group" aria-labelledby="f-kind-l" data-slot="tipo" ${renderInto(kindBtns())}></div></div>`
            : html`${cons ? "" : zonesOn() ? chunks([roomField, zoneField]) : roomField}
            ${choiceField("f-cat", "cat", "Categoria", html`<option value="">Escolha a categoria</option>${(cons ? CCATS : homeCats(F.cat)).map(([k, v]) => html`<option value="${k}" .selected=${live(k === F.cat)}>${v}</option>`)}`)}`}
            ${cons && consRoomOn() ? html`<div class="field"><span class="lbl" id="f-used-l">Cômodos onde é usado</span><div class="pick-grid" id="f-used" role="group" aria-labelledby="f-used-l" ${renderInto(usedButtons())}></div></div>` : ""}
            ${cons ? html`<div class="field" id="f-dur"><span class="lbl" id="f-dur-l">Duração estimada</span>
              <div class="chips grid durs" role="radiogroup" aria-labelledby="f-dur-l" data-slot="durs" ${renderInto(durChips())}></div>
              <div data-slot="dur-outra" ${renderInto(durOther())}></div></div>
            <div class="field foldable${F.validade || focus === "validade" ? "" : " shut"}" data-lembra="nao" data-f="validade" id="f-val-f"><span class="lbl" id="f-val-l">Validade</span>
              <div class="chips grid durs" role="radiogroup" aria-labelledby="f-val-l">${VALIDITIES.map(([v, t, i]) => html`<label class="chip" ?data-val-outra=${v === "outra"}><input type="radio" name="valEsc" value="${v}">${ic(i, "sm")}<span ?data-val-l=${v === "outra"}>${t}</span></label>`)}</div>
              <div data-val-cal hidden></div><input type="hidden" id="f-val" name="validade" value="">${other ? "" : lerBt}</div>
            <div class="field foldable" data-lembra="nao" data-f="lote" id="f-batch-f" hidden><label class="lbl" for="f-batch">${oti("tag")}Lote</label><input id="f-batch" class="input" name="lote" maxlength="40" autocomplete="off" value=""></div>` : ""}
            <div class="field" id="f-qv" ?hidden=${cons}><span class="lbl" id="f-qv-l">Valores</span>
              <div class="row3">
                <div class="field"><label for="f-qty">Quantidade</label><input id="f-qty" class="input" name="qty" maxlength="30" .value=${valorVivo(F.qty)} inputmode="text"></div>
                <div class="field"><label for="f-value">Valor total</label><div class="money"><input id="f-value" class="input" name="value" inputmode="decimal" .value=${valorVivo(F.value)} placeholder="0"></div>
                  <p class="unit-hint" data-slot="unit"></p><p class="err" data-err="value" hidden></p></div>
              </div>
            </div>
            ${well ? html`<div class="field foldable${F.fipe ? "" : " shut"}" data-lembra="nao" data-f="fipe" id="f-fipe-f" ?hidden=${!(F.cat === "veiculos")}><span class="lbl" id="f-fipe-l">Tabela FIPE</span><input id="f-fipe" class="input" name="fipe" inputmode="text" maxlength="20" autocomplete="off" aria-labelledby="f-fipe-l" placeholder="Código e ano: 001234-5 2020" .value=${valorVivo(F.fipe)}><p class="err" data-err="fipe" hidden></p></div>` : ""}
            ${cons || !warOn() ? "" : html`<div class="field foldable${F.arrived ? "" : " shut"}" data-lembra="nao" data-f="arrived" id="f-che-f"><span class="lbl" id="f-che-l">${oti("package")}Comprei pela internet</span>
              <div class="chips grid" role="radiogroup" aria-labelledby="f-che-l">${ARRIVED.map(([v, t, i]) => html`<label class="chip" ?data-che-outra=${v === "outra"}><input type="radio" name="cheEsc" value="${v}">${ic(i, "sm")}<span ?data-che-l=${v === "outra"}>${t}</span></label>`)}</div>
              <div data-che-cal hidden></div><p class="help">São ${S.prazos.desistir} dias para devolver, contados de quando chegou.</p><p class="err" data-err="arrived" hidden></p></div>`}
            ${cons || !warOn() ? "" : html`<div class="field foldable${F.warranty ? "" : " shut"}" data-lembra="nao" data-f="warranty" id="f-warranty-f"><span class="lbl" id="f-warranty-l">Garantia até</span>
              <div class="chips grid" role="radiogroup" aria-labelledby="f-warranty-l">${WARRANTIES.map(([v, t, i]) => html`<label class="chip" ?data-gar-outra=${v === "outra"}><input type="radio" name="garEsc" value="${v}">${ic(i, "sm")}<span ?data-gar-l=${v === "outra"}>${t}</span></label>`)}</div>
              <div data-gar-cal hidden></div><input type="hidden" id="f-warranty" name="warranty" value="${F.warranty}"><p class="err" data-err="warranty" hidden></p></div>`}
            ${cons || !cardOn() || !cardsOf(item).length ? "" : html`<div class="field foldable${F.card ? "" : " shut"}" data-lembra="nao" data-f="card" id="f-car-f"><label class="lbl" for="f-car">Comprei no cartão</label>
              <select id="f-car" class="select" name="card"><option value="">Nenhum</option>${cardsOf(item).map((c) => html`<option value="${c.id}" .selected=${live(c.id === F.card)}>${c.nome}</option>`)}</select>
              <div class="field lent-day" data-car-dia hidden><span class="lbl" id="f-car-d">Dia da compra</span>
                <div><div class="chips grid" role="radiogroup" aria-labelledby="f-car-d">${[["", "Não sei", "close"], ["hoje", "Hoje", "sun"], ["ontem", "Ontem", "history"], ["outra", "Outro dia", "calendar"]].map(([v, t, i]) => html`<label class="chip" ?data-car-outra=${v === "outra"}><input type="radio" name="carDia" value="${v}">${ic(i, "sm")}<span ?data-car-l=${v === "outra"}>${t}</span></label>`)}</div></div>
                <div data-car-cal hidden></div><p class="help" data-car-dica></p></div></div>`}
            ${cons || !searchOn() ? "" : html`<div class="field foldable${F.brand || F.model || focus === "marca" ? "" : " shut"}" data-lembra="nao" data-f="marca" id="f-brand-f"><span class="lbl" id="f-brand-l">Marca e modelo</span>
              <div class="row2"><div class="field"><label for="f-brand">Marca</label><input id="f-brand" class="input" name="brand" maxlength="60" autocomplete="off" .value=${valorVivo(F.brand)} placeholder="Ex.: Marca X"></div>
                <div class="field"><label for="f-model">Modelo</label><input id="f-model" class="input" name="model" maxlength="60" autocomplete="off" .value=${valorVivo(F.model)} placeholder="Ex.: AB123"></div></div>
              <p class="help">Para o Manual e recall${partsOn() && !well ? " e O que ele usa" : ""}. Nunca o número de série ou o IMEI.</p><p class="err" data-err="brand" hidden></p>
              ${F.id ? html`<button type="button" class="btn f-man-btn" data-ed="manual">${ic("search")}Buscar manual e recall</button>` : ""}</div>`}
            ${cons || well || !apOn() ? "" : html`<div class="field foldable${F.pilTipo ? "" : " shut"}" data-lembra="nao" data-f="pilha" data-vazio="Nenhuma" id="f-battery-f"><span class="lbl" id="f-battery-l">${oti("battery")}Pilha</span>
              <div class="chips grid" role="radiogroup" aria-labelledby="f-battery-l">${["", ...BATTERIES, "outro"].map((v) => html`<label class="chip"><input type="radio" name="pilEsc" value="${v}">${icTxt(!v ? "close" : v === "outro" ? "edit" : v === "Recarregável" ? "plug" : "battery", !v ? "Sem pilha" : v === "outro" ? "Outro" : v)}</label>`)}</div>
              <div class="sub-box duration-other" data-pil-mais hidden><div class="row2"><div class="field" data-pil-tipo><label for="f-battery-t">Tipo</label><input id="f-battery-t" class="input" name="pilTipo" maxlength="20" autocomplete="off" placeholder="Ex.: CR123A"></div>
                <div class="field"><label for="f-battery-n">Quantas</label><input id="f-battery-n" class="input" name="pilN" inputmode="numeric" maxlength="2" autocomplete="off"></div></div></div></div>`}
            ${cons || !metersOf(F).length ? "" : html`<div class="field foldable${F.medidor ? "" : " shut"}" data-lembra="nao" data-f="medidor" id="f-med-f"><label class="lbl" for="f-med">${oti("bulb")}Medidor de luz</label>
              <select id="f-med" class="select" name="medidor"><option value="">${(item && item.ha || []).length ? "O do aparelho associado" : "Nenhum"}</option>${metersOf(F).map((m) => html`<option value="${m.id}" .selected=${live(m.id === F.medidor)}>${m.nome}</option>`)}</select></div>`}
            ${cons || !attOn() ? "" : html`<div class="field foldable attachment-form${(item && (item.anexos || []).length) ? "" : " shut"}" data-lembra="nao" data-f="anexos"><span class="lbl" id="f-attachment-l">${oti("clip")}Anexos</span>
              ${F.id ? html`<div data-anexos="${F.id}" ${renderInto(attachmentsBody(D.itemById.get(F.id) || item))}></div>` : html`<div data-slot="anx-novos" ${renderInto(newAttHtml())}></div>`}</div>`}
            ${cons || !F.id ? "" : html`<div class="field foldable${F.lentTo ? "" : " shut"}" data-lembra="nao" data-f="lent" data-vazio="Ninguém" id="f-lent-f"><span class="lbl" id="f-lent-l">Emprestado para</span>
              <input id="f-lent" class="input" name="lentTo" data-sug="f-lent-names" maxlength="60" autocomplete="off" aria-labelledby="f-lent-l" .value=${valorVivo(F.lentTo)} placeholder="Ex.: Beto"><datalist id="f-lent-names">${(S.lentNames || []).map((n) => html`<option value="${n}">`)}</datalist>
              <div class="field lent-day" data-emp-dia hidden><span class="lbl" id="f-lent-d">Desde</span>
                <div><div class="chips grid" role="radiogroup" aria-labelledby="f-lent-d">${[["hoje", "Hoje", "sun"], ["ontem", "Ontem", "history"], ["outra", "Outro", "calendar"]].map(([v, t, i]) => html`<label class="chip" ?data-emp-outra=${v === "outra"}><input type="radio" name="empDia" value="${v}">${ic(i, "sm")}<span ?data-emp-l=${v === "outra"}>${t}</span></label>`)}</div></div>
                <div data-emp-cal hidden></div></div></div>`}
            <div class="field foldable${F.flag ? "" : " shut"}" data-lembra="nao" data-f="flag"><span class="lbl" id="f-flag-l">Observação</span><textarea id="f-flag" class="input grow" rows="1" name="flag" maxlength="200" aria-labelledby="f-flag-l" placeholder="Algo para lembrar sobre este item" .value=${valorVivo(F.flag)}></textarea></div>
            <div class="formerr" data-slot="formerr" hidden></div>
          </div>
        </form>
        <div class="dlg-f">
          ${F.id ? html`<button type="button" class="btn danger only-ic" data-ed="delete" aria-label="Apagar" title="Apagar">${ic("trash")}</button>`
          : ""}${other ? html`<button type="button" class="btn other" data-ed="again">${ic("plus")}Adicionar e abrir outro</button>` : ""}
          <button type="button" class="btn primary" data-ed="save">${saveLbl}</button>
        </div></div>`,
    guard: storeBy(() => F.dirty, () => save(false)),
  });
  const dlg = entry.dlg;
  const form = $("[data-ed-form]", dlg);
  const slot = (n) => $(`[data-slot="${n}"]`, dlg);
  entry.onSubmit = () => save(false);

  const renderZones = () => { const dl = $("#f-zones", dlg); if (dl) draw(chunks(zonesOf(F.room).map((z) => html`<option value="${z}">`)), dl); };
  const renderUnit = () => {
    const n = qtyNum(F.qty), v = parseMoney(F.value);
    slot("unit").textContent = n && n > 1 && v > 0 ? `${money(v / n)} cada` : "";
  };
  const renderPhotos = () => {
    const hasRoomPhotos = (D.roomById.get(F.room)?.photos || []).some((p) => !F.photos.includes(p.file));
    draw(html`${F.photos.map((f, i) => html`<div class="ph"><img src="${src(f)}" alt="Foto ${i + 1}" width="96" height="96" loading="lazy" decoding="async">
          ${F.photoSrc[f] ? html`<span class="web" title="Foto ilustrativa de ${siteOf(F.photoSrc[f])}">Internet</span>` : ""}
          ${i === 0 ? html`<span class="cover">Capa</span>` : html`<button type="button" class="mkcover" data-ed="cover" data-i="${i}">${ic("image", "sm")}Usar como capa</button>`}
          <button type="button" class="x" data-ed="rmphoto" data-i="${i}" aria-label="Remover foto ${i + 1}">${ic("close")}</button></div>`)}${Array.from({ length: F.uploading }, () => html`<div class="ph loading"><span class="spin lg"></span></div>`)}${CAMERA ? html`<button type="button" class="add" data-ed="camera">${ic("camera")}Tirar foto</button>` : ""}<button type="button" class="add" data-ed="upload">${ic("image")}Escolher fotos</button>${hasRoomPhotos ? html`<button type="button" class="add" data-ed="roomphotos">${ic("images")}Fotos do cômodo</button>` : ""}${F.photos.length < 12 && (aiOn() || serpPhotosOn()) ? html`<button type="button" class="add" data-ed="web">${ic("search")}Buscar na internet</button>` : ""}${aiOn() && !F.id ? html`<button type="button" class="add" data-ed="paste" ?disabled=${!!F.aiBusy}>${ic("paste")}Colar mensagem</button>` : ""}`, slot("photos"));
    renderAi();
  };
  // O Digitalizar com IA e a Dica para a IA só no item novo (também o Duplicar); editando, a caixa nem existe. O Buscar na internet das fotos fica
  // (usa a IA: o título continua Fotos e IA)
  const renderAi = async () => {
    const box = slot("ai");
    if (!box || F.id) return;
    box.hidden = !F.aiBusy && !F.photos.length;  // sem foto, sem a caixa
    if (F.aiBusy) {
      draw(html`<div class="aih"><p><b>Lendo ${F.aiBusy}…</b> Pode levar até um minuto.</p><button type="button" class="btn" disabled><span class="spin"></span>Lendo</button></div>`, box);
      return;
    }
    if (!F.photos.length) { draw("", box); return; }
    draw(html`<div class="aih"><p>A IA lê a primeira foto e preenche os campos.</p>
          <button type="button" class="btn" data-ed="ai">${ic("scan")}Digitalizar com IA</button></div>
        <textarea class="input grow" rows="1" data-ed-hint placeholder="Dica para a IA, ex.: é uma cafeteira Oster" maxlength="300" aria-label="Dica para a IA" .value=${valorVivo(F.hint)}></textarea>`, box);
  };
  const showErr = (msg) => { const el = slot("formerr"); el.hidden = !msg; draw(msg || "", el); if (msg) el.scrollIntoView({ block: "nearest", behavior: "smooth" }); };
  const fieldErr = (name, msg) => {
    const p = $(`[data-err="${name}"]`, dlg), inp = form[name];
    if (!p) return;
    p.hidden = !msg; p.textContent = msg || "";
    // um erro num campo fechado abre o campo, para se ver
    const closed = msg && p.closest(".field.foldable.shut");
    if (closed) toggleField(closed.querySelector(":scope > .lbl"));
    if (inp && inp.setAttribute) {
      inp.setAttribute("aria-invalid", msg ? "true" : "false");
      // o leitor de tela lê a mensagem junto com o campo
      if (p.id) { if (msg) inp.setAttribute("aria-describedby", p.id); else inp.removeAttribute("aria-describedby"); }
    }
  };
  const setBusy = (on) => {
    F.busy = on;
    $$('[data-ed="save"], [data-ed="again"]', dlg).forEach((b) => { b.disabled = on; });
    const b = $('[data-ed="save"]', dlg);
    draw(on ? html`<span class="spin"></span>Salvando` : saveLbl, b);
  };

  renderZones(); renderPhotos(); renderUnit(); renderChoices(form);
  // Comprei no cartão: com um cartão, o Dia da compra (até hoje) e quanto ele aumenta a Garantia até
  const carF = $("#f-car-f", dlg);
  const carCal = carF ? calendarCal($("[data-car-cal]", carF), { ate: dayPlus(0), aoEscolher: (d) => { F.cardEm = d; F.dirty = true; renderCar("outra"); } }) : null;
  function renderCar(mark) {
    if (!carF) return;
    const c = cardsOf(item).find((x) => x.id === F.card), v = mark != null ? mark : !F.cardEm ? "" : F.cardEm === dayPlus(0) ? "hoje" : F.cardEm === dayPlus(-1) ? "ontem" : "outra";
    $("[data-car-dia]", carF).hidden = !c;
    carF.querySelector(`input[name="carDia"][value="${v}"]`).checked = true;
    $("[data-car-l]", carF).textContent = v === "outra" && F.cardEm ? warBr(F.cardEm) : "Outro dia";
    $("[data-car-dica]", carF).textContent = c ? `O cartão dobra a garantia do fabricante, até ${monthsTxt(c.meses)} a mais.${F.warranty ? "" : " Diga também a Garantia até."}` : "";
    carCal.valor = F.cardEm;
    carF.dataset.valFixo = c ? c.nome + (F.cardEm ? `, em ${noYear(warBr(F.cardEm))}` : "") : "";
    fieldValues(dlg);
  }
  if (carF) $("[data-car-outra]", carF).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !carCal.aberto) carCal.abrir(); });
  // A Garantia até em botões e, na Outra data, o mês no visual do app; a data fica no campo escondido, DD/MM/AAAA, como quando era escrita (o salvar
  // e o fill seguem iguais)
  const warF = $("#f-warranty-f", dlg);
  const warCal = warF ? calendarCal($("[data-gar-cal]", warF), { aoEscolher: (d) => { F.warranty = warBr(d); F.dirty = true; renderWarranty("outra"); fieldErr("warranty", ""); } }) : null;
  function renderWarranty(mark) {
    if (!warF) return;
    const current = (warF.querySelector('input[name="garEsc"]:checked') || {}).value;
    const fast = (n) => current === n && F.warranty === warBr(inMonths(+n));
    const v = mark != null ? mark : !F.warranty ? "" : fast("12") ? "12" : fast("24") ? "24" : "outra";
    warF.querySelector(`input[name="garEsc"][value="${v}"]`).checked = true;
    $("[data-gar-l]", warF).textContent = v === "outra" && F.warranty ? F.warranty : "Outra data";
    form.warranty.value = F.warranty;
    warCal.valor = warIso(F.warranty) || "";
    renderCar();
    fieldValues(dlg);
  }
  renderWarranty();
  if (warF) $("[data-gar-outra]", warF).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !warCal.aberto) warCal.abrir(); });
  // Comprei pela internet: o dia em que chegou (Hoje, Ontem ou, no Outro dia, o mês até hoje)
  const cheF = $("#f-che-f", dlg);
  const cheCal = cheF ? calendarCal($("[data-che-cal]", cheF), { ate: dayPlus(0), aoEscolher: (d) => { F.arrived = d; F.dirty = true; renderChe("outra"); } }) : null;
  function renderChe(mark) {
    if (!cheF) return;
    const v = mark || (!F.arrived ? "" : F.arrived === dayPlus(0) ? "hoje" : F.arrived === dayPlus(-1) ? "ontem" : "outra");
    cheF.querySelector(`input[name="cheEsc"][value="${v}"]`).checked = true;
    $("[data-che-l]", cheF).textContent = v === "outra" && F.arrived ? warBr(F.arrived) : "Outro dia";
    cheCal.valor = F.arrived;
    cheF.dataset.valFixo = F.arrived ? `Chegou em ${noYear(warBr(F.arrived))}` : "Não";
    fieldValues(dlg);
  }
  renderChe();
  if (cheF) $("[data-che-outra]", cheF).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !cheCal.aberto) cheCal.abrir(); });
  // Emprestado para: com um nome, o Desde embaixo (Hoje, Ontem ou, no Outro, o mês até hoje)
  const lentF = $("#f-lent-f", dlg);
  const lentCal = lentF ? calendarCal($("[data-emp-cal]", lentF), { ate: dayPlus(0), aoEscolher: (d) => { F.lentAt = d; F.dirty = true; renderEmp("outra"); } }) : null;
  function renderEmp(mark) {
    if (!lentF) return;
    const who = F.lentTo.trim(), at = F.lentAt || dayPlus(0), v = mark || (at === dayPlus(0) ? "hoje" : at === dayPlus(-1) ? "ontem" : "outra");
    $("[data-emp-dia]", lentF).hidden = !who;
    lentF.querySelector(`input[name="empDia"][value="${v}"]`).checked = true;
    $("[data-emp-l]", lentF).textContent = v === "outra" ? warBr(at) : "Outro";
    lentCal.valor = at;
    lentF.dataset.valFixo = who ? `${who} desde ${noYear(warBr(at))}` : "";
    fieldValues(dlg);
  }
  renderEmp();
  if (lentF) $("[data-emp-outra]", lentF).addEventListener("click", (e) => { if (e.target.matches("input") && !lentCal.aberto) lentCal.abrir(); });
  // a Pilha: os tipos em botões, o Outro escreve; embaixo, Quantas (a recarregável, não)
  const pillF = $("#f-battery-f", dlg);
  const pillOf = () => { const kind = F.pilTipo.trim(); return kind ? { tipo: kind, n: kind === "Recarregável" ? 1 : Math.min(Math.max(parseInt(F.pilN, 10) || 1, 1), 20) } : null; };
  function renderPill() {
    if (!pillF) return;
    const v = F.pilOutro || (F.pilTipo && !BATTERIES.includes(F.pilTipo)) ? "outro" : F.pilTipo;
    pillF.querySelector(`input[name="pilEsc"][value="${v}"]`).checked = true;
    $("[data-pil-mais]", pillF).hidden = !v || v === "Recarregável";
    $("[data-pil-tipo]", pillF).hidden = v !== "outro";
    if (form.pilTipo.value !== F.pilTipo) form.pilTipo.value = F.pilTipo;
    if (form.pilN.value !== F.pilN) form.pilN.value = F.pilN;
    pillF.dataset.valFixo = pillTxt(pillOf());
    fieldValues(dlg);
  }
  renderPill();
  // a Validade, do mesmo jeito; o Lote só aparece quando há um (o que o código de barras trouxe)
  const valF = $("#f-val-f", dlg);
  const valCal = valF ? calendarCal($("[data-val-cal]", valF), { aoEscolher: (d) => { F.validade = warBr(d); F.dirty = true; renderVal("outra"); } }) : null;
  function renderVal(mark) {
    if (!valF) return;
    const current = (valF.querySelector('input[name="valEsc"]:checked') || {}).value;
    const v = mark != null ? mark : !F.validade ? "" : current && current !== "outra" && F.validade === warBr(inMonths(+current)) ? current : "outra";
    valF.querySelector(`input[name="valEsc"][value="${v}"]`).checked = true;
    $("[data-val-l]", valF).textContent = v === "outra" && F.validade ? F.validade : "Outra data";
    form.validade.value = F.validade; form.lote.value = F.lote;
    valCal.valor = warIso(F.validade) || "";
    $("#f-batch-f", dlg).hidden = !F.lote;
    fieldValues(dlg);
  }
  renderVal();
  if (valF) $("[data-val-outra]", valF).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !valCal.aberto) valCal.abrir(); });
  const viewValidity = () => { if (valF.classList.contains("shut")) toggleField($(".lbl", valF)); valF.scrollIntoView({ block: "center" }); };
  if (!COARSE && !focus && !readData) cursorNo(form.name);

  form.addEventListener("input", (e) => {
    const t = e.target;
    if (t.matches("[data-ed-hint]")) { F.hint = t.value; return; }
    if (!t.name) return;
    if (t.name === "dur") { // Um atalho, ou a Outra (o número e a unidade logo abaixo)
      F.durOutra = t.value === "outra";
      if (F.durOutra) { [F.durN, F.durU] = durParts(F.dur); durCount(); } else { F.dur = t.value; F.durN = F.durU = undefined; }
      F.dirty = true;
      draw(durOther(), slot("dur-outra"));
      fieldIcons(dlg);
      if (F.durOutra) form.durN.focus();
      return;
    }
    if (t.name === "garEsc") { // Sem garantia, Em 1 ano, Em 2 anos (a partir de hoje) ou a Outra data (o mês abre)
      if (t.value === "outra") { warCal.abrir(); return; }
      F.warranty = t.value ? warBr(inMonths(+t.value)) : "";
      F.dirty = true; warCal.fechar(); renderWarranty(t.value); fieldErr("warranty", "");
      return;
    }
    if (t.name === "cheEsc") { // O Outro dia só abre o mês; o dia marcado nele é o que fica
      if (t.value === "outra") { cheCal.abrir(); return; }
      F.arrived = t.value ? dayPlus(t.value === "hoje" ? 0 : -1) : ""; F.dirty = true; cheCal.fechar(); renderChe(t.value);
      return;
    }
    if (t.name === "carDia") { // O Outro dia só abre o mês
      if (t.value === "outra") { carCal.abrir(); return; }
      F.cardEm = t.value ? dayPlus(t.value === "hoje" ? 0 : -1) : ""; F.dirty = true; carCal.fechar(); renderCar(t.value);
      return;
    }
    if (t.name === "empDia") { // O Outro só abre o mês; o dia marcado nele é o que fica
      if (t.value === "outra") return;
      F.lentAt = dayPlus(t.value === "hoje" ? 0 : -1); F.dirty = true; lentCal.fechar(); renderEmp(t.value);
      return;
    }
    if (t.name === "valEsc") { // Sem validade, um atalho ou a Outra data (o mês abre)
      if (t.value === "outra") { valCal.abrir(); return; }
      F.validade = t.value ? warBr(inMonths(+t.value)) : "";
      F.dirty = true; valCal.fechar(); renderVal(t.value);
      return;
    }
    if (t.name === "pilEsc") {
      F.pilOutro = t.value === "outro"; F.pilTipo = F.pilOutro ? "" : t.value; F.dirty = true; renderPill();
      if (F.pilOutro && !COARSE) form.pilTipo.focus();
      return;
    }
    if (t.name === "pilN") t.value = t.value.replace(/\D/g, "");
    if (t.name === "pilTipo") F.pilOutro = true;
    if (t.name === "fipe") fieldErr("fipe", "");
    F[t.name] = t.value;
    F.dirty = true;
    if (t.name === "pilN" || t.name === "pilTipo") renderPill();
    if (t.name === "lentTo") renderEmp();
    if (t.name === "card") renderCar();
    if (t.name === "durN" || t.name === "durU") { durCount(); fieldErr("dur", ""); }
    if (t.name === "qty" || t.name === "value") renderUnit();
    if (t.name === "name" && t.value.trim()) fieldErr("name", "");
    if (t.name === "value") fieldErr("value", "");
  });
  // Nenhum e Todos em cima, depois um botão por cômodo, em duas colunas
  bindChoices(form);
  form.addEventListener("click", (e) => {
    const b = e.target.closest("[data-usado]");
    if (!b) return;
    const v = b.dataset.usado, allItems = D.rooms.map((r) => r.id);
    if (v === "") F.usedIn = [];
    else if (v === "*") F.usedIn = allItems.every((id) => F.usedIn.includes(id)) ? [] : allItems;
    else F.usedIn = allItems.filter((id) => (id === v) !== F.usedIn.includes(id));
    F.dirty = true;
    draw(usedButtons(), $("#f-used", form));
  });
  form.addEventListener("change", (e) => {
    if (e.target.name === "room") {
      F.room = e.target.value;
      if (form.zone && !item) { F.zone = LS.get("lastZone:" + F.room, "") || ""; form.zone.value = F.zone; } // a zona lembrada é a deste cômodo
      renderZones(); renderPhotos();
    }
    if (e.target.name === "value" && !Number.isNaN(parseMoney(F.value))) { F.value = moneyInput(parseMoney(F.value)); e.target.value = F.value; }
  });
  form.addEventListener("submit", (e) => { e.preventDefault(); save(false); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.keyCode !== 229 && e.target.matches("[data-ed-hint]")) { e.preventDefault(); runAi(); } });

  const addFiles = async (files) => {
    const all = [...(files || [])], imgs = imageFiles(all);
    if (imgs.length < all.length) toast(all.length - imgs.length === 1 && all.length === 1 ? "Escolha uma foto em JPG ou PNG." : `${plural(all.length - imgs.length, "arquivo não é imagem e ficou", "arquivos não são imagens e ficaram")} de fora.`, { error: true });
    const room = 12 - F.photos.length - F.uploading;
    if (imgs.length > room) toast(room > 0 ? `Até 12 fotos por item: ${plural(imgs.length - room, "ficou de fora", "ficaram de fora")}.` : "O item já tem 12 fotos, o máximo.", { error: true });
    files = imgs.slice(0, Math.max(0, room));
    if (!files.length) return;
    F.uploading += files.length; F.dirty = true; renderPhotos();
    for (const file of files) {
      try { const name = await uploadPhoto(file); F.photos.push(name); }
      catch (e) { fail(e); }
      finally { F.uploading -= 1; if (document.contains(dlg)) renderPhotos(); }
    }
  };
  wireDrop(entry, form, addFiles);

  // A IA lê a mensagem colada; sem ela, a primeira foto
  async function runAi(message = "") {
    if (F.aiBusy || F.id || (!message && !F.photos.length)) return;
    F.message = message;
    if (!message && !(await needAi())) return; // a mensagem vai pela IA de conversar, que pode não ler fotos
    F.aiBusy = message ? "a mensagem" : "a foto"; renderPhotos();
    try {
      const where = { mode: "single", room: F.room, ...(cons ? { consumivel: true } : {}) };
      const res = message ? await API.post("api/ai/text", { text: message, ...where }) : await API.post("api/ai/identify", { file: F.photos[0], hint: F.hint, ...where });
      const r = (res.items || [])[0];
      if (!r) throw new Error("A IA não reconheceu um item nesta foto. Tente outra foto ou escreva uma dica.");
      const before = Object.fromEntries(["name", "details", "cat", "qty", "value", "room", "zone", "source", "dur", "arrived", "warranty"].map((k) => [k, F[k]]));
      F.message = "";
      put(readFields(r));
      toast(res.example ? `Exemplo simulado da prévia: no Home Assistant, a IA lê ${F.aiBusy} de verdade.` : "Campos preenchidos pela IA. Confira antes de salvar.", { action: "Desfazer", onAction: () => put(before) });
    } catch (e) { fail(e); }
    finally { F.aiBusy = ""; if (document.contains(dlg)) renderPhotos(); }
  }
  // O que a IA leu, sem mexer no que a pessoa já escreveu; o cômodo só muda quando a mensagem diz outro
  function readFields(r) {
    const noValue = !String(F.value || "").trim() || parseMoney(F.value) === 0, moved = !well && !cons && D.roomById.has(r.room) && r.room !== F.room;
    const zone = moved ? r.zone || LS.get("lastZone:" + r.room, "") || "" : F.zone || r.zone || "";
    return { name: r.name || F.name, details: F.details.trim() ? F.details : r.details || "", cat: F.cat && F.cat !== "outros" && F.cat !== "c-outros" ? F.cat : r.cat || F.cat,
      dur: cons ? F.dur || (durNum(r.dur) ? String(durNum(r.dur)) : "") : F.dur, qty: qtyClean(F.qty) !== "1" ? F.qty : r.qty || F.qty, value: noValue && r.value ? moneyInput(r.value) : F.value,
      room: moved ? r.room : F.room, zone: zonesOn() ? zone : F.zone, arrived: F.arrived || r.arrived || "", warranty: F.warranty || warBr(r.warranty), source: "ia", dirty: true };
  }
  function put(fields) {
    Object.assign(F, fields);
    if (!document.contains(dlg)) return;
    fill(); renderPhotos();
  }
  function fill() {
    form.name.value = F.name; form.details.value = F.details;
    if (form.room) { form.room.value = F.room; renderZones(); }
    if (form.cat) form.cat.value = (cons ? CCAT : CAT)[F.cat] ? F.cat : "";
    renderChoices(form);
    if (well) draw(kindBtns(), slot("tipo"));
    if (cons) { F.durOutra = undefined; F.durN = F.durU = undefined; draw(durChips(), slot("durs")); draw(durOther(), slot("dur-outra")); fieldIcons(dlg); }
    form.qty.value = F.qty; form.value.value = F.value; form.flag.value = F.flag; if (form.warranty) { form.warranty.value = F.warranty; renderWarranty(); } renderChe();
    renderVal();
    if (form.zone) form.zone.value = F.zone;
    // E estes, que ficavam com o de antes no Carregar a versão atual e no Adicionar e abrir outro
    for (const k of ["brand", "model", "fipe", "lentTo", "medidor", "card"]) if (form[k]) form[k].value = F[k];
    const used = $("#f-used", form); if (used) draw(usedButtons(), used);
    F.pilOutro = false; renderPill(); renderCar();
    renderEmp(); fieldValues(dlg);
    renderUnit(); fieldErr("name", ""); fieldErr("value", "");
  }
  function searching(on) {
    const bt = $('[data-ed="codigo"]', dlg);
    if (!bt || bt.disabled === on) return;
    if (on) markBusy(bt, html`<span class="spin"></span>Procurando o produto`); else clearBusy(bt);
  }
  /* o código de barras lido: a validade e o lote da embalagem e, no novo, o nome, a categoria e a foto do produto. O «EAN …» fica nos
     detalhes, como na Nota fiscal: é por ele que o app acha o consumível na próxima leitura. O de um consumível que a casa já tem abre o
     Editar dele. */
  async function useCode(c) {
    const owner = !other && eansOf(F.details).includes(stripZeros(c.ean)) ? null : consFromEan(c.ean); // o código é também deste (o duplicado)
    if (owner && owner.id !== F.id) {
      const open = !other ? false : !F.dirty || await confirmBox({ title: `Você já tem ${owner.name}`, body: "O que você preencheu aqui não vai junto.", ok: "Abrir" });
      if (open && document.contains(dlg)) finalizeSwap(entry, () => openEditor({ item: owner, lido: c }));
      else if (!other) toast(`Este código é de ${owner.name}.`);
      return;
    }
    const byThe = (...o) => { const l = [...o, c.validade && "validade", c.lote && "lote"].filter(Boolean), t = l.length > 1 ? `${l.slice(0, -1).join(", ")} e ${l.at(-1)}` : l[0] || "produto"; return `${t[0].toUpperCase()}${t.slice(1)} pelo código. Confira antes de salvar.`; };
    // a validade e o lote são da mesma embalagem: trocou um, o outro da antiga sai
    const val = c.validade ? warBr(c.validade) : "";
    if (val && !c.lote && F.validade !== val) F.lote = "";
    if (c.lote && !val && F.lote && F.lote !== c.lote) F.validade = "";
    if (val) F.validade = val;
    if (c.lote) F.lote = c.lote;
    if (!eansOf(F.details).includes(stripZeros(c.ean))) F.details = [F.details.trim(), `EAN ${c.ean}`].filter(Boolean).join(" · ");
    F.dirty = true;
    fill();
    if (!other) {
      viewValidity();
      toast(c.validade ? byThe() : "Este código não traz a validade. Escolha a data.");
      return;
    }
    const occasion = F.procura = {}; // a resposta vale só para o consumível em que o código foi lido
    searching(true);
    const p = await API.get(`api/ean/${encodeURIComponent(c.ean)}`).catch(() => ({}));
    if (!document.contains(dlg) || F.procura !== occasion) return;
    if (p.nome && !F.name.trim()) F.name = p.nome;
    if (CCAT[p.categoria] && !CCAT[F.cat]) F.cat = p.categoria;
    if (p.foto && !F.photos.length) {
      F.uploading += 1; renderPhotos(); // o Adicionar espera a foto, como a que a pessoa envia
      try { const r = await fetch(`api/nfce/foto?ean=${encodeURIComponent(c.ean)}`, { credentials: "same-origin" }); if (r.ok) F.photos.push(await uploadPhoto(await r.blob())); } catch { /* sem a foto */ }
      F.uploading -= 1;
      if (!document.contains(dlg)) return;
    }
    searching(false);
    fill(); renderPhotos();
    toast(F.name.trim() ? byThe(p.nome && "produto") : "Não achei o nome deste produto. Escreva o nome.");
    if (!F.name.trim() && !COARSE) form.name.focus();
  }

  async function save(again) {
    if (F.busy) return;
    if (F.uploading) { toast("Espere as fotos terminarem de enviar."); return; }
    showErr("");
    const name = F.name.trim();
    const value = parseMoney(F.value);
    let bad = false;
    if (!name) { fieldErr("name", "Dê um nome ao item."); bad = true; }
    if (Number.isNaN(value)) { fieldErr("value", "Use só números, como 1200 ou 1.200,50."); bad = true; }
    if (cons && F.durOutra && !durNum(F.dur)) { // A Outra pede o número (até 10 anos)
      $("#f-dur", dlg).classList.remove("shut");
      fieldErr("dur", "Diga quanto dura, até 10 anos."); bad = true;
    }
    const war = cons || !warOn() ? "" : warIso(F.warranty);
    if (war === null) { fieldErr("warranty", "Uma data, como 31/12/2027."); form.warranty.focus(); return; }
    if (bad) { refuse(name ? form.value : form.name); return; }
    // sem zonas, a zona escondida só fica se o item continuar no mesmo cômodo
    const zone = cons ? "" : zonesOn() ? F.zone.trim() : item && F.room === item.room ? item.zone || "" : "";
    const body = { name, details: F.details.trim(), room: F.room, zone, cat: F.cat || "outros", qty: F.qty.trim() || "1", value, photos: F.photos, photoSrc: F.photoSrc, flag: F.flag.trim(), source: F.source };
    if (!cons && warOn()) { body.warranty = war; body.arrived = F.arrived; } // Desligada, a data gravada fica como está
    if (!cons && searchOn()) { body.brand = F.brand.trim(); body.model = F.model.trim(); } // Desligada, as gravadas ficam
    if (form.medidor) body.medidor = F.medidor;
    if (carF && (F.id || F.card)) body.card = F.card ? { id: F.card, em: F.cardEm } : "";
    if (pillF) body.pilha = pillOf(); // Com a opção desligada, a gravada fica
    if (!F.id && !cons && F.pecas.length) body.pecas = F.pecas;
    if (!cons && F.id) { body.lentTo = F.lentTo.trim(); body.lentAt = body.lentTo ? F.lentAt || dayPlus(0) : ""; }
    if (well) {
      const fp = F.cat === "veiculos" ? String(F.fipe || "").trim() : "";
      if (fp && !/\d{6}\s*-?\s*\d(?!\d).*(19[5-9]\d|20\d\d)/.test(fp)) { $("#f-fipe-f", dlg).classList.remove("shut"); fieldErr("fipe", "O código e o ano, como 001234-5 2020."); form.fipe.focus(); return; }
      body.fipe = fp;
    }
    if (cons) { delete body.qty; delete body.value; body.cat = CCAT[F.cat] ? F.cat : "c-outros"; body.dur = durNum(F.dur); if (consRoomOn()) body.usedIn = F.usedIn || []; body.validade = warIso(F.validade) || ""; body.lote = F.lote.trim(); } // Sem quantidade e sem valor
    setBusy(true);
    try {
      body.room = F.room = await realRoom(F.room); // o primeiro bem (ou consumível) cria a área
      const res = F.id
        ? await API.put(`api/items/${encodeURIComponent(F.id)}`, { ...body, _base: F.base })
        : await API.post("api/items", body);
      setRev(res.rev); upsertItem(res.item); derive();
      if (res.item.lentTo) S.lentNames = [res.item.lentTo, ...S.lentNames.filter((n) => norm(n) !== norm(res.item.lentTo))].slice(0, 8);
      LS.set("lastRoom", res.item.room); if (zonesOn()) LS.set("lastZone:" + res.item.room, res.item.zone || "");
      refreshAll();
      if (!F.id && F.anxNovos.length) { // Os anexos do item novo vão depois de ele existir
        attachmentSend(res.item.id, F.anxNovos.splice(0));
        const s = slot("anx-novos"); if (s) draw(newAttHtml(), s);
      }
      if (again) {
        Object.assign(F, { name: "", details: "", qty: "1", value: "", flag: "", warranty: "", arrived: "", validade: "", lote: "", fipe: "", brand: "", model: "", pilTipo: "", pilN: "1", pecas: [], medidor: "", card: "", cardEm: "", photos: [], photoSrc: {}, source: "manual", hint: "", message: "", procura: null, dirty: false });
        searching(false); fill(); renderPhotos();
        const body = dialogScroll(dlg); if (body) body.scrollTop = 0;
        form.name.focus();
        dialogAdded(res.item.name, res.item.id);
        toast("Adicionado. Pode adicionar o próximo.");
      } else {
        F.dirty = false;
        requestClose(entry, { force: true });
        if (F.id) toast("Alterações salvas");
        else toast(isAssets(res.item.room) ? "Bem adicionado" : isCons(res.item.room) ? "Consumível adicionado" : "Item adicionado", { action: "Ver", onAction: () => nav(`#/i/${encodeURIComponent(res.item.id)}`) });
      }
    } catch (e) {
      if (e.status === 409 && e.data && e.data.item) {
        const cur = e.data.item;
        showErr(html`${e.message}<div class="err-actions">
            <button type="button" class="btn sm" data-ed="theirs">${ic("refresh", "sm")}Carregar a versão atual</button>
            <button type="button" class="btn sm" data-ed="mine">${ic("check", "sm")}Salvar a minha mesmo assim</button></div>`);
        entry.conflict = cur;
      } else showErr(e.message);
    } finally { if (document.contains(dlg)) setBusy(false); }
  }

  dlg.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-ed]");
    if (!b) return;
    const act = b.dataset.ed;
    if (act === "cancel") requestClose(entry);
    else if (act === "delete") { // Apagar também na janela de editar
      const it = D.itemById.get(F.id);
      if (!it) return;
      await deleteItem(it);
      if (!D.itemById.get(F.id)) requestClose(entry, { force: true });
    }
    else if (act === "tipo") { F.cat = b.dataset.v || otherCat; F.dirty = true; draw(kindBtns(), slot("tipo")); const ff = $("#f-fipe-f", dlg); if (ff) ff.hidden = F.cat !== "veiculos"; }
    else if (act === "save") save(false);
    else if (act === "again") save(true);
    else if (act === "manual") {
      const br = F.brand.trim(), md = F.model.trim();
      fieldErr("brand", "");
      if (!br || !md) {
        fieldErr("brand", "Escreva a marca e o modelo para buscar o manual e os recalls.");
        refuse(!br ? form.brand : form.model);
        return;
      }
      let cur = D.itemById.get(F.id);
      if (!cur) return;
      if (br !== (cur.brand || "") || md !== (cur.model || "")) {
        travar(b);
        try {
          const res = await API.put(`api/items/${encodeURIComponent(F.id)}`, { brand: br, model: md, _base: F.base });
          setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
          F.base = res.item.updatedAt;
          cur = res.item;
        } catch (err) {
          fieldErr("brand", err.message || "Não consegui salvar a marca e o modelo.");
          return;
        } finally {
          if (document.contains(b)) b.disabled = false;
        }
      }
      openManual(cur);
    }
    else if (act === "codigo") { const c = await readCode(); if (c && document.contains(dlg)) useCode(c); }
    else if (act === "upload") pickFiles(addFiles);
    else if (act === "camera") camera(addFiles, { max: 12 - F.photos.length, title: "Fotos do item" });
    else if (act === "anx-add" || act === "anx-cam") { // Os anexos de um item novo, guardados aqui até salvar
      const grab = (fs) => {
        for (const f of fs) {
          if (F.anxNovos.length >= ATT_MAX) { toast(`Até ${ATT_MAX} anexos por item.`); break; }
          if (f.size > ATT_MB * 1048576) { toast(`${f.name || "O arquivo"} passa de ${ATT_MB} MB.`, { error: true }); continue; }
          F.anxNovos.push(f);
        }
        F.dirty = true; const s = slot("anx-novos"); if (s) draw(newAttHtml(), s);
      };
      if (act === "anx-cam") camera(grab, { max: 1, title: "Foto do documento" });
      else {
        const inp = document.createElement("input");
        inp.type = "file"; inp.accept = "application/pdf,image/jpeg,image/png,image/webp"; inp.multiple = MULTI_PICK; inp.hidden = true;
        inp.addEventListener("change", () => { const fs = [...(inp.files || [])]; inp.remove(); if (fs.length) grab(fs); });
        inp.addEventListener("cancel", () => inp.remove());
        document.body.appendChild(inp); inp.click();
      }
    }
    else if (act === "anx-tirar") { F.anxNovos.splice(+b.dataset.i, 1); const s = slot("anx-novos"); if (s) draw(newAttHtml(), s); }
    else if (act === "roomphotos") { const chosen = await roomPhotoPicker(F.room, F.photos); if (chosen.length) { F.photos.push(...chosen.slice(0, 12 - F.photos.length)); F.dirty = true; renderPhotos(); } }
    else if (act === "web") {
      const q = F.name.trim();
      if (!q) { fieldErr("name", "Escreva o nome do item para buscar a foto."); form.name.focus(); return; }
      // num item novo, o nome também vem da IA (com marca e modelo); o resto, só o que está vazio
      const cur = () => ({ name: F.name, details: F.details, cat: F.cat, value: parseMoney(F.value) || 0 });
      const got = await webPhotoSearch({ name: q, details: F.details.trim(), qty: F.qty.trim() || "1", fills: (p) => webFills(cur(), p, !F.id, cons), cons });
      if (!got || !document.contains(dlg)) return;
      if (got.file && F.photos.length < 12) { F.photos.push(got.file); F.photoSrc = { ...F.photoSrc, [got.file]: got.src }; F.dirty = true; renderPhotos(); }
      const add = webFills(cur(), got.product, !F.id, cons);
      if (Object.keys(add).length) {
        const prev = { name: F.name, details: F.details, cat: F.cat, value: F.value, source: F.source };
        Object.assign(F, add, add.value ? { value: moneyInput(add.value), source: "ia" } : {}, { dirty: true });
        fill();
        toast(got.file ? "Foto e dados do produto preenchidos. Confira antes de salvar." : "Dados do produto preenchidos. Confira antes de salvar.",
          { action: "Desfazer", onAction: () => { Object.assign(F, prev); if (document.contains(dlg)) fill(); } });
      }
    }
    else if (act === "rmphoto") { F.photos.splice(+b.dataset.i, 1); F.dirty = true; renderPhotos(); }
    else if (act === "cover") { const [p] = F.photos.splice(+b.dataset.i, 1); F.photos.unshift(p); F.dirty = true; renderPhotos(); }
    else if (act === "ai") runAi();
    else if (act === "paste") pasteMessage(runAi, F.message);
    else if (act === "theirs" && entry.conflict) {
      const c = entry.conflict;
      Object.assign(F, { base: c.updatedAt, name: c.name, details: c.details || "", room: c.room, zone: c.zone || "", cat: c.cat, qty: qtyClean(c.qty), value: moneyInput(c.value), flag: c.flag || "", warranty: warBr(c.warranty), arrived: c.arrived || "", photos: [...(c.photos || [])], dirty: false,
        photoSrc: { ...(c.photoSrc || {}) }, dur: durNum(c.dur) ? String(durNum(c.dur)) : "", usedIn: usedIds(c), brand: c.brand || "", model: c.model || "", lentTo: c.lentTo || "", lentAt: c.lentAt || "", validade: warBr(c.validade), lote: c.lote || "", medidor: c.medidor || "", card: (c.card || {}).id || "", cardEm: (c.card || {}).em || "", pilTipo: (c.pilha || {}).tipo || "", pilN: String((c.pilha || {}).n || 1), // Tudo o que o Editar grava
        fipe: c.fipe ? `${c.fipe} ${c.fipeYear || ""}`.trim() : "" });
      fill(); renderPhotos(); showErr("");
    } else if (act === "mine" && entry.conflict) { F.base = entry.conflict.updatedAt; showErr(""); save(false); }
  });
  if (readData) useCode(readData); else if (focus === "validade" && valF) requestAnimationFrame(viewValidity);
  else if (focus === "marca" && form.brand) requestAnimationFrame(() => { const c = F.brand ? form.model : form.brand; c.scrollIntoView({ block: "center" }); c.focus({ preventScroll: true }); });
}

// ------------------------------------------------------------------ ler o código de barras de um produto
const stripZeros = (e) => String(e || "").replace(/^0+/, "");
const eansOf = (t) => [...String(t || "").matchAll(/\bEAN (\d{8,14})\b/g)].map((m) => stripZeros(m[1]));
// o consumível em uso com este código nos detalhes ou, depois, no de um que o Juntar pôs nele; ou null
function consFromEan(ean) {
  const e = stripZeros(ean), uses = S.items.filter((x) => isCons(x.room) && !x.archived);
  return uses.find((x) => eansOf(x.details).includes(e)) || uses.find((x) => (x.joined || []).some((j) => (j.ean || []).some((y) => stripZeros(y) === e))) || null;
}
// o código lido fora do Editar (na Nota fiscal): o consumível que a casa tem ou um novo
export function openByCode(c) {
  const owner = consFromEan(c.ean);
  openEditor(owner ? { item: owner, lido: c } : { room: consId(), lido: c });
}

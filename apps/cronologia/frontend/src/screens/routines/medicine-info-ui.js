// Seção retraível Informações médicas na ficha do remédio e no cadastro/edição, usando a IA configurada.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { hm, dateShort, rruleLabel, failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { howMuch } from "../now/other-number.js";

export const PERSON_PROFILE = [
  ["mulher", "Mulher", "user-round"],
  ["homem", "Homem", "user-round"],
  ["crianca", "Criança", "baby"],
];
export const PET_PROFILE = [
  ["cachorro", "Cachorro", "dog"],
  ["gato", "Gato", "paw-print"],
  ["outro", "Outro pet", "paw-print"],
];
const PET_PROFILES = ["cachorro", "gato", "outro"];
export const PROFILE_LABEL = Object.fromEntries([...PERSON_PROFILE, ...PET_PROFILE].map(([k, l]) => [k, l]));
export const profileOpts = (pet) => (pet ? PET_PROFILE : PERSON_PROFILE);
export const medInfoKey = (name, who = "") => `${foldText(name).slice(0, 120)}|${foldText(who).slice(0, 40)}`;

// A dose escrita no nome («Dipirona 500 mg»). Só número com medida: «B12», «Ômega 3» e «70/30» dizem qual é o remédio
const DOSE_IN_NAME = /(^|\s)\d+(?:[.,]\d+)*\s*(?:mg|mcg|[µμ]g|g|ml|ui)(?=\s|$)/g;
const withoutDose = (name) => foldText(name).replace(DOSE_IN_NAME, " ").replace(/\s+/g, " ").trim();

/** O mesmo remédio, mudando só a dose, os acentos ou as maiúsculas do nome. Na dúvida, não é. */
export function sameMedicine(a, b) {
  const name = withoutDose(a || "");
  return !!name && name === withoutDose(b || "");
}

const samePerson = (a, b) => foldText(a || "") === foldText(b || "");

/**
 * As Informações médicas da janela, só enquanto o nome é o do remédio delas (medInfoFor) e quem toma é a pessoa delas (medInfoWho): as de um nunca
 * aparecem nem se salvam no outro.
 */
export const medInfoOfForm = (f) => (f.medInfo && sameMedicine(f.title, f.medInfoFor) && samePerson(f.who, f.medInfoWho) ? f.medInfo : null);

const FREQ_TEXT = { diario: "Todo dia", alternado: "Dia sim, dia não", semana: "Dias da semana", intervalo: "A cada alguns dias", uma: "Só uma vez" };

export const MedInfoMixin = (Base) =>
  class extends Base {
    _medInfoOf(name, who = "") {
      return this._ownMedInfo(name, who) || this._unownedMedInfo(name, who);
    }

    /** As guardadas para quem toma (sem quem toma, as sem dono). */
    _ownMedInfo(name, who = "") {
      return (this._medInfo || {})[medInfoKey(name, who || "")] || null;
    }

    /** As guardadas sem dizer de quem são: só para uma pessoa que não tem as dela. Para um pet, nunca: podem ser de gente. */
    _unownedMedInfo(name, who = "") {
      if (!who || this._ownMedInfo(name, who)) return null;
      const { pet, perfil: profile } = this._personMeta(who);
      return pet || PET_PROFILES.includes(profile) ? null : this._ownMedInfo(name);
    }

    /** As que a janela mostra: as dela ou, sem elas, as já guardadas deste remédio para quem está marcado (e só para ele: sem as de todos). */
    _medInfoShown(f) {
      return medInfoOfForm(f) || this._ownMedInfo(f.title, f.who);
    }

    /** As sem dono no Editar e no Duplicar: só com o remédio e a pessoa com que a janela abriu. Nunca entram no medInfo, que é o que o Salvar guarda. */
    _unownedOfForm(f) {
      return sameMedicine(f.title, f.medInfoFor) && samePerson(f.who, f.medInfoWho) ? this._unownedMedInfo(f.medInfoFor, f.who) : null;
    }

    /** Metadados de quem toma (pet e perfil salvo em Família). */
    _personMeta(who = "") {
      if (!who) return { pet: false, perfil: "" };
      const p = (this._ix().people || []).find((x) => foldText(x.name) === foldText(who));
      const manual = this._app("people", null) || {};
      const mk = Object.keys(manual).find((n) => foldText(n) === foldText(who));
      const m = mk ? manual[mk] : null;
      const pet = !!(p ? p.pet : m && m.pet);
      const profile = (p && p.perfil) || (m && m.perfil) || "";
      return { pet, perfil: profile };
    }

    /** Todos os horários diários cadastrados para o mesmo remédio e pessoa. */
    _medSchedulesOf(e) {
      const k = e.kind || {};
      const cat = (this._ix().catalog || []).filter(
        (c) => c.kind === "remedio" && foldText(c.summary) === foldText(e.summary) && foldText(c.who || "") === foldText(k.who || ""),
      );
      const hs = cat.map((c) => c.time).filter((t) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t || ""));
      if (!e.allDay && e.start) hs.push(hm(e.start));
      return [...new Set(hs)].sort();
    }

    async _savePersonProfile(who, profile) {
      if (!who) return;
      const manual = this._app("people", null) || {};
      const mk = Object.keys(manual).find((n) => foldText(n) === foldText(who)) || who;
      const prev = manual[mk] || {};
      if ((prev.perfil || "") === (profile || "")) return;
      const next = { ...prev };
      if (profile) next.perfil = profile;
      else delete next.perfil;
      await this._saveAppPrefs({ people: { ...manual, [mk]: next } });
    }

    async _fetchMedInfoForEvent(e) {
      const k = e.kind || {};
      const who = k.who || "";
      const meta = this._personMeta(who);
      const profile = (this._form && this._form.medPerfil) || meta.perfil || "";
      const pet = profile ? PET_PROFILES.includes(profile) : meta.pet;
      this._medBusy = true;
      this._medErr = "";
      this.requestUpdate();
      try {
        const res = await this.api.medInfoFetch({
          nome: e.summary,
          quem: who,
          dose: k.dose || "",
          horarios: this._medSchedulesOf(e),
          frequencia: e.rrule ? rruleLabel(e.rrule, e.allDay) : "",
          perfil: profile,
          pet,
          observacoes: k.notes || "",
          salvar: true,
        });
        this._medInfo = { ...(this._medInfo || {}), [res.key]: res.info };
        if (who && profile && profile !== meta.perfil) this._savePersonProfile(who, profile).catch(() => {});
        this._haptic("success");
      } catch (err) {
        this._medErr = err.message || "Não consegui buscar as informações.";
        this._showToast(this._medErr);
      } finally {
        this._medBusy = false;
        this.requestUpdate();
      }
    }

    async _deleteMedInfo(name, who = "") {
      const key = medInfoKey(name, who);
      this._medBusy = true;
      this.requestUpdate();
      try {
        await this.api.medInfoDelete({ key, nome: name, quem: who });
        const next = { ...(this._medInfo || {}) };
        delete next[key];
        this._medInfo = next;
        this._haptic("light");
        this._showToast("Informações médicas apagadas");
      } catch (err) {
        this._showToast(failedMsg("Não consegui apagar", err));
      } finally {
        this._medBusy = false;
        this.requestUpdate();
      }
    }

    async _fetchMedInfoForForm() {
      const f = this._form;
      if (!f) return;
      const name = (f.title || "").trim();
      if (!name) {
        this._showToast("Escreva o nome do remédio primeiro");
        return this._refuse("title");
      }
      const meta = this._personMeta(f.who);
      const profile = f.perfil || meta.perfil || "";
      const pet = profile ? PET_PROFILES.includes(profile) : meta.pet;
      const freq = f.freq === "intervalo" ? `A cada ${howMuch({ n: f.interval || 2, unit: f.intervalU || "dias" })}` : FREQ_TEXT[f.freq] || "";
      // A IA demora: a resposta só entra na janela que perguntou, e com o remédio e a pessoa da pergunta
      const request = (this._medPede = (this._medPede || 0) + 1);
      const asked = medInfoKey(name, f.who || "");
      const mine = () => this._sheet === "form" && !!this._form && this._form.medPede === request;
      this._setForm({ medBusy: true, medErr: "", medPede: request });
      try {
        const res = await this.api.medInfoFetch({
          nome: name,
          quem: f.who || "",
          dose: (f.dose || "").trim(),
          horarios: Array.isArray(f.times) ? f.times : [],
          frequencia: freq,
          perfil: profile,
          pet,
          observacoes: (f.notes || "").trim(),
          salvar: f.mode === "edit",
        });
        if (f.mode === "edit") this._medInfo = { ...(this._medInfo || {}), [res.key]: res.info };
        if (!mine()) return;
        if (medInfoKey(this._form.title, this._form.who || "") !== asked) {
          const msg = "O remédio mudou enquanto a IA buscava. Busque de novo.";
          this._setForm({ medBusy: false, medErr: msg });
          return this._showToast(msg);
        }
        this._setForm({ medInfo: res.info, medInfoFor: name, medInfoWho: f.who || "", medBusy: false, medErr: "" });
        this._haptic("success");
      } catch (err) {
        const msg = err.message || "Não consegui buscar as informações.";
        if (mine()) this._setForm({ medBusy: false, medErr: msg });
        this._showToast(msg);
      }
    }

    async _saveMedInfoFromForm(f) {
      if (!f || f.kind !== "remedio") return;
      const name = (f.title || "").trim();
      const who = (f.who || "").trim();
      if (who && f.perfil) {
        const meta = this._personMeta(who);
        if (f.perfil !== meta.perfil) await this._savePersonProfile(who, f.perfil).catch(() => {});
      }
      const info = medInfoOfForm(f);
      // As sem dono continuam sem dono: o Salvar só as repete no nome novo, quando é a dose que muda nele
      const unowned = info || this._ownMedInfo(name) ? null : this._unownedOfForm(f);
      if (name && (info || unowned)) {
        try {
          const res = await this.api.medInfoSave(
            info ? { nome: name, quem: who, info: { ...info, perfil: f.perfil || info.perfil || "" } } : { nome: name, quem: "", info: unowned },
          );
          this._medInfo = { ...(this._medInfo || {}), [res.key]: res.info };
        } catch {
          /* o remédio já foi salvo */
        }
      }
    }

    /** O conteúdo. unownedFor é a pessoa que vê as sem dono: o aviso vem em cima, com a busca para ela, e sem o Apagar (são de todos). */
    _renderMedInfoBody(info, { pet = false, busy = false, onFetch = null, onDelete = null, unownedFor = "" }) {
      const at = info.em && Number.isFinite(Date.parse(info.em)) ? ` em ${dateShort(new Date(info.em), new Date(this._now || Date.now()))}` : "";
      const list = (title, items) =>
        items && items.length
          ? html`<div class="med-block"><b>${title}</b><ul class="med-list">${items.map((x) => html`<li>${x}</li>`)}</ul></div>`
          : nothing;
      const fetchBtn = onFetch
        ? html`<button type="button" class="btn outline med-fetch-btn" ?disabled=${busy} @click=${onFetch}>${icon(busy ? "loader-circle" : "sparkles", busy ? "spin" : "")}${busy ? "Buscando…" : unownedFor ? `Buscar para ${unownedFor}` : "Atualizar com a IA"}</button>`
        : nothing;
      return html`
        ${unownedFor
          ? html`<div class="med-warn" role="note">${icon("triangle-alert")}<span>Estas informações não dizem para quem foram feitas e podem não servir para ${unownedFor}.</span></div>
              ${fetchBtn}`
          : nothing}
        ${info.confere === false && info.aviso_dose
          ? html`<div class="med-warn" role="alert">${icon("triangle-alert")}<span>${info.aviso_dose}</span></div>`
          : nothing}
        <div class="med-block"><b>Para que serve</b><p>${info.resumo}</p></div>
        ${list(pet ? "Como dar" : "Como tomar", info.como_tomar)}
        ${list("Efeitos colaterais", info.efeitos_colaterais)}
        ${list("Cuidados", info.cuidados)}
        ${list("Não misturar com", info.interacoes)}
        <p class="med-note">${icon("info")}<span>Gerado pela IA${at}. Não substitui o ${pet ? "veterinário" : "médico"}.</span></p>
        ${!unownedFor && (onFetch || onDelete)
          ? html`<div class="med-acts">
              ${onDelete ? html`<button type="button" class="btn danger trash" ?disabled=${busy} aria-label="Apagar informações médicas" @click=${onDelete}>${icon("trash")}</button>` : nothing}
              ${fetchBtn}
            </div>`
          : nothing}
      `;
    }

    /** Seção retraível Informações médicas na ficha do remédio, logo abaixo de Detalhes: só leitura, menos a busca para quem só tem as sem dono. */
    _renderMedInfoSection(e) {
      const k = e.kind || {};
      const who = k.who || "";
      const info = this._medInfoOf(e.summary, who);
      if (!info) return nothing;
      const meta = this._personMeta(who);
      const profile = (info && info.perfil) || meta.perfil || "";
      const pet = profile ? PET_PROFILES.includes(profile) : meta.pet;
      const unownedFor = info === this._unownedMedInfo(e.summary, who) ? who : "";
      return html`<div class="field ev-info med-info">
        <span class="flabel">Informações médicas<span class="fl-val" hidden></span></span>
        <div class="med-info-body">
          ${this._renderMedInfoBody(info, {
            pet,
            unownedFor,
            busy: !!this._medBusy,
            onFetch: unownedFor && this._aiOn && this._aiOn() ? () => this._fetchMedInfoForEvent(e) : null,
          })}
        </div>
      </div>`;
    }

    /** Seção retraível Informações médicas no cadastro/edição do remédio. */
    _renderMedInfoForm(f) {
      const aiOn = this._aiOn && this._aiOn();
      const own = medInfoOfForm(f);
      const shown = this._medInfoShown(f);
      const unowned = shown ? null : this._unownedOfForm(f);
      const info = shown || unowned;
      if (!aiOn && !info) return nothing;
      const meta = this._personMeta(f.who);
      const profile = meta.perfil || f.perfil || "";
      const pet = profile ? PET_PROFILES.includes(profile) : meta.pet;
      const busy = !!f.medBusy;
      const noName = !(f.title || "").trim();
      return html`<div class="field med-info med-info-form">
        <span class="flabel">Informações médicas<span class="fl-val" hidden></span></span>
        <div class="med-info-body">
          ${info
            ? this._renderMedInfoBody(info, {
                pet,
                busy,
                unownedFor: unowned ? f.who : "",
                onFetch: aiOn ? () => this._fetchMedInfoForForm() : null,
                onDelete: () => {
                  if (f.mode === "edit" || !own) this._deleteMedInfo(own ? f.medInfoFor : f.title, f.who || "");
                  this._setForm({ medErr: "", ...(own ? { medInfo: null } : {}) });
                },
              })
            : html`
                ${f.medErr ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.medErr}</span></div>` : nothing}
                <button type="button" class="btn outline med-fetch-btn" ?disabled=${busy || noName} @click=${() => this._fetchMedInfoForForm()}>
                  ${icon(busy ? "loader-circle" : "sparkles", busy ? "spin" : "")}${busy ? "Buscando informações médicas…" : "Buscar com a IA"}
                </button>
              `}
        </div>
      </div>`;
    }
  };

export const medInfoStyles = `
  .med-info-body {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .med-profile {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .med-sub {
    font-size: 13px;
    font-weight: 600;
    color: var(--rv-muted);
  }
  .med-ctx {
    margin: 0;
    font-size: 13.5px;
    color: var(--rv-muted);
    line-height: 1.4;
  }
  .med-warn {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 10px 12px;
    border-radius: 12px;
    background: color-mix(in srgb, var(--rv-late) 12%, var(--rv-surface));
    border: 1px solid color-mix(in srgb, var(--rv-late) 32%, transparent);
    color: var(--rv-late-ink);
    font-size: 13.5px;
    line-height: 1.4;
  }
  .med-warn .i {
    width: 18px;
    height: 18px;
    flex: none;
    margin-top: 1px;
  }
  .med-block {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .med-block > b {
    font-size: 13px;
    font-weight: 600;
    color: var(--rv-muted);
  }
  .med-block > p {
    margin: 0;
    font-size: 15px;
    line-height: 1.45;
    color: var(--rv-text);
  }
  .med-list {
    margin: 0;
    padding-left: 18px;
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 14px;
    line-height: 1.45;
    color: var(--rv-text);
  }
  .med-note {
    display: flex;
    align-items: flex-start;
    gap: 6px;
    margin: 0;
    font-size: 13px;
    color: var(--rv-muted);
    line-height: 1.4;
  }
  .med-note .i {
    width: 15px;
    height: 15px;
    flex: none;
    margin-top: 2px;
  }
  .med-acts {
    display: flex;
    gap: 8px;
    align-items: stretch;
  }
  .med-acts .med-fetch-btn {
    flex: 1;
    min-width: 0;
  }
  .med-fetch-btn {
    width: 100%;
  }
`;

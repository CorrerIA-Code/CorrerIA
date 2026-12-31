// Mais › Configurações › Opções › Quem abre este app: os logins do Home Assistant que abrem o app, todos da casa ou só alguns. Só quem administra vê
// e muda, e entra sempre. O servidor confere cada pedido (shared/access.js). Arquivo igual nos apps em Lit. Quem usa oferece
// _accessCall(corpo) -> {administra, todos, logins: [{id, nome, admin, pode}]} (o requestAccess; sem corpo, só lê), e tem o _administra, o _secHead e
// o _showToast.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { didNotCome } from "./search.js";
import { icon } from "../helpers/icon.js";


export const ACCESS_RELOAD_MS = 30000;

/** GET (sem corpo) ou POST {todos, quem} em api/acesso. */
export async function requestAccess(body) {
  const res = await fetch(new URL("api/acesso", location.href), body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : { cache: "no-store" });
  const d = await res.json().catch(() => null);
  if (res.ok && d) return d;
  throw Object.assign(new Error((d && d.error) || ""), { status: res.status, codigo: d && d.codigo });
}

/** A pessoa perdeu o acesso com a tela aberta (o servidor diz antes de fechar a ligação): a página nova traz só o aviso. */
export const noAccess = () => location.reload();

/** A ligação com o app não abriu: ele não deixa mais? (O celular dormia na hora em que a pessoa perdeu o acesso.) */
export const checkAccess = () => requestAccess().then(
  () => {},
  (e) => {
    if (e.status === 403 && e.codigo === "sem_acesso") noAccess();
  },
);

// com o #quem-abre: num dos apps, a grade das escolhas de dentro de um quadro ganhava daqui
export const accessStyles = `
  @media (max-width: 359px) { #quem-abre .seg button { flex: auto; } }
  #quem-abre > .sub-box { margin-top: 14px; }
  #quem-abre > .seg:last-child, #quem-abre > .sub-box { margin-bottom: 12px; }
  #quem-abre .field { margin: 0; }
  #quem-abre .chip-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  #quem-abre .chip-row:not(.choice-line) > .pick:last-child:nth-child(odd) { grid-column: 1 / -1; }
  #quem-abre .pick { justify-content: center; min-width: 0; min-height: 50px; padding: 6px; }
  #quem-abre .pick .i { flex: none; width: 17px; height: 17px; }
  #quem-abre .pick:disabled { opacity: 1; cursor: default; }
  #quem-abre .note-text { margin: 10px 0 0; color: var(--rv-muted); font-size: 13px; line-height: 1.45; }
`;

export const AccessMixin = (Base, app) =>
  class extends Base {
    /** Pede ao aparecer, e de novo quando o que está na tela tem mais de meio minuto (um login novo na casa). */
    _accessLoad(now = Date.now()) {
      if (this._acessoAt && now - this._acessoAt < ACCESS_RELOAD_MS) return;
      this._acessoAt = now;
      this._accessOf();
    }

    /** Lê ou, com o corpo, muda; o que a pessoa tocou depois do pedido vale mais do que a resposta dele. Devolve a frase do erro. */
    async _accessOf(body, occasion = this._acessoVez) {
      let error = "";
      try {
        const r = await this._accessCall(body);
        if (body) this._acessoSalvo = r;
        if (occasion === this._acessoVez) this._access = r;
      } catch (e) {
        error = (e.status && e.message) || didNotCome(e, app);
      }
      this._acessoErro = error;
      this.requestUpdate();
      return error;
    }

    /** A escolha aparece no toque; os pedidos vão um de cada vez. */
    async _accessChange(body, notice, undoes = true) {
      const A = this._access;
      const before = { todos: A.todos, quem: A.logins.filter((u) => u.pode && !u.admin).map((u) => u.id) };
      const d = { ...before, ...body };
      this._access = { ...A, todos: d.todos, logins: A.logins.map((u) => ({ ...u, pode: u.admin || d.quem.includes(u.id) })) };
      const occasion = (this._acessoVez = (this._acessoVez || 0) + 1);
      if (!this._acessoIndo) this._acessoSalvo = A; // o que o servidor confirmou por último: é para lá que a tela volta se nada for salvo
      this._acessoIndo = (this._acessoIndo || 0) + 1;
      this._acessoAt = Date.now(); // a leitura de meio em meio minuto não passa na frente
      this.requestUpdate();
      const queue = Promise.resolve(this._acessoFila).then(() => this._accessOf(body, occasion));
      this._acessoFila = queue;
      const error = await queue;
      this._acessoIndo--;
      if (!error) return this._showToast(notice, undoes ? { label: "Desfazer", run: () => this._accessChange(before, "Desfeito", false) } : null);
      this._showToast(error);
      if (occasion === this._acessoVez) this._access = this._acessoSalvo;
      this.requestUpdate();
    }

    _accessAll(allItems) {
      if (this._access.todos !== allItems) return this._accessChange({ todos: allItems }, allItems ? `Todos da casa abrem o ${app}` : `Só quem você escolher abre o ${app}`);
    }

    _accessWho(u) {
      const who = this._access.logins.filter((x) => !x.admin && (x.id === u.id ? !x.pode : x.pode)).map((x) => x.id);
      return this._accessChange({ quem: who }, u.pode ? `${u.nome} não abre mais o ${app}` : `${u.nome} abre o ${app}`);
    }

    _renderAccess() {
      if (!this._manages()) return nothing;
      this._accessLoad();
      const A = this._access;
      if (A && !A.administra) return nothing;
      const hdr = this._secHead("lock", "Quem abre este módulo");
      if (!A)
        return this._acessoErro
          ? html`<div class="panel did-not-come" id="quem-abre">${hdr}<p>${this._acessoErro}</p><button type="button" class="btn outline" @click=${() => this._accessOf()}>${icon("rotate-cw")}Tentar de novo</button></div>`
          : html`<div class="panel" id="quem-abre">${hdr}<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os logins da casa…</span></div></div>`;
      const choice = (allItems, ic, name) =>
        html`<button type="button" class=${A.todos === allItems ? "on" : ""} aria-pressed=${A.todos === allItems ? "true" : "false"} @click=${() => this._accessAll(allItems)}>${icon(ic)}${name}</button>`;
      return html`<div class="panel" id="quem-abre">
        ${hdr}
        <div class="seg" role="group" aria-label="Quem abre este módulo">${choice(true, "users", "Todos da casa")}${choice(false, "user-round", "Só alguns")}</div>
        ${A.todos
          ? nothing
          : html`<div class="sub-box"><div class="field">
              <span class="flabel" id="who-opener-l">${icon("users", "lbl-ic")}Quem pode abrir</span>
              <div class="chip-row" role="group" aria-labelledby="who-opener-l">${A.logins.map(
                (u) => html`<button type="button" class="pick ${u.pode ? "on" : ""}" data-login=${u.id} aria-pressed=${u.pode ? "true" : "false"} ?disabled=${u.admin} @click=${() => this._accessWho(u)}>${icon(u.admin ? "lock" : "user-round")}<span>${u.nome}</span></button>`,
              )}</div>
              <p class="note-text">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p>
            </div></div>`}
      </div>`;
    }
  };

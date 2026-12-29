// Mais › Configurações › Opções › Quem abre este app: os logins do Home Assistant que abrem o app, todos da casa ou só alguns. Só quem administra vê
// e muda, e entra sempre. O servidor confere cada pedido (shared/acesso.js). Arquivo igual nos apps em Lit (tools/iguais.py). Quem usa oferece
// _acessoCall(corpo) -> {administra, todos, logins: [{id, nome, admin, pode}]} (o pedirAcesso; sem corpo, só lê), e tem o _administra, o _secHead e
// o _showToast.
import { html, nothing, unsafeSVG } from "../../vendor/lit-all.min.js";
import { naoVeio } from "./busca.js";
import { ICONS } from "../helpers/icons.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

export const ACESSO_RELER_MS = 30000;

/** GET (sem corpo) ou POST {todos, quem} em api/acesso. */
export async function pedirAcesso(corpo) {
  const res = await fetch(new URL("api/acesso", location.href), corpo ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(corpo) } : { cache: "no-store" });
  const d = await res.json().catch(() => null);
  if (res.ok && d) return d;
  throw Object.assign(new Error((d && d.error) || ""), { status: res.status, codigo: d && d.codigo });
}

/** A pessoa perdeu o acesso com a tela aberta (o servidor diz antes de fechar a ligação): a página nova traz só o aviso. */
export const semAcesso = () => location.reload();

/** A ligação com o app não abriu: ele não deixa mais? (O celular dormia na hora em que a pessoa perdeu o acesso.) */
export const conferirAcesso = () => pedirAcesso().then(
  () => {},
  (e) => {
    if (e.status === 403 && e.codigo === "sem_acesso") semAcesso();
  },
);

// com o #quem-abre: num dos apps, a grade das escolhas de dentro de um quadro ganhava daqui
export const acessoStyles = `
  @media (max-width: 359px) { #quem-abre .seg button { flex: auto; } }
  #quem-abre > .sub-box { margin-top: 14px; }
  #quem-abre > .seg:last-child, #quem-abre > .sub-box { margin-bottom: 12px; }
  #quem-abre .field { margin: 0; }
  #quem-abre .chip-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  #quem-abre .chip-row:not(.sc-linha) > .pick:last-child:nth-child(odd) { grid-column: 1 / -1; }
  #quem-abre .pick { justify-content: center; min-width: 0; min-height: 50px; padding: 6px; }
  #quem-abre .pick .i { flex: none; width: 17px; height: 17px; }
  #quem-abre .pick:disabled { opacity: 1; cursor: default; }
  #quem-abre .nota { margin: 10px 0 0; color: var(--rv-muted); font-size: 13px; line-height: 1.45; }
`;

export const AcessoMixin = (Base, app) =>
  class extends Base {
    /** Pede ao aparecer, e de novo quando o que está na tela tem mais de meio minuto (um login novo na casa). */
    _acessoLoad(agora = Date.now()) {
      if (this._acessoAt && agora - this._acessoAt < ACESSO_RELER_MS) return;
      this._acessoAt = agora;
      this._acessoDo();
    }

    /** Lê ou, com o corpo, muda; o que a pessoa tocou depois do pedido vale mais do que a resposta dele. Devolve a frase do erro. */
    async _acessoDo(corpo, vez = this._acessoVez) {
      let erro = "";
      try {
        const r = await this._acessoCall(corpo);
        if (vez === this._acessoVez) this._acesso = r;
      } catch (e) {
        erro = (e.status && e.message) || naoVeio(e, app);
      }
      this._acessoErro = erro;
      this.requestUpdate();
      return erro;
    }

    /** A escolha aparece no toque; os pedidos vão um de cada vez. */
    async _acessoMudar(corpo, aviso, desfaz = true) {
      const A = this._acesso;
      const antes = { todos: A.todos, quem: A.logins.filter((u) => u.pode && !u.admin).map((u) => u.id) };
      const d = { ...antes, ...corpo };
      this._acesso = { ...A, todos: d.todos, logins: A.logins.map((u) => ({ ...u, pode: u.admin || d.quem.includes(u.id) })) };
      const vez = (this._acessoVez = (this._acessoVez || 0) + 1);
      this._acessoAt = Date.now(); // a leitura de meio em meio minuto não passa na frente
      this.requestUpdate();
      const fila = Promise.resolve(this._acessoFila).then(() => this._acessoDo(corpo, vez));
      this._acessoFila = fila;
      const erro = await fila;
      if (!erro) return this._showToast(aviso, desfaz ? { label: "Desfazer", run: () => this._acessoMudar(antes, "Desfeito", false) } : null);
      this._showToast(erro);
      if (vez === this._acessoVez) this._acesso = A;
      this.requestUpdate();
    }

    _acessoTodos(todos) {
      if (this._acesso.todos !== todos) return this._acessoMudar({ todos }, todos ? `Todos da casa abrem o ${app}` : `Só quem você escolher abre o ${app}`);
    }

    _acessoQuem(u) {
      const quem = this._acesso.logins.filter((x) => !x.admin && (x.id === u.id ? !x.pode : x.pode)).map((x) => x.id);
      return this._acessoMudar({ quem }, u.pode ? `${u.nome} não abre mais o ${app}` : `${u.nome} abre o ${app}`);
    }

    _renderAcesso() {
      if (!this._administra()) return nothing;
      this._acessoLoad();
      const A = this._acesso;
      if (A && !A.administra) return nothing;
      const cab = this._secHead("lock", "Quem abre este módulo");
      if (!A)
        return this._acessoErro
          ? html`<div class="panel nao-veio" id="quem-abre">${cab}<p>${this._acessoErro}</p><button type="button" class="btn outline" @click=${() => this._acessoDo()}>${icon("rotate-ccw")}Tentar de novo</button></div>`
          : html`<div class="panel" id="quem-abre">${cab}<div class="imp-loading" role="status"><span class="spin">${icon("loader-circle")}</span><span>Procurando os logins da casa…</span></div></div>`;
      const escolha = (todos, ic, nome) =>
        html`<button type="button" class=${A.todos === todos ? "on" : ""} aria-pressed=${A.todos === todos ? "true" : "false"} @click=${() => this._acessoTodos(todos)}>${icon(ic)}${nome}</button>`;
      return html`<div class="panel" id="quem-abre">
        ${cab}
        <div class="seg" role="group" aria-label="Quem abre este módulo">${escolha(true, "users", "Todos da casa")}${escolha(false, "user-round", "Só alguns")}</div>
        ${A.todos
          ? nothing
          : html`<div class="sub-box"><div class="field">
              <span class="flabel" id="quem-abre-l">${icon("users", "lbl-ic")}Quem pode abrir</span>
              <div class="chip-row" role="group" aria-labelledby="quem-abre-l">${A.logins.map(
                (u) => html`<button type="button" class="pick ${u.pode ? "on" : ""}" data-login=${u.id} aria-pressed=${u.pode ? "true" : "false"} ?disabled=${u.admin} @click=${() => this._acessoQuem(u)}>${icon(u.admin ? "lock" : "user-round")}<span>${u.nome}</span></button>`,
              )}</div>
              <p class="nota">Quem administra sempre abre. Os outros veem só um aviso, sem nenhum dado.</p>
            </div></div>`}
      </div>`;
    }
  };

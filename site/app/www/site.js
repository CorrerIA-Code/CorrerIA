/* As páginas do próprio site: entrar, criar a senha pelo convite, a conta e quem entra. */
import { NO_APP, toApp } from "./android-app.js";
import { IS_BLOCKED, CAN, onOpen, isBlocked, disable, doubled, enable, testar } from "./receive-notices.js";

const D = JSON.parse(document.getElementById("dados").textContent);
const NAME = Number(D.nomes), LONG = Number(D.textos); // o tamanho de um nome e o de um texto: o text-sizes.js, do servidor
const screen = document.getElementById("screen");
const esc = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const ICO = {
  voltar: '<path d="m15 18-6-6 6-6"/>', entrar: '<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><path d="m10 17 5-5-5-5"/><path d="M15 12H3"/>', pessoa: '<circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/>',
  chave: '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>', certo: '<path d="M20 6 9 17l-5-5"/>', sair: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/>',
  pessoas: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><path d="M16 3.128a4 4 0 0 1 0 7.744"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>', aparelho: '<rect width="14" height="20" x="5" y="2" rx="2" ry="2"/><path d="M12 18h.01"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>', copiar: '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
  casa: '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>', mais: '<path d="M5 12h14"/><path d="M12 5v14"/>', lapis: '<path d="M12 20h9"/><path d="M16.4 3.6a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  ajustes: '<path d="M10 5H3"/><path d="M12 19H3"/><path d="M14 3v4"/><path d="M16 17v4"/><path d="M21 12h-9"/><path d="M21 19h-5"/><path d="M21 5h-7"/><path d="M8 10v4"/><path d="M8 12H3"/>',
  lista: '<path d="M13 5h8"/><path d="M13 12h8"/><path d="M13 19h8"/><path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/>', agenda: '<path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/>',
  luz: '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>', site: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M7 6.5h.01"/>',
  lugar: '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>', busca: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>', mira: '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
  nuvem: '<path d="M12 2v2M4.9 4.9l1.4 1.4M2 12h2M19.1 4.9l-1.4 1.4"/><path d="M15.9 12.7a4 4 0 1 0-6.9-3"/><path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6z"/>', raio: '<circle cx="12" cy="12" r="9"/><path d="M12 12h9"/><circle cx="12" cy="12" r="1.5"/>',
  baixar: '<path d="M12 15V3"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/>',
  relogio: '<rect x="6" y="6" width="12" height="12" rx="4"/><path d="m9 6 .6-4h4.8L15 6M9 18l.6 4h4.8l.6-4M12 9.5V12l1.6 1"/>',
  sino: '<path d="M10.268 21a2 2 0 0 0 3.464 0"/><path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326"/>', tirar: '<path d="M3 6h18"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>',
};
const ic = (n) => `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICO[n]}</svg>`;
const field = (id, iconName, name, extra) => `<div class="form-field"><label for="${id}">${ic(iconName)}${name}</label><input id="${id}" class="inp" ${extra}></div>`;
const day = (t) => new Date(t).toLocaleDateString("pt-BR");

async function askFor(route, d) {
  let r;
  try {
    r = await fetch(`${D.raiz}/api/${route}`, d ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(d) } : {});
  } catch {
    throw new Error("Sem ligação com o site. Confira a internet e tente de novo.");
  }
  const v = await r.json().catch(() => ({}));
  if (r.status === 401 && !["entrar", "conta/senha"].includes(route)) location.href = `${D.raiz}/entrar`;
  if (!r.ok) throw new Error(v.erro || "Algo deu errado aqui. Tente de novo.");
  return v;
}

/** Um formulário: o erro aparece embaixo, e o botão espera a resposta. */
function formEl(f, make) {
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const b = f.querySelector("button[type=submit]"), error = f.querySelector(".error[role=alert]");
    error.textContent = "";
    b.disabled = true;
    try {
      await make(Object.fromEntries([...f.querySelectorAll("input, select, [role=switch]")].map((i) => [i.id, i.matches("[role=switch]") ? i.getAttribute("aria-checked") === "true" : i.value])));
    } catch (x) {
      error.textContent = x.message;
    }
    b.disabled = false;
  });
}

/** Uma chave: o nome é o que ela liga, e a frase diz o que acontece. */
const keyOf = (id, name, sentence, isEnabled) => `<div class="option"><span><b id="${id}-n">${name}</b><small>${sentence}</small></span><button type="button" role="switch" class="sw" id="${id}" aria-labelledby="${id}-n" aria-checked="${!!isEnabled}"></button></div>`;
/** Uma escolha em botões: opcoes [[valor, nome, ícone]]. O valor fica num campo escondido, que avisa quando muda. */
const choice = (id, iconName, name, options, value) => `<div class="form-field"><label id="${id}-n">${ic(iconName)}${name}</label><div class="choices" role="group" aria-labelledby="${id}-n">${options.map(([v, n, i]) => `<button type="button" class="choice" data-valor="${v}" aria-pressed="${v === value}">${ic(i)}<span>${n}</span></button>`).join("")}</div><input type="hidden" id="${id}" value="${value}"></div>`;
document.addEventListener("click", (e) => {
  const o = e.target.closest(".choice");
  if (o) {
    for (const b of o.parentElement.children) b.setAttribute("aria-pressed", String(b === o));
    const group = o.closest(".form-field"), i = group && group.querySelector("input");
    if (i) { // as cidades achadas não têm um campo: quem as mostra cuida do toque
      i.value = o.dataset.valor;
      i.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }
  const c = e.target.closest("[role=switch]");
  if (c) c.setAttribute("aria-checked", String(c.getAttribute("aria-checked") !== "true"));
});

/** Os campos da ligação com o Home Assistant, com os passos do token: no primeiro acesso e em Administrar o site. */
const connection = (address) => `${field("endereco", "casa", "Endereço do Home Assistant", `type="text" inputmode="url" autocapitalize="none" autocomplete="off" spellcheck="false" maxlength="200" required value="${esc(address)}"`)}
  <p class="tip-text">Em casa, use o número, como http://192.168.1.10:8123. De um servidor alugado, use o endereço de fora.</p>
  ${field("token", "chave", "Token", 'type="password" autocomplete="off" maxlength="1000" required')}
  <ol class="instructions"><li>No Home Assistant, entre com uma pessoa que administra.</li><li>Abra o seu perfil e a aba <b>Segurança</b>.</li><li>Em <b>Tokens de acesso de longa duração</b>, toque em <b>Criar token</b>.</li><li>Copie o token e cole aqui.</li></ol>
  <p class="error" role="alert"></p>`;

const newPassword = (name) => `${field("senha", "chave", name, `type="password" autocomplete="new-password" minlength="${esc(D.senha)}" maxlength="200" required`)}
  <p class="tip-text">Pelo menos ${esc(D.senha)} letras ou números. Uma frase é fácil de lembrar.</p>${field("repete", "chave", "Repita a senha", 'type="password" autocomplete="new-password" maxlength="200" required')}`;
const equal = (v) => {
  if (v.senha !== v.repete) throw new Error("As duas senhas estão diferentes.");
};
const topEdge = (iconName, title) => `<header class="upper"><a class="round" href="/correria" aria-label="Voltar" title="Voltar">${ic("voltar")}</a><h1>${ic(iconName)}${title}</h1></header>`;

function notice(t) {
  document.querySelector(".toast")?.remove();
  const d = document.createElement("div");
  d.className = "toast";
  d.setAttribute("role", "status");
  d.textContent = t;
  document.body.append(d);
  setTimeout(() => d.remove(), 4000);
}

/** Uma caixa logo embaixo da linha da pessoa; uma de cada vez. */
function opensBelow(li, html) {
  screen.querySelector(".invite")?.remove();
  const d = document.createElement("div");
  d.className = "invite";
  d.innerHTML = html;
  li.after(d);
  return d;
}

/** Administrar o site: quem entra. As pessoas do Home Assistant já vêm na lista; as outras se cadastram aqui. */
async function folks(open = "") {
  const { pessoas: peopleList } = await askFor("pessoas"), where = screen.querySelector("#gente");
  const how = (p) => [p.saiu ? "Não está mais no Home Assistant" : p.eu ? "Você" : p.entra ? (p.aparelhos ? `Entra no site · ${p.aparelhos} ${p.aparelhos === 1 ? "aparelho" : "aparelhos"}` : "Entra no site") : p.convite ? "Convite enviado" : "Sem acesso", p.admin && "Administra", p.daqui && D.base === "ha" && "Só do site"].filter(Boolean).join(" · ");
  where.innerHTML = `<h2>${ic("pessoas")}Quem entra no site</h2><p class="lead">Cada pessoa cria a própria senha pelo convite. ${D.base === "site" ? "Quem está aqui aparece também no CronologIA." : "Quem não está no Home Assistant se cadastra aqui."}</p>
    <ul class="lines">${peopleList.map((p) => `<li data-login="${esc(p.login)}"><span class="name"><b>${esc(p.nome)}</b><small>${how(p)}</small></span><span class="sidebar">${p.eu || p.saiu ? "" : `<button class="btn mini" data-convidar>${ic("link")}${p.entra ? "Nova senha" : "Convidar"}</button>`}${p.daqui ? `<button class="btn mini" data-editar>${ic("lapis")}Editar</button>` : p.entra && !p.eu ? `<button class="btn mini risk" data-tirar>${ic("tirar")}Tirar</button>` : ""}</span></li>`).join("")}</ul>
    <button class="btn new-button" data-nova>${ic("mais")}Adicionar pessoa</button>`;
  /** A janelinha de cadastrar ou de editar, embaixo da linha. */
  const infoCard = (li, p) => {
    const d = opensBelow(li, `<form>${field("nome", "pessoa", "Nome", `type="text" autocomplete="off" autocapitalize="words" maxlength="${NAME}" required value="${esc(p.nome)}"`)}${keyOf("admin", "Administrar o site", "Convida pessoas, muda o que está nesta tela e administra os módulos.", p.admin)}
      <p class="error" role="alert"></p><div class="two-cols${p.login ? " deletes" : ""}">${p.login ? (p.eu ? "" : `<button type="button" class="btn risk" data-delete>${ic("tirar")}Apagar</button>`) : '<button type="button" class="btn" data-nao>Cancelar</button>'}<button class="btn pri" type="submit">${ic("certo")}Salvar</button></div></form>`);
    const newOne = where.querySelector("[data-nova]");
    newOne.hidden = !p.login; // cadastrando, a janelinha já tem o seu Salvar
    d.querySelector("[data-nao]")?.addEventListener("click", () => (d.remove(), (newOne.hidden = false)));
    d.querySelector("[data-delete]")?.addEventListener("click", () => remove(li, p, "pessoas/apagar"));
    formEl(d.querySelector("form"), async (v) => {
      const { login } = await askFor("pessoas/cadastrar", { login: p.login, nome: v.nome, admin: v.admin });
      await folks(p.login ? "" : login); // quem acabou de entrar na lista já ganha o convite
      notice("Pessoa salva");
    });
    return d;
  };
  const remove = (li, p, route) => {
    const d = opensBelow(li, `<p>Tirar o acesso de ${esc(p.nome)}? A senha e os aparelhos dessa pessoa saem do site.</p><div class="two-cols"><button class="btn" data-nao>Cancelar</button><button class="btn risk" data-sim>${ic("tirar")}${p.daqui ? "Apagar" : "Tirar"}</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await askFor(route, { login: p.login });
      await folks();
      notice(p.daqui ? "Pessoa apagada" : "Acesso tirado");
    });
  };
  const invite = async (li, p) => {
    const { convite: invitation } = await askFor("pessoas/convidar", { login: p.login });
    p.convite = true;
    li.querySelector("small").textContent = how(p);
    const d = opensBelow(li, `<p>Mande este endereço para ${esc(p.nome)}. Ele vale 2 dias e serve uma vez.</p><input class="inp" readonly aria-label="Endereço do convite" value="${esc(invitation)}"><button class="btn pri">${ic("copiar")}Copiar</button>`);
    d.querySelector("button").addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(invitation);
        notice("Convite copiado");
      } catch {
        d.querySelector("input").select();
      }
    });
  };
  for (const li of where.querySelectorAll("[data-login]")) {
    const p = peopleList.find((x) => x.login === li.dataset.login);
    li.querySelector("[data-convidar]")?.addEventListener("click", () => invite(li, p));
    li.querySelector("[data-editar]")?.addEventListener("click", () => infoCard(li, p));
    li.querySelector("[data-tirar]")?.addEventListener("click", () => remove(li, p, "pessoas/tirar"));
    if (p.login === open) await invite(li, p);
  }
  where.querySelector("[data-nova]").addEventListener("click", () => infoCard(where.querySelector(".lines"), { nome: "", login: "", admin: false }));
}

/** Administrar o site: as listas de tarefas e as agendas guardadas aqui. */
async function collection() {
  const { itens: items, trazer: bring } = await askFor("acervo"), where = screen.querySelector("#acervo");
  const account = (x) => (x.tipo === "lista" ? `Lista · ${x.quantos} ${x.quantos === 1 ? "pendente" : "pendentes"}` : `Agenda · ${x.quantos} ${x.quantos === 1 ? "compromisso" : "compromissos"}`);
  where.innerHTML = `<h2>${ic("agenda")}Listas e agendas</h2><p class="lead">Ficam guardadas no site e aparecem nos módulos.</p>
    <ul class="lines">${items.map((x) => `<li data-id="${esc(x.id)}"><span class="name"><b>${esc(x.nome)}</b><small>${account(x)}</small></span><span class="sidebar"><button class="btn mini" data-editar aria-label="Editar ${esc(x.nome)}">${ic("lapis")}Editar</button></span></li>`).join("")}</ul>
    <button class="btn new-button" data-nova>${ic("mais")}Nova lista ou agenda</button>${bring ? `<button class="btn" data-trazer>${ic("baixar")}Trazer do Home Assistant</button>` : ""}`;
  const newOne = where.querySelector("[data-nova]");
  const infoCard = (li, x) => {
    const d = opensBelow(li, `<form>${field("titulo", x.tipo === "agenda" ? "agenda" : "lista", "Nome", `type="text" autocomplete="off" autocapitalize="sentences" maxlength="${NAME}" required value="${esc(x.nome)}"`)}
      ${x.id ? "" : choice("tipo", "lista", "Tipo", [["lista", "Lista", "lista"], ["agenda", "Agenda", "agenda"]], "lista")}
      <p class="error" role="alert"></p><div class="two-cols${x.id ? " deletes" : ""}">${x.id ? `<button type="button" class="btn risk" data-delete>${ic("tirar")}Apagar</button>` : '<button type="button" class="btn" data-nao>Cancelar</button>'}<button class="btn pri" type="submit">${ic("certo")}Salvar</button></div></form>`);
    newOne.hidden = !x.id;
    d.querySelector("[data-nao]")?.addEventListener("click", () => (d.remove(), (newOne.hidden = false)));
    d.querySelector("[data-delete]")?.addEventListener("click", () => delete_(li, x));
    formEl(d.querySelector("form"), async (v) => {
      await askFor("acervo/salvar", { id: x.id, tipo: v.tipo, nome: v.titulo });
      await collection();
      notice((x.tipo || v.tipo) === "agenda" ? "Agenda salva" : "Lista salva");
    });
  };
  const delete_ = (li, x) => {
    const d = opensBelow(li, `<p>Apagar ${x.tipo === "agenda" ? "a agenda" : "a lista"} ${esc(x.nome)}? Tudo o que está nela é apagado também, e não volta.</p><div class="two-cols"><button class="btn" data-nao>Cancelar</button><button class="btn risk" data-sim>${ic("tirar")}Apagar</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await askFor("acervo/apagar", { id: x.id });
      await collection();
      notice(x.tipo === "agenda" ? "Agenda apagada" : "Lista apagada");
    });
  };
  for (const li of where.querySelectorAll("[data-id]")) li.querySelector("[data-editar]").addEventListener("click", () => infoCard(li, items.find((x) => x.id === li.dataset.id)));
  newOne.addEventListener("click", () => infoCard(where.querySelector(".lines"), { nome: "" }));
  where.querySelector("[data-trazer]")?.addEventListener("click", (e) => chooseFromHA(e.currentTarget));
}

/** As listas e as agendas do Home Assistant, para escolher quais ficam também no site. */
async function chooseFromHA(button) {
  const d = opensBelow(button, '<p class="lead">Procurando as listas e as agendas…</p>');
  try {
    const { itens: items } = await askFor("acervo/trazer"), newList = items.filter((x) => !x.ja);
    if (!newList.length) {
      d.innerHTML = `<p>${items.length ? "Tudo o que está no Home Assistant já está no site." : "Nenhuma lista nem agenda no Home Assistant."}</p><button class="btn" data-nao>Fechar</button>`;
      return void d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    }
    d.innerHTML = `<form><p>Escolha o que copiar para o site. No Home Assistant, nada muda.</p><ul class="lines brand-mark">${newList.map((x) => `<li><button type="button" role="checkbox" aria-checked="true" data-id="${esc(x.id)}"><i>${ic("certo")}</i><span class="name"><b>${esc(x.nome)}</b><small>${x.tipo === "lista" ? "Lista" : "Agenda"}</small></span></button></li>`).join("")}</ul>
      <p class="error" role="alert"></p><div class="two-cols"><button type="button" class="btn" data-nao>Cancelar</button><button class="btn pri" type="submit">${ic("baixar")}Trazer</button></div></form>`;
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    for (const b of d.querySelectorAll("[role=checkbox]")) b.addEventListener("click", () => b.setAttribute("aria-checked", String(b.getAttribute("aria-checked") !== "true")));
    formEl(d.querySelector("form"), async () => {
      const ids = [...d.querySelectorAll("[aria-checked=true]")].map((b) => b.dataset.id);
      if (!ids.length) throw new Error("Escolha ao menos uma.");
      const { trazidas: brought, faltou: wasMissing } = await askFor("acervo/trazer", { ids });
      if (brought.length) await collection();
      if (!wasMissing.length) return notice(brought.length === 1 ? `${brought[0]} está no site` : `${brought.length} trazidas para o site`);
      const sentence = `Não deu para trazer: ${wasMissing.join(", ")}. Tente de novo.`;
      if (!brought.length) throw new Error(sentence);
      notice(sentence);
    });
  } catch (e) {
    d.innerHTML = `<p class="error">${esc(e.message)}</p><button class="btn" data-nao>Fechar</button>`;
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
  }
}

/** [["BR", "Brasil"], …], em ordem alfabética. */
const countryNames = (codes) => {
  const names = new Intl.DisplayNames(["pt-BR"], { type: "region" });
  return codes.map((k) => [k, names.of(k) || k]).sort((a, b) => a[1].localeCompare(b[1], "pt-BR"));
};

/** Administrar o site, com a base nele: onde fica a casa, os outros lugares e de onde vem a previsão do tempo. */
async function places() {
  const where = screen.querySelector("#lugares");
  if (!where) return;
  const { lugares: itemList, raios: radii, celulares: phones, tempo: duration, paises: countries, pais: country } = await askFor("lugares"), home = itemList.find((x) => x.id === "zone.home"), otherItems = itemList.filter((x) => x !== home);
  const near = (m) => (m >= 1000 ? `${m / 1000} km` : `${m} m`), f = duration.fontes.find((x) => x.id === duration.fonte);
  const row = (id, name, sentence, button) => `<li data-id="${esc(id)}"><span class="name"><b>${esc(name)}</b><small>${sentence}</small></span><span class="sidebar"><button class="btn mini" data-editar aria-label="${button[1]} ${esc(name)}">${ic(button[0])}${button[1]}</button></span></li>`;
  const ofWeather = !home ? "Primeiro, diga onde fica a casa" : duration.agora ? `${String(duration.agora.temp).replace(".", ",")} °C agora${duration.dias > 1 ? `, com ${duration.dias} dias de previsão` : ""}` : duration.erro ? esc(duration.erro) : "Buscando a previsão…";
  where.innerHTML = `<h2>${ic("lugar")}Lugares e tempo</h2><p class="lead">Com o lugar da casa, a previsão do tempo aparece nos módulos.</p>
    <ul class="lines">${row("zone.home", "Casa", home ? esc(home.onde) : "Diga onde ela fica", home ? ["lapis", "Editar"] : ["mais", "Escolher"])}${otherItems.map((x) => row(x.id, x.nome, `${esc(x.onde)} · ${near(x.raio)}`, ["lapis", "Editar"])).join("")}
    ${row("tempo", "Previsão do tempo", home ? `${ofWeather} · <a class="site" href="${f.site}" target="_blank" rel="noopener">${f.nome}</a>` : ofWeather, ["ajustes", "Mudar"])}</ul>
    ${phones || otherItems.length ? `<button class="btn new-button" data-nova>${ic("mais")}Novo lugar</button>` : ""}`;
  const newOne = where.querySelector("[data-nova]"), back = () => newOne && (newOne.hidden = false);

  const infoCard = (li, x) => {
    const ofHome = x.id === "zone.home", deletes = x.id && !ofHome;
    let point = x.lat === undefined ? null : { lat: x.lat, lon: x.lon, onde: x.onde };
    const d = opensBelow(li, `<form>${ofHome ? "" : field("titulo", "lugar", "Nome", `type="text" autocomplete="off" autocapitalize="sentences" maxlength="${NAME}" required value="${esc(x.nome || "")}"`)}
      ${field("cidade", "busca", "Cidade ou números do mapa", `type="text" autocomplete="off" maxlength="${LONG}" value="${esc(x.onde || "")}"`)}
      <div class="two-cols" data-find><button type="button" class="btn" data-aqui>${ic("mira")}Onde estou</button><button type="button" class="btn" data-procurar>${ic("busca")}Procurar</button></div>
      <div data-findings role="group" aria-label="Lugares encontrados"></div>
      ${ofHome ? `<div class="form-field"><label for="pais">${ic("lugar")}País</label><select id="pais" class="inp">${countryNames(countries).map(([k, n]) => `<option value="${k}"${k === country ? " selected" : ""}>${esc(n)}</option>`).join("")}</select></div>` : ""}
      ${ofHome && !phones ? "" : choice("raio", "raio", "Distância que conta como chegada", radii.map((m) => [String(m), near(m), "raio"]), String(x.raio || radii[0]))}
      <p class="error" role="alert"></p><div class="two-cols${deletes ? " deletes" : ""}">${deletes ? `<button type="button" class="btn risk" data-delete>${ic("tirar")}Apagar</button>` : '<button type="button" class="btn" data-nao>Cancelar</button>'}<button class="btn pri" type="submit">${ic("certo")}Salvar</button></div></form>`);
    if (newOne) newOne.hidden = !x.id;
    const city = d.querySelector("#cidade"), error = d.querySelector(".error"), findings = d.querySelector("[data-findings]");
    const choose = (p) => {
      point = { lat: p.lat, lon: p.lon, onde: p.nome };
      city.value = p.nome;
      const land = d.querySelector("#pais");
      if (land && p.pais) land.value = p.pais;
    };
    const searchFor = async () => {
      error.textContent = "";
      findings.innerHTML = "";
      const { achados: l } = await askFor("lugares/procurar", { texto: city.value });
      if (!l.length) throw new Error("Nenhuma cidade encontrada. Confira o nome.");
      choose(l[0]);
      if (l.length < 2) return;
      findings.innerHTML = l.map((p, i) => `<button type="button" class="choice" data-valor="${i}" aria-pressed="${!i}"><span>${esc(p.nome)}</span></button>`).join("");
      for (const b of findings.children) {
        b.addEventListener("click", () => {
          for (const o of findings.children) o.setAttribute("aria-pressed", String(o === b));
          choose(l[Number(b.dataset.valor)]);
        });
      }
    };
    const occupies = (b, make) => b.addEventListener("click", async () => {
      b.disabled = true;
      await make().catch((e) => (error.textContent = e.message));
      b.disabled = false;
    });
    city.addEventListener("input", () => {
      point = null; // o nome escrito só vale depois de procurado
      findings.innerHTML = "";
    });
    occupies(d.querySelector("[data-procurar]"), searchFor);
    occupies(d.querySelector("[data-aqui]"), async () => {
      error.textContent = "";
      findings.innerHTML = "";
      const { coords: c } = await new Promise((ok, failed) => {
        if (!navigator.geolocation) return failed();
        return navigator.geolocation.getCurrentPosition(ok, failed, { enableHighAccuracy: true, timeout: 20000 });
      }).catch(() => {
        throw new Error("Este aparelho não disse onde está. Permita a localização para o site ou escreva a cidade.");
      });
      choose({ nome: `${c.latitude.toFixed(4)}, ${c.longitude.toFixed(4)}`, lat: c.latitude, lon: c.longitude });
    });
    d.querySelector("[data-nao]")?.addEventListener("click", () => (d.remove(), back()));
    d.querySelector("[data-delete]")?.addEventListener("click", () => delete_(li, x));
    formEl(d.querySelector("form"), async (v) => {
      if (!point) {
        await searchFor();
        if (findings.children.length) throw new Error("Escolha o lugar na lista e toque em Salvar.");
      }
      await askFor("lugares/salvar", { id: x.id, nome: v.titulo, onde: point.onde, lat: point.lat, lon: point.lon, raio: Number(v.raio || x.raio || radii[0]), pais: v.pais });
      await places();
      notice("Lugar salvo");
      if (ofHome) setTimeout(() => places().catch(() => {}), 4000); // a previsão chega logo depois
    });
  };

  const delete_ = (li, x) => {
    const d = opensBelow(li, `<p>Apagar ${esc(x.nome)}? Os avisos de chegada deste lugar param.</p><div class="two-cols"><button class="btn" data-nao>Cancelar</button><button class="btn risk" data-sim>${ic("tirar")}Apagar</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await askFor("lugares/apagar", { id: x.id });
      await places();
      notice("Lugar apagado");
    });
  };

  const source = (li) => {
    const d = opensBelow(li, `<form>${choice("fonte", "nuvem", "De onde vem a previsão", duration.fontes.map((x) => [x.id, x.nome, "nuvem"]), duration.fonte)}<div data-chave></div>
      <p class="error" role="alert"></p><div class="two-cols"><button type="button" class="btn" data-nao>Cancelar</button><button class="btn pri" type="submit">${ic("certo")}Salvar e testar</button></div></form>`);
    const key = d.querySelector("[data-chave]"), which = d.querySelector("#fonte");
    const DAYS = { "open-meteo": "Grátis e sem chave, com 7 dias de previsão.", openweather: "Grátis com uma chave, com 5 dias de previsão.", weatherapi: "Grátis com uma chave, com 3 dias de previsão." };
    const shows = () => {
      const x = duration.fontes.find((y) => y.id === which.value);
      key.innerHTML = `<p class="tip-text">${DAYS[x.id]}</p>${x.chaves ? `${field("chave", "chave", "Chave", `type="password" autocomplete="off" maxlength="100" ${x.chave ? `placeholder="${esc(x.chave)}"` : "required"}`)}
        <ol class="instructions"><li>Crie uma conta no <a class="site" href="${x.site}" target="_blank" rel="noopener">${x.nome}</a>.</li><li>Abra <a class="site" href="${x.chaves}" target="_blank" rel="noopener">a página das chaves</a>.</li><li>Copie a chave e cole aqui.</li></ol>` : ""}`;
    };
    shows();
    which.addEventListener("change", shows);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    formEl(d.querySelector("form"), async (v) => {
      await askFor("tempo/escolher", { fonte: v.fonte, chave: v.chave });
      await places();
      notice("Previsão do tempo salva");
    });
  };

  for (const li of where.querySelectorAll("[data-id]")) {
    const { id } = li.dataset;
    li.querySelector("[data-editar]").addEventListener("click", () => (back(), id === "tempo" ? source(li) : infoCard(li, itemList.find((x) => x.id === id) || { id: "zone.home" })));
  }
  newOne?.addEventListener("click", () => infoCard(where.querySelector(".lines"), {}));
}

/** Administrar o site: a ligação com o Home Assistant, testada na hora. Com a base no site, ele traz só os aparelhos. */
async function home() {
  const doSite = D.base === "site", where = screen.querySelector("#casa");
  const title = doSite ? `<h2>${ic("luz")}Aparelhos da casa</h2><p class="lead">As luzes, as portas, os sensores e o medidor de luz que estão no Home Assistant. As pessoas, as listas e as agendas continuam no site.</p>` : `<h2>${ic("casa")}Home Assistant</h2>`;
  where.innerHTML = `${title}<p class="lead">Conferindo a ligação…</p>`;
  const { endereco: address, erro: error } = await askFor("casa");
  where.innerHTML = `${title}${error ? `<p class="error">${esc(error)}</p>` : `${address ? `<p class="lead">Ligado em ${esc(address)}</p>` : ""}`}<div class="${doSite && address ? "two-cols deletes" : ""}">${doSite && address ? `<button class="btn risk" data-desligar>${ic("tirar")}Desligar</button>` : ""}<button class="btn" data-mudar>${ic("link")}${!address ? "Ligar ao Home Assistant" : doSite ? "Mudar" : "Mudar a ligação"}</button></div>`;
  where.querySelector("[data-desligar]")?.addEventListener("click", (e) => {
    const d = opensBelow(e.target.closest("div"), `<p>Desligar os aparelhos do site? Para ligar de novo, você vai colar o token outra vez.</p><div class="two-cols"><button class="btn" data-nao>Cancelar</button><button class="btn risk" data-sim>${ic("tirar")}Desligar</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await askFor("casa/desligar", {});
      await home();
      notice("Aparelhos desligados do site");
    });
  });
  const doChange = () => {
    where.innerHTML = `${title}<form>${error ? `<p class="error">${esc(error)}</p>` : ""}${connection(address)}<div class="two-cols deletes"><button type="button" class="btn" data-nao>Cancelar</button><button class="btn pri" type="submit">${ic("certo")}Salvar e testar</button></div></form>`;
    where.querySelector("[data-nao]").addEventListener("click", home);
    formEl(where.querySelector("form"), async (v) => {
      await askFor("casa/ligar", { endereco: v.endereco, token: v.token });
      notice("Home Assistant ligado");
      await Promise.all([folks(), home()]);
    });
  };
  where.querySelector("[data-mudar]").addEventListener("click", doChange);
}

/** A sua conta: os avisos dos apps neste aparelho. */
function notices(enabled) {
  const where = screen.querySelector("#avisos"), error = (t) => (t ? `<p class="error" role="alert">${esc(t)}</p>` : "");
  const draws = (on, failed = "") => {
    const computer = !/Android|iPhone|iPad/.test(navigator.userAgent);
    where.innerHTML = `<h2>${ic("sino")}Avisos neste aparelho</h2>${!CAN ? `<p class="lead">${isSecureContext ? "Este navegador não recebe avisos. Use o Chrome, o Edge ou o Firefox." : "Os avisos só funcionam pelo endereço que começa com https."}</p>`
      : `${keyOf("receber", "Receber avisos", `Os lembretes e os avisos dos módulos aparecem aqui, mesmo com o site fechado.${computer ? " O navegador precisa estar aberto." : ""}`, on)}${error(failed || (!on && isBlocked() ? IS_BLOCKED : ""))}${on ? `<button class="btn" data-testar>${ic("sino")}Testar</button>` : ""}`}`;
    where.querySelector("#receber")?.addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      try {
        await (on ? disable() : enable());
        await SCREEN_LIST.conta();
        notice(on ? "Avisos desligados neste aparelho" : "Avisos ligados neste aparelho");
      } catch (x) {
        draws(on, x.message);
      }
    });
    where.querySelector("[data-testar]")?.addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      try {
        await testar();
        notice("Aviso de teste enviado");
      } catch (x) {
        return draws(on, x.message);
      }
      draws(on);
    });
  };
  draws(enabled);
  if (enabled) doubled(D.base).then((yes) => yes && where.insertAdjacentHTML("beforeend", '<p class="tip-text">O aplicativo do Home Assistant deste celular também mostra os avisos dos módulos. Para não chegarem duas vezes, desligue os avisos em um dos dois.</p>'));
}

/** O cartão do relógio, no aplicativo que fala com ele (um de antes não responde, e o cartão não aparece). O celular leva ao relógio o endereço do
 *  site e um código que vale uma vez; o relógio troca o código por uma chave só dele e aparece nos aparelhos. */
async function clock() {
  if (!(await toApp("relogio")).fala || screen.querySelector("#relogio")) return;
  screen.querySelector("#celular")?.insertAdjacentHTML("afterend", `<section class="card" id="relogio"><h2>${ic("relogio")}Relógio</h2><p class="lead">O dia, a lista de compras e as perguntas no pulso. Instale e abra o CorrerIA no relógio antes de ligar.</p>
    <p class="error" role="alert"></p><button class="btn" data-ligar>${ic("link")}Ligar o relógio</button></section>`);
  const error = screen.querySelector("#relogio .error");
  screen.querySelector("[data-ligar]")?.addEventListener("click", async ({ currentTarget: b }) => {
    const its = async () => (await askFor("conta")).aparelhos.filter((a) => a.so === "relogio").map((a) => a.id);
    b.disabled = true;
    error.textContent = "";
    try {
      const before = await its(), { codigo: code } = await askFor("conta/relogio", {});
      await toApp("relogio", { codigo: code });
      for (const end = Date.now() + 30000; !(await its()).some((id) => !before.includes(id)); await new Promise((ok) => setTimeout(ok, 1500))) if (Date.now() > end) throw new Error("O relógio não respondeu. Abra o CorrerIA nele e tente de novo.");
      await SCREEN_LIST.conta();
      notice("Relógio ligado");
    } catch (x) {
      error.textContent = x.message;
      b.disabled = false;
    }
  });
}

const SCREEN_LIST = {
  entrar() {
    screen.innerHTML = `<img class="brand-mark" src="${esc(D.raiz)}/icon.svg" alt="" width="64" height="64"><h1>CorrerIA</h1>
      <form class="card">${field("nome", "pessoa", "Nome", `type="text" autocomplete="username" autocapitalize="words" spellcheck="false" maxlength="${NAME}" required`)}
      ${field("senha", "chave", "Senha", 'type="password" autocomplete="current-password" maxlength="200" required')}
      <p class="error" role="alert"></p><button class="btn pri" type="submit">${ic("entrar")}Entrar</button></form>
      <p class="tip-text center">${D.comeco ? "É o primeiro acesso? Rode <b>docker compose logs site</b> no computador do site e abra o endereço que aparece." : "Esqueceu a senha? Peça um convite novo a quem administra o site."}</p>
      ${D.demo ? '<p class="tip-text center">Para conhecer os módulos numa casa inventada, entre com o nome <b>demo</b> e a senha <b>1234</b>.</p>' : ""}`;
    formEl(screen.querySelector("form"), async (v) => {
      await askFor("entrar", v);
      location.replace(encodeURI(decodeURI(D.voltar)));
    });
  },
  convite() {
    screen.innerHTML = `<img class="brand-mark" src="${esc(D.raiz)}/icon.svg" alt="" width="64" height="64"><h1>${D.nome ? `Olá, ${esc(D.nome)}` : "O primeiro acesso"}</h1>
      <form class="card">${D.quem ? `<div class="form-field"><label for="login">${ic("pessoas")}Quem é você</label><select id="login" class="inp" required><option value="">Escolha</option>${D.quem.map((p) => `<option value="${esc(p.id)}">${esc(p.nome)}</option>`).join("")}</select></div>` : ""}
      ${field("nome", "pessoa", "Nome para entrar", `type="text" autocomplete="username" maxlength="${NAME}" required value="${esc(D.nome)}"`)}${newPassword("Crie a sua senha")}
      <p class="error" role="alert"></p><button class="btn pri" type="submit">${ic("certo")}Criar e entrar</button></form>`;
    const s = screen.querySelector("select");
    if (s) s.addEventListener("change", () => (screen.querySelector("#nome").value = s.value ? s.selectedOptions[0].textContent : ""));
    formEl(screen.querySelector("form"), async (v) => {
      equal(v);
      await askFor("convite", { chave: D.chave, login: v.login, nome: v.nome, senha: v.senha });
      location.replace("/correria");
    });
  },
  comecar() {
    screen.innerHTML = `<img class="brand-mark" src="${esc(D.raiz)}/icon.svg" alt="" width="64" height="64"><h1>O primeiro acesso</h1>
      <form class="card">${choice("base", "casa", "Onde ficam as pessoas, as listas e as agendas", [["site", "Neste site", "site"], ["ha", "Home Assistant", "casa"]], D.endereco ? "ha" : "site")}<div id="rest"></div></form>`;
    const base = screen.querySelector("#base"), rest = screen.querySelector("#rest");
    const show = () => {
      rest.innerHTML = base.value === "site"
        ? `<p class="lead">Você cadastra tudo aqui. As luzes, as portas e o medidor de luz do Home Assistant podem ser ligados depois.</p>${field("nome", "pessoa", "O seu nome", `type="text" autocomplete="username" autocapitalize="words" maxlength="${NAME}" required`)}${newPassword("Crie a sua senha")}
          <p class="error" role="alert"></p><button class="btn pri" type="submit">${ic("certo")}Criar e entrar</button>`
        : `${D.endereco ? '<p class="error">O Home Assistant não respondeu. Confira o endereço e o token.</p>' : '<p class="lead">As pessoas, as listas, as agendas, a localização e os avisos vêm do Home Assistant.</p>'}${connection(D.endereco || "")}<button class="btn pri" type="submit">${ic("certo")}Salvar e testar</button>`;
    };
    show();
    base.addEventListener("change", show);
    formEl(screen.querySelector("form"), async (v) => {
      if (v.base === "site") {
        equal(v);
        await askFor("comecar", { chave: D.chave, nome: v.nome, senha: v.senha });
        return location.replace("/correria/admin"); // ainda não há listas nem agendas
      }
      await askFor("ligar", { chave: D.chave, endereco: v.endereco, token: v.token });
      location.reload(); // o mesmo endereço agora pergunta quem é a pessoa
    });
  },
  "sem-convite"() {
    screen.innerHTML = `<h1>Este convite não vale mais</h1><p>Cada convite serve uma vez, por 2 dias. Peça outro a quem administra o site.</p><a class="btn" href="${D.raiz}/entrar">${ic("entrar")}Já tenho senha</a>`;
  },
  "sem-casa"() {
    screen.innerHTML = '<h1>O Home Assistant não respondeu</h1><p>O site precisa dele para saber quem é da casa. Confira se ele está ligado.</p><a class="btn pri" href="">Tentar de novo</a>';
  },
  demo() {
    screen.classList.add("is-wide");
    screen.innerHTML = `${topEdge("pessoa", "Casa demo")}<section class="card"><p class="lead">Aqui tudo é inventado: as pessoas, as contas e as compras. Mexa à vontade: nada é guardado, e o que você muda some ao recarregar.</p>
      <button class="btn risk" data-sair>${ic("sair")}Sair da casa demo</button></section>`;
    screen.querySelector("[data-sair]").addEventListener("click", async () => {
      await askFor("sair", {});
      location.replace(`${D.raiz}/entrar`);
    });
  },
  async conta() {
    screen.classList.add("is-wide");
    const { aparelhos: devices } = await askFor("conta");
    screen.innerHTML = `${topEdge("pessoa", esc(D.nome))}
      ${D.admin ? `<section class="card"><h2>${ic("ajustes")}Administrar o site</h2><p class="lead">Quem entra, as listas, as agendas e a ligação com o Home Assistant.</p><a class="btn" href="/correria/admin">${ic("ajustes")}Administrar</a></section>` : ""}
      <section class="card" id="avisos"></section>
      ${NO_APP ? `<section class="card" id="celular"><h2>${ic("aparelho")}Este celular</h2><p class="lead">Os módulos podem usar a bateria, o despertador e a localização deste celular.</p><button class="btn" data-app="escolher">${ic("ajustes")}Escolher o que os módulos usam</button><button class="btn" data-app="endereco">${ic("link")}Trocar o endereço do site</button></section>` : ""}
      <section class="card"><h2>${ic("aparelho")}Aparelhos conectados</h2><ul class="lines">${devices.sort((a, b) => b.este - a.este || b.vista - a.vista).map((a) => `<li><span class="name"><b>${esc(a.aparelho || "Navegador")}</b><small>${a.este ? "Este aparelho" : `Desde ${day(a.desde)}`}${a.avisos ? " · Recebe avisos" : ""}</small></span>${a.este ? "" : `<button class="btn mini risk" data-tirar="${esc(a.id)}">${ic("sair")}Desconectar</button>`}</li>`).join("")}</ul>
      <button class="btn risk" data-sair>${ic("sair")}Sair deste aparelho</button></section>
      <form class="card"><h2>${ic("chave")}Trocar a senha</h2><input type="text" autocomplete="username" value="${esc(D.nome)}" hidden>${field("atual", "chave", "Senha de agora", 'type="password" autocomplete="current-password" required')}${newPassword("Senha nova")}
      <p class="tip-text">Os outros aparelhos vão pedir a senha nova.</p><p class="error" role="alert"></p><button class="btn pri" type="submit">${ic("certo")}Salvar</button></form>`;
    notices(devices.some((a) => a.este && a.avisos));
    for (const b of screen.querySelectorAll("[data-app]")) b.addEventListener("click", () => toApp(b.dataset.app));
    if (NO_APP) clock();
    formEl(screen.querySelector("form"), async (v) => {
      equal(v);
      await askFor("conta/senha", { atual: v.atual, nova: v.senha });
      await SCREEN_LIST.conta();
      notice("Senha trocada");
    });
    screen.querySelector("[data-sair]").addEventListener("click", async () => {
      await askFor("sair", {});
      if (NO_APP) await toApp("saiu");
      location.replace(`${D.raiz}/entrar`);
    });
    for (const b of screen.querySelectorAll("[data-tirar]")) b.addEventListener("click", async () => {
      await askFor("conta/desconectar", { id: b.dataset.tirar });
      await SCREEN_LIST.conta();
      notice("Aparelho desconectado");
    });
  },
  /** O botão de um aviso que pede o aparelho desbloqueado: a pessoa confirma aqui. */
  responder() {
    let d = null;
    try {
      d = JSON.parse(decodeURIComponent(location.hash.slice(1)));
    } catch {
      /* aberta sem um aviso */
    }
    if (!d || !d.acao) return location.replace("/correria");
    history.replaceState(null, "", location.pathname);
    screen.innerHTML = `<h1>${esc(d.titulo || "CorrerIA")}</h1><form class="card"><p class="lead">${esc(d.texto || "")}</p><p class="error" role="alert"></p><div class="two-cols"><a class="btn" href="/correria">Cancelar</a><button class="btn pri" type="submit">${ic("certo")}${esc(d.nome || "Sim")}</button></div></form>`;
    formEl(screen.querySelector("form"), async () => {
      await askFor("avisos/tocou", { acao: String(d.acao), tag: String(d.tag || "") });
      const u = new URL(d.abre || "/correria", location.origin);
      location.replace(u.origin === location.origin ? u.pathname + u.search + u.hash : "/correria");
    });
  },
  async admin() {
    screen.classList.add("is-wide");
    screen.innerHTML = `${topEdge("ajustes", "Administrar o site")}<section class="card" id="gente"></section><section class="card" id="acervo"></section>${D.base === "site" ? '<section class="card" id="lugares"></section>' : ""}<section class="card" id="casa"></section>`;
    await Promise.all([folks(), collection(), places(), home()]);
  },
};

onOpen((place) => location.assign(place));
Promise.resolve(SCREEN_LIST[D.tela]()).catch((e) => {
  screen.innerHTML = `<h1>Não deu</h1><p>${esc(e.message)}</p><a class="btn pri" href="">Tentar de novo</a>`;
});

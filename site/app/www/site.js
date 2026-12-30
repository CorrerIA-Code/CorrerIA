/* As páginas do próprio site: entrar, criar a senha pelo convite, a conta e quem entra. */
import { NO_APP, aoApp } from "./android-app.js";
import { BLOQUEADO, PODE, aoAbrir, bloqueado, desligar, emDobro, ligar, testar } from "./receive-notices.js";

const D = JSON.parse(document.getElementById("dados").textContent);
const tela = document.getElementById("tela");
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
const campo = (id, icone, nome, extra) => `<div class="campo"><label for="${id}">${ic(icone)}${nome}</label><input id="${id}" class="inp" ${extra}></div>`;
const dia = (t) => new Date(t).toLocaleDateString("pt-BR");

async function pedir(rota, d) {
  let r;
  try {
    r = await fetch(`${D.raiz}/api/${rota}`, d ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(d) } : {});
  } catch {
    throw new Error("Sem ligação com o site. Confira a internet e tente de novo.");
  }
  const v = await r.json().catch(() => ({}));
  if (r.status === 401 && !["entrar", "conta/senha"].includes(rota)) location.href = `${D.raiz}/entrar`;
  if (!r.ok) throw new Error(v.erro || "Algo deu errado aqui. Tente de novo.");
  return v;
}

/** Um formulário: o erro aparece embaixo, e o botão espera a resposta. */
function formulario(f, fazer) {
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const b = f.querySelector("button[type=submit]"), erro = f.querySelector(".erro[role=alert]");
    erro.textContent = "";
    b.disabled = true;
    try {
      await fazer(Object.fromEntries([...f.querySelectorAll("input, select, [role=switch]")].map((i) => [i.id, i.matches("[role=switch]") ? i.getAttribute("aria-checked") === "true" : i.value])));
    } catch (x) {
      erro.textContent = x.message;
    }
    b.disabled = false;
  });
}

/** Uma chave: o nome é o que ela liga, e a frase diz o que acontece. */
const chaveDe = (id, nome, frase, ligada) => `<div class="opcao"><span><b id="${id}-n">${nome}</b><small>${frase}</small></span><button type="button" role="switch" class="sw" id="${id}" aria-labelledby="${id}-n" aria-checked="${!!ligada}"></button></div>`;
/** Uma escolha em botões: opcoes [[valor, nome, ícone]]. O valor fica num campo escondido, que avisa quando muda. */
const escolha = (id, icone, nome, opcoes, valor) => `<div class="campo"><label id="${id}-n">${ic(icone)}${nome}</label><div class="escolhas" role="group" aria-labelledby="${id}-n">${opcoes.map(([v, n, i]) => `<button type="button" class="esc" data-valor="${v}" aria-pressed="${v === valor}">${ic(i)}<span>${n}</span></button>`).join("")}</div><input type="hidden" id="${id}" value="${valor}"></div>`;
document.addEventListener("click", (e) => {
  const o = e.target.closest(".esc");
  if (o) {
    for (const b of o.parentElement.children) b.setAttribute("aria-pressed", String(b === o));
    const i = o.closest(".campo").querySelector("input");
    i.value = o.dataset.valor;
    i.dispatchEvent(new Event("change", { bubbles: true }));
  }
  const c = e.target.closest("[role=switch]");
  if (c) c.setAttribute("aria-checked", String(c.getAttribute("aria-checked") !== "true"));
});

/** Os campos da ligação com o Home Assistant, com os passos do token: no primeiro acesso e em Administrar o site. */
const ligacao = (endereco) => `${campo("endereco", "casa", "Endereço do Home Assistant", `type="text" inputmode="url" autocapitalize="none" autocomplete="off" spellcheck="false" maxlength="200" required value="${esc(endereco)}"`)}
  <p class="dica">Em casa, use o número, como http://192.168.1.10:8123. De um servidor alugado, use o endereço de fora.</p>
  ${campo("token", "chave", "Token", 'type="password" autocomplete="off" maxlength="1000" required')}
  <ol class="passos"><li>No Home Assistant, entre com uma pessoa que administra.</li><li>Abra o seu perfil e a aba <b>Segurança</b>.</li><li>Em <b>Tokens de acesso de longa duração</b>, toque em <b>Criar token</b>.</li><li>Copie o token e cole aqui.</li></ol>
  <p class="erro" role="alert"></p>`;

const novaSenha = (nome) => `${campo("senha", "chave", nome, `type="password" autocomplete="new-password" minlength="${esc(D.senha)}" maxlength="200" required`)}
  <p class="dica">Pelo menos ${esc(D.senha)} letras ou números. Uma frase é fácil de lembrar.</p>${campo("repete", "chave", "Repita a senha", 'type="password" autocomplete="new-password" maxlength="200" required')}`;
const iguais = (v) => {
  if (v.senha !== v.repete) throw new Error("As duas senhas estão diferentes.");
};
const alto = (icone, titulo) => `<header class="alto"><a class="redondo" href="/correria" aria-label="Voltar" title="Voltar">${ic("voltar")}</a><h1>${ic(icone)}${titulo}</h1></header>`;

function aviso(t) {
  document.querySelector(".toast")?.remove();
  const d = document.createElement("div");
  d.className = "toast";
  d.setAttribute("role", "status");
  d.textContent = t;
  document.body.append(d);
  setTimeout(() => d.remove(), 4000);
}

/** Uma caixa logo embaixo da linha da pessoa; uma de cada vez. */
function abreEmbaixo(li, html) {
  tela.querySelector(".convite")?.remove();
  const d = document.createElement("div");
  d.className = "convite";
  d.innerHTML = html;
  li.after(d);
  return d;
}

/** Administrar o site: quem entra. As pessoas do Home Assistant já vêm na lista; as outras se cadastram aqui. */
async function gente(abrir = "") {
  const { pessoas } = await pedir("pessoas"), onde = tela.querySelector("#gente");
  const como = (p) => [p.saiu ? "Não está mais no Home Assistant" : p.eu ? "Você" : p.entra ? (p.aparelhos ? `Entra no site · ${p.aparelhos} ${p.aparelhos === 1 ? "aparelho" : "aparelhos"}` : "Entra no site") : p.convite ? "Convite enviado" : "Sem acesso", p.admin && "Administra", p.daqui && D.base === "ha" && "Só do site"].filter(Boolean).join(" · ");
  onde.innerHTML = `<h2>${ic("pessoas")}Quem entra no site</h2><p class="lead">Cada pessoa cria a própria senha pelo convite. ${D.base === "site" ? "Quem está aqui aparece também no CronologIA." : "Quem não está no Home Assistant se cadastra aqui."}</p>
    <ul class="linhas">${pessoas.map((p) => `<li data-login="${esc(p.login)}"><span class="nome"><b>${esc(p.nome)}</b><small>${como(p)}</small></span><span class="lado">${p.eu || p.saiu ? "" : `<button class="btn mini" data-convidar>${ic("link")}${p.entra ? "Nova senha" : "Convidar"}</button>`}${p.daqui ? `<button class="btn mini" data-editar>${ic("lapis")}Editar</button>` : p.entra && !p.eu ? `<button class="btn mini perigo" data-tirar>${ic("tirar")}Tirar</button>` : ""}</span></li>`).join("")}</ul>
    <button class="btn nova" data-nova>${ic("mais")}Adicionar pessoa</button>`;
  /** A janelinha de cadastrar ou de editar, embaixo da linha. */
  const ficha = (li, p) => {
    const d = abreEmbaixo(li, `<form>${campo("nome", "pessoa", "Nome", `type="text" autocomplete="off" autocapitalize="words" maxlength="60" required value="${esc(p.nome)}"`)}${chaveDe("admin", "Administrar o site", "Convida pessoas, muda o que está nesta tela e administra os módulos.", p.admin)}
      <p class="erro" role="alert"></p><div class="dois${p.login ? " apaga" : ""}">${p.login ? (p.eu ? "" : `<button type="button" class="btn perigo" data-apagar>${ic("tirar")}Apagar</button>`) : '<button type="button" class="btn" data-nao>Cancelar</button>'}<button class="btn pri" type="submit">${ic("certo")}Salvar</button></div></form>`);
    const nova = onde.querySelector("[data-nova]");
    nova.hidden = !p.login; // cadastrando, a janelinha já tem o seu Salvar
    d.querySelector("[data-nao]")?.addEventListener("click", () => (d.remove(), (nova.hidden = false)));
    d.querySelector("[data-apagar]")?.addEventListener("click", () => tirar(li, p, "pessoas/apagar"));
    formulario(d.querySelector("form"), async (v) => {
      const { login } = await pedir("pessoas/cadastrar", { login: p.login, nome: v.nome, admin: v.admin });
      await gente(p.login ? "" : login); // quem acabou de entrar na lista já ganha o convite
      aviso("Pessoa salva");
    });
    return d;
  };
  const tirar = (li, p, rota) => {
    const d = abreEmbaixo(li, `<p>Tirar o acesso de ${esc(p.nome)}? A senha e os aparelhos dessa pessoa saem do site.</p><div class="dois"><button class="btn" data-nao>Cancelar</button><button class="btn perigo" data-sim>${ic("tirar")}${p.daqui ? "Apagar" : "Tirar"}</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await pedir(rota, { login: p.login });
      await gente();
      aviso(p.daqui ? "Pessoa apagada" : "Acesso tirado");
    });
  };
  const convidar = async (li, p) => {
    const { convite } = await pedir("pessoas/convidar", { login: p.login });
    p.convite = true;
    li.querySelector("small").textContent = como(p);
    const d = abreEmbaixo(li, `<p>Mande este endereço para ${esc(p.nome)}. Ele vale 2 dias e serve uma vez.</p><input class="inp" readonly aria-label="Endereço do convite" value="${esc(convite)}"><button class="btn pri">${ic("copiar")}Copiar</button>`);
    d.querySelector("button").addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(convite);
        aviso("Convite copiado");
      } catch {
        d.querySelector("input").select();
      }
    });
  };
  for (const li of onde.querySelectorAll("[data-login]")) {
    const p = pessoas.find((x) => x.login === li.dataset.login);
    li.querySelector("[data-convidar]")?.addEventListener("click", () => convidar(li, p));
    li.querySelector("[data-editar]")?.addEventListener("click", () => ficha(li, p));
    li.querySelector("[data-tirar]")?.addEventListener("click", () => tirar(li, p, "pessoas/tirar"));
    if (p.login === abrir) await convidar(li, p);
  }
  onde.querySelector("[data-nova]").addEventListener("click", () => ficha(onde.querySelector(".linhas"), { nome: "", login: "", admin: false }));
}

/** Administrar o site: as listas de tarefas e as agendas guardadas aqui. */
async function acervo() {
  const { itens, trazer } = await pedir("acervo"), onde = tela.querySelector("#acervo");
  const conta = (x) => (x.tipo === "lista" ? `Lista · ${x.quantos} ${x.quantos === 1 ? "item aberto" : "itens abertos"}` : `Agenda · ${x.quantos} ${x.quantos === 1 ? "compromisso" : "compromissos"}`);
  onde.innerHTML = `<h2>${ic("agenda")}Listas e agendas</h2><p class="lead">Ficam guardadas no site e aparecem nos módulos.</p>
    <ul class="linhas">${itens.map((x) => `<li data-id="${esc(x.id)}"><span class="nome"><b>${esc(x.nome)}</b><small>${conta(x)}</small></span><span class="lado"><button class="btn mini" data-editar aria-label="Editar ${esc(x.nome)}">${ic("lapis")}Editar</button></span></li>`).join("")}</ul>
    <button class="btn nova" data-nova>${ic("mais")}Nova lista ou agenda</button>${trazer ? `<button class="btn" data-trazer>${ic("baixar")}Trazer do Home Assistant</button>` : ""}`;
  const nova = onde.querySelector("[data-nova]");
  const ficha = (li, x) => {
    const d = abreEmbaixo(li, `<form>${campo("titulo", x.tipo === "agenda" ? "agenda" : "lista", "Nome", `type="text" autocomplete="off" autocapitalize="sentences" maxlength="60" required value="${esc(x.nome)}"`)}
      ${x.id ? "" : escolha("tipo", "lista", "Tipo", [["lista", "Lista", "lista"], ["agenda", "Agenda", "agenda"]], "lista")}
      <p class="erro" role="alert"></p><div class="dois${x.id ? " apaga" : ""}">${x.id ? `<button type="button" class="btn perigo" data-apagar>${ic("tirar")}Apagar</button>` : '<button type="button" class="btn" data-nao>Cancelar</button>'}<button class="btn pri" type="submit">${ic("certo")}Salvar</button></div></form>`);
    nova.hidden = !x.id;
    d.querySelector("[data-nao]")?.addEventListener("click", () => (d.remove(), (nova.hidden = false)));
    d.querySelector("[data-apagar]")?.addEventListener("click", () => apagar(li, x));
    formulario(d.querySelector("form"), async (v) => {
      await pedir("acervo/salvar", { id: x.id, tipo: v.tipo, nome: v.titulo });
      await acervo();
      aviso((x.tipo || v.tipo) === "agenda" ? "Agenda salva" : "Lista salva");
    });
  };
  const apagar = (li, x) => {
    const d = abreEmbaixo(li, `<p>Apagar ${x.tipo === "agenda" ? "a agenda" : "a lista"} ${esc(x.nome)}? Tudo o que está nela é apagado também, e não volta.</p><div class="dois"><button class="btn" data-nao>Cancelar</button><button class="btn perigo" data-sim>${ic("tirar")}Apagar</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await pedir("acervo/apagar", { id: x.id });
      await acervo();
      aviso(x.tipo === "agenda" ? "Agenda apagada" : "Lista apagada");
    });
  };
  for (const li of onde.querySelectorAll("[data-id]")) li.querySelector("[data-editar]").addEventListener("click", () => ficha(li, itens.find((x) => x.id === li.dataset.id)));
  nova.addEventListener("click", () => ficha(onde.querySelector(".linhas"), { nome: "" }));
  onde.querySelector("[data-trazer]")?.addEventListener("click", (e) => escolherDoHA(e.currentTarget));
}

/** As listas e as agendas do Home Assistant, para escolher quais ficam também no site. */
async function escolherDoHA(botao) {
  const d = abreEmbaixo(botao, '<p class="lead">Procurando as listas e as agendas…</p>');
  try {
    const { itens } = await pedir("acervo/trazer"), novas = itens.filter((x) => !x.ja);
    if (!novas.length) {
      d.innerHTML = `<p>${itens.length ? "Tudo o que está no Home Assistant já está no site." : "Nenhuma lista nem agenda no Home Assistant."}</p><button class="btn" data-nao>Fechar</button>`;
      return void d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    }
    d.innerHTML = `<form><p>Escolha o que copiar para o site. No Home Assistant, nada muda.</p><ul class="linhas marca">${novas.map((x) => `<li><button type="button" role="checkbox" aria-checked="true" data-id="${esc(x.id)}"><i>${ic("certo")}</i><span class="nome"><b>${esc(x.nome)}</b><small>${x.tipo === "lista" ? "Lista" : "Agenda"}</small></span></button></li>`).join("")}</ul>
      <p class="erro" role="alert"></p><div class="dois"><button type="button" class="btn" data-nao>Cancelar</button><button class="btn pri" type="submit">${ic("baixar")}Trazer</button></div></form>`;
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    for (const b of d.querySelectorAll("[role=checkbox]")) b.addEventListener("click", () => b.setAttribute("aria-checked", String(b.getAttribute("aria-checked") !== "true")));
    formulario(d.querySelector("form"), async () => {
      const ids = [...d.querySelectorAll("[aria-checked=true]")].map((b) => b.dataset.id);
      if (!ids.length) throw new Error("Escolha ao menos uma.");
      const { trazidas, faltou } = await pedir("acervo/trazer", { ids });
      if (trazidas.length) await acervo();
      if (!faltou.length) return aviso(trazidas.length === 1 ? `${trazidas[0]} está no site` : `${trazidas.length} trazidas para o site`);
      const frase = `Não deu para trazer: ${faltou.join(", ")}. Tente de novo.`;
      if (!trazidas.length) throw new Error(frase);
      aviso(frase);
    });
  } catch (e) {
    d.innerHTML = `<p class="erro">${esc(e.message)}</p><button class="btn" data-nao>Fechar</button>`;
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
  }
}

/** Administrar o site, com a base nele: onde fica a casa, os outros lugares e de onde vem a previsão do tempo. */
async function lugares() {
  const onde = tela.querySelector("#lugares");
  if (!onde) return;
  const { lugares: lista, raios, celulares, tempo } = await pedir("lugares"), casa = lista.find((x) => x.id === "zone.home"), outros = lista.filter((x) => x !== casa);
  const perto = (m) => (m >= 1000 ? `${m / 1000} km` : `${m} m`), f = tempo.fontes.find((x) => x.id === tempo.fonte);
  const linha = (id, nome, frase, botao) => `<li data-id="${esc(id)}"><span class="nome"><b>${esc(nome)}</b><small>${frase}</small></span><span class="lado"><button class="btn mini" data-editar aria-label="${botao[1]} ${esc(nome)}">${ic(botao[0])}${botao[1]}</button></span></li>`;
  const doTempo = !casa ? "Primeiro, diga onde fica a casa" : tempo.agora ? `${String(tempo.agora.temp).replace(".", ",")} °C agora${tempo.dias > 1 ? `, com ${tempo.dias} dias de previsão` : ""}` : tempo.erro ? esc(tempo.erro) : "Buscando a previsão…";
  onde.innerHTML = `<h2>${ic("lugar")}Lugares e tempo</h2><p class="lead">Com o lugar da casa, a previsão do tempo aparece nos módulos.</p>
    <ul class="linhas">${linha("zone.home", "Casa", casa ? esc(casa.onde) : "Diga onde ela fica", casa ? ["lapis", "Editar"] : ["mais", "Escolher"])}${outros.map((x) => linha(x.id, x.nome, `${esc(x.onde)} · ${perto(x.raio)}`, ["lapis", "Editar"])).join("")}
    ${linha("tempo", "Previsão do tempo", casa ? `${doTempo} · <a class="site" href="${f.site}" target="_blank" rel="noopener">${f.nome}</a>` : doTempo, ["ajustes", "Mudar"])}</ul>
    ${celulares || outros.length ? `<button class="btn nova" data-nova>${ic("mais")}Novo lugar</button>` : ""}`;
  const nova = onde.querySelector("[data-nova]"), volta = () => nova && (nova.hidden = false);

  const ficha = (li, x) => {
    const daCasa = x.id === "zone.home", apaga = x.id && !daCasa;
    let ponto = x.lat === undefined ? null : { lat: x.lat, lon: x.lon, onde: x.onde };
    const d = abreEmbaixo(li, `<form>${daCasa ? "" : campo("titulo", "lugar", "Nome", `type="text" autocomplete="off" autocapitalize="sentences" maxlength="60" required value="${esc(x.nome || "")}"`)}
      ${campo("cidade", "busca", "Cidade ou números do mapa", `type="text" autocomplete="off" maxlength="300" value="${esc(x.onde || "")}"`)}
      <div class="dois" data-achar><button type="button" class="btn" data-aqui>${ic("mira")}Onde estou</button><button type="button" class="btn" data-procurar>${ic("busca")}Procurar</button></div>
      <div data-achados role="group" aria-label="Lugares encontrados"></div>
      ${daCasa && !celulares ? "" : escolha("raio", "raio", "Distância que conta como chegada", raios.map((m) => [String(m), perto(m), "raio"]), String(x.raio || raios[0]))}
      <p class="erro" role="alert"></p><div class="dois${apaga ? " apaga" : ""}">${apaga ? `<button type="button" class="btn perigo" data-apagar>${ic("tirar")}Apagar</button>` : '<button type="button" class="btn" data-nao>Cancelar</button>'}<button class="btn pri" type="submit">${ic("certo")}Salvar</button></div></form>`);
    if (nova) nova.hidden = !x.id;
    const cidade = d.querySelector("#cidade"), erro = d.querySelector(".erro"), achados = d.querySelector("[data-achados]");
    const escolher = (p) => {
      ponto = { lat: p.lat, lon: p.lon, onde: p.nome };
      cidade.value = p.nome;
    };
    const procurar = async () => {
      erro.textContent = "";
      achados.innerHTML = "";
      const { achados: l } = await pedir("lugares/procurar", { texto: cidade.value });
      if (!l.length) throw new Error("Nenhuma cidade encontrada. Confira o nome.");
      escolher(l[0]);
      if (l.length < 2) return;
      achados.innerHTML = l.map((p, i) => `<button type="button" class="esc" data-valor="${i}" aria-pressed="${!i}"><span>${esc(p.nome)}</span></button>`).join("");
      for (const b of achados.children) {
        b.addEventListener("click", () => {
          for (const o of achados.children) o.setAttribute("aria-pressed", String(o === b));
          escolher(l[Number(b.dataset.valor)]);
        });
      }
    };
    const ocupa = (b, fazer) => b.addEventListener("click", async () => {
      b.disabled = true;
      await fazer().catch((e) => (erro.textContent = e.message));
      b.disabled = false;
    });
    cidade.addEventListener("input", () => {
      ponto = null; // o nome escrito só vale depois de procurado
      achados.innerHTML = "";
    });
    ocupa(d.querySelector("[data-procurar]"), procurar);
    ocupa(d.querySelector("[data-aqui]"), async () => {
      erro.textContent = "";
      achados.innerHTML = "";
      const { coords: c } = await new Promise((ok, falhou) => {
        if (!navigator.geolocation) return falhou();
        return navigator.geolocation.getCurrentPosition(ok, falhou, { enableHighAccuracy: true, timeout: 20000 });
      }).catch(() => {
        throw new Error("Este aparelho não disse onde está. Permita a localização para o site ou escreva a cidade.");
      });
      escolher({ nome: `${c.latitude.toFixed(4)}, ${c.longitude.toFixed(4)}`, lat: c.latitude, lon: c.longitude });
    });
    d.querySelector("[data-nao]")?.addEventListener("click", () => (d.remove(), volta()));
    d.querySelector("[data-apagar]")?.addEventListener("click", () => apagar(li, x));
    formulario(d.querySelector("form"), async (v) => {
      if (!ponto) {
        await procurar();
        if (achados.children.length) throw new Error("Escolha o lugar na lista e toque em Salvar.");
      }
      await pedir("lugares/salvar", { id: x.id, nome: v.titulo, onde: ponto.onde, lat: ponto.lat, lon: ponto.lon, raio: Number(v.raio || x.raio || raios[0]) });
      await lugares();
      aviso("Lugar salvo");
      if (daCasa) setTimeout(() => lugares().catch(() => {}), 4000); // a previsão chega logo depois
    });
  };

  const apagar = (li, x) => {
    const d = abreEmbaixo(li, `<p>Apagar ${esc(x.nome)}? Os avisos de chegada deste lugar param.</p><div class="dois"><button class="btn" data-nao>Cancelar</button><button class="btn perigo" data-sim>${ic("tirar")}Apagar</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await pedir("lugares/apagar", { id: x.id });
      await lugares();
      aviso("Lugar apagado");
    });
  };

  const fonte = (li) => {
    const d = abreEmbaixo(li, `<form>${escolha("fonte", "nuvem", "De onde vem a previsão", tempo.fontes.map((x) => [x.id, x.nome, "nuvem"]), tempo.fonte)}<div data-chave></div>
      <p class="erro" role="alert"></p><div class="dois"><button type="button" class="btn" data-nao>Cancelar</button><button class="btn pri" type="submit">${ic("certo")}Salvar e testar</button></div></form>`);
    const chave = d.querySelector("[data-chave]"), qual = d.querySelector("#fonte");
    const DIAS = { "open-meteo": "Grátis e sem chave, com 7 dias de previsão.", openweather: "Grátis com uma chave, com 5 dias de previsão.", weatherapi: "Grátis com uma chave, com 3 dias de previsão." };
    const mostra = () => {
      const x = tempo.fontes.find((y) => y.id === qual.value);
      chave.innerHTML = `<p class="dica">${DIAS[x.id]}</p>${x.chaves ? `${campo("chave", "chave", "Chave", `type="password" autocomplete="off" maxlength="100" ${x.chave ? `placeholder="${esc(x.chave)}"` : "required"}`)}
        <ol class="passos"><li>Crie uma conta no <a class="site" href="${x.site}" target="_blank" rel="noopener">${x.nome}</a>.</li><li>Abra <a class="site" href="${x.chaves}" target="_blank" rel="noopener">a página das chaves</a>.</li><li>Copie a chave e cole aqui.</li></ol>` : ""}`;
    };
    mostra();
    qual.addEventListener("change", mostra);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    formulario(d.querySelector("form"), async (v) => {
      await pedir("tempo/escolher", { fonte: v.fonte, chave: v.chave });
      await lugares();
      aviso("Previsão do tempo salva");
    });
  };

  for (const li of onde.querySelectorAll("[data-id]")) {
    const { id } = li.dataset;
    li.querySelector("[data-editar]").addEventListener("click", () => (volta(), id === "tempo" ? fonte(li) : ficha(li, lista.find((x) => x.id === id) || { id: "zone.home" })));
  }
  nova?.addEventListener("click", () => ficha(onde.querySelector(".linhas"), {}));
}

/** Administrar o site: a ligação com o Home Assistant, testada na hora. Com a base no site, ele traz só os aparelhos. */
async function casa() {
  const doSite = D.base === "site", onde = tela.querySelector("#casa");
  const titulo = doSite ? `<h2>${ic("luz")}Aparelhos da casa</h2><p class="lead">As luzes, as portas, os sensores e o medidor de luz que estão no Home Assistant. As pessoas, as listas e as agendas continuam no site.</p>` : `<h2>${ic("casa")}Home Assistant</h2>`;
  onde.innerHTML = `${titulo}<p class="lead">Conferindo a ligação…</p>`;
  const { endereco, erro } = await pedir("casa");
  onde.innerHTML = `${titulo}${erro ? `<p class="erro">${esc(erro)}</p>` : `${endereco ? `<p class="lead">Ligado em ${esc(endereco)}</p>` : ""}`}<div class="${doSite && endereco ? "dois apaga" : ""}">${doSite && endereco ? `<button class="btn perigo" data-desligar>${ic("tirar")}Desligar</button>` : ""}<button class="btn" data-mudar>${ic("link")}${!endereco ? "Ligar ao Home Assistant" : doSite ? "Mudar" : "Mudar a ligação"}</button></div>`;
  onde.querySelector("[data-desligar]")?.addEventListener("click", (e) => {
    const d = abreEmbaixo(e.target.closest("div"), `<p>Desligar os aparelhos do site? Para ligar de novo, você vai colar o token outra vez.</p><div class="dois"><button class="btn" data-nao>Cancelar</button><button class="btn perigo" data-sim>${ic("tirar")}Desligar</button></div>`);
    d.querySelector("[data-nao]").addEventListener("click", () => d.remove());
    d.querySelector("[data-sim]").addEventListener("click", async () => {
      await pedir("casa/desligar", {});
      await casa();
      aviso("Aparelhos desligados do site");
    });
  });
  const mudar = () => {
    onde.innerHTML = `${titulo}<form>${erro ? `<p class="erro">${esc(erro)}</p>` : ""}${ligacao(endereco)}<div class="dois apaga"><button type="button" class="btn" data-nao>Cancelar</button><button class="btn pri" type="submit">${ic("certo")}Salvar e testar</button></div></form>`;
    onde.querySelector("[data-nao]").addEventListener("click", casa);
    formulario(onde.querySelector("form"), async (v) => {
      await pedir("casa/ligar", { endereco: v.endereco, token: v.token });
      aviso("Home Assistant ligado");
      await Promise.all([gente(), casa()]);
    });
  };
  onde.querySelector("[data-mudar]").addEventListener("click", mudar);
}

/** A sua conta: os avisos dos apps neste aparelho. */
function avisos(ligados) {
  const onde = tela.querySelector("#avisos"), erro = (t) => (t ? `<p class="erro" role="alert">${esc(t)}</p>` : "");
  const desenha = (on, falhou = "") => {
    const computador = !/Android|iPhone|iPad/.test(navigator.userAgent);
    onde.innerHTML = `<h2>${ic("sino")}Avisos neste aparelho</h2>${!PODE ? `<p class="lead">${isSecureContext ? "Este navegador não recebe avisos. Use o Chrome, o Edge ou o Firefox." : "Os avisos só funcionam pelo endereço que começa com https."}</p>`
      : `${chaveDe("receber", "Receber avisos", `Os lembretes e os avisos dos módulos aparecem aqui, mesmo com o site fechado.${computador ? " O navegador precisa estar aberto." : ""}`, on)}${erro(falhou || (!on && bloqueado() ? BLOQUEADO : ""))}${on ? `<button class="btn" data-testar>${ic("sino")}Testar</button>` : ""}`}`;
    onde.querySelector("#receber")?.addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      try {
        await (on ? desligar() : ligar());
        await TELAS.conta();
        aviso(on ? "Avisos desligados neste aparelho" : "Avisos ligados neste aparelho");
      } catch (x) {
        desenha(on, x.message);
      }
    });
    onde.querySelector("[data-testar]")?.addEventListener("click", async (e) => {
      e.currentTarget.disabled = true;
      try {
        await testar();
        aviso("Aviso de teste enviado");
      } catch (x) {
        return desenha(on, x.message);
      }
      desenha(on);
    });
  };
  desenha(ligados);
  if (ligados) emDobro(D.base).then((sim) => sim && onde.insertAdjacentHTML("beforeend", '<p class="dica">O aplicativo do Home Assistant deste celular também mostra os avisos dos módulos. Para não chegarem duas vezes, desligue os avisos em um dos dois.</p>'));
}

/** O cartão do relógio, no aplicativo que fala com ele (um de antes não responde, e o cartão não aparece). O celular leva ao relógio o endereço do
 *  site e um código que vale uma vez; o relógio troca o código por uma chave só dele e aparece nos aparelhos. */
async function relogio() {
  if (!(await aoApp("relogio")).fala || tela.querySelector("#relogio")) return;
  tela.querySelector("#celular")?.insertAdjacentHTML("afterend", `<section class="card" id="relogio"><h2>${ic("relogio")}Relógio</h2><p class="lead">O dia, a lista de compras e as perguntas no pulso. Instale e abra o CorrerIA no relógio antes de ligar.</p>
    <p class="erro" role="alert"></p><button class="btn" data-ligar>${ic("link")}Ligar o relógio</button></section>`);
  const erro = tela.querySelector("#relogio .erro");
  tela.querySelector("[data-ligar]")?.addEventListener("click", async ({ currentTarget: b }) => {
    const dela = async () => (await pedir("conta")).aparelhos.filter((a) => a.so === "relogio").map((a) => a.id);
    b.disabled = true;
    erro.textContent = "";
    try {
      const antes = await dela(), { codigo } = await pedir("conta/relogio", {});
      await aoApp("relogio", { codigo });
      for (const fim = Date.now() + 30000; !(await dela()).some((id) => !antes.includes(id)); await new Promise((ok) => setTimeout(ok, 1500))) if (Date.now() > fim) throw new Error("O relógio não respondeu. Abra o CorrerIA nele e tente de novo.");
      await TELAS.conta();
      aviso("Relógio ligado");
    } catch (x) {
      erro.textContent = x.message;
      b.disabled = false;
    }
  });
}

const TELAS = {
  entrar() {
    tela.innerHTML = `<img class="marca" src="${esc(D.raiz)}/icon.svg" alt="" width="64" height="64"><h1>CorrerIA</h1>
      <form class="card">${campo("nome", "pessoa", "Nome", 'type="text" autocomplete="username" autocapitalize="words" spellcheck="false" maxlength="60" required')}
      ${campo("senha", "chave", "Senha", 'type="password" autocomplete="current-password" maxlength="200" required')}
      <p class="erro" role="alert"></p><button class="btn pri" type="submit">${ic("entrar")}Entrar</button></form>
      <p class="dica centro">${D.comeco ? "É o primeiro acesso? Rode <b>docker compose logs site</b> no computador do site e abra o endereço que aparece." : "Esqueceu a senha? Peça um convite novo a quem administra o site."}</p>
      ${D.demo ? '<p class="dica centro">Para conhecer os módulos numa casa inventada, entre com o nome <b>demo</b> e a senha <b>1234</b>.</p>' : ""}`;
    formulario(tela.querySelector("form"), async (v) => {
      await pedir("entrar", v);
      location.replace(encodeURI(decodeURI(D.voltar)));
    });
  },
  convite() {
    tela.innerHTML = `<img class="marca" src="${esc(D.raiz)}/icon.svg" alt="" width="64" height="64"><h1>${D.nome ? `Olá, ${esc(D.nome)}` : "O primeiro acesso"}</h1>
      <form class="card">${D.quem ? `<div class="campo"><label for="login">${ic("pessoas")}Quem é você</label><select id="login" class="inp" required><option value="">Escolha</option>${D.quem.map((p) => `<option value="${esc(p.id)}">${esc(p.nome)}</option>`).join("")}</select></div>` : ""}
      ${campo("nome", "pessoa", "Nome para entrar", `type="text" autocomplete="username" maxlength="60" required value="${esc(D.nome)}"`)}${novaSenha("Crie a sua senha")}
      <p class="erro" role="alert"></p><button class="btn pri" type="submit">${ic("certo")}Criar e entrar</button></form>`;
    const s = tela.querySelector("select");
    if (s) s.addEventListener("change", () => (tela.querySelector("#nome").value = s.value ? s.selectedOptions[0].textContent : ""));
    formulario(tela.querySelector("form"), async (v) => {
      iguais(v);
      await pedir("convite", { chave: D.chave, login: v.login, nome: v.nome, senha: v.senha });
      location.replace("/correria");
    });
  },
  comecar() {
    tela.innerHTML = `<img class="marca" src="${esc(D.raiz)}/icon.svg" alt="" width="64" height="64"><h1>O primeiro acesso</h1>
      <form class="card">${escolha("base", "casa", "Onde ficam as pessoas, as listas e as agendas", [["site", "Neste site", "site"], ["ha", "Home Assistant", "casa"]], D.endereco ? "ha" : "site")}<div id="resto"></div></form>`;
    const base = tela.querySelector("#base"), resto = tela.querySelector("#resto");
    const mostrar = () => {
      resto.innerHTML = base.value === "site"
        ? `<p class="lead">Você cadastra tudo aqui. As luzes, as portas e o medidor de luz do Home Assistant podem ser ligados depois.</p>${campo("nome", "pessoa", "O seu nome", 'type="text" autocomplete="username" autocapitalize="words" maxlength="60" required')}${novaSenha("Crie a sua senha")}
          <p class="erro" role="alert"></p><button class="btn pri" type="submit">${ic("certo")}Criar e entrar</button>`
        : `${D.endereco ? '<p class="erro">O Home Assistant não respondeu. Confira o endereço e o token.</p>' : '<p class="lead">As pessoas, as listas, as agendas, a localização e os avisos vêm do Home Assistant.</p>'}${ligacao(D.endereco || "")}<button class="btn pri" type="submit">${ic("certo")}Salvar e testar</button>`;
    };
    mostrar();
    base.addEventListener("change", mostrar);
    formulario(tela.querySelector("form"), async (v) => {
      if (v.base === "site") {
        iguais(v);
        await pedir("comecar", { chave: D.chave, nome: v.nome, senha: v.senha });
        return location.replace("/correria/admin"); // ainda não há listas nem agendas
      }
      await pedir("ligar", { chave: D.chave, endereco: v.endereco, token: v.token });
      location.reload(); // o mesmo endereço agora pergunta quem é a pessoa
    });
  },
  "sem-convite"() {
    tela.innerHTML = `<h1>Este convite não vale mais</h1><p>Cada convite serve uma vez, por 2 dias. Peça outro a quem administra o site.</p><a class="btn" href="${D.raiz}/entrar">${ic("entrar")}Já tenho senha</a>`;
  },
  "sem-casa"() {
    tela.innerHTML = '<h1>O Home Assistant não respondeu</h1><p>O site precisa dele para saber quem é da casa. Confira se ele está ligado.</p><a class="btn pri" href="">Tentar de novo</a>';
  },
  demo() {
    tela.classList.add("larga");
    tela.innerHTML = `${alto("pessoa", "Casa demo")}<section class="card"><p class="lead">Aqui tudo é inventado: as pessoas, as contas e as compras. Mexa à vontade: nada é guardado, e o que você muda some ao recarregar.</p>
      <button class="btn perigo" data-sair>${ic("sair")}Sair da casa demo</button></section>`;
    tela.querySelector("[data-sair]").addEventListener("click", async () => {
      await pedir("sair", {});
      location.replace(`${D.raiz}/entrar`);
    });
  },
  async conta() {
    tela.classList.add("larga");
    const { aparelhos } = await pedir("conta");
    tela.innerHTML = `${alto("pessoa", esc(D.nome))}
      ${D.admin ? `<section class="card"><h2>${ic("ajustes")}Administrar o site</h2><p class="lead">Quem entra, as listas, as agendas e a ligação com o Home Assistant.</p><a class="btn" href="/correria/admin">${ic("ajustes")}Administrar</a></section>` : ""}
      <section class="card" id="avisos"></section>
      ${NO_APP ? `<section class="card" id="celular"><h2>${ic("aparelho")}Este celular</h2><p class="lead">Os módulos podem usar a bateria, o despertador e a localização deste celular.</p><button class="btn" data-app="escolher">${ic("ajustes")}Escolher o que os módulos usam</button><button class="btn" data-app="endereco">${ic("link")}Trocar o endereço do site</button></section>` : ""}
      <section class="card"><h2>${ic("aparelho")}Aparelhos conectados</h2><ul class="linhas">${aparelhos.sort((a, b) => b.este - a.este || b.vista - a.vista).map((a) => `<li><span class="nome"><b>${esc(a.aparelho || "Navegador")}</b><small>${a.este ? "Este aparelho" : `Desde ${dia(a.desde)}`}${a.avisos ? " · Recebe avisos" : ""}</small></span>${a.este ? "" : `<button class="btn mini perigo" data-tirar="${esc(a.id)}">${ic("sair")}Desconectar</button>`}</li>`).join("")}</ul>
      <button class="btn perigo" data-sair>${ic("sair")}Sair deste aparelho</button></section>
      <form class="card"><h2>${ic("chave")}Trocar a senha</h2><input type="text" autocomplete="username" value="${esc(D.nome)}" hidden>${campo("atual", "chave", "Senha de agora", 'type="password" autocomplete="current-password" required')}${novaSenha("Senha nova")}
      <p class="dica">Os outros aparelhos vão pedir a senha nova.</p><p class="erro" role="alert"></p><button class="btn pri" type="submit">${ic("certo")}Salvar</button></form>`;
    avisos(aparelhos.some((a) => a.este && a.avisos));
    for (const b of tela.querySelectorAll("[data-app]")) b.addEventListener("click", () => aoApp(b.dataset.app));
    if (NO_APP) relogio();
    formulario(tela.querySelector("form"), async (v) => {
      iguais(v);
      await pedir("conta/senha", { atual: v.atual, nova: v.senha });
      await TELAS.conta();
      aviso("Senha trocada");
    });
    tela.querySelector("[data-sair]").addEventListener("click", async () => {
      await pedir("sair", {});
      if (NO_APP) await aoApp("saiu");
      location.replace(`${D.raiz}/entrar`);
    });
    for (const b of tela.querySelectorAll("[data-tirar]")) b.addEventListener("click", async () => {
      await pedir("conta/desconectar", { id: b.dataset.tirar });
      await TELAS.conta();
      aviso("Aparelho desconectado");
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
    tela.innerHTML = `<h1>${esc(d.titulo || "CorrerIA")}</h1><form class="card"><p class="lead">${esc(d.texto || "")}</p><p class="erro" role="alert"></p><div class="dois"><a class="btn" href="/correria">Cancelar</a><button class="btn pri" type="submit">${ic("certo")}${esc(d.nome || "Sim")}</button></div></form>`;
    formulario(tela.querySelector("form"), async () => {
      await pedir("avisos/tocou", { acao: String(d.acao), tag: String(d.tag || "") });
      const u = new URL(d.abre || "/correria", location.origin);
      location.replace(u.origin === location.origin ? u.pathname + u.search + u.hash : "/correria");
    });
  },
  async admin() {
    tela.classList.add("larga");
    tela.innerHTML = `${alto("ajustes", "Administrar o site")}<section class="card" id="gente"></section><section class="card" id="acervo"></section>${D.base === "site" ? '<section class="card" id="lugares"></section>' : ""}<section class="card" id="casa"></section>`;
    await Promise.all([gente(), acervo(), lugares(), casa()]);
  },
};

aoAbrir((lugar) => location.assign(lugar));
Promise.resolve(TELAS[D.tela]()).catch((e) => {
  tela.innerHTML = `<h1>Não deu</h1><p>${esc(e.message)}</p><a class="btn pri" href="">Tentar de novo</a>`;
});

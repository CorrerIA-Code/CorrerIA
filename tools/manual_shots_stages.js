// As cenas que o tools/manual_shots.py arma antes de uma imagem, quando a tela só aparece depois de algo que a demonstração não faz: uma resposta da
// IA, uma chave conferida, um aviso. Nos passos: js:__stage.nome(). Tudo inventado: Ana e Beto; as respostas têm o texto que o servidor escreve.
(() => {
  const now = Date.now(), DAY = 86400000;
  const day0 = new Date(now - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const at = (days = 0, minutes = 0) => new Date(now + days * DAY - minutes * 60000 - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 19);
  const cover = (back, front, shape) => `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180"><rect width="320" height="180" fill="${back}"/><g fill="${front}">${shape}</g></svg>`)}`;
  // o estado do CorrerIA é o que a demonstração devolve: mudado aqui, continua assim quando a tela o pede de novo
  const correria = () => window.CORRERIA_TESTE, state = () => window.DEMONSTRACAO.guardado("api/estado");
  const redraw = () => { correria().S.e = window.DEMONSTRACAO.copia(state()); correria().render(); return 0; };
  /** Uma conversa do CorrerIA: cada linha é [quem, texto, o resto]. */
  const talk = (...lines) => {
    correria().S.ch.msgs = lines.map(([role, text, more], k) => ({ papel: role, texto: text, em: at(0, lines.length - k), ...more }));
    return redraw();
  };
  const CONFIRM = "\n\nToque em *Sim* para confirmar.", yes = (app) => ({ app, confirmar: true, mudanca: "m1" });

  // o que se pede a cada módulo pelo CorrerIA
  const ASKED = {
    resolvia: [["eu", "O que está atrasado?"], ["ia", "Duas tarefas estão atrasadas:\n- *Pagar conta de luz*, venceu ontem\n- *Trocar a lâmpada*, venceu há 3 dias", { app: "ResolvIA" }],
      ["eu", "Paguei a luz. Põe limpar o filtro para sábado"],
      ["ia", `Vou fazer isto:\n- Concluir *Pagar conta de luz*\n- Criar *Limpar o filtro* em Casa, para sábado${CONFIRM}`, yes("ResolvIA")]],
    cronologia: [["eu", "O que tenho amanhã?"], ["ia", "Amanhã:\n- *Dentista* às 15:00 (Ana)\n- *Pilates* às 18:30 (Ana)\n- Remédio do Beto às 20:00", { app: "CronologIA" }],
      ["eu", "Passa o dentista para sexta, no mesmo horário"], ["ia", `Vou fazer isto:\n- Mudar *Dentista* para sexta, das 15:00 às 16:00${CONFIRM}`, yes("CronologIA")]],
    memoria: [["eu", "Acha a receita do bolo de cenoura"], ["ia", "Achei no bloco *Receitas*:\n- 3 cenouras, 4 ovos e 1 xícara de óleo\n- 2 xícaras de açúcar e 2 de farinha\n- 40 minutos no forno", { app: "MemorIA" }],
      ["eu", "Põe os ingredientes na lista"], ["ia", "Feito! Foram para a lista de compras:\n- Cenoura\n- Ovos\n- Óleo\n- Farinha\n\nO açúcar já estava lá.", { app: "MemorIA" }]],
    gerencia: [["eu", "Quanto gastei com mercado este mês?"], ["ia", "Neste mês foram *R$ 612,30* em Mercado, em 7 compras. A maior foi de R$ 184,90, no dia 3.", { app: "GerencIA" }],
      ["eu", "Lança 45,90 de mercado no cartão do Banco Azul"], ["ia", `Vou fazer isto:\n- Lançar R$ 45,90 de Mercado hoje, no cartão do Banco Azul${CONFIRM}`, yes("GerencIA")]],
    inventaria: [["eu", "Com quem está a furadeira?"], ["ia", "A *Furadeira* está emprestada para a Carla desde 12/12/2026. O lugar dela é a Lavanderia.", { app: "InventarIA" }],
      ["eu", "Ela devolveu. E cadastra uma batedeira na cozinha, comprei hoje por 320"],
      ["ia", `Vou fazer isto:\n- Tirar o empréstimo da *Furadeira*\n- Cadastrar *Batedeira* na Cozinha, por R$ 320,00${CONFIRM}`, yes("InventarIA")]],
    economia: [["eu", "Onde o café está mais barato?"], ["ia", "O *Café torrado e moído 500 g* está mais barato no Mercado Solaris, a *R$ 14,90*. É 12% menos que a média dos últimos 60 dias.", { app: "EconomIA" }],
      ["eu", "Comprei o café, o leite e o arroz lá, deu 70 reais"], ["ia", `Vou fazer isto:\n- Anotar a compra de Café, Leite e Arroz no Mercado Solaris, por R$ 70,00${CONFIRM}`, yes("EconomIA")]],
    odisseia: [["eu", "O que dá para ver hoje nos nossos streamings?"], ["ia", "Da lista de vocês, dá para ver agora:\n- *A Grande Viagem*, filme de 2h12, no Cine Lumen\n- *Mar de Estrelas*, a Ana parou no episódio 4", { app: "OdisseIA" }],
      ["eu", "A Ana viu o episódio 4"], ["ia", "Feito! *Mar de Estrelas*: a Ana viu o episódio 4 da 1ª temporada. O próximo é o 5.", { app: "OdisseIA" }]],
  };

  window.__stage = {
    asked: (app) => talk(...ASKED[app]),
    scam: () => talk(["eu", "É golpe? «Sua encomenda foi taxada e será devolvida em 24 horas. Pague a taxa de liberação em entrega-lojaazul.exemplo.com»"],
      ["ia", "*4 sinais de golpe*\n\n- O endereço *entrega-lojaazul.exemplo.com* imita o nome da Loja Azul, mas o oficial é lojaazul.exemplo.com.\n- O site *entrega-lojaazul.exemplo.com* tem 9 dias.\n" +
        "- Tem pressa: «taxada e será devolvida em 24 horas».\n- Pede dinheiro: «Pague a taxa de liberação».\n\nNão toque no link: procure a empresa pelo app ou pelo site que você já usa."]),
    review: () => talk(["eu", "Como estamos?"],
      ["ia", "*A casa vai bem, com um ponto para cuidar: as tarefas atrasadas.*\n\n*Está bom*\n\n- *GerencIA*: sobraram R$ 1.166 no mês, 18% a mais que a média.\n- *CronologIA*: 79% das rotinas feitas e nenhum remédio esquecido na semana.\n\n" +
        "*Piorou*\n\n- *ResolvIA*: 5 tarefas atrasadas; há um mês eram 2.\n- *EconomIA*: R$ 2,20 a mais do que o menor preço nas últimas compras.\n\n*Por onde começar*: no ResolvIA, a conta de luz e a lâmpada do abajur se resolvem hoje."]),
    decision: () => talk(["eu", "Posso comprar uma TV nova de 2.500 reais?"],
      ["ia", "*Pode, mas espere o dia 5.* Hoje a compra deixaria o caixa curto para as contas do fim do mês.\n\n- *GerencIA*: há R$ 3.180 no caixa e R$ 1.420 em contas até o dia 31. O salário entra no dia 5.\n" +
        "- *InventarIA*: a TV da sala é de 2019, e a garantia já acabou.\n- *EconomIA*: a de 55 polegadas está a R$ 2.349, no menor preço dos últimos 90 dias.\n- *CronologIA*: não há viagem nem gasto grande marcado em janeiro."]),
    photo: () => talk(["eu", "Põe na agenda", { anexo: "convite.jpg", mini: cover("#f7e3c5", "#7a3b2e", '<rect x="60" y="30" width="200" height="16"/><rect x="90" y="66" width="140" height="10"/><rect x="90" y="88" width="140" height="10"/><circle cx="160" cy="138" r="22"/>') }],
      ["ia", `Achei um compromisso na foto:\n- *Aniversário do Beto*, sábado, às 16:00, no Salão Exemplo${CONFIRM}`, { ...yes("CronologIA"), arquivo: "convite.jpg" }]),
    howTo: () => talk(["eu", "Como faço para receber um aviso quando uma conta vence?"],
      ["ia", "No GerencIA:\n1. Abra *Mais › Configurações › Opções › Fluxo de caixa*.\n2. Ligue *Avisar no celular*.\n3. Escolha o horário, quantos dias antes e quem recebe.",
        { app: "GerencIA", telas: [{ app: "gerencia", nome: "GerencIA", caminho: ["Mais", "Configurações", "Opções", "Fluxo de caixa", "Avisar no celular"], href: "/app/a1b2c3d4_gerencia/ir/avisar" }] }]),
  };
  Object.assign(window.__stage, {
    /* As chaves de fora conferidas, e quem as usou hoje. */
    keys() {
      const C = state().central, used = (name, service, today, minutes) => ({ app: state().apps.find((a) => a.nome === name).app, nome: name, servico: service, hoje: today, quando: at(0, minutes) });
      C.gemini.chave = C.claude.chave = "••••m7Qa";
      C.usado = [used("EconomIA", "embeddings", 42, 18), used("GerencIA", "gerar", 12, 35), used("InventarIA", "buscar", 3, 130)];
      correria().S.chUsado = true;
      return redraw();
    },
    /* O modelo escolhido sai do ar em menos de 30 dias: o dia e o substituto são os da tabela Fim dos modelos de IA (shared/tables/ai-models.json). */
    leaving() {
      const C = state().central.chatgpt;
      C.modelos.push({ id: "gpt-4.1", nome: "GPT-4.1", preco: [2, 8] });
      Object.assign(C, { chave: "••••m7Qa", modelo: "gpt-4.1", vai_sair: "O GPT-4.1 sai do ar em 14/01/2027. No lugar entra o GPT-6 Luna." });
      return redraw();
    },
    /** As agendas e as listas de fora, no site com a base nele. */
    calendars() {
      const E = state(), pick = (...names) => ({ on: true, erro: "", itens: names.map(([name, yes, writes = true], n) => ({ id: `x${n}`, nome: name, sim: yes, grava: writes })) });
      E.google.ligado = E.emails.on = false;
      E.agendas = { disponivel: true, google_agenda: pick(["Família", true], ["Trabalho", true], ["Aniversários", false], ["Feriados", true, false]), google_tarefas: pick(["Minhas tarefas", true], ["Mercado", false]), outlook: pick() };
      Object.assign(E.outlook, { cliente: "exemplo", codigo: "HK7M2QXPD", pagina: "https://microsoft.com/devicelogin" });
      return redraw();
    },
    /** O backup só em casa, como o Casa em dia dos Gráficos e da Tela cheia o mostra. */
    backup() {
      const page = { id: "casa_em_dia", titulo: "Casa em dia", bloco: "esq_baixo", estilo: "proprio", vis: "estado", ic: "atualizar", linhas: [{ nome: "Atualizações", valor: "2", destaque: true }, { nome: "Home Assistant Core", valor: "2027.1.1" }, { nome: "MemorIA", valor: "1.153.1" },
        { nome: "Automações desligadas", valor: "nenhuma" }, { nome: "Último backup", valor: "ontem · Só em casa", tom: "atrasado", backup: { tipo: "casa", lugar: "", motivo: "" } }] };
      correria().S.ag.paginas.unshift(page);
      return redraw();
    },
    /** O álbum do Google Fotos num bloco da Tela cheia: a paisagem é desenhada aqui. */
    album() {
      const c = document.createElement("canvas"), x = c.getContext("2d"); c.width = 1200; c.height = 800;
      const sky = x.createLinearGradient(0, 0, 0, 520); [[0, "#2b4a7f"], [.55, "#e58a5c"], [1, "#ffd9a0"]].forEach(([k, color]) => sky.addColorStop(k, color));
      x.fillStyle = sky; x.fillRect(0, 0, 1200, 520); x.fillStyle = "#fff1c9"; x.beginPath(); x.arc(760, 440, 70, 0, 7); x.fill();
      const hill = (color, top, ...points) => { x.fillStyle = color; x.beginPath(); x.moveTo(0, top); points.forEach(([a, b, d, e]) => x.quadraticCurveTo(a, b, d, e)); x.lineTo(1200, 800); x.lineTo(0, 800); x.fill(); };
      hill("#54507d", 430, [180, 300, 400, 440], [560, 340, 760, 470], [980, 380, 1200, 450]); hill("#2f6f7a", 520, [600, 500, 1200, 520]);
      x.fillStyle = "rgba(255, 230, 180, .5)"; for (let i = 0; i < 26; i++) x.fillRect(700 - i * 3 + (i * 37 % 40), 530 + i * 7, 110 - i * 2, 2);
      hill("#c9a26b", 720, [400, 660, 1200, 740]); x.fillStyle = "#33262b"; [[330, 600, 1], [390, 616, .9], [440, 646, .55]].forEach(([a, b, k]) => { x.beginPath(); x.arc(a, b, 15 * k, 0, 7); x.fill(); x.fillRect(a - 14 * k, b + 17 * k, 28 * k, 92 * k); });
      const app = document.querySelector("#wall-panel").contentDocument.querySelector("cronologia-app");
      app._blocos = { ...app._blocos, nove: true, dir_meio: { foto: c.toDataURL("image/jpeg"), titulo: "Fotos", n: 1, de: 1 } };
      return 0;
    },
    youtubeKey() {
      Object.assign(state().youtube, { ligado: true, chave: "••••m7Qa", cota: { usadas: 12, limite: 100, padrao: 100, proprio: 0 } });
      return redraw();
    },
    /** O YouTube da Tela cheia com uma busca feita: os vídeos, os canais e as capas são inventados, e nada é pedido ao YouTube. */
    async youtube() {
      const D = window.DEMONSTRACAO, videos = [["Pão caseiro sem sovar", "Cozinha da Dona Inventada", "#7a3b2e", '<ellipse cx="160" cy="104" rx="104" ry="46"/>'], ["Pão de forma fofinho", "Trio Fogão a Lenha", "#1f4e5f", '<rect x="70" y="56" width="180" height="82" rx="26"/>'],
        ["Pão de queijo em 30 minutos", "Receitas do Quintal", "#5b2a86", '<circle cx="104" cy="100" r="34"/><circle cx="180" cy="82" r="30"/><circle cx="226" cy="120" r="28"/>'], ["Como fazer fermento natural", "Os Vizinhos de Cima", "#23395b", '<rect x="112" y="40" width="96" height="108" rx="14"/>']]
        .map(([title, channel, back, shape], n) => ({ id: `exemplo000${n}`, titulo: title, canal: channel, art: cover(back, "#f4d9a6", shape) }));
      state().youtube.ligado = true;
      D.le["api/youtube"] = () => ({ chave: "••••m7Qa", recentes: videos.slice(3) });
      D.le["api/youtube/buscar"] = () => ({ resultados: videos.slice(0, 3) });
      D.le["api/youtube/pedido"] = () => ({ n: 0 });
      new MutationObserver(() => document.querySelectorAll("#yt img").forEach((img) => { const v = videos.find((x) => img.src.includes(x.id)); if (v) img.src = v.art; })).observe(document.body, { childList: true, subtree: true });
      return redraw();
    },
    /** O Chrome virtual aberto: o quadro dele mostra uma página de receitas desenhada aqui, no lugar do navegador de verdade. */
    chrome() {
      const D = window.DEMONSTRACAO, on = { disponivel: true, ligado: true, rodando: true, pronto: true, minutos: 20 };
      state().youtube.ligado = true;
      Object.assign(state().chrome, on);
      D.le["api/youtube"] = () => ({ chave: "", recentes: [] });
      D.le["api/youtube/pedido"] = () => ({ n: 0 });
      D.le["api/chrome"] = D.grava["api/chrome/ligar"] = D.grava["api/chrome/tela"] = () => on;
      const recipe = `<style>*{box-sizing:border-box}body{margin:0;font:15px/1.45 Arial,sans-serif;background:#fff;color:#222}.tabs{background:#dee1e6;padding:8px 8px 0}.tab{background:#fff;border-radius:9px 9px 0 0;padding:8px 14px;width:75%;font-size:13px}
        .bar{display:flex;gap:10px;align-items:center;padding:7px 10px;border-bottom:1px solid #ddd;font-size:15px;color:#555}.url{flex:1;background:#f1f3f4;border-radius:16px;padding:6px 14px;font-size:13px}main{padding:18px}h1{font-size:24px;margin:0 0 10px}img{width:100%;border-radius:10px;display:block}li{margin:4px 0}</style>
        <div class="tabs"><div class="tab">Bolo de cenoura</div></div><div class="bar"><span>←</span><span>→</span><span>⟳</span><span class="url">receitas.exemplo.com/bolo</span><span>⋮</span></div>
        <main><h1>Bolo de cenoura</h1><img src='${cover("#f7e3c5", "#c8641b", '<path d="M50 130h220l-24-66q-86-36-172 0z"/><path fill="#5b3216" d="M74 64q86-36 172 0l6 18q-20 14-40 0t-40 2-42 0-42 2-20-4z"/>')}'><ul><li>3 cenouras</li><li>4 ovos</li><li>1 xícara de óleo</li><li>2 xícaras de açúcar</li><li>2 xícaras de farinha</li></ul></main>`;
      new MutationObserver(() => document.querySelectorAll('#yt iframe[src^="chrome/"]').forEach((frame) => { if (!frame.srcdoc) frame.srcdoc = recipe; })).observe(document.body, { childList: true, subtree: true });
      return redraw();
    },
    /** O arquivo das conversas não abriu, e o CorrerIA voltou à versão de ontem. */
    broken() {
      state().dados = { voltou: `${at(-1).slice(0, 10)}T21:40:00`, de: "das conversas" };
      return redraw();
    },
    /** O CorrerIA recém-instalado, sem nenhum módulo ligado. */
    /** O quadro Fotos na lista: a casa gravada está sem a Tela cheia, e ele só aparece com ela. */
    photoBoard() {
      const board = state().quadro.modelos.find((m) => m.tipo === "fotos");
      Object.assign(board, { disponivel: true, porque: "", fora: false });
      return redraw();
    },
    alone() {
      Object.assign(state(), { apps: [], adicionar: [] });
      correria().S.ch.msgs = [];
      return redraw();
    },
    tunnel() {
      const E = state();
      Object.assign(E.mcp, { endereco: "https://correria.casa-exemplo.com.br", url: "https://correria.casa-exemplo.com.br/mcp" });
      Object.assign(E.webhook.tunel, { ligado: true, porta: 8444, aberto: true, em: at(0, 12) });
      return redraw();
    },
    whatsapp() {
      const E = state(), public_ = "https://casa-exemplo.duckdns.org:8443";
      Object.assign(E.config, { whatsapp: true, ligado: true, numero_id: "109876543210", token: "••••9xQz", segredo: "••••a7Kd", endereco: public_, webhook: `${public_}/webhook` });
      Object.assign(E, { pronto: true, conta: { numero: "+55 11 4000-0000", nome: "Casa de Exemplo" } });
      Object.assign(E.webhook, { https: true, cert_nome: "casa-exemplo.duckdns.org", cert_confere: true, ultimo: at(0, 5), fora: { em: at(0, 5), ok: true, erro: "", via: "" } });
      E.pessoas.forEach((p, n) => (p.numero = ["5511987650001", "5521912340002"][n] || ""));
      return redraw();
    },
    openRouter() {
      Object.assign(state().central.openrouter, { chave: "••••m7Qa", hoje: { usados: 14, limite: 50, vira: "21:00" } });
      return redraw();
    },
    notebook() {
      const sent = (title, origin, days) => ({ titulo: title, origem: origin, estado: "enviado", em: at(-days, 60) });
      Object.assign(state().notebook, { cliente: "••••.com", ultimos: [sent("O contrato do aluguel, em resumo", "conversa", 9), sent("Resumo de novembro", "resumo", 28)] });
      correria().S.nbAberto = true;
      return redraw();
    },
  });

  // os três em Lit guardam o que o servidor respondeu no próprio elemento
  const lit = (tag, set) => { const el = document.querySelector(tag); set(el); el.requestUpdate(); return 0; };
  const PAGES = [["Limpar o filtro do ar", "Casa"], ["Trocar a pilha da campainha", "Casa"], ["Banho do cachorro", "Rotina"], ["Regular a bicicleta", "Ideias"]].map(([title, block], n) => ({ id: `p${n}`, titulo: title, bloco: block }));
  const withPages = (el) => { el._folhas = { tem: true, abre: "/app/a1b2c3d4_memoria/folha/", folhas: PAGES }; el._loadSheets = async () => {}; };
  Object.assign(window.__stage, {
    /** O ResolvIA com os lugares do mapa. */
    places: () => lit("resolvia-panel", (el) => {
      el._receivesArrive({ chegar: {}, lugares: [["zone.home", "Casa"], ["zone.mercado", "Mercado"], ["zone.trabalho", "Trabalho"], ["zone.escola", "Escola"]].map(([id, name]) => ({ id, nome: name })) });
      el._semLugar = [];
    }),
    /** O ResolvIA sem sinal, com o que espera a conexão. */
    offline: () => lit("resolvia-panel", (el) => {
      el._queueLater = () => {};
      el._usesQueue = () => true;
      const list = (name) => [...el._items.keys()].map((id) => el._list(id)).find((l) => l && l.name === name), home = list("Casa"), shop = list("Lista de compras");
      const added = (l, summary, date = "") => ({ tipo: "novo", lista: l.id, nomeLista: l.name, nome: summary, novo: { summary, date }, dados: {} });
      el._enqueue(added(shop, "Pilhas AA"));
      el._enqueue(added(home, "Regar as plantas da varanda", at(1).slice(0, 10)));
      el._enqueue({ tipo: "feito", lista: home.id, nomeLista: home.name, nome: "Pagar conta de luz", status: "completed", era: "needs_action" });
    }),
    /** O InventarIA lê os dados ao abrir: ele abre de novo, numa casa vazia (empty) ou com os outros módulos ligados (linked), que o manual_shots_house.js responde. */
    house(which) {
      sessionStorage.setItem("house", which);
      location.reload();
      return 0;
    },
    /** O EconomIA como numa casa, com o servidor do manual_shots_shop.js. */
    shop: () => window.__stage.house("shop"),
    /** A casa nova de cada módulo, com o Vamos começar. */
    empty(app) {
      if (app === "gerencia") {
        Object.assign(window.GERENCIA_TESTE.S.d, { investimentos: [], lancamentos: [], recorrencias: [] });
        window.GERENCIA_TESTE.render();
        return 0;
      }
      if (app === "inventaria") {
        return window.__stage.house("empty");
      }
      return { resolvia: () => lit("resolvia-panel", (el) => Object.defineProperty(el, "_L", { get: () => [], set() {} })), cronologia: () => lit("cronologia-app", (el) => { el._newHome = () => true; }),
        memoria: () => lit("memoria-app", (el) => { el._pad = null; el._data.blocks.length = 0; el._data.pages.length = 0; }) }[app]();
    },
    /** As fotos que a busca do InventarIA achou na internet: mesas desenhadas aqui. */
    tables() {
      const wood = ["#b07a4a", "#7a4a2b", "#d8b98a", "#4a4a52", "#c9a26b", "#8a5a3a"], wall = ["#eef2f5", "#f5efe6", "#e6efe9", "#f3e9ec", "#e9ecf5", "#f0f0ea"];
      window.INV_WEB_IMG = (job, n) => {
        const top = 70 + (n % 3) * 8, wide = 150 + (n % 4) * 26, x = 160 - wide / 2, chair = (at, flip) => `<path d="M${at} ${top - 22 + n * 2}h7v44h22v7H${at + 7}v34h-7z" ${flip ? `transform="translate(${2 * at + 7} 0) scale(-1 1)"` : ""}/>`;
        return cover(wall[n], wood[n], `<rect x="${x}" y="${top}" width="${wide}" height="11" rx="${n % 2 ? 5 : 1}"/><rect x="${x + 14}" y="${top + 11}" width="8" height="70"/><rect x="${x + wide - 22}" y="${top + 11}" width="8" height="70"/>${chair(x - 30 + n, false)}${chair(x + wide + 23 - n, true)}`);
      };
      return 0;
    },
    /** Uma nota do InventarIA dividida em três categorias, no Caixa do GerencIA. */
    purchase() {
      const T = window.GERENCIA_TESTE, day = at(-1).slice(0, 10);
      const parts = [["Compra no Mercado Sol", 318, "c-mercado"], ["Compra no Mercado Sol", 64, "c-pets"], ["Compra no Mercado Sol", 30, "c-contas"]].map(([description, value, category], n) => ({ id: `parte${n}`, obs: "",
        conta: "k-lua-ana", cartao: false, recorrencia: null, competencia: null, parcela: null, grupo: null, tipo: "despesa", descricao: description, valor: value, categoria: category, data: day, pago: true, compra: "nota-exemplo" }));
      T.S.d = { ...T.S.d, lancamentos: [...T.S.d.lancamentos, ...parts] }; // outro objeto: a tela refaz as contas
      T.render();
      return 0;
    },
    /** Contas de meses atrás que ninguém marcou como pagas. */
    late() {
      const T = window.GERENCIA_TESTE, bill = (description, value, category, days) => ({ id: `late-${description}-${days}`, tipo: "despesa", descricao: description, valor: value,
        categoria: category, conta: "k-lua-ana", cartao: false, data: at(-days).slice(0, 10), pago: false, obs: "" });
      const old = [[430, "IPVA", 890], [240, "Dentista", 350]].map(([days, description, value]) => bill(description, value, "c-saude", days));
      const gym = [310, 280, 250, 220, 190].map((days) => bill("Academia", 99, "c-saude", days));
      T.S.d = { ...T.S.d, lancamentos: [...T.S.d.lancamentos, ...old, ...gym] };
      T.render();
      return 0;
    },
    /** O gasto previsto no mês, que o servidor do GerencIA calcula. */
    forecast() {
      const T = window.GERENCIA_TESTE;
      Object.assign(T.S, { previsaoRev: T.S.d.rev, previsao: { mes: day0.slice(0, 7), previsto: 9850, media: 9492 } });
      T.render();
      return 0;
    },
    /** O Tesouro Direto sem taxa nova há quatro dias úteis. */
    staleRates() {
      const T = window.GERENCIA_TESTE;
      Object.assign(T.S.oport, { conferindo: false, tesouro: { em: at(-6), dia: at(-6).slice(0, 10), parado: 4, erro: "" } });
      T.render();
      return 0;
    },
    /** O CronologIA com os cômodos e os equipamentos do InventarIA, que o ResolvIA passa. */
    rooms: () => lit("cronologia-app", (el) => {
      const rooms = [["Sala", "azul"], ["Cozinha", "laranja"], ["Quarto", "lilas"], ["Lavanderia", "verde"]].map(([name, color], n) => ({ id: `r${n}`, nome: name, cor: color }));
      const items = [["Ar-condicionado", 2], ["Máquina de lavar", 3], ["Geladeira", 1], ["Filtro de água", 1]].map(([name, r], n) => ({ id: `e${n}`, nome: name, zona: "", roomId: rooms[r].id, roomName: rooms[r].nome }));
      el._invLists = () => ({ rooms, items });
    }),
    /** Os aparelhos do Home Assistant que marcam uma rotina do CronologIA. */
    devices: () => lit("cronologia-app", (el) => {
      const device = (name, where, does) => ({ nome: name, onde: where, opcoes: [{ id: `x.${name}`, nome: "", faz: does }] });
      const others = el.api.homeDevices.bind(el.api);
      el.api.homeDevices = async (words) => words ? others(true) : ({ aparelhos: [device("Robô aspirador", "Sala", "terminou"), device("Lavadora", "Lavanderia", "terminou"), device("Tomada da secadora", "Lavanderia", "terminou"), device("Porta da garagem", "Garagem", "abriu"), device("Luz da varanda", "Varanda", "desligou")] });
    }),
    /** Uma folha a mais no bloco Ideias do MemorIA, com o texto dado. */
    page: (text) => lit("memoria-app", (el) => {
      const block = el.api.data.blocks.find((b) => b.name === "Ideias"), when = Date.now();
      el.api.photoUrl = () => cover("#cfe8f3", "#4b7a4a", '<rect y="118" width="320" height="62" fill="#b98a5a"/><rect x="118" y="96" width="84" height="54" rx="6" fill="#c8641b"/><path d="M160 96C104 88 92 44 122 28c18 14 34 36 38 68 4-32 20-54 38-68 30 16 18 60-38 68z"/>');
      el._putPage({ id: "p-cena", block: block.id, text, times: [], created: when, updated: when });
    }),
    /** O MemorIA com a lista de compras do EconomIA aceitando os itens. */
    // duas semanas de cardápio que já passaram, no bloco que tem o Cardápio da semana
    pastMenus: () => lit("memoria-app", (el) => {
      const dishes = ["Lasanha", "Sopa de legumes", "Pizza", "Peixe assado", "Estrogonofe", "Tapioca", "Frango com quiabo", "Risoto", "Macarrão ao molho", "Salada de grão-de-bico"];
      const block = el._data.blocks.find((b) => b.cardapio);
      block.menu = Object.fromEntries(dishes.map((txt, k) => [at(-1 - k).slice(0, 10), { txt }]));
    }),
    shopping: () => lit("memoria-app", (el) => {
      el._compras = true;
      el.api.purchasesKnow = async (names) => ({ itens: names.map((name) => ({ nome: name, na_lista: name === "Ovos", comprado: "" })) });
    }),
    /** O CorrerIA conectado ao Gemini Notebook, com o bloco já mandado uma vez. */
    sentBlock: () => lit("memoria-app", (el) => {
      el._notebook = { conectado: true, blocos: Object.fromEntries(el.api.data.blocks.map((b) => [b.id, { estado: "enviado", texto: `Enviado ao Gemini Notebook em ${at(-2).slice(5, 10).split("-").reverse().join("/")}` }])) };
    }),
    /** O MemorIA com folhas que explicam o passo a passo, no ResolvIA ou no CronologIA. */
    pages: (tag) => lit(tag, withPages),
  });
})();

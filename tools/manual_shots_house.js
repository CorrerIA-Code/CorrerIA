// O que a demonstração não tem e o manual mostra: as respostas que, nela, só o servidor daria. Roda antes da página (tools/manual_shots.py), com os
// números do tools/manual_shots_reports.mjs em window.__reports. Tudo inventado: Ana e Beto.
(() => {
  const DAY = 86400000, now = Date.now();
  const ymd = (n) => { const d = new Date(now + n * DAY); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const page = (html) => `data:text/html;charset=utf-8,${encodeURIComponent(html)}`;
  const key = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

  const chosen = {}; // o que a pessoa virou na tela: a chave desligada vai como null, e a casa inventada, como o servidor, para de mandar os cômodos
  const RESOLVIA = {
    "resolvia/historico/get": () => window.__reports.resolvia.hist,
    "resolvia/dividir/pessoas": () => [{ id: "person.ana", name: "Ana", home: true }, { id: "person.beto", name: "Beto", home: true }],
    "resolvia/tarefa/get": () => ({ tempos: window.__times || {}, depois: {}, quem: {} }),
    "resolvia/consertos/get": () => ({
      gerencia: true,
      consertos: [
        { id: "aaaaaaaaaaaa", nome: "Refrigeração Exemplo", fone: "5133330000", valor: 250, data: ymd(-40), garantia: ymd(50), oque: "Trocar a borracha da geladeira", itens: [], gasto: "", em: 1 },
        { id: "bbbbbbbbbbbb", nome: "Elétrica Exemplo", fone: "5133330001", valor: 180, data: ymd(-130), garantia: ymd(-40), oque: "Trocar o disjuntor do chuveiro", itens: [], gasto: "", em: 1 },
      ],
    }),
    "resolvia/suggest/get": () => ({ ages: window.__ages || {}, ai: null, busy: false }),
    "resolvia/rooms/get": () => ({ ...rooms, on: chosen.rooms_on !== null, equips_on: chosen.equips_on !== null }),
  };
  RESOLVIA["resolvia/tarefa/tempos_ia"] = RESOLVIA["resolvia/tarefa/get"];
  const deleted = [["Trocar a pilha do relógio", -2], ["Comprar cabide", -5]].map(([summary, n], k) => ({ id: `d${k}`, lista: "todo.casa", nome: "Casa", item: { summary, status: "needs_action" }, tinha: {}, em: now + n * DAY }));
  const rooms = {
    encontrado: true, on: true, equips_on: true, bens: true, versao: "2.0.0", map: {}, emap: {},
    comodos: [{ id: "sala", nome: "Sala", cor: "azul" }, { id: "cozinha", nome: "Cozinha", cor: "ouro" }, { id: "lavanderia", nome: "Lavanderia", cor: "menta" }, { id: "varanda", nome: "Varanda", cor: "verde" }],
    itens: [{ id: "geladeira", nome: "Geladeira", comodo: "cozinha" }, { id: "ar", nome: "Ar-condicionado", comodo: "sala" }, { id: "maquina", nome: "Máquina de lavar", comodo: "lavanderia" }],
  };

  const HOUSES = {
    "resolvia-panel": (el) => {
      let d = null;
      for (let p = Object.getPrototypeOf(el); p && !d; p = Object.getPrototypeOf(p)) d = Object.getOwnPropertyDescriptor(p, "hass");
      const wrap = (h) => h && {
        ...h,
        resolvia: { ...h.resolvia, data: { ...h.resolvia.data, apagados: async () => deleted }, report: () => page(window.__reports.resolvia.html) },
        callWS: (m) => (Object.assign(chosen, m.type === "resolvia/prefs/set_app" && m.prefs), RESOLVIA[m.type] ? Promise.resolve(RESOLVIA[m.type](m)) : h.callWS(m)),
      };
      const first = el.hass;
      window.__ages = Object.fromEntries([...el._items].map(([id, l]) => [id, Object.fromEntries(l.map((i, k) => [i.uid, now - (5 + ((k * 17) % 70)) * DAY]))]));
      window.__times = Object.fromEntries([...el._items].map(([id, l]) => [id, Object.fromEntries(l.map((i, k) => [key(i.summary), { m: [10, 15, 30, 5, 20][k % 5] }]))]));
      Object.defineProperty(el, "hass", { configurable: true, get() { return d.get.call(this); }, set(v) { d.set.call(this, wrap(v)); } });
      el.hass = first;
      el._loadSuggest();
      el._loadRooms();
      el._loadFromTask();
    },
    "cronologia-app": (el) => {
      const r = window.__reports.cronologia, api = el.api, people = api.prefs.app.people || {};
      api.reportData = async (qs) => r[new URLSearchParams(qs).get("periodo")] || r["30d"];
      api.lembrarPessoas = async () => [{ id: "person.ana", name: "Ana", phone: true }, { id: "person.beto", name: "Beto", phone: true }];
      const dose = (n) => ["sim", ymd(n)];
      api.prefs.app.people = {
        ...people,
        Ana: { ...people.Ana, nasc: "1990-03-02", vac: { gripe: dose(-250) }, docs: [{ id: "d1", t: "habilitacao", vence: ymd(25) }, { id: "d2", t: "passaporte", vence: ymd(1400) }] },
        Beto: { ...people.Beto, nasc: "1988-07-19", vac: { gripe: dose(-240) }, docs: [{ id: "d3", t: "habilitacao", vence: ymd(700) }] },
        Mimi: { ...people.Mimi, nasc: "2021-05-10" },
      };
      const med = (t, v, k) => ({ id: `${t}${k}`, t, ...v, em: new Date(now - (30 - k * 9) * DAY).toISOString() });
      const all = api._medidas();
      all.Ana = [64.8, 64.2, 63.9, 63.1].map((v, k) => med("peso", { v }, k));
      all.Beto = [[130, 85], [128, 84], [125, 82], [122, 80]].map(([v, w], k) => med("pressao", { v, w }, k));
      api._pushHome();
    },
    "memoria-app": (el) => {
      const { api } = el, block = api.data.blocks.find((b) => b.name === "Ideias");
      api.reportUrl = () => page(window.__reports.memoria.html);
      api._didDelete("folha", block, [{ id: "p-apagada", block: block.id, text: "Presente da Ana\nUm livro ou uma planta." }]);
    },
  };

  // o OdisseIA e o CorrerIA da demonstração respondem o que o servidor respondeu à casa inventada: aqui, com as contas de fora ligadas
  const time = (n, h) => `${ymd(n)}T${h}:00`;
  const aiUsage = (days) => {
    const usages = [4, 7, 2, 9, 5, 3, 6], part = (n) => ({ chamadas: n, erros: 0, cota: 0, tokens: n * 2100, segundos: n * 3, tipos: { conversa: { chamadas: n, tokens: n * 2100, segundos: n * 3 } }, custo_usd: 0, custo_tipos: {} });
    return { hoje: part(6), semana: part(36), mes: part(84), dias: days.map((d, k) => ({ ...d, chamadas: usages[k] })) };
  };
  const DEMOS = {
    odisseia: (R) => {
      R["api/acesso"] = { status: 200, corpo: home.acesso() };
      addEventListener("DOMContentLoaded", () => { window.DEMONSTRACAO.grava["api/acesso"] = home.acesso; });
      Object.assign(R["api/uso"].corpo, aiUsage(R["api/uso"].corpo.dias));
      R["api/memoria-ia"].corpo.lista = [{ id: "l1", texto: "A Ana não gosta de filme de terror", em: time(-30, "20:30"), app: "OdisseIA", quem: "Beto" }];
      const E = R["api/estado"].corpo, movie = E.titulos.find((t) => t.nome === "A Grande Viagem"), itemList = R["api/lista?nome=alta&tipo=&pagina=1"].corpo;
      E.atalho = "/app/a1b2c3d4_odisseia";
      Object.assign(E.ajustes, { cor_dia: false, cor: "verde" }); // a cor das outras imagens: aqui o dia é o da gravação
      E.titulos.push({ ...movie, id: "t1", tmdb: 901, nome: "A Casa das Ondas", original: "", ano: 2022, duracao: 104, colecao: null, sinopse: "Dois irmãos reformam a casa da avó na praia." });
      R["api/lista?nome=colecoes&tipo=&pagina=1"] = { status: 200, corpo: { ...itemList, mais: false, resultados: [["Coleção A Grande Viagem", 301, "/viagem.jpg"], ["Coleção Mar de Estrelas", 302, "/estrelas.jpg"]].map(([name, id, capa]) => ({ tmdb: id, tipo: "colecao", nome: name, original: "", ano: null, data: "", capa, sinopse: "", ja: null, situacao: null })) } };
    },
    correria: (R) => {
      const D = () => window.DEMONSTRACAO, allLists = { listas: [{ id: "todo.casa", nome: "Casa" }, { id: "todo.mercado", nome: "Mercado" }] };
      addEventListener("DOMContentLoaded", () => {
        D().grava["api/alexa/listas"] = () => allLists;
        D().grava["api/acesso"] = home.acesso;
        D().grava["api/procurar"] = (c) => {
          const didFind = { gerencia: [["Conta de luz", "R$ 182,40 · vence hoje"]], resolvia: [["Trocar a lâmpada do abajur", "Casa · venceu ontem"]], inventario: [["Luminária de chão", "Sala · R$ 180,00"]], memoria: [["Quadro de luz", "Bloco Casa · os nomes dos disjuntores"]] }[c.app] || [];
          return { total: didFind.length, itens: didFind.map(([name, says]) => ({ nome: name, diz: says })) };
        };
      });
      const E = R["api/estado"].corpo, ok = (body) => ({ status: 200, corpo: body });
      E.atalho = "/app/a1b2c3d4_correria";
      E.procurar.on = true;
      Object.assign(E.resumo, { dia: true, semana: true });
      Object.assign(E.avisos, { modelo: true });
      E.avisos.saiu.on = E.avisos.chegada.on = E.avisos.desp.on = true;
      E.casa.disponivel = true;
      Object.assign(E.caixas, { on: true, onde: ["notify.echo_da_cozinha_speak", "media_player.caixa_da_sala"] });
      Object.assign(E.alexa, { ligada: true, conta: "Ana", compras: true });
      Object.assign(E.voz, { ligado: true, ligada: true, leu: { desde: ymd(-7), apps: [] } });
      Object.assign(E.celular, { on: true, quantos: 1 });
      Object.assign(E.google.conta, { cliente: "exemplo", conectado: true, email: "ana@exemplo.com" });
      E.google.ligado = true;
      E.google.listas.forEach((l, k) => { l.on = k !== 1; if (l.on) l.em = time(0, "06:00"); });
      Object.assign(E.emails, { on: true, permitido: true, agenda_on: true, entregas_on: true, agenda: ["clinica.exemplo.com"], entregas: ["loja.exemplo.com"], ultima: time(0, "09:10") });
      E.rastreio = { ligado: true, avisos: true, chave: "••••c3d4", documento: "", erro: "", parou: "", transportadoras: ["Correios", "J&T Express", "Shopee"], pedem_cpf: ["J&T Express"], cota: { limite: 1000, usado: 212, volta: "28/01/2027" } };
      E.paginas = { ligado: true, recebe: ["person.ana"] };
      Object.assign(E.notebook, { ligado: true, conectado: true, tem_segredo: true, notebook: { id: "n1", nome: "Casa" }, fontes: 12 });
      Object.assign(E.youtube, { ligado: true });
      Object.assign(E.prog, { tem: true, ligado: true });
      Object.assign(E.mcp, {
        ligado: true, endereco: "https://casa.exemplo.com", url: "https://casa.exemplo.com/mcp", cert_confere: true,
        conexoes: [{ id: "k1", nome: "Claude", pessoa: "Ana", criado: time(-20, "10:00"), usado: time(0, "09:41"), pode: "" }, { id: "k2", nome: "ChatGPT", pessoa: "Beto", criado: time(-9, "19:00"), usado: time(-1, "20:15"), pode: "ver" }],
      });
      Object.assign(E.uso_ia, aiUsage(E.uso_ia.dias));
      E.ia.simulada = false;
      E.apps.find((a) => a.app === "gerencia").anexos = ["image/*", "application/pdf"];
      R["api/dados"].corpo.versoes = [0, -1, -2].map((n) => ({ nome: `correria-${ymd(n)}.json`, em: time(n, "08:10"), tamanho: 35000, motivo: "automática" }));
      R["api/lembrancas"] = ok({ lembrancas: [{ id: "l1", texto: "O café é sempre o da marca azul", em: time(-30, "09:30"), app: "EconomIA", quem: "Ana" }, { id: "l2", texto: "O Beto trabalha de casa às sextas", em: time(-12, "18:00"), app: "CorrerIA", quem: "Beto" }], max: 60 });
      R["api/conversas"].corpo.conversas.push({ id: "c2", titulo: "O que falta para a viagem?", atualizada: time(-1, "20:10"), mensagens: 6 }, { id: "c3", titulo: "Lista do churrasco de domingo", atualizada: time(-3, "11:32"), mensagens: 4 });
      R["api/encomendas"] = ok({ inventario: true, ligado: true, ultima: time(0, "09:10"), itens: [
        { id: "e1", nome: "Tênis da Ana", frase: "Saiu para entrega hoje", de: "Loja Exemplo", grupo: "hoje", rastreio: {
          codigo: "AA123456785BR", transportadora: "Correios", porque: "", vista_em: time(0, "09:10"), ultima: { quando: time(0, "08:42"), texto: "Objeto saiu para entrega ao destinatário", onde: "Curitiba, PR" },
          eventos: [{ quando: time(-3, "15:09"), texto: "Rastreio fornecido por PacoteVicio.dev", onde: "" }, { quando: time(-3, "15:10"), texto: "Objeto postado", onde: "Franca, SP" }, { quando: time(0, "08:42"), texto: "Objeto saiu para entrega ao destinatário", onde: "Curitiba, PR" }],
        } },
        { id: "e2", nome: "Cafeteira elétrica", frase: "Era para ontem", de: "Loja Exemplo", grupo: "atrasada" },
        { id: "e3", nome: "Livro O Farol das Marés", frase: "Chega em 3 dias", de: "Livraria Exemplo", grupo: "caminho" }, { id: "e4", nome: "Lâmpadas da varanda", frase: "Chegou ontem", de: "Loja Exemplo", grupo: "chegou", guardado: true },
      ] });
      const page = (id, name, link, lookAt, each, group, sentence, changes = []) => ({ id, nome: name, link: `https://${link}`, olhar: lookAt, cada: each, grupo: group, frase: sentence, mudancas: changes, parou: false, conferida: time(0, "09:00") });
      R["api/paginas"] = ok({ maximo: 30, itens: [
        page("p1", "Cafeteira da cozinha", "loja.exemplo.com/cafeteira", "o preço", 6, "mudou", "O preço baixou de R$ 349,90 para R$ 299,90.", [{ em: time(0, "09:00"), frase: "O preço baixou de R$ 349,90 para R$ 299,90.", antes: "R$ 349,90", agora: "R$ 299,90" }]),
        page("p2", "Concurso da prefeitura", "prefeitura.exemplo.com/concurso", "inscrições abertas", 24, "igual", `Sem mudança desde ${ymd(-6).split("-").reverse().join("/")}.`),
        page("p3", "Tênis do Beto", "tenis.exemplo.com/azul-42", "o estoque", 24, "igual", `Esgotado, sem mudança desde ${ymd(-2).split("-").reverse().join("/")}.`),
      ] });
      const speakers = [["a1", "Echo da cozinha"], ["a2", "Echo do quarto"], ["a3", "Echo da sala"]].map(([id, name]) => ({ id, nome: name, online: true, tipo: "echo" }));
      R["api/alexa"] = ok({ aparelhos: speakers, audio: true, avisos: [{ id: "al1", tipo: "alarme", ligado: true, quando_txt: "Dias úteis, 06:45", nome: "", onde: "Echo do quarto" }, { id: "al2", tipo: "timer", ligado: true, quando_txt: "faltam 12 min", nome: "Bolo", onde: "Echo da cozinha" }] });
      R["api/programar"] = ok({
        ia: "claude", fora: [], porta: 8099, https: true, endereco: "https://casa.exemplo.com",
        maquinas: [{ id: "m1", nome: "Notebook da Ana", ligado: true, programas: { claude: { tem: true, logado: true, limites: { "5h": { resta: 82 }, semana: { resta: 64 } } }, agy: { tem: true, logado: true, limites: { semana: { resta: 91 } } }, codex: { tem: false } }, projetos: [{ id: "p1", nome: "loja-exemplo" }, { id: "p2", nome: "site-da-familia" }] }],
        pedidos: [{ id: "g1", programa: "claude", projeto_nome: "loja-exemplo", pedido: "Corrige o total do carrinho e roda os testes", estado: "pronto", inicio: now / 1000 - 540, fim: now / 1000 - 60, passos: [], enviar: [], texto: "Pronto: o desconto agora entra uma vez só, e os 42 testes passam." }],
      });
      R["api/acesso"] = ok(home.acesso());
      R["api/rondas"].corpo.aviso = { pessoas: [{ id: "person.ana", nome: "Ana", celular: true, eu: true, login: true }, { id: "person.beto", nome: "Beto", celular: true, eu: false, login: true }] };
      R["api/saiu"] = ok({ ninguem: false, mudas: [], sem: [], agora: [{ id: "light.cozinha", tipo: "luzes", nome: "Luz da cozinha" }, { id: "climate.quarto", tipo: "ar", nome: "Ar do quarto" }] });
      R["api/chegadas"] = ok({ pessoas: [], lugares: [], lista: [{ id: "ch1", nome: "Beto", onde: "Casa", quando: "dias úteis, até 18:30", recebe: ["Ana"], agora: { tem: true, texto: "Agora: no Trabalho" } }] });
      R["api/despertador"] = ok({ sem: [], pessoas: [] });
      R["api/celular/blocos"] = ok({ blocos: [{ id: "b1", nome: "Ideias" }, { id: "b2", nome: "Receitas" }] });
      R["api/celular"] = ok({ itens: [{ id: "c1", tipo: "link", titulo: "Bolo de cenoura com cobertura", texto: "https://receitas.exemplo.com/bolo", em: time(0, "11:20"), quem: "Ana", onde: "memoria" }] });
      const year = (app, name, n, measureUnit, base, peopleList, more) => ({ app, nome: name, n, unidade: measureUnit, meses: base, pessoas: peopleList, mais: more, dinheiro: [], desde: "", campeao: [["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"][base.indexOf(Math.max(...base))], Math.max(...base)] });
      R["api/ano"] = ok({ ano: new Date().getFullYear(), antes: false, vazios: [], faltam: [], apps: [
        year("resolvia", "ResolvIA", 214, "tarefas concluídas", [12, 15, 18, 14, 20, 17, 22, 19, 16, 24, 21, 16], [["Ana", 121], ["Beto", 93]], ["A lista do ano foi Casa: 98 tarefas."]),
        year("cronologia", "CronologIA", 640, "rotinas feitas", [48, 50, 55, 52, 58, 49, 60, 54, 51, 57, 53, 53], [["Beto", 330], ["Ana", 310]], ["O compromisso que mais se repetiu foi Pilates: 46 vezes."]),
        year("odisseia", "OdisseIA", 23, "títulos vistos", [2, 1, 3, 1, 2, 2, 4, 1, 2, 1, 2, 2], [["Ana", 14], ["Beto", 9]], ["O gênero do ano foi Aventura."]),
      ] });
      R["api/mcps"] = ok({ extras: [{ app: "mcp_brasil", nome: "MCP Brasil", resumo: "CEP, dólar, feriados, saúde, marés e notícias" }], mcps: [{ id: "x1", nome: "Notas do trabalho", url: "https://notas.exemplo.com/mcp", ligado: true, todos: true, lendo: false, erro: "", onde: "notas.exemplo.com", token: false, assunto: "anotações do trabalho", fora: [], direto: [], ferramentas: ["ver_notas", "procurar", "criar_nota", "mudar_nota"].map((name, k) => ({ nome: name, descricao: "", muda: k > 1 })) }] });
      Object.assign(E.aprovar, { ligado: true });
      Object.assign(E.webhook, { https: true, certificado: "casa.exemplo.com", cert_nome: "casa.exemplo.com", cert_vence: ymd(70), cert_confere: true });
      const newOnes = {
        cronologia: [["evento", "Compromisso", "calendar"], ["tarefa", "Tarefa", "list-checks"], ["remedio", "Remédio", "pill"], ["rotina", "Rotina", "repeat"]], resolvia: [["item", "Tarefa", "list-checks"], ["lista", "Lista", "layers"]],
        gerencia: [["despesa", "Despesa", "wallet"], ["recebimento", "Recebimento", "wallet"]], inventario: [["item", "Item", "package"]], economia: [["item", "Item da lista", "cart"]], memoria: [["folha", "Folha", "book-open"]], odisseia: [["titulo", "Título", "clapperboard"]],
      };
      E.adicionar.forEach((a) => { a.tela = `/${a.app}`; a.novos = (newOnes[a.app] || []).map(([kind, name, ic]) => ({ tipo: kind, nome: name, ic })); });
      const rel = Object.keys(R).filter((k) => k.startsWith("api/relatorio")).map((k) => R[k].corpo), who = (n) => (n % 2 ? "Beto" : "Ana");
      rel.forEach((r) => {
        Object.assign(r.resumo, { feitas: 9, atrasadas: 1, em_dia: 4, com_prazo: 5, comodos: 4, perguntas: 68 });
        r.historico = [["casa", "Ronda da casa", -1], ["compras", "Ronda de compras", -3], ["semana", "Ronda da semana", -6]].map(([round, name, n], k) => ({ ronda: round, nome: name, em: time(n, "19:10"), pessoa: who(k), etapas: 8, comodo: "" }));
      });
    },
  };
  let written;
  Object.defineProperty(window, "GRAVADO", {
    configurable: true,
    get: () => written,
    set(v) {
      written = JSON.parse(JSON.stringify(v).replaceAll("Fala simulada (teste)", "Home Assistant Cloud"));
      const app = location.pathname.split("/").at(-2);
      if (DEMOS[app]) DEMOS[app](written.respostas);
    },
  });

  window.GERENCIA_TESTE = window.CORRERIA_TESTE = window.INV_TESTE = true; // o jeito dos testes de alcançar os dados da página

  // o exemplo do GerencIA não tem benefícios, financiamento nem reembolso
  const gerencia = () => {
    window.GERENCIA_TESTE.S.atalho = "/app/a1b2c3d4_gerencia";
    const d = window.GERENCIA_TESTE.S.d, recurring = (name) => `fixo:${d.recorrencias.find((r) => r.descricao === name).id}`;
    d.beneficios.push(
      { id: "bn1", nome: "Consultas pelo aplicativo", tipo: "contagem", total: 12, renova: "ano", origem: recurring("Plano de saúde"), usos: [{ id: "u1", data: ymd(-20), qtd: 4 }] },
      { id: "bn2", nome: "Aula experimental para um amigo", tipo: "vantagem", origem: recurring("Academia") },
      { id: "bn3", nome: "Sala VIP no aeroporto", tipo: "contagem", total: 4, renova: "ano", origem: "conta:k-lua-ana", cartoes: ["credito"], usos: [{ id: "u2", data: ymd(-50), qtd: 1 }] },
      { id: "bn4", nome: "Seguro viagem", tipo: "vantagem", origem: "conta:k-lua-ana", cartoes: ["credito"] },
    );
    d.metas.push(
      { id: "mt1", tipo: "gasto", valor: 2500, ganha: "Milhas em dobro", periodo: "mes", origem: "conta:k-lua-ana", cartoes: ["credito"] },
      { id: "mt2", tipo: "investido", valor: 150000, ganha: "Isenção da anuidade", origem: "conta:k-lua-ana" },
    );
    d.cofrinhos.push({ id: "cf1", nome: "Lia", quer: { nome: "Bicicleta", valor: 600 }, mov: [{ id: "m1", data: ymd(-21), nome: "Mesada", valor: 40 }, { id: "m2", data: ymd(-7), nome: "Mesada", valor: 40 }, { id: "m3", data: ymd(-3), nome: "Figurinhas", valor: -12 }] });
    d.financiamentos.push({ id: "f1", nome: "Carro", tipo: "carro", valor: 30000, juros: 1.2, juros_em: "mes", vezes: 36, primeira: ymd(-330) });
    const expenses = d.lancamentos.filter((l) => l.tipo === "despesa" && l.pago && !l.recorrencia && l.data <= ymd(0) && l.data > ymd(-45));
    expenses.slice(0, 2).forEach((l) => { l.reembolso = { a: "empresa", prazo: 15, desde: l.data.slice(0, 7) }; });
  };

  const home = {
    acesso: ({ todos: allItems = true, quem: who = [] } = {}) => ({ administra: true, todos: allItems, logins: [["u-ana", "Ana", true], ["u-beto", "Beto", false], ["u-tablet", "Tablet da sala", false]].map(([id, name, admin]) => ({ id, nome: name, admin, pode: allItems || admin || who.includes(id) })) }),
  };

  // o InventarIA da prévia guarda na memória da página: os bens, os consumíveis e o resto entram pelas rotas dele
  const inventaria = async (send) => {
    await send("PUT", "api/settings", { consumiveis: true, garantia: true, anexos: true });
    await send("POST", "api/rooms", { kind: "bens" });
    await send("POST", "api/rooms", { kind: "consumiveis" });
    await send("POST", "api/items", { room: "bens", name: "Carro Exemplo", cat: "veiculos", value: 40000, details: "Quatro portas", fipe: "001234-5 2020" });
    await send("POST", "api/items", { room: "bens", name: "Apartamento", cat: "imoveis", value: 300000 });
    const { items } = await send("GET", "api/data"), stale = await send("POST", "api/items", { room: items[0].room, name: "Liquidificador antigo", cat: "outros", value: 40 });
    await send("DELETE", `api/items/${stale.item.id}`);
    for (const [name, cat, dur] of [["Pilhas AA", "c-outros", 180], ["Filtro de café", "c-despensa", 30], ["Creme de barbear", "c-higiene", 90], ["Pasta de polir", "c-outros", 365]]) await send("POST", "api/items", { room: "consumiveis", name, cat, dur });
  };
  // o que o ResolvIA, o EconomIA, o CronologIA e o GerencIA responderiam ao InventarIA (o __stage.house("linked")), e uma nota fiscal inventada
  const product = (name, totalPrice, more = {}) => ({ nome: name, nome_original: name.toUpperCase(), qtd: 1, un: "UN", preco_total: totalPrice, ...more });
  const RECEIPT = { chave: "4326".padEnd(44, "0"), modelo: "65", emitente: "Mercado Sol", data: ymd(0).split("-").reverse().join("/"), total: 412, pagamento: { meio: "debito" }, itens: [product("Café torrado 500 g", 29.8, { qtd: 2 }), product("Sabão em pó 4 kg", 74.7, { qtd: 3 }), product("Azeite 500 ml", 213.5, { qtd: 5 }),
    product("Ração para gatos 3 kg", 64), product("Vassoura", 30, { destino: "item" })] };
  const OTHERS = {
    "api/resolvia/tarefas": () => ({ tarefas: [{ tarefa: "Limpar atrás da geladeira", nome_lista: "Casa", lista: "todo.casa", uid: "t1", prazo: ymd(2) }, { tarefa: "Trocar o filtro da água", nome_lista: "Casa", lista: "todo.casa", uid: "t2", prazo: ymd(9) }],
      consertos: [{ id: "c1", nome: "Refrigeração Exemplo", fone: "5133330000", valor: 250, data: ymd(-40), garantia: ymd(50), oque: "Trocar a borracha da porta" }] }),
    "api/economia/compras": () => ({ compras: { na_lista: true, item: "Creme de barbear", vezes: 4, ultima: ymd(-62), reposicao: { texto: "A cada 90 dias", proxima: ymd(28) } } }),
    "api/cronologia/carro": () => ({ painel: "/app/a1b2c3d4_cronologia", carro: { km: 45210, em: ymd(-3), por_mes: 1000, manutencoes: [{ titulo: "Trocar o óleo", nome: "Trocar o óleo", por: "km", limite_km: 50000, data: ymd(140) }, { titulo: "Rodízio dos pneus", nome: "Rodízio dos pneus", por: "km", limite_km: 48000, data: ymd(84) }, { titulo: "Licenciamento", nome: "Licenciamento", por: "data", data: ymd(95) }] } }),
    "api/nfce/estado": () => ({ chrome: { disponivel: true, ligado: true, pronto: true, tela: "/nota" }, pendentes: [], separa: true, lista_on: true, gerencia: { ligado: true, contas: [{ id: "k1", nome: "Banco Lua · Ana", debito: true, credito: true }, { id: "k2", nome: "Banco Sol · Beto", debito: true }],
      categorias: [["c1", "Mercado", "#3dd6a3"], ["c2", "Pets", "#8bd65c"], ["c3", "Contas da casa", "#f2c14e"], ["c4", "Restaurantes", "#ff8a65"]].map(([id, name, color]) => ({ id, nome: name, cor: color })) } }),
    "api/nfce/abrir": () => ({ em_cache: true, nota: RECEIPT, chave: RECEIPT.chave }),
    "api/nfce/separar": () => ({ cats: ["c1", "c1", "c1", "c2", "c3"] }),
    "api/nfce/salvar": () => ({ itens: 1, consumiveis: 4, renovados: 0, items: [], mudados: [], pendentes: [], gerencia_ok: true, gerencia_compra: "nota-exemplo", gerencia_resumo: "Mercado Sol · R$\u00a0412,00 · Banco Lua · Ana", gerencia_partes: [["c1", 318], ["c2", 64], ["c3", 30]].map(([category, value]) => ({ categoria: category, valor: value })) }),
    "api/nfce/lista": () => ({ certos: [{ produto: "Café", linhas: [0] }, { produto: "Sabão em pó", linhas: [1] }], duvidas: [{ linha: 2, opcoes: ["Azeite de oliva", "Óleo de soja"] }] }),
  };
  let backend;
  Object.defineProperty(window, "INV_BACKEND", {
    configurable: true,
    get: () => backend,
    set(real) {
      const ready = inventaria(real);
      backend = async (method, path, body) => {
        await ready;
        if (path === "api/acesso") return home.acesso(body);
        if (path === "api/backups" && method === "GET") return { available: true, sozinho: true, backups: [{ name: `inventaria-${ymd(-3)}.zip`, size: 5200000, at: new Date(now - 3 * DAY).toISOString() }] };
        const others = sessionStorage.getItem("house") === "linked", told = others && OTHERS[path.split("?")[0]];
        if (told) return told(body || {});
        const r = await real(method, path, body);
        if (path === "api/data" && sessionStorage.getItem("house") === "empty") return { ...r, rooms: [], items: [] };
        // o GerencIA, o MemorIA e o e-mail ligados, como numa casa com todos os módulos
        const carIcon = (r.items || []).find((i) => i.name === "Carro Exemplo"), linked = others && carIcon ? { economia: true, resolvia: true, cronologia_tela: "/app/a1b2c3d4_cronologia", carros: [carIcon.id] } : {};
        return path === "api/data" ? { ...r, ...linked, atalho: "/app/a1b2c3d4_inventario", motivos: {}, venda: true, memoria: true, separa: true, nota: { tem: true }, gerencia: { taxas: { eletronicos: 20, moveis: 10 } }, cartoes: [{ id: "k1", nome: "Banco Lua · Ana", meses: 12 }] } : r;
      };
    },
  });

  // dentro da Tela cheia do CorrerIA, o CronologIA abre a dele sozinho
  if (window !== window.top) {
    addEventListener("load", () => setTimeout(() => {
      window.__house();
      const el = document.querySelector("cronologia-app"), b = el && [...el.shadowRoot.querySelectorAll("button")].find((x) => x.textContent.trim() === "Tela cheia");
      if (b) b.click();
    }, 700));
  }

  window.__house = () => {
    if (window.GERENCIA_DEMO) gerencia();
    for (const [tag, set] of Object.entries(HOUSES)) {
      const el = document.querySelector(tag);
      if (el) { set(el); Object.defineProperty(el, "_shortcut", { value: `/app/a1b2c3d4_${tag.split("-")[0]}` }); el.requestUpdate(); }
    }
  };
})();

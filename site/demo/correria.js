/* O CorrerIA da demonstração: a Conversa responde a uns exemplos (sem IA nenhuma), e as opções simples mudam na memória. */
(function () {
  const D = window.DEMONSTRACAO, E = D.guardado("api/estado"), NO = "Na demonstração, isto não é guardado.";
  const now = () => {
    const d = new Date();
    return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 19);
  };
  const noAccent = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

  const SAMPLES = [
    ["quanto gastei|mercado|gast", "GerencIA", "Neste mês foram *R$ 612,30* em Mercado, em 7 compras. A maior foi de R$ 184,90 no dia 03."],
    ["comprar|compras|falta", "EconomIA", "Na lista de compras:\n- Café\n- Detergente\n\nO Café está mais barato no Mercado Sol, a *R$ 14,90*."],
    ["agenda|amanha|compromisso|dentista", "CronologIA", "Amanhã:\n- *Dentista* às 15:00 (Ana)\n- Remédio do Beto às 20:00"],
    ["tarefa|fazer hoje|pendente", "ResolvIA", "Para hoje:\n- Trocar a lâmpada do abajur (venceu ontem)\n- Limpar o ar-condicionado"],
    ["garantia|televis|sofa|inventario|onde est", "InventarIA", "A *Televisão 55\"* está na Sala. A garantia vai até março, e a nota fiscal está guardada no item."],
    ["filme|serie|assistir|ver hoje|jogo|livro", "OdisseIA", "A Ana está na 1ª temporada de *Mar de Estrelas*, no episódio 4. O Beto quer ver *A Grande Viagem*."],
    ["anot|receita|bloco|bolo", "MemorIA", "Achei no bloco *Receitas*:\n- Bolo de cenoura: 3 cenouras, 4 ovos, 1 xícara de óleo, 2 de açúcar e 2 de farinha. 40 minutos no forno."],
    ["conta|vence|luz|pagar", "GerencIA", "Vence hoje a *Conta de luz*, de R$ 182,40. Depois vem a Internet, dia 10, de R$ 99,90."],
  ];
  const HELP = "Esta é a demonstração, com uma casa inventada. Aqui eu respondo só a alguns exemplos:\n- Quanto gastei com mercado este mês?\n- O que falta comprar?\n- O que tem na agenda amanhã?\n" +
    "- Que tarefas tenho hoje?\n- Onde está a nota da televisão?\n- lança 45,90 de padaria";

  const EVERYTHING = { c1: D.guardado("api/conversa").mensagens };
  const ITEM_LIST = D.guardado("api/conversas").conversas || [];
  let current = "c1", changeInfo = null;
  const conversation = () => ({ ...D.guardado("api/conversa"), mensagens: D.copia(EVERYTHING[current] || []), conversa: EVERYTHING[current] ? current : null });
  D.le["api/conversa"] = conversation;
  D.le["api/conversa/passo"] = () => ({ passo: "Consultando os módulos…" });
  D.le["api/conversas"] = (route) => {
    const q = noAccent(new URLSearchParams(route.split("?")[1] || "").get("q"));
    return { ...D.guardado("api/conversas"), conversas: ITEM_LIST.filter((c) => !q || noAccent(c.titulo).includes(q) || (EVERYTHING[c.id] || []).some((m) => noAccent(m.texto).includes(q))) };
  };
  const say = (role, text, more = {}) => EVERYTHING[current].push({ papel: role, texto: text, em: now(), ...more });
  D.grava["api/conversa"] = async (c) => {
    const text = String(c.texto || "").trim(), t = noAccent(text);
    if (!EVERYTHING[current]) {
      current = `c${Date.now()}`;
      EVERYTHING[current] = [];
      ITEM_LIST.unshift({ id: current, titulo: text.slice(0, 60) || "Uma foto", criada: now(), atualizada: now() });
    }
    for (const m of EVERYTHING[current]) delete m.confirmar;
    say("eu", text || "Uma foto");
    await new Promise((ok) => setTimeout(ok, 700));
    const value = /\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?/.exec(t);  // «1.250» é mil duzentos e cinquenta
    if (/^(sim|pode|confirmo)\b/.test(t) && changeInfo) {
      say("ia", `Feito!\n- ${changeInfo}`, { app: "GerencIA" });
      changeInfo = null;
    } else if (/^nao\b/.test(t)) {
      changeInfo = null;
      say("ia", "Tudo bem, não fiz nada.");
    } else if (/^(lanca|lancar|gastei|paguei)\b/.test(t) && value) {
      const src = (/\b(?:de|na|no|com)\s+([a-z].*)$/i.exec(text) || [])[1] || "Compra";
      const brl = Number(value[0].replace(/\.(?=\d{3})/g, "").replace(",", ".")).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }).replace(/\s/g, " ");
      changeInfo = `Lançado: ${src.charAt(0).toUpperCase() + src.slice(1)} · ${brl} · hoje · Ana`;
      say("ia", `Vou fazer isto:\n- Lançar ${brl} de ${src} hoje\n\nToque em *Sim* para confirmar.`, { app: "GerencIA", confirmar: true, mudanca: `m${Date.now()}` });
    } else {
      const x = SAMPLES.find(([re]) => new RegExp(re).test(t));
      say("ia", x ? x[2] : HELP, x ? { app: x[1] } : {});
    }
    return conversation();
  };
  D.grava["api/conversa/nova"] = () => {
    current = "";
    changeInfo = null;
    return conversation();
  };
  D.grava["api/conversa/abrir"] = (c) => {
    if (EVERYTHING[c.id]) current = c.id;
    return conversation();
  };
  D.grava["api/conversa/limpar"] = () => {
    delete EVERYTHING[current];
    return conversation();
  };
  D.grava["api/conversa/lida"] = () => ({ nao_lidas: {} });
  D.grava["api/conversa/apagar"] = (c) => {
    ITEM_LIST.splice(0, ITEM_LIST.length, ...ITEM_LIST.filter((x) => x.id !== c.id));
    delete EVERYTHING[c.id];
    if (current === c.id) current = "";
    return { ...conversation(), conversas: ITEM_LIST };
  };

  // as opções: só as que mudam a tela sozinhas; as outras dizem que aqui não se guarda
  const OPTIONS = {
    ia_on: (v) => (E.ia_on = v),
    cor: (v) => (E.aparencia.cor = v),
    cor_dia: (v) => (E.aparencia.cor_dia = v),
    apagar_dias: (v) => (E.apagar_dias = v),
    recolher: (v) => (E.recolher = v),
    backup_auto: (v) => (E.backup_auto = v),
    cheia: (v) => (E.cheia = v),
    spotify_on: (v) => (E.spotify.on = v),
    telegram_on: (v) => (E.telegram.on = v),
    radio_on: (v) => (E.radio.on = v),
    reader_on: (v) => (E.leitor.on = v),
    reader_engine: (v) => Object.assign(E.leitor, { escolhido: v, leitor: v === "chrome" ? v : "" }),
    air_on: (v) => (E.air.on = v),
    sensores: (v) => (E.sensores.ligado = v),
    youtube_on: (v) => (E.youtube.ligado = v),
    chrome_on: (v) => (E.chrome.ligado = v),
    numeros: (v) => Object.assign(E.numeros, v),
  };
  E.air.agora = { indice: 34, nivel: "good", palavra: "Boa", evitar: "" };
  // o Leitor de página de um computador Intel/AMD, com uma página inventada no Testar: nada é aberto
  Object.assign(E.leitor, { chrome: true, leitor: "chrome", escolhido: "", hoje: [{ nome: "EconomIA", hoje: 3 }, { nome: "MemorIA", hoje: 1 }] });
  D.grava["api/leitor/testar"] = ({ link }) => ({ titulo: "Bolo de cenoura da Dona Inventada", url: link, comeco: "Bolo de cenoura. Rende 12 pedaços. Ingredientes: 3 cenouras, 4 ovos, 1 xícara de óleo", letras: 2140, nome: "Chrome do CorrerIA", segundos: 3.4, estado: E });
  // o Telegram com um bot inventado: a Ana conversa por ele e o Beto, não; nada é pedido ao Telegram
  Object.assign(E.telegram, { token: "••••mplo", bot: { name: "Casa de Exemplo", username: "casa_exemplo_bot", url: "https://t.me/BotFather" } });
  E.telegram.people.forEach((p) => (p.account = p.name === "Ana" ? "Ana Exemplo" : ""));
  D.grava["api/telegram/link"] = ({ person }) => ({ person, code: "KXMP-47RT", url: "https://t.me/casa_exemplo_bot?start=KXMP47RT", seconds: 600 });
  // os assuntos acompanhados: nada é pesquisado; o que a pessoa muda vale até recarregar
  const topics = D.guardado("api/assuntos"), gone = {}, topic = (id) => topics.itens.find((t) => t.id === id);
  const onTopics = (change) => (c) => (change(c, topic(c.id)), topics);
  Object.assign(D.grava, {
    "api/assuntos/mudar": ({ ligado: isEnabled }) => ((E.assuntos.ligado = isEnabled), E),
    "api/assuntos/site": ({ nome: name }) => ({ nome: name, endereco: /^[\w-]+(\.[\w-]+)+$/.test(name) ? name : { moddb: "moddb.com", nexus: "nexusmods.com", steam: "steampowered.com" }[name.toLowerCase()] || "" }),
    "api/assuntos/pausar": onTopics((c, t) => (t.grupo = "pausado")),
    "api/assuntos/voltar": onTopics((c, t) => (t.grupo = t.trouxe ? "novas" : "nada")),
    "api/assuntos/gosto": onTopics((c) => topics.itens.forEach((t) => t.novidades.filter((n) => n.id === c.id).forEach((n) => (n.gosto = c.gosto)))),
    "api/assuntos/apagar": onTopics((c, t) => ((gone[c.id] = t), (topics.itens = topics.itens.filter((x) => x !== t)))),
    "api/assuntos/trazer-de-volta": onTopics((c) => topics.itens.push(gone[c.id])),
    "api/assuntos/salvar": onTopics((c, t) => {
      const sites = c.sites.map((s) => ({ ...s, calado: false })), often = { 7: "toda semana", 30: "todo mês" }[c.cada] || `a cada ${c.cada} dias`;
      const day = c.dia == null ? "" : ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"][c.dia] + " ", now = new Date(), next = new Date(now.getTime() + c.cada * 864e5);
      const iso = (d) => new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16);
      const saved = { ...c, sites, quando: `${often}, ${day}às ${c.hora}`, proxima: `${iso(next).slice(0, 10)}T${c.hora}` };
      if (t) Object.assign(t, saved);
      else topics.itens.push({ ...saved, id: "a" + Date.now(), pausado: false, grupo: "nada", frase: "Na demonstração, nada é pesquisado.", buscando: false, buscado: iso(now), resto: "", trouxe: 0, so_sites: false, novidades: [] });
    }),
  });
  // a Tela cheia está ligada aqui: os quadros que só aparecem nela também se adicionam
  for (const m of E.quadro.modelos) if (["fotos", "nasa"].includes(m.tipo)) Object.assign(m, { disponivel: true, porque: "", fora: false });
  D.grava["api/fotos/pasta"] = () => ({ n: 38, fora: { formato: 2, tamanho: 0, estragadas: 0 } });
  D.grava["api/config"] = (c) => {
    const names = Object.keys(c);
    if (!names.length || names.some((k) => !OPTIONS[k])) throw new Error(NO);
    for (const k of names) OPTIONS[k](c[k]);
    return E;
  };

  // a Tela cheia, com o CronologIA daqui ao lado, e o Spotify com músicas, capas e aparelhos inventados: nada é pedido ao Spotify, e nada toca
  Object.assign(E, { cheia: true, painel: "../cronologia/?painel=1&conversa=1", painel_cabecalho: true, spotify: { on: true } });
  const SPOTIFY = "https://open.spotify.com/";
  const cover = (back, front, shape) => `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300"><rect width="300" height="300" fill="${back}"/><g fill="${front}">${shape}</g></svg>`)}`;
  const VARANDA = cover("#1f4e5f", "#f4b942", '<circle cx="150" cy="120" r="62"/><path d="M0 220q75-40 150 0t150 0v80H0z"/>'), QUINTAL = cover("#7a3b2e", "#f7e3c5", '<path d="M150 50 250 230H50z"/><circle cx="150" cy="175" r="26" fill="#7a3b2e"/>'),
    MARES = cover("#23395b", "#8ecae6", '<path d="M0 90q50-34 100 0t100 0 100 0v40q-50 34-100 0t-100 0-100 0zM0 190q50-34 100 0t100 0 100 0v40q-50 34-100 0t-100 0-100 0z"/>'), PARTY = cover("#5b2a86", "#ffd166", '<circle cx="90" cy="100" r="34"/><circle cx="200" cy="80" r="22"/><circle cx="220" cy="190" r="44"/><circle cx="110" cy="210" r="26"/>');
  const song = (n, name, by, art, seconds) => ({ uri: `spotify:track:exemplo0000${n}`, kind: "track", name, by: by.map((x) => ({ name: x, link: SPOTIFY })), cover: art, link: SPOTIFY, duration: seconds * 1000, context: "" });
  const SONGS = [song(1, "Café na Janela", ["Banda do Quintal", "Dona Inventada"], VARANDA, 208), song(2, "Domingo de Chuva", ["Os Vizinhos de Cima"], QUINTAL, 187), song(3, "Barco de Papel", ["Marés de Março"], MARES, 241), song(4, "Dança da Cozinha", ["Trio Fogão a Lenha"], PARTY, 196)];
  const LISTS = [["Faxina de sábado", "Ana", PARTY], ["Jantar com calma", "Ana", VARANDA], ["Viagem de carro", "Beto", MARES], ["Para acordar", "Ana", QUINTAL]]
    .map(([name, by, art], n) => ({ uri: `spotify:playlist:exemplo0000${n}`, kind: "playlist", name, by: [{ name: by, link: SPOTIFY }], cover: art, link: SPOTIFY, duration: 0, context: "" }));
  const DEVICES = [{ id: "exemplo-tv", name: "TV da sala", kind: "tv", volume: 45 }, { id: "exemplo-caixa", name: "Caixa da cozinha", kind: "speaker", volume: 60 }, { id: "exemplo-celular", name: "Celular da Ana", kind: "smartphone", volume: 80 }];
  const music = { at: 0, device: DEVICES[0], playing: true, progress: 74000, since: Date.now() };
  const position = () => (music.playing ? (music.progress + Date.now() - music.since) % SONGS[music.at].duration : music.progress);
  const change = (what) => (Object.assign(music, { progress: position(), since: Date.now() }, what), { ok: true });
  const skip = (by) => change({ at: (music.at + by + SONGS.length) % SONGS.length, progress: 0, playing: true });
  const account = { client: "••••cdef", linked: true, expired: false, house: true, house_name: "Ana", playing_name: "Ana", loopback: "http://127.0.0.1:8099/spotify", https: "" };
  Object.assign(D.le, {
    "api/spotify/account": () => account,
    "api/spotify/playback": () => ({ playing: music.playing, progress: position(), track: SONGS[music.at], device: { ...music.device, active: true }, blocked: { next: false, previous: false, seek: false } }),
    "api/spotify/devices": () => ({ devices: DEVICES.map((d) => ({ ...d, active: d === music.device })) }),
    "api/spotify/playlists": () => ({ items: LISTS, more: SPOTIFY }),
    "api/spotify/search": (route) => {
      const q = noAccent(new URLSearchParams(route.split("?")[1] || "").get("q")), has = (x) => noAccent(`${x.name} ${x.by.map((b) => b.name)}`).includes(q);
      return { groups: [{ kind: "track", items: SONGS.filter(has) }, { kind: "playlist", items: LISTS.filter(has) }].filter((g) => g.items.length), more: SPOTIFY };
    },
  });
  const spotify = {
    play: (c) => (c.uri ? change({ at: Math.max(0, SONGS.findIndex((s) => s.uri === c.uri)), progress: 0, playing: true }) : change({ playing: true })),
    pause: () => change({ playing: false }),
    next: () => skip(1),
    previous: () => skip(-1),
    volume: (c) => ((music.device.volume = c.value), { ok: true }),
    transfer: (c) => change({ device: DEVICES.find((d) => d.id === c.device) || music.device }),
    share: (c) => Object.assign(account, { house: c.on, house_name: c.on ? "Ana" : "" }),
    unlink: () => Object.assign(account, { linked: false, house: false, house_name: "" }),
    forget: () => Object.assign(account, { client: "", linked: false, house: false, house_name: "" }),
  };
  for (const [name, answer] of Object.entries(spotify)) D.grava[`api/spotify/${name}`] = answer;
  // a rádio, com estações e caixas inventadas: nada é pedido ao Radio Browser, e o que toca é silêncio
  const station = (n, name, state, tags, country = "BR") => ({ id: `00000000-0000-4000-8000-00000000000${n}`, name, url: "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=", country, state, tags, codec: "MP3", bitrate: 128, hls: false });
  const RADIOS = [station(1, "Rádio Farol", "Santa Catarina", ["jazz", "bossa nova"]), station(2, "Jacarandá FM", "Minas Gerais", ["mpb", "samba"]), station(3, "Rádio Varanda", "São Paulo", ["notícias"]), station(4, "Rádio Maré Alta", "Lisboa", ["fado", "samba"], "PT")];
  const radio = { favorites: [RADIOS[1], RADIOS[0]], problem: "", boxes: [{ id: "media_player.cozinha", name: "Caixa da cozinha", off: false, volume: 40, station: RADIOS[1] }, { id: "media_player.sala", name: "Caixa da sala", off: false, volume: 55, station: null }] };
  const box = (id) => radio.boxes.find((b) => b.id === id);
  Object.assign(D.le, {
    "api/radio": () => radio,
    "api/radio/asked": () => ({ n: 0 }),
    "api/radio/search": (route) => {
      const q = noAccent(new URLSearchParams(route.split("?")[1] || "").get("q"));
      return { stations: RADIOS.filter((s) => noAccent(`${s.name} ${s.state} ${s.tags}`).includes(q)) };
    },
  });
  Object.assign(D.grava, {
    "api/radio/play": (c) => {
      const s = RADIOS.find((x) => x.id === c.id);
      if (c.box) box(c.box).station = s;
      return { station: s, box: c.box, browser: true };
    },
    "api/radio/stop": (c) => ((box(c.box).station = null), radio),
    "api/radio/volume": (c) => ((box(c.box).volume = c.value), radio),
    "api/radio/favorite": (c) => ((radio.favorites = radio.favorites.filter((s) => s.id !== c.id).concat(c.on ? RADIOS.filter((s) => s.id === c.id) : [])), radio),
  });
  // o tocador de verdade viria do Spotify: aqui, um que diz logo que esta tela não toca
  window.Spotify = { Player: class {
    addListener(name, tell) { if (name === "initialization_error") this.tell = tell; }
    connect() { setTimeout(this.tell, 50); }
    disconnect() {}
    activateElement() {}
  } };
})();

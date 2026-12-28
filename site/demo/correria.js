/* O CorrerIA da demonstração: a Conversa responde a uns exemplos (sem IA nenhuma), e as opções simples mudam na memória. */
(function () {
  const D = window.DEMONSTRACAO, E = D.guardado("api/estado"), NAO = "Na demonstração, isto não é guardado.";
  const agora = () => {
    const d = new Date();
    return new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 19);
  };
  const semAcento = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

  const EXEMPLOS = [
    ["quanto gastei|mercado|gast", "GerencIA", "Neste mês foram *R$ 612,30* em Mercado, em 7 compras. A maior foi de R$ 184,90 no dia 03."],
    ["comprar|compras|falta", "EconomIA", "Na lista de compras:\n- Café\n- Detergente\n\nO Café está mais barato no Mercado Sol, a *R$ 14,90*."],
    ["agenda|amanha|compromisso|dentista", "CronologIA", "Amanhã:\n- *Dentista* às 15:00 (Ana)\n- Remédio do Beto às 20:00"],
    ["tarefa|fazer hoje|pendente", "ResolvIA", "Para hoje:\n- Trocar a lâmpada do abajur (venceu ontem)\n- Limpar o ar-condicionado"],
    ["garantia|televis|sofa|inventario|onde est", "InventarIA", "A *Televisão 55\"* está na Sala. A garantia vai até março, e a nota fiscal está guardada no item."],
    ["filme|serie|assistir|ver hoje|jogo|livro", "OdisseIA", "A Ana está na 1ª temporada de *Mar de Estrelas*, no episódio 4. O Beto quer ver *A Grande Viagem*."],
    ["anot|receita|bloco|bolo", "MemorIA", "Achei no bloco *Receitas*:\n- Bolo de cenoura: 3 cenouras, 4 ovos, 1 xícara de óleo, 2 de açúcar e 2 de farinha. 40 minutos no forno."],
    ["conta|vence|luz|pagar", "GerencIA", "Vence hoje a *Conta de luz*, de R$ 182,40. Depois vem a Internet, dia 10, de R$ 99,90."],
  ];
  const AJUDA = "Esta é a demonstração, com uma casa inventada. Aqui eu respondo só a alguns exemplos:\n- Quanto gastei com mercado este mês?\n- O que falta comprar?\n- O que tem na agenda amanhã?\n" +
    "- Que tarefas tenho hoje?\n- Onde está a nota da televisão?\n- lança 45,90 de padaria";

  const TUDO = { c1: D.guardado("api/conversa").mensagens };
  const LISTA = D.guardado("api/conversas").conversas || [];
  let atual = "c1", mudanca = null;
  const conversa = () => ({ ...D.guardado("api/conversa"), mensagens: D.copia(TUDO[atual] || []), conversa: TUDO[atual] ? atual : null });
  D.le["api/conversa"] = conversa;
  D.le["api/conversa/passo"] = () => ({ passo: "Consultando os apps…" });
  D.le["api/conversas"] = (rota) => {
    const q = semAcento(new URLSearchParams(rota.split("?")[1] || "").get("q"));
    return { ...D.guardado("api/conversas"), conversas: LISTA.filter((c) => !q || semAcento(c.titulo).includes(q) || (TUDO[c.id] || []).some((m) => semAcento(m.texto).includes(q))) };
  };
  const dizer = (papel, texto, mais = {}) => TUDO[atual].push({ papel, texto, em: agora(), ...mais });
  D.grava["api/conversa"] = async (c) => {
    const texto = String(c.texto || "").trim(), t = semAcento(texto);
    if (!TUDO[atual]) {
      atual = `c${Date.now()}`;
      TUDO[atual] = [];
      LISTA.unshift({ id: atual, titulo: texto.slice(0, 60) || "Uma foto", criada: agora(), atualizada: agora() });
    }
    for (const m of TUDO[atual]) delete m.confirmar;
    dizer("eu", texto || "Uma foto");
    await new Promise((ok) => setTimeout(ok, 700));
    const valor = /(\d+(?:[.,]\d{1,2})?)/.exec(t);
    if (/^(sim|pode|confirmo)\b/.test(t) && mudanca) {
      dizer("ia", `Feito!\n- ${mudanca}`, { app: "GerencIA" });
      mudanca = null;
    } else if (/^nao\b/.test(t)) {
      mudanca = null;
      dizer("ia", "Tudo bem, não fiz nada.");
    } else if (/^(lanca|lancar|gastei|paguei)\b/.test(t) && valor) {
      const de = (/\b(?:de|na|no|com)\s+([a-z].*)$/i.exec(texto) || [])[1] || "Compra";
      const reais = Number(valor[1].replace(",", ".")).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }).replace(/\s/g, " ");
      mudanca = `Lançado: ${de.charAt(0).toUpperCase() + de.slice(1)} · ${reais} · hoje · Ana`;
      dizer("ia", `Vou fazer isto:\n- Lançar ${reais} de ${de} hoje\n\nToque em *Sim* para confirmar.`, { app: "GerencIA", confirmar: true, mudanca: `m${Date.now()}` });
    } else {
      const x = EXEMPLOS.find(([re]) => new RegExp(re).test(t));
      dizer("ia", x ? x[2] : AJUDA, x ? { app: x[1] } : {});
    }
    return conversa();
  };
  D.grava["api/conversa/nova"] = () => {
    atual = "";
    mudanca = null;
    return conversa();
  };
  D.grava["api/conversa/abrir"] = (c) => {
    if (TUDO[c.id]) atual = c.id;
    return conversa();
  };
  D.grava["api/conversa/limpar"] = () => {
    delete TUDO[atual];
    return conversa();
  };
  D.grava["api/conversa/lida"] = () => ({ nao_lidas: {} });
  D.grava["api/conversa/apagar"] = (c) => {
    LISTA.splice(0, LISTA.length, ...LISTA.filter((x) => x.id !== c.id));
    delete TUDO[c.id];
    if (atual === c.id) atual = "";
    return { ...conversa(), conversas: LISTA };
  };

  // as opções: só as que mudam a tela sozinhas; as outras dizem que aqui não se guarda
  const OPCOES = {
    ia_on: (v) => (E.ia_on = v),
    cor: (v) => (E.aparencia.cor = v),
    cor_dia: (v) => (E.aparencia.cor_dia = v),
    apagar_dias: (v) => (E.apagar_dias = v),
    recolher: (v) => (E.recolher = v),
    backup_auto: (v) => (E.backup_auto = v),
  };
  D.grava["api/config"] = (c) => {
    const nomes = Object.keys(c);
    if (!nomes.length || nomes.some((k) => !OPCOES[k])) throw new Error(NAO);
    for (const k of nomes) OPCOES[k](c[k]);
    return E;
  };
})();

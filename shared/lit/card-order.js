// A Ordem dos cartões dos três em Lit: arrastar um pela alça e pôr no lugar de outro.

/** O cartão solto no lugar de outro, na ordem inteira: os que não estão à vista, com o recurso desligado, não saem do lugar. */
export function moveCard(order, id, to) {
  const ids = [...order];
  const i = ids.indexOf(id);
  const j = ids.indexOf(to);
  if (i < 0 || j < 0 || i === j) return ids;
  ids.splice(i, 1);
  ids.splice(j, 0, id);
  return ids;
}

/**
 * Arrastar pela alça: a linha segue o dedo, as outras abrem o espaço da altura dela; ao soltar noutro lugar, drop(id, noLugarDe). Perto da borda (o título
 * e o pé, que ficam presos), a janela rola sozinha.
 */
export function dragCard(ev, drop) {
  if (ev.button > 0) return;
  const handle = ev.currentTarget;
  const row = handle.closest(".nc-row");
  const rows = [...row.parentElement.querySelectorAll(":scope > .nc-row")];
  const index = rows.indexOf(row);
  if (index < 0 || rows.length < 2) return;
  // o Alt com as setas (accessibility.js): uma posição, sem arrastar
  if (ev.type === "row-move") {
    const next = rows[index + ev.detail.step];
    if (next) drop(row.dataset.card, next.dataset.card);
    return;
  }
  ev.preventDefault();
  const sheet = row.closest(".sheet");
  const [head, foot] = [".sheet-head", ".sheet-actions"].map((q) => sheet.querySelector(`:scope > ${q}`));
  const from = sheet.scrollTop;
  const max = sheet.scrollHeight - sheet.clientHeight; // medido antes: a linha que passa do pé faria a janela crescer
  const rects = rows.map((r) => r.getBoundingClientRect());
  const mids = rects.map((r) => r.top + r.height / 2);
  const st = { y: ev.clientY, lastY: ev.clientY, target: index, raf: 0 };
  try {
    handle.setPointerCapture(ev.pointerId);
  } catch {
    /* sem captura */
  }
  row.classList.add("dragging");
  rows.forEach((r, i) => i !== index && r.classList.add("shifting"));
  const layout = () => {
    const d = st.lastY - st.y + (sheet.scrollTop - from);
    row.style.transform = `translateY(${d}px)`;
    let t = 0;
    for (let i = 0; i < rows.length; i++) if (i !== index && mids[i] < mids[index] + d) t++;
    st.target = t;
    rows.forEach((r, i) => {
      if (i === index) return;
      const goes = index < t && i > index && i <= t ? -1 : t < index && i >= t && i < index ? 1 : 0;
      r.style.transform = goes ? `translateY(${goes * rects[index].height}px)` : "";
    });
  };
  const autoScroll = () => {
    const box = sheet.getBoundingClientRect();
    const edge = 48; // meia linha das mais altas: rola quando ela encosta no título ou no pé
    const top = Math.max(box.top, head.getBoundingClientRect().bottom) + edge;
    const bottom = Math.min(box.bottom, foot.getBoundingClientRect().top) - edge;
    // só para o lado em que a linha foi: pegar a que já está na borda não rola nada
    const over = st.lastY < Math.min(st.y, top) ? st.lastY - top : st.lastY > Math.max(st.y, bottom) ? st.lastY - bottom : 0;
    const to = Math.max(0, Math.min(max, sheet.scrollTop + Math.sign(over) * Math.min(10, Math.ceil(Math.abs(over) / 6))));
    if (over && to !== sheet.scrollTop) {
      sheet.scrollTop = to;
      layout();
    }
    st.raf = requestAnimationFrame(autoScroll);
  };
  st.raf = requestAnimationFrame(autoScroll);
  const move = (e) => {
    st.lastY = e.clientY;
    layout();
  };
  const end = () => {
    cancelAnimationFrame(st.raf);
    handle.removeEventListener("pointermove", move);
    handle.removeEventListener("pointerup", end);
    handle.removeEventListener("pointercancel", end);
    rows.forEach((r) => {
      r.style.transform = "";
      r.classList.remove("dragging", "shifting");
    });
    if (st.target !== index) drop(row.dataset.card, rows[st.target].dataset.card);
  };
  handle.addEventListener("pointermove", move);
  handle.addEventListener("pointerup", end);
  handle.addEventListener("pointercancel", end);
}

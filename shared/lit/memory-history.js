// O histórico na memória: a janela de um app aberta dentro de outro não põe entradas no Voltar do celular.

const backup = (s) => {
  if (s == null) return null;
  try {
    return structuredClone(s);
  } catch {
    return JSON.parse(JSON.stringify(s));
  }
};

/**
 * O histórico na memória da página: o pushState, o replaceState, o back, o forward, o go e o state do history deste
 * documento passam a andar numa pilha daqui, com o popstate de sempre (depois, como o do navegador); o do navegador fica
 * como estava. Para a página que é só a janela: o app continua voltando da janela de dentro para a de baixo, fechando a
 * caixa de seleção e a câmera, sem pôr nenhuma entrada no histórico do navegador. Devolve {pos, tamanho}.
 */
export function historyInMemory(win = window) {
  const h = win.history;
  if (h.__naMemoria) return h.__naMemoria;
  const battery = [backup(h.state)];
  let i = 0;
  const notifies = () => {
    const state = backup(battery[i]);
    setTimeout(() => {
      const Ev = win.PopStateEvent;
      win.dispatchEvent(typeof Ev === "function" ? new Ev("popstate", { state }) : Object.assign(new win.Event("popstate"), { state }));
    }, 0);
  };
  const goTo = (n) => {
    const j = i + n;
    if (!n || j < 0 || j >= battery.length) return; // como o navegador: fora da pilha, nada
    i = j;
    notifies();
  };
  const api = {
    get pos() {
      return i;
    },
    get tamanho() {
      return battery.length;
    },
  };
  Object.defineProperty(h, "state", { configurable: true, get: () => backup(battery[i]) });
  h.pushState = (state) => {
    battery.splice(i + 1, battery.length, backup(state));
    i = battery.length - 1;
  };
  h.replaceState = (state) => {
    battery[i] = backup(state);
  };
  h.back = () => goTo(-1);
  h.forward = () => goTo(1);
  h.go = (n = 0) => goTo(Number(n) || 0);
  h.__naMemoria = api;
  return api;
}

"""A lista de todos os aparelhos do Home Assistant (/api/states), lida uma vez para as partes que aceitam a de há pouco: as pessoas, os celulares, as
IAs, a fala para texto e o Quadro. Quem precisa do estado de agora (os avisos, a chegada, a ferramenta que lê a casa) continua pedindo direto."""
import threading
import time


class StateList:
    def __init__(self, ask, now=time.time):
        """ask(timeout): pede a lista inteira."""
        self.ask, self.now = ask, now
        self.lock = threading.Lock()
        self.kept = (0.0, None)  # (quando foi pedida, a lista)
        self.turn = 0  # sobe a cada comando

    def read(self, max_age, timeout=10):
        """(a lista, quando ela foi pedida), de no máximo max_age segundos; 0, a de agora. Só para olhar: é a mesma para todos. O erro do pedido sai como
        veio, e nada fica guardado dele."""
        (at, states), turn, now = self.kept, self.turn, self.now()
        if states is not None and 0 <= now - at < max_age:
            return states, at
        states = self.ask(timeout)
        with self.lock:
            if turn == self.turn and isinstance(states, list):  # um comando no meio do pedido: a resposta pode ser a de antes dele
                self.kept = (now, states)
        return states, now

    def forget(self):
        """Depois de um comando (ou do Verificar de novo), a guardada não vale mais, nem a que está a caminho."""
        with self.lock:
            self.turn += 1
            self.kept = (0.0, None)

"""Um pedido que demora acontece uma vez só. A IA leva segundos ou minutos; nesse meio tempo o celular bloqueia, a rede troca ou o endereço
de fora da casa corta a espera: a resposta se perde no caminho, mas o servidor fez o que foi pedido e guardou. A tela manda de novo, com
o mesmo número (`pedido`), e aqui o que está em andamento responde aos dois, o que já acabou não se refaz, e o que deu erro pode ser
tentado outra vez."""
import threading
import time

STORES = 30 * 60  # segundos que um pedido que já acabou fica lembrado
WAITING = 10 * 60  # quanto o segundo espera pelo primeiro (um arquivo grande leva uns minutos)
NOT_FINISHED = "A resposta está demorando. Espere um pouco e abra a Conversa de novo."


class Once:
    def __init__(self, stashes=STORES, waits=WAITING, clock=time.monotonic):
        self.stashes, self.waits, self.clock = stashes, waits, clock
        self._lock = threading.Lock()
        self._requests = {}  # (de quem, o número) -> {acabou: Event, erro, em}; só na memória: reiniciou, começa do zero

    def make(self, who, request, func, now):
        """Faz a `funcao` uma vez por número; sem número (uma tela de antes), sempre. Quem repete recebe o `agora`, a situação lida na hora, e não
        uma cópia da resposta: no meio, outra tela pode ter mudado a conversa."""
        request = str(request or "")[:80]
        if not request:
            return func()
        key = (who, request)
        with self._lock:
            for k in [k for k, x in self._requests.items() if x["em"] is not None and self.clock() - x["em"] > self.stashes]:
                del self._requests[k]
            x = self._requests.get(key)
            first = x is None
            if first:
                x = self._requests[key] = {"acabou": threading.Event(), "erro": None, "em": None}
        if first:
            try:
                return func()
            except BaseException as e:
                x["erro"] = e
                with self._lock:
                    self._requests.pop(key, None)
                raise
            finally:
                x["em"] = self.clock()
                x["acabou"].set()
        if not x["acabou"].wait(self.waits):
            raise ValueError(NOT_FINISHED)
        if x["erro"] is not None:
            raise x["erro"]
        return now()

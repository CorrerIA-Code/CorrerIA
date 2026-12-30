"""O que a tela aberta pergunta de 45 em 45 segundos: a revisão da lista e o que muda sem mexer nela (a sincronização, o CorrerIA e o aviso dos dados)."""
from data import config, documents
from integrations import correria_economia as correria
import state


def beside(is_enabled):
    """O que a tela mostra e a revisão não conta. is_enabled: o CorrerIA ligado, do config que quem chama acabou de ler."""
    return {"dados": config.notice_data(read=False),  # O arquivo dos dados que estragou
            "sem_banco": bool(documents.DATABASE.failed),  # Os dados não passaram para o banco e seguem nos arquivos de antes
            "sync": state.SYNC, "correria": {"ligada": is_enabled, "ultimo": correria.CORRERIA_USAGE["ultimo"]}}


def now():
    """A resposta do /api/rev. A tela só pede o resto (o /api/estado) quando a revisão é maior que a dela."""
    rev, is_enabled = config.glance()
    return {"rev": rev, **beside(is_enabled)}

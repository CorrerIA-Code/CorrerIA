"""Uma função que só é procurada na hora da chamada. Serve para montar um objeto com funções de módulos que ainda estão carregando (eles se importam em
círculo) e para o teste que troca a função depois."""
import sys


def depois(modulo, nome):
    """modulo: o módulo, ou o nome dele (__name__, para uma função que vem mais abaixo no mesmo arquivo)."""
    def chamar(*args, **opcoes):
        return getattr(sys.modules[modulo] if isinstance(modulo, str) else modulo, nome)(*args, **opcoes)
    return chamar

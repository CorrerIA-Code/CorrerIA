"""Qual página gravou cada revisão da configuração: quem junta as mudanças é só ela, e o servidor recusa a versão velha."""
import state


def note_page(rev, page):
    """Guarda que a revisão foi gravada por esta página (o cabeçalho X-Pagina), para o Salvar seguinte dela não dar conflito."""
    if page:
        state.REV_PAGE[rev] = page
        for stale in sorted(state.REV_PAGE)[:-state.REV_PAGE_MAX]:
            del state.REV_PAGE[stale]


def is_stale(base, current, page):
    """A página gravou com a revisão base, e a de agora é current: alguém que não é ela gravou no meio? Então ela recebe o que está gravado, junta o que
    mudou (o mergeThree) e manda de novo."""
    return any(not page or state.REV_PAGE.get(rev) != page for rev in range(base + 1, min(current, base + state.REV_PAGE_MAX + 1) + 1))

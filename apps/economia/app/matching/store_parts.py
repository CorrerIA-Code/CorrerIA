"""De que parte do mercado é um item: a carne, o hortifrúti, a padaria, o remédio. Para o «Aqui eu não compro» de uma loja. O que não se conhece continua valendo ali.
A irmã da tela é o web/helpers/store-parts.js: mudou uma, mude a outra (o tests/test_store_parts.py compara as duas)."""
import re

from matching import same_item

PART_NAMES = {"carne": "carne", "hortifruti": "hortifrúti", "padaria": "padaria", "remedio": "remédio"}
# Vale a primeira palavra do nome: o Molho de carne não é carne
FIRST_WORDS = {
    "carne": "carne patinho alcatra picanha acem bife costela costelinha linguica frango galinha peito coxa sobrecoxa asa coxinha peixe file tilapia salmao camarao pernil lombo cupim "
             "maminha fraldinha contrafile contra musculo figado moela bisteca lagarto paleta bacalhau pescada merluza suino cordeiro",
    "hortifruti": "alface tomate cebola batata cenoura alho banana maca laranja limao mamao manga melancia melao abacaxi abacate uva morango pera pessego ameixa kiwi tangerina mexerica "
                  "bergamota ponkan goiaba maracuja abobrinha abobora berinjela pepino pimentao brocolis couve repolho rucula espinafre agriao chuchu beterraba mandioca aipim macaxeira inhame "
                  "vagem quiabo jilo rabanete gengibre salsinha cebolinha coentro manjericao hortela fruta verdura legume salada cogumelo coco cheiro",
    "padaria": "pao baguete croissant broa sonho bolo rosca ciabatta brioche",
    "remedio": "remedio medicamento comprimido pomada dipirona paracetamol ibuprofeno losartana atorvastatina sinvastatina omeprazol amoxicilina metformina enalapril loratadina nimesulida",
}
# A palavra a mais que leva o item para outra parte: o Tomate pelado e a Batata palha são da mercearia
ELSEWHERE = "molho extrato pelado po lata enlatado conserva palha frita chips congelado congelada seco seca desidratado polpa suco hamburguer forma hot peru industrializado bisnaguinha pipoca ralado vitamina agua leite oleo"
WITH_DOSE = re.compile(r"\d ?(?:mg|mcg|ui)\b", re.I | re.A)
_FIRST = {part: {same_item.singular(w) for w in said.split()} for part, said in FIRST_WORDS.items()}
_ELSEWHERE = {same_item.singular(w) for w in ELSEWHERE.split()}


def part_of(name):
    """A parte do mercado do item, ou "" quando não se sabe."""
    if WITH_DOSE.search(str(name or "")):
        return "remedio"
    words = same_item.words(name or "")
    if not words or set(words[1:]) & _ELSEWHERE:
        return ""
    return next((part for part, first in _FIRST.items() if words[0] in first), "")


def not_bought(cfg, network, name):
    """O que a casa não compra nesta loja e este item é: «carne», ou o que a pessoa escreveu. "" quando ele vale ali."""
    stores = cfg.get("lojas") if isinstance(cfg.get("lojas"), dict) else {}
    kept = stores.get("nao_compro") if isinstance(stores.get("nao_compro"), dict) else {}
    said = [s for s in kept.get(network) or [] if isinstance(s, str) and s.strip()]
    if not said:
        return ""
    part = part_of(name)
    return next((PART_NAMES.get(s, s) for s in said if s == part or s not in PART_NAMES and same_item.compare(s, name) == same_item.SAME), "")

"""O pagamento da fatura dentro de um extrato: reconhecer e tirar, para não contar duas vezes."""
import re

from services.number_text import _strip_accent

# O crédito na fatura do cartão que é o pagamento dela mesma (Pagamento online, pagamento recebido, débito automático) não é recebimento: a
# conferência deixa desmarcado, no fim, e o total da fatura não conta. Igual à tela.
_STATEMENT_PAY = re.compile(r"^(pagamento|pagto|pgto)\b|debito automatico|pagamento (recebido|online|da fatura|de fatura|efetuado)")


def majority_card(entry):
    """A leitura é de uma fatura de cartão: mais da metade das linhas no cartão."""
    return sum(1 for x in entry if isinstance(x, dict) and x.get("cartao")) > len(entry) / 2


def is_statement_payment(x, card=False):
    """A IA marcou (pagamento_fatura) ou o nome diz, num recebimento no cartão (ou numa fatura de cartão)."""
    if x.get("pagamento_fatura") is True:
        return True
    return x.get("tipo") == "receita" and (bool(x.get("cartao")) or card) and bool(_STATEMENT_PAY.search(_strip_accent(x.get("descricao"))))


def without_statement_payments(entry):
    """As linhas lidas, sem o pagamento da própria fatura."""
    entry = [x for x in entry or [] if isinstance(x, dict)]
    m = majority_card(entry)
    return [x for x in entry if not is_statement_payment(x, m)]

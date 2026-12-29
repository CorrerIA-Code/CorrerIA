"""O que o WhatsApp e o Telegram têm em comum: o código e o nome de cada canal, o endereço de quem escreve e o erro de um canal."""

NAMES = {"whatsapp": "WhatsApp", "telegram": "Telegram"}  # nos dois, a IA fica nos módulos e não abre a internet
_TELEGRAM = "tg:"  # o endereço de uma conta do Telegram; o do WhatsApp é o número da pessoa


class MessengerError(Exception):
    """str(e): a frase para a pessoa. e.technical: o que veio da rede ou do serviço, só para o registro do app."""

    def __init__(self, message, code=None, technical=""):
        super().__init__(message)
        self.code, self.technical = code, str(technical or message)


def telegram_address(account):
    return f"{_TELEGRAM}{int(account)}"


def telegram_account(address):
    """O número da conta, de volta."""
    return int(address[len(_TELEGRAM):])


def is_telegram(address):
    return str(address or "").startswith(_TELEGRAM)

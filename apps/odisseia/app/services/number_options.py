"""Os números das Configurações do OdisseIA que cada casa escolhe. O shared/house_numbers.py diz como se guardam."""
from shared import house_numbers, kept_copies

NUMBERS = {**kept_copies.NUMBERS, **kept_copies.HISTORY_NUMBERS, **kept_copies.VOICE_NUMBERS}


def all_numbers(settings):
    return {key: house_numbers.get(NUMBERS, settings, key) for key in NUMBERS}

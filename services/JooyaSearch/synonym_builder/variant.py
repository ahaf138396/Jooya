import re

SPACE = " "
HALF = "\u200c"


def generate_variants(word: str) -> set[str]:

    variants = {word}

    lower = word.lower()

    variants.add(lower)

    variants.add(word.upper())

    # نیم فاصله

    variants.add(word.replace(" ", HALF))

    variants.add(word.replace(HALF, SPACE))

    # حذف فاصله

    variants.add(word.replace(" ", ""))

    return {v.strip() for v in variants if v.strip()}
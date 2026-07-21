import re

ARABIC_MAP = {
    "ي": "ی",
    "ك": "ک",
    "ة": "ه",
    "ؤ": "و",
    "أ": "ا",
    "إ": "ا",
}

ZERO_WIDTH = "\u200c"


def normalize(text: str) -> str:
    text = text.strip()

    for old, new in ARABIC_MAP.items():
        text = text.replace(old, new)

    text = text.replace("_", " ")

    text = re.sub(r"\s+", " ", text)

    return text.lower()
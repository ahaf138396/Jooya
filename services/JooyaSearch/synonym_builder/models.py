from dataclasses import dataclass

@dataclass(slots=True)
class SynonymGroup:
    words: set[str]
from models import SynonymGroup


def merge_groups(groups: list[SynonymGroup]) -> list[SynonymGroup]:
    merged = []

    for group in groups:
        current = set(group.words)

        changed = True

        while changed:
            changed = False

            remaining = []

            for existing in merged:

                if current & existing.words:
                    current |= existing.words
                    changed = True
                else:
                    remaining.append(existing)

            merged = remaining

        merged.append(SynonymGroup(current))

    return merged
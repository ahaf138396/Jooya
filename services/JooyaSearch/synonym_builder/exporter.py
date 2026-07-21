from pathlib import Path


def export(groups, output):

    Path(output).parent.mkdir(exist_ok=True)

    with open(output, "w", encoding="utf-8") as f:

        for group in groups:

            line = ", ".join(sorted(group.words))

            f.write(line + "\n")
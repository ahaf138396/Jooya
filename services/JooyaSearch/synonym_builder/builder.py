from pathlib import Path

from loaders import load_csv
from exporter import export
from merge import merge_groups

DATA = Path("data")

groups = []

for file in DATA.glob("*.csv"):
    groups.extend(load_csv(file))

groups = [g for g in groups if len(g.words) > 1]

export(groups, "output/PersianSynonym.txt")

print(f"Groups : {len(groups)}")
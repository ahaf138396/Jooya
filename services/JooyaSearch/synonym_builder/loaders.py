import pandas as pd
from stopwords import STOP_WORDS
from models import SynonymGroup
from normalize import normalize
from variant import generate_variants   

def load_csv(path: str):

    df = pd.read_csv(path)

    groups = []

    for _, row in df.iterrows():

        values = {normalize(row["word"])}

        for item in str(row["synonyms"]).split("|"):
            item = normalize(item)
            if item in STOP_WORDS:
                continue

            if item:
                values.update(generate_variants(item))

        groups.append(SynonymGroup(values))

    return groups
"""
extractors/farsnet.py — استخراج از FarsNet (فارس‌نت)
======================================================
FarsNet يک شبکه‌ي معنايي (WordNet) فارسي است که سينست‌هاي
هم‌معنا را در قالب XML (LMF) يا TSV ذخيره مي‌کند.

پشتيباني از دو فرمت:
  1. LMF / XML  — فرمت استاندارد ISO 24613
  2. TSV simple — هر سطر: id \\t کلمه1|کلمه2|… \\t pos \\t تعريف

فايل‌ها بايد در data/farsnet/ قرار گيرند.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from config import FARSNET_DIR
from extractors import BaseExtractor
from models import SynonymGroup, POS
from normalize import normalize_word
from utils.logger import get_logger

logger = get_logger(__name__)


# ── POS mapping ───────────────────────────────────────────────────────────────

_POS_MAP: Dict[str, POS] = {
    "n":   POS.N,
    "v":   POS.V,
    "adj": POS.ADJ,
    "adv": POS.ADV,
    "pn":  POS.PN,
    "r":   POS.ADV,
    "s":   POS.ADJ,
    "a":   POS.ADJ,
}


def _map_pos(raw: Optional[str]) -> POS:
    if not raw:
        return POS.UNK
    return _POS_MAP.get(raw.strip().lower(), POS.UNK)


# ── XML / LMF Parser ──────────────────────────────────────────────────────────

def _parse_lmf(path: Path) -> List[SynonymGroup]:
    """
    Parse an LMF-style XML file.

    Expected structure (minimal)::

        <LexicalResource>
          <Lexicon>
            <LexicalEntry id="e1">
              <Lemma writtenForm="خانه" partOfSpeech="n"/>
              <Sense synset="syn001"/>
            </LexicalEntry>
            <Synset id="syn001" partOfSpeech="n">
              <Definition>...</Definition>
            </Synset>
          </Lexicon>
        </LexicalResource>
    """
    try:
        from lxml import etree  # type: ignore
    except ImportError:
        import xml.etree.ElementTree as etree  # type: ignore

    groups: Dict[str, SynonymGroup] = {}

    try:
        tree = etree.parse(str(path))
        root = tree.getroot()
    except Exception as e:
        logger.error(f"[FarsNet] Cannot parse {path.name}: {e}")
        return []

    # Namespace helper
    def tag(element) -> str:
        return element.tag.split("}")[-1] if "}" in element.tag else element.tag

    # First pass: collect synset metadata
    synset_meta: Dict[str, Dict] = {}
    for elem in root.iter():
        if tag(elem) == "Synset":
            sid = elem.get("id", "")
            if not sid:
                continue
            pos_raw = elem.get("partOfSpeech") or elem.get("pos") or ""
            defn    = None
            for child in elem:
                if tag(child) in ("Definition", "Gloss"):
                    defn = (child.text or "").strip() or None
                    break
            synset_meta[sid] = {"pos": _map_pos(pos_raw), "definition": defn}

    # Second pass: collect lemmas → synsets
    synset_words: Dict[str, List[str]] = {}
    for entry in root.iter():
        if tag(entry) != "LexicalEntry":
            continue
        lemma_text = None
        sense_synset = None
        for child in entry:
            t = tag(child)
            if t == "Lemma":
                lemma_text = child.get("writtenForm") or child.get("form") or ""
            elif t == "Sense":
                sense_synset = child.get("synset") or child.get("id") or ""
        if lemma_text and sense_synset:
            synset_words.setdefault(sense_synset, []).append(lemma_text)

    # Also handle synsets that embed words directly
    for elem in root.iter():
        if tag(elem) == "Synset":
            sid = elem.get("id", "")
            for child in elem:
                if tag(child) in ("Lemma", "Word"):
                    wf = child.get("writtenForm") or child.get("form") or child.text or ""
                    if wf.strip():
                        synset_words.setdefault(sid, []).append(wf.strip())

    # Build groups
    for sid, words in synset_words.items():
        normalised = [normalize_word(w) for w in words]
        normalised = [w for w in normalised if w]
        if len(normalised) < 2:
            continue
        meta = synset_meta.get(sid, {})
        grp  = SynonymGroup(
            words      = set(normalised),
            pos        = meta.get("pos", POS.UNK),
            definition = meta.get("definition"),
        )
        groups[sid] = grp

    logger.debug(f"[FarsNet/LMF] {path.name} → {len(groups)} synsets")
    return list(groups.values())


def _parse_tsv(path: Path) -> List[SynonymGroup]:
    """
    Parse a simple TSV file.

    Format (no header)::

        synset_id \\t word1|word2|word3 \\t pos \\t definition
        or
        word1|word2|word3   (minimal format, no ID)
    """
    groups: List[SynonymGroup] = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            # Detect format
            if len(parts) == 1:
                # Only words, pipe-separated
                raw_words = parts[0].split("|")
                pos_raw   = ""
                defn      = None
            elif len(parts) == 2:
                # words | pos
                raw_words = parts[0].split("|")
                pos_raw   = parts[1]
                defn      = None
            else:
                # id | words | pos | definition
                raw_words = parts[1].split("|")
                pos_raw   = parts[2] if len(parts) > 2 else ""
                defn      = parts[3].strip() if len(parts) > 3 else None

            normalised = [normalize_word(w) for w in raw_words]
            normalised = [w for w in normalised if w]
            if len(normalised) < 2:
                continue
            groups.append(SynonymGroup(
                words      = set(normalised),
                pos        = _map_pos(pos_raw),
                definition = defn,
            ))

    logger.debug(f"[FarsNet/TSV] {path.name} → {len(groups)} groups")
    return groups


# ── Extractor ─────────────────────────────────────────────────────────────────

class FarsNetExtractor(BaseExtractor):
    """Extracts synonym groups from FarsNet data files."""

    source_name = "farsnet"
    priority    = 5

    def __init__(self, data_dir: Path = FARSNET_DIR) -> None:
        self.data_dir = data_dir

    def extract(self) -> List[SynonymGroup]:
        if not self.data_dir.exists():
            logger.warning(
                f"[FarsNet] پوشه داده وجود ندارد: {self.data_dir}\n"
                "          فايل‌هاي FarsNet را در data/farsnet/ قرار دهيد."
            )
            return []

        all_groups: List[SynonymGroup] = []

        for path in sorted(self.data_dir.iterdir()):
            suffix = path.suffix.lower()
            if suffix in (".xml", ".lmf"):
                groups = _parse_lmf(path)
            elif suffix in (".tsv", ".txt", ".tab"):
                groups = _parse_tsv(path)
            else:
                continue

            for g in groups:
                g.sources = {"farsnet"}
                g.priority = self.priority
            all_groups.extend(groups)

        logger.info(f"[FarsNet] مجموع: {len(all_groups)} گروه")
        return all_groups

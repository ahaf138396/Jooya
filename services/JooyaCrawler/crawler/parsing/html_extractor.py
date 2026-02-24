from __future__ import annotations

import re
import copy
import logging
import os
import hashlib
from dataclasses import dataclass
from collections import Counter
from typing import List, Tuple, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup, FeatureNotFound, Tag

from crawler.parsing.block_ranker import BlockFeatures, BlockRanker
from crawler.parsing.domain_profiles import DomainPruneProfile
from crawler.parsing.sentence_ranker import SentenceFeatures, SentenceRanker
from crawler.utils.config_loader import load_config

# --- Constants ---
NOISE_TAGS = (
    "script", "style", "noscript",
    "nav", "footer", "header", "aside",
    "form", "iframe", "svg", "path"
)

CANDIDATE_TAGS = ("article", "main", "section", "div")
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
LINK_HEAVY_RATIO = 0.45
LINK_HEAVY_MAX_TEXT_LEN = 280
POSITIVE_CONTAINER_KEYWORDS = ("content", "article", "post", "entry", "body", "main")
NEGATIVE_CONTAINER_KEYWORDS = ("sidebar", "widget", "related", "comment", "footer", "nav", "menu")
NOISY_CONTAINER_KEYWORDS = (
    "ad",
    "ads",
    "advert",
    "promo",
    "sponsor",
    "banner",
    "popup",
    "newsletter",
    "subscribe",
    "social",
    "share",
)
HIDDEN_CLASS_HINTS = (
    "hidden",
    "sr-only",
    "visually-hidden",
    "d-none",
)
POSITIVE_ARIA_ROLES = ("main", "article", "document", "region")
NEGATIVE_ARIA_ROLES = ("navigation", "complementary", "banner", "contentinfo", "search")
PUNCTUATION_CHARS = set(".,!?؟،؛:؛")

JUNK_LINE_RE = re.compile(
    r"^(?:"
    r"(?:اشتراک|share|برچسب(?:\s*ها)?|tags?|مطالب مرتبط|related|بیشتر بخوانید|read more)"
    r"(?:\s*[:：\-]\s*.*)?"
    r"|(?:منبع|source|نویسنده|author)(?:\s*[:：\-]\s*\S.{0,80})?"
    r"|©(?:\s*\d{4})?(?:\s+\S+){0,6}"
    r")$",
    re.I,
)
PERSIAN_SENTENCE_SPLIT_RE = re.compile(
    r"(?<=[\.\!\؟\?])\s+"
)

SHORT_LINE_RE = re.compile(
    r"^(?:"
    r"(?:بیشتر بخوانید|ادامه مطلب|مشاهده|کلیک کنید|اینجا|منبع|نویسنده|read more|source|author)"
    r"(?:\s*[:：\-]\s*.*)?"
    r"|(?:اشتراک|share|برچسب(?:\s*ها)?|tags?|مطالب مرتبط|related)(?:\s*[:：\-]\s*.*)?"
    r")$",
    re.I,
)

DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670\u0640]")
WORD_RE = re.compile(r"\w+", re.UNICODE)
PERSIAN_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.I)
LOGGER = logging.getLogger(__name__)
NOISY_SENTENCE_WORDS = {
    "تبلیغ",
    "تبلیغات",
    "اسپانسر",
    "اسپانسری",
    "کلیک",
    "خرید",
    "ویژه",
    "اشتراک",
    "عضویت",
    "discount",
    "offer",
    "sponsored",
    "advertisement",
}

@dataclass
class ExtractedLink:
    url: str
    anchor_text: str
    nofollow: bool = False

@dataclass
class ExtractionResult:
    title: str
    text: str
    links: List[ExtractedLink]
    canonical: str
    html_length: int
    text_length: int
    meta_description: str
    link_density: float
    list_stats: Tuple[int, float]
    block_fingerprints: dict[str, int] | None = None
    block_heuristic_scores: list[float] | None = None
    block_ml_probabilities: list[float] | None = None
    block_ensemble_scores: list[float] | None = None
    sentence_total_count: int = 0
    sentence_kept_count: int = 0
    ml_block_attempted: bool = False
    ml_block_fallback_used: bool = False
    ml_sentence_attempted: bool = False
    ml_sentence_fallback_used: bool = False
    extraction_method: str = "heuristic|sentence_rule"


@dataclass(frozen=True)
class ParserDomainContext:
    frequent_fingerprints: frozenset[str]
    min_text_length: int = 120
    repeat_threshold: int = 3

class PageProcessor:
    def __init__(
        self,
        html: str,
        base_url: str,
        debug_audit: bool = False,
        domain_profile: Optional[DomainPruneProfile] = None,
        domain_context: Optional[ParserDomainContext] = None,
    ):
        config = load_config()
        use_ml_block_ranker = config.use_ml_block_ranker
        if os.getenv("USE_ML_BLOCK_RANKER") is not None:
            use_ml_block_ranker = os.getenv("USE_ML_BLOCK_RANKER", "false").lower() in {
                "1",
                "true",
                "yes",
                "on",
            }

        ml_model_path = os.getenv("ML_MODEL_PATH") or config.ml_model_path
        ml_inference_backend = (
            os.getenv("INFERENCE_BACKEND")
            or os.getenv("ML_MODEL_TYPE")
            or config.inference_backend
            or "auto"
        )
        ml_device_preference = (
            os.getenv("DEVICE_PREFERENCE")
            or os.getenv("ML_DEVICE_PREFERENCE")
            or config.device_preference
            or "auto"
        )
        ml_enable_cuda = (
            os.getenv("ENABLE_CUDA")
            or os.getenv("ML_ENABLE_CUDA")
            or str(config.enable_cuda)
        ).lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

        ml_threshold = config.ml_threshold if config.ml_threshold is not None else 0.5
        ml_threshold_env = os.getenv("ML_THRESHOLD")
        if ml_threshold_env is not None:
            try:
                ml_threshold = float(ml_threshold_env)
            except ValueError:
                ml_threshold = 0.5

        self._block_ranker = BlockRanker(
            use_ml=use_ml_block_ranker,
            model_path=ml_model_path,
            inference_backend=ml_inference_backend,
            device_preference=ml_device_preference,
            enable_cuda=ml_enable_cuda,
        )
        self._ml_threshold = float(ml_threshold)

        heuristic_weight = float(os.getenv("ENSEMBLE_HEURISTIC_WEIGHT", config.ensemble_heuristic_weight))
        ml_weight = float(os.getenv("ENSEMBLE_ML_WEIGHT", config.ensemble_ml_weight))
        if heuristic_weight < 0:
            heuristic_weight = 0.0
        if ml_weight < 0:
            ml_weight = 0.0
        if heuristic_weight == 0 and ml_weight == 0:
            heuristic_weight, ml_weight = 0.45, 0.55
        self._ensemble_heuristic_weight = heuristic_weight
        self._ensemble_ml_weight = ml_weight

        use_ml_sentence_ranker = os.getenv("USE_ML_SENTENCE_RANKER", "false").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        sentence_model_path = os.getenv("SENTENCE_ML_MODEL_PATH")
        sentence_threshold = 0.7
        sentence_threshold_env = os.getenv("SENTENCE_ML_THRESHOLD")
        if sentence_threshold_env is not None:
            try:
                sentence_threshold = float(sentence_threshold_env)
            except ValueError:
                sentence_threshold = 0.7

        self._sentence_ranker = SentenceRanker(
            use_ml=use_ml_sentence_ranker,
            model_path=sentence_model_path,
        )
        self._sentence_ml_threshold = sentence_threshold

        self.raw_html = html
        self.base_url = base_url
        self.debug_audit = debug_audit
        self.domain_profile = domain_profile
        self.domain_context = domain_context
        self.audit_events: list[str] = []
        self._page_fingerprint_counts: Counter[str] = Counter()

        self._raw_soup: Optional[BeautifulSoup] = None
        self._work_soup: Optional[BeautifulSoup] = None
        self._text_cache: Optional[str] = None
        self._selected_blocks: Optional[list[Tag]] = None
        self._selected_link_text_cache: Optional[str] = None
        self._merged_text_cache: Optional[str] = None
        self._selected_heuristic_scores: list[float] = []
        self._selected_ml_probabilities: list[float] = []
        self._selected_ensemble_scores: list[float] = []
        self._sentence_total_count = 0
        self._sentence_kept_count = 0
        self._block_ml_enabled = bool(use_ml_block_ranker)
        self._block_ml_fallback_used = bool(use_ml_block_ranker and not self._block_ranker.is_available)
        self._sentence_ml_enabled = bool(use_ml_sentence_ranker)
        self._sentence_ml_fallback_used = bool(use_ml_sentence_ranker and not self._sentence_ranker.is_available)

    def _audit(self, reason: str, snippet: str = "") -> None:
        if not self.debug_audit:
            return
        msg = reason if not snippet else f"{reason} | {snippet[:180]}"
        self.audit_events.append(msg)
        LOGGER.debug("html_extractor_audit: %s", msg)

    # ---------- Soup ----------
    def _build_soup(self) -> BeautifulSoup:
        try:
            return BeautifulSoup(self.raw_html, "lxml")
        except FeatureNotFound:
            return BeautifulSoup(self.raw_html, "html.parser")

    @property
    def raw_soup(self) -> BeautifulSoup:
        if self._raw_soup is None:
            self._raw_soup = self._build_soup()
        return self._raw_soup

    @property
    def work_soup(self) -> BeautifulSoup:
        if self._work_soup is None:
            self._work_soup = copy.deepcopy(self.raw_soup)
        return self._work_soup

    # ---------- Meta ----------
    def get_title(self) -> str:
        t = self.raw_soup.title
        return t.string.strip() if t and t.string else ""

    def get_canonical(self) -> str:
        tag = self.raw_soup.find("link", rel=lambda x: x and "canonical" in x.lower())
        if tag and tag.get("href"):
            return urljoin(self.base_url, tag["href"].strip())
        return ""

    def get_meta_description(self) -> str:
        meta = self.raw_soup.find("meta", attrs={"name": "description"})
        return meta["content"].strip() if meta and meta.get("content") else ""

    # ---------- Links ----------
    def extract_links(self) -> List[ExtractedLink]:
        links: list[ExtractedLink] = []
        seen = set()

        root = self.raw_soup.body or self.raw_soup
        for a in root.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
                continue

            url = urljoin(self.base_url, href).split("#")[0]
            if url in seen:
                continue
            seen.add(url)

            text = " ".join(a.get_text().split())[:200]
            rel = a.get("rel", [])
            nofollow = "nofollow" in rel if isinstance(rel, list) else "nofollow" in str(rel)

            links.append(ExtractedLink(url=url, anchor_text=text, nofollow=nofollow))

        return links

    # ---------- Stats ----------
    def get_list_stats(self) -> Tuple[int, float]:
        ul = self.raw_soup.find_all("ul")
        li = self.raw_soup.find_all("li")
        if not li:
            return len(ul), 0.0
        li_with_links = sum(1 for x in li if x.find("a"))
        return len(ul), li_with_links / len(li)

    def get_link_density(self, text: str) -> float:
        if not text:
            return 0.0

        # Ensure work_soup is pruned and content extraction is done
        if self._text_cache is None:
            _ = self.extract_content()

        if self._selected_link_text_cache is not None:
            link_text = self._selected_link_text_cache
        else:
            selected_blocks = self._selected_blocks or []
            link_text = " ".join(
                a.get_text(" ", strip=True)
                for block in selected_blocks
                for a in block.find_all("a")
            )
        link_text = self._clean(link_text)

        return len(link_text) / max(len(text), 1)

    # ---------- Content ----------
    def _merge_adjacent_blocks(
            self,
            blocks: list[tuple[float, int, str, Tag]],
            max_gap: int = 1,
            max_dom_distance: int = 3,
            min_merge_len: int = 80,
    ) -> list[str]:
        """
        Merge adjacent content blocks based on DOM proximity.
        blocks: (score, index, text, tag)
        """
        if not blocks:
            return []

        merged: list[str] = []
        buffer_text = blocks[0][2]
        last_idx = blocks[0][1]
        last_tag = blocks[0][3]

        for _, idx, text, tag in blocks[1:]:
            gap = idx - last_idx
            shared_parent = tag.parent is last_tag.parent
            dom_distance = abs(self._dom_depth(tag) - self._dom_depth(last_tag)) + gap
            structurally_similar = shared_parent and dom_distance <= max_dom_distance

            if gap <= max_gap or structurally_similar:
                combined_len = len(buffer_text) + len(text)
                if combined_len >= min_merge_len:
                    buffer_text += "\n\n" + text
                    last_idx = idx
                    last_tag = tag
                    continue

            merged.append(buffer_text)
            buffer_text = text
            last_idx = idx
            last_tag = tag

        merged.append(buffer_text)
        return merged

    @staticmethod
    def _normalize_scores(scores: list[float]) -> list[float]:
        if not scores:
            return []
        min_score = min(scores)
        max_score = max(scores)
        if max_score <= min_score:
            return [1.0 for _ in scores]
        return [(score - min_score) / (max_score - min_score) for score in scores]

    def _compute_ensemble_score(self, heuristic_norm: float, ml_prob: Optional[float]) -> float:
        weighted = 0.0
        weight_sum = 0.0

        if self._ensemble_heuristic_weight > 0:
            weighted += heuristic_norm * self._ensemble_heuristic_weight
            weight_sum += self._ensemble_heuristic_weight

        if ml_prob is not None and self._ensemble_ml_weight > 0:
            weighted += ml_prob * self._ensemble_ml_weight
            weight_sum += self._ensemble_ml_weight

        if weight_sum <= 0:
            return heuristic_norm

        return weighted / weight_sum

    def extract_content(self) -> str:
        if self._text_cache is not None:
            return self._text_cache

        soup = self.work_soup

        for tag in soup(NOISE_TAGS):
            tag.decompose()

        self._prune_hidden_content(soup)
        self._apply_domain_profile_prune(soup)
        self._prune_boilerplate(soup)

        root = soup.body or soup
        blocks: list[tuple[float, float, int, str, Tag, Optional[float], float]] = []

        for idx, block in enumerate(root.find_all(CANDIDATE_TAGS)):
            text = self._clean(block.get_text(" ", strip=True))
            if len(text) < 25:
                self._audit("drop-block:too-short", text)
                continue

            fingerprint = self._build_block_fingerprint(text)
            if fingerprint:
                self._page_fingerprint_counts[fingerprint] += 1
                if self.domain_context and fingerprint in self.domain_context.frequent_fingerprints:
                    self._audit(
                        f"drop-block:domain-repeated-fingerprint>={self.domain_context.repeat_threshold}",
                        text,
                    )
                    continue

            if self._is_link_heavy(block, text):
                self._audit("drop-block:link-heavy", text)
                continue

            features = self._extract_block_features(block, text)
            score = self._score_block(block, idx, features)

            link_text = " ".join(a.get_text(" ", strip=True) for a in block.find_all("a"))
            link_ratio = len(link_text) / max(len(text), 1)
            word_count = len(text.split())
            sentence_count = len(re.findall(r"[\.\!\؟\?]", text))
            heading_count = len(block.find_all(HEADINGS))
            punctuation_count = len(re.findall(r"[\.,،؛:\!\؟\?]", text))
            punctuation_ratio = punctuation_count / max(len(text), 1)
            tag_prior = 1.0 if block.name in ("article", "main") else 0.0

            features = BlockFeatures(
                text_length=float(len(text)),
                link_ratio=float(link_ratio),
                word_count=float(word_count),
                sentence_count=float(sentence_count),
                heading_count=float(heading_count),
                tag_prior=float(tag_prior),
                punctuation_ratio=float(punctuation_ratio),
                aria_role_score=float(features["aria_role_score"]),
                data_hint_score=float(features["data_hint_score"]),
                cta_to_text_ratio=float(features["cta_to_text_ratio"]),
                repeated_class_count=float(features["repeated_class_count"]),
                noisy_kw_hits=float(features["noisy_kw_hits"]),
            )

            ml_prob = self._block_ranker.predict_main_content_probability(features)
            blocks.append((score, 0.0, idx, text, block, ml_prob, 0.0))

        if not blocks:
            self._text_cache = ""
            self._selected_blocks = []
            self._selected_link_text_cache = ""
            self._merged_text_cache = ""
            self._selected_heuristic_scores = []
            self._selected_ml_probabilities = []
            self._selected_ensemble_scores = []
            return ""

        heuristic_scores = [x[0] for x in blocks]
        normalized_scores = self._normalize_scores(heuristic_scores)

        scored_blocks: list[tuple[float, float, int, str, Tag, Optional[float], float]] = []
        for block_data, heuristic_norm in zip(blocks, normalized_scores):
            heuristic_score, _, idx, text, block, ml_prob, _ = block_data
            ensemble_score = self._compute_ensemble_score(heuristic_norm=heuristic_norm, ml_prob=ml_prob)
            scored_blocks.append((heuristic_score, heuristic_norm, idx, text, block, ml_prob, ensemble_score))

        ml_supported_blocks = [x for x in scored_blocks if x[5] is not None]
        ensemble_pool = scored_blocks
        if self._block_ranker.is_available and ml_supported_blocks:
            confident_ml_blocks = [x for x in ml_supported_blocks if float(x[5]) >= self._ml_threshold]
            if confident_ml_blocks:
                ensemble_pool = confident_ml_blocks

        top_blocks = sorted(ensemble_pool, key=lambda x: (x[6], x[5] if x[5] is not None else -1.0, x[1]), reverse=True)[:5]
        top_blocks = self._dedupe_overlapping_blocks(top_blocks)

        # 2. Sort by DOM order
        top_blocks.sort(key=lambda x: x[2])

        # 3. Merge adjacent blocks
        merged_blocks = self._merge_adjacent_blocks(
            [(heuristic_score, idx, text, block) for heuristic_score, _, idx, text, block, _, _ in top_blocks]
        )
        self._selected_blocks = [block for _, _, _, _, block, _, _ in top_blocks]
        self._selected_heuristic_scores = [heuristic_norm for _, heuristic_norm, _, _, _, _, _ in top_blocks]
        self._selected_ml_probabilities = [float(ml_prob) for _, _, _, _, _, ml_prob, _ in top_blocks if ml_prob is not None]
        self._selected_ensemble_scores = [ensemble for _, _, _, _, _, _, ensemble in top_blocks]
        self._selected_link_text_cache = self._clean(
            " ".join(
                a.get_text(" ", strip=True)
                for block in self._selected_blocks
                for a in block.find_all("a")
            )
        )

        # 4. Final cleanup
        lines = []
        seen = set()
        for t in merged_blocks:
            t = self._clean(t)
            if not t:
                continue
            if self._is_contextual_junk_line(t):
                self._audit("drop-line:junk-pattern", t)
                continue
            if t in seen:
                self._audit("drop-line:duplicate", t)
                continue
            seen.add(t)
            lines.append(t)

        raw = "\n\n".join(lines)
        ranked = self._rank_and_filter_sentences(raw)
        self._merged_text_cache = ranked
        cleaned = self._sentence_cleanup(ranked)
        self._text_cache = cleaned
        return cleaned

    def _rank_and_filter_sentences(self, text: str) -> str:
        if not text:
            self._sentence_total_count = 0
            self._sentence_kept_count = 0
            return ""
        sentences = [s.strip() for s in re.split(PERSIAN_SENTENCE_SPLIT_RE, text) if s.strip()]
        self._sentence_total_count = len(sentences)
        if not sentences:
            self._sentence_kept_count = 0
            return text

        if not self._sentence_ranker.is_available:
            self._sentence_kept_count = len(sentences)
            return text

        filtered: list[str] = []
        lowered_sentences = [s.lower() for s in sentences]
        link_terms = set(WORD_RE.findall((self._selected_link_text_cache or "").lower()))

        for idx, sentence in enumerate(sentences):
            features = self._build_sentence_features(sentence, lowered_sentences, idx, link_terms)
            noise_prob = self._sentence_ranker.predict_noise_probability(features)
            if noise_prob is None:
                self._sentence_ml_fallback_used = True
                self._sentence_kept_count = len(sentences)
                return text
            if noise_prob >= self._sentence_ml_threshold:
                self._audit(f"drop-sentence:ml-noise>={self._sentence_ml_threshold:.2f}", sentence)
                continue
            filtered.append(sentence)

        if not filtered:
            self._sentence_kept_count = len(sentences)
            return text
        self._sentence_kept_count = len(filtered)
        return "\n".join(filtered)

    def get_extraction_method(self) -> str:
        block_method = "heuristic"
        if self._block_ranker.is_available and self._selected_ml_probabilities:
            block_method = "ml_ensemble"
        elif self._block_ml_enabled and self._block_ml_fallback_used:
            block_method = "heuristic_fallback"

        sentence_method = "sentence_rule"
        if self._sentence_ranker.is_available:
            sentence_method = "sentence_ml"
        elif self._sentence_ml_enabled and self._sentence_ml_fallback_used:
            sentence_method = "sentence_fallback"

        return f"{block_method}|{sentence_method}"

    def _build_sentence_features(
            self,
            sentence: str,
            lowered_sentences: list[str],
            idx: int,
            link_terms: set[str],
    ) -> SentenceFeatures:
        words = WORD_RE.findall(sentence.lower())
        word_count = max(len(words), 1)

        noisy_hits = sum(1 for w in words if w in NOISY_SENTENCE_WORDS)
        noisy_word_ratio = noisy_hits / word_count

        url_hits = len(URL_RE.findall(sentence))
        link_word_hits = sum(1 for w in words if w in link_terms)
        link_ratio = (url_hits + link_word_hits) / word_count

        unique_ratio = len(set(words)) / word_count
        repeated_sentence_count = sum(1 for s in lowered_sentences if s == lowered_sentences[idx])
        repetition_ratio = min(1.0, (1.0 - unique_ratio) + (repeated_sentence_count - 1) * 0.25)

        return SentenceFeatures(
            link_ratio=float(link_ratio),
            noisy_word_ratio=float(noisy_word_ratio),
            sentence_length=float(len(sentence)),
            repetition_ratio=float(repetition_ratio),
        )

    def _extract_block_features(self, block: Tag, text: str) -> dict[str, float]:
        text_len = len(text)
        word_count = max(len(text.split()), 1)
        link_text = " ".join(a.get_text(" ", strip=True) for a in block.find_all("a"))
        link_ratio = len(link_text) / max(text_len, 1)
        punctuation_count = sum(1 for ch in text if ch in PUNCTUATION_CHARS)
        punctuation_density = punctuation_count / max(text_len, 1)
        heading_presence = 1.0 if block.find(HEADINGS) else 0.0
        link_count = len(block.find_all("a"))
        button_count = len(block.find_all("button"))
        cta_to_text_ratio = (link_count + button_count) / word_count

        class_names = block.get("class", [])
        class_text = " ".join(class_names) if isinstance(class_names, list) else str(class_names)
        id_text = str(block.get("id", ""))
        container_signature = f"{class_text} {id_text}".lower()
        positive_kw_hits = sum(1 for kw in POSITIVE_CONTAINER_KEYWORDS if kw in container_signature)
        negative_kw_hits = sum(1 for kw in NEGATIVE_CONTAINER_KEYWORDS if kw in container_signature)

        dom_depth = float(self._dom_depth(block))
        sibling_similar_count = float(
            sum(1 for sib in block.find_previous_siblings(block.name))
            + sum(1 for sib in block.find_next_siblings(block.name))
        )
        direct_children = [child for child in block.children if isinstance(child, Tag)]
        text_to_children_ratio = text_len / max(len(direct_children), 1)

        aria_role = str(block.get("role", "")).strip().lower()
        aria_role_score = 0.0
        if aria_role in POSITIVE_ARIA_ROLES:
            aria_role_score = 1.0
        elif aria_role in NEGATIVE_ARIA_ROLES:
            aria_role_score = -1.0

        data_hints = 0.0
        for attr, value in block.attrs.items():
            if not attr.startswith("data-"):
                continue
            attr_value = " ".join(value) if isinstance(value, list) else str(value)
            signature = f"{attr} {attr_value}".lower()
            data_hints += float(sum(1 for kw in POSITIVE_CONTAINER_KEYWORDS if kw in signature))
            data_hints -= float(sum(1 for kw in NEGATIVE_CONTAINER_KEYWORDS if kw in signature))

        all_class_tokens: list[str] = []
        for node in block.find_all(True):
            node_classes = node.get("class", [])
            if isinstance(node_classes, list):
                all_class_tokens.extend(str(cls).lower() for cls in node_classes if cls)
            elif node_classes:
                all_class_tokens.append(str(node_classes).lower())
        class_counter = Counter(all_class_tokens)
        repeated_class_count = float(sum(1 for _, count in class_counter.items() if count > 1))

        noisy_kw_hits = float(sum(1 for kw in NOISY_CONTAINER_KEYWORDS if kw in container_signature))

        return {
            "text_len": float(text_len),
            "link_ratio": link_ratio,
            "punctuation_density": punctuation_density,
            "heading_presence": heading_presence,
            "positive_kw_hits": float(positive_kw_hits),
            "negative_kw_hits": float(negative_kw_hits),
            "dom_depth": dom_depth,
            "sibling_similar_count": sibling_similar_count,
            "text_to_children_ratio": text_to_children_ratio,
            "aria_role_score": aria_role_score,
            "data_hint_score": data_hints,
            "cta_to_text_ratio": cta_to_text_ratio,
            "repeated_class_count": repeated_class_count,
            "noisy_kw_hits": noisy_kw_hits,
        }

    def _score_block(self, block: Tag, idx: int, features: dict[str, float]) -> float:
        weights = {
            "text_len": 1.0,
            "link_ratio": -220.0,
            "punctuation_density": 180.0,
            "heading_presence": 90.0,
            "positive_kw_hits": 55.0,
            "negative_kw_hits": -80.0,
            "dom_depth": -2.0,
            "sibling_similar_count": -6.0,
            "text_to_children_ratio": 0.2,
            "aria_role_score": 70.0,
            "data_hint_score": 35.0,
            "cta_to_text_ratio": -45.0,
            "repeated_class_count": -9.0,
            "noisy_kw_hits": -55.0,
            "tag_bonus": 120.0,
            "idx_penalty": -0.03,
        }

        score = sum(features[k] * weights[k] for k in features)
        if block.name in ("article", "main"):
            score += weights["tag_bonus"]

        return score + (idx * weights["idx_penalty"])

    @staticmethod
    def _dom_depth(tag: Tag) -> int:
        depth = 0
        parent = tag.parent
        while isinstance(parent, Tag):
            depth += 1
            parent = parent.parent
        return depth

    def extract_raw_stats(self) -> dict:
        text = self.raw_soup.get_text(" ", strip=True)
        text = self._clean(text)

        ul_count, li_ratio = self.get_list_stats()

        return {
            "raw_text_length": len(text),
            "link_density_raw": self.get_link_density(text),
            "ul_count": ul_count,
            "li_link_ratio": li_ratio,
            "title_length": len(self.get_title()),
        }

    # ---------- Helpers ----------
    def _apply_domain_profile_prune(self, soup: BeautifulSoup) -> None:
        if not self.domain_profile:
            return

        selectors: list[str] = [*self.domain_profile.class_selectors, *self.domain_profile.id_selectors]
        for selector in selectors:
            for node in soup.select(selector):
                if node.parent is None:
                    continue
                self._audit(f"drop-domain-profile:{selector}", node.get_text(" ", strip=True))
                node.decompose()

    def _prune_boilerplate(self, soup: BeautifulSoup):
        for div in soup.find_all("div"):
            text = div.get_text(strip=True)
            links = div.find_all("a")
            if links:
                link_text = " ".join(a.get_text(strip=True) for a in links)
                link_ratio = len(link_text) / max(len(text), 1)
                if link_ratio <= 0.6 or len(text) >= 150:
                    continue

                if self._has_content_markers(div, text):
                    self._audit("keep-boilerplate:content-markers", text)
                    continue

                non_link_word_ratio = self._non_link_word_ratio(div)
                if non_link_word_ratio >= 0.45:
                    self._audit(f"keep-boilerplate:non-link-words={non_link_word_ratio:.2f}", text)
                    continue

                if div.parent is not None:
                    self._audit(f"drop-boilerplate:link-ratio={link_ratio:.2f}", text)
                    div.decompose()

    @staticmethod
    def _has_content_markers(tag: Tag, text: str) -> bool:
        if tag.find(("p", "h2", "h3")):
            return True
        if re.search(r"[\.!؟?؛،:]", text):
            return True
        return False

    @staticmethod
    def _non_link_word_ratio(tag: Tag) -> float:
        total_words = WORD_RE.findall(tag.get_text(" ", strip=True))
        if not total_words:
            return 0.0
        link_words = WORD_RE.findall(" ".join(a.get_text(" ", strip=True) for a in tag.find_all("a")))
        return max(len(total_words) - len(link_words), 0) / len(total_words)

    def _is_link_heavy(self, tag: Tag, text: str) -> bool:
        if not text:
            return True
        link_text = " ".join(a.get_text(" ", strip=True) for a in tag.find_all("a"))
        return (len(link_text) / len(text)) >= LINK_HEAVY_RATIO and len(text) < LINK_HEAVY_MAX_TEXT_LEN

    def _sentence_cleanup(self, text: str) -> str:
        """
        Persian-aware sentence cleanup.
        """
        if not text:
            return ""

        text = self._normalize_persian_text(text)

        sentences = re.split(PERSIAN_SENTENCE_SPLIT_RE, text)
        adaptive_min_len = self._adaptive_sentence_min_len(sentences)

        cleaned: list[str] = []
        for s in sentences:
            s = s.strip()
            if len(s) < adaptive_min_len:
                self._audit(f"drop-sentence:too-short<{adaptive_min_len}", s)
                continue
            if self._is_contextual_short_line(s):
                self._audit("drop-sentence:short-contextual-pattern", s)
                continue
            cleaned.append(s)

        if cleaned:
            return "\n".join(cleaned)
        return self._clean(text)

    def _prune_hidden_content(self, soup: BeautifulSoup) -> None:
        for node in soup.find_all(True):
            if node.parent is None:
                continue

            if node.has_attr("hidden"):
                self._audit("drop-hidden:hidden-attr", node.get_text(" ", strip=True))
                node.decompose()
                continue

            aria_hidden = str(node.get("aria-hidden", "")).strip().lower()
            if aria_hidden == "true":
                self._audit("drop-hidden:aria-hidden", node.get_text(" ", strip=True))
                node.decompose()
                continue

            style = str(node.get("style", "")).replace(" ", "").lower()
            if "display:none" in style or "visibility:hidden" in style:
                self._audit("drop-hidden:inline-style", node.get_text(" ", strip=True))
                node.decompose()
                continue

            classes = node.get("class", [])
            class_tokens = classes if isinstance(classes, list) else str(classes).split()
            class_signature = " ".join(str(cls).lower() for cls in class_tokens)
            if any(hint in class_signature for hint in HIDDEN_CLASS_HINTS):
                self._audit("drop-hidden:class-hint", node.get_text(" ", strip=True))
                node.decompose()

    def _dedupe_overlapping_blocks(
        self,
        blocks: list[tuple[float, float, int, str, Tag, Optional[float], float]],
    ) -> list[tuple[float, float, int, str, Tag, Optional[float], float]]:
        selected: list[tuple[float, float, int, str, Tag, Optional[float], float]] = []
        normalized_texts: list[str] = []

        for item in blocks:
            _, _, _, text, tag, _, _ = item
            normalized = self._normalize_persian_text(text).lower()

            duplicate = False
            for selected_item, selected_normalized in zip(selected, normalized_texts):
                selected_tag = selected_item[4]
                if tag is selected_tag:
                    duplicate = True
                    break

                if tag in selected_tag.descendants or selected_tag in tag.descendants:
                    if normalized == selected_normalized:
                        self._audit("drop-block:ancestor-descendant-duplicate", text)
                        duplicate = True
                        break

                shorter = min(len(normalized), len(selected_normalized))
                if shorter >= 80 and (normalized in selected_normalized or selected_normalized in normalized):
                    self._audit("drop-block:text-overlap-duplicate", text)
                    duplicate = True
                    break

            if duplicate:
                continue

            selected.append(item)
            normalized_texts.append(normalized)

        return selected

    def _build_block_fingerprint(self, text: str, ngram_size: int = 4) -> Optional[str]:
        min_len = self.domain_context.min_text_length if self.domain_context else 120
        if len(text) < min_len:
            return None

        normalized = self._normalize_persian_text(text).lower()
        tokens = WORD_RE.findall(normalized)
        if len(tokens) < ngram_size:
            return None

        ngrams = [" ".join(tokens[idx: idx + ngram_size]) for idx in range(len(tokens) - ngram_size + 1)]
        if not ngrams:
            return None

        sampled = sorted(set(ngrams))[:24]
        digest = hashlib.sha1("||".join(sampled).encode("utf-8")).hexdigest()
        return digest

    def _adaptive_sentence_min_len(self, sentences: list[str]) -> int:
        lengths = [len(s.strip()) for s in sentences if s.strip()]
        if not lengths:
            return 20

        avg_len = sum(lengths) / len(lengths)
        persian_chars = sum(len(PERSIAN_CHAR_RE.findall(s)) for s in sentences)
        latin_chars = sum(sum(1 for ch in s if "a" <= ch.lower() <= "z") for s in sentences)
        is_persian_heavy = persian_chars >= latin_chars

        factor = 0.42 if is_persian_heavy else 0.35
        min_len = int(avg_len * factor)
        return max(10, min(min_len, 28))

    @staticmethod
    def _is_contextual_short_line(line: str) -> bool:
        compact = line.strip()
        if len(compact) > 90:
            return False
        if not SHORT_LINE_RE.match(compact):
            return False

        words = WORD_RE.findall(compact)
        if len(words) <= 7:
            return True
        return bool(re.search(r"[:：\-]", compact)) and len(words) <= 12

    @staticmethod
    def _is_contextual_junk_line(line: str) -> bool:
        compact = line.strip()
        if len(compact) > 140:
            return False
        if not JUNK_LINE_RE.match(compact):
            return False
        words = WORD_RE.findall(compact)
        return len(words) <= 16

    @staticmethod
    def _clean(text: str) -> str:
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _normalize_persian_text(text: str) -> str:
        # Arabic → Persian chars
        text = text.replace("ي", "ی").replace("ك", "ک")
        # Remove diacritics and tatweel
        text = DIACRITICS_RE.sub("", text)
        # Normalize whitespace
        text = re.sub(r"\s+", " ", text)
        # Normalize half-space (very conservative)
        text = text.replace("‌ ", "‌").replace(" ‌", "‌")
        return text.strip()

def process_page_sync(
    html: str,
    base_url: str,
    debug_audit: bool = False,
    domain_profile: Optional[DomainPruneProfile] = None,
    domain_context: Optional[ParserDomainContext] = None,
) -> ExtractionResult:
    p = PageProcessor(
        html,
        base_url,
        debug_audit=debug_audit,
        domain_profile=domain_profile,
        domain_context=domain_context,
    )

    text = p.extract_content()
    links = p.extract_links()
    link_density = p.get_link_density(text)
    ul_count, li_ratio = p.get_list_stats()

    return ExtractionResult(
        title=p.get_title(),
        text=text,
        links=links,
        canonical=p.get_canonical(),
        html_length=len(html),
        text_length=len(text),
        meta_description=p.get_meta_description(),
        link_density=link_density,
        list_stats=(ul_count, li_ratio),
        block_fingerprints=dict(p._page_fingerprint_counts),
        block_heuristic_scores=p._selected_heuristic_scores,
        block_ml_probabilities=p._selected_ml_probabilities,
        block_ensemble_scores=p._selected_ensemble_scores,
        sentence_total_count=p._sentence_total_count,
        sentence_kept_count=p._sentence_kept_count,
        ml_block_attempted=p._block_ml_enabled,
        ml_block_fallback_used=p._block_ml_fallback_used,
        ml_sentence_attempted=p._sentence_ml_enabled,
        ml_sentence_fallback_used=p._sentence_ml_fallback_used,
        extraction_method=p.get_extraction_method(),
    )


def extract_title(html: str) -> str:
    return PageProcessor(html=html, base_url="").get_title()


def extract_text(html: str, base_url: str = "") -> str:
    return process_page_sync(html=html, base_url=base_url).text


def extract_links(base_url: str, html: str) -> list[str]:
    result = process_page_sync(html=html, base_url=base_url)
    return [link.url for link in result.links]

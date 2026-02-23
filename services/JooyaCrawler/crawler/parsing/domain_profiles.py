from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class DomainPruneProfile:
    class_selectors: tuple[str, ...] = ()
    id_selectors: tuple[str, ...] = ()


@dataclass(frozen=True)
class DomainCanonicalizationProfile:
    keep_query_keys: frozenset[str] = frozenset()
    keep_query_prefixes: tuple[str, ...] = ()


# Domain specific prune selectors. Keys should be normalized domains.
_DOMAIN_PROFILES: dict[str, DomainPruneProfile] = {
    "example.com": DomainPruneProfile(
        class_selectors=(".related-posts", ".sponsored-box"),
        id_selectors=("#sidebar", "#newsletter-popup"),
    ),
}

_DOMAIN_CANONICALIZATION_PROFILES: dict[str, DomainCanonicalizationProfile] = {
    # Preserve discovery/search signals for domains where these query args are
    # semantically meaningful and should survive canonicalization.
    "example.com": DomainCanonicalizationProfile(
        keep_query_keys=frozenset({"page", "q", "query", "ref", "search"}),
        keep_query_prefixes=("filter_",),
    ),
}


def get_domain_prune_profile(domain: str) -> Optional[DomainPruneProfile]:
    if not domain:
        return None
    return _DOMAIN_PROFILES.get(domain.lower())


def canonicalization_profile_for_domain(domain: str) -> DomainCanonicalizationProfile:
    if not domain:
        return DomainCanonicalizationProfile()
    return _DOMAIN_CANONICALIZATION_PROFILES.get(domain.lower(), DomainCanonicalizationProfile())

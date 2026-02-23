
class PageKind:
    ARTICLE = "article"
    LIST = "list"
    FEED = "feed"

def detect_article(stats: dict) -> bool:
    if stats["raw_text_length"] < 800:
        return False

    if stats["link_density_raw"] > 0.35:
        return False

    if stats["ul_count"] > 5 and stats["li_link_ratio"] > 0.5:
        return False

    return True

def detect_page_kind(
    *,
    word_count: int,
    longest_block: int,
    link_density: float,
    feed_hint: bool,
    feed_content_detected: bool,
    ul_count: int,
    li_link_ratio: float,
) -> str:

    # 1. Feed قطعی با اولویت بالاتر برای تشخیص مبتنی بر محتوا
    if feed_content_detected:
        return PageKind.FEED

    if feed_hint:
        return PageKind.FEED

    # 2. List / Category
    list_signals = 0

    if word_count < 120:
        list_signals += 1

    if longest_block < 200:
        list_signals += 1

    if link_density > 0.35:
        list_signals += 1

    if ul_count >= 3:
        list_signals += 1

    if li_link_ratio > 0.6:
        list_signals += 1

    if list_signals >= 3:
        return PageKind.LIST

    return PageKind.ARTICLE



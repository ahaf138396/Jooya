from dataclasses import dataclass
from typing import List
import xml.etree.ElementTree as ET


@dataclass(frozen=True)
class XmlParseResult:
    document_kind: str
    discovered_urls: List[str]
    title: str
    text: str


def _local_name(tag: str) -> str:
    if not tag:
        return ""
    return tag.rsplit("}", 1)[-1].lower()


def _iter_local_tag(root: ET.Element, name: str):
    needle = name.lower()
    for node in root.iter():
        if _local_name(node.tag) == needle:
            yield node


def parse_xml_document(content: str, document_kind: str) -> XmlParseResult:
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return XmlParseResult(document_kind=document_kind, discovered_urls=[], title="", text="")

    discovered_urls: list[str] = []

    # Sitemap XMLs typically expose target URLs under <loc>
    for node in _iter_local_tag(root, "loc"):
        if node.text and node.text.strip():
            discovered_urls.append(node.text.strip())

    # Atom links are generally encoded as <link href="...">
    for node in _iter_local_tag(root, "link"):
        href = (node.attrib.get("href") or "").strip()
        if href.startswith("http://") or href.startswith("https://"):
            discovered_urls.append(href)
        elif node.text and node.text.strip().startswith(("http://", "https://")):
            discovered_urls.append(node.text.strip())

    # Preserve insertion order and remove duplicates
    unique_urls = list(dict.fromkeys(discovered_urls))

    title = ""
    title_node = next(_iter_local_tag(root, "title"), None)
    if title_node is not None and title_node.text:
        title = title_node.text.strip()

    preview = f"xml:{document_kind} discovered_urls={len(unique_urls)}"
    if title:
        preview = f"{title} | {preview}"

    return XmlParseResult(
        document_kind=document_kind,
        discovered_urls=unique_urls,
        title=title,
        text=preview,
    )

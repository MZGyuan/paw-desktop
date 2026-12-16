from __future__ import annotations

import ipaddress
import json
import socket
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from io import BytesIO
from typing import Protocol
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

import feedparser
import httpx
import trafilatura
from pypdf import PdfReader


class SourceAccessError(RuntimeError):
    """A source was unavailable, unsafe, malformed, or exceeded collection limits."""


@dataclass(frozen=True)
class SourceCandidate:
    source_adapter: str
    source_type: str
    title: str
    url: str | None
    publisher: str | None = None
    publication_date: str | None = None
    language: str | None = None
    geographic_scope: str = "international"
    summary: str | None = None
    authors: tuple[str, ...] = ()
    raw_metadata: dict | None = None

    def archive_bytes(self) -> bytes:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True).encode("utf-8")


class SourceAdapter(Protocol):
    adapter_id: str
    def search(self, query: str, limit: int) -> list[SourceCandidate]: ...


def _iso_date(value: str | None) -> str | None:
    if not value:
        return None
    return value[:10]


class OpenAlexAdapter:
    adapter_id = "openalex"
    endpoint = "https://api.openalex.org/works"

    def __init__(self, client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=15, follow_redirects=False, headers={"User-Agent": "AI-Research-Studio/0.1.0 (local research client)"})

    def search(self, query: str, limit: int) -> list[SourceCandidate]:
        response = self.client.get(self.endpoint, params={"search": query, "per-page": min(max(limit, 1), 25), "select": "id,display_name,doi,publication_date,authorships,primary_location,language,abstract_inverted_index"})
        response.raise_for_status()
        results = response.json().get("results", [])
        candidates = []
        for item in results:
            location = item.get("primary_location") or {}
            source = location.get("source") or {}
            authors = tuple(a.get("author", {}).get("display_name", "") for a in item.get("authorships", []) if a.get("author", {}).get("display_name"))
            candidates.append(SourceCandidate(
                self.adapter_id, "academic_metadata", item.get("display_name") or "Untitled OpenAlex work",
                item.get("doi") or item.get("id"), source.get("display_name"), _iso_date(item.get("publication_date")),
                item.get("language"), "international", None, authors, item,
            ))
        return candidates


class CrossrefAdapter:
    adapter_id = "crossref"
    endpoint = "https://api.crossref.org/works"

    def __init__(self, client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=15, follow_redirects=False, headers={"User-Agent": "AI-Research-Studio/0.1.0 (mailto:not-configured@example.invalid)"})

    def search(self, query: str, limit: int) -> list[SourceCandidate]:
        response = self.client.get(self.endpoint, params={"query.bibliographic": query, "rows": min(max(limit, 1), 25), "select": "DOI,title,publisher,published,author,URL,type,abstract"})
        response.raise_for_status()
        candidates = []
        for item in response.json().get("message", {}).get("items", []):
            date_parts = (item.get("published") or {}).get("date-parts") or []
            date = "-".join(str(x) for x in date_parts[0]) if date_parts else None
            authors = tuple(" ".join(filter(None, [a.get("given"), a.get("family")])) for a in item.get("author", []))
            candidates.append(SourceCandidate(
                self.adapter_id, "academic_metadata", (item.get("title") or ["Untitled Crossref work"])[0],
                item.get("URL") or (f"https://doi.org/{item['DOI']}" if item.get("DOI") else None), item.get("publisher"), date,
                None, "international", item.get("abstract"), authors, item,
            ))
        return candidates


class ArxivAdapter:
    adapter_id = "arxiv"
    endpoint = "https://export.arxiv.org/api/query"
    atom = "http://www.w3.org/2005/Atom"

    def __init__(self, client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=15, follow_redirects=False, headers={"User-Agent": "AI-Research-Studio/0.1.0 (local research client)"})

    def search(self, query: str, limit: int) -> list[SourceCandidate]:
        response = self.client.get(self.endpoint, params={"search_query": f"all:{query}", "start": 0, "max_results": min(max(limit, 1), 25), "sortBy": "relevance", "sortOrder": "descending"})
        response.raise_for_status()
        root = ET.fromstring(response.content)
        ns = {"a": self.atom}
        candidates = []
        for entry in root.findall("a:entry", ns):
            text = lambda tag: (entry.findtext(tag, default="", namespaces=ns) or "").strip()
            url = text("a:id")
            pdf_url = next((link.attrib.get("href") for link in entry.findall("a:link", ns) if link.attrib.get("title") == "pdf"), None)
            candidates.append(SourceCandidate(
                self.adapter_id, "academic_metadata", text("a:title") or "Untitled arXiv work", pdf_url or url,
                "arXiv", _iso_date(text("a:published")), "en", "international", text("a:summary"),
                tuple((node.text or "").strip() for node in entry.findall("a:author/a:name", ns)),
                {"id": url, "pdf_url": pdf_url, "updated": text("a:updated")},
            ))
        return candidates


class RSSAdapter:
    adapter_id = "rss"
    def fetch_feed(self, feed_url: str, limit: int) -> list[SourceCandidate]:
        parsed = feedparser.parse(feed_url)
        if getattr(parsed, "bozo", False) and not parsed.entries:
            raise SourceAccessError(f"RSS parsing failed: {getattr(parsed, 'bozo_exception', 'unknown error')}")
        publisher = getattr(parsed.feed, "title", None)
        return [SourceCandidate(self.adapter_id, "rss_entry", entry.get("title", "Untitled feed entry"), entry.get("link"), publisher, _iso_date(entry.get("published") or entry.get("updated")), entry.get("language"), "unknown", entry.get("summary"), (), dict(entry)) for entry in parsed.entries[:limit]]


class DDGSAdapter:
    adapter_id = "ddgs"
    def search(self, query: str, limit: int) -> list[SourceCandidate]:
        from ddgs import DDGS
        try:
            with DDGS(timeout=15) as search:
                results = list(search.text(query, max_results=min(max(limit, 1), 10)))
        except Exception as error:
            raise SourceAccessError(f"DDGS search failed: {error}") from error
        return [SourceCandidate(self.adapter_id, "web_search_candidate", item.get("title") or "Untitled result", item.get("href"), None, None, None, "unknown", item.get("body"), (), item) for item in results]


class SafeHttpFetcher:
    def __init__(self, client: httpx.Client | None = None, max_bytes: int = 10 * 1024 * 1024):
        self.client = client or httpx.Client(timeout=15, follow_redirects=False, headers={"User-Agent": "AI-Research-Studio/0.1.0 (local research client)"})
        self.max_bytes = max_bytes

    @staticmethod
    def validate_url(url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise SourceAccessError("Only plain public HTTP(S) URLs are allowed")
        if parsed.hostname.lower() in {"localhost", "localhost.localdomain"}:
            raise SourceAccessError("Loopback host is not allowed")
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)}
        except socket.gaierror as error:
            raise SourceAccessError("Host resolution failed") from error
        for address in addresses:
            ip = ipaddress.ip_address(address)
            if not ip.is_global:
                raise SourceAccessError("Private, loopback, reserved, or link-local address is not allowed")

    def fetch(self, url: str) -> tuple[bytes, str]:
        self.validate_url(url)
        with self.client.stream("GET", url) as response:
            response.raise_for_status()
            content_type = response.headers.get("content-type", "application/octet-stream").split(";", 1)[0].strip().lower()
            chunks: list[bytes] = []; total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > self.max_bytes:
                    raise SourceAccessError(f"Download exceeded {self.max_bytes} bytes")
                chunks.append(chunk)
        return b"".join(chunks), content_type


class WebPageAdapter:
    adapter_id = "webpage"
    def __init__(self, fetcher: SafeHttpFetcher | None = None): self.fetcher = fetcher or SafeHttpFetcher()
    def fetch_and_extract(self, url: str) -> tuple[bytes, bytes, str]:
        raw, content_type = self.fetcher.fetch(url)
        if content_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
            raise SourceAccessError(f"Unsupported web content type: {content_type}")
        text = trafilatura.extract(raw.decode("utf-8", "replace"), include_comments=False, include_tables=True) or ""
        if not text.strip():
            raise SourceAccessError("No extractable readable text")
        return raw, text.encode("utf-8"), content_type

    @staticmethod
    def extract_pdf_text(raw: bytes) -> bytes:
        reader = PdfReader(BytesIO(raw))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages).encode("utf-8")


class SourceRegistry:
    def __init__(self, adapters: dict[str, SourceAdapter]): self.adapters = adapters
    @classmethod
    def default(cls) -> "SourceRegistry":
        return cls({"openalex": OpenAlexAdapter(), "crossref": CrossrefAdapter(), "arxiv": ArxivAdapter(), "ddgs": DDGSAdapter()})
    def statuses(self, enabled: tuple[str, ...]) -> list[dict]:
        return [{"adapter_id": key, "enabled": key in enabled, "kind": "candidate_discovery", "requires_api_key": False} for key in self.adapters]
    def search(self, query: str, limit: int, enabled: tuple[str, ...]) -> tuple[list[SourceCandidate], list[dict]]:
        candidates: list[SourceCandidate] = []; failures: list[dict] = []
        for adapter_id in enabled:
            adapter = self.adapters.get(adapter_id)
            if not adapter:
                failures.append({"adapter_id": adapter_id, "error": "not registered"}); continue
            try: candidates.extend(adapter.search(query, limit))
            except Exception as error: failures.append({"adapter_id": adapter_id, "error": str(error)})
        return candidates, failures
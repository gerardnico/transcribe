from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import tldextract


# use the bundled Public Suffix List snapshot, no network calls
_extract = tldextract.TLDExtract(suffix_list_urls=())


class Url:
    """Parse a URL and expose its host, apex host, path and query."""

    def __init__(self, url: str):
        self.raw = url.strip()
        # Without a scheme, urlsplit would treat "example.com/a" as a path
        to_parse = self.raw if ("://" in self.raw or self.raw.startswith("//")) else f"//{self.raw}"
        self._parts = urlsplit(to_parse)

    @property
    def hostname(self) -> str | None:
        """Lower-cased hostname, without port or credentials (e.g. 'www.blog.example.co.uk')."""
        return self._parts.hostname

    @property
    def port(self) -> int | None:
        """The port"""
        return self._parts.port

    @property
    def scheme(self) -> str | None:
        """The scheme"""
        return self._parts.scheme

    @property
    def host(self) -> str | None:
        """Lower-cased hostname, with port without credentials (e.g. 'www.blog.example.co.uk:8081')."""
        if self.hostname is None:
            return None
        if self.port is None:
            return self.hostname
        return f"{self.hostname}:{self.port}"

    @property
    def apex_host(self) -> str | None:
        """Registrable domain (e.g. 'example.co.uk'). IPs and single-label hosts are returned as-is."""
        host = self.host
        if not host:
            return None

        if _extract is not None:
            ext = _extract(host)
            # Newer tldextract renamed registered_domain
            domain = getattr(ext, "top_domain_under_public_suffix", None) or ext.registered_domain
            return domain or host

        # Naive fallback: wrong for multipart suffixes like .co.uk
        labels = host.split(".")
        return ".".join(labels[-2:]) if len(labels) > 2 else host

    @property
    def path(self) -> str:
        """Path component, '/' if empty."""
        return self._parts.path or "/"

    @property
    def query(self) -> str:
        """Raw query string, without the leading '?'."""
        return self._parts.query

    @property
    def query_params(self) -> dict[str, list[str]]:
        """Query string parsed into a dict of lists."""
        return parse_qs(self._parts.query, keep_blank_values=True)

    @property
    def path_parts(self) -> list[str]:
        """Path split into non-empty segments ('/v1/api/' -> ['v1', 'api'])."""
        return [s for s in self.path.split("/") if s]

    def is_parent(self, other: Url) -> bool:
        """True if this URL is a strict parent (ancestor) of `other`.

        - The hosts must be equal, otherwise False.
        - The path must be a proper prefix of the other path, compared segment by
          segment ('/v1' is a parent of '/v1/api' but not of '/v1beta').
        - An identical path is not a parent. Scheme, port and query are ignored.
        """

        if self.host is None or self.host != other.host:
            return False

        mine, theirs = self.path_parts, other.path_parts
        return len(mine) < len(theirs) and theirs[: len(mine)] == mine

    def is_child_of(self, other: Url) -> bool:
        """
        True if this URL is a strict child
        - The hosts must be equal, otherwise False.
        - The path must be a proper suffix of the other path, compared segment by
          segment ('/v1/api' is a child of '/v1' but not of '/v1beta').
        - An identical path is not a parent. Scheme and query are ignored.
        """

        if self.host is None or self.host != other.host:
            return False

        mine, theirs = self.path_parts, other.path_parts
        return len(mine) > len(theirs) and mine[: len(theirs)] == theirs

    def __repr__(self) -> str:
        return (
            f"Url(host={self.host!r}, apex_host={self.apex_host!r}, "
            f"path={self.path!r}, query={self.query!r})"
        )

    def __str__(self):
        return self.raw

    def __eq__(self, value, /):
        if not isinstance(value, self.__class__):
            return False
        return self.raw.__eq__(value.raw)

"""Match generated URL and numeric references against this request's retrieved web results."""

import re
from collections.abc import Sequence

from app.mentor.web_search import WebSource

_REFERENCE = re.compile(r"https?://[^\s<>\]\)]+|\[(\d{1,5})\]", re.I)


class RetrievedReferences:
    def __init__(self, sources: Sequence[WebSource]):
        self.urls = {source.url for source in sources}
        self.indices = {source.citation_index for source in sources}
        self.pending = ""
        self.code_delimiter = 0

    def _filter(self, text: str, delimiter: int) -> tuple[str, int]:
        def replace(match: re.Match[str]) -> str:
            value = match.group()
            if match[1] is not None:
                return value if int(match[1]) in self.indices else "(source unavailable)"
            return value if value.rstrip(".,;:!?") in self.urls else "(unverified link omitted)"

        parts = re.split(r"(`+)", text)
        for index, part in enumerate(parts):
            if index % 2:
                if not delimiter:
                    delimiter = len(part)
                elif len(part) == delimiter:
                    delimiter = 0
            elif not delimiter:
                parts[index] = _REFERENCE.sub(replace, part)
        return "".join(parts), delimiter

    def check(self, text: str) -> str:
        return self._filter(text, 0)[0]

    def feed(self, piece: str) -> str:
        # A URL or citation can span arbitrary provider chunks. Hold the last
        # unfinished word so a partial URL is never published as evidence.
        text = self.pending + piece
        boundary = re.search(r"\S*$", text)
        end = boundary.start() if boundary else len(text)
        self.pending = text[end:]
        visible, self.code_delimiter = self._filter(text[:end], self.code_delimiter)
        return visible

    def finish(self) -> str:
        tail, self.pending = self.pending, ""
        visible, self.code_delimiter = self._filter(tail, self.code_delimiter)
        return visible

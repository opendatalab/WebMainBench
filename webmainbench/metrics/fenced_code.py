"""Shared Markdown fence boundaries for the code, formula and table metrics."""

import re
from typing import Iterator, Tuple


# Keep the existing support for indented fences inside list items.
_FENCE = re.compile(r'^[ \t]*((?:[-+*]|[0-9]{1,9}[.)])[ \t]+)?(`{3,}|~{3,})([^\n]*)', re.MULTILINE)


def _body(text: str) -> str:
    """Drop only the line break before the closing fence or end of input."""
    if text.endswith('\r\n'):
        return text[:-2]
    return text[:-1] if text.endswith('\n') else text


def fenced_sections(text: str) -> Iterator[Tuple[bool, str]]:
    """Yield (is_code, content) pairs in document order, omitting fence lines."""
    opening = None
    start = 0
    for match in _FENCE.finditer(text):
        list_prefix, marker, rest = match.groups()
        if opening is None:
            # A backtick opener cannot have backticks in its info string.
            if marker[0] == '`' and '`' in rest:
                continue
            yield False, text[start:match.start()]
            opening = marker
            start = match.end() + 1
        elif not list_prefix and marker.startswith(opening) and not rest.strip(' \t\r'):
            yield True, _body(text[start:match.start()])
            opening = None
            start = match.end()

    if opening is None:
        yield False, text[start:]
    else:
        yield True, _body(text[start:])


def without_fenced_code(text: str) -> str:
    return ''.join(content for is_code, content in fenced_sections(text) if not is_code)

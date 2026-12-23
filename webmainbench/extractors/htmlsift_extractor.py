"""
htmlsift extractor implementations.
"""

from typing import Optional

from ..utils import HTML2TextWrapper
from .base import BaseExtractor, ExtractionResult
from .factory import extractor


class HtmlSiftExtractor(BaseExtractor):
    """Shared htmlsift setup (mini pure-NumPy model on CPU by default)."""

    version = "0.5.0"

    def _setup(self) -> None:
        try:
            from htmlsift import Extractor
        except ImportError as e:
            raise ImportError(
                "htmlsift is required for htmlsift extractors. "
                "Install with: pip install htmlsift"
            ) from e

        self._extractor = Extractor(
            mode=self.config.get("mode", "mini"),
            bundle_dir=self.config.get("bundle_dir"),
            device=self.config.get("device"),
            threads=self.config.get("threads"),
        )


@extractor("htmlsift-md")
class HtmlSiftMarkdownExtractor(HtmlSiftExtractor):
    """htmlsift's own markdown output."""

    description = "htmlsift learned main-content extractor (mini, markdown output)"

    def _extract_content(self, html: str, url: Optional[str] = None) -> ExtractionResult:
        content = self._extractor.extract(html, output="markdown", base_url=url or None)
        return ExtractionResult(
            content=content,
            content_list=[],
            version=self.version,
            success=True,
        )


@extractor("htmlsift-html")
class HtmlSiftHtmlExtractor(HtmlSiftExtractor):
    """htmlsift main HTML, converted to markdown with HTML2TextWrapper."""

    description = "htmlsift learned main-content extractor (mini, html output)"

    def _extract_content(self, html: str, url: Optional[str] = None) -> ExtractionResult:
        main_html = self._extractor.extract(html, output="html", base_url=url or None)
        content = HTML2TextWrapper()(main_html, url or "")
        return ExtractionResult(
            content=content,
            main_html=main_html,
            content_list=[],
            version=self.version,
            success=True,
        )

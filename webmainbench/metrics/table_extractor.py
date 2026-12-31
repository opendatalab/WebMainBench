# webmainbench/metrics/extractors/table_extractor.py
import re
from bs4 import BeautifulSoup
from typing import List, Dict, Any

from .base_content_splitter import BaseContentSplitter, _metrics_debug
from .fenced_code import without_fenced_code


class TableSplitter(BaseContentSplitter):
    """Extract tables from text."""

    def extract(self, text: str, field_name: str = None) -> str:
        """Extract tables."""
        tables = self.extract_basic(text)
        return '\n'.join(tables)

    def extract_basic(self, text: str) -> List[str]:
        """Basic table extraction method."""
        table_parts = []

        # Skip fenced examples in both formats. Keep inline code inside Markdown cells.
        text_without_blocks = without_fenced_code(text)
        text_without_code = re.sub(r'`[^`]*`', '', text_without_blocks)

        # Extract HTML tables (from cleaned text)
        soup = BeautifulSoup(text_without_code, "html.parser")

        for table in soup.find_all("table"):
            if not table.find_parent(["td", "tr", "tbody", "table"]):
                table_parts.append(str(table))

        # Extract Markdown tables
        lines = text_without_blocks.split('\n')
        table_lines = []
        in_markdown_table = False

        def is_md_table_line(line):
            """Check if a line could be a Markdown table row."""
            if line.count("|") < 1:
                return False
            return True

        def is_md_separator_line(line):
            """Check if a line is a Markdown separator row."""
            parts = line.strip().split("|")
            if not parts[0]:
                parts = parts[1:]
            if parts and not parts[-1]:
                parts = parts[:-1]
            return bool(parts) and all(re.fullmatch(r":?-{3,}:?", part.strip()) for part in parts)

        def save_table():
            """Save the current table and clear the buffer."""
            # A preceding line of prose can also contain a pipe. The header
            # is the row immediately before the first valid delimiter row.
            for index in range(1, len(table_lines)):
                if is_md_separator_line(table_lines[index]):
                    table_parts.append('\n'.join(table_lines[index - 1:]))
                    break

        for line in lines:
            if is_md_table_line(line):
                table_lines.append(line)
                in_markdown_table = True
            else:
                if in_markdown_table:
                    save_table()
                    table_lines = []
                    in_markdown_table = False

        # Handle Markdown tables at the end of the document
        if in_markdown_table:
            save_table()

        return table_parts

    def _llm_enhance(self, basic_results: List[str]) -> List[str]:
        """Table extraction does not use LLM enhancement."""
        return basic_results

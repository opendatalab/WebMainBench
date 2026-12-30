# tests/test/test_code_extraction.py
# !/usr/bin/env python
"""Test code extraction functionality"""

import unittest
import sys
import os

# Add project root directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from webmainbench.metrics.base import BaseMetric, MetricResult


class TestCodeExtractionMetric(BaseMetric):
    """Concrete implementation class for testing"""

    def _setup(self) -> None:
        pass

    def _calculate_score(self, predicted: str, groundtruth: str, **kwargs) -> MetricResult:
        return MetricResult(
            metric_name=self.name,
            score=1.0,
            details={"test": True}
        )


class TestCodeExtraction(unittest.TestCase):
    """Test code extraction functionality"""

    def setUp(self):
        self.metric = TestCodeExtractionMetric("test_metric")

    def test_empty_text(self):
        """Test empty text"""
        result = BaseMetric._extract_from_markdown("")
        self.assertEqual(result['code'], '')
        self.assertEqual(result['text'], '')

    # def test_inline_code(self):
    #     """Test inline code"""
    #     text = "This is an example of `inline code`"
    #     result = BaseMetric._extract_from_markdown(text)
    #     print(result)
    #     self.assertEqual(result['code'], 'inline code')
    #     self.assertEqual(result['text'], text)

    def test_code_blocks_keep_document_order(self):
        text = "First:\n\n    a = 1\n    b = 2\n\nThen:\n\n```python\nprint(a + b)\n```"
        result = BaseMetric._extract_from_markdown(text)
        self.assertEqual(result['code'], "a = 1\nb = 2\nprint(a + b)")

    def test_indented_body_inside_a_fence_is_extracted_once(self):
        code = "def f():\n\n    x = 1\n    return x\n\nprint(f())"
        result = BaseMetric._extract_from_markdown(f"```python\n{code}\n```")
        self.assertEqual(result['code'], code)

    def test_fences_inside_list_items_keep_their_contents(self):
        for indent in ("    ", "        ", "\t"):
            for body in ("echo $100", "a = 1\n\nb = 2", "print(42)"):
                with self.subTest(indent=indent, body=body):
                    code = "\n".join(indent + line if line else "" for line in body.split("\n"))
                    text = f"1. Step\n\n{indent}```\n{code}\n{indent}```\n\n2. Next"
                    result = BaseMetric._extract_from_markdown(text)
                    self.assertEqual(result['code'], code)

    def test_fenced_examples_stay_out_of_formula_and_table_scores(self):
        table = "| A | B |\n| --- | --- |\n| 1 | 2 |"
        example = f"$sample$\n{table}\n<table><tr><td>example</td></tr></table>"
        for opening, closing in (("~~~markdown", "~~~~"), ("````md", "````")):
            with self.subTest(opening=opening):
                body = f"```\n{example}\n```\n~~\n$still_example$"
                actual = table.replace("1 | 2", "3 | 4")
                text = f"{opening}\n{body}\n{closing}  \n$actual$\n{actual}"
                result = BaseMetric._extract_from_markdown(text)
                self.assertEqual(result["code"], body)
                self.assertEqual(result["formula"], "actual")
                self.assertEqual(result["table"], actual)
                self.assertEqual(result["text"], text)

    def test_fence_markers_inside_code_do_not_end_the_block(self):
        body = 'print("```")\n``` trailing text\nprint("$sample$")'
        text = f"\n\n    first\n    second\n\n```python\n{body}\n```\n\n~~~\nlast\n~~~"
        result = BaseMetric._extract_from_markdown(text)
        self.assertEqual(result["code"], f"first\nsecond\n{body}\nlast")
        self.assertEqual(result["formula"], "")

    def test_list_fence_and_unclosed_fence(self):
        text = "- ```py\r\n  x = 1\r\n  ```\r\n$actual$\r\n~~~\r\n$example$"
        result = BaseMetric._extract_from_markdown(text)
        self.assertEqual(result["code"], "  x = 1\n$example$")
        self.assertEqual(result["formula"], "actual")

    def test_code_block(self):
        """Test code block"""
        text = """
I have the following string: `"aaaabbbb"`
How can I get the last four characters and store them in a string using Python?
Like this:
```python
>>> mystr = "abcdefghijkl"
>>> mystr[-4:]
'ijkl'
```
        """

        result = BaseMetric._extract_from_markdown(text)

        # Verify extracted code
        expected_code = ("""
>>> mystr = "abcdefghijkl"
>>> mystr[-4:]
'ijkl'
        """)
        self.assertEqual(result['code'], expected_code.strip())
        self.assertEqual(result['formula'], '')

    # def test_code_with_leading_trailing_spaces(self):
    #     """Test code with leading/trailing spaces"""
    #     text = "before `  code  ` after"
    #     result = BaseMetric._extract_from_markdown(text)
    #     self.assertEqual(result['code'], 'code')  # should strip spaces
    #     self.assertEqual(result['text'], text)

    # def test_multiline_inline_code(self):
    #     """Test multiline inline code (should not match)"""
    #     text = "`line1\nline2`"
    #     result = BaseMetric._extract_from_markdown(text)
    #     self.assertEqual(result['code'], '')  # should not match multiline inline code
    #     self.assertEqual(result['text'], text)  # preserve as-is

    def test_indent_code_block(self):
        """Test indented code block"""
        text = """
I have the following string: `"aaaabbbb"`
How can I get the last four characters and store them in a string using Python?
Like this:
    
    print("hello world")
    print("hi")

        """

        result = BaseMetric._extract_from_markdown(text)

        # Verify extracted code
        expected_code = ("""
print("hello world")
print("hi")
        """)
        self.assertEqual(result['code'], expected_code.strip())
        self.assertEqual(result['formula'], '')


if __name__ == '__main__':
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from scripts.diff_jsonl import load_data_with_track_ids, load_track_ids
from scripts.merge_jsonl import load_jsonl_with_dedup


class TrackIdScriptsTest(unittest.TestCase):
    def test_invalid_row_does_not_hide_later_records(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.jsonl"
            first = {"track_id": "first", "value": 1}
            last = {"track_id": "last", "value": 2}
            for invalid in (None, [], "text", {"track_id": []}, {"track_id": {"id": 1}}):
                with self.subTest(invalid=invalid):
                    rows = [first, invalid, {"track_id": "first", "value": 3}, last]
                    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

                    self.assertEqual(load_track_ids(path), {"first", "last"})
                    self.assertEqual(load_data_with_track_ids(path, {"last"}), [last])
                    self.assertEqual(list(load_jsonl_with_dedup([path]).values()), [first, last])

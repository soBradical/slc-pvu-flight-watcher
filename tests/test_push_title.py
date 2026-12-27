"""ntfy titles travel in an HTTP header, which can't carry characters like an en dash."""
import os
import sys
import unittest
from email.header import decode_header, make_header

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import deal_watcher as dw


class HeaderText(unittest.TestCase):
    def test_plain_title_is_unchanged(self):
        self.assertEqual(dw.header_text("Las Vegas $99"), "Las Vegas $99")

    def test_dash_is_encoded_and_reads_back(self):
        title = "[Feed] Delta: Philadelphia \u2013 Salt Lake City, Utah (and vice versa)."
        sent = dw.header_text(title)
        sent.encode("latin-1")   # what http.client needs
        self.assertNotIn("\n", sent)
        self.assertEqual(str(make_header(decode_header(sent))), title)


if __name__ == "__main__":
    unittest.main()

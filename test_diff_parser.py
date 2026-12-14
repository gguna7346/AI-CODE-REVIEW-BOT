import unittest
from app.diff_parser import parse_diff_valid_lines, format_diff_with_line_numbers


class TestDiffParser(unittest.TestCase):
    def test_parse_diff_valid_lines(self):
        patch = """@@ -10,3 +10,4 @@
 context line 1
-removed line
+added line 1
+added line 2
"""
        valid_lines = parse_diff_valid_lines(patch)
        self.assertIn(11, valid_lines)
        self.assertIn(12, valid_lines)

    def test_format_diff_with_line_numbers(self):
        patch = """@@ -5,2 +5,3 @@
 def test():
+    print("hello")
"""
        formatted = format_diff_with_line_numbers("example.py", patch)
        self.assertIn("L6: +    print(\"hello\")", formatted)


if __name__ == "__main__":
    unittest.main()

import re
from typing import Dict, List, Set, Tuple


def parse_diff_valid_lines(patch: str) -> Set[int]:
    """
    Parses a git patch string and returns a set of valid line numbers
    in the new file (RIGHT side) that are present in the diff.
    """
    if not patch:
        return set()

    valid_lines: Set[int] = set()
    current_line = 0

    lines = patch.split("\n")
    hunk_header_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

    for line in lines:
        match = hunk_header_re.match(line)
        if match:
            current_line = int(match.group(1))
            continue

        if current_line > 0:
            if line.startswith("+") and not line.startswith("+++"):
                valid_lines.add(current_line)
                current_line += 1
            elif line.startswith("-") and not line.startswith("---"):
                # Deletions do not advance line number in new file
                pass
            else:
                # Unchanged context lines advance line number in new file
                valid_lines.add(current_line)
                current_line += 1

    return valid_lines


def format_diff_with_line_numbers(filename: str, patch: str) -> str:
    """
    Formats a patch into a readable annotated string with explicit line numbers
    so Gemini can accurately pinpoint line numbers in its review.
    """
    if not patch:
        return f"File: {filename} (No patch diff available)"

    annotated_lines: List[str] = [f"### File: {filename}"]
    current_line = 0
    lines = patch.split("\n")
    hunk_header_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

    for line in lines:
        match = hunk_header_re.match(line)
        if match:
            current_line = int(match.group(1))
            annotated_lines.append(line)
            continue

        if current_line > 0:
            if line.startswith("+") and not line.startswith("+++"):
                annotated_lines.append(f"L{current_line}: {line}")
                current_line += 1
            elif line.startswith("-") and not line.startswith("---"):
                annotated_lines.append(f"     {line}")
            else:
                annotated_lines.append(f"L{current_line}: {line}")
                current_line += 1
        else:
            annotated_lines.append(line)

    return "\n".join(annotated_lines)

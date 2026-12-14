# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Map DOCX layout text to rgPDF search coordinates."""

from rgpdf.models import CharacterRef, ExtractedDocument


def extract_pages(pages):
    """Keep page coordinates in CSS pixels, one reference per Python code point."""
    text = []
    refs = []
    for page, runs in enumerate(pages):
        previous = None
        for run in runs:
            paragraph = (run["story"], run["paragraph"])
            bounds = run["bounds"]
            if previous is not None:
                prior_paragraph, prior_y, prior_height = previous
                if paragraph != prior_paragraph or abs(bounds["y"] - prior_y) > prior_height / 2:
                    text.append("\n")
                    refs.append(CharacterRef(page, None))
            previous = (paragraph, bounds["y"], bounds["height"])
            boxes = {}
            for start, end, offset, width in run["clusters"]:
                for index in range(start, end):
                    boxes[index] = (run["x"] + offset, width)
            utf16 = 0
            for char in run["text"]:
                x, width = boxes.get(utf16, (run["x"], run["width"]))
                box = (x, bounds["y"], x + width, bounds["y"] + bounds["height"])
                text.append(char)
                refs.append(CharacterRef(page, None if char.isspace() else box))
                utf16 += 2 if ord(char) > 0xFFFF else 1
        if page + 1 < len(pages):
            text.append("\n")
            refs.append(CharacterRef(page, None))
    return ExtractedDocument("".join(text), tuple(refs), len(pages))

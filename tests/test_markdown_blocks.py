"""Focused coverage for the Markdown subset consumed by the PDF renderer."""

import unittest

from reportlab.platypus import ListFlowable, PageBreak, Paragraph, Spacer, Table

from scripts.render_pdf import make_styles, markdown_to_story, palette


class MarkdownBlockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pal = palette()
        cls.styles = make_styles(cls.pal)

    def convert(self, markdown):
        return markdown_to_story(markdown, self.styles, 468, self.pal)

    def test_heading_levels_remain_distinct(self):
        story = self.convert("# First level\n## Second level\n### Third level")
        headings = [item for item in story if isinstance(item, Paragraph)]
        self.assertEqual(headings[0].getPlainText(), "First level")
        self.assertIn("Second level", headings[1].getPlainText())
        self.assertEqual(headings[2].getPlainText(), "Third level")
        self.assertEqual([p.style.name for p in headings], ["Title", "Heading2", "Heading3"])
        self.assertIsInstance(story[1], Spacer)

    def test_ordinary_paragraph_lines_join(self):
        story = self.convert("One line\ncontinues here\nwith a third line.")
        self.assertEqual(len(story), 1)
        self.assertIsInstance(story[0], Paragraph)
        self.assertEqual(story[0].getPlainText(), "One line continues here with a third line.")

    def test_adjacent_blocks_stop_at_next_block(self):
        story = self.convert(
            "- Bullet one\n- Bullet two\n> Callout one\n> Callout two\n"
            "| Name | Value |\n| --- | --- |\n| Row | Kept |\nAfter table")
        blocks = [item for item in story if not isinstance(item, Spacer)]
        self.assertEqual([type(item) for item in blocks], [ListFlowable, Table, Table, Paragraph])
        bullets = [item._flowables[0].getPlainText() for item in blocks[0]._flowables]
        self.assertEqual(bullets, ["Bullet one", "Bullet two"])
        callout = blocks[1]._cellvalues[0][0]
        self.assertEqual(callout.getPlainText(), "Callout one Callout two")
        table = blocks[2]
        self.assertEqual([[cell.getPlainText() for cell in row] for row in table._cellvalues],
                         [["Name", "Value"], ["Row", "Kept"]])
        self.assertEqual(blocks[3].getPlainText(), "After table")

    def test_table_separator_is_removed_and_order_is_preserved(self):
        story = self.convert("| First | Second |\n| :--- | ---: |\n| A | 1 |\n| B | 2 |")
        table = next(item for item in story if isinstance(item, Table))
        self.assertEqual([[cell.getPlainText() for cell in row] for row in table._cellvalues],
                         [["First", "Second"], ["A", "1"], ["B", "2"]])

    def test_mixed_draft_keeps_inline_content_and_page_break(self):
        story = self.convert(
            "Opening **bold words** & <angle> remain.\n"
            "Placeholder: {{client_name}} stays unresolved.\n"
            "[PAGE_BREAK]\nAfter break & <still intact>.")
        paragraphs = [item for item in story if isinstance(item, Paragraph)]
        self.assertEqual(len(paragraphs), 2)
        self.assertEqual(
            paragraphs[0].getPlainText(),
            "Opening bold words & <angle> remain. Placeholder: {{client_name}} stays unresolved.",
        )
        self.assertIn("<b>bold words</b>", paragraphs[0].text)
        self.assertEqual(paragraphs[1].getPlainText(), "After break & <still intact>.")
        self.assertEqual(sum(isinstance(item, PageBreak) for item in story), 1)
        self.assertLess(next(i for i, item in enumerate(story) if isinstance(item, PageBreak)),
                        next(i for i, item in enumerate(story) if isinstance(item, Paragraph) and
                             item.getPlainText().startswith("After break")))


if __name__ == "__main__":
    unittest.main()

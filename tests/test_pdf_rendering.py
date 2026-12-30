"""Offline tests for catalog PDF routing and scripts/render_pdf.py Markdown rendering."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import types
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
RENDER_CS_PATH = SCRIPTS_DIR / "render_customer_success.py"
RENDER_PDF_PATH = SCRIPTS_DIR / "render_pdf.py"

SYNTHETIC_TEMPLATE_ID = "client-account-profile"
SYNTHETIC_TEMPLATE_BODY = """\
# Account Profile: {client_name}

## 1. Overview
Prepared for **{client_name}** covering {workflow}. Owner: {owner_name}.

- Confirm primary sponsor
- Verify support routing

| Role | Contact |
| --- | --- |
| Sponsor | TBD |
| Delivery | {owner_name} |

> Demonstration draft only. Verify every placeholder before sharing.

[PAGE_BREAK]

## 2. Next Steps
Follow up with {client_name} after kickoff.
"""

SYNTHETIC_MARKDOWN = """\
# Synthetic Account Brief

## 1. Summary
Paragraph with **bold text** and __strong text__ on one line.
Second line of the same paragraph.

### Key Points
- First bullet item
- Second bullet item

| Field | Value |
| --- | --- |
| Client | Northwind Synthetic |
| Status | Draft |

> Internal callout note for review before sending.

[PAGE_BREAK]

## 2. Post-Break Section
Content placed after the explicit page break.
"""


def _load_module(name: str, path: Path) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module spec from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _try_import_render_pdf() -> tuple[types.ModuleType | None, str | None]:
    try:
        return _load_module("render_pdf_under_test", RENDER_PDF_PATH), None
    except ModuleNotFoundError as exc:
        return None, f"optional rendering dependency unavailable: {exc.name}"


def _try_import_preview_deps() -> tuple[types.ModuleType | None, types.ModuleType | None, str | None]:
    try:
        import pypdfium2 as pdfium
        from PIL import Image
    except ModuleNotFoundError as exc:
        return None, None, f"optional preview dependency unavailable: {exc.name}"
    return pdfium, Image, None


def _all_files(root: Path) -> set[Path]:
    return {p.relative_to(root) for p in root.rglob("*") if p.is_file()}


def _flatten_paragraph_texts(flowables: list[object]) -> list[str]:
    texts: list[str] = []
    for item in flowables:
        if hasattr(item, "getPlainText"):
            texts.append(item.getPlainText())
        if hasattr(item, "text") and isinstance(item.text, str):
            texts.append(item.text)
        if hasattr(item, "_flowables"):
            texts.extend(_flatten_paragraph_texts(list(item._flowables)))
        if hasattr(item, "_cellvalues"):
            for row in item._cellvalues:
                for cell in row:
                    if isinstance(cell, list):
                        texts.extend(_flatten_paragraph_texts(cell))
                    else:
                        texts.extend(_flatten_paragraph_texts([cell]))
    return texts


class CatalogRendererRoutingTests(unittest.TestCase):
    """Exercise render_customer_success.py with a temp root and recording PDF backend."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "skill-root"
        refs = self.root / "references"
        refs.mkdir(parents=True)
        (refs / "template-index.json").write_text(
            json.dumps(
                {
                    "templates": [
                        {
                            "id": SYNTHETIC_TEMPLATE_ID,
                            "stage": "onboarding",
                            "type": "profile",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        (refs / "customer-success-catalog.md").write_text(
            f"### {SYNTHETIC_TEMPLATE_ID}\n{SYNTHETIC_TEMPLATE_BODY}",
            encoding="utf-8",
        )
        assets = self.root / "assets"
        assets.mkdir(parents=True)
        (assets / "logo.png").write_bytes(b"synthetic-logo-placeholder")

        self.module = _load_module("render_cs_under_test", RENDER_CS_PATH)
        self.orig_sys_path = list(sys.path)
        self.addCleanup(self._restore_sys_path)

    def _restore_sys_path(self) -> None:
        sys.path[:] = self.orig_sys_path

    def _make_fake_render_pdf(self) -> tuple[types.ModuleType, list[dict[str, object]], list[tuple[Path, Path]]]:
        build_calls: list[dict[str, object]] = []
        montage_calls: list[tuple[Path, Path]] = []
        fake = types.ModuleType("render_pdf")

        def build_pdf(rendered: str, cfg: dict[str, object], out_path: Path) -> None:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text("recorded-pdf", encoding="utf-8")
            build_calls.append({"markdown": rendered, "cfg": dict(cfg), "out_path": out_path})

        def montage(pdf_path: Path, png_path: Path) -> None:
            png_path.parent.mkdir(parents=True, exist_ok=True)
            png_path.write_text("recorded-png", encoding="utf-8")
            montage_calls.append((pdf_path, png_path))

        fake.build_pdf = build_pdf  # type: ignore[attr-defined]
        fake.montage = montage  # type: ignore[attr-defined]
        return fake, build_calls, montage_calls

    def _run_main(
        self,
        argv: list[str],
        render_pdf_module: types.ModuleType | None,
    ) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with (
            mock.patch.object(self.module, "ROOT", self.root),
            mock.patch.object(self.module, "CATALOG_MD", self.root / "references" / "customer-success-catalog.md"),
            mock.patch.object(self.module, "INDEX_JSON", self.root / "references" / "template-index.json"),
            mock.patch.object(sys, "argv", ["render_customer_success.py", *argv]),
            mock.patch.dict(sys.modules, {"render_pdf": render_pdf_module}),
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
        ):
            code = self.module.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_default_output_logo_metadata_cover_and_no_preview(self) -> None:
        fake, build_calls, montage_calls = self._make_fake_render_pdf()
        before = _all_files(self.root)

        code, stdout, stderr = self._run_main(
            [
                "--template",
                SYNTHETIC_TEMPLATE_ID,
                "--var",
                "client_name=Acme Synthetic",
                "--var",
                "workflow=support triage",
            ],
            fake,
        )

        self.assertEqual(code, 0)
        self.assertIn("Acme Synthetic", stdout)
        self.assertIn("{owner_name}", stdout)
        self.assertIn(f"output/{SYNTHETIC_TEMPLATE_ID}.pdf", stderr)
        self.assertEqual(len(build_calls), 1)
        self.assertEqual(montage_calls, [])

        call = build_calls[0]
        expected_pdf = self.root / "output" / f"{SYNTHETIC_TEMPLATE_ID}.pdf"
        self.assertEqual(call["out_path"], expected_pdf)
        self.assertEqual(call["markdown"], stdout.strip())

        cfg = call["cfg"]
        assert isinstance(cfg, dict)
        self.assertEqual(cfg["logo"], self.root / "assets" / "logo.png")
        self.assertEqual(cfg["title"], "Client Account Profile")
        self.assertEqual(cfg["doc_type"], "ONBOARDING")
        self.assertEqual(cfg["eyebrow"], "CompleteTech LLC")
        self.assertTrue(cfg["cover"])
        self.assertEqual(
            cfg["meta"],
            [("REFERENCE", SYNTHETIC_TEMPLATE_ID.upper()), ("DATE", date.today().isoformat())],
        )
        self.assertEqual(cfg["doc_id"], SYNTHETIC_TEMPLATE_ID.upper())

        after = _all_files(self.root)
        self.assertEqual(after - before, {Path("output") / f"{SYNTHETIC_TEMPLATE_ID}.pdf"})

    def test_nested_destinations_custom_metadata_no_cover_and_preview_forwarding(self) -> None:
        fake, build_calls, montage_calls = self._make_fake_render_pdf()
        artifacts_root = self.base / "artifacts"
        nested_pdf = artifacts_root / "deep" / "pdf" / "account.pdf"
        nested_md = artifacts_root / "deep" / "md" / "account.md"
        nested_png = artifacts_root / "deep" / "img" / "account.png"
        custom_logo = self.base / "custom-brand" / "mark.png"
        custom_logo.parent.mkdir(parents=True)
        custom_logo.write_bytes(b"custom-logo")

        code, stdout, _ = self._run_main(
            [
                "--template",
                SYNTHETIC_TEMPLATE_ID,
                "--out",
                str(nested_pdf),
                "--markdown-out",
                str(nested_md),
                "--png",
                str(nested_png),
                "--logo",
                str(custom_logo),
                "--title",
                "Synthetic Profile",
                "--doc-type",
                "CUSTOMER SUCCESS - INTERNAL",
                "--subtitle",
                "Prepared for <b>Acme</b>",
                "--meta",
                "DOCUMENT NO.=CS-2026-0001",
                "--meta",
                "DATE=2026-06-15",
                "--meta",
                "ignored-entry-without-equals",
                "--watermark",
                "SYNTHETIC DRAFT",
                "--footer",
                "Custom footer line",
                "--no-cover",
                "--var",
                "client_name=Acme",
            ],
            fake,
        )

        self.assertEqual(code, 0)
        self.assertEqual(len(build_calls), 1)
        self.assertEqual(montage_calls, [(nested_pdf, nested_png)])

        self.assertEqual(nested_md.read_text(encoding="utf-8"), stdout.strip())
        self.assertIn("{workflow}", nested_md.read_text(encoding="utf-8"))

        cfg = build_calls[0]["cfg"]
        assert isinstance(cfg, dict)
        self.assertEqual(cfg["logo"], custom_logo)
        self.assertEqual(cfg["title"], "Synthetic Profile")
        self.assertEqual(cfg["doc_type"], "CUSTOMER SUCCESS - INTERNAL")
        self.assertEqual(cfg["subtitle"], "Prepared for <b>Acme</b>")
        self.assertEqual(cfg["meta"], [("DOCUMENT NO.", "CS-2026-0001"), ("DATE", "2026-06-15")])
        self.assertEqual(cfg["doc_id"], "CS-2026-0001")
        self.assertEqual(cfg["watermark"], "SYNTHETIC DRAFT")
        self.assertEqual(cfg["footer"], "Custom footer line")
        self.assertFalse(cfg["cover"])

        self.assertEqual(
            _all_files(artifacts_root),
            {
                Path("deep/pdf/account.pdf"),
                Path("deep/md/account.md"),
                Path("deep/img/account.png"),
            },
        )
        self.assertFalse((self.root / "output").exists())

    def test_missing_logo_sets_logo_none(self) -> None:
        fake, build_calls, _ = self._make_fake_render_pdf()
        missing_logo = self.base / "does-not-exist.png"

        code, _, _ = self._run_main(
            [
                "--template",
                SYNTHETIC_TEMPLATE_ID,
                "--out",
                str(self.base / "out" / "missing-logo.pdf"),
                "--logo",
                str(missing_logo),
            ],
            fake,
        )

        self.assertEqual(code, 0)
        cfg = build_calls[0]["cfg"]
        assert isinstance(cfg, dict)
        self.assertIsNone(cfg["logo"])

    def test_no_pdf_and_missing_render_backend_exit_zero_without_writing_outputs(self) -> None:
        before = _all_files(self.root)
        fake, build_calls, montage_calls = self._make_fake_render_pdf()

        code, stdout, stderr = self._run_main(
            [
                "--template",
                SYNTHETIC_TEMPLATE_ID,
                "--no-pdf",
                "--var",
                "client_name=NoPdf Co",
            ],
            fake,
        )
        self.assertEqual(code, 0)
        self.assertIn("NoPdf Co", stdout)
        self.assertEqual(stderr, "")
        self.assertEqual(build_calls, [])
        self.assertEqual(montage_calls, [])
        self.assertEqual(_all_files(self.root), before)

        code, stdout, stderr = self._run_main(
            [
                "--template",
                SYNTHETIC_TEMPLATE_ID,
                "--var",
                "client_name=Fallback Co",
            ],
            None,
        )
        self.assertEqual(code, 0)
        self.assertIn("Fallback Co", stdout)
        self.assertIn("[skip PDF]", stderr)
        self.assertEqual(_all_files(self.root), before)


class RenderPdfFeatureTests(unittest.TestCase):
    """Exercise scripts/render_pdf.py directly with installed runtime packages."""

    def setUp(self) -> None:
        render_pdf, skip_reason = _try_import_render_pdf()
        if render_pdf is None:
            self.skipTest(skip_reason or "render_pdf dependencies unavailable")
        self.render_pdf = render_pdf

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.md_path = self.base / "input.md"
        self.md_path.write_text(SYNTHETIC_MARKDOWN, encoding="utf-8")

    def _base_cfg(self, *, cover: bool) -> dict[str, object]:
        return {
            "logo": None,
            "title": "Synthetic Account Brief",
            "eyebrow": "CompleteTech LLC",
            "doc_type": "TEST ARTIFACT",
            "subtitle": "Prepared for <b>Northwind Synthetic</b>",
            "meta": [("REFERENCE", "SYN-001"), ("DATE", "2026-06-15")],
            "doc_id": "SYN-001",
            "watermark": "DEMO DRAFT",
            "footer": "CompleteTech LLC - synthetic test",
            "disclaimer": "Synthetic fixture for offline verification.",
            "cover": cover,
        }

    def test_markdown_to_story_contains_expected_flowables_and_page_break(self) -> None:
        from reportlab.platypus import ListFlowable, PageBreak, Table

        pal = self.render_pdf.palette()
        styles = self.render_pdf.make_styles(pal)
        story = self.render_pdf.markdown_to_story(SYNTHETIC_MARKDOWN, styles, 500.0, pal)

        self.assertTrue(any(isinstance(item, ListFlowable) for item in story))
        tables = [item for item in story if isinstance(item, Table)]
        self.assertEqual(len(tables), 2)  # data table + callout box
        page_breaks = [i for i, item in enumerate(story) if isinstance(item, PageBreak)]
        self.assertEqual(len(page_breaks), 1)

        all_text = " ".join(_flatten_paragraph_texts(story))
        for expected in (
            "Synthetic Account Brief",
            "Summary",
            "Key Points",
            "First bullet item",
            "Second bullet item",
            "Northwind Synthetic",
            "Internal callout note for review before sending.",
            "Post-Break Section",
        ):
            self.assertIn(expected, all_text)

        raw_html = " ".join(
            item.text for item in story if hasattr(item, "text") and isinstance(item.text, str)
        )
        self.assertIn("<b>bold text</b>", raw_html)
        self.assertIn("<b>strong text</b>", raw_html)
        self.assertIn("01", raw_html)
        self.assertIn("02", raw_html)

        after_break_text = " ".join(_flatten_paragraph_texts(story[page_breaks[0] + 1 :]))
        before_break_text = " ".join(_flatten_paragraph_texts(story[: page_breaks[0]]))
        self.assertIn("Summary", before_break_text)
        self.assertNotIn("Post-Break Section", before_break_text)
        self.assertIn("Post-Break Section", after_break_text)

    def test_build_pdf_readable_with_and_without_cover_and_preserves_input(self) -> None:
        original_md = self.md_path.read_bytes()
        pdf_with_cover = self.base / "out" / "with-cover.pdf"
        pdf_no_cover = self.base / "out" / "no-cover.pdf"

        self.render_pdf.build_pdf(SYNTHETIC_MARKDOWN, self._base_cfg(cover=True), pdf_with_cover)
        self.render_pdf.build_pdf(SYNTHETIC_MARKDOWN, self._base_cfg(cover=False), pdf_no_cover)

        for path in (pdf_with_cover, pdf_no_cover):
            data = path.read_bytes()
            self.assertTrue(data.startswith(b"%PDF-"))
            self.assertGreater(len(data), 500)

        self.assertEqual(self.md_path.read_bytes(), original_md)
        self.assertEqual(
            _all_files(self.base),
            {
                Path("input.md"),
                Path("out/with-cover.pdf"),
                Path("out/no-cover.pdf"),
            },
        )

        pdfium, _, skip_reason = _try_import_preview_deps()
        if pdfium is None:
            self.skipTest(skip_reason or "pypdfium2 unavailable for PDF page verification")

        doc_cover = pdfium.PdfDocument(str(pdf_with_cover))
        doc_no_cover = pdfium.PdfDocument(str(pdf_no_cover))
        try:
            self.assertEqual(len(doc_cover), 3)
            self.assertEqual(len(doc_no_cover), 2)

            p1 = doc_no_cover[0].get_textpage().get_text_range()
            p2 = doc_no_cover[1].get_textpage().get_text_range()
            self.assertIn("Synthetic Account Brief", p1)
            self.assertIn("Northwind Synthetic", p1)
            self.assertIn("Internal callout note", p1)
            self.assertNotIn("Post-Break Section", p1)
            self.assertIn("Post-Break Section", p2)

            cover_text = doc_cover[0].get_textpage().get_text_range()
            self.assertIn("TEST ARTIFACT", cover_text)
            self.assertIn("SYN-001", cover_text)
        finally:
            doc_cover.close()
            doc_no_cover.close()

    def test_cli_generates_pdf_and_decodable_png_montage(self) -> None:
        _, Image, skip_reason = _try_import_preview_deps()
        if Image is None:
            self.skipTest(skip_reason or "preview dependencies unavailable for PNG montage check")

        original_md = self.md_path.read_bytes()
        out_dir = self.base / "nested" / "run"
        out_pdf = out_dir / "brief.pdf"
        out_png = out_dir / "preview.png"
        stdout = io.StringIO()

        with (
            mock.patch.object(
                sys,
                "argv",
                [
                    "render_pdf.py",
                    "--markdown",
                    str(self.md_path),
                    "--out",
                    str(out_pdf),
                    "--png",
                    str(out_png),
                    "--title",
                    "Synthetic CLI Brief",
                    "--doc-type",
                    "INTERNAL",
                    "--meta",
                    "REF=CLI-001",
                    "--no-cover",
                ],
            ),
            contextlib.redirect_stdout(stdout),
        ):
            code = self.render_pdf.main()

        self.assertEqual(code, 0)
        self.assertTrue(out_pdf.exists())
        self.assertTrue(out_png.exists())
        self.assertEqual(self.md_path.read_bytes(), original_md)
        self.assertEqual(
            _all_files(self.base),
            {
                Path("input.md"),
                Path("nested/run/brief.pdf"),
                Path("nested/run/preview.png"),
            },
        )

        with Image.open(out_png) as img:
            img.load()
            self.assertEqual(img.format, "PNG")
            self.assertEqual(img.mode, "RGB")
            self.assertGreater(img.width, img.height)  # 2-page side-by-side montage


if __name__ == "__main__":
    unittest.main()

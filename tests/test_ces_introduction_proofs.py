"""Regression checks for the CES 2027 introductory review proofs; no network access."""
import re
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CES_DIR = ROOT / "docs" / "ces-2027"

A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
AP_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/extended-properties}"
DC_NS = "{http://purl.org/dc/elements/1.1/}"


class CesIntroductionProofsTests(unittest.TestCase):
    def test_readme_proof_links_resolve_and_document_projection_pdf(self):
        readme = (CES_DIR / "README.md").read_text(encoding="utf-8")
        for filename in (
            "intro-card.pdf",
            "one-page-introduction.pdf",
            "introduction.pptx",
            "introduction.pdf",
        ):
            self.assertIn(f"]({filename})", readme)
            self.assertTrue((CES_DIR / filename).is_file(), f"Missing {filename}")
        self.assertIn("projection", readme.lower())

    def test_pptx_metadata_theme_fonts_and_slide4_sources(self):
        pptx_path = CES_DIR / "introduction.pptx"
        with zipfile.ZipFile(pptx_path) as archive:
            names = set(archive.namelist())
            slide_names = [f"ppt/slides/slide{i}.xml" for i in range(1, 6)]
            notes_names = [f"ppt/notesSlides/notesSlide{i}.xml" for i in range(1, 6)]
            for required in slide_names + notes_names:
                self.assertIn(required, names)

            app_root = ET.fromstring(archive.read("docProps/app.xml"))
            self.assertEqual(app_root.findtext(f"{AP_NS}Slides"), "5")
            self.assertEqual(app_root.findtext(f"{AP_NS}Notes"), "5")

            core_root = ET.fromstring(archive.read("docProps/core.xml"))
            title = core_root.findtext(f"{DC_NS}title")
            self.assertIsNotNone(title)
            self.assertNotEqual(title.strip(), "Presentation")
            self.assertIn("Introduction Deck", title)

            for theme_name in (
                "ppt/theme/theme1.xml",
                "ppt/slideMasters/theme/theme2.xml",
                "ppt/notesMasters/theme/theme3.xml",
            ):
                theme_root = ET.fromstring(archive.read(theme_name))
                major = theme_root.find(f".//{A_NS}majorFont/{A_NS}latin")
                minor = theme_root.find(f".//{A_NS}minorFont/{A_NS}latin")
                self.assertIsNotNone(major)
                self.assertIsNotNone(minor)
                self.assertEqual(major.attrib.get("typeface"), "Space Grotesk")
                self.assertEqual(minor.attrib.get("typeface"), "DM Sans")

            for slide_name in slide_names:
                slide_root = ET.fromstring(archive.read(slide_name))
                typefaces = {
                    el.attrib["typeface"]
                    for el in slide_root.iter()
                    if "typeface" in el.attrib
                }
                self.assertNotIn("Arial", typefaces)
                self.assertTrue(typefaces.issubset({"Space Grotesk", "DM Sans"}))

            notes4_root = ET.fromstring(archive.read("ppt/notesSlides/notesSlide4.xml"))
            notes4_text = "\n".join(
                el.text for el in notes4_root.iter(f"{A_NS}t") if el.text
            )
            self.assertNotIn("#L124-L126", notes4_text)
            self.assertIn("profile/README.md#L24-L25", notes4_text)
            self.assertIn("profile/README.md#L132", notes4_text)

    def test_pdfs_have_expected_page_counts_and_embedded_fonts(self):
        expected = {
            "intro-card.pdf": 2,
            "one-page-introduction.pdf": 1,
            "introduction.pdf": 5,
        }
        for filename, pages in expected.items():
            raw = (CES_DIR / filename).read_bytes()
            self.assertTrue(raw.startswith(b"%PDF-"), f"{filename} is not a PDF")
            pages_dicts = [
                d
                for d in re.findall(rb"<<(.*?)>>", raw, flags=re.DOTALL)
                if re.search(rb"/Type\s*/Pages\b", d)
            ]
            self.assertTrue(pages_dicts, f"{filename} missing /Pages object")
            self.assertTrue(
                any(
                    re.search(rb"/Count\s+" + str(pages).encode() + rb"\b", d)
                    for d in pages_dicts
                ),
                f"{filename} expected {pages} pages",
            )
            self.assertRegex(
                raw,
                rb"/FontFile[23]?\b",
                f"{filename} must embed fonts",
            )


if __name__ == "__main__":
    unittest.main()

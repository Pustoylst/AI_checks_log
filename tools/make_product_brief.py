"""Create the customer brief from the reviewed Markdown; no external requests."""
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = ROOT / "docs" / "FINAL_PRODUCT.md"
    target = source.with_suffix(".docx")
    if target.exists():
        raise SystemExit(f"Refusing to overwrite existing document: {target}")
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(1.4)
    section.left_margin = section.right_margin = Cm(1.5)
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.0
    for name, size in (("Heading 1", 15), ("Heading 2", 11)):
        style = document.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.paragraph_format.space_before = Pt(5)
        style.paragraph_format.space_after = Pt(4)
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            document.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            document.add_heading(line[3:], level=2)
        elif line.strip():
            document.add_paragraph(line)
    document.save(target)
    reopened = Document(target)
    text = "\n".join(p.text for p in reopened.paragraphs)
    for term in ("Jeff", "Сравнительная характеристика", "Оценка пользователей"):
        assert term in text, term
    assert len(reopened.paragraphs) == len([line for line in source.read_text(encoding="utf-8").splitlines() if line.strip()])
    print(f"PASS DOCX saved and reopened: {target.name}; {len(text)} characters")
    print("Pagination requires Word/LibreOffice visual review; no rendered page count asserted.")


if __name__ == "__main__":
    main()

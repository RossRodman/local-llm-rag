from pathlib import Path

import pytest

from app.ingest.pdf import PdfError, clean_text, read_pdf
from tests.pdfs import encrypt, write_pdf


def test_reads_text_page_by_page(tmp_path: Path) -> None:
    path = write_pdf(
        tmp_path / "handbook.pdf",
        ["Welcome to the handbook.\nVacation is 25 days a year.", "", "Remote work is allowed."],
        title="Employee  Handbook",
    )

    pdf = read_pdf(path)

    assert pdf.title == "Employee Handbook"
    assert pdf.pages == [
        "Welcome to the handbook. Vacation is 25 days a year.",
        "",
        "Remote work is allowed.",
    ]


def test_no_title(tmp_path: Path) -> None:
    assert read_pdf(write_pdf(tmp_path / "a.pdf", ["Text."])).title is None


def test_scanned_pdf_has_no_text(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "scan.pdf", ["", ""])

    with pytest.raises(PdfError, match="scanned PDF"):
        read_pdf(path)


def test_not_a_pdf(tmp_path: Path) -> None:
    path = tmp_path / "fake.pdf"
    path.write_bytes(b"this is not a pdf")

    with pytest.raises(PdfError, match="Not a readable PDF"):
        read_pdf(path)


def test_password_protected(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "secret.pdf", ["Top secret."])
    encrypt(path, "hunter2")

    with pytest.raises(PdfError, match="password-protected"):
        read_pdf(path)


def test_encrypted_without_a_password_opens(tmp_path: Path) -> None:
    path = write_pdf(tmp_path / "locked.pdf", ["Readable anyway."])
    encrypt(path, "")

    assert read_pdf(path).pages == ["Readable anyway."]


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("infor-\nmation retrieval", "information retrieval"),
        ("one\ntwo  \n  three", "one two three"),
        ("first paragraph\n\n\nsecond\nparagraph", "first paragraph\n\nsecond paragraph"),
        ("tabs\tand\u00a0no-break  spaces", "tabs and no-break spaces"),
        ("windows\r\nline\rends\x00", "windows line ends"),
        ("  \n \n ", ""),
        ("well-known\nterm", "well-known term"),
        ("\ufb01nal e\ufb00ect", "final effect"),
    ],
)
def test_clean_text(raw: str, clean: str) -> None:
    assert clean_text(raw) == clean

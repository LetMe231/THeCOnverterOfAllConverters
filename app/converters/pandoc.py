"""
Pandoc-based document converters.

Requires ``pandoc`` (and for PDF output, a LaTeX engine such as
``pdflatex`` or ``xelatex``) to be installed and on the system PATH.
"""

import subprocess
from .registry import Conversion, register


class PandocError(RuntimeError):
    """Raised when a pandoc subprocess exits with a non-zero code."""


def _run(cmd: list[str]) -> None:
    """Execute a Pandoc command and raise on failure."""
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        raise PandocError(
            f"'{cmd[0]}' not found. Please install Pandoc and ensure it is on your PATH."
        )
    if result.returncode != 0:
        raise PandocError(result.stderr or result.stdout)


# -- Common document extensions -------------------------------------------

_DOC_EXTS = ("md", "txt", "html", "htm", "rtf", "docx", "odt", "rst", "tex", "epub", "csv", "tsv", "json", "xml")


def doc_convert(input_path: str, output_path: str, options: dict) -> None:
    """Generic Pandoc conversion — output format is inferred from extension."""
    _run(["pandoc", input_path, "-o", output_path, "--standalone"])


def doc_to_pdf(input_path: str, output_path: str, options: dict) -> None:
    """Convert a document to PDF via Pandoc + LaTeX."""
    _run(["pandoc", input_path, "-o", output_path,
           "--pdf-engine=xelatex", "-V", "geometry:margin=1in"])


# =========================================================================
#  Register all Pandoc conversions
# =========================================================================

register(Conversion(
    key="doc_to_pdf", label="Document → PDF",
    input_exts=("md", "txt", "html", "htm", "rtf", "docx", "odt", "rst", "tex", "epub"),
    output_ext="pdf", engine="pandoc", category="document", run=doc_to_pdf,
))
register(Conversion(
    key="doc_to_docx", label="Document → DOCX",
    input_exts=("md", "txt", "html", "htm", "rtf", "odt", "rst", "tex", "epub"),
    output_ext="docx", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_html", label="Document → HTML",
    input_exts=("md", "txt", "rtf", "docx", "odt", "rst", "tex", "epub"),
    output_ext="html", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_md", label="Document → Markdown",
    input_exts=("html", "htm", "docx", "odt", "rst", "tex", "epub", "rtf"),
    output_ext="md", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_rst", label="Document → reStructuredText",
    input_exts=("md", "txt", "html", "htm", "docx", "odt", "tex", "epub"),
    output_ext="rst", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_latex", label="Document → LaTeX",
    input_exts=("md", "txt", "html", "htm", "docx", "odt", "rst", "epub"),
    output_ext="tex", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_epub", label="Document → EPUB",
    input_exts=("md", "txt", "html", "htm", "docx", "odt", "rst", "tex"),
    output_ext="epub", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_odt", label="Document → ODT",
    input_exts=("md", "txt", "html", "htm", "docx", "rst", "tex", "epub"),
    output_ext="odt", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_rtf", label="Document → RTF",
    input_exts=("md", "txt", "html", "htm", "docx", "odt", "rst", "tex", "epub"),
    output_ext="rtf", engine="pandoc", category="document", run=doc_convert,
))
register(Conversion(
    key="doc_to_txt", label="Document → Plain Text",
    input_exts=("md", "html", "htm", "docx", "odt", "rst", "tex", "epub", "rtf"),
    output_ext="txt", engine="pandoc", category="document", run=doc_convert,
))

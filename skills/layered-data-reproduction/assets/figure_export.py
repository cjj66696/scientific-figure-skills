"""Reusable Matplotlib exports. Keep format selection local to this instance."""
from dataclasses import dataclass
from pathlib import Path
from numbers import Integral
import re

import matplotlib as mpl


@dataclass
class FigureExporter:
    directory: Path
    formats: tuple = ("svg", "png", "pdf")
    dpi: int = 300

    def __post_init__(self):
        self.configure(self.formats, self.dpi)
        self.directory = Path(self.directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def configure(self, formats, dpi):
        if isinstance(formats, str):
            formats = [formats]
        if not isinstance(formats, (tuple, list)):
            raise ValueError("Provide one format or a list of formats")
        selected = tuple(str(f).lower().lstrip(".") for f in formats)
        if not selected or not set(selected) <= {"svg", "png", "pdf"}:
            raise ValueError("Choose one or more of svg, png, pdf")
        if isinstance(dpi, bool) or not isinstance(dpi, Integral) or dpi <= 0:
            raise ValueError("DPI must be a positive integer")
        self.formats = tuple(dict.fromkeys(selected))
        self.dpi = int(dpi)

    def _path(self, name, extension):
        if (not isinstance(name, str) or not name.strip(". ")
                or re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
                or name.endswith((" ", "."))):
            raise ValueError("Provide a file stem, without path or extension")
        target = self.directory / f"{name}.{extension}"
        if target.is_symlink() or target.resolve().parent != self.directory.resolve():
            raise ValueError("Export must remain within its target directory")
        return target

    def save(self, figure, name):
        paths = [self._path(name, fmt) for fmt in self.formats]
        with mpl.rc_context({"pdf.fonttype": 42, "svg.fonttype": "none"}):
            for path in paths:
                figure.savefig(path, dpi=self.dpi, bbox_inches="tight", facecolor="white")
        return paths

    def pdf_book(self, figures, name):
        if "pdf" not in self.formats:
            return None
        from matplotlib.backends.backend_pdf import PdfPages
        path = self._path(name, "pdf")
        with mpl.rc_context({"pdf.fonttype": 42}), PdfPages(path) as book:
            for figure in figures:
                book.savefig(figure, dpi=self.dpi, bbox_inches="tight")
        return path

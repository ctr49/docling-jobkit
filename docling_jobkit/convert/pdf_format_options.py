"""Opt-in, distribution-provided PDF format option factories.

Factories are discovered once per manager, never from request-supplied import
paths. Returning None declines a request; two matching factories are an error.
"""

from importlib.metadata import entry_points
from typing import Protocol

from docling.datamodel.service.options import ConvertDocumentsOptions
from docling.document_converter import PdfFormatOption

ENTRY_POINT_GROUP = "docling_jobkit.pdf_format_options"


class PdfFormatOptionFactory(Protocol):
    def __call__(
        self, request: ConvertDocumentsOptions, default: PdfFormatOption
    ) -> PdfFormatOption | None:
        """Return a replacement, or None to retain the built-in option."""
        ...


def load_pdf_format_option_factories() -> list[PdfFormatOptionFactory]:
    factories = []
    seen = set()
    for entry_point in sorted(
        entry_points(group=ENTRY_POINT_GROUP), key=lambda item: item.name
    ):
        if entry_point.name in seen:
            raise ValueError(f"Duplicate PDF format option factory: {entry_point.name}")
        seen.add(entry_point.name)
        factory = entry_point.load()
        if not callable(factory):
            raise TypeError(
                f"PDF format option factory {entry_point.name} is not callable"
            )
        factories.append(factory)
    return factories

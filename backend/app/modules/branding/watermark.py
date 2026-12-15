"""The school logo as a washed-out page background on every generated PDF."""

from __future__ import annotations

from io import BytesIO
from typing import Callable, Optional

from reportlab.lib.utils import ImageReader
from sqlalchemy.ext.asyncio import AsyncSession

# 0.75 washes the logo out by 75%, leaving it at 25% strength behind the text.
WASH = 0.75
# The logo fits in a square this share of the page width, centred on the page.
WIDTH_SHARE = 0.6


def _reader(logo: Optional[bytes]) -> Optional[ImageReader]:
    if not logo:
        return None
    try:
        return ImageReader(BytesIO(logo))
    except Exception:  # an unreadable logo must not break the document
        return None


def draw_watermark(
    canvas,
    logo: Optional[bytes],
    page_width: float,
    page_height: float,
    wash: float = WASH,
    width_share: float = WIDTH_SHARE,
) -> None:
    """Draw the logo centred on the page. Call before the page content so it stays behind."""
    reader = _reader(logo)
    if reader is None:
        return
    image_width, image_height = reader.getSize()
    box = min(page_width, page_height) * width_share
    scale = min(box / image_width, box / image_height)
    width, height = image_width * scale, image_height * scale
    canvas.saveState()
    canvas.setFillAlpha(max(0.0, min(1.0, 1 - wash)))
    canvas.drawImage(
        reader,
        (page_width - width) / 2,
        (page_height - height) / 2,
        width=width,
        height=height,
        mask="auto",
    )
    canvas.restoreState()


def watermark_page(logo: Optional[bytes], then: Optional[Callable] = None) -> Callable:
    """A platypus page callback (onFirstPage / onLaterPages) drawing the logo, then ``then``."""

    def paint(canvas, doc):
        draw_watermark(canvas, logo, *doc.pagesize)
        if then is not None:
            then(canvas, doc)

    return paint


async def school_logo(db: AsyncSession, school_id: Optional[int]) -> Optional[bytes]:
    """The school's logo (else the platform logo); None when there is none or it cannot be read."""
    from app.db.models.identity import School
    from app.modules.branding.storage import logo_for_school

    try:
        school = await db.get(School, school_id) if school_id else None
        return await logo_for_school(db, school)
    except Exception:  # a missing logo store must not stop a download
        return None

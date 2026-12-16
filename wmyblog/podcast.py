"""Render the interview podcast RSS feed."""

from __future__ import annotations

import datetime
import logging

import pandas as pd
from mako.template import Template

from .config import TZ, Paths
from .storage import read_json, write_text

LOGGER = logging.getLogger(__name__)


def render_podcast(paths: Paths) -> None:
    info: dict[str, dict[str, str]] = read_json(paths.transcript_info_file)
    audio: dict[str, str] = read_json(paths.podcast_url_file)
    current_date = datetime.datetime.now(TZ).date().strftime("%a, %d %b %Y")

    items = []
    for key, info_item in info.items():
        title = info_item["name"][12:]
        date = pd.to_datetime(f"20{key[:6]}", format="%Y%m%d")
        pub_date = date.strftime("%a, %d %b %Y")
        items.append((title, pub_date, key, audio[key]))

    template = Template(
        filename=str(paths.templates / "podcast_index.html")
    )
    xml = template.render(current_date=current_date, item_li=items)
    out_file = paths.podcast_dir / "podcast.xml"
    write_text(out_file, xml)
    LOGGER.info("%s saved", out_file)

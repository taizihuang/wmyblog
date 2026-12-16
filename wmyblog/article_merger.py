"""Merge the old CT snapshots with the UDN article text.

UDN pages are the source of truth for articles; CT pages are only used for the
oldest posts that disappeared from UDN.  Both formats keep annotations
("后注") as extra paragraphs at the end of the article.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

import pandas as pd
from bs4 import BeautifulSoup

from .config import Paths
from .storage import read_json

LOGGER = logging.getLogger(__name__)
ANNOTATION_PREFIX = "【後註"


@dataclass(frozen=True)
class LoadedArticle:
    old: BeautifulSoup
    new: BeautifulSoup


class ArticleMerger:
    def __init__(self, paths: Paths, df_article: pd.DataFrame | None = None) -> None:
        self.paths = paths
        self.id_dict: dict[str, str] = read_json(paths.id_file)
        self.corrections: dict[str, list[dict[str, str]]] = read_json(
            paths.correction_file
        )
        self.ct_ids = list(self.id_dict)
        if df_article is None:
            df_article = pd.read_pickle(paths.article_file)
        self.article_ids = list(df_article["id"])
        self.udn_ids = [art_id for art_id in self.article_ids if art_id not in self.id_dict]
        self.id_list = self.ct_ids + self.udn_ids
        self.posts = (
            df_article.drop_duplicates("id", keep="first").set_index("id")["post"].to_dict()
        )

    # -- loading ----------------------------------------------------------

    @staticmethod
    def _localize_images(soup: BeautifulSoup) -> None:
        for image in soup.find_all("img"):
            if not image.has_attr("src"):
                continue
            src = image.attrs["src"].replace("\r", "").replace("\n", "")
            image.attrs["src"] = f"./img/{src.split('/')[-1]}"

    def load_article(self, art_id: str) -> LoadedArticle:
        old_id = self.id_dict.get(art_id)
        if old_id is not None:
            old_html = (self.paths.ct_dir / f"{old_id}.html").read_text(
                encoding="utf-8"
            )
            old_post = BeautifulSoup(old_html, features="lxml")
        else:
            old_post = BeautifulSoup("", features="lxml")

        post = self.posts.get(art_id)
        if post is None:
            raise KeyError(f"article {art_id} not found in article.pkl")
        for correction in self.corrections.get(art_id, []):
            post = post.replace(correction["original"], correction["correction"])
        new_post = BeautifulSoup(post, features="lxml")

        self._localize_images(old_post)
        self._localize_images(new_post)
        return LoadedArticle(old=old_post, new=new_post)

    # -- splitting --------------------------------------------------------

    @staticmethod
    def _strip_span_styles(html: str) -> str:
        return re.sub(r"<span style=.*?>(.*?)</span>", r"\1", html)

    @staticmethod
    def _is_annotation(element: object) -> bool:
        try:
            return element.text[:3] == ANNOTATION_PREFIX
        except AttributeError:
            return False

    def _split_post(self, art_id: str, loaded: LoadedArticle) -> str:
        post = loaded.old if art_id in self.id_dict else loaded.new
        first_paragraph = post.find("p")
        content = ""

        if first_paragraph is None:
            if post.find("div"):
                for child in post.div.children:
                    content += str(child)
            elif post.find("span"):
                for child in post.span.children:
                    content += str(child)
            else:
                LOGGER.warning("article %s has no body and no wrapper", art_id)
            content = f"<p>{content}</p>"
            LOGGER.info("article %s uses raw text fallback", art_id)
        else:
            paragraph = first_paragraph
            sibling = first_paragraph.previousSibling
            while sibling is not None:
                paragraph = sibling
                sibling = sibling.previousSibling
            content += str(paragraph)

            while paragraph.nextSibling is not None:
                paragraph = paragraph.nextSibling
                if self._is_annotation(paragraph):
                    break
                content += str(paragraph)

        content = content.replace("戦", "戰")
        return self._strip_span_styles(content)

    def _ct_split_annotation(self, loaded: LoadedArticle) -> list[str]:
        annotations: list[str] = []
        new_paragraphs = loaded.new.find_all("p")
        article_box = loaded.old.find(class_="articlebox")
        old_paragraphs = article_box.find_all("p") if article_box else []

        paragraph = None
        found = False
        for paragraph in old_paragraphs:
            if paragraph.text[:3] == ANNOTATION_PREFIX:
                annotations.append(str(paragraph))
                found = True
                break

        if not found and len(new_paragraphs) == len(old_paragraphs):
            return []

        if not found and old_paragraphs:
            paragraph = old_paragraphs[-1]

        if paragraph is not None:
            while paragraph.next_sibling is not None:
                paragraph = paragraph.next_sibling
                if self._is_annotation(paragraph):
                    annotations.append(str(paragraph))
                elif annotations:
                    annotations[-1] += str(paragraph)

        if len(new_paragraphs) > len(old_paragraphs):
            for paragraph in new_paragraphs[len(old_paragraphs) :]:
                if self._is_annotation(paragraph):
                    annotations.append(str(paragraph))
                    break
            while paragraph.next_sibling is not None:
                paragraph = paragraph.next_sibling
                if self._is_annotation(paragraph):
                    annotations.append(str(paragraph))
                elif annotations:
                    annotations[-1] += str(paragraph)

        return [self._strip_span_styles(annotation) for annotation in annotations]

    def _udn_split_annotation(self, loaded: LoadedArticle) -> list[str]:
        annotations: list[str] = []
        paragraphs = loaded.new.find_all("p")
        if not paragraphs:
            return annotations

        paragraph = None
        for paragraph in paragraphs:
            if paragraph.text[:3] == ANNOTATION_PREFIX:
                annotations.append(str(paragraph))
                break
        else:
            return annotations

        while paragraph.next_sibling is not None:
            paragraph = paragraph.next_sibling
            if self._is_annotation(paragraph):
                annotations.append(str(paragraph))
            elif annotations:
                annotations[-1] += str(paragraph)

        return [self._strip_span_styles(annotation) for annotation in annotations]

    # -- public API -------------------------------------------------------

    def split_annotation(self, art_id: str) -> list[str]:
        loaded = self.load_article(art_id)
        return self.split_annotation_from(art_id, loaded)

    def split_annotation_from(
        self, art_id: str, loaded: LoadedArticle
    ) -> list[str]:
        if art_id in self.id_dict:
            return self._ct_split_annotation(loaded)
        return self._udn_split_annotation(loaded)

    def split_post(self, art_id: str) -> str:
        loaded = self.load_article(art_id)
        return self._split_post(art_id, loaded)

    def split(self, art_id: str) -> tuple[str, list[str]]:
        """Return post HTML and annotation HTML using a single parse."""

        loaded = self.load_article(art_id)
        post = self._split_post(art_id, loaded)
        annotations = self.split_annotation_from(art_id, loaded)
        return post, annotations

    def merge_article(self, art_id: str) -> str:
        post, annotations = self.split(art_id)
        return post + "".join(annotations)

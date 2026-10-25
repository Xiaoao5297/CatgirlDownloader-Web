import requests
import time
from typing import Optional

from .api_base import BaseDownloaderAPI


class WaifuDownloaderAPI(BaseDownloaderAPI):
    """Waifu images via the nekos.best API.

    The old waifu.im / waifu.pics services are dead (their domains now serve
    unrelated content), so the "Waifu" source is backed by nekos.best instead.
    """

    BASE = "https://nekos.best/api/v2"

    # Categories usable by this source. "waifu" keeps the original meaning of
    # the source, the others are animated actions kept from the old picker.
    CATEGORIES = ["waifu", "neko", "kitsune", "husbando"]

    def __init__(self, tags: str = "", settings=None) -> None:
        super().__init__()
        self.category = "waifu"
        self.set_tags(tags or "")

    def set_tags(self, tags: str) -> None:
        # Accept "|" or comma as delimiters; use the first valid category.
        for p in (tags or "").replace(",", "|").split("|"):
            p = p.strip().lower()
            if p in self.CATEGORIES:
                self.category = p
                break

    def get_page(self, nsfw: Optional[bool] = None, tags: Optional[list] = None) -> Optional[str]:
        try:
            params = {}
            if tags:
                params["amount"] = 1
            r = requests.get(f"{self.BASE}/{self.category}", params=params, timeout=10)
            if r.status_code == 200:
                return r.text
            print(f"nekos.best API returned status {r.status_code}")
            return None
        except Exception as e:
            print(e)
            return None

    def get_page_url(self, response: Optional[str]) -> Optional[str]:
        if not response:
            return None
        try:
            import json
            data = json.loads(response)
            self.info = data
            return data["results"][0]["url"]
        except Exception as e:
            print(e)
            return None

    def get_image_url(self, nsfw_mode: str = "BLOCK_NSFW") -> Optional[str]:
        # nekos.best has no NSFW content; every mode behaves the same.
        return self.get_page_url(self.get_page(None, [self.category]))

    def _item(self) -> Optional[dict]:
        try:
            return self.info["results"][0]
        except Exception:
            return None

    def get_artist(self, info: Optional[dict] = None) -> Optional[str]:
        item = self._item()
        if item and item.get("artist_name"):
            return item["artist_name"]
        return None

    def get_link(self, info: Optional[dict] = None) -> None:
        item = self._item()
        if item and item.get("source_url"):
            return item["source_url"]
        return None

    def get_image(self, url: str) -> Optional[bytes]:
        # The CDN rejects browser-like UAs but accepts plain ones,
        # so the base class UA ("CatgirlDownloaderWeb/1.0") works here.
        return super().get_image(url)

    def get_filename_suggestion(self, extension: Optional[str], info: Optional[dict] = None) -> str:
        item = self._item()
        image_id = "unknown"
        if item and item.get("url"):
            image_id = item["url"].rstrip("/").split("/")[-1]
            if "." in image_id:
                image_id = image_id.rsplit(".", 1)[0]
        if extension:
            return f"nekosbest_{image_id}.{extension}"
        return f"nekosbest_{image_id}"

    def get_metadata(self) -> dict:
        item = self._item()
        if not item:
            return {}
        meta = {}
        if item.get("artist_name"):
            meta["artist"] = item["artist_name"]
        if item.get("artist_href"):
            meta["artist_profile"] = item["artist_href"]
        if item.get("source_url"):
            meta["source"] = item["source_url"]
        dims = item.get("dimensions") or {}
        if dims.get("width") and dims.get("height"):
            meta["width"] = dims["width"]
            meta["height"] = dims["height"]
        return meta

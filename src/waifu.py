"""Waifu image sources.

The original waifu.im service shut down permanently on 2026-10-24. Community
instances run a shared .NET rewrite of the API (same endpoints/contract), so
they are wrapped by a single configurable class.
"""

import requests
import time
from typing import Optional

from .api_base import BaseDownloaderAPI


class WaifuDownloaderAPI(BaseDownloaderAPI):
    """Waifu images via the nekos.best API.

    Kept as the "Waifu" source replacement; nekos.best has no NSFW content.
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


class WaifuInstanceAPI(BaseDownloaderAPI):
    """Community instance of the waifu.im API rewrite (.NET).

    All known instances share the same contract:
      GET /images?isNsfw=false|true|all&includedTags=a,b  (lowercase params!)
      GET /tags
    Response: {"items": [{id, url, artists, source, isNsfw, ...}], "totalCount"}
    """

    BASE = ""  # API base URL, set by subclasses

    # The API is case-sensitive: isNsfw must be lowercase, or it is ignored.
    _NSFW_PARAM = {"BLOCK_NSFW": "false", "ONLY_NSFW": "true", "SHOW_EVERYTHING": "all"}

    _session = None

    def __init__(self, tags: str = "", settings=None) -> None:
        super().__init__()
        if not self.BASE:
            raise ValueError("WaifuInstanceAPI requires a BASE url")
        self.tags = []
        self.set_tags(tags or "")
        self._timeout = 30  # onrender free instances may cold-start slowly

    def _get(self, path: str, params: Optional[dict] = None) -> Optional[dict]:
        try:
            r = requests.get(f"{self.BASE}{path}", params=params, timeout=self._timeout)
            if r.status_code == 200:
                return r.json()
            print(f"{self.BASE} returned status {r.status_code} for {path}")
            return None
        except Exception as e:
            print(f"{self.BASE}{path} error: {e}")
            return None

    def set_tags(self, tags: str) -> None:
        parts = (tags or "").replace(",", "|").split("|")
        self.tags = [p.strip().lower() for p in parts if p.strip()]

    def get_image_url(self, nsfw_mode: str = "BLOCK_NSFW") -> Optional[str]:
        params = {"isNsfw": self._NSFW_PARAM.get(nsfw_mode, "false")}
        if self.tags:
            params["includedTags"] = ",".join(self.tags)
        data = self._get("/images", params)
        if not data:
            return None
        items = data.get("items") or []
        if not items:
            # Requested tag combination may be empty; retry without tags.
            params.pop("includedTags", None)
            data = self._get("/images", params)
            items = (data or {}).get("items") or []
            if not items:
                return None
        self.info = items[0]
        return self.info.get("url")

    def _item(self) -> Optional[dict]:
        return self.info if isinstance(self.info, dict) else None

    def get_artist(self, info: Optional[dict] = None) -> Optional[str]:
        item = info if info else self._item()
        if not item:
            return None
        artists = item.get("artists")
        if isinstance(artists, list) and artists:
            return artists[0].get("name")
        return None

    def get_link(self, info: Optional[dict] = None) -> Optional[str]:
        item = info if info else self._item()
        if item and item.get("source"):
            return item["source"]
        return None

    def get_image(self, url: str) -> Optional[bytes]:
        # Instance CDNs serve images fine with a plain UA (base class).
        return super().get_image(url)

    def get_filename_suggestion(self, extension: Optional[str], info: Optional[dict] = None) -> str:
        item = info if info else self._item()
        image_id = str(item.get("id", int(time.time()))) if item else str(int(time.time()))
        if extension:
            return f"{self.PREFIX}_{image_id}.{extension}"
        return f"{self.PREFIX}_{image_id}"

    def get_metadata(self) -> dict:
        item = self._item()
        if not item:
            return {}
        meta = {}
        artist = self.get_artist()
        if artist:
            meta["artist"] = artist
        if item.get("source"):
            meta["source"] = item["source"]
        if item.get("uploadedAt"):
            meta["created_at"] = item["uploadedAt"]
        if "isNsfw" in item:
            meta["nsfw"] = bool(item["isNsfw"])
        if "isAnimated" in item:
            meta["gif"] = bool(item["isAnimated"])
        if item.get("width") and item.get("height"):
            meta["width"] = item["width"]
            meta["height"] = item["height"]
        if item.get("byteSize") is not None:
            meta["size"] = item["byteSize"]
        tags = item.get("tags")
        if isinstance(tags, list):
            names = [t.get("name", "") for t in tags if isinstance(t, dict) and t.get("name")]
            if names:
                meta["tags"] = names
        return meta


class WaifuKorryAPI(WaifuInstanceAPI):
    """KorryKatti's instance (Render free tier; first request may cold-start)."""

    BASE = "https://waifu-api-031n.onrender.com"
    PREFIX = "waifu_korry"


class WaifuMarekAPI(WaifuInstanceAPI):
    """Marek-SWK's instance."""

    BASE = "https://api.marek-server.com"
    PREFIX = "waifu_marek"


class WaifuMaxAPI(WaifuInstanceAPI):
    """Max's instance (waifu.best)."""

    BASE = "https://api.waifu.best"
    PREFIX = "waifu_max"

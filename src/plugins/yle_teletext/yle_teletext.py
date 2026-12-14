import logging
import re
from io import BytesIO

from PIL import Image

from plugins.base_plugin.base_plugin import BasePlugin
from utils.http_client import get_http_session

logger = logging.getLogger(__name__)

API_URL = "https://external.api.yle.fi/v1/teletext/pages/{page}.json"
IMAGE_URL = "https://external.api.yle.fi/v1/teletext/images/{image_id}/1.png"
LINE_COUNT = 17
PAGE_NUMBER_RE = re.compile(r"^\s*(\d{3})\s")


def fetch_page(page, app_id, app_key):
    response = get_http_session().get(
        API_URL.format(page=page),
        params={"app_id": app_id, "app_key": app_key},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def get_lines(data, count=LINE_COUNT):
    """Return the first `count` lines of the first subpage's text content."""
    subpage = data["teletext"]["page"]["subpage"]
    if isinstance(subpage, list):
        subpage = subpage[0]
    content = subpage["content"]
    if isinstance(content, list):
        content = content[0]
    return content["line"][:count]


def get_headline_pages(lines):
    """Return the teletext page numbers that start the headline lines."""
    pages = []
    for line in lines:
        match = PAGE_NUMBER_RE.match(line.get("Text", ""))
        if match:
            pages.append(match.group(1))
    return pages


def get_page_102_lines(data):
    """Return text lines 1 through 22 from all page 102 subpages."""
    subpages = data["teletext"]["page"]["subpage"]
    if isinstance(subpages, dict):
        subpages = [subpages]

    lines = []
    for subpage in subpages:
        contents = subpage["content"]
        if isinstance(contents, dict):
            contents = [contents]
        for content in contents:
            if content["type"] == "text":
                lines.extend(
                    line for line in content["line"]
                    if 1 <= int(line["number"]) <= 22
                )
    return lines


def fetch_image(image_id, app_id, app_key):
    response = get_http_session().get(
        IMAGE_URL.format(image_id=image_id),
        params={"app_id": app_id, "app_key": app_key},
        timeout=20,
    )
    response.raise_for_status()
    return Image.open(BytesIO(response.content)).convert("RGB")


class YleTeletext(BasePlugin):
    def generate_image(self, settings, device_config):
        page = settings.get("page", "100")
        app_id = device_config.load_env_key("YLE_APP_ID")
        app_key = device_config.load_env_key("YLE_APP_KEY")
        if not app_id or not app_key:
            raise RuntimeError("YLE_APP_ID and YLE_APP_KEY are not configured.")

        lines = get_lines(fetch_page(page, app_id, app_key))
        for line in lines:
            print(line.get("Text", ""))

        additional_lines = get_page_102_lines(fetch_page("102", app_id, app_key))
        pages = list(dict.fromkeys(get_headline_pages(lines + additional_lines)))
        if not pages:
            raise RuntimeError("No headline pages found.")
        print("Headline pages:", pages)

        # Advance to the next headline on every refresh
        index = settings.get("index", 0) % len(pages)
        settings["index"] = index + 1
        return fetch_image(pages[index], app_id, app_key)

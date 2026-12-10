"""Publish a fully validated 10-image carousel to the configured Data AI News Instagram account."""
import json, os, time
from pathlib import Path
from urllib.parse import urlparse
import requests
from PIL import Image
from io import BytesIO

EXPECTED_USER_ID = "17841425177826289"
GRAPH_VERSION = os.getenv("META_GRAPH_VERSION", "v23.0")
BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"

def request(method, url, **kwargs):
    response = requests.request(method, url, timeout=60, **kwargs)
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(f"Meta Graph API error: {data['error']}")
    return data

def wait_until_ready(container_id, token):
    for _ in range(36):
        state = request("GET", f"{BASE}/{container_id}",
                        params={"fields":"status_code,status", "access_token":token})
        code = state.get("status_code")
        print("Instagram media processing:", container_id, state)
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram rejected media container {container_id}: {state}")
        time.sleep(10)
    raise TimeoutError(f"Instagram media container {container_id} did not finish in six minutes")

def main():
    token = os.environ["INSTAGRAM_ACCESS_TOKEN"]
    user = os.environ["INSTAGRAM_USER_ID"]
    if user != EXPECTED_USER_ID:
        raise RuntimeError(f"Refusing to publish: configured Instagram ID {user!r} is not @dataainews ({EXPECTED_USER_ID}).")
    day = os.environ.get("PUBLISH_DATE") or __import__("datetime").date.today().isoformat()
    folder = Path("published") / day
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    slides = sorted(folder.glob("slide-*.jpg"))
    if len(slides) != 10 or manifest.get("validation", {}).get("slide_count") != 10:
        raise RuntimeError("Carousel must contain exactly 10 validated slides.")
    caption = (folder / "caption.md").read_text(encoding="utf-8")
    if "@dataaimentor" not in caption:
        raise RuntimeError("Carousel caption is missing the @dataaimentor credit.")
    repo = os.environ["GITHUB_REPOSITORY"]
    urls = []
    for index, path in enumerate(slides, 1):
        if path.name != f"slide-{index:02d}.jpg" or path.stat().st_size >= 8*1024*1024:
            raise RuntimeError(f"Invalid slide ordering or file size: {path}")
        with Image.open(path) as image:
            if image.format != "JPEG" or image.size != (1080, 1350):
                raise RuntimeError(f"Invalid JPEG dimensions/format: {path}")
        url = f"https://raw.githubusercontent.com/{repo}/main/published/{day}/{path.name}"
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        if "image/jpeg" not in response.headers.get("content-type", "").lower():
            raise RuntimeError(f"Raw URL is not served as JPEG: {url}")
        with Image.open(BytesIO(response.content)) as image:
            if image.format != "JPEG" or image.size != (1080, 1350):
                raise RuntimeError(f"Public raw URL returned the wrong image: {url}")
        urls.append(url)
        print("Verified public slide URL:", url)

    child_ids = []
    for url in urls:
        child = request("POST", f"{BASE}/{user}/media", data={
            "image_url": url, "is_carousel_item": "true", "access_token": token
        })["id"]
        wait_until_ready(child, token)
        child_ids.append(child)

    parent = request("POST", f"{BASE}/{user}/media", data={
        "media_type":"CAROUSEL", "children":",".join(child_ids),
        "caption":caption[:2200], "access_token":token
    })["id"]
    wait_until_ready(parent, token)
    published = request("POST", f"{BASE}/{user}/media_publish", data={
        "creation_id":parent, "access_token":token
    })
    media_id = published["id"]
    details = request("GET", f"{BASE}/{media_id}",
                      params={"fields":"id,permalink,media_type,timestamp", "access_token":token})
    permalink = details.get("permalink")
    if not permalink:
        raise RuntimeError(f"Meta published media {media_id} but did not return a permalink.")
    print("PUBLISHED INSTAGRAM CAROUSEL:", json.dumps(details))
    with open(os.getenv("GITHUB_OUTPUT", "/dev/null"), "a", encoding="utf-8") as output:
        output.write(f"instagram_media_id={media_id}\n")
        output.write(f"instagram_permalink={permalink}\n")

if __name__ == "__main__":
    main()

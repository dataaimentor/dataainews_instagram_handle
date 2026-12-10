"""Publish an approved Data AI News Reel, only to the @dataainews account."""
import json, os, time, requests

EXPECTED_USER_ID = "17841425177826289"

def main():
    token = os.environ["INSTAGRAM_ACCESS_TOKEN"]
    user = os.environ["INSTAGRAM_USER_ID"]
    if user != EXPECTED_USER_ID:
        raise RuntimeError(f"Refusing to publish to Instagram ID {user!r}; @dataainews is {EXPECTED_USER_ID}.")
    video_url = os.environ["REEL_PUBLIC_URL"]
    package = json.load(open(os.environ["NEWSROOM_PACKAGE"], encoding="utf-8"))
    story = package["story"]
    sources = package.get("all_sources", [])
    caption = (story.get("title", "Data AI News") + "\n\n" + package.get("narration", "") +
        "\n\nSources:\n" + "\n".join(x.get("link", "") for x in sources[:3] if x.get("link")) +
        "\n\n#DataAI #AI #DataEngineering #TechNews #OpenSourceAI")[:2150]
    base = f"https://graph.facebook.com/{os.getenv('META_GRAPH_VERSION', 'v23.0')}"
    r = requests.post(f"{base}/{user}/media", data={
        "media_type":"REELS", "video_url":video_url, "caption":caption,
        "share_to_feed":"true", "access_token":token}, timeout=60)
    r.raise_for_status()
    container = r.json()["id"]
    for _ in range(30):
        s = requests.get(f"{base}/{container}", params={
            "fields":"status_code,status", "access_token":token}, timeout=30)
        s.raise_for_status()
        state = s.json()
        print("Instagram reel processing:", state)
        if state.get("status_code") == "FINISHED":
            break
        if state.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram rejected reel processing: {state}")
        time.sleep(20)
    else:
        raise TimeoutError("Instagram reel processing did not finish within 10 minutes")
    p = requests.post(f"{base}/{user}/media_publish", data={
        "creation_id":container, "access_token":token}, timeout=60)
    p.raise_for_status()
    media_id = p.json()["id"]
    details = requests.get(f"{base}/{media_id}", params={
        "fields":"id,permalink,media_type,timestamp", "access_token":token}, timeout=30)
    details.raise_for_status()
    permalink = details.json().get("permalink")
    if not permalink:
        raise RuntimeError(f"Instagram returned media ID {media_id} but no permalink.")
    print("PUBLISHED INSTAGRAM REEL:", media_id, permalink)
    with open(os.getenv("GITHUB_OUTPUT", "/dev/null"), "a", encoding="utf-8") as output:
        output.write(f"instagram_media_id={media_id}\n")
        output.write(f"instagram_permalink={permalink}\n")

if __name__ == "__main__":
    main()

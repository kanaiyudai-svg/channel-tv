"""channels.json のチャンネルの通常の動画を集めて public/videos.json を作る。

Shorts とライブを含まない「UULF」の再生リストを使う。
  1. 再生リストのページ: 新しい順に最大100本。題名と長さが取れる。日付はおおよそ。
  2. 公式の更新情報(RSS): 新しい15本の正確な日付。503 で失敗することがあるので数回試す。
あるチャンネルの取得に失敗したときは、前回の一覧をそのまま残す。
"""

import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "docs" / "videos.json"
UNITS = {"秒": 1, "分": 60, "時間": 3600, "日": 86400, "週間": 604800, "か月": 2629800, "年": 31557600}


def get(url, tries=4):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "ja"})
    for n in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return res.read().decode("utf-8", "replace")
        except OSError:
            if n == tries - 1:
                raise
            time.sleep(2 * (n + 1))


def walk(node, key):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            yield from walk(v, key)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v, key)


def from_page(playlist, now):
    html = get(f"https://www.youtube.com/playlist?list={playlist}")
    found = re.search(r"ytInitialData = (\{.*?\});</script>", html, re.S)
    if not found:
        return []
    videos = []
    for item in walk(json.loads(found.group(1)), "lockupViewModel"):
        if item.get("contentType") != "LOCKUP_CONTENT_TYPE_VIDEO":
            continue
        meta = item["metadata"]["lockupMetadataViewModel"]
        texts = [t for t in walk(meta.get("metadata", {}), "content") if isinstance(t, str)]
        ago = next((m for t in texts if (m := re.search(r"(\d+)\s*(秒|分|時間|日|週間|か月|年)前", t))), None)
        badges = [b.get("text", "") for b in walk(item.get("contentImage", {}), "thumbnailBadgeViewModel")]
        videos.append({
            "id": item["contentId"],
            "title": meta["title"]["content"],
            "length": next((b for b in badges if re.fullmatch(r"[\d:]+", b)), ""),
            "time": int(now - int(ago.group(1)) * UNITS[ago.group(2)]) if ago else 0,
            "exact": False,
        })
    return videos


def from_feed(playlist):
    xml = get(f"https://www.youtube.com/feeds/videos.xml?playlist_id={playlist}")
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    return [{
        "id": e.findtext("yt:videoId", namespaces=ns),
        "title": e.findtext("a:title", namespaces=ns),
        "length": "",
        "time": int(datetime.fromisoformat(e.findtext("a:published", namespaces=ns)).timestamp()),
        "exact": True,
    } for e in ET.fromstring(xml).findall("a:entry", ns)]


def attempt(label, func, *args):
    try:
        return func(*args)
    except Exception as error:  # 片方の取得元が壊れても、もう片方で続ける
        print(f"  {label} 失敗: {type(error).__name__}: {error}")
        return []


def main():
    now = time.time()
    channels = json.loads((HERE / "channels.json").read_text(encoding="utf-8"))
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"videos": []}
    result, failed = [], []
    for channel in channels:
        cid, name = channel["id"], channel["name"]
        before = {v["id"]: v for v in old["videos"] if v["channel"] == cid}
        playlist = "UULF" + cid[2:]
        page = attempt("ページ", from_page, playlist, now)
        feed = attempt("更新情報", from_feed, playlist)
        if page:
            videos = {v["id"]: v for v in page}
        else:
            videos = {k: dict(v) for k, v in before.items()}
        for v in feed:
            videos[v["id"]] = {**v, "length": videos.get(v["id"], {}).get("length", "")}
        for vid, v in videos.items():
            prev = before.get(vid)
            if prev and not v["exact"]:  # 一度決めた日付は動かさない
                v["time"], v["exact"] = prev["time"], prev["exact"]
        if not page and not feed:
            failed.append(name)
        print(f"{name}: {len(videos)}本 (ページ {len(page)} / 更新情報 {len(feed)})")
        result += [{**v, "channel": cid} for v in videos.values()]

    # add_video.py で1本ずつ足した動画は「追加した動画」にまとめる
    picks_file = HERE / "picks.json"
    picks = json.loads(picks_file.read_text(encoding="utf-8")) if picks_file.exists() else []
    if picks:
        channels = channels + [{"id": "pick", "name": "追加した動画"}]
        result += [{**v, "channel": "pick"} for v in picks]

    result.sort(key=lambda v: v["time"], reverse=True)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "channels": channels,
        "videos": result,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"合計 {len(result)}本")
    if failed:
        print("取得できなかったチャンネル: " + "、".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

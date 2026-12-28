"""1本だけ棚に足す。使い方: python add_video.py <YouTubeの動画のアドレス>  その後 publish.ps1"""

import json
import re
import sys
import time

from update import HERE, get

PICKS = HERE / "picks.json"


def main(url):
    found = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([\w-]{11})", url)
    if not found:
        print("動画のアドレスを読み取れませんでした")
        return 1
    vid = found.group(1)
    picks = json.loads(PICKS.read_text(encoding="utf-8")) if PICKS.exists() else []
    if any(v["id"] == vid for v in picks):
        print("すでに追加されています")
        return 0
    html = get(f"https://www.youtube.com/watch?v={vid}")
    detail = re.search(r"ytInitialPlayerResponse\s*=\s*", html)
    info = json.JSONDecoder().raw_decode(html, detail.end())[0]["videoDetails"]
    minutes, seconds = divmod(int(info["lengthSeconds"]), 60)
    hours, minutes = divmod(minutes, 60)
    length = f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"
    picks.append({"id": vid, "title": info["title"], "length": length, "time": int(time.time()), "exact": True})
    PICKS.write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"追加: {info['title']} ({length})")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1]))

#!/usr/bin/env python3
"""Aktualisiert videos.json mit allen oeffentlichen Videos des Kanals
"Die rote Flamme" (Langvideos und Shorts getrennt).

Aufruf:
    python3 update_videos.py [ZIELDATEI]

Ohne Argument wird videos.json neben diesem Skript geschrieben.
Benoetigt yt-dlp (im PATH oder in ~/workspace/.venv/bin/yt-dlp).
Es werden nur oeffentliche Videos gelesen, nichts wird veraendert.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone

CHANNEL_ID = "UCg0hA3QqdfJz0Qh3Vg37wJg"
TABS = [
    ("video", "https://www.youtube.com/channel/%s/videos" % CHANNEL_ID),
    ("short", "https://www.youtube.com/channel/%s/shorts" % CHANNEL_ID),
]
# Titelformel: "[Folgenname] | [Spiel] #[Nummer]"
TITLE_RE = re.compile(r"\|\s*(.+?)\s*#(\d+)\s*$")
TITLE_RE_NO_NUM = re.compile(r"\|\s*(.+?)\s*$")


def find_ytdlp():
    for cand in (
        os.path.expanduser("~/workspace/.venv/bin/yt-dlp"),
        shutil.which("yt-dlp"),
    ):
        if cand and os.path.exists(cand):
            return cand
    raise SystemExit("yt-dlp nicht gefunden. Bitte installieren: pip install yt-dlp")


def _run_json(ytdlp, args, url):
    proc = subprocess.run(
        [ytdlp, "--skip-download", "--no-warnings", "--ignore-errors"] + args + ["-J", url],
        capture_output=True, text=True, timeout=1800,
    )
    if not proc.stdout.strip():
        raise SystemExit("Keine Daten von %s erhalten:\n%s" % (url, proc.stderr[-2000:]))
    return json.loads(proc.stdout)


def fetch_tab(ytdlp, url):
    """Holt die vollstaendigen Metadaten aller Videos eines Kanal-Tabs.

    Videos, deren Detaildaten nicht abrufbar sind (z. B. altersbeschraenkt),
    werden aus der Uebersicht uebernommen (Titel/Dauer/Views, ohne Datum),
    damit sie nicht aus der Datenbank verschwinden.
    """
    full = _run_json(ytdlp, [], url)
    entries = [e for e in full.get("entries", []) if e and e.get("id")]
    known = {e["id"] for e in entries}
    flat = _run_json(ytdlp, ["--flat-playlist"], url)
    for e in flat.get("entries", []):
        if e and e.get("id") and e["id"] not in known:
            entries.append({
                "id": e["id"],
                "title": e.get("title"),
                "upload_date": None,
                "duration": e.get("duration"),
                "view_count": e.get("view_count"),
            })
    return entries


SERIES_ALIASES = {
    "Witcher 3": "The Witcher 3",
    "7DTD": "7 Days to Die",
    "FF7": "Final Fantasy 7 Remake",
    "FF7 Remake": "Final Fantasy 7 Remake",
}


def parse_series(title):
    m = TITLE_RE.search(title or "")
    if m:
        return m.group(1).strip(), int(m.group(2))
    m = TITLE_RE_NO_NUM.search(title or "")
    if m:
        # z. B. Shorts-Titel "... | Witcher 3 #shorts" oder
        # "... | Spiel Best-of Teil 1"
        series = m.group(1).strip()
        series = re.sub(r"\s+#\S+.*$", "", series)          # Hashtags weg
        series = re.sub(r"\s+Best-of( Teil \d+)?\s*$", "", series)
        series = SERIES_ALIASES.get(series, series)
        return series, None
    return "Sonstiges", None


def to_iso(upload_date):
    if upload_date and len(upload_date) == 8:
        return "%s-%s-%s" % (upload_date[0:4], upload_date[4:6], upload_date[6:8])
    return None


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "videos.json")
    ytdlp = find_ytdlp()
    videos = []
    seen = set()
    for vtype, url in TABS:
        for e in fetch_tab(ytdlp, url):
            vid = e["id"]
            if vid in seen:
                continue
            seen.add(vid)
            title = e.get("title") or ""
            series, episode = parse_series(title)
            videos.append({
                "id": vid,
                "title": title,
                "date": to_iso(e.get("upload_date")),
                "duration_sec": e.get("duration"),
                "views": e.get("view_count"),
                "type": vtype,
                "series": series,
                "episode": episode,
                "url": ("https://www.youtube.com/shorts/" + vid) if vtype == "short"
                       else ("https://www.youtube.com/watch?v=" + vid),
                "thumbnail": "https://i.ytimg.com/vi/%s/hqdefault.jpg" % vid,
            })
    videos.sort(key=lambda v: (v["date"] or "", v["title"]), reverse=True)
    payload = {
        "channel": "Die rote Flamme",
        "channel_id": CHANNEL_ID,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count_total": len(videos),
        "count_videos": sum(1 for v in videos if v["type"] == "video"),
        "count_shorts": sum(1 for v in videos if v["type"] == "short"),
        "videos": videos,
    }
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    os.replace(tmp, out_path)
    print("videos.json geschrieben: %d gesamt (%d Langvideos, %d Shorts) -> %s"
          % (payload["count_total"], payload["count_videos"],
             payload["count_shorts"], out_path))


if __name__ == "__main__":
    main()

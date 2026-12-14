# Video-Datenbank

Öffentliche Videoliste des YouTube-Kanals „Die rote Flamme“
(Langvideos und Shorts) als `videos.json`, für die
Video-Datenbank-App auf dem Tablet.

Aktualisieren:

    python3 update_videos.py

Das Skript liest nur die öffentlichen Videos des Kanals und
schreibt `videos.json` neu. Voraussetzung: `yt-dlp` ist installiert.

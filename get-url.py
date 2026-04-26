from http.server import BaseHTTPRequestHandler
import json, re

class handler(BaseHTTPRequestHandler):

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        url = (body.get("url") or "").strip()

        if not re.match(r"https?://(www\.)?(youtube\.com|youtu\.be)/", url):
            self._json({"error": "Not a valid YouTube URL"}, 400)
            return

        try:
            from yt_dlp import YoutubeDL

            ydl_opts = {
                "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "quiet": True,
                "no_warnings": True,
                "noplaylist": True,
            }

            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            # Collect all formats and find best video + audio URLs
            formats = info.get("formats", [])

            # Best video stream (mp4, highest resolution)
            video_fmt = None
            for f in sorted(formats, key=lambda x: (x.get("height") or 0), reverse=True):
                if f.get("vcodec") != "none" and f.get("ext") == "mp4":
                    video_fmt = f
                    break
            # Fallback: any video
            if not video_fmt:
                for f in sorted(formats, key=lambda x: (x.get("height") or 0), reverse=True):
                    if f.get("vcodec") != "none":
                        video_fmt = f
                        break

            # Best audio stream
            audio_fmt = None
            for f in sorted(formats, key=lambda x: (x.get("abr") or 0), reverse=True):
                if f.get("acodec") != "none" and f.get("vcodec") == "none":
                    audio_fmt = f
                    break

            # Fallback: combined stream
            combined_url = None
            if not video_fmt:
                for f in formats:
                    if f.get("vcodec") != "none" and f.get("acodec") != "none":
                        combined_url = f.get("url")
                        break

            self._json({
                "title":      info.get("title", "video"),
                "duration":   info.get("duration"),
                "width":      video_fmt.get("width")  if video_fmt else None,
                "height":     video_fmt.get("height") if video_fmt else None,
                "video_url":  video_fmt.get("url")    if video_fmt else combined_url,
                "audio_url":  audio_fmt.get("url")    if audio_fmt else None,
                "combined":   combined_url is not None,
            })

        except Exception as e:
            self._json({"error": str(e)[:300]}, 500)

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin",  "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_): pass  # silence access log

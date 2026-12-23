#!/usr/bin/env python3
"""Shortsave backend. Configure PORT and FRONTEND_ORIGIN before public use."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

FRONTEND_ORIGIN = os.environ.get('FRONTEND_ORIGIN', '').rstrip('/')
MAX_SIZE = 200 * 1024 * 1024
VIDEO_ID = re.compile(r'^[A-Za-z0-9_-]{11}$')
SLOTS = threading.BoundedSemaphore(3)


def canonical_url(raw):
    if not isinstance(raw, str) or len(raw) > 2048:
        raise ValueError('Please enter a valid YouTube link.')
    try:
        u = urlsplit(raw.strip())
        host = (u.hostname or '').lower()
        if u.scheme not in ('http', 'https') or u.username or u.password or u.port not in (None, 80, 443):
            raise ValueError()
        parts = [p for p in u.path.split('/') if p]
        if host in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
            if len(parts) == 2 and parts[0] in ('shorts', 'embed', 'live'):
                vid = parts[1]
            elif u.path == '/watch':
                vid = parse_qs(u.query).get('v', [''])[0]
            else:
                raise ValueError()
        elif host in ('youtu.be', 'www.youtu.be') and len(parts) == 1:
            vid = parts[0]
        else:
            raise ValueError()
        if not VIDEO_ID.fullmatch(vid):
            raise ValueError()
        return 'https://www.youtube.com/watch?v=' + vid
    except ValueError:
        raise ValueError('Please enter a valid YouTube Shorts or video link.') from None


class Handler(BaseHTTPRequestHandler):
    def end_headers(self):
        origin = self.headers.get('Origin')
        if FRONTEND_ORIGIN and origin == FRONTEND_ORIGIN:
            self.send_header('Access-Control-Allow-Origin', FRONTEND_ORIGIN)
            self.send_header('Access-Control-Expose-Headers', 'Content-Disposition')
            self.send_header('Vary', 'Origin')
        super().end_headers()

    def origin_allowed(self):
        # Non-browser clients can omit Origin. CORS is not authentication.
        origin = self.headers.get('Origin')
        return not origin or (bool(FRONTEND_ORIGIN) and origin == FRONTEND_ORIGIN)

    def do_OPTIONS(self):
        if self.path != '/download' or not self.origin_allowed():
            return self.respond(403, 'Origin is not allowed.')
        self.send_response(204)
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def respond(self, code, body, content_type='text/plain; charset=utf-8'):
        data = body.encode('utf-8') if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/health':
            return self.respond(200, 'Shortsave backend is running.')
        return self.respond(404, 'Not found')

    def do_POST(self):
        if not self.origin_allowed():
            return self.respond(403, 'Origin is not allowed.')
        if self.path != '/download':
            return self.respond(404, 'Not found')
        # A browser from another website cannot make a simple cross-origin request.
        if self.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'application/json':
            return self.respond(415, 'Please use the download form.')
        try:
            import json
            length = int(self.headers.get('Content-Length', '0'))
            if length <= 0 or length > 4096:
                raise ValueError('Invalid request.')
            data = json.loads(self.rfile.read(length))
            url = canonical_url(data.get('url'))
        except (ValueError, TypeError, AttributeError):
            return self.respond(400, 'Please enter a valid YouTube Shorts or video link.')
        if not SLOTS.acquire(blocking=False):
            return self.respond(503, 'Too many downloads are running. Please try again shortly.')
        try:
            with tempfile.TemporaryDirectory(prefix='shortsave-') as temp:
                cmd = [sys.executable, '-m', 'yt_dlp', '--no-playlist', '--no-progress', '--no-warnings', '--max-filesize', '200M', '--socket-timeout', '20', '--retries', '2', '-f', 'bestvideo[protocol^=m3u8][vcodec^=avc1][height<=720]+bestaudio[protocol^=m3u8]/bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/best[height<=720]/best', '--merge-output-format', 'mp4', '--restrict-filenames', '-o', str(Path(temp) / '%(title).100B-%(id)s.%(ext)s'), '--print', 'after_move:filepath', '--', url]
                try:
                    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
                except subprocess.TimeoutExpired:
                    return self.respond(504, 'The download took too long. Please try again.')
                if result.returncode:
                    error = result.stderr.lower()
                    if 'requested format is not available' in error:
                        reason = 'format unavailable'
                    elif 'sign in to confirm' in error:
                        reason = 'YouTube sign-in or bot check'
                    elif 'http error 403' in error:
                        reason = 'YouTube HTTP 403'
                    elif 'ffmpeg' in error:
                        reason = 'ffmpeg error'
                    elif 'video unavailable' in error:
                        reason = 'video unavailable'
                    else:
                        reason = 'downloader error'
                    print(f'Download failed: {reason}', flush=True)
                    if 'No module named yt_dlp' in result.stderr:
                        return self.respond(500, 'yt-dlp is not installed. Run: pip install -r requirements.txt')
                    return self.respond(422, 'Could not download this video. It may be private, unavailable, too large, or blocked by YouTube. Please try another link or update yt-dlp.')
                paths = [Path(line.strip()) for line in result.stdout.splitlines() if line.strip()]
                file = paths[-1] if paths else None
                if not file or not file.is_file() or file.resolve().parent != Path(temp).resolve() or file.stat().st_size > MAX_SIZE:
                    return self.respond(422, 'The video could not be prepared or exceeds the 200 MB limit.')
                filename = re.sub(r'[^a-zA-Z0-9_.-]', '_', file.name)
                mime = 'video/mp4' if file.suffix.lower() == '.mp4' else 'application/octet-stream'
                self.send_response(200)
                self.send_header('Content-Type', mime)
                self.send_header('Content-Length', str(file.stat().st_size))
                self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                with file.open('rb') as source:
                    shutil.copyfileobj(source, self.wfile)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            SLOTS.release()


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '8000'))
    server = ThreadingHTTPServer(('0.0.0.0', port), Handler)
    print(f'Shortsave backend listening on port {port}', flush=True)
    if not FRONTEND_ORIGIN:
        print('WARNING: Set FRONTEND_ORIGIN to your exact Vercel HTTPS origin.', flush=True)
    print('Press Ctrl+C to stop.', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

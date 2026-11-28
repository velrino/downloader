import asyncio
import os
from pathlib import Path
import re
import shutil
import signal
import sys
import tempfile
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(
    title="Downloader API",
    description="Download a video as MP4 or extract its audio as M4A. Currently supports YouTube.",
    version="0.1.0",
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])
slot = asyncio.Lock()
MAX_BYTES = 128 * 1024 * 1024
TIMEOUT = 600
WEB_ORIGINS = {
    f"http://{host}:{port}"
    for host in ("localhost", "127.0.0.1")
    for port in (5173, 4173, 8371)
}


class Download(BaseModel):
    url: str = Field(max_length=2048)
    format: Literal["mp4", "m4a"]


def video_id(raw: str) -> str:
    try:
        url = urlsplit(raw.strip())
        if url.scheme != "https" or url.username or url.password or url.port is not None:
            raise ValueError
        if url.hostname == "youtu.be":
            candidate = url.path.removeprefix("/")
        elif url.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
            parts = url.path.strip("/").split("/")
            if url.path == "/watch":
                candidate = parse_qs(url.query).get("v", [""])[0]
            elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
                candidate = parts[1]
            else:
                raise ValueError
        else:
            raise ValueError
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate):
            return candidate
    except ValueError:
        pass
    raise HTTPException(422, "invalid_url")


class TemporaryDownload(FileResponse):
    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            shutil.rmtree(Path(self.path).parent, ignore_errors=True)
            slot.release()


def workspace_size(directory: Path) -> int:
    total = 0
    for item in directory.iterdir():
        try:
            total += item.stat().st_size
        except FileNotFoundError:
            # FFmpeg and yt-dlp can rename a completed stream between reads.
            continue
    return total


async def prepare(directory: Path, identifier: str, fmt: str, request: Request) -> str:
    options = (
        ["-f", "bv[ext=mp4][height<=1080]+ba[ext=m4a]/b[ext=mp4][height<=1080]",
         "--merge-output-format", "mp4"]
        if fmt == "mp4" else ["-f", "ba/b", "-x", "--audio-format", "m4a"]
    )
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist",
        "--js-runtimes", "node", "--no-progress", "--quiet", "--no-simulate",
        "--match-filter", "!is_live & !is_upcoming",
        "--max-filesize", str(MAX_BYTES), "--socket-timeout", "20", "--retries", "2",
        "-o", str(directory / "media.%(ext)s"), "--print", "after_move:title",
        *options, "--", f"https://www.youtube.com/watch?v={identifier}",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True,
    )
    result = asyncio.create_task(process.communicate())
    try:
        async with asyncio.timeout(TIMEOUT):
            while not result.done():
                await asyncio.wait({result}, timeout=0.5)
                if await request.is_disconnected():
                    raise HTTPException(499, "cancelled")
                if workspace_size(directory) > MAX_BYTES * 3:
                    raise HTTPException(413, "too_large")
            output, _ = result.result()
    except TimeoutError:
        raise HTTPException(504, "timeout")
    finally:
        if process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        await result
    if process.returncode or not output.strip():
        raise HTTPException(422, "unavailable")
    title = output.decode(errors="replace").strip()
    safe_title = re.sub(r'[^\w .()\-]', '_', title).strip(' .')[:96] or identifier
    return f"{safe_title}.{fmt}"


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/download")
async def download(data: Download, request: Request):
    origin = request.headers.get("origin")
    if origin and origin not in WEB_ORIGINS:
        raise HTTPException(403, "invalid_origin")
    identifier = video_id(data.url)
    if not all(shutil.which(tool) for tool in ("ffmpeg", "ffprobe", "node")):
        raise HTTPException(503, "missing_tools")
    if slot.locked():
        raise HTTPException(429, "busy")
    directory = Path(tempfile.mkdtemp(prefix="downloader-"))
    await slot.acquire()
    try:
        filename = await prepare(directory, identifier, data.format, request)
        file = directory / f"media.{data.format}"
        if not file.is_file() or file.stat().st_size == 0:
            raise HTTPException(422, "unavailable")
        if file.stat().st_size > MAX_BYTES:
            raise HTTPException(413, "too_large")
        media_type = "video/mp4" if data.format == "mp4" else "audio/mp4"
        return TemporaryDownload(file, filename=filename, media_type=media_type,
                                 headers={"Cache-Control": "no-store"})
    except BaseException:
        shutil.rmtree(directory, ignore_errors=True)
        slot.release()
        raise

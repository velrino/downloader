# Downloader

Downloader is a local web app for saving video as MP4 or extracting audio as M4A. Paste a single video link, select a format, and choose **Download file**. Your browser saves the attachment using the video title. You can cancel the request while the API prepares it.

## Supported platforms

YouTube is the only platform currently supported. You can use HTTPS watch, Shorts, embed, recorded live-video, and youtu.be links. For watch links that include a playlist, Downloader saves the selected video.

## Requirements

Use macOS or Linux. The API uses POSIX process groups to stop both the extractor and its FFmpeg children when a request is cancelled or times out.

| Tool                   | Purpose                                                         |
| ---------------------- | --------------------------------------------------------------- |
| Node.js 22.12 or later | Runs the web toolchain and the JavaScript runtime for yt-dlp    |
| pnpm 10.29.3           | Installs the frontend and Turborepo from the workspace lockfile |
| uv                     | Installs Python and the locked API dependencies                 |
| FFmpeg and FFprobe     | Combine video and audio streams and produce audio-only files    |

On macOS with Homebrew:

```sh
brew install node uv ffmpeg
npm install --global pnpm@10.29.3
```

On Linux, install the same tools using your distribution or their official installers. Verify that the API shell can find them:

```sh
node --version
pnpm --version
uv --version
ffmpeg -version
ffprobe -version
```

## Run locally

From the project root:

```sh
pnpm install --frozen-lockfile
uv python install 3.12
(cd backend/api && uv sync --locked --python 3.12)
pnpm dev
```

Open **http://127.0.0.1:5173**. Turbo starts Vite and the API together. The API listens on **http://127.0.0.1:8371**. Vite proxies requests under `/api` to it. Both servers bind to loopback. Press **Ctrl+C** in the terminal to stop them.

The API uses the yt-dlp executable module and JavaScript challenge helpers installed in its own Python environment. You do not need a separate global yt-dlp installation, an API key, a database, or a platform account.

## Download a file

1. Paste a video link from a supported platform.
2. Choose **Video** for MP4 with sound and select a maximum resolution from 360p to 4K (2160p). The default is 1080p. Downloader uses an available resolution at or below the selected limit. Choose **Audio only** for M4A.
3. Select **Download file**. Keep the tab open while the API prepares the attachment. Use **Save again** to reopen the browser download without fetching the media a second time.

Active livestreams, upcoming broadcasts, playlist-only links, and videos requiring sign-in are outside the supported flow. Available formats depend on the source video. The local API accepts one download at a time and stops preparation after ten minutes. File size depends on available disk space and browser resources. The browser buffers the completed download before saving it. Temporary media is removed after delivery, cancellation, or failure.

## Workspace

| Path                                  | Responsibility                                                                                          |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `frontend/web`                        | React, TypeScript, Vite, Tailwind CSS and react-i18next                                                 |
| `frontend/web/src/components/ui`      | shadcn/ui components. The download form uses the registry Card and the Button and Input from Velrino UI |
| `frontend/web/src/locales/en-US.json` | English UI copy, including validation and download states                                               |
| `backend/api`                         | FastAPI, yt-dlp, FFmpeg orchestration and temporary-file lifecycle                                      |
| `turbo.json`                          | Development, check and build tasks across the pnpm workspace                                            |

[Velrino UI](https://github.com/velrino/velrino-ui) is pinned to the compiled v0.0.8 release. The shadcn CLI configuration lives in `frontend/web/components.json`. English is the default and fallback locale. To add another locale, add its JSON dictionary next to `en-US.json` and register it in `src/main.tsx` under the corresponding language code.

## Check and build

```sh
pnpm check
pnpm build
```

The checks run TypeScript and the API unit tests. The production web build is written to `frontend/web/dist`. To preview it locally, stop the dev servers, run the API in one terminal and the preview in another:

```sh
pnpm --filter @downloader/api start
```

```sh
pnpm --filter @downloader/web preview
```

Open **http://127.0.0.1:4173**. The preview uses the same API proxy. The API is a single-worker, local service. The concurrency limit is per process.

## API

`GET /api/health` returns the API process status. Interactive API documentation is available at **http://127.0.0.1:8371/docs**.

`POST /api/download` accepts a JSON object with an HTTPS video URL from a supported platform and a format of `mp4` or `m4a`. For MP4, the optional `resolution` field caps video height and accepts `360`, `480`, `720`, `1080`, `1440`, or `2160`. It defaults to `1080` and is ignored for M4A. A successful response contains the media attachment. To exercise it from a terminal:

```sh
curl --fail --show-error http://127.0.0.1:8371/api/download \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://www.youtube.com/watch?v=jNQXAC9IVRw","format":"mp4","resolution":720}' \
  --output example.mp4
ffprobe -v error -show_entries stream=codec_type -of csv=p=0 example.mp4
```

## Troubleshooting

- **The web page cannot reach the API.** Run `curl http://127.0.0.1:8371/api/health` and check both tasks in the terminal running `pnpm dev`.
- **Another download is running.** Wait for the active transfer to finish or cancel it in its original tab.
- **A tool is missing.** Confirm that `ffmpeg`, `ffprobe`, and `node` are on the API process's PATH, then restart the API.
- **A video is unavailable.** Try a short public video first. Restrictions, unavailable formats, upstream size limits, and changes to the source platform can prevent a particular download. If yt-dlp needs updating, run `uv lock --upgrade-package yt-dlp --upgrade-package yt-dlp-ejs` and `uv sync --locked` inside `backend/api`, then verify a real download before sharing the updated lockfile.

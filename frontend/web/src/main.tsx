import { StrictMode, useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import i18next from "i18next";
import { initReactI18next, useTranslation } from "react-i18next";
import {
  ArrowDownToLine,
  Check,
  Clapperboard,
  Headphones,
  Link2,
  LoaderCircle,
  Play,
} from "lucide-react";
import { Button } from "@velrino/ui/button";
import { Input } from "@velrino/ui/input";
import { UIProvider } from "@velrino/ui/provider";
import { Select } from "@velrino/ui/select";
import { Card } from "./components/ui/card";
import english from "./locales/en-US.json";
import "@velrino/ui/styles.css";
import "./styles.css";

void i18next.use(initReactI18next).init({
  lng: "en-US",
  fallbackLng: "en-US",
  resources: { "en-US": { translation: english } },
  interpolation: { escapeValue: false },
});

type Format = "mp4" | "m4a";
type SavedFile = { url: string; name: string };
const resolutions = ["360", "480", "720", "1080", "1440", "2160"];

function save(file: SavedFile) {
  const link = document.createElement("a");
  link.href = file.url;
  link.download = file.name;
  document.body.append(link);
  link.click();
  link.remove();
}

function App() {
  const { t } = useTranslation();
  const [url, setUrl] = useState("");
  const [format, setFormat] = useState<Format>("mp4");
  const [resolution, setResolution] = useState("1080");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [file, setFile] = useState<SavedFile | null>(null);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(
    () => () => {
      if (file) URL.revokeObjectURL(file.url);
    },
    [file],
  );

  async function download(event: FormEvent) {
    event.preventDefault();
    if (controller.current) return;
    const abort = new AbortController();
    controller.current = abort;
    setError("");
    setFile(null);
    setBusy(true);
    try {
      const input = { url: url.trim(), format };
      const response = await fetch("/api/download", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(
          format === "mp4" ? { ...input, resolution: Number(resolution) } : input,
        ),
        signal: abort.signal,
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        setError(
          Object.hasOwn(english.errors, body.detail) ? body.detail : "generic",
        );
        return;
      }
      const header = response.headers.get("content-disposition") || "";
      const encoded = /filename\*=utf-8''([^;]+)/i.exec(header);
      const plain = /filename="([^"]+)"/i.exec(header);
      const name = encoded
        ? decodeURIComponent(encoded[1])
        : plain?.[1] || `download.${format}`;
      const result = { url: URL.createObjectURL(await response.blob()), name };
      setFile(result);
      save(result);
    } catch {
      if (!abort.signal.aborted) setError("generic");
    } finally {
      controller.current = null;
      setBusy(false);
    }
  }

  function clearResult() {
    setError("");
    setFile(null);
  }

  return (
    <div className="shell">
      <header className="top">
        <span className="brand-mark">
          <ArrowDownToLine size={20} />
        </span>
        {t("appName")}
      </header>
      <main>
        <div className="film" aria-hidden="true">
          <span />
          <span className="frame">
            <Play size={24} fill="currentColor" />
          </span>
          <span />
        </div>
        <h1>{t("heading")}</h1>
        <p className="intro">{t("description")}</p>
        <Card className="download-card">
          <form onSubmit={download}>
            <label htmlFor="video-url">{t("url")}</label>
            <div className="url-field">
              <Link2 size={18} />
              <Input
                id="video-url"
                type="url"
                required
                maxLength={2048}
                autoComplete="off"
                spellCheck={false}
                placeholder={t("placeholder")}
                value={url}
                disabled={busy}
                onChange={(e) => {
                  setUrl(e.target.value);
                  clearResult();
                }}
              />
            </div>
            <fieldset disabled={busy}>
              <legend>{t("format")}</legend>
              <div className="formats">
                {(["mp4", "m4a"] as const).map((value) => {
                  const video = value === "mp4";
                  const Icon = video ? Clapperboard : Headphones;
                  return (
                    <label className="option" key={value}>
                      <input
                        type="radio"
                        name="format"
                        value={value}
                        checked={format === value}
                        onChange={() => {
                          setFormat(value);
                          clearResult();
                        }}
                      />
                      <Icon size={20} />
                      <span>
                        <strong>{t(video ? "video" : "audio")}</strong>
                        <small>
                          {t(video ? "videoDetail" : "audioDetail")}
                        </small>
                      </span>
                      <i aria-hidden="true" />
                    </label>
                  );
                })}
              </div>
            </fieldset>
            {format === "mp4" && (
              <>
                <label htmlFor="video-resolution">{t("resolution")}</label>
                <Select
                  id="video-resolution"
                  className="resolution-select"
                  value={resolution}
                  disabled={busy}
                  onValueChange={(value) => {
                    setResolution(value);
                    clearResult();
                  }}
                  options={resolutions.map((value) => ({
                    value,
                    label: value === "2160" ? t("resolution4k") : `${value}p`,
                  }))}
                />
              </>
            )}
            <Button className="submit" type="submit" disabled={busy}>
              {busy ? (
                <LoaderCircle className="spin" size={18} />
              ) : (
                <ArrowDownToLine size={18} />
              )}{" "}
              {t(busy ? "working" : "download")}
            </Button>
            {busy && (
              <Button
                className="secondary"
                onClick={() => controller.current?.abort()}
              >
                {t("cancel")}
              </Button>
            )}
            {error && (
              <p className="error" role="alert">
                {t(`errors.${error}`)}
              </p>
            )}
            <div role="status">
              {file && (
                <p className="success">
                  <Check size={16} />
                  {t("ready")}{" "}
                  <a href={file.url} download={file.name}>
                    {t("saveAgain")}
                  </a>
                </p>
              )}
            </div>
          </form>
        </Card>
        <p className="platform-support">{t("platformSupport")}</p>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <UIProvider>
      <App />
    </UIProvider>
  </StrictMode>,
);

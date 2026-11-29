import { invoke, isTauri } from "@tauri-apps/api/core";

export interface ScreenshotResult {
  dataUrl: string;
  file: File;
}

const PLATFORM_HINT =
  /Mac/i.test(navigator.userAgent)
    ? "macOS 如果看不到画面：到「系统设置 → 隐私与安全性 → 屏幕录制」里允许本应用，然后重新打开。"
    : /Win/i.test(navigator.userAgent)
      ? "如果截到的是黑屏，请确认没有把应用窗口拖到其他显示器上。"
      : "请确认当前环境允许抓取屏幕。";

/**
 * 截取整块屏幕，返回 PNG data URL。
 *
 * 桌面版走 Rust 的原生抓屏（不弹浏览器授权页），抓完由前端显示冻结画面，
 * 让用户像 Windows 截图工具一样拖框选取题目区域。
 * 网页版只能用浏览器的屏幕共享接口，抓到的画面同样进入框选流程。
 */
export async function captureScreen(): Promise<string> {
  if (isTauri()) {
    return await invoke<string>("capture_screen");
  }

  const media = navigator.mediaDevices;
  if (!media || typeof media.getDisplayMedia !== "function") {
    throw new DOMException("getDisplayMedia is unavailable", "NotSupportedError");
  }

  const stream = await media.getDisplayMedia({
    video: { frameRate: 5 },
    audio: false,
    ...({ preferCurrentTab: false, selfBrowserSurface: "exclude" } as object),
  });

  try {
    const track = stream.getVideoTracks()[0];
    const video = document.createElement("video");
    video.muted = true;
    video.playsInline = true;
    video.srcObject = stream;

    await video.play();
    if (video.readyState < 2) {
      await new Promise<void>((resolve) => {
        const done = () => resolve();
        video.addEventListener("loadeddata", done, { once: true });
        window.setTimeout(done, 800);
      });
    }

    const settings = track?.getSettings?.() ?? {};
    const width = video.videoWidth || settings.width || 1280;
    const height = video.videoHeight || settings.height || 720;

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new DOMException("canvas unavailable", "NotSupportedError");
    ctx.drawImage(video, 0, 0, width, height);

    return canvas.toDataURL("image/png");
  } finally {
    stream.getTracks().forEach((t) => t.stop());
  }
}

/** 截图失败的提示，按平台给出可操作的建议 */
export function screenshotErrorText(err: unknown) {
  const name =
    err && typeof err === "object" && "name" in err
      ? String((err as { name?: unknown }).name)
      : "";
  const text = err instanceof Error ? err.message : String(err ?? "");

  if (name === "NotAllowedError") {
    return `截图被取消或没有权限。${PLATFORM_HINT}`;
  }
  if (name === "NotSupportedError") {
    return `当前环境不支持截图。${PLATFORM_HINT}`;
  }
  if (/screen|capture|permission|权限|录制/i.test(text)) {
    return `${text}。${PLATFORM_HINT}`;
  }
  return `截图失败了，再试一次吧。${PLATFORM_HINT}`;
}

export interface ScreenshotResult {
  dataUrl: string;
  file: File;
}

const PLATFORM_HINT =
  /Mac/i.test(navigator.userAgent)
    ? "macOS 如果看不到画面：到「系统设置 → 隐私与安全性 → 屏幕录制」里允许本应用，然后重新打开。"
    : /Win/i.test(navigator.userAgent)
      ? "Windows 在弹出的选择框里选「整个屏幕」或某个窗口即可。"
      : "在弹出的窗口里选择要截取的屏幕。";

/**
 * 网页版截图：走浏览器屏幕共享接口，macOS / Windows 都能用。
 * 打包成 Tauri 后如果 WebView 不支持，可在这里替换成 Rust 侧截图命令，
 * 上层流程（预览 → 识别入库）不需要改。
 */
export async function captureScreen(): Promise<ScreenshotResult> {
  const media = navigator.mediaDevices;
  if (!media || typeof media.getDisplayMedia !== "function") {
    throw new DOMException("getDisplayMedia is unavailable", "NotSupportedError");
  }

  const stream = await media.getDisplayMedia({
    video: { frameRate: 5 },
    audio: false,
    // 支持的浏览器会因此少一步选择，不支持时会被忽略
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

    const blob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (b) => (b ? resolve(b) : reject(new Error("toBlob failed"))),
        "image/png",
      );
    });

    return {
      dataUrl: canvas.toDataURL("image/png"),
      file: new File([blob], `screenshot-${Date.now()}.png`, {
        type: "image/png",
      }),
    };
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
  if (name === "NotAllowedError") {
    return `截图被取消或没有权限。${PLATFORM_HINT}`;
  }
  if (name === "NotSupportedError") {
    return "当前环境不支持网页截图。打包成桌面版后会改用系统截图接口（Windows / macOS 各自适配）。";
  }
  return `截图失败了，再试一次吧。${PLATFORM_HINT}`;
}


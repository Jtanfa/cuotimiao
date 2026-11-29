import { isTauri } from "@tauri-apps/api/core";
import { cursorPosition, getCurrentWindow } from "@tauri-apps/api/window";

/** 这些区域需要接收鼠标事件，其余透明区域点击穿透到桌面 */
const INTERACTIVE_SELECTOR =
  ".pet-widget, .float-panel, .chat, .picker, .review, .shot-layer";

/**
 * 全屏透明窗口的点击穿透：
 * 窗口铺满工作区后，透明区域会挡住桌面，这里定时读取全局鼠标位置，
 * 只在桌宠 / 浮窗上接收事件，其余位置让窗口忽略鼠标。
 *
 * 阅读器 / 文本框获得焦点时不额外锁定鼠标事件——键盘仍然会送到已聚焦的
 * 输入框，鼠标移到桌面时照常穿透，避免整个屏幕被透明窗口挡住。
 */
export function setupOverlayClickThrough() {
  if (!isTauri()) return () => {};

  const win = getCurrentWindow();
  let ignoring = false;
  let busy = false;
  let pointerDown = false;
  /** 窗口左上角（物理像素）与缩放比例，定时刷新，避免每轮都多打两次 IPC */
  let origin: { x: number; y: number } | null = null;
  let scale = 1;
  let frameTick = 0;

  async function setIgnore(next: boolean) {
    if (next === ignoring) return;
    ignoring = next;
    try {
      await win.setIgnoreCursorEvents(next);
    } catch {
      // 窗口正在关闭或权限不足时保持原状
      ignoring = !next;
    }
  }

  async function refreshFrame() {
    const [position, factor] = await Promise.all([
      win.outerPosition(),
      win.scaleFactor(),
    ]);
    origin = { x: position.x, y: position.y };
    scale = factor || 1;
  }

  async function tick() {
    if (busy) return;
    busy = true;
    try {
      // 拖拽过程中始终保留事件，避免鼠标移出浮窗就中断操作
      if (pointerDown) {
        await setIgnore(false);
        return;
      }

      const cursor = await cursorPosition();

      // 窗口位置 / 缩放很少变化，每 30 轮刷新一次即可
      if (!origin || frameTick++ % 30 === 0) {
        try {
          await refreshFrame();
        } catch {
          // 拿不到窗口位置时这一轮不切换点击穿透
          return;
        }
      }
      if (!origin) return;

      const x = (cursor.x - origin.x) / scale;
      const y = (cursor.y - origin.y) / scale;

      if (x < 0 || y < 0 || x > window.innerWidth || y > window.innerHeight) {
        await setIgnore(true);
        return;
      }

      const hit = document.elementFromPoint(x, y);
      const interactive = Boolean(hit?.closest(INTERACTIVE_SELECTOR));
      await setIgnore(!interactive);
    } catch {
      // 窗口不可用 / 鼠标在另一块屏幕时忽略这一轮
    } finally {
      busy = false;
    }
  }

  const onPointerDown = () => {
    pointerDown = true;
  };
  const onPointerUp = () => {
    pointerDown = false;
  };

  window.addEventListener("pointerdown", onPointerDown, true);
  window.addEventListener("pointerup", onPointerUp, true);
  window.addEventListener("pointercancel", onPointerUp, true);
  window.addEventListener("blur", onPointerUp);

  void tick();
  const timer = window.setInterval(() => void tick(), 60);

  return () => {
    window.clearInterval(timer);
    window.removeEventListener("pointerdown", onPointerDown, true);
    window.removeEventListener("pointerup", onPointerUp, true);
    window.removeEventListener("pointercancel", onPointerUp, true);
    window.removeEventListener("blur", onPointerUp);
  };
}

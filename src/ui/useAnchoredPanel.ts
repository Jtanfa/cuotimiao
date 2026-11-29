import { computed, onBeforeUnmount, onMounted, ref } from "vue";

export interface PanelAnchor {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DockPoint {
  x: number;
  y: number;
}

interface Options {
  /** 取桌宠当前矩形（响应式） */
  anchor: () => PanelAnchor;
  /** 期望宽度 */
  width: number;
  /** 期望高度（超过视口会自动收缩） */
  height: number;
  minHeight?: number;
  /** 视口窄于 920px 时改为居中、最大宽度 */
  compactWidth?: number;
  /** 与桌宠中心的水平偏移 */
  offsetX?: number;
  /** 面板底部与桌宠底部的距离 */
  bottomGap?: number;
  /** 所有浮窗共享的位置；有值时直接叠加在这里 */
  dock?: () => DockPoint | null;
}

/**
 * 浮窗定位：默认贴在桌宠左侧，放不下就翻到右侧；
 * 高度不够时向上收缩，并始终留在视口内。
 * 传入 dock 时以共享位置为准，让聊天窗和各个面板叠在一起。
 */
export function useAnchoredPanel(options: Options) {
  const viewport = ref({ w: window.innerWidth, h: window.innerHeight });

  const compact = computed(() => viewport.value.w < 920);

  const panelBox = computed(() => {
    const { w: vw, h: vh } = viewport.value;
    const width = compact.value
      ? Math.min(options.compactWidth ?? 520, vw - 32)
      : options.width;
    const height = Math.max(
      options.minHeight ?? 380,
      Math.min(options.height, vh - 96),
    );

    const dock = options.dock?.() ?? null;
    if (dock) {
      return {
        x: Math.round(Math.max(8, Math.min(dock.x, vw - width - 8))),
        y: Math.round(Math.max(8, Math.min(dock.y, vh - height - 8))),
        w: Math.round(width),
        h: Math.round(height),
      };
    }

    const a = options.anchor();
    const offsetX = options.offsetX ?? 172;

    let left: number;
    if (compact.value) {
      left = (vw - width) / 2;
    } else {
      left = a.x + a.w / 2 - offsetX - width;
      if (left < 16) left = a.x + a.w / 2 + offsetX;
      left = Math.max(16, Math.min(left, vw - width - 16));
    }

    let top = a.y + a.h - height - (options.bottomGap ?? 34);
    top = Math.max(48, Math.min(top, vh - height - 16));

    return {
      x: Math.round(left),
      y: Math.round(top),
      w: Math.round(width),
      h: Math.round(height),
    };
  });

  const panelStyle = computed(() => {
    const box = panelBox.value;
    return {
      left: `${box.x}px`,
      top: `${box.y}px`,
      width: `${box.w}px`,
      height: `${box.h}px`,
    };
  });

  function onResize() {
    viewport.value = { w: window.innerWidth, h: window.innerHeight };
  }

  onMounted(() => window.addEventListener("resize", onResize));
  onBeforeUnmount(() => window.removeEventListener("resize", onResize));

  return { viewport, compact, panelBox, panelStyle };
}

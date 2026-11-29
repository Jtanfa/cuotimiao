import { computed, onBeforeUnmount, onMounted, ref } from "vue";

export interface PanelAnchor {
  x: number;
  y: number;
  w: number;
  h: number;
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
  /** 需要避开的浮窗（通常是聊天窗），优先放到它左侧，放不下再放右侧 */
  avoid?: () => PanelAnchor | null;
}

/**
 * 浮窗定位：默认贴在桌宠左侧，放不下就翻到右侧；
 * 高度不够时向上收缩，并始终留在视口内。
 */
export function useAnchoredPanel(options: Options) {
  const viewport = ref({ w: window.innerWidth, h: window.innerHeight });

  const compact = computed(() => viewport.value.w < 920);

  const panelStyle = computed(() => {
    const { w: vw, h: vh } = viewport.value;
    const a = options.anchor();
    const offsetX = options.offsetX ?? 172;

    let width = compact.value
      ? Math.min(options.compactWidth ?? 520, vw - 32)
      : options.width;
    const height = Math.max(
      options.minHeight ?? 380,
      Math.min(options.height, vh - 96),
    );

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

    // 有聊天窗时并排放在它左侧 / 右侧，避免盖住正在进行的对话
    const avoid = options.avoid?.() ?? null;
    if (avoid) {
      const gap = 16;
      const margin = 16;
      const leftSpace = avoid.x - gap - margin;
      const rightSpace = vw - (avoid.x + avoid.w) - gap - margin;

      // 两侧都放不下时优先收窄面板，而不是直接压在聊天窗上
      if (leftSpace < width && rightSpace < width) {
        const room = Math.max(leftSpace, rightSpace);
        if (room >= 260) width = Math.min(width, room);
      }

      const leftOf = avoid.x - gap - width;
      const rightOf = avoid.x + avoid.w + gap;
      if (leftOf >= margin) left = leftOf;
      else if (rightOf + width <= vw - margin) left = rightOf;
      left = Math.max(margin, Math.min(left, vw - width - margin));
      top = Math.max(16, Math.min(avoid.y, vh - height - 16));
    }

    return {
      left: `${Math.round(left)}px`,
      top: `${Math.round(top)}px`,
      width: `${Math.round(width)}px`,
      height: `${Math.round(height)}px`,
    };
  });

  function onResize() {
    viewport.value = { w: window.innerWidth, h: window.innerHeight };
  }

  onMounted(() => window.addEventListener("resize", onResize));
  onBeforeUnmount(() => window.removeEventListener("resize", onResize));

  return { viewport, compact, panelStyle };
}

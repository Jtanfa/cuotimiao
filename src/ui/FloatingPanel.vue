<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from "vue";
import { useAnchoredPanel, type PanelAnchor } from "./useAnchoredPanel";

const props = withDefaults(
  defineProps<{
    open: boolean;
    anchor: PanelAnchor;
    title: string;
    subtitle?: string;
    icon?: string;
    tone?: "blue" | "amber" | "green" | "violet";
    width?: number;
    height?: number;
    minHeight?: number;
    /** 详情页等场景只保留右上角关闭按钮 */
    headless?: boolean;
    /** 需要避开的浮窗（聊天窗） */
    avoid?: PanelAnchor | null;
  }>(),
  {
    subtitle: "",
    icon: "📄",
    tone: "blue",
    width: 424,
    height: 620,
    minHeight: 380,
    headless: false,
    avoid: null,
  },
);

const emit = defineEmits<{ close: [] }>();

const { panelStyle } = useAnchoredPanel({
  anchor: () => props.anchor,
  width: props.width,
  height: props.height,
  minHeight: props.minHeight,
  compactWidth: 520,
  avoid: () => props.avoid,
});

/** 标题栏拖动偏移，位置仍由锚点计算，拖动只是叠加一层偏移 */
const drag = reactive({ x: 0, y: 0 });
const dragging = ref(false);
let startX = 0;
let startY = 0;
let originX = 0;
let originY = 0;

const panelPosition = computed(() => {
  const style = panelStyle.value;
  return {
    ...style,
    left: `calc(${style.left} + ${drag.x}px)`,
    top: `calc(${style.top} + ${drag.y}px)`,
  };
});

function onDragStart(e: PointerEvent) {
  if ((e.target as HTMLElement).closest("button, input, select, textarea, a")) {
    return;
  }
  dragging.value = true;
  startX = e.clientX;
  startY = e.clientY;
  originX = drag.x;
  originY = drag.y;
  try {
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  } catch {
    /* 合成事件可能没有有效 pointerId */
  }
}

function onDragMove(e: PointerEvent) {
  if (!dragging.value) return;
  drag.x = originX + e.clientX - startX;
  drag.y = originY + e.clientY - startY;
}

function onDragEnd(e: PointerEvent) {
  if (!dragging.value) return;
  dragging.value = false;
  try {
    (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
  } catch {
    /* 指针已释放 */
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === "Escape") emit("close");
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      drag.x = 0;
      drag.y = 0;
      window.addEventListener("keydown", onKeydown);
    } else {
      window.removeEventListener("keydown", onKeydown);
    }
  },
);

onBeforeUnmount(() => window.removeEventListener("keydown", onKeydown));
</script>

<template>
  <Transition name="float-panel">
    <section
      v-if="open"
      class="float-panel"
      :class="[`tone-${tone}`, { dragging }]"
      :style="panelPosition"
      @pointerdown.stop
      @pointerup.stop
    >
      <header
        v-if="!headless"
        class="head"
        @pointerdown="onDragStart"
        @pointermove="onDragMove"
        @pointerup="onDragEnd"
        @pointercancel="onDragEnd"
      >
        <div class="icon">{{ icon }}</div>
        <div class="titles">
          <div class="title">{{ title }}</div>
          <div v-if="subtitle" class="subtitle">{{ subtitle }}</div>
        </div>
        <slot name="actions" />
        <button class="close" title="关闭" @click="emit('close')">✕</button>
      </header>

      <header v-else class="headless">
        <button class="close" title="关闭" @click="emit('close')">✕</button>
      </header>

      <div class="body" :class="{ 'body-headless': headless }">
        <slot />
      </div>

      <footer v-if="$slots.footer" class="foot">
        <slot name="footer" />
      </footer>
    </section>
  </Transition>
</template>

<style scoped>
.float-panel {
  position: fixed;
  z-index: 55;
  display: flex;
  flex-direction: column;
  border-radius: 20px;
  background: rgba(252, 253, 255, 0.94);
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow:
    0 28px 64px rgba(23, 32, 52, 0.24),
    0 2px 8px rgba(23, 32, 52, 0.08);
  backdrop-filter: blur(26px) saturate(1.25);
  overflow: hidden;
  color: #2b3242;
}

.head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 12px 12px 14px;
  border-bottom: 1px solid rgba(43, 50, 66, 0.07);
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.75),
    rgba(255, 255, 255, 0)
  );
  cursor: grab;
  user-select: none;
  touch-action: none;
}

.float-panel.dragging .head {
  cursor: grabbing;
}

.icon {
  width: 36px;
  height: 36px;
  flex: none;
  display: grid;
  place-items: center;
  font-size: 18px;
  border-radius: 12px;
  background: var(--icon-bg, linear-gradient(145deg, #d9e6ff, #e8f0ff));
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.85);
}

.titles {
  flex: 1;
  min-width: 0;
}

.title {
  font-size: 14px;
  font-weight: 650;
  letter-spacing: 0.01em;
}

.subtitle {
  margin-top: 2px;
  overflow: hidden;
  font-size: 11.5px;
  color: #8b93a7;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.close {
  width: 28px;
  height: 28px;
  flex: none;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #8b93a7;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.close:hover {
  background: rgba(43, 50, 66, 0.07);
  color: #2b3242;
}

.headless {
  display: flex;
  flex: none;
  justify-content: flex-end;
  padding: 8px 10px 0;
}

.body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px;
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.18) transparent;
}

.body-headless {
  padding-top: 4px;
}

.body::-webkit-scrollbar {
  width: 6px;
}

.body::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.16);
}

.foot {
  padding: 10px 12px 12px;
  border-top: 1px solid rgba(43, 50, 66, 0.07);
  background: rgba(255, 255, 255, 0.55);
}

.tone-amber {
  --icon-bg: linear-gradient(145deg, #ffe9c7, #fff5e3);
}

.tone-green {
  --icon-bg: linear-gradient(145deg, #d5f3df, #eafaf0);
}

.tone-violet {
  --icon-bg: linear-gradient(145deg, #e6dcff, #f3edff);
}

.float-panel-enter-active,
.float-panel-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.float-panel-enter-from,
.float-panel-leave-to {
  opacity: 0;
  transform: translateY(10px) scale(0.96);
}
</style>

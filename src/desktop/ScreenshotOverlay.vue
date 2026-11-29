<script setup lang="ts">
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from "vue";
import type { ScreenshotResult } from "./screenshot";

const props = defineProps<{
  open: boolean;
  image: string | null;
}>();

const emit = defineEmits<{
  cancel: [];
  done: [result: ScreenshotResult];
}>();

const root = ref<HTMLElement>();
const imageEl = ref<HTMLImageElement>();
const natural = reactive({ w: 0, h: 0 });
/** 截图在窗口里的展示区域（保持比例，居中） */
const view = reactive({ x: 0, y: 0, w: 0, h: 0 });
/** 框选区域，坐标相对窗口 */
const sel = reactive({ x: 0, y: 0, w: 0, h: 0 });
const drawing = ref(false);
const hasSelection = computed(() => sel.w >= 6 && sel.h >= 6);
const busy = ref(false);

let startX = 0;
let startY = 0;

function layout() {
  if (!natural.w || !natural.h) return;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const scale = Math.min(vw / natural.w, vh / natural.h);
  view.w = Math.round(natural.w * scale);
  view.h = Math.round(natural.h * scale);
  view.x = Math.round((vw - view.w) / 2);
  view.y = Math.round((vh - view.h) / 2);
}

function resetSelection() {
  sel.x = 0;
  sel.y = 0;
  sel.w = 0;
  sel.h = 0;
  drawing.value = false;
}

function onImageLoad() {
  const el = imageEl.value;
  if (!el) return;
  natural.w = el.naturalWidth;
  natural.h = el.naturalHeight;
  layout();
  resetSelection();
}

function clampToView(x: number, y: number) {
  return {
    x: Math.min(Math.max(x, view.x), view.x + view.w),
    y: Math.min(Math.max(y, view.y), view.y + view.h),
  };
}

function onPointerDown(e: PointerEvent) {
  if (e.button !== 0 || !props.open) return;
  const point = clampToView(e.clientX, e.clientY);
  startX = point.x;
  startY = point.y;
  sel.x = point.x;
  sel.y = point.y;
  sel.w = 0;
  sel.h = 0;
  drawing.value = true;
  try {
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  } catch {
    /* 合成事件可能没有有效 pointerId */
  }
}

function onPointerMove(e: PointerEvent) {
  if (!drawing.value) return;
  const point = clampToView(e.clientX, e.clientY);
  sel.x = Math.min(startX, point.x);
  sel.y = Math.min(startY, point.y);
  sel.w = Math.abs(point.x - startX);
  sel.h = Math.abs(point.y - startY);
}

function onPointerUp(e: PointerEvent) {
  if (!drawing.value) return;
  drawing.value = false;
  try {
    (e.currentTarget as HTMLElement).releasePointerCapture?.(e.pointerId);
  } catch {
    /* 指针已释放 */
  }
  if (!hasSelection.value) resetSelection();
}

function cancel() {
  if (busy.value) return;
  resetSelection();
  emit("cancel");
}

async function confirm() {
  if (!hasSelection.value || busy.value) return;
  const el = imageEl.value;
  if (!el || !view.w || !view.h) return;

  busy.value = true;
  try {
    // 窗口坐标 → 原图像素
    const ratioX = natural.w / view.w;
    const ratioY = natural.h / view.h;
    const sx = Math.max(0, Math.round((sel.x - view.x) * ratioX));
    const sy = Math.max(0, Math.round((sel.y - view.y) * ratioY));
    const sw = Math.max(1, Math.min(natural.w - sx, Math.round(sel.w * ratioX)));
    const sh = Math.max(1, Math.min(natural.h - sy, Math.round(sel.h * ratioY)));

    const canvas = document.createElement("canvas");
    canvas.width = sw;
    canvas.height = sh;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("canvas unavailable");
    ctx.drawImage(el, sx, sy, sw, sh, 0, 0, sw, sh);

    const dataUrl = canvas.toDataURL("image/png");
    const blob = await new Promise<Blob>((resolve, reject) => {
      canvas.toBlob(
        (value) => (value ? resolve(value) : reject(new Error("toBlob failed"))),
        "image/png",
      );
    });

    emit("done", {
      dataUrl,
      file: new File([blob], `screenshot-${Date.now()}.png`, {
        type: "image/png",
      }),
    });
    resetSelection();
  } finally {
    busy.value = false;
  }
}

function onKeydown(e: KeyboardEvent) {
  if (!props.open) return;
  if (e.key === "Escape") {
    e.preventDefault();
    e.stopPropagation();
    cancel();
  } else if (e.key === "Enter") {
    e.preventDefault();
    e.stopPropagation();
    void confirm();
  }
}

const selectionStyle = computed(() => ({
  left: `${sel.x}px`,
  top: `${sel.y}px`,
  width: `${sel.w}px`,
  height: `${sel.h}px`,
}));

watch(
  () => props.open,
  async (open) => {
    if (!open) {
      resetSelection();
      window.removeEventListener("keydown", onKeydown, true);
      return;
    }
    natural.w = 0;
    natural.h = 0;
    window.addEventListener("keydown", onKeydown, true);
    await nextTick();
    // 图片可能已经缓存，load 事件不会再来一次
    if (imageEl.value?.complete && imageEl.value.naturalWidth) {
      onImageLoad();
    }
    root.value?.focus();
  },
);

function onResize() {
  if (props.open) layout();
}

onMounted(() => window.addEventListener("resize", onResize));

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown, true);
  window.removeEventListener("resize", onResize);
});
</script>

<template>
  <Transition name="shot">
    <div
      v-if="open && image"
      ref="root"
      class="shot-layer"
      tabindex="-1"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerUp"
    >
      <img
        ref="imageEl"
        class="shot-image"
        :src="image"
        alt="屏幕截图"
        draggable="false"
        :style="{
          left: `${view.x}px`,
          top: `${view.y}px`,
          width: `${view.w}px`,
          height: `${view.h}px`,
        }"
        @load="onImageLoad"
      />

      <div v-if="hasSelection" class="shot-selection" :style="selectionStyle">
        <span class="shot-size">{{ Math.round(sel.w) }} × {{ Math.round(sel.h) }}</span>
      </div>

      <div class="shot-bar" @pointerdown.stop @pointerup.stop>
        <div class="shot-tip">
          <strong>{{ hasSelection ? "已框选题目区域" : "拖动鼠标框选题目区域" }}</strong>
          <span>Esc 取消 · Enter 确定</span>
        </div>
        <div class="shot-actions">
          <button type="button" class="shot-btn ghost" @click="cancel">取消</button>
          <button
            type="button"
            class="shot-btn primary"
            :disabled="!hasSelection || busy"
            @click="confirm"
          >
            {{ busy ? "处理中…" : "确定" }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.shot-layer {
  position: fixed;
  inset: 0;
  z-index: 300;
  overflow: hidden;
  background: #0b0f17;
  cursor: crosshair;
  outline: none;
  user-select: none;
  touch-action: none;
}

.shot-image {
  position: absolute;
  display: block;
  pointer-events: none;
  user-select: none;
  -webkit-user-drag: none;
}

.shot-selection {
  position: absolute;
  z-index: 2;
  border: 1.5px solid #6f9bff;
  box-shadow:
    0 0 0 9999px rgba(7, 11, 19, 0.55),
    0 0 0 1px rgba(255, 255, 255, 0.25) inset;
  pointer-events: none;
}

.shot-size {
  position: absolute;
  left: 0;
  top: -24px;
  padding: 2px 7px;
  border-radius: 6px;
  background: rgba(15, 22, 36, 0.88);
  font-size: 11px;
  color: #dfe8ff;
  white-space: nowrap;
}

.shot-bar {
  position: absolute;
  top: 18px;
  left: 50%;
  z-index: 3;
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 10px 12px 10px 16px;
  border-radius: 14px;
  background: rgba(19, 26, 40, 0.9);
  border: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.4);
  transform: translateX(-50%);
  cursor: default;
  backdrop-filter: blur(14px);
}

.shot-tip {
  display: flex;
  flex-direction: column;
  gap: 2px;
  white-space: nowrap;
}

.shot-tip strong {
  font-size: 12.5px;
  font-weight: 650;
  color: #f2f6ff;
}

.shot-tip span {
  font-size: 10.5px;
  color: #9aa6bd;
}

.shot-actions {
  display: flex;
  gap: 8px;
}

.shot-btn {
  padding: 6px 14px;
  border: 0;
  border-radius: 9px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition:
    background 0.15s ease,
    opacity 0.15s ease;
}

.shot-btn.ghost {
  background: rgba(255, 255, 255, 0.1);
  color: #d7e0f2;
}

.shot-btn.ghost:hover {
  background: rgba(255, 255, 255, 0.16);
}

.shot-btn.primary {
  background: #4a6cf7;
  color: #fff;
}

.shot-btn.primary:hover:not(:disabled) {
  background: #3d5ee6;
}

.shot-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.shot-enter-active,
.shot-leave-active {
  transition: opacity 0.16s ease;
}

.shot-enter-from,
.shot-leave-to {
  opacity: 0;
}
</style>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { isTauri } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import Live2DStage from "./Live2DStage.vue";
import PetBubble from "./PetBubble.vue";
import PetMenu from "./PetMenu.vue";
import type { PetMood } from "./lines";
import type { PanelName } from "../ui/types";
import type { SubjectId } from "../data/types";

const props = defineProps<{
  mood: PetMood;
  bubble: string;
  subject: SubjectId;
  activePanel: PanelName;
  processing: boolean;
}>();

const emit = defineEmits<{
  tap: [];
  doubleTap: [];
  fileDrop: [file: File];
  rect: [rect: { x: number; y: number; w: number; h: number }];
  openPanel: [panel: Exclude<PanelName, null>];
  subject: [subject: SubjectId];
  record: [];
}>();

const WIDTH = 288;
const HEIGHT = 388;

const stage = ref<InstanceType<typeof Live2DStage>>();
const menuWrap = ref<HTMLElement>();
const menuShift = ref(0);

const pos = reactive({ x: 0, y: 0 });
const dragging = ref(false);
const dropActive = ref(false);
const hovered = ref(false);
const moving = ref(false);

let startX = 0;
let startY = 0;
let originX = 0;
let originY = 0;
let moved = false;
let lastTapAt = 0;
let dragDepth = 0;
let hoverTimer: number | undefined;

const menuVisible = computed(() => hovered.value && !moving.value);

/** 桌宠变小后菜单比角色宽，贴边时把菜单往回收，避免被窗口裁掉 */
function updateMenuShift() {
  const el = menuWrap.value;
  if (!el) return;
  const width = el.offsetWidth;
  if (!width) return;

  const margin = 12;
  const currentLeft = pos.x + WIDTH / 2 - width / 2 + menuShift.value;
  const currentRight = currentLeft + width;
  let next = menuShift.value;
  if (currentRight > window.innerWidth - margin) {
    next += window.innerWidth - margin - currentRight;
  } else if (currentLeft < margin) {
    next += margin - currentLeft;
  }
  menuShift.value = Math.round(next);
}

watch(menuVisible, (visible) => {
  if (visible) void nextTick(updateMenuShift);
  else menuShift.value = 0;
});

function onHoverEnter() {
  window.clearTimeout(hoverTimer);
  if (!dragging.value) hovered.value = true;
}

function onHoverLeave() {
  window.clearTimeout(hoverTimer);
  hoverTimer = window.setTimeout(() => {
    hovered.value = false;
  }, 160);
}

function clampPos() {
  const maxX = window.innerWidth - 160;
  const maxY = window.innerHeight - 200;
  pos.x = Math.min(Math.max(pos.x, -120), maxX);
  pos.y = Math.min(Math.max(pos.y, 40), maxY);
}

function placeInitial() {
  pos.x = Math.max(16, window.innerWidth - WIDTH - 48);
  pos.y = Math.max(16, window.innerHeight - HEIGHT - 72);
  emitRect();
}

function emitRect() {
  emit("rect", { x: pos.x, y: pos.y, w: WIDTH, h: HEIGHT });
}

function onPointerDown(e: PointerEvent) {
  if (e.button !== 0) return;
  dragging.value = true;
  moving.value = false;
  moved = false;
  startX = e.clientX;
  startY = e.clientY;
  originX = pos.x;
  originY = pos.y;
  try {
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  } catch {
    /* 某些环境（含合成事件）不支持指针捕获 */
  }
}

function onPointerMove(e: PointerEvent) {
  if (!dragging.value) return;
  const dx = e.clientX - startX;
  const dy = e.clientY - startY;
  if (Math.abs(dx) + Math.abs(dy) > 6) {
    moved = true;
    moving.value = true;
  }

  // 打包成桌面应用后没有可拖动的标题栏，拖桌宠就是拖整个透明窗口
  if (moved && isTauri()) {
    dragging.value = false;
    moving.value = false;
    hovered.value = false;
    try {
      (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
    } catch {
      /* 指针已释放或无捕获 */
    }
    void getCurrentWindow().startDragging();
    return;
  }

  pos.x = originX + dx;
  pos.y = originY + dy;
  clampPos();
}

function onPointerUp(e: PointerEvent) {
  if (!dragging.value) return;
  dragging.value = false;
  moving.value = false;
  try {
    (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
  } catch {
    /* 指针已释放或无捕获 */
  }
  if (moved) {
    void nextTick(updateMenuShift);
    return;
  }

  // 单击立刻响应；260ms 内的第二下算双击
  const now = Date.now();
  if (now - lastTapAt < 260) {
    lastTapAt = 0;
    emit("doubleTap");
  } else {
    lastTapAt = now;
    emit("tap");
  }
}

function hasFiles(e: DragEvent) {
  return Array.from(e.dataTransfer?.types ?? []).includes("Files");
}

function onDragEnter(e: DragEvent) {
  if (!hasFiles(e)) return;
  dragDepth += 1;
  dropActive.value = true;
}

function onDragOver(e: DragEvent) {
  if (!hasFiles(e)) return;
  e.preventDefault();
  if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
}

function onDragLeave() {
  dragDepth = Math.max(0, dragDepth - 1);
  if (dragDepth === 0) dropActive.value = false;
}

function onDrop(e: DragEvent) {
  dragDepth = 0;
  dropActive.value = false;
  const file = e.dataTransfer?.files?.[0];
  if (file && file.type.startsWith("image/")) emit("fileDrop", file);
}

function onWindowPointerMove(e: PointerEvent) {
  if (dragging.value) return;
  stage.value?.focusAt(e.clientX, e.clientY);
}

watch(pos, emitRect);

watch(
  () => props.mood,
  (mood) => {
    if (mood === "happy") stage.value?.playMotion("TapBody");
    else if (mood === "confused") stage.value?.playMotion("TapBody", 0);
    else if (mood === "thinking") stage.value?.playMotion("Idle");
  },
);

onMounted(() => {
  placeInitial();
  window.addEventListener("pointermove", onWindowPointerMove);
  window.addEventListener("resize", clampPos);
  window.addEventListener("resize", updateMenuShift);
});

onBeforeUnmount(() => {
  window.clearTimeout(hoverTimer);
  window.removeEventListener("pointermove", onWindowPointerMove);
  window.removeEventListener("resize", clampPos);
  window.removeEventListener("resize", updateMenuShift);
});
</script>

<template>
  <div
    class="pet-widget"
    :class="[`is-${mood}`, { 'is-dragging': dragging, 'is-drop': dropActive }]"
    :style="{ left: `${pos.x}px`, top: `${pos.y}px`, width: `${WIDTH}px`, height: `${HEIGHT}px` }"
    @pointerenter="onHoverEnter"
    @pointerleave="onHoverLeave"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
    @dragenter.prevent.stop="onDragEnter"
    @dragover.stop="onDragOver"
    @dragleave.stop="onDragLeave"
    @drop.prevent.stop="onDrop"
  >
    <div class="pet-bubble">
      <div v-if="processing" class="processing-bubble">
        <i class="busy-spin" />
        <span>题目处理中</span>
        <i class="tail" />
      </div>
      <PetBubble v-else :text="bubble" />
    </div>

    <div class="pet-body">
      <Live2DStage ref="stage" />
    </div>

    <div class="pet-shadow" />

    <Transition name="menu">
      <div v-if="menuVisible" ref="menuWrap" class="pet-menu-wrap" :style="{ '--menu-shift': `${menuShift}px` }">
        <PetMenu
          :subject="subject"
          :active-panel="activePanel"
          :processing="processing"
          @open="emit('openPanel', $event)"
          @subject="emit('subject', $event)"
          @record="emit('record')"
        />
      </div>
    </Transition>

    <Transition name="ring">
      <div v-if="dropActive" class="drop-ring" :class="{ busy: processing }">
        <span>{{ processing ? "先等这道题处理完" : "松手就识别" }}</span>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.pet-widget {
  position: fixed;
  z-index: 30;
  cursor: grab;
  touch-action: none;
  transition: filter 0.3s ease;
}

.pet-widget.is-dragging {
  cursor: grabbing;
}

.pet-body {
  position: absolute;
  inset: 0;
  transform-origin: 50% 100%;
}

.pet-bubble {
  position: absolute;
  bottom: 308px;
  left: 50%;
  z-index: 2;
  transform: translateX(-50%);
  pointer-events: none;
}

.pet-shadow {
  position: absolute;
  bottom: 5px;
  left: 50%;
  width: 119px;
  height: 16px;
  transform: translateX(-50%);
  border-radius: 50%;
  background: radial-gradient(
    ellipse at center,
    rgba(24, 30, 46, 0.32) 0%,
    rgba(24, 30, 46, 0.14) 45%,
    rgba(24, 30, 46, 0) 72%
  );
  filter: blur(4px);
  pointer-events: none;
  transition: transform 0.25s ease, opacity 0.25s ease;
}

.is-dragging .pet-shadow {
  transform: translateX(-50%) scale(0.78);
  opacity: 0.6;
}

/* 题目处理中：贴着角色头顶的气泡 */
.processing-bubble {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 9px 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(245, 158, 11, 0.38);
  box-shadow:
    0 8px 24px rgba(31, 41, 55, 0.14),
    0 1px 2px rgba(31, 41, 55, 0.08);
  font-size: 13px;
  font-weight: 550;
  color: #b7791f;
  white-space: nowrap;
  pointer-events: none;
}

.processing-bubble .tail {
  position: absolute;
  left: 50%;
  bottom: -7px;
  width: 14px;
  height: 14px;
  margin-left: -7px;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.96);
  transform: rotate(45deg);
  box-shadow: 3px 3px 6px rgba(31, 41, 55, 0.08);
}

.busy-spin {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  border: 1.6px solid rgba(245, 158, 11, 0.25);
  border-top-color: #f59e0b;
  animation: busy-spin 0.8s linear infinite;
}

@keyframes busy-spin {
  to {
    transform: rotate(360deg);
  }
}

/* 悬停菜单：角色脚下 */
.pet-menu-wrap {
  position: absolute;
  left: calc(50% + var(--menu-shift, 0px));
  bottom: -54px;
  z-index: 4;
  padding-top: 54px;
  transform: translateX(-50%);
}

.menu-enter-active,
.menu-leave-active {
  transition: opacity 0.16s ease, transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}

.menu-enter-from,
.menu-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(-6px) scale(0.96);
}

/* 状态动画 */
.is-thinking .pet-body {
  animation: think-tilt 2.6s ease-in-out infinite;
}

.is-happy .pet-body {
  animation: hop 0.55s ease;
}

.is-confused .pet-body {
  animation: shake 0.5s ease;
}

.is-sleeping .pet-body {
  filter: saturate(0.55) brightness(0.92);
  animation: sleep-breathe 4s ease-in-out infinite;
}

@keyframes think-tilt {
  0%,
  100% {
    transform: rotate(0deg);
  }
  50% {
    transform: rotate(-2.2deg);
  }
}

@keyframes hop {
  0% {
    transform: translateY(0) scale(1);
  }
  35% {
    transform: translateY(-18px) scale(1.02);
  }
  70% {
    transform: translateY(0) scale(0.99);
  }
  100% {
    transform: translateY(0) scale(1);
  }
}

@keyframes shake {
  0%,
  100% {
    transform: translateX(0) rotate(0deg);
  }
  25% {
    transform: translateX(-6px) rotate(-1.5deg);
  }
  75% {
    transform: translateX(6px) rotate(1.5deg);
  }
}

@keyframes sleep-breathe {
  0%,
  100% {
    transform: scale(1);
  }
  50% {
    transform: scale(0.985);
  }
}

/* 拖放高亮 */
.drop-ring {
  position: absolute;
  inset: 16% 10% 8%;
  border: 2px dashed rgba(59, 130, 246, 0.85);
  border-radius: 32px;
  background: rgba(59, 130, 246, 0.08);
  pointer-events: none;
}

.drop-ring span {
  position: absolute;
  top: -14px;
  left: 50%;
  transform: translateX(-50%);
  padding: 4px 12px;
  border-radius: 999px;
  background: #3b82f6;
  color: #fff;
  font-size: 12px;
  white-space: nowrap;
  letter-spacing: 0.04em;
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.35);
}

.drop-ring.busy {
  border-color: rgba(245, 158, 11, 0.85);
  background: rgba(245, 158, 11, 0.08);
}

.drop-ring.busy span {
  background: #f59e0b;
  box-shadow: 0 4px 12px rgba(245, 158, 11, 0.35);
}

.ring-enter-active,
.ring-leave-active {
  transition: opacity 0.15s ease, transform 0.15s ease;
}

.ring-enter-from,
.ring-leave-to {
  opacity: 0;
  transform: scale(0.97);
}
</style>

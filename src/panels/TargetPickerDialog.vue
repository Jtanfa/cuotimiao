<script setup lang="ts">
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
  type Ref,
} from "vue";
import type { ChapterInfo, SubjectId, TargetSelection } from "../data/types";
import {
  addChapter,
  addSubject,
  chaptersOf,
  subjectOf,
  subjectStore,
} from "../data/store";

const props = withDefaults(
  defineProps<{
    open: boolean;
    preview?: string | null;
    label?: string;
    defaultSubject: SubjectId;
    capturing?: boolean;
    captureError?: string;
    /** 打开录入框时不要盖住的窗口（例如聊天窗） */
    avoid?: { x: number; y: number; w: number; h: number } | null;
  }>(),
  {
    preview: null,
    label: "",
    capturing: false,
    captureError: "",
    avoid: null,
  },
);

const emit = defineEmits<{
  cancel: [];
  capture: [];
  upload: [file: File];
  confirm: [target: TargetSelection];
  manual: [target: TargetSelection];
}>();

const selectedSubject = ref(0);
const selectedChapter = ref(0);
const card = ref<HTMLElement>();
const fileInput = ref<HTMLInputElement>();

const pos = reactive({ x: 0, y: 0 });
const size = reactive({ w: 520 });
const dragging = ref(false);
let startX = 0;
let startY = 0;
let originX = 0;
let originY = 0;

const creatingSubject = ref(false);
const newSubject = ref("");
const subjectError = ref("");
const subjectInput = ref<HTMLInputElement>();

const creatingChapter = ref(false);
const newChapter = ref("");
const chapterError = ref("");
const chapterInput = ref<HTMLInputElement>();

const chapters = computed<ChapterInfo[]>(() =>
  chaptersOf(selectedSubject.value),
);
const selectedSubjectName = computed(
  () => subjectOf(selectedSubject.value)?.name ?? "",
);
const selectedChapterName = computed(
  () =>
    chapters.value.find((item) => item.id === selectedChapter.value)?.name ?? "",
);
const hasTarget = computed(
  () => !!selectedSubject.value && !!selectedChapter.value,
);

function focusLater(el: Ref<HTMLInputElement | undefined>) {
  void nextTick(() => {
    window.setTimeout(() => el.value?.focus(), 0);
  });
}

function focusCard() {
  void nextTick(() => {
    window.setTimeout(() => card.value?.focus(), 0);
  });
}

function clamp(value: number, min: number, max: number) {
  return Math.min(Math.max(value, min), Math.max(min, max));
}

function resetPosition() {
  const margin = 12;
  const gap = 14;
  const fullWidth = Math.min(520, window.innerWidth - 32);
  const height = Math.min(620, window.innerHeight - 96);
  const centeredY = Math.max(48, Math.round((window.innerHeight - height) / 2));
  const avoid = props.avoid;

  if (!avoid) {
    size.w = fullWidth;
    pos.x = Math.max(16, Math.round((window.innerWidth - fullWidth) / 2));
    pos.y = centeredY;
    return;
  }

  // 优先放到聊天窗的右侧或左侧，两个窗口并排显示，互不遮挡
  const leftSpace = Math.round(avoid.x - gap - margin);
  const rightSpace = Math.round(
    window.innerWidth - (avoid.x + avoid.w) - gap - margin,
  );
  const minWidth = 330;
  if (rightSpace >= minWidth && rightSpace >= leftSpace) {
    size.w = Math.min(fullWidth, rightSpace);
    pos.x = Math.round(avoid.x + avoid.w + gap);
  } else if (leftSpace >= minWidth) {
    size.w = Math.min(fullWidth, leftSpace);
    pos.x = Math.round(avoid.x - gap - size.w);
  } else {
    // 窗口太窄，放不下两个并排窗口，只能居中
    size.w = fullWidth;
    pos.x = Math.max(margin, Math.round((window.innerWidth - fullWidth) / 2));
  }
  pos.y = clamp(Math.round(avoid.y), 48, window.innerHeight - height - margin);
}

function onDragStart(e: PointerEvent) {
  if ((e.target as HTMLElement).closest("button, input, select")) return;
  dragging.value = true;
  startX = e.clientX;
  startY = e.clientY;
  originX = pos.x;
  originY = pos.y;
  try {
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  } catch {
    /* 合成事件可能没有有效 pointerId */
  }
}

function onDragMove(e: PointerEvent) {
  if (!dragging.value) return;
  pos.x = Math.min(
    Math.max(originX + e.clientX - startX, 8),
    window.innerWidth - 80,
  );
  pos.y = Math.min(
    Math.max(originY + e.clientY - startY, 40),
    window.innerHeight - 80,
  );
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

function reset() {
  const fallback =
    subjectStore.list.find((s) => s.id === props.defaultSubject) ??
    subjectStore.list[0];
  selectedSubject.value = fallback?.id ?? 0;
  selectedChapter.value = fallback?.chapters[0]?.id ?? 0;
  creatingSubject.value = false;
  creatingChapter.value = !selectedChapter.value;
  newSubject.value = "";
  newChapter.value = "";
  subjectError.value = "";
  chapterError.value = "";
}

function selectSubject(id: number) {
  selectedSubject.value = id;
  selectedChapter.value = chaptersOf(id)[0]?.id ?? 0;
  creatingChapter.value = !selectedChapter.value;
  newChapter.value = "";
  chapterError.value = "";
}

function startSubject() {
  creatingSubject.value = true;
  newSubject.value = "";
  subjectError.value = "";
  focusLater(subjectInput);
}

async function createSubject() {
  const result = await addSubject(newSubject.value, "📚");
  if (!result.ok) {
    subjectError.value = result.error;
    return;
  }
  creatingSubject.value = false;
  selectSubject(result.subject.id);
  creatingChapter.value = true;
  focusLater(chapterInput);
}

function startChapter() {
  if (!selectedSubject.value) return;
  creatingChapter.value = true;
  newChapter.value = "";
  chapterError.value = "";
  focusLater(chapterInput);
}

async function createChapter() {
  const result = await addChapter(selectedSubject.value, newChapter.value);
  if (!result.ok) {
    chapterError.value = result.error;
    return;
  }
  selectedChapter.value = result.chapter.id;
  creatingChapter.value = false;
  newChapter.value = "";
}

/** 虚线区 / 更换图片 都走本地文件选择 */
function pickFile() {
  if (props.capturing) return;
  fileInput.value?.click();
}

function onFilePicked(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  // 清空 value，方便再次选择同一个文件
  input.value = "";
  if (!file) return;
  emit("upload", file);
}

function currentTarget(): TargetSelection | null {
  if (!selectedSubject.value || !selectedChapter.value) return null;
  return {
    subjectId: selectedSubject.value,
    chapterId: selectedChapter.value,
    subjectName: selectedSubjectName.value,
    chapterName: selectedChapterName.value,
  };
}

function confirm() {
  const target = currentTarget();
  if (!target) return;
  emit("confirm", target);
}

/** 跳过识别，直接进入空白题目填写页 */
function manual() {
  const target = currentTarget();
  if (!target) return;
  emit("manual", target);
}

function cancel() {
  emit("cancel");
}

function onKeydown(e: KeyboardEvent) {
  if (!props.open || e.key !== "Escape") return;
  // 二级框打开时，Esc 只关这一层，不要把下面的截图/聊天面板一起关掉
  e.preventDefault();
  e.stopPropagation();
  if (creatingSubject.value) {
    creatingSubject.value = false;
    return;
  }
  if (creatingChapter.value) {
    creatingChapter.value = false;
    return;
  }
  emit("cancel");
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      reset();
      resetPosition();
      focusCard();
      window.addEventListener("keydown", onKeydown, true);
    } else {
      window.removeEventListener("keydown", onKeydown, true);
    }
  },
  { immediate: true },
);

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown, true);
  window.removeEventListener("resize", resetPosition);
});

onMounted(() => {
  window.addEventListener("resize", resetPosition);
});
</script>

<template>
  <Transition name="picker">
    <section
      v-if="open"
      ref="card"
      class="picker"
      :style="{ left: `${pos.x}px`, top: `${pos.y}px`, width: `${size.w}px` }"
      tabindex="-1"
      @pointerdown.stop
      @pointerup.stop
    >
      <header
        class="head"
        :class="{ dragging }"
        @pointerdown="onDragStart"
        @pointermove="onDragMove"
        @pointerup="onDragEnd"
        @pointercancel="onDragEnd"
      >
        <div class="icon">🗂️</div>
        <div class="titles">
          <div class="title">录入题目</div>
          <div class="sub">上传图片或截图后自动识别，也可以跳过后手动填写</div>
        </div>
        <button type="button" class="close" title="关闭" @click="cancel">
          ✕
        </button>
      </header>

        <div class="body">
          <div v-if="preview" class="preview">
            <img :src="preview" alt="待识别题目" draggable="false" />
            <div class="preview-info">
              <span class="file-name">{{ label || "待识别题目" }}</span>
              <button
                type="button"
                class="retake"
                :disabled="capturing"
                @click="pickFile"
              >
                更换图片
              </button>
            </div>
          </div>
          <button
            v-else
            type="button"
            class="upload-empty"
            :disabled="capturing"
            :title="capturing ? '正在截图…' : '上传题目图片'"
            @click="pickFile"
          >
            <span class="upload-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
                <rect x="3" y="4.5" width="18" height="15" rx="2.5" />
                <circle cx="8.5" cy="9.5" r="1.6" />
                <path d="M4 16.5l4.6-4.2 3.4 3 2.8-2.4L20 17" />
              </svg>
            </span>
            <span class="upload-title">上传图片</span>
            <span class="upload-hint">
              点这里选择题目图片，或点下方「截图」抓屏
            </span>
          </button>

          <input
            ref="fileInput"
            class="file-input"
            type="file"
            accept="image/*"
            @change="onFilePicked"
          />

          <p v-if="captureError" class="capture-error">{{ captureError }}</p>

          <div class="field">
            <div class="field-head">
              <span>科目</span>
              <button
                type="button"
                class="add-link"
                @click="startSubject"
              >
                ＋ 新建科目
              </button>
            </div>

            <div class="chips">
              <button
                v-for="s in subjectStore.list"
                :key="s.id"
                type="button"
                class="chip"
                :class="{ on: s.id === selectedSubject }"
                @click="selectSubject(s.id)"
              >
                {{ s.name }}
              </button>
            </div>

            <div v-if="creatingSubject" class="create-row">
              <input
                ref="subjectInput"
                v-model="newSubject"
                type="text"
                maxlength="10"
                placeholder="科目名称，如 生物"
                @keydown.enter.prevent="createSubject"
              />
              <button type="button" class="mini primary" @click="createSubject">
                添加
              </button>
              <button
                type="button"
                class="mini ghost"
                @click="creatingSubject = false"
              >
                取消
              </button>
              <p v-if="subjectError" class="error">{{ subjectError }}</p>
            </div>
          </div>

          <div class="field">
            <div class="field-head">
              <span>章节</span>
              <button
                type="button"
                class="add-link"
                :disabled="!selectedSubject"
                @click="startChapter"
              >
                ＋ 新建章节
              </button>
            </div>

            <div v-if="chapters.length" class="chips">
              <button
                v-for="c in chapters"
                :key="c.id"
                type="button"
                class="chip"
                :class="{ on: c.id === selectedChapter }"
                @click="selectedChapter = c.id"
              >
                {{ c.name }}
              </button>
            </div>
            <p v-else class="no-chapters">
              这个科目还没有章节，先新建一个吧。
            </p>

            <div v-if="creatingChapter" class="create-row">
              <input
                ref="chapterInput"
                v-model="newChapter"
                type="text"
                maxlength="12"
                placeholder="章节名称，如 圆锥曲线"
                @keydown.enter.prevent="createChapter"
              />
              <button type="button" class="mini primary" @click="createChapter">
                添加
              </button>
              <button
                type="button"
                class="mini ghost"
                @click="creatingChapter = false"
              >
                取消
              </button>
              <p v-if="chapterError" class="error">{{ chapterError }}</p>
            </div>
          </div>
        </div>

        <footer class="foot">
          <div class="target">
            已选：<b>{{ selectedSubjectName || "—" }}</b> /
            <b>{{ selectedChapterName || "—" }}</b>
          </div>
          <div class="actions">
            <button type="button" class="ghost" @click="cancel">取消</button>
            <button
              type="button"
              class="shot"
              :disabled="capturing"
              title="截取屏幕或窗口，截完自动放到上面的预览区"
              @click="emit('capture')"
            >
              {{ capturing ? "正在截图…" : "截图" }}
            </button>
            <button
              type="button"
              class="manual"
              :disabled="!hasTarget || capturing"
              title="不识别，直接手动填写题目"
              @click="manual"
            >
              手动录入
            </button>
            <button
              type="button"
              class="primary"
              :disabled="
                !preview || !selectedSubject || !selectedChapter || capturing
              "
              @click="confirm"
            >
              开始识别
            </button>
          </div>
        </footer>
    </section>
  </Transition>
</template>

<style scoped>
.picker {
  position: fixed;
  z-index: 80;
  display: flex;
  flex-direction: column;
  width: min(520px, calc(100vw - 32px));
  max-height: min(620px, calc(100vh - 96px));
  border-radius: 20px;
  background: rgba(252, 253, 255, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow: 0 28px 64px rgba(23, 32, 52, 0.3);
  overflow: hidden;
  color: #2b3242;
  outline: none;
}

.head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 12px 13px 14px;
  border-bottom: 1px solid rgba(43, 50, 66, 0.07);
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.8),
    rgba(255, 255, 255, 0)
  );
  cursor: grab;
  user-select: none;
}

.head.dragging {
  cursor: grabbing;
}

.icon {
  width: 36px;
  height: 36px;
  flex: none;
  display: grid;
  place-items: center;
  border-radius: 12px;
  font-size: 18px;
  background: linear-gradient(145deg, #d5f3df, #eafaf0);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.85);
}

.titles {
  flex: 1;
  min-width: 0;
}

.title {
  font-size: 14px;
  font-weight: 650;
}

.sub {
  margin-top: 2px;
  font-size: 11px;
  color: #8b93a7;
}

.close {
  width: 30px;
  height: 30px;
  flex: none;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #8b93a7;
  font-size: 13px;
  cursor: pointer;
}

.close:hover {
  background: rgba(43, 50, 66, 0.07);
  color: #2b3242;
}

.body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px;
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.18) transparent;
}

.body::-webkit-scrollbar {
  width: 6px;
}

.body::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.16);
}

.preview {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
  padding: 8px;
  border-radius: 10px;
  background: #f1f4f9;
}

.preview img {
  max-width: 42%;
  max-height: 112px;
  border-radius: 6px;
  background: #fff;
  object-fit: contain;
}

.preview-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 7px;
}

.file-name {
  max-width: 100%;
  overflow: hidden;
  font-size: 11.5px;
  color: #6b7387;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.retake {
  padding: 5px 10px;
  border: 1px solid rgba(74, 108, 247, 0.3);
  border-radius: 999px;
  background: rgba(74, 108, 247, 0.06);
  font-size: 10.5px;
  color: #4a6cf7;
  cursor: pointer;
  transition: background 0.15s ease;
}

.retake:hover:not(:disabled) {
  background: rgba(74, 108, 247, 0.12);
}

.retake:disabled {
  opacity: 0.6;
  cursor: wait;
}

.upload-empty {
  display: grid;
  justify-items: center;
  gap: 6px;
  width: 100%;
  margin-bottom: 12px;
  padding: 24px 18px;
  border: 1.5px dashed rgba(74, 108, 247, 0.35);
  border-radius: 12px;
  background: rgba(74, 108, 247, 0.03);
  font: inherit;
  cursor: pointer;
  transition:
    background 0.15s ease,
    border-color 0.15s ease;
}

.upload-empty:hover:not(:disabled) {
  border-color: rgba(74, 108, 247, 0.55);
  background: rgba(74, 108, 247, 0.07);
}

.upload-empty:disabled {
  cursor: wait;
  opacity: 0.8;
}

.upload-icon {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: rgba(74, 108, 247, 0.1);
  color: #4a6cf7;
}

.upload-icon svg {
  width: 20px;
  height: 20px;
}

.upload-title {
  font-size: 12.5px;
  font-weight: 600;
  color: #4a6cf7;
}

.upload-hint {
  font-size: 10.5px;
  color: #8b93a7;
}

.file-input {
  display: none;
}

.capture-error {
  margin: 0 0 12px;
  padding: 8px 10px;
  border-radius: 8px;
  background: rgba(239, 68, 68, 0.07);
  font-size: 11px;
  line-height: 1.6;
  color: #c0392b;
}

.field + .field {
  margin-top: 13px;
}

.field-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 7px;
  font-size: 11.5px;
  font-weight: 600;
  color: #4a5266;
}

.add-link {
  padding: 0;
  border: 0;
  background: none;
  font-size: 10.5px;
  color: #4a6cf7;
  cursor: pointer;
}

.add-link:disabled {
  color: #c3c9d4;
  cursor: not-allowed;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chip {
  padding: 6px 10px;
  border: 1px solid rgba(43, 50, 66, 0.1);
  border-radius: 999px;
  background: #fff;
  font-size: 11.5px;
  color: #4a5266;
  cursor: pointer;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.chip:hover {
  background: rgba(43, 50, 66, 0.04);
}

.chip.on {
  border-color: rgba(74, 108, 247, 0.45);
  background: rgba(74, 108, 247, 0.09);
  color: #4a6cf7;
  font-weight: 600;
}

.no-chapters {
  margin: 0;
  font-size: 11px;
  color: #a3aab9;
}

.create-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  padding: 8px;
  border-radius: 9px;
  background: rgba(74, 108, 247, 0.05);
}

.create-row input {
  flex: 1;
  min-width: 150px;
  padding: 6px 8px;
  border: 1px solid rgba(43, 50, 66, 0.12);
  border-radius: 7px;
  outline: 0;
  background: #fff;
  font: inherit;
  font-size: 11.5px;
  color: #2b3242;
}

.create-row input:focus {
  border-color: #4a6cf7;
  box-shadow: 0 0 0 2px rgba(74, 108, 247, 0.1);
}

.mini {
  padding: 5px 10px;
  border-radius: 7px;
  font-size: 10.5px;
  cursor: pointer;
}

.mini.primary {
  border: 0;
  background: #4a6cf7;
  color: #fff;
  font-weight: 600;
}

.mini.ghost {
  border: 1px solid rgba(43, 50, 66, 0.12);
  background: #fff;
  color: #6b7387;
}

.error {
  flex-basis: 100%;
  margin: 0;
  font-size: 10px;
  color: #d95454;
}

.foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 14px;
  border-top: 1px solid rgba(43, 50, 66, 0.07);
  background: rgba(255, 255, 255, 0.6);
}

.target {
  min-width: 0;
  overflow: hidden;
  font-size: 11px;
  color: #8b93a7;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.target b {
  color: #2b3242;
  font-weight: 600;
}

.actions {
  display: flex;
  flex: none;
  gap: 8px;
}

.ghost,
.primary,
.manual,
.shot {
  padding: 7px 14px;
  border-radius: 10px;
  font-size: 12px;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s ease;
}

.shot {
  padding: 7px 12px;
  border: 1px solid rgba(43, 50, 66, 0.12);
  background: #fff;
  color: #4a5266;
}

.shot:hover:not(:disabled) {
  background: rgba(43, 50, 66, 0.05);
}

.shot:disabled {
  opacity: 0.5;
  cursor: wait;
}

.manual {
  padding: 7px 12px;
  border: 1px solid rgba(74, 108, 247, 0.35);
  background: rgba(74, 108, 247, 0.06);
  color: #4a6cf7;
  font-weight: 600;
}

.manual:hover:not(:disabled) {
  background: rgba(74, 108, 247, 0.12);
}

.manual:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.ghost {
  border: 1px solid rgba(43, 50, 66, 0.12);
  background: #fff;
  color: #4a5266;
}

.ghost:hover {
  background: rgba(43, 50, 66, 0.05);
}

.primary {
  border: 0;
  background: #4a6cf7;
  color: #fff;
  font-weight: 600;
  box-shadow: 0 6px 16px rgba(74, 108, 247, 0.28);
}

.primary:hover:not(:disabled) {
  background: #3b5bee;
}

.primary:active:not(:disabled),
.ghost:active,
.manual:active:not(:disabled),
.shot:active:not(:disabled) {
  transform: scale(0.97);
}

.primary:disabled {
  background: rgba(43, 50, 66, 0.12);
  color: rgba(255, 255, 255, 0.85);
  cursor: not-allowed;
  box-shadow: none;
}

.picker-enter-active,
.picker-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.picker-enter-from,
.picker-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.97);
}
</style>

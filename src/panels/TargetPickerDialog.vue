<script setup lang="ts">
import {
  computed,
  nextTick,
  onBeforeUnmount,
  ref,
  watch,
  type Ref,
} from "vue";
import type { Subject } from "../data/mock";
import {
  addChapter,
  addSubject,
  chaptersOf,
  subjectStore,
} from "../data/store";

const props = withDefaults(
  defineProps<{
    open: boolean;
    preview?: string | null;
    label?: string;
    defaultSubject: Subject;
    capturing?: boolean;
    captureError?: string;
  }>(),
  { preview: null, label: "", capturing: false, captureError: "" },
);

const emit = defineEmits<{
  cancel: [];
  capture: [];
  confirm: [target: { subject: string; chapter: string }];
}>();

const selectedSubject = ref("");
const selectedChapter = ref("");
const card = ref<HTMLElement>();

const creatingSubject = ref(false);
const newSubject = ref("");
const subjectError = ref("");
const subjectInput = ref<HTMLInputElement>();

const creatingChapter = ref(false);
const newChapter = ref("");
const chapterError = ref("");
const chapterInput = ref<HTMLInputElement>();

const chapters = computed(() => chaptersOf(selectedSubject.value));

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

function reset() {
  const fallback =
    subjectStore.list.find((s) => s.id === props.defaultSubject) ??
    subjectStore.list[0];
  selectedSubject.value = fallback?.id ?? "";
  selectedChapter.value = fallback?.chapters[0] ?? "";
  creatingSubject.value = false;
  creatingChapter.value = !selectedChapter.value;
  newSubject.value = "";
  newChapter.value = "";
  subjectError.value = "";
  chapterError.value = "";
}

function selectSubject(id: string) {
  selectedSubject.value = id;
  selectedChapter.value = chaptersOf(id)[0] ?? "";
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

function createSubject() {
  const result = addSubject(newSubject.value, "📚");
  if (!result.ok) {
    subjectError.value = result.error;
    return;
  }
  const id = newSubject.value.trim();
  creatingSubject.value = false;
  selectSubject(id);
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

function createChapter() {
  const result = addChapter(selectedSubject.value, newChapter.value);
  if (!result.ok) {
    chapterError.value = result.error;
    return;
  }
  selectedChapter.value = newChapter.value.trim();
  creatingChapter.value = false;
  newChapter.value = "";
}

function confirm() {
  if (!selectedSubject.value || !selectedChapter.value) return;
  emit("confirm", {
    subject: selectedSubject.value,
    chapter: selectedChapter.value,
  });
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
      focusCard();
      window.addEventListener("keydown", onKeydown, true);
    } else {
      window.removeEventListener("keydown", onKeydown, true);
    }
  },
  { immediate: true },
);

onBeforeUnmount(() => window.removeEventListener("keydown", onKeydown, true));
</script>

<template>
  <Transition name="picker">
    <div v-if="open" class="picker-overlay" @pointerdown.self="cancel">
      <section
        ref="card"
        class="picker"
        tabindex="-1"
        @pointerdown.stop
        @pointerup.stop
      >
        <header class="head">
          <div class="icon">🗂️</div>
          <div class="titles">
            <div class="title">添加题目</div>
            <div class="sub">截图或拖入图片后，选择科目和章节</div>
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
                @click="emit('capture')"
              >
                {{ capturing ? "正在截图…" : "📷 重新截图" }}
              </button>
            </div>
          </div>
          <div v-else class="capture-empty">
            <button
              type="button"
              class="capture-btn"
              :disabled="capturing"
              @click="emit('capture')"
            >
              <span class="capture-icon">{{ capturing ? "⏳" : "📷" }}</span>
              <span>{{ capturing ? "正在打开截图…" : "点击截图" }}</span>
            </button>
            <p>也可以直接把题目图片拖到桌宠身上</p>
          </div>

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
                <span class="chip-icon">{{ s.icon }}</span>{{ s.id }}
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
                :key="c"
                type="button"
                class="chip"
                :class="{ on: c === selectedChapter }"
                @click="selectedChapter = c"
              >
                {{ c }}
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
            已选：<b>{{ selectedSubject || "—" }}</b> /
            <b>{{ selectedChapter || "—" }}</b>
          </div>
          <div class="actions">
            <button type="button" class="ghost" @click="cancel">取消</button>
            <button
              type="button"
              class="primary"
              :disabled="
                !preview ||
                !selectedSubject ||
                !selectedChapter ||
                capturing
              "
              @click="confirm"
            >
              开始识别
            </button>
          </div>
        </footer>
      </section>
    </div>
  </Transition>
</template>

<style scoped>
.picker-overlay {
  position: fixed;
  inset: 0;
  z-index: 90;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(23, 32, 52, 0.3);
  backdrop-filter: blur(3px);
}

.picker {
  display: flex;
  flex-direction: column;
  width: min(520px, 100%);
  max-height: calc(100vh - 40px);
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

.capture-empty {
  margin-bottom: 12px;
  padding: 16px;
  border: 1.5px dashed rgba(74, 108, 247, 0.35);
  border-radius: 12px;
  background: rgba(74, 108, 247, 0.03);
  text-align: center;
}

.capture-btn {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 10px 24px;
  border: 0;
  border-radius: 10px;
  background: #4a6cf7;
  color: #fff;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  box-shadow: 0 6px 16px rgba(74, 108, 247, 0.25);
  transition: background 0.15s ease, transform 0.15s ease;
}

.capture-btn:hover:not(:disabled) {
  background: #3b5bee;
}

.capture-btn:active:not(:disabled) {
  transform: scale(0.97);
}

.capture-btn:disabled {
  background: rgba(43, 50, 66, 0.12);
  color: rgba(255, 255, 255, 0.85);
  box-shadow: none;
  cursor: wait;
}

.capture-icon {
  font-size: 22px;
  line-height: 1;
}

.capture-empty p {
  margin: 8px 0 0;
  font-size: 10.5px;
  color: #a3aab9;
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

.chip-icon {
  margin-right: 4px;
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
.primary {
  padding: 7px 14px;
  border-radius: 10px;
  font-size: 12px;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s ease;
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
.ghost:active {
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
  transition: opacity 0.2s ease;
}

.picker-enter-active .picker,
.picker-leave-active .picker {
  transition: opacity 0.2s ease, transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.picker-enter-from,
.picker-leave-to {
  opacity: 0;
}

.picker-enter-from .picker,
.picker-leave-to .picker {
  opacity: 0;
  transform: translateY(12px) scale(0.97);
}
</style>

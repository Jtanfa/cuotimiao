<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import FloatingPanel from "../ui/FloatingPanel.vue";
import ProgressBadge from "./ProgressBadge.vue";
import MistakeSummary from "./MistakeSummary.vue";
import MistakeDetail from "./MistakeDetail.vue";
import {
  addChapter,
  chaptersOf,
  markUnderstood,
  progressOf,
  subjectStore,
  updateMistakeSummary,
} from "../data/store";
import type { Mistake, Subject } from "../data/mock";
import { formatMistakeDate } from "../data/time";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  subject: Subject;
  mistakes: Mistake[];
}>();

const emit = defineEmits<{ close: []; subject: [subject: Subject] }>();

const chapterFilter = ref("全部");
const selected = ref<Mistake | null>(null);
const addingChapter = ref(false);
const newChapter = ref("");
const chapterError = ref("");

const subjectOpen = ref(false);
const subjectRoot = ref<HTMLElement>();

const chapters = computed(() => chaptersOf(props.subject));

const chapterOptions = computed(() =>
  chapters.value.map((name) => ({
    name,
    count: props.mistakes.filter((m) => m.chapter === name).length,
  })),
);

const visibleMistakes = computed(() =>
  chapterFilter.value === "全部"
    ? props.mistakes
    : props.mistakes.filter((m) => m.chapter === chapterFilter.value),
);

const subtitle = computed(() => {
  if (selected.value) {
    return `${selected.value.chapter} · ${selected.value.topic}`;
  }
  return chapterFilter.value === "全部"
    ? `共 ${props.mistakes.length} 道 · 按章节整理`
    : `${chapterFilter.value} · ${visibleMistakes.value.length} 道`;
});

function openDetail(m: Mistake) {
  selected.value = m;
  void nextTick(() => {
    document
      .querySelector(".float-panel .body")
      ?.scrollTo({ top: 0, behavior: "auto" });
  });
}

function selectChapter(name: string) {
  chapterFilter.value = name;
}

function toggleSubject() {
  subjectOpen.value = !subjectOpen.value;
}

function chooseSubject(id: Subject) {
  subjectOpen.value = false;
  if (id !== props.subject) emit("subject", id);
}

function onDocPointerDown(e: PointerEvent) {
  if (!subjectOpen.value) return;
  if (subjectRoot.value && !subjectRoot.value.contains(e.target as Node)) {
    subjectOpen.value = false;
  }
}

watch(subjectOpen, (open) => {
  if (open) document.addEventListener("pointerdown", onDocPointerDown, true);
  else document.removeEventListener("pointerdown", onDocPointerDown, true);
});

onBeforeUnmount(() =>
  document.removeEventListener("pointerdown", onDocPointerDown, true),
);

function startAddChapter() {
  addingChapter.value = true;
  newChapter.value = "";
  chapterError.value = "";
}

function cancelAddChapter() {
  addingChapter.value = false;
  chapterError.value = "";
}

function submitChapter() {
  const result = addChapter(props.subject, newChapter.value);
  if (!result.ok) {
    chapterError.value = result.error;
    return;
  }
  const name = newChapter.value.trim();
  chapterFilter.value = name;
  addingChapter.value = false;
  newChapter.value = "";
}

watch(
  () => props.subject,
  () => {
    chapterFilter.value = "全部";
    selected.value = null;
    addingChapter.value = false;
    chapterError.value = "";
    subjectOpen.value = false;
  },
  { flush: "sync" },
);

watch(
  () => props.open,
  (open) => {
    if (!open) {
      subjectOpen.value = false;
      selected.value = null;
    }
  },
);
</script>

<template>
  <FloatingPanel
    :open="props.open"
    :anchor="props.anchor"
    :title="`${subject}错题本`"
    :subtitle="subtitle"
    icon="📒"
    tone="blue"
    :width="430"
    :height="624"
    @close="emit('close')"
  >
    <template #actions>
      <div ref="subjectRoot" class="subject-wrap">
        <button
          type="button"
          class="subject-chip"
          :class="{ on: subjectOpen }"
          title="切换科目"
          @click="toggleSubject"
        >
          {{ subject }}
          <span class="chev" :class="{ up: subjectOpen }">▾</span>
        </button>

        <Transition name="subject-menu">
          <div v-if="subjectOpen" class="subject-menu">
            <button
              v-for="s in subjectStore.list"
              :key="s.id"
              type="button"
              class="subject-item"
              :class="{ current: s.id === subject }"
              @click="chooseSubject(s.id)"
            >
              <span class="name">{{ s.id }}</span>
              <span v-if="s.id === subject" class="check">✓</span>
            </button>
          </div>
        </Transition>
      </div>
    </template>

    <MistakeDetail
      v-if="selected"
      :mistake="selected"
      :understood="selected.understood"
      :level="progressOf(selected)"
      tone="blue"
      @back="selected = null"
      @save="updateMistakeSummary(selected.id, $event)"
      @understood="markUnderstood(selected.id)"
    />

    <template v-else>
      <div class="chapter-bar">
        <button
          type="button"
          class="chapter-chip"
          :class="{ on: chapterFilter === '全部' }"
          @click="selectChapter('全部')"
        >
          全部 <em>{{ mistakes.length }}</em>
        </button>
        <button
          v-for="c in chapterOptions"
          :key="c.name"
          type="button"
          class="chapter-chip"
          :class="{ on: chapterFilter === c.name }"
          @click="selectChapter(c.name)"
        >
          {{ c.name }} <em>{{ c.count }}</em>
        </button>
        <button type="button" class="chapter-chip add" @click="startAddChapter">
          ＋ 章节
        </button>
      </div>

      <Transition name="chapter-form">
        <div v-if="addingChapter" class="chapter-form">
          <input
            v-model="newChapter"
            type="text"
            maxlength="12"
            placeholder="新章节名称，如 圆锥曲线"
            @keydown.enter.prevent="submitChapter"
            @keydown.esc.prevent.stop="cancelAddChapter"
          />
          <button type="button" class="mini primary" @click="submitChapter">
            添加
          </button>
          <button type="button" class="mini ghost" @click="cancelAddChapter">
            取消
          </button>
          <p v-if="chapterError" class="chapter-error">{{ chapterError }}</p>
        </div>
      </Transition>

      <div v-if="visibleMistakes.length === 0" class="empty">
        <div class="empty-emoji">{{ mistakes.length === 0 ? "🍃" : "📂" }}</div>
        <p class="empty-title">
          {{
            mistakes.length === 0
              ? "这个科目还没有错题"
              : `「${chapterFilter}」还没有错题`
          }}
        </p>
        <p class="empty-sub">
          {{
            mistakes.length === 0
              ? "把题目图片拖到喵身上，就能录进来啦。"
              : "上传题目时选择这个章节，就会出现在这里。"
          }}
        </p>
      </div>

      <div v-else class="list">
        <article v-for="m in visibleMistakes" :key="m.id" class="card">
          <div class="card-head">
            <div class="card-title">
              <span class="chapter-tag">{{ m.chapter }}</span>
              <span class="topic">{{ m.topic }}</span>
              <span class="date">{{ formatMistakeDate(m.createdAt) }}</span>
            </div>
            <ProgressBadge :level="progressOf(m)" />
          </div>

          <p class="stem">{{ m.stem }}</p>

          <div class="answer wrong">
            <span class="answer-label">我的答案</span>
            <span class="answer-text">{{ m.myAnswer }}</span>
          </div>
          <div class="answer right">
            <span class="answer-label">正确答案</span>
            <span class="answer-text">{{ m.correctAnswer }}</span>
          </div>

          <MistakeSummary
            :key="m.id"
            :items="m.summary"
            :created-at="m.createdAt"
            :updated-at="m.summaryUpdatedAt"
            :understood="m.understood"
            tone="blue"
            @save="updateMistakeSummary(m.id, $event)"
            @understood="markUnderstood(m.id)"
          />

          <div class="card-foot">
            <button type="button" class="detail-link" @click="openDetail(m)">
              查看详情 →
            </button>
          </div>
        </article>
      </div>
    </template>
  </FloatingPanel>
</template>

<style scoped>
.subject-wrap {
  position: relative;
  flex: none;
}

.subject-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border: 0;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
  cursor: pointer;
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.subject-chip:hover,
.subject-chip.on {
  background: rgba(74, 108, 247, 0.17);
}

.chev {
  margin-left: -1px;
  font-size: 8px;
  color: #7f96e8;
  transition: transform 0.18s ease;
}

.chev.up {
  transform: rotate(180deg);
}

.subject-menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: 8;
  width: 168px;
  max-height: 232px;
  overflow-y: auto;
  padding: 5px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.98);
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 16px 36px rgba(23, 32, 52, 0.18);
  backdrop-filter: blur(16px);
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.16) transparent;
}

.subject-menu::-webkit-scrollbar {
  width: 5px;
}

.subject-menu::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.14);
}

.subject-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 6px 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  font-size: 11.5px;
  color: #3a4256;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease;
}

.subject-item:hover {
  background: rgba(43, 50, 66, 0.06);
}

.subject-item.current {
  background: rgba(74, 108, 247, 0.09);
  color: #4a6cf7;
  font-weight: 600;
}

.subject-item .name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.check {
  margin-left: auto;
  font-size: 10.5px;
}

.subject-menu-enter-active,
.subject-menu-leave-active {
  transition:
    opacity 0.15s ease,
    transform 0.18s ease;
}

.subject-menu-enter-from,
.subject-menu-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.97);
}

.chapter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-bottom: 10px;
}

.chapter-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 9px;
  border: 1px solid rgba(43, 50, 66, 0.1);
  border-radius: 999px;
  background: #fff;
  font-size: 11px;
  color: #5a6377;
  cursor: pointer;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.chapter-chip em {
  font-style: normal;
  font-size: 9.5px;
  color: #a3aab9;
}

.chapter-chip:hover {
  background: rgba(43, 50, 66, 0.04);
}

.chapter-chip.on {
  border-color: rgba(74, 108, 247, 0.4);
  background: rgba(74, 108, 247, 0.08);
  color: #4a6cf7;
  font-weight: 600;
}

.chapter-chip.on em {
  color: #4a6cf7;
}

.chapter-chip.add {
  border-style: dashed;
  border-color: rgba(74, 108, 247, 0.35);
  background: rgba(74, 108, 247, 0.04);
  color: #4a6cf7;
}

.chapter-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-bottom: 10px;
  padding: 8px;
  border-radius: 10px;
  border: 1px solid rgba(74, 108, 247, 0.12);
  background: rgba(74, 108, 247, 0.04);
}

.chapter-form input {
  flex: 1;
  min-width: 140px;
  padding: 6px 8px;
  border: 1px solid rgba(43, 50, 66, 0.12);
  border-radius: 7px;
  outline: 0;
  background: #fff;
  font: inherit;
  font-size: 11.5px;
  color: #2b3242;
}

.chapter-form input:focus {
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

.chapter-error {
  flex-basis: 100%;
  margin: 0;
  font-size: 10px;
  color: #d95454;
}

.chapter-form-enter-active,
.chapter-form-leave-active {
  transition: opacity 0.16s ease, transform 0.18s ease;
}

.chapter-form-enter-from,
.chapter-form-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

.list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.card {
  padding: 12px 13px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 2px 8px rgba(23, 32, 52, 0.05);
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.card-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.chapter-tag {
  flex: none;
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.09);
}

.topic {
  font-size: 12.5px;
  font-weight: 650;
  color: #2b3242;
}

.date {
  flex: none;
  font-size: 10.5px;
  color: #a3aab9;
}

.stem {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin: 9px 0 10px;
  font-size: 12.5px;
  line-height: 1.7;
  color: #3c4459;
  word-break: break-word;
}

.answer {
  display: flex;
  gap: 8px;
  margin-top: 6px;
  padding: 7px 9px;
  border-radius: 9px;
  font-size: 11.5px;
  line-height: 1.6;
}

.answer.wrong {
  background: rgba(239, 68, 68, 0.06);
}

.answer.right {
  background: rgba(34, 197, 94, 0.07);
}

.answer-label {
  flex: none;
  width: 52px;
  font-weight: 600;
}

.answer.wrong .answer-label {
  color: #d95454;
}

.answer.right .answer-label {
  color: #199a58;
}

.answer-text {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 1;
  overflow: hidden;
  min-width: 0;
  color: #4a5266;
  word-break: break-word;
}

.card-foot {
  display: flex;
  justify-content: flex-end;
  margin-top: 8px;
}

.detail-link {
  padding: 3px 9px;
  border: 1px solid rgba(74, 108, 247, 0.26);
  border-radius: 999px;
  background: rgba(74, 108, 247, 0.06);
  font-size: 10px;
  font-weight: 600;
  color: #4a6cf7;
  cursor: pointer;
  transition: background 0.15s ease;
}

.detail-link:hover {
  background: rgba(74, 108, 247, 0.13);
}

.empty {
  padding: 60px 12px 20px;
  text-align: center;
}

.empty-emoji {
  font-size: 34px;
}

.empty-title {
  margin: 12px 0 6px;
  font-size: 13.5px;
  font-weight: 600;
}

.empty-sub {
  margin: 0;
  font-size: 12px;
  color: #8b93a7;
}

</style>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import FloatingPanel from "../ui/FloatingPanel.vue";
import ProgressBadge from "./ProgressBadge.vue";
import MistakeSummary from "./MistakeSummary.vue";
import MistakeDetail from "./MistakeDetail.vue";
import MistakeAnswers from "./MistakeAnswers.vue";
import SubjectPicker from "./SubjectPicker.vue";
import TimeFilter from "./TimeFilter.vue";
import {
  addChapter,
  chaptersOf,
  markUnderstood,
  progressOf,
  removeMistake,
  subjectNameOf,
  updateMistakeSummary,
} from "../data/store";
import type { ChapterInfo, Mistake, SubjectId } from "../data/types";
import { formatMistakeDate } from "../data/time";
import {
  formatRangeBounds,
  inDateRange,
  type PanelFilterRequest,
} from "../data/dateRange";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  subject: SubjectId;
  mistakes: Mistake[];
  /** 打开页面 / 从数据分析跳转时指定的筛选条件 */
  filterRequest: PanelFilterRequest;
  /** 所有浮窗共享的位置（叠加显示） */
  dock?: { x: number; y: number } | null;
}>();

const emit = defineEmits<{
  close: [];
  subject: [subject: SubjectId];
  move: [pos: { x: number; y: number }];
}>();

const chapterFilter = ref(0);
const rangeStart = ref("");
const rangeEnd = ref("");
/** 详情页只保存 ID，内容从最新列表派生，保存摘要 / 归档后仍能实时刷新 */
const selectedId = ref<number | null>(null);
const addingChapter = ref(false);
const newChapter = ref("");
const chapterError = ref("");
/** 正在二次确认删除的错题 ID */
const confirmingDeleteId = ref<number | null>(null);
const deleteError = ref("");

const selected = computed<Mistake | null>(
  () => props.mistakes.find((item) => item.id === selectedId.value) ?? null,
);

const subjectName = computed(() => subjectNameOf(props.subject));
const chapters = computed<ChapterInfo[]>(() => chaptersOf(props.subject));

/** 已掌握的题只归归档，错题本只留还在巩固的题 */
const activeMistakes = computed(() =>
  props.mistakes.filter((m) => !m.understood),
);

/** 面板内按「录入时间」筛选 */
const timeFiltered = computed(() =>
  activeMistakes.value.filter((m) =>
    inDateRange(m.createdAt, rangeStart.value, rangeEnd.value),
  ),
);

const chapterOptions = computed(() =>
  chapters.value.map((chapter) => ({
    id: chapter.id,
    name: chapter.name,
    count: timeFiltered.value.filter((m) => m.chapterId === chapter.id).length,
  })),
);

const chapterName = computed(
  () => chapters.value.find((c) => c.id === chapterFilter.value)?.name ?? "",
);

const visibleMistakes = computed(() =>
  chapterFilter.value === 0
    ? timeFiltered.value
    : timeFiltered.value.filter((m) => m.chapterId === chapterFilter.value),
);

const rangeText = computed(() =>
  formatRangeBounds(rangeStart.value, rangeEnd.value),
);

const subtitle = computed(() => {
  if (selected.value) {
    return `${selected.value.chapter} · ${selected.value.topic}`;
  }
  const scope =
    chapterFilter.value === 0
      ? `共 ${timeFiltered.value.length} 道`
      : `${chapterName.value} · ${visibleMistakes.value.length} 道`;
  return rangeText.value ? `${scope} · ${rangeText.value}` : `${scope} · 按章节整理`;
});

/** 当前章节里的题是不是已经全部掌握（章节本身没有题时不算） */
const chapterMastered = computed(() => {
  if (chapterFilter.value === 0) return false;
  const list = props.mistakes.filter(
    (m) => m.chapterId === chapterFilter.value,
  );
  return list.length > 0 && list.every((m) => m.understood);
});

const emptyTitle = computed(() => {
  if (props.mistakes.length === 0) return "这个科目还没有错题";
  if (chapterMastered.value) {
    return `「${chapterName.value}」的错题都掌握啦`;
  }
  if (activeMistakes.value.length === 0) return "这个科目的错题都掌握啦";
  if (rangeText.value) {
    return chapterFilter.value === 0
      ? "这段时间还没有错题"
      : `「${chapterName.value}」在这段时间还没有错题`;
  }
  return `「${chapterName.value}」还没有错题`;
});

const emptySub = computed(() => {
  if (props.mistakes.length === 0) {
    return "点桌宠菜单里的「录入」，就能把题目加进来啦。";
  }
  if (chapterMastered.value || activeMistakes.value.length === 0) {
    return "已掌握的题目都在「归档」里，可以随时回去看看。";
  }
  if (rangeText.value) {
    return "换个时间范围看看，或清空日期筛选。";
  }
  return "上传题目时选择这个章节，就会出现在这里。";
});

function openDetail(m: Mistake) {
  selectedId.value = m.id;
  void nextTick(() => {
    document
      .querySelector(".float-panel .body")
      ?.scrollTo({ top: 0, behavior: "auto" });
  });
}

/** 只有焦点在卡片本身时才用键盘进入详情，避免摘要里的按钮误触 */
function onCardKeydown(e: KeyboardEvent, m: Mistake) {
  if (e.target !== e.currentTarget) return;
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    openDetail(m);
  }
}

function selectChapter(id: number) {
  chapterFilter.value = id;
}

/** 点「我明白啦」后题目会离开错题本，稍等片刻自动回到重新加载后的列表 */
let closeDetailTimer: number | undefined;

async function onDetailUnderstood(id: number) {
  const ok = await markUnderstood(id);
  if (!ok) return;
  window.clearTimeout(closeDetailTimer);
  closeDetailTimer = window.setTimeout(() => {
    if (selectedId.value === id) selectedId.value = null;
  }, 450);
}

onBeforeUnmount(() => window.clearTimeout(closeDetailTimer));

function askDelete(m: Mistake) {
  confirmingDeleteId.value = m.id;
  deleteError.value = "";
}

function cancelDelete() {
  confirmingDeleteId.value = null;
  deleteError.value = "";
}

async function confirmDelete(m: Mistake) {
  const ok = await removeMistake(m.id);
  if (!ok) {
    deleteError.value = "删除失败，请稍后再试";
    return;
  }
  if (selectedId.value === m.id) selectedId.value = null;
  confirmingDeleteId.value = null;
  deleteError.value = "";
}

function chooseSubject(id: SubjectId) {
  if (id === props.subject) return;
  // 页面内切换科目只重置章节，时间和桌宠脚下的学科都不受影响
  chapterFilter.value = 0;
  selectedId.value = null;
  addingChapter.value = false;
  chapterError.value = "";
  confirmingDeleteId.value = null;
  deleteError.value = "";
  emit("subject", id);
}

/** 详情页的关闭按钮只退回列表，不收起整个面板 */
function onPanelClose() {
  if (selected.value) {
    selectedId.value = null;
    return;
  }
  emit("close");
}

function startAddChapter() {
  addingChapter.value = true;
  newChapter.value = "";
  chapterError.value = "";
}

function cancelAddChapter() {
  addingChapter.value = false;
  chapterError.value = "";
}

async function submitChapter() {
  const result = await addChapter(props.subject, newChapter.value);
  if (!result.ok) {
    chapterError.value = result.error;
    return;
  }
  chapterFilter.value = result.chapter.id;
  addingChapter.value = false;
  newChapter.value = "";
}

watch(
  () => props.filterRequest.nonce,
  () => {
    const request = props.filterRequest;
    chapterFilter.value = request.chapterId ?? 0;
    rangeStart.value = request.range?.start ?? "";
    rangeEnd.value = request.range?.end ?? "";
    selectedId.value = request.detailId ?? null;
    addingChapter.value = false;
    chapterError.value = "";
    confirmingDeleteId.value = null;
    deleteError.value = "";
  },
  { immediate: true },
);

watch(
  () => props.open,
  (open) => {
    if (!open) {
      selectedId.value = null;
      confirmingDeleteId.value = null;
      deleteError.value = "";
    }
  },
);
</script>

<template>
  <FloatingPanel
    :open="props.open"
    :anchor="props.anchor"
    :dock="props.dock ?? null"
    :title="`${subjectName}错题本`"
    :subtitle="subtitle"
    icon="📒"
    tone="blue"
    :width="430"
    :height="624"
    :headless="!!selected"
    @close="onPanelClose"
    @move="emit('move', $event)"
  >
    <template #actions>
      <SubjectPicker
        v-if="!selected"
        :subject="subject"
        @select="chooseSubject"
      />
    </template>

    <Transition name="panel-page" mode="out-in">
      <MistakeDetail
        v-if="selected"
        :key="`detail-${selected.id}`"
        :mistake="selected"
        :understood="selected.understood"
        :level="progressOf(selected)"
        @save="updateMistakeSummary(selected.id, $event)"
        @understood="onDetailUnderstood(selected.id)"
      />

      <div v-else key="list" class="page-list">
      <div class="chapter-bar">
        <button
          type="button"
          class="chapter-chip"
          :class="{ on: chapterFilter === 0 }"
          @click="selectChapter(0)"
        >
          全部 <em>{{ timeFiltered.length }}</em>
        </button>
        <button
          v-for="c in chapterOptions"
          :key="c.id"
          type="button"
          class="chapter-chip"
          :class="{ on: chapterFilter === c.id }"
          @click="selectChapter(c.id)"
        >
          {{ c.name }} <em>{{ c.count }}</em>
        </button>
        <button type="button" class="chapter-chip add" @click="startAddChapter">
          ＋ 章节
        </button>
      </div>

      <TimeFilter
        v-model:start="rangeStart"
        v-model:end="rangeEnd"
        basis-label="录入时间"
      />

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
        <p class="empty-title">{{ emptyTitle }}</p>
        <p class="empty-sub">{{ emptySub }}</p>
      </div>

      <div v-else class="list">
        <article
          v-for="m in visibleMistakes"
          :key="m.id"
          class="card"
          role="button"
          tabindex="0"
          :aria-label="`查看「${m.topic}」详情`"
          @click="openDetail(m)"
          @keydown="onCardKeydown($event, m)"
        >
          <div class="card-head">
            <div class="card-title">
              <span class="chapter-tag">{{ m.chapter }}</span>
              <span class="topic">{{ m.topic }}</span>
              <span class="date">{{ formatMistakeDate(m.createdAt) }}</span>
            </div>
            <div class="card-tools">
              <ProgressBadge :level="progressOf(m)" />
              <button
                type="button"
                class="delete-btn"
                title="删除这道错题"
                aria-label="删除这道错题"
                @click.stop="askDelete(m)"
              >
                <svg
                  viewBox="0 0 16 16"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.35"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.6 4.5l.6 8.2h5.6l.6-8.2" />
                </svg>
              </button>
            </div>
          </div>

          <div v-if="confirmingDeleteId === m.id" class="delete-confirm" @click.stop>
            <span>确认删除这道题吗？</span>
            <button type="button" class="mini danger" @click.stop="confirmDelete(m)">
              删除
            </button>
            <button type="button" class="mini ghost" @click.stop="cancelDelete">
              取消
            </button>
          </div>
          <p v-if="deleteError && confirmingDeleteId === m.id" class="delete-error">
            {{ deleteError }}
          </p>

          <p class="stem">{{ m.stem }}</p>

          <MistakeAnswers :mistake="m" compact />

          <div class="summary-wrap" @click.stop>
            <MistakeSummary
              :key="m.id"
              :items="m.summary"
              :created-at="m.createdAt"
              :updated-at="m.summaryUpdatedAt"
              :understood="m.understood"
              @save="updateMistakeSummary(m.id, $event)"
              @understood="markUnderstood(m.id)"
            />
          </div>
        </article>
      </div>
      </div>
    </Transition>
  </FloatingPanel>
</template>

<style scoped>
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
  cursor: pointer;
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.card:hover {
  border-color: rgba(74, 108, 247, 0.28);
  box-shadow: 0 8px 20px rgba(23, 32, 52, 0.1);
  transform: translateY(-1px);
}

.card:focus-visible {
  outline: 2px solid rgba(74, 108, 247, 0.55);
  outline-offset: 2px;
}

.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.card-tools {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: none;
}

.delete-btn {
  width: 24px;
  height: 24px;
  display: grid;
  place-items: center;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: #b0b6c2;
  cursor: pointer;
  opacity: 0.55;
  transition:
    opacity 0.15s ease,
    background 0.15s ease,
    color 0.15s ease;
}

.delete-btn svg {
  width: 14px;
  height: 14px;
}

.card:hover .delete-btn {
  opacity: 1;
}

.delete-btn:hover {
  background: rgba(239, 68, 68, 0.1);
  color: #d95454;
}

.delete-confirm {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 9px;
  padding: 7px 9px;
  border-radius: 9px;
  border: 1px solid rgba(239, 68, 68, 0.18);
  background: rgba(239, 68, 68, 0.06);
  font-size: 10.5px;
  line-height: 1.6;
  color: #b23b3b;
}

.delete-confirm span {
  flex: 1;
  min-width: 140px;
}

.mini.danger {
  border: 0;
  background: #ef4444;
  color: #fff;
  font-weight: 600;
}

.delete-error {
  margin: 6px 0 0;
  font-size: 10px;
  color: #d95454;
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
  color: #4a5266;
  background: rgba(43, 50, 66, 0.07);
}

.topic {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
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

.panel-page-enter-active,
.panel-page-leave-active {
  transition:
    opacity 0.16s ease,
    transform 0.18s ease;
}

.panel-page-enter-from {
  opacity: 0;
  transform: translateY(8px);
}

.panel-page-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

</style>

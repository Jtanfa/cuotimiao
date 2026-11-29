<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from "vue";
import FloatingPanel from "../ui/FloatingPanel.vue";
import ProgressBadge from "./ProgressBadge.vue";
import SubjectPicker from "./SubjectPicker.vue";
import MistakeSummary from "./MistakeSummary.vue";
import MistakeAnswers from "./MistakeAnswers.vue";
import MistakeDetail from "./MistakeDetail.vue";
import {
  addReview,
  chaptersOf,
  createEmptyStats,
  fetchStats,
  markUnderstood,
  progressOf,
  subjectNameOf,
  updateMistakeSummary,
} from "../data/store";
import { WEEK_LABELS, formatMistakeDate } from "../data/time";
import type { ChapterInfo, Mistake, SubjectId, SubjectStat } from "../data/types";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  subject: SubjectId;
  mistakes: Mistake[];
  stats: SubjectStat;
  /** 所有浮窗共享的位置（叠加显示） */
  dock?: { x: number; y: number } | null;
}>();

const emit = defineEmits<{
  close: [];
  subject: [subject: SubjectId];
  move: [pos: { x: number; y: number }];
  jump: [
    payload: { target: "book" | "archive"; chapterId: number; today: boolean },
  ];
}>();

const index = ref(0);
const order = ref<number[]>([]);
const dir = ref<1 | -1>(1);
const chapterFilter = ref(0);
/** 随机复习里打开的单题详情页；只保存 ID，内容从最新列表派生 */
const selectedId = ref<number | null>(null);
const selected = computed<Mistake | null>(
  () => props.mistakes.find((item) => item.id === selectedId.value) ?? null,
);

const subjectName = computed(() => subjectNameOf(props.subject));
const chapters = computed<ChapterInfo[]>(() => chaptersOf(props.subject));
const chapterOptions = computed(() =>
  chapters.value.map((c) => ({
    id: c.id,
    name: c.name,
    count: props.mistakes.filter((m) => m.chapterId === c.id).length,
  })),
);

const filteredMistakes = computed(() =>
  chapterFilter.value === 0
    ? props.mistakes
    : props.mistakes.filter((m) => m.chapterId === chapterFilter.value),
);

/** 已掌握的题归归档，随机复习只抽还在巩固的题 */
const reviewMistakes = computed(() =>
  filteredMistakes.value.filter((m) => !m.understood),
);

const total = computed(() => reviewMistakes.value.length);

/** 章节统计从后端按 chapterId 拉取；全部章节直接用整体统计 */
const chapterStats = ref<SubjectStat | null>(null);

const viewStats = computed<SubjectStat>(() => {
  if (chapterFilter.value === 0) return props.stats;
  return chapterStats.value ?? createEmptyStats(subjectName.value);
});

const chapterName = computed(
  () => chapters.value.find((c) => c.id === chapterFilter.value)?.name ?? "",
);

async function refreshChapterStats() {
  if (!props.open || chapterFilter.value === 0) {
    chapterStats.value = null;
    return;
  }
  try {
    chapterStats.value = await fetchStats(props.subject, chapterFilter.value);
  } catch {
    chapterStats.value = null;
  }
}

/** 章节切换 / 错题变化时刷新章节统计 */
watch(
  () => [props.open, props.subject, chapterFilter.value] as const,
  () => void refreshChapterStats(),
  { immediate: true },
);

watch(
  () =>
    props.mistakes
      .map((m) => `${m.id}:${m.understood}:${m.summary.length}`)
      .join(","),
  () => void refreshChapterStats(),
);

const current = computed<Mistake | undefined>(() => {
  const id = order.value[index.value];
  return reviewMistakes.value.find((m) => m.id === id);
});

/** 随机复习停留 2 秒后记录一次复习，用于近 7 天统计 */
let reviewTimer: number | undefined;

function scheduleReview() {
  window.clearTimeout(reviewTimer);
  const item = current.value;
  if (!props.open || !item) return;
  const id = item.id;
  reviewTimer = window.setTimeout(() => {
    if (!props.open) return;
    void addReview(id, "analysis").then(() => refreshChapterStats());
  }, 2000);
}

watch(() => [props.open, current.value?.id] as const, scheduleReview, {
  immediate: true,
});

const reviewEmptyText = computed(() => {
  const scope =
    chapterFilter.value === 0 ? "这个科目" : `「${chapterName.value}」`;
  if (
    filteredMistakes.value.length > 0 &&
    reviewMistakes.value.length === 0
  ) {
    return `${scope}的错题都掌握啦，去归档里回看吧。`;
  }
  return `${scope}还没有错题可以复习。`;
});

const todayIndex = (new Date().getDay() + 6) % 7;
const weekMax = computed(() => Math.max(1, ...viewStats.value.weekly));

function shuffle() {
  const next = reviewMistakes.value.map((m) => m.id);
  for (let i = next.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [next[i], next[j]] = [next[j], next[i]];
  }
  order.value = next;
  index.value = 0;
  dir.value = 1;
}

/** 题目掌握 / 新录入后，重新同步复习列表，留在当前顺序的下一条 */
watch(
  () => reviewMistakes.value.map((m) => m.id).join("|"),
  () => {
    const ids = reviewMistakes.value.map((m) => m.id);
    order.value = order.value.filter((id) => ids.includes(id));
    for (const id of ids) {
      if (!order.value.includes(id)) order.value.push(id);
    }
    if (index.value >= order.value.length) index.value = 0;
  },
);

function go(step: 1 | -1) {
  if (total.value <= 1) return;
  dir.value = step;
  index.value = (index.value + step + total.value) % total.value;
}

function reshuffle() {
  shuffle();
}

/** 打开随机复习里的单题详情；关闭详情只回到复习卡片 */
function openDetail(m: Mistake) {
  selectedId.value = m.id;
  void nextTick(() => {
    document
      .querySelector(".float-panel .body")
      ?.scrollTo({ top: 0, behavior: "auto" });
  });
}

function onPanelClose() {
  if (selected.value) {
    selectedId.value = null;
    return;
  }
  emit("close");
}

/** 在详情里点「我明白啦」后，稍等片刻回到重新加载后的复习列表 */
let closeDetailTimer: number | undefined;

async function onDetailUnderstood(id: number) {
  const ok = await markUnderstood(id);
  if (!ok) return;
  window.clearTimeout(closeDetailTimer);
  closeDetailTimer = window.setTimeout(() => {
    if (selectedId.value === id) selectedId.value = null;
  }, 450);
}

/** 点统计卡跳到错题本 / 归档，带上当前科目、章节和今日条件 */
function jump(target: "book" | "archive", today: boolean) {
  emit("jump", {
    target,
    chapterId: chapterFilter.value,
    today,
  });
}

function onKeydown(e: KeyboardEvent) {
  if (selected.value) return;
  const target = e.target as HTMLElement | null;
  // 正在编辑摘要（输入框里用方向键移动光标）时不要切换卡片
  if (
    target &&
    (target.tagName === "INPUT" ||
      target.tagName === "TEXTAREA" ||
      target.isContentEditable)
  ) {
    return;
  }
  if (e.key === "ArrowLeft") go(-1);
  else if (e.key === "ArrowRight") go(1);
}

watch(
  () => [props.open, props.subject, props.mistakes, chapterFilter.value] as const,
  ([open]) => {
    if (open) shuffle();
  },
  { immediate: true },
);

watch(
  () => props.subject,
  () => {
    chapterFilter.value = 0;
    selectedId.value = null;
  },
  { flush: "sync" },
);

watch(
  () => props.open,
  (open) => {
    if (open) {
      // 每次从桌宠菜单进入都从「全部章节」开始
      chapterFilter.value = 0;
      selectedId.value = null;
      window.addEventListener("keydown", onKeydown);
    } else {
      selectedId.value = null;
      window.removeEventListener("keydown", onKeydown);
    }
  },
);

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
  window.clearTimeout(closeDetailTimer);
  window.clearTimeout(reviewTimer);
});
</script>

<template>
  <FloatingPanel
    :open="props.open"
    :anchor="props.anchor"
    :dock="props.dock ?? null"
    :title="`${subjectName}错题分析`"
    subtitle="数据概览 · 随机复习"
    icon="📊"
    tone="amber"
    :width="440"
    :height="700"
    :headless="!!selected"
    @close="onPanelClose"
    @move="emit('move', $event)"
  >
    <template #actions>
      <SubjectPicker
        v-if="!selected"
        :subject="subject"
        @select="emit('subject', $event)"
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

      <div v-else key="analysis" class="analysis-page">
        <div class="chapter-bar">
          <button
            type="button"
            class="chapter-chip"
            :class="{ on: chapterFilter === 0 }"
            @click="chapterFilter = 0"
          >
            全部 <em>{{ mistakes.length }}</em>
          </button>
          <button
            v-for="c in chapterOptions"
            :key="c.id"
            type="button"
            class="chapter-chip"
            :class="{ on: chapterFilter === c.id }"
            @click="chapterFilter = c.id"
          >
            {{ c.name }} <em>{{ c.count }}</em>
          </button>
        </div>

        <!-- 数字概览：点击后可跳到对应的错题列表 -->
        <div class="stats">
          <button
            type="button"
            class="stat today"
            title="查看今天录入的错题"
            @click="jump('book', true)"
          >
            <span class="stat-label">今日新增</span>
            <div class="stat-value">
              <b>{{ viewStats.todayNew }}</b><em>道</em>
            </div>
          </button>
          <button
            type="button"
            class="stat total"
            title="查看这个科目 / 章节的全部错题"
            @click="jump('book', false)"
          >
            <span class="stat-label">历史问题数</span>
            <div class="stat-value">
              <b>{{ viewStats.total }}</b><em>道</em>
            </div>
          </button>
          <button
            type="button"
            class="stat week"
            title="查看这个科目 / 章节的已掌握归档"
            @click="jump('archive', false)"
          >
            <span class="stat-label">已掌握</span>
            <div class="stat-value">
              <b>{{ viewStats.mastered ?? 0 }}</b><em>道</em>
            </div>
          </button>
        </div>

        <!-- 周报 -->
        <section class="week-card">
          <div class="section-head">
            <h4>近 7 天复习</h4>
            <span>共 {{ viewStats.weekly.reduce((a, b) => a + b, 0) }} 次</span>
          </div>
          <div class="chart">
            <div
              v-for="(v, i) in viewStats.weekly"
              :key="i"
              class="bar-col"
              :class="{ today: i === todayIndex }"
            >
              <span class="bar-count">{{ v }}</span>
              <div class="bar-track">
                <div
                  class="bar"
                  :style="{ height: `${Math.max(6, (v / weekMax) * 100)}%` }"
                />
              </div>
              <span class="bar-day">{{ WEEK_LABELS[i] }}</span>
            </div>
          </div>
          <p class="note">{{ viewStats.note }}</p>
        </section>

        <!-- 随机复习 -->
        <section class="review">
          <div class="section-head">
            <h4>
              随机复习
              <span v-if="current" class="counter">{{ index + 1 }} / {{ total }}</span>
            </h4>
            <div class="review-tools">
              <button
                type="button"
                class="nav prev"
                title="上一道"
                :disabled="total <= 1"
                @click="go(-1)"
              >
                ‹
              </button>
              <button
                type="button"
                class="nav next"
                title="下一道"
                :disabled="total <= 1"
                @click="go(1)"
              >
                ›
              </button>
              <button type="button" class="shuffle" title="换一批" @click="reshuffle">
                🎲 换一套
              </button>
            </div>
          </div>

          <div v-if="!current" class="review-empty">{{ reviewEmptyText }}</div>

          <div v-else class="review-card">
            <Transition :name="dir === 1 ? 'slide-next' : 'slide-prev'" mode="out-in">
              <article
                :key="current.id"
                class="review-body"
                role="button"
                tabindex="0"
                :aria-label="`查看「${current.topic}」详情`"
                @click="openDetail(current)"
                @keydown.enter.prevent="openDetail(current)"
                @keydown.space.prevent="openDetail(current)"
              >
                <div class="review-meta">
                  <div class="review-tags">
                    <span class="chapter">{{ current.chapter }}</span>
                    <span class="topic">{{ current.topic }}</span>
                    <span class="date">{{ formatMistakeDate(current.createdAt) }}</span>
                  </div>
                  <ProgressBadge :level="progressOf(current)" />
                </div>

                <p class="question">{{ current.stem }}</p>

                <MistakeAnswers :mistake="current" compact />

                <div class="summary-wrap" @click.stop>
                  <MistakeSummary
                    :key="current.id"
                    :items="current.summary"
                    :created-at="current.createdAt"
                    :updated-at="current.summaryUpdatedAt"
                    :understood="current.understood"
                    @save="updateMistakeSummary(current.id, $event)"
                    @understood="markUnderstood(current.id)"
                  />
                </div>
              </article>
            </Transition>
          </div>
        </section>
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

/* 数字概览 */
.stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 9px;
}

.stat {
  position: relative;
  display: block;
  width: 100%;
  padding: 10px 11px;
  border-radius: 13px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.07);
  box-shadow: 0 2px 8px rgba(23, 32, 52, 0.04);
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease,
    transform 0.16s ease;
}

.stat::after {
  content: "›";
  position: absolute;
  top: 7px;
  right: 9px;
  font-size: 13px;
  color: #c3c9d4;
  transition: color 0.16s ease, transform 0.16s ease;
}

.stat:hover {
  border-color: rgba(74, 108, 247, 0.24);
  box-shadow: 0 6px 16px rgba(23, 32, 52, 0.09);
  transform: translateY(-1px);
}

.stat:hover::after {
  color: #4a6cf7;
  transform: translateX(1px);
}

.stat:active {
  transform: translateY(0) scale(0.985);
}

.stat:focus-visible {
  outline: 2px solid rgba(74, 108, 247, 0.5);
  outline-offset: 2px;
}

.stat-label {
  font-size: 10.5px;
  color: #8b93a7;
}

.stat-value {
  display: flex;
  align-items: baseline;
  gap: 2px;
  margin-top: 3px;
}

.stat-value b {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.02em;
}

.stat-value em {
  font-size: 10.5px;
  font-style: normal;
  color: #a3aab9;
}

.stat.today .stat-value b {
  color: #4a6cf7;
}

.stat.total .stat-value b {
  color: #7c5cf7;
}

.stat.week .stat-value b {
  color: #199a58;
}

/* 周报 */
.week-card {
  margin-top: 12px;
  padding: 12px 13px 11px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.07);
  box-shadow: 0 2px 8px rgba(23, 32, 52, 0.04);
}

.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.section-head h4 {
  margin: 0;
  font-size: 12.5px;
  font-weight: 650;
  color: #2b3242;
}

.section-head > span {
  font-size: 10.5px;
  color: #a3aab9;
}

.chart {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 4px;
  margin-top: 10px;
}

.bar-col {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.bar-count {
  font-size: 9.5px;
  color: #a3aab9;
}

.bar-track {
  display: flex;
  align-items: flex-end;
  width: 100%;
  height: 62px;
  border-radius: 6px;
  background: rgba(74, 108, 247, 0.06);
  overflow: hidden;
}

.bar {
  width: 100%;
  border-radius: 6px 6px 3px 3px;
  background: linear-gradient(180deg, #9db6ff, #6d8cfb);
  transition: height 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

.bar-col.today .bar {
  background: linear-gradient(180deg, #ffc46b, #f59e0b);
}

.bar-col.today .bar-count,
.bar-col.today .bar-day {
  color: #b7791f;
  font-weight: 700;
}

.bar-day {
  font-size: 10px;
  color: #8b93a7;
}

.note {
  margin: 10px 0 0;
  padding-top: 9px;
  border-top: 1px dashed rgba(43, 50, 66, 0.1);
  font-size: 11px;
  line-height: 1.65;
  color: #8b93a7;
}

/* 随机复习 */
.review {
  margin-top: 12px;
}

.shuffle {
  padding: 4px 9px;
  border: 1px solid rgba(245, 158, 11, 0.28);
  border-radius: 999px;
  background: rgba(245, 158, 11, 0.08);
  font-size: 10.5px;
  color: #b7791f;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s ease;
}

.shuffle:hover {
  background: rgba(245, 158, 11, 0.16);
}

.shuffle:active {
  transform: scale(0.95);
}

.review-tools {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex: none;
}

.review-card {
  margin-top: 9px;
}

.review-body {
  padding: 12px 13px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 2px 8px rgba(23, 32, 52, 0.05);
  cursor: pointer;
  outline: none;
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.review-body:hover {
  border-color: rgba(74, 108, 247, 0.28);
  box-shadow: 0 8px 20px rgba(23, 32, 52, 0.1);
  transform: translateY(-1px);
}

.review-body:focus-visible {
  outline: 2px solid rgba(74, 108, 247, 0.55);
  outline-offset: 2px;
}

.review-meta {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.review-tags {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.topic {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
}

.chapter {
  flex: none;
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 600;
  color: #4a5266;
  background: rgba(43, 50, 66, 0.07);
}

.date {
  flex: none;
  font-size: 10.5px;
  color: #a3aab9;
}

.counter {
  margin-left: 6px;
  font-size: 10.5px;
  font-weight: 500;
  color: #a3aab9;
}

.question {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin: 9px 0 10px;
  font-size: 12.5px;
  font-weight: 550;
  line-height: 1.7;
  color: #3c4459;
  word-break: break-word;
  transition: color 0.15s ease;
}

.review-body:hover .question {
  color: #3b5bee;
}

.nav {
  width: 22px;
  height: 22px;
  display: grid;
  place-items: center;
  padding-bottom: 2px;
  border: 1px solid rgba(43, 50, 66, 0.1);
  border-radius: 50%;
  background: #fff;
  color: #4a5266;
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  box-shadow: 0 2px 6px rgba(23, 32, 52, 0.1);
  transition: background 0.15s ease, transform 0.15s ease, color 0.15s ease;
}

.nav:hover:not(:disabled) {
  background: #2b3242;
  color: #fff;
}

.nav:active:not(:disabled) {
  transform: scale(0.92);
}

.nav:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.review-empty {
  margin-top: 9px;
  padding: 22px;
  border-radius: 14px;
  border: 1px dashed rgba(43, 50, 66, 0.16);
  font-size: 12px;
  color: #8b93a7;
  text-align: center;
}

/* 卡片切换动画 */
.slide-next-enter-active,
.slide-next-leave-active,
.slide-prev-enter-active,
.slide-prev-leave-active {
  transition: opacity 0.16s ease, transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}

.slide-next-enter-from {
  opacity: 0;
  transform: translateX(18px);
}

.slide-next-leave-to {
  opacity: 0;
  transform: translateX(-18px);
}

.slide-prev-enter-from {
  opacity: 0;
  transform: translateX(-18px);
}

.slide-prev-leave-to {
  opacity: 0;
  transform: translateX(18px);
}

/* 分析页 ↔ 题目详情 */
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

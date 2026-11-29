<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import FloatingPanel from "../ui/FloatingPanel.vue";
import ProgressBadge from "./ProgressBadge.vue";
import MistakeSummary from "./MistakeSummary.vue";
import MistakeDetail from "./MistakeDetail.vue";
import MistakeAnswers from "./MistakeAnswers.vue";
import SubjectPicker from "./SubjectPicker.vue";
import TimeFilter from "./TimeFilter.vue";
import { chapterOf, subjectNameOf, updateMistakeSummary } from "../data/store";
import type { Mistake, SubjectId } from "../data/types";
import { formatMistakeDate } from "../data/time";
import {
  formatRangeBounds,
  inDateRange,
  type PanelFilterRequest,
} from "../data/dateRange";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  /** 归档页自己的学科筛选，和桌宠菜单互不影响 */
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
/** 详情页只保存 ID，内容从最新列表派生，保存摘要后仍能实时刷新 */
const selectedId = ref<number | null>(null);
const selected = computed<Mistake | null>(
  () => props.mistakes.find((item) => item.id === selectedId.value) ?? null,
);

const subjectName = computed(() => subjectNameOf(props.subject));

const archived = computed(() =>
  props.mistakes
    .filter((m) => m.understood && m.subjectId === props.subject)
    .slice()
    .sort((a, b) =>
      (b.understoodAt ?? b.createdAt).localeCompare(
        a.understoodAt ?? a.createdAt,
      ),
    ),
);

/** 归档页按「掌握时间」筛选 */
const timeFiltered = computed(() =>
  archived.value.filter((m) =>
    inDateRange(
      m.understoodAt ?? m.createdAt,
      rangeStart.value,
      rangeEnd.value,
    ),
  ),
);

/** 章节 tab 跟随当前学科，只列出真正有归档题目的章节 */
const chapterOptions = computed(() => {
  const counts = new Map<number, { name: string; count: number }>();
  for (const m of timeFiltered.value) {
    const current = counts.get(m.chapterId);
    if (current) current.count += 1;
    else counts.set(m.chapterId, { name: m.chapter, count: 1 });
  }
  return [...counts.entries()].map(([id, value]) => ({
    id,
    name: value.name,
    count: value.count,
  }));
});

const chapterName = computed(() => {
  if (chapterFilter.value === 0) return "";
  return (
    chapterOptions.value.find((c) => c.id === chapterFilter.value)?.name ??
    chapterOf(props.subject, chapterFilter.value)?.name ??
    ""
  );
});

const visible = computed(() =>
  chapterFilter.value === 0
    ? timeFiltered.value
    : timeFiltered.value.filter((m) => m.chapterId === chapterFilter.value),
);

const rangeText = computed(() =>
  formatRangeBounds(rangeStart.value, rangeEnd.value),
);

const subtitle = computed(() => {
  if (selected.value) {
    return `${selected.value.subject} / ${selected.value.chapter} · ${selected.value.topic}`;
  }
  if (chapterFilter.value === 0) {
    const base = `${subjectName.value} · 共 ${timeFiltered.value.length} 道 · 点过「我明白啦」的题目都在这里`;
    return rangeText.value ? `${base} · ${rangeText.value}` : base;
  }
  const base = `${subjectName.value} · ${chapterName.value} · ${visible.value.length} 道已掌握`;
  return rangeText.value ? `${base} · ${rangeText.value}` : base;
});

const emptyTitle = computed(() => {
  if (archived.value.length === 0) {
    return `「${subjectName.value}」还没有归档的错题`;
  }
  if (rangeText.value) {
    return chapterFilter.value === 0
      ? "这段时间还没有归档的错题"
      : `「${chapterName.value}」在这段时间还没有归档`;
  }
  return `「${chapterName.value}」还没有归档`;
});

const emptySub = computed(() =>
  rangeText.value
    ? "换个时间范围看看，或清空日期筛选。"
    : "在错题本或随机复习里点「我明白啦」，题目就会自动归档到这里。",
);

/** 详情页的关闭按钮只退回列表，不收起整个面板 */
function onPanelClose() {
  if (selected.value) {
    selectedId.value = null;
    return;
  }
  emit("close");
}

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

function chooseSubject(id: SubjectId) {
  if (id === props.subject) return;
  chapterFilter.value = 0;
  selectedId.value = null;
  emit("subject", id);
}

watch(
  () => props.filterRequest.nonce,
  () => {
    const request = props.filterRequest;
    chapterFilter.value = request.chapterId ?? 0;
    rangeStart.value = request.range?.start ?? "";
    rangeEnd.value = request.range?.end ?? "";
    selectedId.value = request.detailId ?? null;
  },
  { immediate: true },
);

watch(
  () => props.open,
  (open) => {
    if (!open) selectedId.value = null;
  },
);
</script>

<template>
  <FloatingPanel
    :open="open"
    :anchor="anchor"
    :dock="dock ?? null"
    title="已掌握归档"
    :subtitle="subtitle"
    icon="🗂️"
    tone="green"
    :width="430"
    :height="640"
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
        :level="3"
        :archived-at="selected.understoodAt ?? selected.createdAt"
        @save="updateMistakeSummary(selected.id, $event)"
      />

      <div v-else key="list" class="page-list">
      <div v-if="chapterOptions.length" class="chapter-bar">
        <button
          type="button"
          class="chapter-chip"
          :class="{ on: chapterFilter === 0 }"
          @click="chapterFilter = 0"
        >
          全部 <em>{{ timeFiltered.length }}</em>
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

      <TimeFilter
        v-model:start="rangeStart"
        v-model:end="rangeEnd"
        basis-label="掌握时间"
      />

      <div v-if="visible.length === 0" class="empty">
        <div class="empty-emoji">🌱</div>
        <p class="empty-title">{{ emptyTitle }}</p>
        <p class="empty-sub">{{ emptySub }}</p>
      </div>

      <div v-else class="list">
        <article
          v-for="m in visible"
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
              <span class="subject-tag">{{ m.subject }}</span>
              <span class="chapter-tag">{{ m.chapter }}</span>
              <span class="topic">{{ m.topic }}</span>
              <span class="date">
                掌握 {{ formatMistakeDate(m.understoodAt ?? m.createdAt) }}
              </span>
            </div>
            <ProgressBadge :level="3" />
          </div>

          <p class="stem">{{ m.stem }}</p>

          <MistakeAnswers :mistake="m" compact />

          <div class="summary-wrap" @click.stop>
            <MistakeSummary
              :key="m.id"
              :items="m.summary"
              :created-at="m.createdAt"
              :updated-at="m.summaryUpdatedAt"
              :understood="true"
              @save="updateMistakeSummary(m.id, $event)"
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

.empty {
  padding: 42px 26px 34px;
  text-align: center;
}

.empty-emoji {
  font-size: 36px;
  line-height: 1;
}

.empty-title {
  margin: 14px 0 6px;
  font-size: 13.5px;
  font-weight: 600;
  color: #2b3242;
}

.empty-sub {
  margin: 0;
  font-size: 12px;
  line-height: 1.75;
  color: #8b93a7;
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

.card-title {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.subject-tag,
.chapter-tag {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}

.subject-tag {
  color: #15803d;
  background: rgba(34, 197, 94, 0.12);
}

.chapter-tag {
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

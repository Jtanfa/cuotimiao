<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import FloatingPanel from "../ui/FloatingPanel.vue";
import ProgressBadge from "./ProgressBadge.vue";
import MistakeSummary from "./MistakeSummary.vue";
import MistakeDetail from "./MistakeDetail.vue";
import { updateMistakeSummary } from "../data/store";
import type { Mistake } from "../data/mock";
import { formatMistakeDateTime } from "../data/time";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  mistakes: Mistake[];
}>();

const emit = defineEmits<{ close: [] }>();

const chapterFilter = ref("全部");
const selected = ref<Mistake | null>(null);

const archived = computed(() =>
  props.mistakes
    .filter((m) => m.understood)
    .slice()
    .sort((a, b) =>
      (b.understoodAt ?? b.createdAt).localeCompare(
        a.understoodAt ?? a.createdAt,
      ),
    ),
);

/** 归档里的章节 tab：跨科目按章节归类，同一章节名合并计数 */
const chapterOptions = computed(() => {
  const counts = new Map<string, number>();
  for (const m of archived.value) {
    counts.set(m.chapter, (counts.get(m.chapter) ?? 0) + 1);
  }
  return [...counts.entries()].map(([name, count]) => ({ name, count }));
});

const visible = computed(() =>
  chapterFilter.value === "全部"
    ? archived.value
    : archived.value.filter((m) => m.chapter === chapterFilter.value),
);

const subtitle = computed(() => {
  if (selected.value) {
    return `${selected.value.subject} / ${selected.value.chapter} · ${selected.value.topic}`;
  }
  if (chapterFilter.value === "全部") {
    return `共 ${archived.value.length} 道 · 点过「我明白啦」的题目都在这里`;
  }
  return `${chapterFilter.value} · ${visible.value.length} 道已掌握`;
});

function openDetail(m: Mistake) {
  selected.value = m;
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

watch(
  () => props.open,
  (open) => {
    if (!open) selected.value = null;
  },
);
</script>

<template>
  <FloatingPanel
    :open="open"
    :anchor="anchor"
    :title="selected ? '题目详情' : '已掌握归档'"
    :subtitle="subtitle"
    :icon="selected ? '📝' : '🗂️'"
    tone="green"
    :width="430"
    :height="640"
    @close="emit('close')"
  >
    <template #actions>
      <span v-if="!selected" class="archive-count" title="归档总数">
        {{ archived.length }}
      </span>
    </template>

    <Transition name="panel-page" mode="out-in">
      <MistakeDetail
        v-if="selected"
        :key="`detail-${selected.id}`"
        :mistake="selected"
        :understood="selected.understood"
        :level="3"
        :archived-at="selected.understoodAt ?? selected.createdAt"
        @back="selected = null"
        @save="updateMistakeSummary(selected.id, $event)"
      />

      <div v-else key="list" class="page-list">
      <div v-if="chapterOptions.length" class="chapter-bar">
        <button
          type="button"
          class="chapter-chip"
          :class="{ on: chapterFilter === '全部' }"
          @click="chapterFilter = '全部'"
        >
          全部章节 <em>{{ archived.length }}</em>
        </button>
        <button
          v-for="c in chapterOptions"
          :key="c.name"
          type="button"
          class="chapter-chip"
          :class="{ on: chapterFilter === c.name }"
          @click="chapterFilter = c.name"
        >
          {{ c.name }} <em>{{ c.count }}</em>
        </button>
      </div>

      <div v-if="visible.length === 0" class="empty">
        <div class="empty-emoji">🌱</div>
        <p class="empty-title">
          {{
            archived.length === 0
              ? "还没有归档的错题"
              : `「${chapterFilter}」还没有归档`
          }}
        </p>
        <p class="empty-sub">
          在错题本或随机复习里点「我明白啦」，题目就会自动归档到这里。
        </p>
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
            </div>
            <ProgressBadge :level="3" />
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

          <div class="archived-at">
            <span>掌握于 {{ formatMistakeDateTime(m.understoodAt ?? m.createdAt) }}</span>
            <span class="tap-hint">点击查看详情 ›</span>
          </div>
        </article>
      </div>
      </div>
    </Transition>
  </FloatingPanel>
</template>

<style scoped>
.archive-count {
  flex: none;
  min-width: 24px;
  padding: 3px 8px;
  border-radius: 999px;
  background: rgba(34, 197, 94, 0.12);
  font-size: 11px;
  font-weight: 650;
  color: #15803d;
  text-align: center;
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
  border-color: rgba(34, 197, 94, 0.4);
  background: rgba(34, 197, 94, 0.09);
  color: #15803d;
  font-weight: 600;
}

.chapter-chip.on em {
  color: #199a58;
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
  padding: 12px 13px 11px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid rgba(34, 197, 94, 0.14);
  box-shadow: 0 2px 8px rgba(23, 32, 52, 0.04);
  cursor: pointer;
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.card:hover {
  border-color: rgba(34, 197, 94, 0.36);
  box-shadow: 0 8px 20px rgba(23, 32, 52, 0.1);
  transform: translateY(-1px);
}

.card:focus-visible {
  outline: 2px solid rgba(34, 197, 94, 0.5);
  outline-offset: 2px;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.card-title {
  display: flex;
  align-items: center;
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

.stem {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin: 9px 0 10px;
  font-size: 13px;
  font-weight: 550;
  line-height: 1.7;
  color: #2b3242;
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

.archived-at {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 8px;
  padding-top: 7px;
  border-top: 1px dashed rgba(43, 50, 66, 0.09);
  font-size: 10px;
  color: #a3aab9;
}

.tap-hint {
  flex: none;
  font-size: 10px;
  font-weight: 600;
  color: #199a58;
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

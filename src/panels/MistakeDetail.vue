<script setup lang="ts">
import ProgressBadge from "./ProgressBadge.vue";
import MistakeSummary from "./MistakeSummary.vue";
import type { Mistake, SummaryItem } from "../data/mock";
import { formatMistakeDate, formatMistakeDateTime } from "../data/time";

const props = withDefaults(
  defineProps<{
    mistake: Mistake;
    understood: boolean;
    level: 1 | 2 | 3;
    /** 归档页显示「掌握于」时间 */
    archivedAt?: string;
    tone?: "blue" | "amber";
  }>(),
  { archivedAt: "", tone: "blue" },
);

const emit = defineEmits<{
  back: [];
  save: [items: SummaryItem[]];
  understood: [];
}>();
</script>

<template>
  <div class="mistake-detail" :class="`tone-${tone}`">
    <button type="button" class="back" @click="emit('back')">
      <span class="arrow">‹</span> 返回列表
    </button>

    <div class="head">
      <div class="tags">
        <span class="subject-tag">{{ mistake.subject }}</span>
        <span class="chapter-tag">{{ mistake.chapter }}</span>
        <span class="topic">{{ mistake.topic }}</span>
      </div>
      <ProgressBadge :level="level" />
    </div>

    <div class="date">
      {{ formatMistakeDate(mistake.createdAt) }} 录入
      <span v-if="archivedAt" class="archived">
        · 掌握于 {{ formatMistakeDateTime(archivedAt) }}
      </span>
    </div>

    <section class="block">
      <h4>题目</h4>
      <p class="stem">{{ mistake.stem }}</p>
    </section>

    <section class="block">
      <h4>答案</h4>
      <div class="answer wrong">
        <span class="answer-label">我的答案</span>
        <span class="answer-text">{{ mistake.myAnswer }}</span>
      </div>
      <div class="answer right">
        <span class="answer-label">正确答案</span>
        <span class="answer-text">{{ mistake.correctAnswer }}</span>
      </div>
    </section>

    <MistakeSummary
      :key="mistake.id"
      :items="mistake.summary"
      :created-at="mistake.createdAt"
      :updated-at="mistake.summaryUpdatedAt"
      :understood="understood"
      :tone="tone"
      default-expanded
      @save="emit('save', $event)"
      @understood="emit('understood')"
    />
  </div>
</template>

<style scoped>
.mistake-detail {
  --accent: #4a6cf7;
  --accent-soft: rgba(74, 108, 247, 0.1);
  padding-bottom: 4px;
}

.mistake-detail.tone-amber {
  --accent: #b7791f;
  --accent-soft: rgba(245, 158, 11, 0.13);
}

.back {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-bottom: 10px;
  padding: 4px 10px 4px 7px;
  border: 1px solid rgba(43, 50, 66, 0.1);
  border-radius: 999px;
  background: #fff;
  font-size: 11px;
  font-weight: 600;
  color: #5a6377;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.back:hover {
  background: rgba(43, 50, 66, 0.05);
  color: #2b3242;
}

.arrow {
  font-size: 15px;
  line-height: 1;
}

.head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.tags {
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
  color: var(--accent);
  background: var(--accent-soft);
}

.date {
  margin-top: 7px;
  font-size: 10px;
  color: #a3aab9;
}

.archived {
  color: #199a58;
}

.block {
  margin-top: 12px;
  padding: 11px 12px 12px;
  border-radius: 13px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 2px 8px rgba(23, 32, 52, 0.04);
}

.block h4 {
  margin: 0 0 6px;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.03em;
  color: #8b93a7;
}

.stem {
  margin: 0;
  font-size: 13px;
  font-weight: 550;
  line-height: 1.75;
  color: #2b3242;
  word-break: break-word;
}

.answer {
  display: flex;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 9px;
  font-size: 12px;
  line-height: 1.65;
}

.answer + .answer {
  margin-top: 6px;
}

.answer.wrong {
  background: rgba(239, 68, 68, 0.06);
}

.answer.right {
  background: rgba(34, 197, 94, 0.07);
}

.answer-label {
  flex: none;
  width: 54px;
  font-weight: 600;
}

.answer.wrong .answer-label {
  color: #d95454;
}

.answer.right .answer-label {
  color: #199a58;
}

.answer-text {
  min-width: 0;
  color: #4a5266;
  word-break: break-word;
}
</style>

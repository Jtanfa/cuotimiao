<script setup lang="ts">
import ProgressBadge from "./ProgressBadge.vue";
import MistakeSummary from "./MistakeSummary.vue";
import MistakeAnswers from "./MistakeAnswers.vue";
import type { Mistake, SummaryItem } from "../data/types";
import { formatMistakeDate, formatMistakeDateTime } from "../data/time";

const props = withDefaults(
  defineProps<{
    mistake: Mistake;
    understood: boolean;
    level: 1 | 2 | 3;
    /** 归档页显示「掌握于」时间 */
    archivedAt?: string;
  }>(),
  { archivedAt: "" },
);

const emit = defineEmits<{
  save: [items: SummaryItem[]];
  understood: [];
}>();
</script>

<template>
  <div class="mistake-detail">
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
      <MistakeAnswers :mistake="mistake" detail />
    </section>

    <section
      v-if="mistake.analysis && mistake.type !== 'composite'"
      class="block analysis-block"
    >
      <h4>题目解析</h4>
      <p class="analysis-text">{{ mistake.analysis }}</p>
    </section>

    <MistakeSummary
      :key="mistake.id"
      :items="mistake.summary"
      :created-at="mistake.createdAt"
      :updated-at="mistake.summaryUpdatedAt"
      :understood="understood"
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

.analysis-block {
  background: rgba(245, 158, 11, 0.04);
  border-color: rgba(245, 158, 11, 0.18);
}

.analysis-block h4 {
  color: #b7791f;
}

.analysis-text {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.75;
  color: #4a5266;
  white-space: pre-wrap;
  word-break: break-word;
}

</style>

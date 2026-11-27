<script setup lang="ts">
import type { SubQuestion } from "../data/types";

withDefaults(
  defineProps<{
    sub: SubQuestion;
    index: number;
    /** 列表里左右滑动时由外层显示序号 */
    carousel?: boolean;
    /** 详情页完整展示，不截断 */
    detail?: boolean;
  }>(),
  { carousel: false, detail: false },
);
</script>

<template>
  <div class="sub-item" :class="{ detail }">
    <div v-if="!carousel" class="sub-head">
      <span>题目{{ index + 1 }}</span>
    </div>

    <p class="sub-stem">{{ sub.stem }}</p>

    <div class="sub-answers">
      <div class="answer wrong">
        <span class="answer-label">我的答案</span>
        <span class="answer-text">{{ sub.myAnswer }}</span>
      </div>
      <div class="answer right">
        <span class="answer-label">正确答案</span>
        <span class="answer-text">{{ sub.correctAnswer }}</span>
      </div>
    </div>

    <div v-if="detail && sub.analysis" class="sub-analysis">
      <span class="sub-analysis-label">题目解析</span>
      <p class="sub-analysis-text">{{ sub.analysis }}</p>
    </div>
  </div>
</template>

<style scoped>
.sub-item {
  padding: 8px 9px;
  border: 1px solid rgba(245, 158, 11, 0.18);
  border-radius: 10px;
  background: rgba(245, 158, 11, 0.035);
}

.sub-head {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-bottom: 4px;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: #b7791f;
}

.sub-stem {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin: 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: #2b3242;
  word-break: break-word;
}

.sub-answers {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 6px;
}

.answer {
  display: flex;
  gap: 8px;
  padding: 6px 8px;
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

.sub-item.detail {
  padding: 10px 11px;
}

.sub-item.detail .sub-stem {
  display: block;
  overflow: visible;
  font-size: 12.5px;
  line-height: 1.7;
}

.sub-item.detail .answer {
  padding: 7px 10px;
  font-size: 12px;
  line-height: 1.65;
}

.sub-item.detail .answer-text {
  display: block;
  overflow: visible;
}

.sub-analysis {
  margin-top: 8px;
  padding: 8px 9px;
  border-radius: 8px;
  background: rgba(245, 158, 11, 0.08);
}

.sub-analysis-label {
  display: block;
  margin-bottom: 3px;
  font-size: 9.5px;
  font-weight: 700;
  color: #b7791f;
}

.sub-analysis-text {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: #4a5266;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>

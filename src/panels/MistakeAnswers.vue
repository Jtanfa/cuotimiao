<script setup lang="ts">
import { computed } from "vue";
import type { Mistake } from "../data/types";
import { optionKeys, optionLetter } from "../data/question";

const props = withDefaults(
  defineProps<{
    mistake: Pick<
      Mistake,
      "type" | "options" | "myAnswer" | "correctAnswer"
    >;
    /** 列表卡片里每个选项只显示一行，详情页完整展示 */
    compact?: boolean;
    /** 详情页使用稍大的字号 */
    detail?: boolean;
  }>(),
  { compact: false, detail: false },
);

const options = computed(() => props.mistake.options ?? []);
const isChoice = computed(
  () => props.mistake.type === "choice" && options.value.length >= 2,
);
const myKeys = computed(() =>
  optionKeys(props.mistake.myAnswer, options.value),
);
const correctKeys = computed(() =>
  optionKeys(props.mistake.correctAnswer, options.value),
);
/** 有一边是多选时，用蓝 / 红 / 绿区分选中的正确项、选错项和未选中的正确项 */
const multi = computed(
  () => myKeys.value.length > 1 || correctKeys.value.length > 1,
);

function keyOf(index: number) {
  return optionLetter(index);
}

const isMine = (index: number) => myKeys.value.includes(keyOf(index));
const isCorrect = (index: number) => correctKeys.value.includes(keyOf(index));
const isOverlap = (index: number) =>
  multi.value && isMine(index) && isCorrect(index);
const isMineOnly = (index: number) => isMine(index) && !isCorrect(index);
const isCorrectOnly = (index: number) => isCorrect(index) && !isMine(index);
const isBothSingle = (index: number) =>
  !multi.value && isMine(index) && isCorrect(index);
</script>

<template>
  <div v-if="isChoice" class="options" :class="{ compact, multi }">
    <div v-if="multi && !compact" class="legend">
      <span class="legend-item"><i class="dot overlap-dot" />选择正确</span>
      <span class="legend-item"><i class="dot mine-dot" />选错</span>
      <span class="legend-item"><i class="dot correct-dot" />正确答案</span>
    </div>
    <div
      v-for="(option, i) in options"
      :key="i"
      class="option"
      :class="{
        overlap: isOverlap(i),
        mine: isMineOnly(i),
        correct: isCorrectOnly(i) || isBothSingle(i),
      }"
    >
      <span class="option-key">{{ keyOf(i) }}</span>
      <span class="option-text">{{ option }}</span>
      <span v-if="isOverlap(i)" class="option-tag overlap-tag">选择正确</span>
      <template v-else>
        <span v-if="isMine(i)" class="option-tag mine-tag">我的选择</span>
        <span v-if="isCorrect(i)" class="option-tag correct-tag">
          正确答案
        </span>
      </template>
    </div>
  </div>

  <div v-else class="answers" :class="{ detail }">
    <div class="answer wrong">
      <span class="answer-label">我的答案</span>
      <span class="answer-text">{{ mistake.myAnswer }}</span>
    </div>
    <div class="answer right">
      <span class="answer-label">正确答案</span>
      <span class="answer-text">{{ mistake.correctAnswer }}</span>
    </div>
  </div>
</template>

<style scoped>
.options {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 8px;
}

.option {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 6px 8px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: #f7f8fc;
  font-size: 11.5px;
  line-height: 1.55;
}

.option-key {
  flex: none;
  width: 17px;
  height: 17px;
  display: grid;
  place-items: center;
  border-radius: 5px;
  background: rgba(43, 50, 66, 0.07);
  font-size: 9.5px;
  font-weight: 700;
  color: #6b7387;
}

.option-text {
  flex: 1;
  min-width: 0;
  color: #4a5266;
  word-break: break-word;
}

.option.mine {
  border-color: rgba(239, 68, 68, 0.18);
  background: rgba(239, 68, 68, 0.055);
}

.option.mine .option-key {
  background: rgba(239, 68, 68, 0.14);
  color: #d95454;
}

.option.correct {
  border-color: rgba(34, 197, 94, 0.2);
  background: rgba(34, 197, 94, 0.065);
}

.option.correct .option-key {
  background: rgba(34, 197, 94, 0.16);
  color: #199a58;
}

/* 多选时：既选中又正确 —— 蓝色 */
.option.overlap {
  border-color: rgba(74, 108, 247, 0.24);
  background: rgba(74, 108, 247, 0.07);
}

.option.overlap .option-key {
  background: rgba(74, 108, 247, 0.16);
  color: #3b5bee;
}

.legend {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 1px;
  padding: 0 2px;
  font-size: 9.5px;
  color: #8b93a7;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.overlap-dot {
  background: #6d8cfb;
}

.mine-dot {
  background: #ef6b6b;
}

.correct-dot {
  background: #38b97b;
}

.option-tag {
  flex: none;
  padding: 1px 5px;
  border-radius: 999px;
  font-size: 9px;
  font-weight: 600;
  white-space: nowrap;
}

.mine-tag {
  color: #d95454;
  background: rgba(239, 68, 68, 0.1);
}

.correct-tag {
  color: #199a58;
  background: rgba(34, 197, 94, 0.12);
}

.overlap-tag {
  color: #3b5bee;
  background: rgba(74, 108, 247, 0.12);
}

.compact .option {
  align-items: center;
  padding: 5px 7px;
}

.compact .option-text {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 1;
  overflow: hidden;
}

.answers {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
}

.answer {
  display: flex;
  gap: 8px;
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

.answers.detail .answer {
  padding: 8px 10px;
  font-size: 12px;
  line-height: 1.65;
}

.answers.detail .answer-label {
  width: 54px;
}

.answers.detail .answer-text {
  display: block;
  overflow: visible;
}
</style>

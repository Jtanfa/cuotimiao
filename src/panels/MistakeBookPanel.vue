<script setup lang="ts">
import { ref } from "vue";
import FloatingPanel from "../ui/FloatingPanel.vue";
import SummaryEditor from "./SummaryEditor.vue";
import { updateMistakeSummary } from "../data/store";
import type { Mistake, Subject } from "../data/mock";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  subject: Subject;
  mistakes: Mistake[];
}>();

const emit = defineEmits<{ close: [] }>();

const expanded = ref<Set<string>>(new Set());

function toggle(id: string) {
  const next = new Set(expanded.value);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  expanded.value = next;
}

function isOpen(id: string) {
  return expanded.value.has(id);
}

function masteryLabel(level: number) {
  return level === 1 ? "待巩固" : level === 2 ? "在进步" : "已掌握";
}
</script>

<template>
  <FloatingPanel
    :open="props.open"
    :anchor="props.anchor"
    :title="`${subject}错题本`"
    :subtitle="`共 ${mistakes.length} 道 · 点开看解析摘要`"
    icon="📒"
    tone="blue"
    :width="430"
    :height="624"
    @close="emit('close')"
  >
    <template #actions>
      <span class="subject-chip">{{ subject }}</span>
    </template>

    <div v-if="mistakes.length === 0" class="empty">
      <div class="empty-emoji">🍃</div>
      <p class="empty-title">这个科目还没有错题</p>
      <p class="empty-sub">把题目图片拖到喵身上，就能录进来啦。</p>
    </div>

    <div v-else class="list">
      <article
        v-for="m in mistakes"
        :key="m.id"
        class="card"
        :class="{ open: isOpen(m.id) }"
      >
        <div class="card-head">
          <div class="card-title">
            <span class="topic">{{ m.topic }}</span>
            <span class="date">{{ m.date.slice(5) }}</span>
          </div>
          <span class="mastery" :title="`掌握度 ${m.mastery}/3`">
            <i v-for="n in 3" :key="n" :class="{ on: n <= m.mastery }" />
            <em>{{ masteryLabel(m.mastery) }}</em>
          </span>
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

        <button type="button" class="more" @click="toggle(m.id)">
          {{ isOpen(m.id) ? "收起解析" : "查看解析摘要" }}
          <span class="arrow" :class="{ up: isOpen(m.id) }">▾</span>
        </button>

        <Transition name="expand">
          <SummaryEditor
            v-if="isOpen(m.id)"
            :key="m.id"
            :items="m.summary"
            tone="blue"
            @save="updateMistakeSummary(m.id, $event)"
          />
        </Transition>
      </article>
    </div>
  </FloatingPanel>
</template>

<style scoped>
.subject-chip {
  padding: 4px 9px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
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

.card.open {
  border-color: rgba(74, 108, 247, 0.28);
  box-shadow: 0 8px 22px rgba(74, 108, 247, 0.12);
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
  gap: 8px;
  min-width: 0;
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

.mastery {
  display: flex;
  align-items: center;
  gap: 3px;
  flex: none;
  padding-top: 3px;
}

.mastery i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: rgba(43, 50, 66, 0.14);
}

.mastery i.on {
  background: #f59e0b;
}

.mastery em {
  margin-left: 3px;
  font-size: 10px;
  font-style: normal;
  color: #b08a52;
}

.stem {
  margin: 9px 0 10px;
  font-size: 12.5px;
  line-height: 1.7;
  color: #3c4459;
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
  color: #4a5266;
  word-break: break-word;
}

.more {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-top: 9px;
  padding: 0;
  border: 0;
  background: none;
  font-size: 11.5px;
  color: #4a6cf7;
  cursor: pointer;
}

.more:hover {
  text-decoration: underline;
}

.arrow {
  font-size: 9px;
  transition: transform 0.18s ease;
}

.arrow.up {
  transform: rotate(180deg);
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

.expand-enter-active,
.expand-leave-active {
  transition: opacity 0.18s ease, transform 0.2s ease;
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>

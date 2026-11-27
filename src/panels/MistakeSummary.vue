<script setup lang="ts">
import { ref } from "vue";
import SummaryEditor from "./SummaryEditor.vue";
import type { SummaryItem } from "../data/mock";
import { formatMistakeDateTime } from "../data/time";

const props = withDefaults(
  defineProps<{
    items: SummaryItem[];
    createdAt: string;
    updatedAt?: string;
    understood: boolean;
    tone?: "blue" | "amber";
    defaultExpanded?: boolean;
  }>(),
  { updatedAt: "", tone: "blue", defaultExpanded: false },
);

const emit = defineEmits<{
  save: [items: SummaryItem[]];
  understood: [];
}>();

const expanded = ref(props.defaultExpanded);

function markUnderstood() {
  if (!props.understood) emit("understood");
}
</script>

<template>
  <div class="mistake-summary" :class="`tone-${tone}`">
    <div class="bar">
      <button
        type="button"
        class="toggle"
        :class="{ open: expanded }"
        @click="expanded = !expanded"
      >
        <span class="chev" :class="{ up: expanded }">▸</span>
        {{ expanded ? "收起摘要" : "查看摘要" }}
      </button>

      <button
        type="button"
        class="aware"
        :class="{ done: understood }"
        :disabled="understood"
        :title="understood ? '这道题已经标记为已掌握' : '标记为已掌握'"
        @click="markUnderstood"
      >
        <span v-if="understood" class="tick">✓</span>
        {{ understood ? "已掌握" : "我明白啦" }}
      </button>
    </div>

    <div class="meta">
      录入时间 {{ formatMistakeDateTime(createdAt) }}
      <span v-if="updatedAt" class="updated">
        · 摘要更新于 {{ formatMistakeDateTime(updatedAt) }}
      </span>
    </div>

    <Transition name="expand">
      <SummaryEditor
        v-if="expanded"
        :items="items"
        :tone="tone"
        @save="emit('save', $event)"
      />
    </Transition>
  </div>
</template>

<style scoped>
.mistake-summary {
  --accent: #4a6cf7;
  --accent-soft: rgba(74, 108, 247, 0.1);
  --accent-border: rgba(74, 108, 247, 0.3);
  --accent-bg: rgba(74, 108, 247, 0.05);
  margin-top: 9px;
}

.mistake-summary.tone-amber {
  --accent: #b7791f;
  --accent-soft: rgba(245, 158, 11, 0.14);
  --accent-border: rgba(245, 158, 11, 0.38);
  --accent-bg: rgba(245, 158, 11, 0.07);
}

.bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border: 1px solid var(--accent-border);
  border-radius: 999px;
  background: var(--accent-bg);
  font-size: 10.5px;
  font-weight: 600;
  color: var(--accent);
  cursor: pointer;
  transition:
    background 0.15s ease,
    transform 0.15s ease,
    border-color 0.15s ease;
}

.toggle:hover {
  background: var(--accent-soft);
}

.toggle:active {
  transform: scale(0.95);
}

.chev {
  font-size: 8px;
  line-height: 1;
  transition: transform 0.18s ease;
}

.chev.up {
  transform: rotate(90deg);
}

.aware {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 10px;
  border: 1px solid rgba(34, 197, 94, 0.3);
  border-radius: 999px;
  background: rgba(34, 197, 94, 0.07);
  font-size: 10.5px;
  font-weight: 600;
  color: #199a58;
  cursor: pointer;
  transition:
    background 0.15s ease,
    transform 0.15s ease,
    border-color 0.15s ease;
}

.aware:hover:not(:disabled) {
  background: rgba(34, 197, 94, 0.14);
}

.aware:active:not(:disabled) {
  transform: scale(0.95);
}

.aware.done {
  border-color: rgba(34, 197, 94, 0.18);
  background: rgba(34, 197, 94, 0.12);
  color: #15803d;
  cursor: default;
}

.tick {
  font-size: 9px;
  font-weight: 700;
}

.meta {
  margin-top: 5px;
  font-size: 10px;
  line-height: 1.5;
  color: #a3aab9;
}

.updated {
  color: #b3a58c;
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

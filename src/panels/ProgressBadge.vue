<script setup lang="ts">
import { PROGRESS_LABELS, type Progress } from "../data/store";

const props = defineProps<{ level: Progress }>();
</script>

<template>
  <span class="progress" :class="`p${props.level}`" :title="PROGRESS_LABELS[props.level]">
    <span class="dots">
      <i v-for="n in 3" :key="n" :class="{ on: n <= props.level }" />
    </span>
    <em>{{ PROGRESS_LABELS[props.level] }}</em>
  </span>
</template>

<style scoped>
.progress {
  --c: #f59e0b;
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex: none;
}

.progress.p2 {
  --c: #4a6cf7;
}

.progress.p3 {
  --c: #199a58;
}

.dots {
  display: flex;
  gap: 3px;
}

.dots i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: rgba(43, 50, 66, 0.14);
}

.dots i.on {
  background: var(--c);
}

em {
  margin-left: 3px;
  font-size: 10px;
  font-style: normal;
  color: var(--c);
  white-space: nowrap;
}
</style>

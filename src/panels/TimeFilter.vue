<script setup lang="ts">
import { computed } from "vue";
import {
  TIME_PRESETS,
  presetRange,
  type TimePreset,
} from "../data/dateRange";

const props = withDefaults(
  defineProps<{
    /** 筛选依据，用于悬停提示，如「录入时间」「掌握时间」 */
    basisLabel?: string;
  }>(),
  { basisLabel: "录入时间" },
);

const start = defineModel<string>("start", { default: "" });
const end = defineModel<string>("end", { default: "" });

const active = computed<TimePreset | null>(() => {
  const hit = TIME_PRESETS.find((preset) => {
    const range = presetRange(preset.id);
    return range.start === start.value && range.end === end.value;
  });
  return hit?.id ?? null;
});

/** 再点一次已选中的快捷按钮会清空时间筛选 */
function apply(preset: TimePreset) {
  if (active.value === preset) {
    start.value = "";
    end.value = "";
    return;
  }
  const range = presetRange(preset);
  start.value = range.start;
  end.value = range.end;
}
</script>

<template>
  <div class="time-bar" :title="`按${props.basisLabel}筛选`">
    <div class="range">
      <input
        v-model="start"
        type="date"
        aria-label="开始日期"
        :title="`开始日期（按${props.basisLabel}）`"
      />
      <span class="sep">~</span>
      <input
        v-model="end"
        type="date"
        aria-label="结束日期"
        :title="`结束日期（按${props.basisLabel}）`"
      />
    </div>

    <div class="presets">
      <button
        v-for="preset in TIME_PRESETS"
        :key="preset.id"
        type="button"
        class="time-chip"
        :class="{ on: active === preset.id }"
        @click="apply(preset.id)"
      >
        {{ preset.label }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.time-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: -2px 0 10px;
}

.range {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
}

.range input {
  width: 104px;
  padding: 4px 5px;
  border: 1px solid rgba(43, 50, 66, 0.1);
  border-radius: 8px;
  outline: 0;
  background: #fff;
  font: inherit;
  font-size: 10px;
  color: #5a6377;
  color-scheme: light;
}

.range input:hover {
  border-color: rgba(74, 108, 247, 0.25);
}

.range input:focus {
  border-color: rgba(74, 108, 247, 0.55);
  box-shadow: 0 0 0 2px rgba(74, 108, 247, 0.1);
}

.range input::-webkit-calendar-picker-indicator {
  opacity: 0.55;
  transform: scale(0.82);
  cursor: pointer;
}

.sep {
  font-size: 10px;
  color: #a3aab9;
}

.presets {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-left: auto;
}

.time-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 7px;
  border: 1px solid rgba(43, 50, 66, 0.1);
  border-radius: 999px;
  background: #fff;
  font-size: 10px;
  color: #5a6377;
  cursor: pointer;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.time-chip:hover {
  background: rgba(43, 50, 66, 0.04);
}

.time-chip.on {
  border-color: rgba(74, 108, 247, 0.4);
  background: rgba(74, 108, 247, 0.08);
  color: #4a6cf7;
  font-weight: 600;
}
</style>

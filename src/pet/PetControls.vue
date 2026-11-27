<script setup lang="ts">
import type { PetMood } from "./lines";

defineProps<{ mood: PetMood }>();
const emit = defineEmits<{ change: [mood: PetMood] }>();

const items: { mood: PetMood; label: string; icon: string }[] = [
  { mood: "idle", label: "待机", icon: "🌙" },
  { mood: "thinking", label: "思考", icon: "🤔" },
  { mood: "happy", label: "开心", icon: "✨" },
  { mood: "confused", label: "困惑", icon: "❓" },
  { mood: "sleeping", label: "睡觉", icon: "💤" },
];
</script>

<template>
  <div class="pet-controls">
    <span class="title">状态</span>
    <button
      v-for="item in items"
      :key="item.mood"
      type="button"
      class="chip"
      :class="{ active: mood === item.mood }"
      @click="emit('change', item.mood)"
    >
      <span class="icon">{{ item.icon }}</span>
      {{ item.label }}
    </button>
  </div>
</template>

<style scoped>
.pet-controls {
  position: fixed;
  left: 20px;
  bottom: 88px;
  z-index: 40;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.62);
  border: 1px solid rgba(255, 255, 255, 0.7);
  box-shadow: 0 8px 24px rgba(31, 41, 55, 0.12);
  backdrop-filter: blur(14px);
}

.title {
  margin-right: 2px;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: rgba(43, 50, 66, 0.55);
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  border: none;
  border-radius: 9px;
  background: transparent;
  font-size: 12px;
  color: #3a4256;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s ease;
}

.chip:hover {
  background: rgba(255, 255, 255, 0.9);
}

.chip:active {
  transform: scale(0.96);
}

.chip.active {
  background: #2b3242;
  color: #fff;
}

.icon {
  font-size: 12px;
  line-height: 1;
}
</style>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";

const props = defineProps<{ text: string }>();

const shown = ref("");
let timer: number | undefined;

watch(
  () => props.text,
  (text) => {
    window.clearInterval(timer);
    shown.value = "";
    if (!text) return;

    let i = 0;
    timer = window.setInterval(() => {
      i += 1;
      shown.value = text.slice(0, i);
      if (i >= text.length) window.clearInterval(timer);
    }, 32);
  },
  { immediate: true },
);

onBeforeUnmount(() => window.clearInterval(timer));
</script>

<template>
  <Transition name="bubble">
    <div v-if="text" class="bubble">
      <span class="text">{{ shown }}</span>
      <i class="tail" />
    </div>
  </Transition>
</template>

<style scoped>
.bubble {
  position: relative;
  max-width: 240px;
  padding: 10px 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.96);
  box-shadow:
    0 8px 24px rgba(31, 41, 55, 0.14),
    0 1px 2px rgba(31, 41, 55, 0.08);
  font-size: 14px;
  line-height: 1.5;
  color: #2b3242;
  pointer-events: none;
  white-space: pre-wrap;
  word-break: break-word;
}

.tail {
  position: absolute;
  left: 50%;
  bottom: -7px;
  width: 14px;
  height: 14px;
  margin-left: -7px;
  background: rgba(255, 255, 255, 0.96);
  border-radius: 2px;
  transform: rotate(45deg);
  box-shadow: 3px 3px 6px rgba(31, 41, 55, 0.06);
}

.bubble-enter-active,
.bubble-leave-active {
  transition:
    opacity 0.18s ease,
    transform 0.18s ease;
}

.bubble-enter-from,
.bubble-leave-to {
  opacity: 0;
  transform: translateY(6px) scale(0.96);
}
</style>

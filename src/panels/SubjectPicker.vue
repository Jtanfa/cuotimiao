<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { subjectNameOf, subjectStore } from "../data/store";
import type { SubjectId } from "../data/types";

const props = defineProps<{ subject: SubjectId }>();
const emit = defineEmits<{ select: [subject: SubjectId] }>();

const open = ref(false);
const root = ref<HTMLElement>();

const subjectName = computed(() => subjectNameOf(props.subject));

function toggle() {
  open.value = !open.value;
}

function choose(id: SubjectId) {
  open.value = false;
  if (id !== props.subject) emit("select", id);
}

function onDocPointerDown(e: PointerEvent) {
  if (!open.value) return;
  if (root.value && !root.value.contains(e.target as Node)) {
    open.value = false;
  }
}

watch(open, (isOpen) => {
  if (isOpen) document.addEventListener("pointerdown", onDocPointerDown, true);
  else document.removeEventListener("pointerdown", onDocPointerDown, true);
});

watch(
  () => props.subject,
  () => {
    open.value = false;
  },
);

onBeforeUnmount(() =>
  document.removeEventListener("pointerdown", onDocPointerDown, true),
);
</script>

<template>
  <div ref="root" class="subject-wrap">
    <button
      type="button"
      class="subject-chip"
      :class="{ on: open }"
      title="切换科目"
      @click="toggle"
    >
      {{ subjectName }}
      <span class="chev" :class="{ up: open }">▾</span>
    </button>

    <Transition name="subject-menu">
      <div v-if="open" class="subject-menu">
        <button
          v-for="s in subjectStore.list"
          :key="s.id"
          type="button"
          class="subject-item"
          :class="{ current: s.id === subject }"
          @click="choose(s.id)"
        >
          <span class="name">{{ s.name }}</span>
          <span v-if="s.id === subject" class="check">✓</span>
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.subject-wrap {
  position: relative;
  flex: none;
}

.subject-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border: 0;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
  cursor: pointer;
  transition:
    background 0.15s ease,
    color 0.15s ease;
}

.subject-chip:hover,
.subject-chip.on {
  background: rgba(74, 108, 247, 0.17);
}

.chev {
  margin-left: -1px;
  font-size: 8px;
  color: #7f96e8;
  transition: transform 0.18s ease;
}

.chev.up {
  transform: rotate(180deg);
}

.subject-menu {
  position: absolute;
  top: calc(100% + 6px);
  right: 0;
  z-index: 8;
  width: 168px;
  max-height: 232px;
  overflow-y: auto;
  padding: 5px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.98);
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 16px 36px rgba(23, 32, 52, 0.18);
  backdrop-filter: blur(16px);
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.16) transparent;
}

.subject-menu::-webkit-scrollbar {
  width: 5px;
}

.subject-menu::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.14);
}

.subject-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 6px 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  font-size: 11.5px;
  color: #3a4256;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease;
}

.subject-item:hover {
  background: rgba(43, 50, 66, 0.06);
}

.subject-item.current {
  background: rgba(74, 108, 247, 0.09);
  color: #4a6cf7;
  font-weight: 600;
}

.subject-item .name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.check {
  margin-left: auto;
  font-size: 10.5px;
}

.subject-menu-enter-active,
.subject-menu-leave-active {
  transition:
    opacity 0.15s ease,
    transform 0.18s ease;
}

.subject-menu-enter-from,
.subject-menu-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.97);
}
</style>

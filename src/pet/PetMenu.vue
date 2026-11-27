<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";
import { SUBJECTS, type Subject } from "../data/mock";
import type { PanelName } from "../ui/types";

const props = defineProps<{
  subject: Subject;
  activePanel: PanelName;
}>();

const emit = defineEmits<{
  open: [panel: Exclude<PanelName, null>];
  subject: [subject: Subject];
  shoot: [];
}>();

const pickerOpen = ref(false);
const root = ref<HTMLElement>();

const current = () => SUBJECTS.find((s) => s.id === props.subject);

function togglePicker() {
  pickerOpen.value = !pickerOpen.value;
}

function choose(id: Subject) {
  pickerOpen.value = false;
  if (id !== props.subject) emit("subject", id);
}

function onDocPointerDown(e: PointerEvent) {
  if (!pickerOpen.value) return;
  if (root.value && !root.value.contains(e.target as Node)) {
    pickerOpen.value = false;
  }
}

watch(pickerOpen, (open) => {
  if (open) document.addEventListener("pointerdown", onDocPointerDown);
  else document.removeEventListener("pointerdown", onDocPointerDown);
});

onBeforeUnmount(() =>
  document.removeEventListener("pointerdown", onDocPointerDown),
);
</script>

<template>
  <div
    ref="root"
    class="pet-menu"
    @pointerdown.stop
    @pointerup.stop
    @pointercancel.stop
    @click.stop
  >
    <button
      type="button"
      class="item"
      :class="{ active: activePanel === 'book' }"
      title="错题本"
      @click="emit('open', 'book')"
    >
      <span class="ico">📒</span>
      错题本
    </button>

    <div class="divider" />

    <button
      type="button"
      class="item subject"
      :class="{ on: pickerOpen }"
      title="切换科目"
      @click="togglePicker"
    >
      <span class="ico">{{ current()?.icon }}</span>
      {{ subject }}
      <span class="chev" :class="{ up: pickerOpen }">▾</span>
    </button>

    <div class="divider" />

    <button
      type="button"
      class="item"
      :class="{ active: activePanel === 'analysis' }"
      title="错题分析"
      @click="emit('open', 'analysis')"
    >
      <span class="ico">📊</span>
      错题分析
    </button>

    <div class="divider" />

    <button
      type="button"
      class="item"
      title="截图识别"
      @click="emit('shoot')"
    >
      <span class="ico">📷</span>
      截图
    </button>

    <Transition name="subject">
      <div v-if="pickerOpen" class="subjects">
        <div class="subjects-title">切换科目</div>
        <button
          v-for="s in SUBJECTS"
          :key="s.id"
          type="button"
          class="subject-item"
          :class="{ current: s.id === subject }"
          @click="choose(s.id)"
        >
          <span class="ico">{{ s.icon }}</span>
          {{ s.id }}
          <span v-if="s.id === subject" class="check">✓</span>
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.pet-menu {
  position: relative;
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 5px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(255, 255, 255, 0.92);
  box-shadow:
    0 12px 32px rgba(23, 32, 52, 0.18),
    0 1px 3px rgba(23, 32, 52, 0.08);
  backdrop-filter: blur(18px) saturate(1.2);
}

.item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 11px;
  border: 0;
  border-radius: 11px;
  background: transparent;
  font-size: 12.5px;
  font-weight: 550;
  color: #3a4256;
  white-space: nowrap;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, transform 0.15s ease;
}

.item:hover {
  background: rgba(43, 50, 66, 0.06);
}

.item:active {
  transform: scale(0.96);
}

.item.active {
  background: #2b3242;
  color: #fff;
  box-shadow: 0 4px 12px rgba(43, 50, 66, 0.22);
}

.item.subject.on {
  background: rgba(74, 108, 247, 0.1);
  color: #4a6cf7;
}

.ico {
  font-size: 13px;
  line-height: 1;
}

.chev {
  margin-left: -1px;
  font-size: 9px;
  color: #8b93a7;
  transition: transform 0.18s ease;
}

.chev.up {
  transform: rotate(180deg);
}

.item.subject.on .chev {
  color: #4a6cf7;
}

.divider {
  width: 1px;
  height: 18px;
  background: rgba(43, 50, 66, 0.1);
}

.subjects {
  position: absolute;
  bottom: calc(100% + 8px);
  left: 50%;
  z-index: 5;
  width: 148px;
  padding: 6px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 16px 36px rgba(23, 32, 52, 0.2);
  backdrop-filter: blur(20px);
  transform: translateX(-50%);
}

.subjects-title {
  padding: 4px 8px 6px;
  font-size: 10px;
  letter-spacing: 0.1em;
  color: #a3aab9;
}

.subject-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 7px 9px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  font-size: 12.5px;
  color: #3a4256;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease;
}

.subject-item:hover {
  background: rgba(43, 50, 66, 0.06);
}

.subject-item.current {
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.08);
  font-weight: 600;
}

.check {
  margin-left: auto;
  font-size: 11px;
}

.subject-enter-active,
.subject-leave-active {
  transition: opacity 0.16s ease, transform 0.18s ease;
}

.subject-enter-from,
.subject-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(6px) scale(0.97);
}
</style>

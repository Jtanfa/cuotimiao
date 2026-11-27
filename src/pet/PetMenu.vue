<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from "vue";
import type { Subject } from "../data/mock";
import { addSubject, subjectStore } from "../data/store";
import type { PanelName } from "../ui/types";

const props = defineProps<{
  subject: Subject;
  activePanel: PanelName;
  processing: boolean;
}>();

const emit = defineEmits<{
  open: [panel: Exclude<PanelName, null>];
  subject: [subject: Subject];
  shoot: [];
}>();

const pickerOpen = ref(false);
const root = ref<HTMLElement>();

const adding = ref(false);
const newName = ref("");
const newIcon = ref("📚");
const addError = ref("");
const nameInput = ref<HTMLInputElement>();

const ADD_ICONS = ["📚", "🧬", "🌍", "🎨", "💻", "🎵", "⚽", "📝"];

const current = () =>
  subjectStore.list.find((s) => s.id === props.subject) ?? {
    id: props.subject,
    icon: "📚",
  };

function togglePicker() {
  pickerOpen.value = !pickerOpen.value;
}

function choose(id: Subject) {
  pickerOpen.value = false;
  if (id !== props.subject) emit("subject", id);
}

function startAdd() {
  adding.value = true;
  newName.value = "";
  newIcon.value = ADD_ICONS[0];
  addError.value = "";
  void nextTick(() => {
    window.setTimeout(() => nameInput.value?.focus(), 0);
  });
}

function cancelAdd() {
  adding.value = false;
  addError.value = "";
}

function submitAdd() {
  const result = addSubject(newName.value, newIcon.value);
  if (!result.ok) {
    addError.value = result.error;
    return;
  }
  const id = newName.value.trim();
  adding.value = false;
  pickerOpen.value = false;
  emit("subject", id);
}

function onDocPointerDown(e: PointerEvent) {
  if (!pickerOpen.value) return;
  if (root.value && !root.value.contains(e.target as Node)) {
    pickerOpen.value = false;
  }
}

watch(pickerOpen, (open) => {
  if (open) {
    document.addEventListener("pointerdown", onDocPointerDown);
  } else {
    document.removeEventListener("pointerdown", onDocPointerDown);
    adding.value = false;
    addError.value = "";
  }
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
      <span class="ico">{{ current().icon }}</span>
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
      :class="{ locked: processing }"
      :title="processing ? '正在处理上一道题' : '截图识别'"
      @click="emit('shoot')"
    >
      <span class="ico">{{ processing ? "⏳" : "📷" }}</span>
      {{ processing ? "处理中" : "截图" }}
    </button>

    <Transition name="subject">
      <div v-if="pickerOpen" class="subjects">
        <template v-if="!adding">
          <div class="subjects-title">切换科目</div>

          <div class="subject-list">
            <button
              v-for="s in subjectStore.list"
              :key="s.id"
              type="button"
              class="subject-item"
              :class="{ current: s.id === subject }"
              @click="choose(s.id)"
            >
              <span class="ico">{{ s.icon }}</span>
              <span class="name">{{ s.id }}</span>
              <span v-if="s.id === subject" class="check">✓</span>
            </button>
          </div>

          <button type="button" class="add-subject" @click="startAdd">
            ＋ 新增科目
          </button>
        </template>

        <template v-else>
          <div class="subjects-title">新增科目</div>

          <input
            ref="nameInput"
            v-model="newName"
            class="name-input"
            type="text"
            maxlength="10"
            placeholder="科目名称，如 生物"
            @keydown.enter.prevent="submitAdd"
            @keydown.esc.prevent="cancelAdd"
          />

          <div class="icon-picker">
            <button
              v-for="ic in ADD_ICONS"
              :key="ic"
              type="button"
              class="icon-option"
              :class="{ on: newIcon === ic }"
              @click="newIcon = ic"
            >
              {{ ic }}
            </button>
          </div>

          <p v-if="addError" class="add-error">{{ addError }}</p>

          <div class="add-actions">
            <button type="button" class="add-cancel" @click="cancelAdd">
              取消
            </button>
            <button type="button" class="add-confirm" @click="submitAdd">
              添加
            </button>
          </div>
        </template>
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

.item.locked {
  color: #b7791f;
}

.item.locked:hover {
  background: rgba(245, 158, 11, 0.08);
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
  width: 208px;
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

.subject-list {
  max-height: 212px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.16) transparent;
}

.subject-list::-webkit-scrollbar {
  width: 5px;
}

.subject-list::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.14);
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

.subject-item .name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.check {
  margin-left: auto;
  font-size: 11px;
}

.add-subject {
  width: 100%;
  margin-top: 4px;
  padding: 7px 9px;
  border: 1px dashed rgba(74, 108, 247, 0.4);
  border-radius: 9px;
  background: rgba(74, 108, 247, 0.04);
  font-size: 11.5px;
  color: #4a6cf7;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.add-subject:hover {
  background: rgba(74, 108, 247, 0.1);
  border-color: rgba(74, 108, 247, 0.6);
}

.name-input {
  width: 100%;
  padding: 7px 9px;
  border: 1px solid rgba(74, 108, 247, 0.35);
  border-radius: 9px;
  outline: 0;
  background: #fff;
  font: inherit;
  font-size: 12.5px;
  color: #2b3242;
}

.name-input:focus {
  border-color: #4a6cf7;
  box-shadow: 0 0 0 2px rgba(74, 108, 247, 0.12);
}

.name-input::placeholder {
  color: #a3aab9;
}

.icon-picker {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 4px;
  margin-top: 7px;
}

.icon-option {
  height: 30px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: rgba(43, 50, 66, 0.04);
  font-size: 15px;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.icon-option:hover {
  background: rgba(43, 50, 66, 0.08);
}

.icon-option.on {
  border-color: rgba(74, 108, 247, 0.55);
  background: rgba(74, 108, 247, 0.12);
}

.add-error {
  margin: 6px 2px 0;
  font-size: 10.5px;
  color: #d95454;
}

.add-actions {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
  margin-top: 8px;
}

.add-cancel,
.add-confirm {
  padding: 5px 12px;
  border-radius: 8px;
  font-size: 11px;
  cursor: pointer;
}

.add-cancel {
  border: 1px solid rgba(43, 50, 66, 0.12);
  background: #fff;
  color: #6b7387;
}

.add-confirm {
  border: 0;
  background: #4a6cf7;
  color: #fff;
  font-weight: 600;
}

.add-confirm:hover {
  background: #3b5bee;
}

.add-cancel:active,
.add-confirm:active {
  transform: scale(0.96);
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

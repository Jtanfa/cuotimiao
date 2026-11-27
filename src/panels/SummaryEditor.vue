<script setup lang="ts">
import { ref } from "vue";
import type { SummaryItem } from "../data/mock";
import { formatMistakeDateTime, nowLocalIso } from "../data/time";

const props = withDefaults(
  defineProps<{
    items: SummaryItem[];
    tone?: "blue" | "amber";
  }>(),
  { tone: "blue" },
);

const emit = defineEmits<{ save: [items: SummaryItem[]] }>();

interface DraftItem {
  text: string;
  createdAt?: string;
}

const editing = ref(false);
const draft = ref<DraftItem[]>([]);

function start() {
  draft.value = props.items.length
    ? props.items.map((item) => ({
        text: item.text,
        createdAt: item.createdAt,
      }))
    : [{ text: "" }];
  editing.value = true;
}

function cancel() {
  editing.value = false;
  draft.value = [];
}

function add() {
  draft.value.push({ text: "" });
}

function remove(i: number) {
  draft.value.splice(i, 1);
}

function save() {
  const next = draft.value
    .map((item) => ({
      text: item.text.trim(),
      createdAt: item.createdAt,
    }))
    .filter((item) => item.text)
    .map((item) => ({
      text: item.text,
      createdAt: item.createdAt ?? nowLocalIso(),
    }));

  emit("save", next);
  editing.value = false;
  draft.value = [];
}

function timeLabel(item: DraftItem) {
  return item.createdAt
    ? `录入 ${formatMistakeDateTime(item.createdAt)}`
    : "保存后记录录入时间";
}
</script>

<template>
  <div class="summary-editor" :class="`tone-${tone}`">
    <div class="head">
      <span class="title">摘要</span>
      <button v-if="!editing" type="button" class="edit" @click="start">
        ✏️ 手动更新
      </button>
      <span v-else class="editing-tag">编辑中</span>
    </div>

    <template v-if="!editing">
      <ul v-if="items.length" class="list">
        <li v-for="(item, i) in items" :key="i">
          <span class="dot">{{ i + 1 }}</span>
          <div class="item-body">
            <p class="item-text">{{ item.text }}</p>
            <span class="item-time">
              录入 {{ formatMistakeDateTime(item.createdAt) }}
            </span>
          </div>
        </li>
      </ul>
      <p v-else class="empty">还没有摘要，点「手动更新」写一条吧。</p>
    </template>

    <template v-else>
      <div class="rows">
        <div v-for="(_, i) in draft" :key="i" class="row">
          <span class="dot">{{ i + 1 }}</span>
          <div class="field">
            <textarea
              v-model="draft[i].text"
              rows="2"
              placeholder="写一句这道题的注意点…"
            />
            <span class="item-time">
              {{ timeLabel(draft[i]) }}
            </span>
          </div>
          <button
            type="button"
            class="remove"
            title="删除这一条"
            @click="remove(i)"
          >
            ✕
          </button>
        </div>
      </div>

      <div class="actions">
        <button type="button" class="add" @click="add">＋ 添加一条</button>
        <div class="btns">
          <button type="button" class="cancel" @click="cancel">取消</button>
          <button type="button" class="save" @click="save">保存</button>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.summary-editor {
  --accent: #4a6cf7;
  --accent-soft: rgba(74, 108, 247, 0.1);
  --accent-bg: rgba(74, 108, 247, 0.06);
  margin-top: 9px;
  padding: 10px;
  border-radius: 10px;
  background: var(--accent-bg);
}

.summary-editor.tone-amber {
  --accent: #b7791f;
  --accent-soft: rgba(245, 158, 11, 0.18);
  --accent-bg: rgba(245, 158, 11, 0.06);
}

.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 7px;
}

.title {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--accent);
}

.edit {
  padding: 0;
  border: 0;
  background: none;
  font-size: 10.5px;
  color: var(--accent);
  cursor: pointer;
}

.edit:hover {
  text-decoration: underline;
}

.editing-tag {
  padding: 1px 6px;
  border-radius: 5px;
  font-size: 9.5px;
  color: var(--accent);
  background: var(--accent-soft);
}

.list {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.list li {
  display: flex;
  gap: 7px;
}

.dot {
  width: 15px;
  height: 15px;
  flex: none;
  display: grid;
  place-items: center;
  margin-top: 1px;
  border-radius: 50%;
  font-size: 9px;
  font-weight: 700;
  color: var(--accent);
  background: var(--accent-soft);
}

.item-body {
  flex: 1;
  min-width: 0;
}

.item-text {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.65;
  color: #4a5266;
  word-break: break-word;
}

.item-time {
  display: block;
  margin-top: 2px;
  font-size: 9.5px;
  line-height: 1.4;
  color: #a3aab9;
}

.empty {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: #8b93a7;
}

.rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.row {
  display: flex;
  align-items: flex-start;
  gap: 6px;
}

.field {
  flex: 1;
  min-width: 0;
}

.row textarea {
  width: 100%;
  padding: 6px 8px;
  border: 1px solid rgba(43, 50, 66, 0.12);
  border-radius: 8px;
  outline: 0;
  resize: vertical;
  background: #fff;
  font: inherit;
  font-size: 11.5px;
  line-height: 1.55;
  color: #2b3242;
}

.row textarea:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-soft);
}

.remove {
  width: 20px;
  height: 20px;
  flex: none;
  display: grid;
  place-items: center;
  margin-top: 5px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #b3aab9;
  font-size: 10px;
  cursor: pointer;
}

.remove:hover {
  background: rgba(239, 68, 68, 0.1);
  color: #d95454;
}

.actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 8px;
}

.add {
  padding: 4px 8px;
  border: 1px dashed var(--accent);
  border-radius: 7px;
  background: transparent;
  font-size: 10.5px;
  color: var(--accent);
  cursor: pointer;
}

.add:hover {
  background: var(--accent-soft);
}

.btns {
  display: flex;
  gap: 6px;
}

.cancel,
.save {
  padding: 4px 11px;
  border-radius: 7px;
  font-size: 10.5px;
  cursor: pointer;
}

.cancel {
  border: 1px solid rgba(43, 50, 66, 0.12);
  background: #fff;
  color: #6b7387;
}

.save {
  border: 0;
  background: var(--accent);
  color: #fff;
  font-weight: 600;
}

.save:hover {
  filter: brightness(1.06);
}
</style>

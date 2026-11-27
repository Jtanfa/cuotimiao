<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useMockAgent } from "./useMockAgent";
import type { PetMood } from "../pet/lines";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
}>();

const emit = defineEmits<{ close: []; mood: [mood: PetMood] }>();

const { messages, streaming, send, clear, greet } = useMockAgent((mood) =>
  emit("mood", mood),
);

const draft = ref("");
const listRef = ref<HTMLDivElement>();
const inputRef = ref<HTMLTextAreaElement>();
const viewport = ref({ w: window.innerWidth, h: window.innerHeight });

const PANEL_W = 396;
const PANEL_H = 566;

const compact = computed(() => viewport.value.w < 920);

const panelStyle = computed(() => {
  const { w: vw, h: vh } = viewport.value;
  const a = props.anchor;
  const width = compact.value ? Math.min(520, vw - 32) : PANEL_W;
  const height = Math.max(380, Math.min(PANEL_H, vh - 96));

  let left: number;
  if (compact.value) {
    left = (vw - width) / 2;
  } else {
    // 默认贴在宠物左侧；左边放不下就翻到右边
    left = a.x + a.w / 2 - 172 - width;
    if (left < 16) left = a.x + a.w / 2 + 172;
    left = Math.max(16, Math.min(left, vw - width - 16));
  }

  let top = a.y + a.h - height - 34;
  top = Math.max(48, Math.min(top, vh - height - 16));

  return {
    left: `${Math.round(left)}px`,
    top: `${Math.round(top)}px`,
    width: `${Math.round(width)}px`,
    height: `${Math.round(height)}px`,
  };
});

const suggests = ["今天复习什么？", "找找导数的错题", "帮我排个计划"];

const hasUserMessage = computed(() =>
  messages.value.some((m) => m.role === "user"),
);

const statusText = computed(() => {
  if (streaming.value) return "正在思考…";
  if (messages.value.length === 0) return "在线 · 随时可以问我";
  return "在线";
});

function isStreamingTail(id: string) {
  return streaming.value && messages.value[messages.value.length - 1]?.id === id;
}

function submit(preset?: string) {
  const text = (preset ?? draft.value).trim();
  if (!text || streaming.value) return;
  draft.value = "";
  resizeInput();
  void send(text);
}

function resizeInput() {
  const el = inputRef.value;
  if (!el) return;
  el.style.height = "auto";
  el.style.height = `${Math.min(el.scrollHeight, 108)}px`;
}

function scrollToBottom() {
  const el = listRef.value;
  if (!el) return;
  el.scrollTop = el.scrollHeight;
  // 内容刚插入时高度还没稳定，下一帧再贴一次底
  requestAnimationFrame(() => {
    el.scrollTop = el.scrollHeight;
  });
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === "Escape") emit("close");
}

function onResize() {
  viewport.value = { w: window.innerWidth, h: window.innerHeight };
}

function askAbout(card: { stem: string }) {
  submit(`帮我讲讲这道题：${card.stem.slice(0, 14)}…`);
}

watch(
  () => [messages.value, streaming.value],
  () => nextTick(scrollToBottom),
  { deep: true },
);

watch(
  () => props.open,
  async (open) => {
    if (!open) return;
    greet("嗨，我是错题喵～ 想查错题、排复习计划，直接跟我说就行。");
    await nextTick();
    inputRef.value?.focus();
    scrollToBottom();
  },
);

onMounted(() => {
  window.addEventListener("resize", onResize);
  window.addEventListener("keydown", onKeydown);
});

onBeforeUnmount(() => {
  window.removeEventListener("resize", onResize);
  window.removeEventListener("keydown", onKeydown);
});
</script>

<template>
  <Transition name="panel">
    <section v-if="open" class="chat" :style="panelStyle" @pointerdown.stop>
      <header class="head">
        <div class="avatar">🐾</div>
        <div class="who">
          <div class="name">
            错题喵
            <span class="badge">AGENT</span>
          </div>
          <div class="status">
            <i class="live" :class="{ busy: streaming }" />
            {{ statusText }}
          </div>
        </div>
        <button class="icon-btn" title="新对话" @click="clear">⟲</button>
        <button class="icon-btn" title="关闭" @click="emit('close')">✕</button>
      </header>

      <div ref="listRef" class="list">
        <div v-if="messages.length === 0" class="empty">
          <div class="empty-emoji">📚</div>
          <p class="empty-title">今天想先解决哪道题？</p>
          <p class="empty-sub">
            我可以帮你翻错题、讲思路、排复习计划。<br />
            也可以把题目图片直接拖到我身上。
          </p>
        </div>

        <div
          v-for="m in messages"
          :key="m.id"
          class="row"
          :class="m.role"
        >
          <div v-if="m.role === 'assistant'" class="dot">🐾</div>

          <div v-if="m.role === 'user'" class="bubble">{{ m.text }}</div>

          <div v-else class="content">
            <div
              v-if="m.tool"
              class="tool"
              :class="m.tool.status"
            >
              <i v-if="m.tool.status === 'running'" class="spin" />
              <span v-else class="check">✓</span>
              <span class="tool-label">{{ m.tool.label }}</span>
              <span v-if="m.tool.detail" class="tool-detail">{{ m.tool.detail }}</span>
            </div>

            <p v-if="m.text" class="text">
              {{ m.text }}<span v-if="isStreamingTail(m.id)" class="caret" />
            </p>

            <div v-if="m.cards?.length" class="cards">
              <article v-for="c in m.cards" :key="c.id" class="card">
                <div class="card-top">
                  <span class="tag">{{ c.subject }}</span>
                  <span class="mastery" :title="`掌握度 ${c.mastery}/3`">
                    <i v-for="n in 3" :key="n" :class="{ on: n <= c.mastery }" />
                  </span>
                </div>
                <p class="stem">{{ c.stem }}</p>
                <button class="card-act" @click="askAbout(c)">查看解析 →</button>
              </article>
            </div>
          </div>
        </div>
      </div>

      <footer class="composer">
        <div v-if="!hasUserMessage" class="suggests">
          <button
            v-for="s in suggests"
            :key="s"
            type="button"
            @click="submit(s)"
          >
            {{ s }}
          </button>
        </div>

        <div class="input-wrap">
          <textarea
            ref="inputRef"
            v-model="draft"
            rows="1"
            placeholder="问我任何关于错题的问题…"
            @input="resizeInput"
            @keydown.enter.exact.prevent="submit()"
          />
          <button
            class="send"
            :disabled="!draft.trim() || streaming"
            title="发送"
            @click="submit()"
          >
            ↑
          </button>
        </div>

        <div class="foot-hint">Enter 发送 · Shift + Enter 换行</div>
      </footer>
    </section>
  </Transition>
</template>

<style scoped>
.chat {
  position: fixed;
  z-index: 60;
  display: flex;
  flex-direction: column;
  border-radius: 20px;
  background: rgba(252, 253, 255, 0.93);
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow:
    0 28px 64px rgba(23, 32, 52, 0.24),
    0 2px 8px rgba(23, 32, 52, 0.08);
  backdrop-filter: blur(26px) saturate(1.25);
  overflow: hidden;
  color: #2b3242;
}

/* 头部 */
.head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 10px 11px 14px;
  border-bottom: 1px solid rgba(43, 50, 66, 0.07);
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.72),
    rgba(255, 255, 255, 0)
  );
}

.avatar {
  width: 34px;
  height: 34px;
  flex: none;
  display: grid;
  place-items: center;
  font-size: 17px;
  border-radius: 12px;
  background: linear-gradient(145deg, #d3e2ff, #ffe1f0);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.85);
}

.who {
  flex: 1;
  min-width: 0;
}

.name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13.5px;
  font-weight: 650;
  letter-spacing: 0.01em;
}

.badge {
  padding: 2px 6px;
  border-radius: 6px;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.08em;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
}

.status {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 2px;
  font-size: 11.5px;
  color: #8b93a7;
}

.live {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.14);
}

.live.busy {
  background: #f59e0b;
  box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.16);
  animation: pulse 1s ease-in-out infinite;
}

.icon-btn {
  width: 28px;
  height: 28px;
  flex: none;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #8b93a7;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.icon-btn:hover {
  background: rgba(43, 50, 66, 0.07);
  color: #2b3242;
}

/* 消息列表 */
.list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 14px 8px;
  display: flex;
  flex-direction: column;
  gap: 15px;
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.18) transparent;
}

.list::-webkit-scrollbar {
  width: 6px;
}

.list::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.16);
}

.row {
  display: flex;
  gap: 8px;
}

.row.user {
  justify-content: flex-end;
}

.dot {
  width: 24px;
  height: 24px;
  flex: none;
  display: grid;
  place-items: center;
  margin-top: 2px;
  border-radius: 50%;
  font-size: 12px;
  background: linear-gradient(145deg, #e8f0ff, #ffe6f2);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.8);
}

.content {
  flex: 1;
  min-width: 0;
}

.text {
  margin: 6px 0 0;
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.caret {
  display: inline-block;
  width: 6px;
  height: 13px;
  margin-left: 1px;
  vertical-align: -2px;
  border-radius: 2px;
  background: #4a6cf7;
  animation: blink 0.9s steps(2, start) infinite;
}

.bubble {
  max-width: 78%;
  padding: 9px 13px;
  border-radius: 14px 14px 4px 14px;
  background: linear-gradient(145deg, #4f7cff, #6a5cff);
  color: #fff;
  font-size: 13px;
  line-height: 1.62;
  white-space: pre-wrap;
  word-break: break-word;
  box-shadow: 0 6px 16px rgba(79, 124, 255, 0.28);
}

/* 工具步骤 */
.tool {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  max-width: 100%;
  padding: 5px 10px 5px 7px;
  border-radius: 9px;
  font-size: 11.5px;
  color: #4a5670;
  background: rgba(74, 108, 247, 0.07);
  border: 1px solid rgba(74, 108, 247, 0.14);
}

.tool.running {
  background: rgba(245, 158, 11, 0.08);
  border-color: rgba(245, 158, 11, 0.2);
}

.spin {
  width: 11px;
  height: 11px;
  flex: none;
  border-radius: 50%;
  border: 1.6px solid rgba(245, 158, 11, 0.25);
  border-top-color: #f59e0b;
  animation: spin 0.7s linear infinite;
}

.check {
  color: #16a34a;
  font-weight: 700;
  font-size: 11px;
}

.tool-label {
  font-weight: 550;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tool-detail {
  color: #8b93a7;
  white-space: nowrap;
}

/* 错题卡片 */
.cards {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}

.card {
  padding: 10px 12px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 2px 6px rgba(23, 32, 52, 0.05);
  transition: box-shadow 0.18s ease, transform 0.18s ease;
}

.card:hover {
  transform: translateY(-1px);
  box-shadow: 0 8px 18px rgba(23, 32, 52, 0.1);
}

.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.tag {
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
}

.mastery {
  display: flex;
  gap: 3px;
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

.stem {
  display: -webkit-box;
  margin: 0;
  overflow: hidden;
  font-size: 12px;
  line-height: 1.6;
  color: #3c4459;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.card-act {
  margin-top: 8px;
  padding: 0;
  border: 0;
  background: none;
  font-size: 11.5px;
  color: #4a6cf7;
  cursor: pointer;
}

.card-act:hover {
  text-decoration: underline;
}

/* 空状态 */
.empty {
  margin: auto;
  padding: 24px 12px 8px;
  text-align: center;
}

.empty-emoji {
  font-size: 34px;
  line-height: 1;
  filter: drop-shadow(0 6px 12px rgba(23, 32, 52, 0.14));
}

.empty-title {
  margin: 12px 0 6px;
  font-size: 13.5px;
  font-weight: 600;
}

.empty-sub {
  margin: 0;
  font-size: 12px;
  line-height: 1.75;
  color: #8b93a7;
}

/* 输入区 */
.composer {
  padding: 10px 12px 12px;
  border-top: 1px solid rgba(43, 50, 66, 0.07);
  background: rgba(255, 255, 255, 0.55);
}

.suggests {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.suggests button {
  padding: 5px 10px;
  border: 1px solid rgba(74, 108, 247, 0.18);
  border-radius: 999px;
  background: rgba(74, 108, 247, 0.06);
  font-size: 11.5px;
  color: #4a6cf7;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s ease;
}

.suggests button:hover {
  background: rgba(74, 108, 247, 0.12);
}

.suggests button:active {
  transform: scale(0.96);
}

.input-wrap {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 8px 8px 8px 12px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.1);
  box-shadow: inset 0 1px 2px rgba(23, 32, 52, 0.04);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.input-wrap:focus-within {
  border-color: rgba(74, 108, 247, 0.5);
  box-shadow:
    0 0 0 3px rgba(74, 108, 247, 0.1),
    inset 0 1px 2px rgba(23, 32, 52, 0.03);
}

textarea {
  flex: 1;
  min-height: 20px;
  max-height: 108px;
  padding: 4px 0;
  border: 0;
  outline: 0;
  resize: none;
  background: transparent;
  font: inherit;
  font-size: 13px;
  line-height: 1.55;
  color: #2b3242;
}

textarea::placeholder {
  color: #a3aab9;
}

.send {
  width: 30px;
  height: 30px;
  flex: none;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  background: #4a6cf7;
  color: #fff;
  font-size: 15px;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s ease;
}

.send:hover:not(:disabled) {
  background: #3b5bee;
}

.send:active:not(:disabled) {
  transform: scale(0.94);
}

.send:disabled {
  background: rgba(43, 50, 66, 0.12);
  color: rgba(255, 255, 255, 0.85);
  cursor: not-allowed;
}

.foot-hint {
  margin-top: 6px;
  font-size: 10.5px;
  color: #a3aab9;
  text-align: center;
}

/* 进出场 */
.panel-enter-active,
.panel-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.panel-enter-from,
.panel-leave-to {
  opacity: 0;
  transform: translateY(10px) scale(0.96);
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@keyframes blink {
  50% {
    opacity: 0;
  }
}

@keyframes pulse {
  50% {
    opacity: 0.45;
  }
}
</style>

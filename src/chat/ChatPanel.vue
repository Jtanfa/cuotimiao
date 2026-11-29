<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import {
  useChatSessions,
  type ChatConversation,
  type ChatMessage,
} from "./useChatSessions";
import { renderMarkdown } from "./markdown";
import { useAnchoredPanel } from "../ui/useAnchoredPanel";
import type { PetMood } from "../pet/lines";
import type { ChatMistakeCardDto } from "../api";
import { chaptersOf, loadSubjects, subjectStore } from "../data/store";

const props = defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  /** 桌宠当前科目，发消息时一起带给 agent 做上下文 */
  subject: number;
}>();

const emit = defineEmits<{
  close: [];
  mood: [mood: PetMood];
  rect: [rect: { x: number; y: number; w: number; h: number }];
  detail: [card: ChatMistakeCardDto];
  recognizeImage: [
    payload: {
      file: File;
      rect: { x: number; y: number; w: number; h: number } | null;
    },
  ];
}>();

const {
  conversations,
  activeId,
  messages,
  streaming,
  activeStreaming,
  loadingList,
  loadingMessages,
  listError,
  bootstrap,
  ensureActive,
  newConversation,
  selectConversation,
  deleteConversation,
  send,
  resume,
} = useChatSessions((mood) => emit("mood", mood));

const draft = ref("");
const drawerOpen = ref(false);
const listRef = ref<HTMLDivElement>();
const inputRef = ref<HTMLTextAreaElement>();

const { panelStyle } = useAnchoredPanel({
  anchor: () => props.anchor,
  width: 396,
  height: 566,
  minHeight: 380,
  compactWidth: 520,
});

/** 标题栏拖动偏移；聊天窗可以在整块屏幕内移动 */
const dragOffset = reactive({ x: 0, y: 0 });
const panelDragging = ref(false);
let dragStartX = 0;
let dragStartY = 0;
let dragOriginX = 0;
let dragOriginY = 0;

const panelPosition = computed(() => {
  const style = panelStyle.value;
  return {
    ...style,
    left: `calc(${style.left} + ${dragOffset.x}px)`,
    top: `calc(${style.top} + ${dragOffset.y}px)`,
  };
});

function onHeaderDragStart(e: PointerEvent) {
  if ((e.target as HTMLElement).closest("button, input, textarea, select, a")) {
    return;
  }
  panelDragging.value = true;
  dragStartX = e.clientX;
  dragStartY = e.clientY;
  dragOriginX = dragOffset.x;
  dragOriginY = dragOffset.y;
  try {
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  } catch {
    /* 合成事件可能没有有效 pointerId */
  }
}

function onHeaderDragMove(e: PointerEvent) {
  if (!panelDragging.value) return;
  dragOffset.x = dragOriginX + e.clientX - dragStartX;
  dragOffset.y = dragOriginY + e.clientY - dragStartY;
}

function onHeaderDragEnd(e: PointerEvent) {
  if (!panelDragging.value) return;
  panelDragging.value = false;
  try {
    (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
  } catch {
    /* 指针已释放 */
  }
}

function emitRect() {
  const el = shell.value;
  if (!props.open || !el) return;
  // 用布局尺寸而不是 getBoundingClientRect，避免进出场动画的 scale 让位置偏小
  emit("rect", {
    x: el.offsetLeft,
    y: el.offsetTop,
    w: el.offsetWidth,
    h: el.offsetHeight,
  });
}

watch(
  () => [props.open, props.anchor.x, props.anchor.y, dragOffset.x, dragOffset.y] as const,
  () => {
    if (props.open) void nextTick(emitRect);
  },
  { immediate: true },
);

/** 窗口尺寸变化后面板位置会重算，也要同步给其他浮窗做避让 */
watch(
  () => [panelStyle.value.left, panelStyle.value.top, panelStyle.value.width, panelStyle.value.height] as const,
  () => {
    if (props.open) void nextTick(emitRect);
  },
);

const hasPending = computed(() =>
  messages.value.some((m) => m.pendingAction?.status === "pending"),
);

const statusText = computed(() => {
  if (activeStreaming.value) return "正在思考…";
  if (loadingMessages.value) return "正在加载…";
  if (listError.value) return "连接后端失败";
  if (hasPending.value) return "等你确认录入";
  if (messages.value.length === 0) return "在线 · 随时可以问我";
  return "在线";
});

const sortedConversations = computed(() =>
  [...conversations.value].sort(
    (a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime(),
  ),
);

function isStreamingTail(id: number) {
  return (
    activeStreaming.value &&
    messages.value[messages.value.length - 1]?.id === id
  );
}

function formatConversationTime(ts: string | number) {
  const date = new Date(ts);
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  const sameDay =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate();
  if (sameDay) return `今天 ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日`;
}

function previewOf(conversation: ChatConversation) {
  return conversation.preview || "还没有消息";
}

async function startNewConversation() {
  await newConversation(props.subject);
  drawerOpen.value = false;
  draft.value = "";
  resizeInput();
  await nextTick();
  inputRef.value?.focus();
  scrollToBottom();
}

async function pickConversation(id: string | number) {
  await selectConversation(Number(id));
  drawerOpen.value = false;
  await nextTick();
  inputRef.value?.focus();
  scrollToBottom();
}

async function removeConversation(id: string | number) {
  await deleteConversation(Number(id));
  await nextTick();
  scrollToBottom();
}

function submit() {
  if (hasPending.value) return;
  const text = draft.value.trim();
  if (!text || streaming.value) return;
  draft.value = "";
  resizeInput();
  void send(text, props.subject).then(() => {
    if (!drawerOpen.value) void nextTick(scrollToBottom);
  });
}

/** 拖入或粘贴进来的图片先问一句，用户点「是」才去识别 */
const pendingImage = ref<{ file: File; url: string } | null>(null);
const dragDepth = ref(0);
const shell = ref<HTMLElement>();

function clipboardImage(event: ClipboardEvent): File | null {
  const data = event.clipboardData;
  if (!data) return null;
  for (const item of data.items ?? []) {
    if (item.kind === "file" && item.type.startsWith("image/")) {
      return item.getAsFile();
    }
  }
  for (const file of data.files ?? []) {
    if (file.type.startsWith("image/")) return file;
  }
  return null;
}

function clearPendingImage() {
  if (pendingImage.value?.url) URL.revokeObjectURL(pendingImage.value.url);
  pendingImage.value = null;
}

function acceptImage(file: File | null | undefined) {
  if (!file || !file.type.startsWith("image/")) return;
  clearPendingImage();
  pendingImage.value = { file, url: URL.createObjectURL(file) };
}

function onPaste(event: ClipboardEvent) {
  const file = clipboardImage(event);
  if (!file) return;
  event.preventDefault();
  acceptImage(file);
}

function onDragEnter(event: DragEvent) {
  event.preventDefault();
  dragDepth.value += 1;
}

function onDragOver(event: DragEvent) {
  event.preventDefault();
  if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
}

function onDragLeave() {
  dragDepth.value = Math.max(0, dragDepth.value - 1);
}

function onDropImage(event: DragEvent) {
  event.preventDefault();
  event.stopPropagation();
  dragDepth.value = 0;
  const files = Array.from(event.dataTransfer?.files ?? []);
  acceptImage(files.find((file) => file.type.startsWith("image/")));
}

function dismissPendingImage() {
  clearPendingImage();
}

function confirmPendingImage() {
  const current = pendingImage.value;
  if (!current) return;
  const file = current.file;
  const box = shell.value?.getBoundingClientRect();
  const rect = box
    ? { x: box.x, y: box.y, w: box.width, h: box.height }
    : null;
  clearPendingImage();
  emit("recognizeImage", { file, rect });
}

function openMistake(card: ChatMistakeCardDto) {
  emit("detail", card);
}

/** 确认卡片里让用户补全 / 修改科目和章节，避免录进错误科目 */
interface PendingPick {
  subjectId: number;
  chapterName: string;
  creating: boolean;
  newChapter: string;
  error: string;
}

const pendingPicks = reactive<Record<number, PendingPick>>({});

/** 这些工具会改科目 / 章节目录，出现后重新拉一次，菜单和确认卡片才能看到新内容 */
const CATALOG_TOOLS = new Set(["create_subject", "create_chapter", "create_mistake"]);
const catalogSynced = new Set<number>();

function syncCatalog(list: ChatMessage[]) {
  for (const item of list) {
    if (catalogSynced.has(item.id)) continue;
    if (!(item.tools ?? []).some((tool) => CATALOG_TOOLS.has(tool.name))) continue;
    catalogSynced.add(item.id);
    void loadSubjects(true).catch(() => {
      catalogSynced.delete(item.id);
    });
  }
}

function makePick(m: ChatMessage): PendingPick {
  const draft = m.pendingAction!.draft;
  return {
    subjectId: draft.subjectId ?? props.subject,
    chapterName: draft.chapter,
    creating: draft.createChapter,
    newChapter: draft.createChapter ? draft.chapter : "",
    error: "",
  };
}

function syncPicks(list: ChatMessage[]) {
  for (const item of list) {
    if (item.pendingAction?.status !== "pending") continue;
    if (!pendingPicks[item.id]) pendingPicks[item.id] = makePick(item);
  }
}

watch(
  messages,
  (list) => {
    syncPicks(list);
    syncCatalog(list);
  },
  { deep: true, immediate: true },
);

function pickFor(m: ChatMessage): PendingPick {
  const existing = pendingPicks[m.id];
  if (existing) return existing;
  const pick = makePick(m);
  pendingPicks[m.id] = pick;
  return pick;
}

function pickChapterName(m: ChatMessage) {
  const pick = pickFor(m);
  return (pick.creating ? pick.newChapter : pick.chapterName).trim();
}

/** 切换科目后章节列表会变，默认落到该科目的第一个章节 */
function onPickSubject(m: ChatMessage) {
  const pick = pickFor(m);
  const chapters = chaptersOf(pick.subjectId);
  pick.chapterName = chapters[0]?.name ?? "";
  pick.creating = chapters.length === 0;
  pick.newChapter = "";
  pick.error = "";
}

function startNewChapter(m: ChatMessage) {
  const pick = pickFor(m);
  pick.creating = true;
  pick.newChapter = "";
  pick.chapterName = "";
  pick.error = "";
}

function backToExistingChapter(m: ChatMessage) {
  const pick = pickFor(m);
  const chapters = chaptersOf(pick.subjectId);
  pick.creating = chapters.length === 0;
  pick.chapterName = chapters[0]?.name ?? "";
  pick.newChapter = "";
  pick.error = "";
}

function creatingChapter(m: ChatMessage) {
  const name = pickChapterName(m);
  if (!name) return false;
  return !chaptersOf(pickFor(m).subjectId).some((item) => item.name === name);
}

function confirmPending(m: ChatMessage, approved: boolean) {
  if (streaming.value) return;
  const done = () => {
    if (!drawerOpen.value) void nextTick(scrollToBottom);
  };
  if (!approved) {
    void resume(false).then(done);
    return;
  }
  const pick = pickFor(m);
  const subject = subjectStore.list.find((item) => item.id === pick.subjectId);
  if (!subject) {
    pick.error = "请先选择科目";
    return;
  }
  const chapterName = pickChapterName(m);
  if (!chapterName) {
    pick.error = pick.creating ? "请填写新章节名称" : "请先选择章节";
    return;
  }
  if (chapterName.length > 12) {
    pick.error = "章节名称最多 12 个字";
    return;
  }
  pick.error = "";
  // 总是把确认过的科目 / 章节回传给后端，确保写入的位置就是用户看到的位置
  void resume(true, { subjectName: subject.name, chapterName }).then(done);
}

function pendingLabel(status: "pending" | "approved" | "canceled") {
  if (status === "approved") return "已录入";
  if (status === "canceled") return "已取消";
  return "等待确认";
}

function optionLetter(index: number) {
  return String.fromCharCode(65 + index);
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
  if (e.key !== "Escape") return;
  if (drawerOpen.value) {
    drawerOpen.value = false;
    return;
  }
  emit("close");
}

watch(
  () => [messages.value, streaming.value],
  () => nextTick(scrollToBottom),
  { deep: true },
);

watch(
  () => props.open,
  async (open) => {
    if (!open) {
      drawerOpen.value = false;
      dragDepth.value = 0;
      dragOffset.x = 0;
      dragOffset.y = 0;
      clearPendingImage();
      return;
    }
    dragOffset.x = 0;
    dragOffset.y = 0;
    await ensureActive();
    await nextTick();
    inputRef.value?.focus();
    scrollToBottom();
  },
);

onMounted(() => {
  void bootstrap();
  window.addEventListener("keydown", onKeydown);
});

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
  clearPendingImage();
});
</script>

<template>
  <Transition name="panel">
    <section
      v-if="open"
      ref="shell"
      class="chat"
      :style="panelPosition"
      @pointerdown.stop
      @paste="onPaste"
      @dragenter.prevent="onDragEnter"
      @dragover.prevent="onDragOver"
      @dragleave="onDragLeave"
      @drop.prevent.stop="onDropImage"
    >
      <div v-if="dragDepth > 0" class="drop-mask">
        松开鼠标，识别这张题目图片
      </div>
      <div
        class="drawer-scrim"
        :class="{ show: drawerOpen }"
        @click="drawerOpen = false"
      />

      <aside class="drawer" :class="{ open: drawerOpen }">
        <header class="drawer-head">
          <div class="drawer-titles">
            <strong>对话记录</strong>
            <span>{{ conversations.length }} 个会话</span>
          </div>
          <button
            type="button"
            class="drawer-close"
            title="收起对话记录"
            @click="drawerOpen = false"
          >
            ‹
          </button>
        </header>

        <button type="button" class="drawer-new" @click="startNewConversation">
          ＋ 新增对话
        </button>

        <div v-if="sortedConversations.length === 0" class="drawer-empty">
          {{ loadingList ? "正在加载对话记录…" : "还没有历史对话，聊几句就会记在这里。" }}
        </div>

        <div v-else class="drawer-list">
          <div
            v-for="c in sortedConversations"
            :key="c.id"
            class="conv"
            :class="{ on: c.id === activeId }"
          >
            <button
              type="button"
              class="conv-main"
              @click="pickConversation(c.id)"
            >
              <span class="conv-title">{{ c.title }}</span>
              <span class="conv-preview">{{ previewOf(c) }}</span>
              <span class="conv-meta">
                {{ formatConversationTime(c.updatedAt) }} ·
                {{ c.messageCount }} 条
              </span>
            </button>
            <button
              type="button"
              class="conv-del"
              title="删除这段对话"
              @click.stop="removeConversation(c.id)"
            >
              ✕
            </button>
          </div>
        </div>
      </aside>

      <header
        class="head"
        :class="{ dragging: panelDragging }"
        @pointerdown="onHeaderDragStart"
        @pointermove="onHeaderDragMove"
        @pointerup="onHeaderDragEnd"
        @pointercancel="onHeaderDragEnd"
      >
        <div class="avatar">🐾</div>
        <div class="who">
          <div class="name">
            错题喵
            <span class="badge">AGENT</span>
          </div>
          <div class="status">
            <i class="live" :class="{ busy: activeStreaming }" />
            {{ statusText }}
          </div>
        </div>
        <button
          type="button"
          class="icon-btn"
          :class="{ on: drawerOpen }"
          title="历史对话"
          @click="drawerOpen = !drawerOpen"
        >
          <svg
            class="hist-ico"
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            stroke-width="1.4"
            stroke-linecap="round"
            aria-hidden="true"
          >
            <path d="M3 4.5h10M3 8h10M3 11.5h6" />
          </svg>
        </button>
        <button
          type="button"
          class="icon-btn new-btn"
          title="新增对话"
          @click="startNewConversation"
        >
          ＋
        </button>
        <button
          type="button"
          class="icon-btn"
          title="关闭"
          @click="emit('close')"
        >
          ✕
        </button>
      </header>

      <div ref="listRef" class="list">
        <div v-if="listError" class="list-error">{{ listError }}</div>

        <div v-if="messages.length === 0" class="empty">
          <div class="empty-emoji">📚</div>
          <p class="empty-title">今天想先解决哪道题？</p>
          <p class="empty-sub">
            我可以帮你翻错题、讲思路、排复习计划，<br />
            也可以直接在输入框里粘贴题目截图。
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
              v-for="(t, ti) in m.tools ?? []"
              :key="`${m.id}-${ti}`"
              class="tool"
              :class="t.status"
            >
              <i v-if="t.status === 'running'" class="spin" />
              <span v-else class="check">✓</span>
              <span class="tool-label">{{ t.label }}</span>
              <span v-if="t.detail" class="tool-detail">{{ t.detail }}</span>
            </div>

            <div v-if="m.text" class="text md" :class="{ failed: m.failed }">
              <span class="md-body" v-html="renderMarkdown(m.text)" />
              <span v-if="isStreamingTail(m.id)" class="caret" />
            </div>

            <div v-if="m.cards?.length" class="cards">
              <article
                v-for="card in m.cards"
                :key="`card-${m.id}-${card.id}`"
                class="chat-card"
              >
                <div class="chat-card-tags">
                  <span class="chat-card-chapter">{{ card.chapter }}</span>
                  <span class="chat-card-topic">{{ card.topic }}</span>
                  <span class="chat-card-state" :class="{ done: card.understood }">
                    {{ card.understood ? "已掌握" : "待巩固" }}
                  </span>
                </div>
                <p class="chat-card-stem">{{ card.stem }}</p>
                <button
                  type="button"
                  class="card-act"
                  @click="openMistake(card)"
                >
                  查看详情 →
                </button>
              </article>
            </div>

            <div
              v-if="m.pendingAction"
              class="pending"
              :class="m.pendingAction.status"
            >
              <div class="pending-head">
                <strong>请确认这道错题</strong>
                <span class="pending-state">
                  {{ pendingLabel(m.pendingAction.status) }}
                </span>
              </div>
              <div
                v-if="m.pendingAction.status === 'pending'"
                class="pending-scope"
              >
                <div class="pending-field">
                  <span>科目</span>
                  <select
                    v-model.number="pickFor(m).subjectId"
                    :disabled="streaming"
                    @change="onPickSubject(m)"
                  >
                    <option
                      v-for="subject in subjectStore.list"
                      :key="`pick-${m.id}-${subject.id}`"
                      :value="subject.id"
                    >
                      {{ subject.name }}
                    </option>
                  </select>
                </div>
                <div class="pending-field">
                  <span>章节</span>
                  <template v-if="pickFor(m).creating">
                    <input
                      v-model="pickFor(m).newChapter"
                      maxlength="12"
                      placeholder="新章节名称"
                      :disabled="streaming"
                    />
                    <button
                      type="button"
                      class="pick-mini"
                      @click="backToExistingChapter(m)"
                    >
                      选已有
                    </button>
                  </template>
                  <template v-else>
                    <select
                      v-model="pickFor(m).chapterName"
                      :disabled="streaming"
                    >
                      <option value="" disabled>请选择章节</option>
                      <option
                        v-for="chapter in chaptersOf(pickFor(m).subjectId)"
                        :key="`pick-chapter-${m.id}-${chapter.id}`"
                        :value="chapter.name"
                      >
                        {{ chapter.name }}
                      </option>
                    </select>
                    <button
                      type="button"
                      class="pick-mini"
                      @click="startNewChapter(m)"
                    >
                      ＋ 新建
                    </button>
                  </template>
                </div>
                <p v-if="pickFor(m).error" class="pick-error">
                  {{ pickFor(m).error }}
                </p>
                <div class="pending-tags">
                  <span class="chat-card-topic">
                    {{ m.pendingAction.draft.topic }}
                  </span>
                </div>
              </div>
              <div v-else class="pending-tags">
                <span class="chat-card-chapter">
                  {{ m.pendingAction.draft.subject }}
                </span>
                <span class="chat-card-chapter">
                  {{ m.pendingAction.draft.chapter }}
                </span>
                <span class="chat-card-topic">
                  {{ m.pendingAction.draft.topic }}
                </span>
              </div>
              <p class="pending-stem">{{ m.pendingAction.draft.stem }}</p>
              <div
                v-if="
                  m.pendingAction.draft.type === 'choice' &&
                  m.pendingAction.draft.options.length
                "
                class="pending-options"
              >
                <span
                  v-for="(option, oi) in m.pendingAction.draft.options"
                  :key="`pending-${m.id}-${oi}`"
                >
                  {{ optionLetter(oi) }}. {{ option }}
                </span>
              </div>
              <div
                v-if="m.pendingAction.draft.type === 'composite'"
                class="pending-composite"
              >
                共 {{ m.pendingAction.draft.subQuestions.length }} 个小问，确认后会完整入库
              </div>
              <div v-else class="pending-answers">
                <div>
                  <span>我的答案</span>
                  <p>{{ m.pendingAction.draft.myAnswer || "—" }}</p>
                </div>
                <div>
                  <span>正确答案</span>
                  <p>{{ m.pendingAction.draft.correctAnswer || "—" }}</p>
                </div>
              </div>
              <p
                v-if="
                  m.pendingAction.status === 'pending' && creatingChapter(m)
                "
                class="pending-hint"
              >
                章节「{{ pickChapterName(m) }}」还不存在，确认后会自动创建
              </p>
              <div
                v-if="m.pendingAction.status === 'pending'"
                class="pending-actions"
              >
                <button
                  type="button"
                  class="pending-cancel"
                  :disabled="streaming"
                  @click="confirmPending(m, false)"
                >
                  取消
                </button>
                <button
                  type="button"
                  class="pending-ok"
                  :disabled="streaming"
                  @click="confirmPending(m, true)"
                >
                  确认录入
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <footer class="composer">
        <div v-if="pendingImage" class="paste-tip">
          <img class="paste-thumb" :src="pendingImage.url" alt="待识别的图片" />
          <div class="paste-copy">
            <strong>识别这张图片为题目吗？</strong>
            <span>{{ pendingImage.file.name || "待识别的图片" }}</span>
          </div>
          <div class="paste-actions">
            <button type="button" class="paste-no" @click="dismissPendingImage">
              否
            </button>
            <button type="button" class="paste-yes" @click="confirmPendingImage">
              是
            </button>
          </div>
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
            :disabled="!draft.trim() || streaming || hasPending"
            title="发送"
            @click="submit()"
          >
            ↑
          </button>
        </div>

        <div class="foot-hint">
          {{
            hasPending
              ? "先确认或取消上面的录入卡片"
              : "Enter 发送 · Shift + Enter 换行"
          }}
        </div>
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
  backdrop-filter: blur(26px) saturate(1.25);
  overflow: hidden;
  color: #2b3242;
}

/* 会话记录抽屉 */
.drawer-scrim {
  position: absolute;
  inset: 0;
  z-index: 4;
  background: rgba(23, 32, 52, 0.16);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s ease;
}

.drawer-scrim.show {
  opacity: 1;
  pointer-events: auto;
}

.drawer {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  z-index: 5;
  display: flex;
  flex-direction: column;
  width: 238px;
  background: rgba(251, 252, 255, 0.99);
  border-right: 1px solid rgba(43, 50, 66, 0.08);
  transform: translateX(-100%);
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.drawer.open {
  transform: translateX(0);
}

.drawer-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 13px 10px 10px 14px;
  border-bottom: 1px solid rgba(43, 50, 66, 0.07);
}

.drawer-titles {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.drawer-titles strong {
  font-size: 12.5px;
  font-weight: 650;
  color: #2b3242;
}

.drawer-titles span {
  font-size: 10.5px;
  color: #a3aab9;
}

.drawer-close {
  width: 26px;
  height: 26px;
  flex: none;
  display: grid;
  place-items: center;
  padding-bottom: 2px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #8b93a7;
  font-size: 17px;
  cursor: pointer;
}

.drawer-close:hover {
  background: rgba(43, 50, 66, 0.07);
  color: #2b3242;
}

.drawer-new {
  margin: 10px 10px 6px;
  padding: 8px 10px;
  border: 1px solid rgba(74, 108, 247, 0.2);
  border-radius: 10px;
  background: rgba(74, 108, 247, 0.07);
  font-size: 11.5px;
  font-weight: 600;
  color: #4a6cf7;
  cursor: pointer;
  transition: background 0.15s ease;
}

.drawer-new:hover {
  background: rgba(74, 108, 247, 0.13);
}

.drawer-empty {
  margin: 18px 14px;
  padding: 18px 12px;
  border: 1px dashed rgba(43, 50, 66, 0.14);
  border-radius: 12px;
  font-size: 11px;
  line-height: 1.7;
  color: #a3aab9;
  text-align: center;
}

.drawer-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 4px 8px 12px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.16) transparent;
}

.drawer-list::-webkit-scrollbar {
  width: 5px;
}

.drawer-list::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.14);
}

.conv {
  position: relative;
  border: 1px solid transparent;
  border-radius: 11px;
  transition:
    background 0.15s ease,
    border-color 0.15s ease;
}

.conv:hover {
  background: rgba(43, 50, 66, 0.04);
}

.conv.on {
  border-color: rgba(74, 108, 247, 0.18);
  background: rgba(74, 108, 247, 0.08);
}

.conv-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  padding: 8px 26px 8px 10px;
  border: 0;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.conv-title {
  overflow: hidden;
  font-size: 11.5px;
  font-weight: 600;
  color: #3a4256;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.conv.on .conv-title {
  color: #4a6cf7;
}

.conv-preview {
  overflow: hidden;
  font-size: 10.5px;
  line-height: 1.5;
  color: #8b93a7;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.conv-meta {
  font-size: 9.5px;
  color: #b0b6c2;
}

.conv-del {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 20px;
  height: 20px;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: #b0b6c2;
  font-size: 10px;
  cursor: pointer;
  opacity: 0.45;
  transition:
    opacity 0.15s ease,
    background 0.15s ease,
    color 0.15s ease;
}

.conv:hover .conv-del {
  opacity: 1;
}

.conv-del:hover {
  background: rgba(239, 68, 68, 0.1);
  color: #d95454;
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
  cursor: grab;
  user-select: none;
  touch-action: none;
}

.head.dragging {
  cursor: grabbing;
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
  width: 34px;
  height: 34px;
  flex: none;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 11px;
  background: transparent;
  color: #8b93a7;
  font-size: 16px;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.icon-btn:hover {
  background: rgba(43, 50, 66, 0.07);
  color: #2b3242;
}

.icon-btn.on {
  background: rgba(74, 108, 247, 0.1);
  color: #4a6cf7;
}

.hist-ico {
  width: 16px;
  height: 16px;
}

.new-btn {
  padding-bottom: 2px;
  font-size: 20px;
  font-weight: 400;
  line-height: 1;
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

.text.md {
  white-space: normal;
}

.md :deep(p) {
  margin: 0 0 6px;
}

.md :deep(p:last-child) {
  margin-bottom: 0;
}

.md :deep(strong) {
  font-weight: 650;
  color: #1f2636;
}

.md :deep(ul),
.md :deep(ol) {
  margin: 4px 0 6px;
  padding-left: 18px;
}

.md :deep(li) {
  margin: 2px 0;
}

.md :deep(h3),
.md :deep(h4) {
  margin: 8px 0 4px;
  font-size: 13px;
  font-weight: 650;
}

.md :deep(h3:first-child),
.md :deep(h4:first-child) {
  margin-top: 0;
}

.md :deep(code) {
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(74, 108, 247, 0.08);
  font-size: 12px;
}

.md :deep(a) {
  color: #4a6cf7;
}

.text.failed {
  padding: 7px 10px;
  border-radius: 10px;
  color: #b23b3b;
  background: rgba(239, 68, 68, 0.07);
}

.list-error {
  padding: 7px 10px;
  border: 1px solid rgba(239, 68, 68, 0.18);
  border-radius: 10px;
  background: rgba(239, 68, 68, 0.06);
  font-size: 11.5px;
  line-height: 1.6;
  color: #b23b3b;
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

.chat-card {
  padding: 10px 12px;
  border-radius: 12px;
  background: #fff;
  border: 1px solid rgba(43, 50, 66, 0.08);
  box-shadow: 0 2px 6px rgba(23, 32, 52, 0.05);
  transition: box-shadow 0.18s ease, transform 0.18s ease;
}

.chat-card:hover {
  transform: translateY(-1px);
  box-shadow: 0 8px 18px rgba(23, 32, 52, 0.1);
}

.chat-card-tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.chat-card-chapter {
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 600;
  color: #4a5266;
  background: rgba(43, 50, 66, 0.07);
}

.chat-card-topic {
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 600;
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.1);
}

.chat-card-state {
  margin-left: auto;
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 9.5px;
  font-weight: 600;
  color: #b45309;
  background: rgba(245, 158, 11, 0.12);
}

.chat-card-state.done {
  color: #15803d;
  background: rgba(34, 197, 94, 0.12);
}

.chat-card-stem {
  display: -webkit-box;
  margin: 8px 0 0;
  overflow: hidden;
  font-size: 12px;
  line-height: 1.6;
  color: #3c4459;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  word-break: break-word;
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

/* 人工确认卡片 */
.pending {
  margin-top: 10px;
  padding: 11px 12px;
  border-radius: 12px;
  border: 1px solid rgba(245, 158, 11, 0.3);
  background: rgba(245, 158, 11, 0.06);
}

.pending.approved {
  border-color: rgba(34, 197, 94, 0.3);
  background: rgba(34, 197, 94, 0.06);
}

.pending.canceled {
  border-color: rgba(43, 50, 66, 0.12);
  background: rgba(43, 50, 66, 0.03);
  opacity: 0.78;
}

.pending-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.pending-head strong {
  font-size: 12px;
  font-weight: 650;
  color: #3a4256;
}

.pending-state {
  font-size: 10px;
  font-weight: 600;
  color: #b45309;
}

.pending.approved .pending-state {
  color: #15803d;
}

.pending.canceled .pending-state {
  color: #8b93a7;
}

.pending-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

/* 确认卡片里的科目 / 章节补全 */
.pending-scope {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 9px;
}

.pending-field {
  display: flex;
  align-items: center;
  gap: 7px;
}

.pending-field > span {
  flex: none;
  width: 26px;
  font-size: 10px;
  color: #8b93a7;
}

.pending-field select,
.pending-field input {
  flex: 1;
  min-width: 0;
  padding: 4px 7px;
  border: 1px solid rgba(43, 50, 66, 0.14);
  border-radius: 7px;
  background: #fff;
  font-size: 11.5px;
  color: #3c4459;
}

.pending-field select:disabled,
.pending-field input:disabled {
  opacity: 0.6;
}

.pick-mini {
  flex: none;
  padding: 4px 8px;
  border: 1px solid rgba(74, 108, 247, 0.28);
  border-radius: 7px;
  background: rgba(74, 108, 247, 0.08);
  font-size: 10.5px;
  color: #4a6cf7;
  cursor: pointer;
}

.pick-mini:hover {
  background: rgba(74, 108, 247, 0.14);
}

.pick-error {
  margin: 0;
  font-size: 10.5px;
  color: #d95454;
}

.pending-stem {
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.65;
  color: #3c4459;
  word-break: break-word;
}

.pending-answers {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
}

.pending-options {
  display: flex;
  flex-direction: column;
  gap: 3px;
  margin-top: 8px;
  padding: 7px 9px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.72);
  font-size: 11px;
  line-height: 1.6;
  color: #4a5670;
  word-break: break-word;
}

.pending-answers > div {
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.72);
}

.pending-answers span {
  flex: none;
  font-size: 10px;
  color: #8b93a7;
}

.pending-answers p {
  margin: 0;
  font-size: 11.5px;
  color: #3c4459;
  word-break: break-word;
}

.pending-composite {
  margin-top: 8px;
  padding: 6px 8px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.72);
  font-size: 11px;
  color: #4a5670;
}

.pending-hint {
  margin: 8px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: #b45309;
}

.pending-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 10px;
}

.pending-actions button {
  padding: 5px 12px;
  border-radius: 8px;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.pending-actions button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.pending-cancel {
  border: 1px solid rgba(43, 50, 66, 0.14);
  background: #fff;
  color: #6b7387;
}

.pending-ok {
  border: 0;
  background: #4a6cf7;
  color: #fff;
}

.pending-ok:hover:not(:disabled) {
  background: #3b5bee;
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

.drop-mask {
  position: absolute;
  inset: 8px;
  z-index: 5;
  display: grid;
  place-items: center;
  border: 1.5px dashed rgba(74, 108, 247, 0.55);
  border-radius: 16px;
  background: rgba(74, 108, 247, 0.08);
  font-size: 12px;
  font-weight: 600;
  color: #4a6cf7;
  pointer-events: none;
}

.paste-tip {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
  padding: 8px 10px;
  border: 1px solid rgba(74, 108, 247, 0.2);
  border-radius: 12px;
  background: rgba(74, 108, 247, 0.06);
}

.paste-thumb {
  width: 46px;
  height: 46px;
  flex: none;
  border-radius: 8px;
  object-fit: cover;
  border: 1px solid rgba(43, 50, 66, 0.08);
  background: #fff;
}

.paste-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.paste-copy strong {
  font-size: 11.5px;
  color: #3a4256;
}

.paste-copy span {
  overflow: hidden;
  font-size: 10px;
  color: #8b93a7;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.paste-actions {
  display: flex;
  flex: none;
  gap: 6px;
}

.paste-actions button {
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}

.paste-no {
  border: 1px solid rgba(43, 50, 66, 0.14);
  background: #fff;
  color: #6b7387;
}

.paste-yes {
  border: 0;
  background: #4a6cf7;
  color: #fff;
}

.paste-yes:hover {
  background: #3b5bee;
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

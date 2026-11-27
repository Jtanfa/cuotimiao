<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import DesktopBackdrop from "./desktop/DesktopBackdrop.vue";
import PetWidget from "./pet/PetWidget.vue";
import ChatPanel from "./chat/ChatPanel.vue";
import MistakeBookPanel from "./panels/MistakeBookPanel.vue";
import AnalysisPanel from "./panels/AnalysisPanel.vue";
import ScreenshotPanel from "./panels/ScreenshotPanel.vue";
import TargetPickerDialog from "./panels/TargetPickerDialog.vue";
import { usePetState } from "./pet/usePetState";
import { LINES, pick, type PetMood } from "./pet/lines";
import type { Subject } from "./data/mock";
import { createEmptyStats, subjectStore } from "./data/store";
import {
  captureScreen,
  screenshotErrorText,
} from "./desktop/screenshot";
import type { PanelName } from "./ui/types";

const { mood, bubble, say, setMood } = usePetState();

const activePanel = ref<PanelName>(null);
const subject = ref<Subject>("数学");
const petRect = ref({ x: 0, y: 0, w: 460, h: 620 });

const mistakes = computed(() => subjectStore.mistakes[subject.value] ?? []);
const stats = computed(
  () => subjectStore.stats[subject.value] ?? createEmptyStats(subject.value),
);

const shot = ref<string | null>(null);
const capturing = ref(false);

interface PendingSubmission {
  task: number;
  label: string;
  source: "drop" | "shot";
  preview: string | null;
  objectUrl: string | null;
  file: File | null;
}

const pending = ref<PendingSubmission | null>(null);
const pickerOpen = ref(false);
const pickerDefaultSubject = ref<Subject>("数学");

const pendingPreview = computed(() => pending.value?.preview ?? null);
const pendingLabel = computed(() => pending.value?.label ?? "");

const hintVisible = ref(true);
let hintTimer: number | undefined;
let chatterTimer: number | undefined;

/** 同一时间只允许一道题在识别，结束后（或超时/异常）才解锁 */
const processing = ref(false);
const PROCESS_TIMEOUT = 30_000;
const BUSY_LINE = "上一道题还在处理中，等它结束再交新的吧～";
let activeRun = 0;
let lockTimer: number | undefined;

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function cleanupPending() {
  if (pending.value?.objectUrl) {
    URL.revokeObjectURL(pending.value.objectUrl);
  }
  pending.value = null;
  pickerOpen.value = false;
}

function armLockTimeout(id: number) {
  window.clearTimeout(lockTimer);
  lockTimer = window.setTimeout(() => {
    if (activeRun !== id) return;
    // 超时视为异常退出：让旧流程失效并解锁
    activeRun += 1;
    processing.value = false;
    cleanupPending();
    setMood("confused", 1600);
    say("上一道题处理超时，已经解除锁定，可以重新提交啦～", 4600);
  }, PROCESS_TIMEOUT);
}

/** withTimeout=false 用于先锁住提交位、打开归类框；识别真正开始时再启动超时兜底 */
function acquireTask(withTimeout = true) {
  if (processing.value) return 0;

  const id = ++activeRun;
  processing.value = true;
  if (withTimeout) armLockTimeout(id);
  return id;
}

function releaseTask(id: number) {
  if (activeRun !== id) return;
  activeRun += 1;
  processing.value = false;
  window.clearTimeout(lockTimer);
  lockTimer = undefined;
}

const isTaskAlive = (id: number) => activeRun === id && processing.value;

function busyFeedback() {
  say(BUSY_LINE, 2600);
}

function hideHint() {
  hintVisible.value = false;
  window.clearTimeout(hintTimer);
}

function openChat() {
  hideHint();
  activePanel.value = "chat";
}

function closeChat() {
  activePanel.value = null;
  setMood("idle");
}

function closePanel() {
  activePanel.value = null;
  setMood("idle");
}

function togglePanel(name: Exclude<PanelName, null>) {
  hideHint();
  activePanel.value = activePanel.value === name ? null : name;
  if (activePanel.value === null) setMood("idle");
}

function changeSubject(next: Subject) {
  if (next === subject.value) return;
  if (!subjectStore.list.some((s) => s.id === next)) return;
  subject.value = next;
  hideHint();
  setMood("happy", 1400);
  say(`切到「${next}」啦，错题都重新整理好了～`, 2600);
}

function onTap() {
  hideHint();

  // 再点一次桌宠收起聊天
  if (activePanel.value === "chat") {
    activePanel.value = null;
    setMood("idle");
    return;
  }

  openChat();
  setMood("happy", 1200);
  say(pick(LINES.tap), 2400);
}

function onDoubleTap() {
  hideHint();
  setMood("happy", 1800);
  say(pick(LINES.doubleTap));
}

/** 打开「科目 · 章节」二级框，锁定提交位 */
function startSubmission(
  source: "drop" | "shot",
  label: string,
  preview: string | null,
  objectUrl: string | null,
  file: File | null = null,
): boolean {
  const task = acquireTask(false);
  if (!task) {
    busyFeedback();
    return false;
  }

  pending.value = { task, label, source, preview, objectUrl, file };
  pickerDefaultSubject.value = subject.value;
  pickerOpen.value = true;
  setMood("idle");
  say("先给这道题选个科目和章节吧～", 2600);
  return true;
}

/** 归类完成后走识别流程（锁在提交时已经拿到） */
async function runRecognition(
  label: string,
  target: { subject: string; chapter: string },
  task: number,
) {
  hideHint();

  try {
    setMood("thinking");
    say(pick(LINES.drop), 1500);
    await wait(1500);
    if (!isTaskAlive(task)) return;

    say(pick(LINES.thinking), 1600);
    await wait(1700);
    if (!isTaskAlive(task)) return;

    say(`这张「${label}」看起来是道题……`, 2200);
    await wait(2200);
    if (!isTaskAlive(task)) return;

    setMood("happy", 2600);
    say(
      `识别功能还没接上哦，等后端好了我就能把它放进「${target.subject} / ${target.chapter}」啦～`,
      5200,
    );
  } catch {
    if (isTaskAlive(task)) {
      setMood("confused", 2000);
      say("处理出错了，已经解除锁定，可以重新提交～", 4200);
    }
  } finally {
    releaseTask(task);
  }
}

function onTargetConfirm(target: { subject: string; chapter: string }) {
  const current = pending.value;
  if (!current) {
    pickerOpen.value = false;
    return;
  }
  if (!isTaskAlive(current.task)) {
    cleanupPending();
    return;
  }

  const { task, label, objectUrl } = current;
  if (subjectStore.list.some((s) => s.id === target.subject)) {
    subject.value = target.subject;
  }

  pickerOpen.value = false;
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  pending.value = null;
  activePanel.value = null;

  armLockTimeout(task);
  void runRecognition(label, target, task);
}

function onTargetCancel() {
  const task = pending.value?.task;
  cleanupPending();
  if (task) releaseTask(task);
  setMood("idle");
}

function onFileDrop(file: File) {
  if (processing.value) {
    busyFeedback();
    return;
  }

  const url = URL.createObjectURL(file);
  if (!startSubmission("drop", file.name, url, url, file)) {
    URL.revokeObjectURL(url);
  }
}

/** 截图：网页版走 getDisplayMedia，Windows / macOS 由浏览器弹窗选择屏幕 */
async function onScreenshot() {
  if (capturing.value) return;

  // 处理中不允许再开新的截图；上一道题结束/异常解锁后才能继续
  if (processing.value) {
    busyFeedback();
    return;
  }

  capturing.value = true;
  hideHint();
  setMood("thinking");
  say("准备截图…在弹出的窗口里选题目所在的屏幕或窗口", 3200);

  try {
    const result = await captureScreen();
    shot.value = result.dataUrl;
    activePanel.value = "shot";
    setMood("happy", 1400);
    say("截好啦，看看是不是这道题？", 2600);
  } catch (err) {
    setMood("confused", 2000);
    say(screenshotErrorText(err), 6200);
  } finally {
    capturing.value = false;
  }
}

function onShotRetake() {
  void onScreenshot();
}

function onShotRecognize() {
  if (!shot.value) return;
  if (processing.value) {
    busyFeedback();
    return;
  }
  startSubmission("shot", "屏幕截图", shot.value, null);
}

function onChatMood(next: PetMood) {
  if (next === "thinking") setMood("thinking");
  else if (next === "happy") setMood("happy", 1600);
  else setMood(next);
}

function preventDefault(e: Event) {
  e.preventDefault();
}

function onWindowDrop(e: DragEvent) {
  e.preventDefault();
  const file = e.dataTransfer?.files?.[0];
  if (!file) return;
  hideHint();
  setMood("confused", 1800);
  say("拖到我身上才行哦～");
}

onMounted(() => {
  hintTimer = window.setTimeout(() => {
    hintVisible.value = false;
  }, 12_000);

  chatterTimer = window.setInterval(() => {
    if (
      activePanel.value === null &&
      mood.value === "idle" &&
      !bubble.value &&
      !processing.value
    ) {
      say(pick(LINES.idle), 3600);
    }
  }, 22_000);

  window.addEventListener("dragover", preventDefault);
  window.addEventListener("drop", onWindowDrop);
});

onBeforeUnmount(() => {
  cleanupPending();
  window.clearTimeout(hintTimer);
  window.clearTimeout(lockTimer);
  window.clearInterval(chatterTimer);
  window.removeEventListener("dragover", preventDefault);
  window.removeEventListener("drop", onWindowDrop);
});
</script>

<template>
  <DesktopBackdrop />

  <PetWidget
    :mood="mood"
    :bubble="bubble"
    :subject="subject"
    :active-panel="activePanel"
    :processing="processing"
    @tap="onTap"
    @double-tap="onDoubleTap"
    @file-drop="onFileDrop"
    @rect="petRect = $event"
    @open-panel="togglePanel"
    @subject="changeSubject"
    @shoot="onScreenshot"
  />

  <ChatPanel
    :open="activePanel === 'chat'"
    :anchor="petRect"
    @close="closeChat"
    @mood="onChatMood"
  />

  <MistakeBookPanel
    :open="activePanel === 'book'"
    :anchor="petRect"
    :subject="subject"
    :mistakes="mistakes"
    @close="closePanel"
  />

  <AnalysisPanel
    :open="activePanel === 'analysis'"
    :anchor="petRect"
    :subject="subject"
    :mistakes="mistakes"
    :stats="stats"
    @close="closePanel"
  />

  <ScreenshotPanel
    :open="activePanel === 'shot'"
    :anchor="petRect"
    :image="shot"
    @close="closePanel"
    @retake="onShotRetake"
    @recognize="onShotRecognize"
  />

  <TargetPickerDialog
    :open="pickerOpen"
    :preview="pendingPreview"
    :label="pendingLabel"
    :default-subject="pickerDefaultSubject"
    @cancel="onTargetCancel"
    @confirm="onTargetConfirm"
  />

  <Transition name="hint">
    <div v-if="hintVisible && activePanel === null" class="hint">
      点我聊天，或把一张题目图片拖到我身上 ✨
    </div>
  </Transition>
</template>

<style scoped>
.hint {
  position: fixed;
  top: 46px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 20;
  padding: 8px 16px;
  border-radius: 999px;
  font-size: 12.5px;
  color: #33405a;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: 0 6px 18px rgba(31, 41, 55, 0.1);
  backdrop-filter: blur(12px);
  pointer-events: none;
}

.hint-enter-active,
.hint-leave-active {
  transition: opacity 0.4s ease, transform 0.4s ease;
}

.hint-enter-from,
.hint-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(-8px);
}
</style>

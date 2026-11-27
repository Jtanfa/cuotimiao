<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import DesktopBackdrop from "./desktop/DesktopBackdrop.vue";
import PetWidget from "./pet/PetWidget.vue";
import ChatPanel from "./chat/ChatPanel.vue";
import MistakeBookPanel from "./panels/MistakeBookPanel.vue";
import ArchivePanel from "./panels/ArchivePanel.vue";
import AnalysisPanel from "./panels/AnalysisPanel.vue";
import TargetPickerDialog from "./panels/TargetPickerDialog.vue";
import RecognitionReview from "./panels/RecognitionReview.vue";
import { usePetState } from "./pet/usePetState";
import { LINES, pick, type PetMood } from "./pet/lines";
import type { Subject } from "./data/mock";
import { mockRecognition, type RecognitionResult } from "./data/recognition";
import {
  presetRange,
  type DateRange,
  type PanelFilterRequest,
} from "./data/dateRange";
import { addMistake, createEmptyStats, subjectStore } from "./data/store";
import {
  captureScreen,
  screenshotErrorText,
} from "./desktop/screenshot";
import type { PanelName } from "./ui/types";

const { mood, bubble, say, setMood } = usePetState();

const activePanel = ref<PanelName>(null);
/** 桌宠脚下菜单里的学科，只由桌宠菜单自己切换 */
const subject = ref<Subject>("数学");
/** 错题本自己的学科筛选，和桌宠菜单互不影响 */
const bookSubject = ref<Subject>("数学");
/** 归档页自己的学科筛选；每次打开默认跟随桌宠脚下的学科 */
const archiveSubject = ref<Subject>("数学");
/** 列表页的章节 / 时间筛选请求；nonce 变化时面板重新应用 */
const bookFilter = ref<PanelFilterRequest>({
  chapter: "全部",
  range: null,
  nonce: 0,
});
const archiveFilter = ref<PanelFilterRequest>({
  chapter: "全部",
  range: null,
  nonce: 0,
});
let filterSeq = 0;

function nextFilter(
  chapter = "全部",
  range: DateRange | null = null,
): PanelFilterRequest {
  return { chapter, range, nonce: ++filterSeq };
}
const petRect = ref({ x: 0, y: 0, w: 288, h: 388 });

const mistakes = computed(() => subjectStore.mistakes[subject.value] ?? []);
const bookMistakes = computed(
  () => subjectStore.mistakes[bookSubject.value] ?? [],
);
const allMistakes = computed(() =>
  Object.values(subjectStore.mistakes).flat(),
);
const stats = computed(
  () => subjectStore.stats[subject.value] ?? createEmptyStats(subject.value),
);

const capturing = ref(false);
const dialogError = ref("");

interface PendingSubmission {
  label: string;
  source: "drop" | "shot";
  preview: string | null;
  objectUrl: string | null;
  file: File | null;
}

const pending = ref<PendingSubmission | null>(null);
const pickerOpen = ref(false);
const pickerDefaultSubject = ref<Subject>("数学");

interface RecognitionDraft {
  subject: string;
  chapter: string;
  preview: string | null;
  objectUrl: string | null;
  mode: "recognize" | "manual";
  sample: RecognitionResult;
}

/** 识别完成后等待用户确认的题目；确认页存在期间会拦截新的提交 */
const review = ref<RecognitionDraft | null>(null);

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
  dialogError.value = "";
}

/** 关掉识别确认页时释放图片资源 */
function discardReview() {
  if (review.value?.objectUrl) {
    URL.revokeObjectURL(review.value.objectUrl);
  }
  review.value = null;
}

function armLockTimeout(id: number) {
  window.clearTimeout(lockTimer);
  lockTimer = window.setTimeout(() => {
    if (activeRun !== id) return;
    // 超时视为异常退出：让旧流程失效并解锁
    activeRun += 1;
    processing.value = false;
    cleanupPending();
    discardReview();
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
  if (activePanel.value === name) {
    activePanel.value = null;
    setMood("idle");
    return;
  }
  // 从桌宠菜单进入时带上当前学科，其余筛选条件保持默认
  if (name === "book") {
    bookSubject.value = subject.value;
    bookFilter.value = nextFilter();
  } else if (name === "archive") {
    archiveSubject.value = subject.value;
    archiveFilter.value = nextFilter();
  }
  activePanel.value = name;
}

/** 数据分析点击统计卡：带着科目 / 章节（和今日条件）跳到错题本或归档 */
function onAnalysisJump(payload: {
  target: "book" | "archive";
  chapter: string;
  today: boolean;
}) {
  hideHint();
  const chapter = payload.chapter || "全部";
  if (payload.target === "book") {
    bookSubject.value = subject.value;
    bookFilter.value = nextFilter(
      chapter,
      payload.today ? presetRange("today") : null,
    );
    activePanel.value = "book";
  } else {
    archiveSubject.value = subject.value;
    archiveFilter.value = nextFilter(chapter, null);
    activePanel.value = "archive";
  }
  setMood("happy", 1200);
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

  if (review.value) {
    say("先确认一下刚刚识别出的题目吧～", 2600);
    return;
  }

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

/** 打开「科目 · 章节」二级框；真正开始识别时才占用处理位 */
function startSubmission(
  source: "drop" | "shot",
  label: string,
  preview: string | null,
  objectUrl: string | null,
  file: File | null = null,
): boolean {
  if (review.value) {
    say("先把刚才识别出的题目确认一下哦～", 2800);
    return false;
  }
  if (pending.value) {
    say("先把这道题的科目和章节选好吧～", 2600);
    return false;
  }
  if (processing.value) {
    busyFeedback();
    return false;
  }

  pending.value = { label, source, preview, objectUrl, file };
  pickerDefaultSubject.value = subject.value;
  pickerOpen.value = true;
  dialogError.value = "";
  setMood("idle");
  say(
    preview
      ? "先给这道题选个科目和章节吧～"
      : "点下面的加号截图识别，或直接手动录入～",
    2800,
  );
  return true;
}

/** 归类完成后后台处理，识别成功后打开确认页 */
async function runRecognition(
  target: { subject: string; chapter: string },
  task: number,
  preview: string | null,
  objectUrl: string | null,
) {
  hideHint();

  try {
    setMood("thinking");
    await wait(2600);
    if (!isTaskAlive(task)) {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      return;
    }

    review.value = {
      subject: target.subject,
      chapter: target.chapter,
      preview,
      objectUrl,
      mode: "recognize",
      sample: mockRecognition(target.subject, target.chapter),
    };

    // 识别已经成功，接下来是用户核对时间：先解锁任务位，确认页自己挡住新的提交
    window.clearTimeout(lockTimer);
    lockTimer = undefined;
    releaseTask(task);
    setMood("happy", 2600);
    say("识别完成～核对一下题干和答案，确认后就能入库啦。", 5200);
  } catch {
    if (isTaskAlive(task)) {
      setMood("confused", 2000);
      say("处理出错了，已经解除锁定，可以重新提交～", 4200);
      releaseTask(task);
    }
    if (objectUrl) URL.revokeObjectURL(objectUrl);
  }
}

function onTargetConfirm(target: { subject: string; chapter: string }) {
  const current = pending.value;
  if (!current) {
    pickerOpen.value = false;
    return;
  }
  if (!current.preview) return;
  if (processing.value) {
    busyFeedback();
    return;
  }

  const task = acquireTask(true);
  if (!task) {
    busyFeedback();
    return;
  }

  const { objectUrl } = current;
  if (subjectStore.list.some((s) => s.id === target.subject)) {
    bookSubject.value = target.subject;
  }

  pickerOpen.value = false;
  pending.value = null;
  activePanel.value = null;

  void runRecognition(target, task, current.preview, objectUrl);
}

/** 归类框点「手动录入」：不跑识别，直接打开空白确认页 */
function onManualRecord(target: { subject: string; chapter: string }) {
  if (!pending.value) {
    pickerOpen.value = false;
    return;
  }
  if (!subjectStore.list.some((s) => s.id === target.subject)) {
    cleanupPending();
    return;
  }

  cleanupPending();

  review.value = {
    subject: target.subject,
    chapter: target.chapter,
    preview: null,
    objectUrl: null,
    mode: "manual",
    sample: {
      topic: "",
      stem: "",
      type: "short",
      options: [],
      myAnswer: "",
      correctAnswer: "",
    },
  };

  activePanel.value = null;
  setMood("idle");
  say("手动录入也可以，填好题干和答案就行～", 3200);
}

/** 确认页点「确定」：这时才真正生成错题并入库 */
function onReviewConfirm(values: RecognitionResult) {
  const draft = review.value;
  if (!draft) return;

  addMistake({
    subject: draft.subject,
    chapter: draft.chapter,
    topic: values.topic,
    stem: values.stem,
    type: values.type,
    options: values.options,
    myAnswer: values.myAnswer,
    correctAnswer: values.correctAnswer,
  });

  if (subjectStore.list.some((s) => s.id === draft.subject)) {
    bookSubject.value = draft.subject;
  }
  bookFilter.value = nextFilter();

  discardReview();
  setMood("happy", 2400);
  say(`「${values.topic}」已经加入错题本啦～`, 3400);
  activePanel.value = "book";
}

/** 取消确认：丢弃这次识别结果 */
function onReviewCancel() {
  discardReview();
  setMood("idle");
  say("这次先不入库，需要时再传一次就好～", 3200);
}

function onTargetCancel() {
  cleanupPending();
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

/** 点击菜单「录入」：先打开录入框，截图后识别，或直接手动填写 */
function onRecord() {
  if (processing.value) {
    busyFeedback();
    return;
  }
  startSubmission("shot", "屏幕截图", null, null);
}

/** 二级框里的「截图 / 重新截图」 */
async function onDialogCapture() {
  if (capturing.value || !pending.value) return;

  capturing.value = true;
  dialogError.value = "";
  hideHint();
  setMood("thinking");
  say("准备截图…在弹出的窗口里选题目所在的屏幕或窗口", 3200);

  try {
    const result = await captureScreen();
    const current = pending.value;
    if (!current) return;

    if (current.objectUrl) {
      URL.revokeObjectURL(current.objectUrl);
      current.objectUrl = null;
    }
    current.preview = result.dataUrl;
    current.label = "屏幕截图";
    current.source = "shot";
    current.file = result.file;

    setMood("happy", 1400);
    say("截好啦，选好科目章节就开始识别～", 2600);
  } catch (err) {
    const text = screenshotErrorText(err);
    dialogError.value = text;
    setMood("confused", 2000);
    say(text, 6200);
  } finally {
    capturing.value = false;
  }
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
  discardReview();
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
    @record="onRecord"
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
    :subject="bookSubject"
    :mistakes="bookMistakes"
    :filter-request="bookFilter"
    @subject="bookSubject = $event"
    @close="closePanel"
  />

  <ArchivePanel
    :open="activePanel === 'archive'"
    :anchor="petRect"
    :subject="archiveSubject"
    :mistakes="allMistakes"
    :filter-request="archiveFilter"
    @subject="archiveSubject = $event"
    @close="closePanel"
  />

  <AnalysisPanel
    :open="activePanel === 'analysis'"
    :anchor="petRect"
    :subject="subject"
    :mistakes="mistakes"
    :stats="stats"
    @close="closePanel"
    @jump="onAnalysisJump"
  />

  <TargetPickerDialog
    :open="pickerOpen"
    :preview="pendingPreview"
    :label="pendingLabel"
    :default-subject="pickerDefaultSubject"
    :capturing="capturing"
    :capture-error="dialogError"
    @cancel="onTargetCancel"
    @capture="onDialogCapture"
    @confirm="onTargetConfirm"
    @manual="onManualRecord"
  />

  <RecognitionReview
    :open="review !== null"
    :subject="review?.subject ?? ''"
    :chapter="review?.chapter ?? ''"
    :preview="review?.preview ?? null"
    :mode="review?.mode ?? 'recognize'"
    :sample="review?.sample ?? null"
    @cancel="onReviewCancel"
    @confirm="onReviewConfirm"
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

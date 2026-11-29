<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import PetWidget from "./pet/PetWidget.vue";
import ChatPanel from "./chat/ChatPanel.vue";
import MistakeBookPanel from "./panels/MistakeBookPanel.vue";
import ArchivePanel from "./panels/ArchivePanel.vue";
import AnalysisPanel from "./panels/AnalysisPanel.vue";
import TargetPickerDialog from "./panels/TargetPickerDialog.vue";
import RecognitionReview from "./panels/RecognitionReview.vue";
import { usePetState } from "./pet/usePetState";
import { LINES, pick, type PetMood } from "./pet/lines";
import type {
  RecognitionResult,
  SubjectId,
  TargetSelection,
} from "./data/types";
import { ApiError } from "./api/client";
import { api, type ChatMistakeCardDto } from "./api";
import {
  presetRange,
  type DateRange,
  type PanelFilterRequest,
} from "./data/dateRange";
import {
  addMistake,
  createEmptyStats,
  fetchStats,
  loadMistakes,
  loadSubjects,
  subjectNameOf,
  subjectStore,
} from "./data/store";
import {
  captureScreen,
  screenshotErrorText,
  type ScreenshotResult,
} from "./desktop/screenshot";
import ScreenshotOverlay from "./desktop/ScreenshotOverlay.vue";
import { setupOverlayClickThrough } from "./desktop/overlay";
import type { PanelName } from "./ui/types";

const { mood, bubble, say, setMood } = usePetState();

/** 聊天窗独立开关，打开错题 / 归档 / 总结时不会被替换掉 */
const chatOpen = ref(false);
const activePanel = ref<PanelName>(null);
/** 所有浮窗共享的左上角位置：拖动任意一个窗口，其余窗口一起移动 */
const panelDock = ref<{ x: number; y: number } | null>(null);
/** 桌宠脚下菜单里的学科，只由桌宠菜单自己切换 */
const subjectId = ref<SubjectId>(0);
/** 错题本自己的学科筛选，和桌宠菜单互不影响 */
const bookSubjectId = ref<SubjectId>(0);
/** 归档页自己的学科筛选；每次打开默认跟随桌宠脚下的学科 */
const archiveSubjectId = ref<SubjectId>(0);
/** 总结页自己的学科筛选 */
const analysisSubjectId = ref<SubjectId>(0);
/** 列表页的章节 / 时间筛选请求；nonce 变化时面板重新应用 */
const bookFilter = ref<PanelFilterRequest>({
  chapterId: 0,
  range: null,
  nonce: 0,
});
const archiveFilter = ref<PanelFilterRequest>({
  chapterId: 0,
  range: null,
  nonce: 0,
});
let filterSeq = 0;

function nextFilter(
  chapterId = 0,
  range: DateRange | null = null,
  detailId: number | null = null,
): PanelFilterRequest {
  return { chapterId, range, detailId, nonce: ++filterSeq };
}
const petRect = ref({ x: 0, y: 0, w: 288, h: 388 });

const bookMistakes = computed(
  () => subjectStore.mistakes[bookSubjectId.value] ?? [],
);
const archiveMistakes = computed(
  () => subjectStore.mistakes[archiveSubjectId.value] ?? [],
);
const analysisMistakes = computed(
  () => subjectStore.mistakes[analysisSubjectId.value] ?? [],
);
const analysisStats = computed(
  () =>
    subjectStore.stats[analysisSubjectId.value] ??
    createEmptyStats(subjectNameOf(analysisSubjectId.value)),
);

/** 桌宠切换科目时，重新拉取该科目的错题和统计 */
watch(subjectId, (id) => {
  if (!id) return;
  void loadMistakes(id, true);
  void fetchStats(id);
});

/** 数据库里还没有科目时，新增的第一个科目自动成为桌宠当前科目 */
watch(
  () => subjectStore.list.map((s) => s.id).join(","),
  () => {
    if (subjectId.value) return;
    const first = subjectStore.list[0];
    if (!first) return;
    subjectId.value = first.id;
    bookSubjectId.value = first.id;
    archiveSubjectId.value = first.id;
    analysisSubjectId.value = first.id;
    pickerDefaultSubject.value = first.id;
  },
);

const capturing = ref(false);
const dialogError = ref("");

interface PendingSubmission {
  label: string;
  source: "drop" | "shot" | "upload";
  preview: string | null;
  objectUrl: string | null;
  file: File | null;
}

const pending = ref<PendingSubmission | null>(null);
const pickerOpen = ref(false);
const pickerDefaultSubject = ref<SubjectId>(0);
/** 原生截图抓到的整屏画面，交给框选层裁剪 */
const shotOpen = ref(false);
const shotImage = ref<string | null>(null);

interface RecognitionDraft {
  subjectId: SubjectId;
  chapterId: number;
  subjectName: string;
  chapterName: string;
  preview: string | null;
  objectUrl: string | null;
  mode: "recognize" | "manual";
  sample: RecognitionResult;
}

/** 识别完成后等待用户确认的题目；确认页存在期间会拦截新的提交 */
const review = ref<RecognitionDraft | null>(null);

const pendingPreview = computed(() => pending.value?.preview ?? null);
const pendingLabel = computed(() => pending.value?.label ?? "");

let chatterTimer: number | undefined;
/** 全屏透明窗口的点击穿透控制，卸载时一起清理 */
let teardownOverlay: (() => void) | undefined;

/** 同一时间只允许一道题在识别，结束后（或超时/异常）才解锁 */
const processing = ref(false);
/** 后端识别超时是 30 秒，前端多留 5 秒兜底 */
const PROCESS_TIMEOUT = 35_000;
const BUSY_LINE = "上一道题还在处理中，等它结束再交新的吧～";
let activeRun = 0;
let lockTimer: number | undefined;

function errorText(error: unknown) {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "处理出错了，请稍后再试";
}

function cleanupPending() {
  if (pending.value?.objectUrl) {
    URL.revokeObjectURL(pending.value.objectUrl);
  }
  pending.value = null;
  pickerOpen.value = false;
  shotOpen.value = false;
  shotImage.value = null;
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

function openChat() {
  chatOpen.value = true;
}

function closeChat() {
  chatOpen.value = false;
  setMood("idle");
}

/** 所有浮窗共用一个位置，拖动任意一个都会带动其余窗口 */
function onPanelMove(pos: { x: number; y: number }) {
  panelDock.value = pos;
}

/** 全部关掉后清空共享位置，下次从桌宠旁边重新打开 */
watch(
  () => [chatOpen.value, activePanel.value, pickerOpen.value, review.value],
  () => {
    const anyOpen =
      chatOpen.value ||
      activePanel.value !== null ||
      pickerOpen.value ||
      review.value !== null;
    if (!anyOpen) panelDock.value = null;
  },
);

function closePanel() {
  activePanel.value = null;
  setMood("idle");
}

function togglePanel(name: Exclude<PanelName, null>) {
  if (name === "chat") {
    openChat();
    return;
  }
  if (activePanel.value === name) {
    activePanel.value = null;
    setMood("idle");
    return;
  }
  // 还没有任何科目时，先引导用户新增科目
  if (!subjectId.value) {
    say("还没有科目，先点「录入」或左上角 ▾ 新增一个科目吧～", 4200);
    return;
  }
  // 从桌宠菜单进入时带上当前学科，其余筛选条件保持默认
  if (name === "book") {
    bookSubjectId.value = subjectId.value;
    bookFilter.value = nextFilter();
    void loadMistakes(bookSubjectId.value, true);
  } else if (name === "archive") {
    archiveSubjectId.value = subjectId.value;
    archiveFilter.value = nextFilter();
    void loadMistakes(archiveSubjectId.value, true);
  } else if (name === "analysis") {
    analysisSubjectId.value = subjectId.value;
    void loadMistakes(analysisSubjectId.value, true);
    void fetchStats(analysisSubjectId.value);
  }
  activePanel.value = name;
}

/** 页面内切换科目：只换列表筛选，不改桌宠脚下的学科 */
function changeBookSubject(id: SubjectId) {
  bookSubjectId.value = id;
  void loadMistakes(id, true);
}

function changeArchiveSubject(id: SubjectId) {
  archiveSubjectId.value = id;
  void loadMistakes(id, true);
}

/** 总结页内切换科目：只换分析对象，不改桌宠脚下的学科 */
function changeAnalysisSubject(id: SubjectId) {
  analysisSubjectId.value = id;
  void loadMistakes(id, true);
  void fetchStats(id);
}

/** 数据分析点击统计卡：带着科目 / 章节（和今日条件）跳到错题本或归档 */
function onAnalysisJump(payload: {
  target: "book" | "archive";
  chapterId: number;
  today: boolean;
}) {
  if (payload.target === "book") {
    bookSubjectId.value = analysisSubjectId.value;
    bookFilter.value = nextFilter(
      payload.chapterId,
      payload.today ? presetRange("today") : null,
    );
    void loadMistakes(bookSubjectId.value, true);
    activePanel.value = "book";
  } else {
    archiveSubjectId.value = analysisSubjectId.value;
    archiveFilter.value = nextFilter(payload.chapterId, null);
    void loadMistakes(archiveSubjectId.value, true);
    activePanel.value = "archive";
  }
  setMood("happy", 1200);
}

/** 从聊天里的错题卡片打开详情：先加载该科目，再按掌握状态跳到错题本或归档 */
async function onChatDetail(card: ChatMistakeCardDto) {
  await loadMistakes(card.subjectId, true);
  const exists = (subjectStore.mistakes[card.subjectId] ?? []).some(
    (item) => item.id === card.id,
  );
  if (!exists) {
    setMood("confused", 1600);
    say("这道错题已经删除了，历史对话里的卡片就不能再打开啦～", 3600);
    return;
  }
  if (card.understood) {
    archiveSubjectId.value = card.subjectId;
    archiveFilter.value = nextFilter(0, null, card.id);
    activePanel.value = "archive";
  } else {
    bookSubjectId.value = card.subjectId;
    bookFilter.value = nextFilter(0, null, card.id);
    activePanel.value = "book";
  }
  setMood("happy", 1200);
}

function changeSubject(next: SubjectId) {
  if (next === subjectId.value) return;
  if (!subjectStore.list.some((s) => s.id === next)) return;
  subjectId.value = next;
  setMood("happy", 1400);
  say(`切到「${subjectNameOf(next)}」啦，错题都重新整理好了～`, 2600);
}

function onTap() {
  if (review.value) {
    say("先确认一下刚刚识别出的题目吧～", 2600);
    return;
  }

  // 再点一次桌宠收起聊天
  if (chatOpen.value) {
    closeChat();
    return;
  }

  openChat();
  setMood("happy", 1200);
  say(pick(LINES.tap), 2400);
}

function onDoubleTap() {
  setMood("happy", 1800);
  say(pick(LINES.doubleTap));
}

/** 打开「科目 · 章节」二级框；真正开始识别时才占用处理位 */
function startSubmission(
  source: "drop" | "shot" | "upload",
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
  pickerDefaultSubject.value = subjectId.value;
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

/** 归类完成后调用后端识别，成功后打开确认页 */
async function runRecognition(
  target: TargetSelection,
  task: number,
  preview: string | null,
  objectUrl: string | null,
  file: File | null,
) {
  try {
    setMood("thinking");
    say("正在识别题目，稍等一下～", 4000);

    if (!file) {
      throw new Error("没有可识别的图片，请重新截图");
    }

    const form = new FormData();
    form.append("subjectId", String(target.subjectId));
    form.append("chapterId", String(target.chapterId));
    form.append("image", file, file.name || "question.jpg");

    const result = await api.recognize(form);
    if (!isTaskAlive(task)) {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      return;
    }

    review.value = {
      subjectId: target.subjectId,
      chapterId: target.chapterId,
      subjectName: target.subjectName,
      chapterName: target.chapterName,
      preview,
      objectUrl,
      mode: "recognize",
      sample: result,
    };

    // 识别已经成功，接下来是用户核对时间：先解锁任务位，确认页自己挡住新的提交
    window.clearTimeout(lockTimer);
    lockTimer = undefined;
    releaseTask(task);
    setMood("happy", 2600);
    say("识别完成～核对一下题干和答案，确认后就能入库啦。", 5200);
  } catch (error) {
    if (isTaskAlive(task)) {
      setMood("confused", 2200);
      say(`${errorText(error)}，已经解除锁定，可以重新提交～`, 5200);
      releaseTask(task);
    }
    if (objectUrl) URL.revokeObjectURL(objectUrl);
  }
}

function onTargetConfirm(target: TargetSelection) {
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

  const { objectUrl, file, preview } = current;
  bookSubjectId.value = target.subjectId;

  pickerOpen.value = false;
  pending.value = null;

  void runRecognition(target, task, preview, objectUrl, file);
}

/** 归类框点「手动录入」：不跑识别，直接打开空白确认页 */
function onManualRecord(target: TargetSelection) {
  if (!pending.value) {
    pickerOpen.value = false;
    return;
  }
  if (!subjectStore.list.some((s) => s.id === target.subjectId)) {
    cleanupPending();
    return;
  }

  cleanupPending();

  review.value = {
    subjectId: target.subjectId,
    chapterId: target.chapterId,
    subjectName: target.subjectName,
    chapterName: target.chapterName,
    preview: null,
    objectUrl: null,
    mode: "manual",
    sample: {
      topic: "",
      stem: "",
      type: "short",
      options: [],
      subQuestions: [],
      myAnswer: "",
      correctAnswer: "",
      analysis: "",
      warnings: [],
    },
  };

  // 手动录入同样保留已打开的聊天窗和列表页
  setMood("idle");
  say("手动录入也可以，填好题干和答案就行～", 3200);
}

/** 确认页点「确定」：这时才真正生成错题并入库 */
async function onReviewConfirm(values: RecognitionResult) {
  const draft = review.value;
  if (!draft) return;

  try {
    await addMistake({
      subjectId: draft.subjectId,
      chapterId: draft.chapterId,
      topic: values.topic,
      stem: values.stem,
      type: values.type,
      options: values.options,
      subQuestions: values.subQuestions ?? [],
      myAnswer: values.myAnswer,
      correctAnswer: values.correctAnswer,
      analysis: values.analysis ?? "",
    });
  } catch (error) {
    setMood("confused", 2200);
    say(errorText(error), 5200);
    return;
  }

  bookSubjectId.value = draft.subjectId;
  bookFilter.value = nextFilter();

  discardReview();
  setMood("happy", 2400);
  say(`「${values.topic || draft.chapterName}」已经加入错题本啦～`, 3400);
  // 从聊天窗发起的识别结束后仍然回到聊天，不抢走正在进行的对话
  if (!chatOpen.value) activePanel.value = "book";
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
  setMood("thinking");
  say("正在抓取屏幕，稍等一下～", 3000);

  try {
    const dataUrl = await captureScreen();
    if (!pending.value) return;
    shotImage.value = dataUrl;
    shotOpen.value = true;
    setMood("idle");
    say("拖动鼠标框选题目所在的区域吧～", 3600);
  } catch (err) {
    const text = screenshotErrorText(err);
    dialogError.value = text;
    setMood("confused", 2000);
    say(text, 6200);
  } finally {
    capturing.value = false;
  }
}

/** 框选完成：把裁剪后的图片放回录入框预览 */
function onShotDone(result: ScreenshotResult) {
  shotOpen.value = false;
  shotImage.value = null;

  const current = pending.value;
  if (!current) return;

  if (current.objectUrl) URL.revokeObjectURL(current.objectUrl);
  current.objectUrl = null;
  current.preview = result.dataUrl;
  current.label = "屏幕截图";
  current.source = "shot";
  current.file = result.file;

  setMood("happy", 1400);
  say("截好啦，选好科目章节就开始识别～", 2600);
}

function onShotCancel() {
  shotOpen.value = false;
  shotImage.value = null;
  setMood("idle");
  say("这次先不截图，需要时再点「截图」就好～", 3000);
}

/** 录入框里上传本地图片：直接替换上方预览，截图后同样走这里赋值 */
function onDialogUpload(file: File) {
  const current = pending.value;
  if (!current) return;

  if (file.type && !file.type.startsWith("image/")) {
    dialogError.value = "只能上传图片文件（PNG / JPG 等）";
    return;
  }

  if (current.objectUrl) URL.revokeObjectURL(current.objectUrl);
  const url = URL.createObjectURL(file);
  current.objectUrl = url;
  current.preview = url;
  current.label = file.name;
  current.source = "upload";
  current.file = file;
  dialogError.value = "";

  setMood("happy", 1400);
  say("图片已经放好啦，选好科目章节就开始识别～", 2600);
}

function onChatMood(next: PetMood) {
  if (next === "thinking") setMood("thinking");
  else if (next === "happy") setMood("happy", 1600);
  else setMood(next);
}

/** 聊天框拖入或粘贴图片后选择「是」：并排打开录入框，不覆盖聊天窗 */
function onChatRecognizeImage(payload: { file: File }) {
  const { file } = payload;
  if (!file.type.startsWith("image/")) return;
  const url = URL.createObjectURL(file);
  if (
    !startSubmission(
      "upload",
      file.name || "待识别的图片",
      url,
      url,
      file,
    )
  ) {
    URL.revokeObjectURL(url);
    return;
  }
  say("图片已经放好啦，选好科目章节就开始识别～", 3200);
}

function preventDefault(e: Event) {
  e.preventDefault();
}

function onWindowDrop(e: DragEvent) {
  e.preventDefault();
  const file = e.dataTransfer?.files?.[0];
  if (!file) return;
  setMood("confused", 1800);
  say("拖到我身上才行哦～");
}

onMounted(async () => {
  teardownOverlay = setupOverlayClickThrough();

  chatterTimer = window.setInterval(() => {
    if (
      activePanel.value === null &&
      !chatOpen.value &&
      mood.value === "idle" &&
      !bubble.value &&
      !processing.value
    ) {
      say(pick(LINES.idle), 3600);
    }
  }, 22_000);

  window.addEventListener("dragover", preventDefault);
  window.addEventListener("drop", onWindowDrop);

  try {
    const subjects = await loadSubjects();
    const first = subjects[0];
    if (!first) return;
    // 设置桌宠科目后，watch(subjectId) 会自动拉取该科目的错题和统计
    subjectId.value = first.id;
    bookSubjectId.value = first.id;
    archiveSubjectId.value = first.id;
    pickerDefaultSubject.value = first.id;
  } catch (error) {
    setMood("confused", 2400);
    say(errorText(error), 6200);
  }
});

onBeforeUnmount(() => {
  cleanupPending();
  discardReview();
  teardownOverlay?.();
  window.clearTimeout(lockTimer);
  window.clearInterval(chatterTimer);
  window.removeEventListener("dragover", preventDefault);
  window.removeEventListener("drop", onWindowDrop);
});
</script>

<template>
  <PetWidget
    :mood="mood"
    :bubble="bubble"
    :subject="subjectId"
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
    :open="chatOpen"
    :anchor="petRect"
    :subject="subjectId"
    :dock="panelDock"
    @close="closeChat"
    @mood="onChatMood"
    @move="onPanelMove"
    @detail="onChatDetail"
    @recognize-image="onChatRecognizeImage"
  />

  <MistakeBookPanel
    :open="activePanel === 'book'"
    :anchor="petRect"
    :dock="panelDock"
    :subject="bookSubjectId"
    :mistakes="bookMistakes"
    :filter-request="bookFilter"
    @subject="changeBookSubject"
    @move="onPanelMove"
    @close="closePanel"
  />

  <ArchivePanel
    :open="activePanel === 'archive'"
    :anchor="petRect"
    :dock="panelDock"
    :subject="archiveSubjectId"
    :mistakes="archiveMistakes"
    :filter-request="archiveFilter"
    @subject="changeArchiveSubject"
    @move="onPanelMove"
    @close="closePanel"
  />

  <AnalysisPanel
    :open="activePanel === 'analysis'"
    :anchor="petRect"
    :dock="panelDock"
    :subject="analysisSubjectId"
    :mistakes="analysisMistakes"
    :stats="analysisStats"
    @subject="changeAnalysisSubject"
    @move="onPanelMove"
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
    :dock="panelDock"
    @cancel="onTargetCancel"
    @capture="onDialogCapture"
    @upload="onDialogUpload"
    @confirm="onTargetConfirm"
    @manual="onManualRecord"
    @move="onPanelMove"
  />

  <RecognitionReview
    :open="review !== null"
    :subject="review?.subjectName ?? ''"
    :chapter="review?.chapterName ?? ''"
    :preview="review?.preview ?? null"
    :mode="review?.mode ?? 'recognize'"
    :sample="review?.sample ?? null"
    :dock="panelDock"
    @cancel="onReviewCancel"
    @confirm="onReviewConfirm"
    @move="onPanelMove"
  />

  <ScreenshotOverlay
    :open="shotOpen"
    :image="shotImage"
    @cancel="onShotCancel"
    @done="onShotDone"
  />
</template>

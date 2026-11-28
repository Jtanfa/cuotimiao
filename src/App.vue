<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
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
} from "./desktop/screenshot";
import type { PanelName } from "./ui/types";

const { mood, bubble, say, setMood } = usePetState();

const activePanel = ref<PanelName>(null);
/** 桌宠脚下菜单里的学科，只由桌宠菜单自己切换 */
const subjectId = ref<SubjectId>(0);
/** 错题本自己的学科筛选，和桌宠菜单互不影响 */
const bookSubjectId = ref<SubjectId>(0);
/** 归档页自己的学科筛选；每次打开默认跟随桌宠脚下的学科 */
const archiveSubjectId = ref<SubjectId>(0);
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

const subjectName = computed(() => subjectNameOf(subjectId.value));
const mistakes = computed(() => subjectStore.mistakes[subjectId.value] ?? []);
const bookMistakes = computed(
  () => subjectStore.mistakes[bookSubjectId.value] ?? [],
);
const archiveMistakes = computed(
  () => subjectStore.mistakes[archiveSubjectId.value] ?? [],
);
const stats = computed(
  () => subjectStore.stats[subjectId.value] ?? createEmptyStats(subjectName.value),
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

interface RectBox {
  x: number;
  y: number;
  w: number;
  h: number;
}

const pending = ref<PendingSubmission | null>(null);
const pickerOpen = ref(false);
const pickerDefaultSubject = ref<SubjectId>(0);
/** 从聊天窗打开录入框时，把聊天窗的位置传进去，尽量并排显示不相互遮挡 */
const pickerAvoid = ref<RectBox | null>(null);
/** 确认页也沿用同一块避让区域，识别完成后仍然和聊天窗并排 */
const reviewAvoid = ref<RectBox | null>(null);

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

const hintVisible = ref(true);
let hintTimer: number | undefined;
let chatterTimer: number | undefined;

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
  pickerAvoid.value = null;
  dialogError.value = "";
}

/** 关掉识别确认页时释放图片资源 */
function discardReview() {
  if (review.value?.objectUrl) {
    URL.revokeObjectURL(review.value.objectUrl);
  }
  review.value = null;
  reviewAvoid.value = null;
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
    void fetchStats(subjectId.value);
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

/** 数据分析点击统计卡：带着科目 / 章节（和今日条件）跳到错题本或归档 */
function onAnalysisJump(payload: {
  target: "book" | "archive";
  chapterId: number;
  today: boolean;
}) {
  hideHint();
  if (payload.target === "book") {
    bookSubjectId.value = subjectId.value;
    bookFilter.value = nextFilter(
      payload.chapterId,
      payload.today ? presetRange("today") : null,
    );
    void loadMistakes(bookSubjectId.value, true);
    activePanel.value = "book";
  } else {
    archiveSubjectId.value = subjectId.value;
    archiveFilter.value = nextFilter(payload.chapterId, null);
    void loadMistakes(archiveSubjectId.value, true);
    activePanel.value = "archive";
  }
  setMood("happy", 1200);
}

/** 从聊天里的错题卡片打开详情：先加载该科目，再按掌握状态跳到错题本或归档 */
async function onChatDetail(card: ChatMistakeCardDto) {
  hideHint();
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
  hideHint();
  setMood("happy", 1400);
  say(`切到「${subjectNameOf(next)}」啦，错题都重新整理好了～`, 2600);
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
  source: "drop" | "shot" | "upload",
  label: string,
  preview: string | null,
  objectUrl: string | null,
  file: File | null = null,
  avoid: RectBox | null = null,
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
  pickerAvoid.value = avoid;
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
  hideHint();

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
  // 从聊天窗过来的识别流程保持聊天打开，录入框只是并排的另一个窗口
  if (activePanel.value !== "chat") activePanel.value = null;
  reviewAvoid.value = pickerAvoid.value;
  pickerAvoid.value = null;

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

  const fromChat = pickerAvoid.value !== null;
  const avoid = pickerAvoid.value;
  cleanupPending();
  reviewAvoid.value = avoid;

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

  // 从聊天窗过来的手动录入同样保持聊天打开，确认页放在聊天窗旁边
  if (!fromChat) activePanel.value = null;
  setMood("idle");
  say("手动录入也可以，填好题干和答案就行～", 3200);
}

/** 确认页点「确定」：这时才真正生成错题并入库 */
async function onReviewConfirm(values: RecognitionResult) {
  const draft = review.value;
  if (!draft) return;
  const fromChat = reviewAvoid.value !== null;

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
  if (!fromChat) activePanel.value = "book";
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

  hideHint();
  setMood("happy", 1400);
  say("图片已经放好啦，选好科目章节就开始识别～", 2600);
}

function onChatMood(next: PetMood) {
  if (next === "thinking") setMood("thinking");
  else if (next === "happy") setMood("happy", 1600);
  else setMood(next);
}

/** 聊天框拖入或粘贴图片后选择「是」：并排打开录入框，不覆盖聊天窗 */
function onChatRecognizeImage(payload: {
  file: File;
  rect: RectBox | null;
}) {
  const { file, rect } = payload;
  if (!file.type.startsWith("image/")) return;
  const url = URL.createObjectURL(file);
  if (
    !startSubmission(
      "upload",
      file.name || "待识别的图片",
      url,
      url,
      file,
      rect,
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
  hideHint();
  setMood("confused", 1800);
  say("拖到我身上才行哦～");
}

onMounted(async () => {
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
    :open="activePanel === 'chat'"
    :anchor="petRect"
    :subject="subjectId"
    @close="closeChat"
    @mood="onChatMood"
    @detail="onChatDetail"
    @recognize-image="onChatRecognizeImage"
  />

  <MistakeBookPanel
    :open="activePanel === 'book'"
    :anchor="petRect"
    :subject="bookSubjectId"
    :mistakes="bookMistakes"
    :filter-request="bookFilter"
    @subject="changeBookSubject"
    @close="closePanel"
  />

  <ArchivePanel
    :open="activePanel === 'archive'"
    :anchor="petRect"
    :subject="archiveSubjectId"
    :mistakes="archiveMistakes"
    :filter-request="archiveFilter"
    @subject="changeArchiveSubject"
    @close="closePanel"
  />

  <AnalysisPanel
    :open="activePanel === 'analysis'"
    :anchor="petRect"
    :subject="subjectId"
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
    :avoid="pickerAvoid"
    @cancel="onTargetCancel"
    @capture="onDialogCapture"
    @upload="onDialogUpload"
    @confirm="onTargetConfirm"
    @manual="onManualRecord"
  />

  <RecognitionReview
    :open="review !== null"
    :subject="review?.subjectName ?? ''"
    :chapter="review?.chapterName ?? ''"
    :preview="review?.preview ?? null"
    :mode="review?.mode ?? 'recognize'"
    :sample="review?.sample ?? null"
    :avoid="reviewAvoid"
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

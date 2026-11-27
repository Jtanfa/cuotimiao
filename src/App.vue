<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import DesktopBackdrop from "./desktop/DesktopBackdrop.vue";
import PetWidget from "./pet/PetWidget.vue";
import ChatPanel from "./chat/ChatPanel.vue";
import MistakeBookPanel from "./panels/MistakeBookPanel.vue";
import AnalysisPanel from "./panels/AnalysisPanel.vue";
import ScreenshotPanel from "./panels/ScreenshotPanel.vue";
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

const hintVisible = ref(true);
let hintTimer: number | undefined;
let chatterTimer: number | undefined;
let busy = false;

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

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

/** 把一张题目图片送到（目前是 mock 的）识别流程 */
async function recognize(label: string) {
  if (busy) return;
  busy = true;
  hideHint();
  activePanel.value = null;

  setMood("thinking");
  say(pick(LINES.drop), 1500);
  await wait(1500);

  say(pick(LINES.thinking), 1600);
  await wait(1700);

  say(`这张「${label}」看起来是道题……`, 2200);
  await wait(2200);

  setMood("happy", 2600);
  say("识别功能还没接上哦，等后端好了我就能帮你入库啦～", 4200);
  busy = false;
}

function onFileDrop(file: File) {
  void recognize(file.name);
}

/** 截图：网页版走 getDisplayMedia，Windows / macOS 由浏览器弹窗选择屏幕 */
async function onScreenshot() {
  if (capturing.value) return;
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
  void recognize("屏幕截图");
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
    if (activePanel.value === null && mood.value === "idle" && !bubble.value && !busy) {
      say(pick(LINES.idle), 3600);
    }
  }, 22_000);

  window.addEventListener("dragover", preventDefault);
  window.addEventListener("drop", onWindowDrop);
});

onBeforeUnmount(() => {
  window.clearTimeout(hintTimer);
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

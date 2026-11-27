<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import DesktopBackdrop from "./desktop/DesktopBackdrop.vue";
import PetWidget from "./pet/PetWidget.vue";
import PetControls from "./pet/PetControls.vue";
import ChatPanel from "./chat/ChatPanel.vue";
import { usePetState } from "./pet/usePetState";
import { LINES, pick, type PetMood } from "./pet/lines";

const { mood, bubble, say, setMood } = usePetState();

const chatOpen = ref(false);
const petRect = ref({ x: 0, y: 0, w: 460, h: 620 });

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
  chatOpen.value = true;
}

function closeChat() {
  chatOpen.value = false;
  setMood("idle");
}

function onTap() {
  hideHint();
  openChat();
  setMood("happy", 1200);
  say(pick(LINES.tap), 2400);
}

function onDoubleTap() {
  hideHint();
  setMood("happy", 1800);
  say(pick(LINES.doubleTap));
}

async function onFileDrop(file: File) {
  if (busy) return;
  busy = true;
  hideHint();

  setMood("thinking");
  say(pick(LINES.drop), 1500);
  await wait(1500);

  say(pick(LINES.thinking), 1600);
  await wait(1700);

  say(`这张「${file.name}」看起来是道题……`, 2200);
  await wait(2200);

  setMood("happy", 2600);
  say("识别功能还没接上哦，等后端好了我就能帮你入库啦～", 4200);
  busy = false;
}

function onChatMood(next: PetMood) {
  if (next === "thinking") setMood("thinking");
  else if (next === "happy") setMood("happy", 1600);
  else setMood(next);
}

function onChangeMood(next: PetMood) {
  hideHint();
  setMood(next);
  if (next === "sleeping") say(pick(LINES.sleep), 4000);
  else if (next === "thinking") say(pick(LINES.thinking));
  else if (next === "happy") say(pick(LINES.happy));
  else if (next === "confused") say(pick(LINES.confused));
  else say(pick(LINES.idle));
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
    if (!chatOpen.value && mood.value === "idle" && !bubble.value && !busy) {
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
    @tap="onTap"
    @double-tap="onDoubleTap"
    @file-drop="onFileDrop"
    @rect="petRect = $event"
  />

  <ChatPanel
    :open="chatOpen"
    :anchor="petRect"
    @close="closeChat"
    @mood="onChatMood"
  />

  <Transition name="fade">
    <PetControls v-if="!chatOpen" :mood="mood" @change="onChangeMood" />
  </Transition>

  <Transition name="hint">
    <div v-if="hintVisible && !chatOpen" class="hint">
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

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>

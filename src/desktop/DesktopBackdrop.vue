<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

const now = ref("");
let timer: number | undefined;

function tick() {
  const d = new Date();
  now.value = `${String(d.getHours()).padStart(2, "0")}:${String(
    d.getMinutes(),
  ).padStart(2, "0")}`;
}

const icons = [
  { emoji: "📕", label: "错题本" },
  { emoji: "🔁", label: "复习" },
  { emoji: "🧠", label: "知识库" },
  { emoji: "⚙️", label: "设置" },
];

const dock = ["📚", "✏️", "🗂️", "🧮", "🎧", "🛠️"];

onMounted(() => {
  tick();
  timer = window.setInterval(tick, 15_000);
});

onBeforeUnmount(() => window.clearInterval(timer));
</script>

<template>
  <div class="desktop">
    <div class="wallpaper" />
    <div class="blob blob-a" />
    <div class="blob blob-b" />

    <div class="menu-bar">
      <div class="menu-left">
        <span class="logo">🐾</span>
        <span class="app-name">错题喵</span>
        <span class="menu-item">文件</span>
        <span class="menu-item">视图</span>
        <span class="menu-item">帮助</span>
      </div>
      <div class="menu-right">
        <span>⌘</span>
        <span>{{ now }}</span>
      </div>
    </div>

    <div class="desktop-icons">
      <div v-for="icon in icons" :key="icon.label" class="desktop-icon">
        <span class="emoji">{{ icon.emoji }}</span>
        <span class="label">{{ icon.label }}</span>
      </div>
    </div>

    <div class="dock">
      <div v-for="(emoji, i) in dock" :key="i" class="dock-item">
        {{ emoji }}
      </div>
    </div>
  </div>
</template>

<style scoped>
.desktop {
  position: fixed;
  inset: 0;
  overflow: hidden;
}

.wallpaper {
  position: absolute;
  inset: 0;
  background:
    linear-gradient(155deg, #d7e6ff 0%, #e6e1ff 42%, #ffe4ef 78%, #fff1dc 100%);
}

.blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(70px);
  opacity: 0.7;
}

.blob-a {
  width: 46vw;
  height: 46vw;
  left: -12vw;
  top: -14vw;
  background: rgba(116, 160, 255, 0.55);
}

.blob-b {
  width: 40vw;
  height: 40vw;
  right: -10vw;
  bottom: -12vw;
  background: rgba(255, 160, 200, 0.5);
}

.menu-bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 30px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 14px;
  font-size: 12px;
  color: #2f3646;
  background: rgba(255, 255, 255, 0.42);
  border-bottom: 1px solid rgba(255, 255, 255, 0.55);
  backdrop-filter: blur(18px);
}

.menu-left,
.menu-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.logo {
  font-size: 13px;
}

.app-name {
  font-weight: 600;
}

.menu-item {
  color: rgba(47, 54, 70, 0.72);
}

.desktop-icons {
  position: absolute;
  top: 52px;
  right: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.desktop-icon {
  width: 76px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 8px 4px;
  border-radius: 10px;
  cursor: default;
  transition: background 0.15s ease;
}

.desktop-icon:hover {
  background: rgba(255, 255, 255, 0.35);
}

.desktop-icon .emoji {
  font-size: 28px;
  line-height: 1;
  filter: drop-shadow(0 2px 3px rgba(31, 41, 55, 0.18));
}

.desktop-icon .label {
  font-size: 11px;
  color: #33405a;
  text-shadow: 0 1px 2px rgba(255, 255, 255, 0.8);
}

.dock {
  position: absolute;
  left: 50%;
  bottom: 14px;
  transform: translateX(-50%);
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.46);
  border: 1px solid rgba(255, 255, 255, 0.65);
  box-shadow: 0 10px 30px rgba(31, 41, 55, 0.14);
  backdrop-filter: blur(18px);
}

.dock-item {
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  font-size: 24px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.55);
  box-shadow: 0 2px 6px rgba(31, 41, 55, 0.1);
  transition: transform 0.18s ease, box-shadow 0.18s ease;
}

.dock-item:hover {
  transform: translateY(-8px) scale(1.08);
  box-shadow: 0 10px 18px rgba(31, 41, 55, 0.16);
}
</style>

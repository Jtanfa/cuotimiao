<script setup lang="ts">
import FloatingPanel from "../ui/FloatingPanel.vue";

defineProps<{
  open: boolean;
  anchor: { x: number; y: number; w: number; h: number };
  image: string | null;
}>();

const emit = defineEmits<{
  close: [];
  retake: [];
  recognize: [];
}>();
</script>

<template>
  <FloatingPanel
    :open="open"
    :anchor="anchor"
    title="截图识别"
    subtitle="截好的图会在这里预览"
    icon="📷"
    tone="green"
    :width="560"
    :height="600"
    @close="emit('close')"
  >
    <div v-if="image" class="preview">
      <img :src="image" alt="截图预览" draggable="false" />
      <div class="mask-tip">截图已就绪</div>
    </div>
    <div v-else class="empty">还没有截图，点「重新截图」试试。</div>

    <p class="tip">
      网页版使用浏览器的屏幕共享接口，Windows 和 macOS 都能用；选题目所在的窗口，避免把喵也截进去。
      打包成桌面版后会换成系统原生截图。
    </p>

    <template #footer>
      <div class="actions">
        <button type="button" class="ghost" @click="emit('retake')">
          📷 重新截图
        </button>
        <button
          type="button"
          class="primary"
          :disabled="!image"
          @click="emit('recognize')"
        >
          识别这道题 →
        </button>
      </div>
    </template>
  </FloatingPanel>
</template>

<style scoped>
.preview {
  position: relative;
  display: flex;
  justify-content: center;
  overflow: hidden;
  border-radius: 12px;
  border: 1px solid rgba(43, 50, 66, 0.1);
  background: #eef1f7;
}

.preview img {
  display: block;
  max-width: 100%;
  max-height: 380px;
  width: auto;
  height: auto;
  user-select: none;
}

.mask-tip {
  position: absolute;
  left: 10px;
  bottom: 10px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 10.5px;
  color: #fff;
  background: rgba(23, 32, 52, 0.6);
  backdrop-filter: blur(8px);
}

.empty {
  padding: 60px 16px;
  border-radius: 12px;
  border: 1px dashed rgba(43, 50, 66, 0.16);
  font-size: 12px;
  color: #8b93a7;
  text-align: center;
}

.tip {
  margin: 10px 2px 0;
  font-size: 11px;
  line-height: 1.65;
  color: #8b93a7;
}

.actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.ghost,
.primary {
  padding: 7px 14px;
  border-radius: 10px;
  font-size: 12.5px;
  cursor: pointer;
  transition: background 0.15s ease, transform 0.15s ease;
}

.ghost {
  border: 1px solid rgba(43, 50, 66, 0.12);
  background: #fff;
  color: #4a5266;
}

.ghost:hover {
  background: rgba(43, 50, 66, 0.05);
}

.primary {
  border: 0;
  background: #4a6cf7;
  color: #fff;
  font-weight: 600;
  box-shadow: 0 6px 16px rgba(74, 108, 247, 0.28);
}

.primary:hover:not(:disabled) {
  background: #3b5bee;
}

.primary:active:not(:disabled),
.ghost:active {
  transform: scale(0.97);
}

.primary:disabled {
  background: rgba(43, 50, 66, 0.12);
  color: rgba(255, 255, 255, 0.85);
  cursor: not-allowed;
  box-shadow: none;
}
</style>

import { onBeforeUnmount, ref } from "vue";
import type { PetMood } from "./lines";

export function usePetState() {
  const mood = ref<PetMood>("idle");
  const bubble = ref("");

  let revertTimer: number | undefined;
  let bubbleTimer: number | undefined;

  function say(text: string, duration = 4200) {
    bubble.value = text;
    window.clearTimeout(bubbleTimer);
    bubbleTimer = window.setTimeout(() => {
      bubble.value = "";
    }, duration);
  }

  /** 切换状态；revertAfter > 0 时会在指定毫秒后自动回到 idle */
  function setMood(next: PetMood, revertAfter = 0) {
    mood.value = next;
    window.clearTimeout(revertTimer);
    if (revertAfter > 0) {
      revertTimer = window.setTimeout(() => {
        mood.value = "idle";
      }, revertAfter);
    }
  }

  function reset() {
    window.clearTimeout(revertTimer);
    window.clearTimeout(bubbleTimer);
    mood.value = "idle";
    bubble.value = "";
  }

  onBeforeUnmount(reset);

  return { mood, bubble, say, setMood, reset };
}

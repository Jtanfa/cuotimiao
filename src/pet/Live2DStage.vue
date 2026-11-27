<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from "vue";
import { Application } from "pixi.js";
import { Live2DModel } from "pixi-live2d-display-lipsyncpatch/cubism4";

type Model = Awaited<ReturnType<typeof Live2DModel.from>>;

const emit = defineEmits<{ ready: [] }>();

const host = ref<HTMLDivElement>();
const app = shallowRef<Application>();
const model = shallowRef<Model>();

let baseWidth = 0;
let baseHeight = 0;
let observer: ResizeObserver | undefined;
let disposePose: (() => void) | undefined;

const MODEL_URL = "/models/hiyori/Hiyori.model3.json";

function clamp(v: number, min: number, max: number) {
  return Math.min(max, Math.max(min, v));
}

/** 让模型撑满容器，底部对齐 */
function layout() {
  const m = model.value;
  const a = app.value;
  if (!m || !a || !baseWidth || !baseHeight) return;

  const w = a.screen.width;
  const h = a.screen.height;
  const scale = Math.min((w * 0.98) / baseWidth, (h * 0.98) / baseHeight);

  m.scale.set(scale);
  m.x = w / 2;
  m.y = h;
}

/** 视线跟随鼠标：坐标为屏幕坐标 */
function focusAt(clientX: number, clientY: number) {
  const el = host.value;
  if (!el) return;
  const rect = el.getBoundingClientRect();
  if (rect.width === 0 || rect.height === 0) return;

  const nx = ((clientX - rect.left) / rect.width) * 2 - 1;
  const ny = ((clientY - rect.top) / rect.height) * 2 - 1;
  model.value?.focus(clamp(nx, -1, 1), clamp(ny, -1, 1));
}

/** 播放动作，例如 'Idle' / 'TapBody' */
function playMotion(group: string, index?: number) {
  model.value?.motion(group, index);
}

onMounted(async () => {
  const el = host.value;
  if (!el) return;

  const application = new Application({
    backgroundAlpha: 0,
    antialias: true,
    autoDensity: true,
    resolution: Math.min(window.devicePixelRatio || 1, 2),
    resizeTo: el,
  });
  el.appendChild(application.view as unknown as HTMLCanvasElement);
  app.value = application;

  try {
    const m = await Live2DModel.from(MODEL_URL, { autoInteract: false });
    m.anchor.set(0.5, 1);
    m.eventMode = "none";
    application.stage.addChild(m as never);

    baseWidth = m.width;
    baseHeight = m.height;

    // Hiyori 有 PartArmA / PartArmB 两组手臂，依赖 pose3.json 互斥显示。
    // 库在部分环境下不会主动初始化 pose，导致两组手臂同时可见（看起来像四只手）。
    // 这里手动跑一次完成初始化，并每帧同步，保证动作切换时也能正确淡入淡出。
    const internal = m.internalModel as {
      pose?: { updateParameters: (model: unknown, dt: number) => void };
      coreModel: unknown;
    };
    if (internal.pose) {
      internal.pose.updateParameters(internal.coreModel, 1);
      const poseTick = () => {
        internal.pose?.updateParameters(internal.coreModel, application.ticker.deltaMS / 1000);
      };
      application.ticker.add(poseTick);
      disposePose = () => application.ticker.remove(poseTick);
    }

    model.value = m;
    layout();

    if (import.meta.env.DEV) {
      (window as unknown as Record<string, unknown>).__pet = m;
    }

    observer = new ResizeObserver(layout);
    observer.observe(el);

    emit("ready");
  } catch (err) {
    console.error("[pet] Live2D 模型加载失败", err);
  }
});

onBeforeUnmount(() => {
  disposePose?.();
  disposePose = undefined;
  observer?.disconnect();
  observer = undefined;
  model.value = undefined;
  try {
    app.value?.destroy(true, { children: true });
  } catch {
    /* 忽略销毁期异常，避免 HMR 时报错 */
  }
  app.value = undefined;
});

defineExpose({ focusAt, playMotion });
</script>

<template>
  <div ref="host" class="live2d-stage" />
</template>

<style scoped>
.live2d-stage {
  width: 100%;
  height: 100%;
  pointer-events: none;
}
</style>

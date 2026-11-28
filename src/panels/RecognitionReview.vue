<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import type { RecognitionResult, SubQuestion } from "../data/types";
import { optionKeys, optionLetter, toggleOptionKey, type QuestionType } from "../data/question";

const props = withDefaults(
  defineProps<{
    open: boolean;
    subject: string;
    chapter: string;
    preview: string | null;
    sample: RecognitionResult | null;
    /** 手动录入时不显示识别相关文案，并可切换题型 */
    mode?: "recognize" | "manual";
    /** 打开确认页时不要盖住的窗口（例如聊天窗），传了就和它并排显示 */
    avoid?: { x: number; y: number; w: number; h: number } | null;
  }>(),
  { mode: "recognize", avoid: null },
);

const emit = defineEmits<{
  cancel: [];
  confirm: [values: RecognitionResult];
}>();

const form = reactive<RecognitionResult>({
  topic: "",
  stem: "",
  type: "short",
  options: [],
  subQuestions: [],
  myAnswer: "",
  correctAnswer: "",
  analysis: "",
});

const card = ref<HTMLElement>();
/** 综合题当前查看的子问题序号 */
const activeSub = ref(0);

/** 浮窗位置：和聊天窗并排时使用，也支持拖动 */
const pos = reactive({ x: 0, y: 0 });
const size = reactive({ w: 600 });
const dragging = ref(false);
let startX = 0;
let startY = 0;
let originX = 0;
let originY = 0;

function clamp(value: number, min: number, max: number) {
  return Math.min(Math.max(value, min), Math.max(min, max));
}

function resetPosition() {
  const margin = 12;
  const gap = 14;
  const fullWidth = Math.min(600, window.innerWidth - 32);
  const maxHeight = Math.min(760, window.innerHeight - 48);
  const avoid = props.avoid;

  if (!avoid) {
    size.w = fullWidth;
    pos.x = Math.max(16, Math.round((window.innerWidth - fullWidth) / 2));
    pos.y = Math.max(24, Math.round((window.innerHeight - maxHeight) / 2));
    return;
  }

  // 放到聊天窗的右侧或左侧，两个窗口并排显示，互不遮挡
  const leftSpace = Math.round(avoid.x - gap - margin);
  const rightSpace = Math.round(
    window.innerWidth - (avoid.x + avoid.w) - gap - margin,
  );
  const minWidth = 330;
  if (rightSpace >= minWidth && rightSpace >= leftSpace) {
    size.w = Math.min(fullWidth, rightSpace);
    pos.x = Math.round(avoid.x + avoid.w + gap);
  } else if (leftSpace >= minWidth) {
    size.w = Math.min(fullWidth, leftSpace);
    pos.x = Math.round(avoid.x - gap - size.w);
  } else {
    // 窗口太窄，放不下两个并排窗口，只能居中
    size.w = fullWidth;
    pos.x = Math.max(margin, Math.round((window.innerWidth - fullWidth) / 2));
  }
  pos.y = clamp(Math.round(avoid.y), 24, window.innerHeight - maxHeight - margin);
}

function onDragStart(e: PointerEvent) {
  if ((e.target as HTMLElement).closest("button, input, select")) return;
  dragging.value = true;
  startX = e.clientX;
  startY = e.clientY;
  originX = pos.x;
  originY = pos.y;
  try {
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  } catch {
    /* 合成事件可能没有有效 pointerId */
  }
}

function onDragMove(e: PointerEvent) {
  if (!dragging.value) return;
  pos.x = Math.min(
    Math.max(originX + e.clientX - startX, 8),
    window.innerWidth - 80,
  );
  pos.y = Math.min(
    Math.max(originY + e.clientY - startY, 40),
    window.innerHeight - 80,
  );
}

function onDragEnd(e: PointerEvent) {
  if (!dragging.value) return;
  dragging.value = false;
  try {
    (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
  } catch {
    /* 指针已释放 */
  }
}

const warnings = computed(() => props.sample?.warnings ?? []);
const detectedAnswer = computed(() => props.sample?.detectedAnswer ?? "");

const isChoice = computed(() => form.type === "choice");
const isComposite = computed(() => form.type === "composite");
const manual = computed(() => props.mode === "manual");
const subQuestions = computed(() => form.subQuestions ?? []);
const currentSub = computed<SubQuestion | undefined>(
  () => subQuestions.value[activeSub.value],
);
const validOptions = computed(
  () =>
    form.options.length >= 2 &&
    form.options.every((option) => option.trim().length > 0),
);

const canConfirm = computed(() => {
  if (!form.stem.trim()) return false;
  if (isComposite.value) {
    return (
      subQuestions.value.length > 0 &&
      subQuestions.value.every(
        (item) =>
          item.stem.trim().length > 0 &&
          item.myAnswer.trim().length > 0 &&
          item.correctAnswer.trim().length > 0 &&
          item.analysis.trim().length > 0,
      )
    );
  }
  const base =
    form.myAnswer.trim().length > 0 &&
    form.correctAnswer.trim().length > 0;
  if (!isChoice.value) return base;
  return base && validOptions.value;
});

function emptySubQuestion(): SubQuestion {
  return { stem: "", myAnswer: "", correctAnswer: "", analysis: "" };
}

function fill() {
  const sample = props.sample;
  if (!sample) return;
  form.topic = sample.topic;
  form.stem = sample.stem;
  form.type = sample.type;
  form.options = [...sample.options];
  form.subQuestions = (sample.subQuestions ?? []).map((item) => ({
    ...item,
  }));
  form.myAnswer = sample.myAnswer;
  form.correctAnswer = sample.correctAnswer;
  form.analysis = sample.analysis ?? "";
  activeSub.value = 0;

  if (sample.type === "choice") {
    // 选项答案统一归一成字母，多选保留多个字母，方便在确认页直接点选
    form.myAnswer = optionKeys(sample.myAnswer, sample.options).join("");
    form.correctAnswer = optionKeys(
      sample.correctAnswer,
      sample.options,
    ).join("");
  }
}

/** 综合题：点 + 增加一个子问题，并切到新题目 */
function addSubQuestion() {
  if (!form.subQuestions) form.subQuestions = [];
  form.subQuestions.push(emptySubQuestion());
  activeSub.value = form.subQuestions.length - 1;
}

function removeSubQuestion(index: number) {
  const list = form.subQuestions;
  if (!list || list.length <= 1) return;
  list.splice(index, 1);
  activeSub.value = Math.min(index, list.length - 1);
}

function pickAnswer(kind: "mine" | "correct", index: number) {
  const key = optionLetter(index);
  if (kind === "mine") {
    form.myAnswer = toggleOptionKey(form.myAnswer, key, form.options);
  } else {
    form.correctAnswer = toggleOptionKey(
      form.correctAnswer,
      key,
      form.options,
    );
  }
}

const myKeys = computed(() => optionKeys(form.myAnswer, form.options));
const correctKeys = computed(() =>
  optionKeys(form.correctAnswer, form.options),
);

/** 手动录入时可在简答题 / 选择题 / 综合题之间切换 */
function switchType(next: QuestionType) {
  if (form.type === next) return;
  form.type = next;
  if (next === "choice") {
    if (form.options.length < 2) form.options = ["", "", "", ""];
    form.myAnswer = "";
    form.correctAnswer = "";
    form.subQuestions = [];
  } else if (next === "composite") {
    form.options = [];
    form.myAnswer = "";
    form.correctAnswer = "";
    if (!form.subQuestions?.length) {
      form.subQuestions = [emptySubQuestion()];
    }
    activeSub.value = 0;
  } else {
    form.options = [];
    form.subQuestions = [];
  }
}

function confirm() {
  if (!canConfirm.value) return;
  const options = isChoice.value
    ? form.options.map((option) => option.trim())
    : [];
  const subQuestions = isComposite.value
    ? (form.subQuestions ?? []).map((item) => ({
        stem: item.stem.trim(),
        myAnswer: item.myAnswer.trim(),
        correctAnswer: item.correctAnswer.trim(),
        analysis: item.analysis.trim(),
      }))
    : [];
  emit("confirm", {
    topic: form.topic.trim() || props.chapter,
    stem: form.stem.trim(),
    type: form.type,
    options,
    subQuestions,
    myAnswer: isComposite.value ? "" : form.myAnswer.trim(),
    correctAnswer: isComposite.value ? "" : form.correctAnswer.trim(),
    analysis: isComposite.value ? "" : form.analysis.trim(),
  });
}

function cancel() {
  emit("cancel");
}

function onKeydown(e: KeyboardEvent) {
  if (!props.open || e.key !== "Escape") return;
  e.preventDefault();
  e.stopPropagation();
  cancel();
}

watch(
  () => [props.open, props.sample] as const,
  ([open]) => {
    if (!open) return;
    fill();
    resetPosition();
    window.removeEventListener("keydown", onKeydown, true);
    window.addEventListener("keydown", onKeydown, true);
    window.setTimeout(() => card.value?.focus(), 0);
  },
  { immediate: true },
);

watch(
  () => props.avoid,
  () => {
    if (props.open) resetPosition();
  },
);

watch(
  () => props.open,
  (open) => {
    if (!open) window.removeEventListener("keydown", onKeydown, true);
  },
);

onMounted(() => window.addEventListener("resize", resetPosition));

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown, true);
  window.removeEventListener("resize", resetPosition);
});
</script>

<template>
  <Transition name="review">
    <div v-if="open" class="review-layer">
      <section
        ref="card"
        class="review"
        tabindex="-1"
        :style="{
          left: `${pos.x}px`,
          top: `${pos.y}px`,
          width: `${size.w}px`,
        }"
        @pointerdown.stop
        @pointerup.stop
      >
        <header
          class="head"
          :class="{ dragging }"
          @pointerdown="onDragStart"
          @pointermove="onDragMove"
          @pointerup="onDragEnd"
          @pointercancel="onDragEnd"
        >
          <div class="icon">✅</div>
          <div class="titles">
            <div class="title">
              {{ manual ? "手动录入题目" : "确认题目信息" }}
            </div>
            <div class="sub">
              {{
                manual
                  ? "填写题干、答案、解析和知识点，确定后加入错题本"
                  : "检查识别出的题干和答案，修改后再加入错题本"
              }}
            </div>
          </div>
          <button type="button" class="close" title="关闭" @click="cancel">
            ✕
          </button>
        </header>

        <div class="body">
          <div class="meta">
            <div v-if="preview" class="thumb">
              <img :src="preview" alt="识别原图" draggable="false" />
            </div>
            <div class="meta-info">
              <div class="tags">
                <span class="subject-tag">{{ subject }}</span>
                <span class="chapter-tag">{{ chapter }}</span>
                <span
                  class="type-tag"
                  :class="{ choice: isChoice, composite: isComposite }"
                >
                  {{ isChoice ? "选择题" : isComposite ? "综合题" : "简答题" }}
                </span>
              </div>
              <p class="meta-note">
                {{
                  manual
                    ? "手动录入不会经过识别，填好内容点「确定」就会加入错题本。"
                    : isComposite
                      ? "已按一个小问一个子问题拆分；每道小题都有自己的题干、答案和题目解析，也可以点 + 继续添加。"
                      : isChoice
                        ? "已根据识别内容自动拆分出选项，点字母标记你的选择和正确答案；多选题可以点多个字母。"
                        : "识别结果可以直接修改；点「确定」后才会写入错题本。"
                }}
              </p>

              <div v-if="manual" class="type-switch">
                <button
                  type="button"
                  class="type-option"
                  :class="{ on: form.type === 'short' }"
                  @click="switchType('short')"
                >
                  简答题
                </button>
                <button
                  type="button"
                  class="type-option"
                  :class="{ on: isChoice }"
                  @click="switchType('choice')"
                >
                  选择题
                </button>
                <button
                  type="button"
                  class="type-option"
                  :class="{ on: isComposite }"
                  @click="switchType('composite')"
                >
                  综合题
                </button>
              </div>
            </div>
          </div>

          <div
            v-if="!manual && (warnings.length || detectedAnswer)"
            class="warnings"
          >
            <p v-if="detectedAnswer" class="detected">
              检测到一处答案「{{ detectedAnswer }}」，但无法判断是我的作答还是正确答案，请手动填写。
            </p>
            <p v-for="(warning, index) in warnings" :key="index">
              {{ warning }}
            </p>
          </div>

          <label class="field">
            <span class="label">题干</span>
            <textarea
              v-model="form.stem"
              :rows="isComposite ? 5 : isChoice ? 3 : 4"
              :placeholder="
                isComposite
                  ? manual
                    ? '输入综合题共用的背景 / 材料'
                    : '识别到的综合题背景 / 材料'
                  : manual
                    ? '手动输入题目内容'
                    : '识别到的题目内容'
              "
            />
          </label>

          <div v-if="isComposite" class="sub-editor">
            <div class="sub-tabs">
              <button
                v-for="(_, i) in subQuestions"
                :key="i"
                type="button"
                class="sub-tab"
                :class="{ on: activeSub === i }"
                @click="activeSub = i"
              >
                题目{{ i + 1 }}
              </button>
              <button
                type="button"
                class="sub-add"
                title="添加子问题"
                @click="addSubQuestion"
              >
                ＋
              </button>
              <button
                v-if="subQuestions.length > 1"
                type="button"
                class="sub-remove"
                title="删除当前子问题"
                @click="removeSubQuestion(activeSub)"
              >
                删除
              </button>
            </div>

            <template v-if="currentSub">
              <label class="field">
                <span class="label">问题</span>
                <textarea
                  v-model="currentSub.stem"
                  rows="3"
                  placeholder="填写子问题题干，如：根据资料（1），分析……"
                />
              </label>

              <label class="field">
                <span class="label wrong-label">我的答案</span>
                <textarea
                  v-model="currentSub.myAnswer"
                  class="wrong-input"
                  rows="3"
                  :placeholder="manual ? '填写你的答案' : '识别到的我的答案'"
                />
              </label>

              <label class="field">
                <span class="label right-label">正确答案</span>
                <textarea
                  v-model="currentSub.correctAnswer"
                  class="right-input"
                  rows="3"
                  :placeholder="manual ? '填写正确答案' : '识别到的正确答案'"
                />
              </label>

              <label class="field">
                <span class="label analysis-label">题目解析</span>
                <textarea
                  v-model="currentSub.analysis"
                  rows="3"
                  :placeholder="
                    manual ? '填写这道小题的题目解析' : '识别到的题目解析'
                  "
                />
              </label>
            </template>
          </div>

          <template v-if="isChoice">
            <div class="field">
              <span class="label">选项</span>
              <div class="option-editor">
                <label
                  v-for="(_, i) in form.options"
                  :key="i"
                  class="option-row"
                >
                  <span class="option-key">{{ optionLetter(i) }}</span>
                  <input
                    v-model="form.options[i]"
                    type="text"
                    placeholder="选项内容"
                  />
                </label>
              </div>
            </div>

            <div class="choice-answers">
              <div class="choice-field">
                <span class="label wrong-label">我的答案</span>
                <div class="choice-chips">
                  <button
                    v-for="(_, i) in form.options"
                    :key="i"
                    type="button"
                    class="choice-chip wrong"
                    :class="{ on: myKeys.includes(optionLetter(i)) }"
                    @click="pickAnswer('mine', i)"
                  >
                    {{ optionLetter(i) }}
                  </button>
                </div>
              </div>

              <div class="choice-field">
                <span class="label right-label">正确答案</span>
                <div class="choice-chips">
                  <button
                    v-for="(_, i) in form.options"
                    :key="i"
                    type="button"
                    class="choice-chip right"
                    :class="{ on: correctKeys.includes(optionLetter(i)) }"
                    @click="pickAnswer('correct', i)"
                  >
                    {{ optionLetter(i) }}
                  </button>
                </div>
              </div>
            </div>

            <p class="choice-hint">
              多选题可以连续点选多个字母，再点一次即可取消。
            </p>
          </template>

          <template v-else-if="!isComposite">
            <label class="field">
              <span class="label wrong-label">我的答案</span>
              <textarea
                v-model="form.myAnswer"
                class="wrong-input"
                rows="3"
                :placeholder="manual ? '填写你的答案' : '识别到的我的答案'"
              />
            </label>

            <label class="field">
              <span class="label right-label">正确答案</span>
              <textarea
                v-model="form.correctAnswer"
                class="right-input"
                rows="3"
                :placeholder="manual ? '填写正确答案' : '识别到的正确答案'"
              />
            </label>
          </template>

          <label v-if="!isComposite" class="field">
            <span class="label">题目解析</span>
            <textarea
              v-model="form.analysis"
              rows="3"
              :placeholder="manual ? '填写题目解析（可选）' : '识别到的题目解析（可选）'"
            />
          </label>

          <label class="field">
            <span class="label">知识点</span>
            <input
              v-model="form.topic"
              type="text"
              maxlength="20"
              placeholder="如 辅助角公式"
            />
          </label>
        </div>

        <footer class="foot">
          <span class="foot-note">
            {{ manual ? "手动录入的题目会保存到错题本" : "取消后这道题不会入库" }}
          </span>
          <div class="actions">
            <button type="button" class="ghost" @click="cancel">取消</button>
            <button
              type="button"
              class="primary"
              :disabled="!canConfirm"
              @click="confirm"
            >
              确定加入错题本
            </button>
          </div>
        </footer>
      </section>
    </div>
  </Transition>
</template>

<style scoped>
.review-layer {
  position: fixed;
  inset: 0;
  z-index: 90;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  pointer-events: none;
}

.review {
  position: fixed;
  z-index: 1;
  display: flex;
  flex-direction: column;
  width: min(600px, calc(100vw - 32px));
  max-height: min(760px, calc(100vh - 48px));
  border-radius: 20px;
  background: rgba(252, 253, 255, 0.98);
  border: 1px solid rgba(255, 255, 255, 0.92);
  box-shadow:
    0 32px 72px rgba(23, 32, 52, 0.3),
    0 2px 8px rgba(23, 32, 52, 0.08);
  overflow: hidden;
  color: #2b3242;
  pointer-events: auto;
  outline: none;
}

.head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 12px 13px 14px;
  border-bottom: 1px solid rgba(43, 50, 66, 0.07);
  cursor: grab;
  background: linear-gradient(
    180deg,
    rgba(255, 255, 255, 0.8),
    rgba(255, 255, 255, 0)
  );
}

.head.dragging {
  cursor: grabbing;
}

.icon {
  width: 36px;
  height: 36px;
  flex: none;
  display: grid;
  place-items: center;
  border-radius: 12px;
  font-size: 18px;
  background: linear-gradient(145deg, #d5f3df, #eafaf0);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.85);
}

.titles {
  flex: 1;
  min-width: 0;
}

.title {
  font-size: 14px;
  font-weight: 650;
}

.sub {
  margin-top: 2px;
  font-size: 11px;
  color: #8b93a7;
}

.close {
  width: 30px;
  height: 30px;
  flex: none;
  display: grid;
  place-items: center;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #8b93a7;
  font-size: 13px;
  cursor: pointer;
}

.close:hover {
  background: rgba(43, 50, 66, 0.07);
  color: #2b3242;
}

.body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px;
  scrollbar-width: thin;
  scrollbar-color: rgba(43, 50, 66, 0.18) transparent;
}

.body::-webkit-scrollbar {
  width: 6px;
}

.body::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(43, 50, 66, 0.16);
}

.meta {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
  padding: 9px;
  border-radius: 11px;
  background: #f1f4f9;
}

.thumb {
  flex: none;
  width: 118px;
  height: 86px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background: #fff;
  overflow: hidden;
}

.thumb img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

.meta-info {
  flex: 1;
  min-width: 0;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.subject-tag,
.chapter-tag {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}

.subject-tag {
  color: #15803d;
  background: rgba(34, 197, 94, 0.12);
}

.chapter-tag {
  color: #4a5266;
  background: rgba(43, 50, 66, 0.07);
}

.type-tag {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
  color: #7a5cc4;
  background: rgba(124, 92, 247, 0.1);
}

.type-tag.choice {
  color: #4a6cf7;
  background: rgba(74, 108, 247, 0.11);
}

.type-tag.composite {
  color: #b7791f;
  background: rgba(245, 158, 11, 0.14);
}

.meta-note {
  margin: 7px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: #8b93a7;
}

.warnings {
  margin: -4px 0 12px;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid rgba(245, 158, 11, 0.28);
  background: rgba(245, 158, 11, 0.08);
  font-size: 10.5px;
  line-height: 1.6;
  color: #9a6a12;
}

.warnings p {
  margin: 0;
}

.warnings p + p {
  margin-top: 3px;
}

.warnings .detected {
  font-weight: 600;
}

.type-switch {
  display: inline-flex;
  gap: 5px;
  margin-top: 8px;
  padding: 2px;
  border-radius: 8px;
  background: rgba(43, 50, 66, 0.05);
}

.type-option {
  padding: 3px 10px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  font-size: 10.5px;
  color: #6b7387;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease;
}

.type-option:hover {
  color: #2b3242;
}

.type-option.on {
  background: #fff;
  color: #4a6cf7;
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(23, 32, 52, 0.12);
}

.field {
  display: block;
}

.field + .field {
  margin-top: 12px;
}

/* 综合题：子问题页签 + 每个小问的题干 / 答案 */
.sub-editor {
  margin-top: 12px;
  padding: 10px;
  border: 1px solid rgba(245, 158, 11, 0.22);
  border-radius: 12px;
  background: rgba(245, 158, 11, 0.04);
}

.sub-tabs {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  margin-bottom: 10px;
}

.sub-tab {
  padding: 4px 11px;
  border: 1px solid transparent;
  border-radius: 999px;
  background: rgba(43, 50, 66, 0.05);
  font: inherit;
  font-size: 10.5px;
  color: #6b7387;
  cursor: pointer;
  transition:
    background 0.15s ease,
    color 0.15s ease,
    border-color 0.15s ease;
}

.sub-tab:hover {
  color: #2b3242;
}

.sub-tab.on {
  border-color: rgba(245, 158, 11, 0.4);
  background: #fff;
  color: #b7791f;
  font-weight: 650;
  box-shadow: 0 1px 3px rgba(23, 32, 52, 0.08);
}

.sub-add {
  width: 26px;
  height: 24px;
  display: grid;
  place-items: center;
  border: 1px dashed rgba(245, 158, 11, 0.45);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.7);
  font: inherit;
  font-size: 13px;
  line-height: 1;
  color: #b7791f;
  cursor: pointer;
}

.sub-add:hover {
  background: #fff;
}

.sub-remove {
  margin-left: auto;
  padding: 3px 8px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  font-size: 10px;
  color: #a3aab9;
  cursor: pointer;
}

.sub-remove:hover {
  color: #d95454;
  background: rgba(239, 68, 68, 0.07);
}

.sub-editor .field + .field,
.sub-editor + .field {
  margin-top: 10px;
}

.label {
  display: block;
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 650;
  color: #4a5266;
}

.wrong-label {
  color: #d95454;
}

.right-label {
  color: #199a58;
}

.analysis-label {
  color: #b7791f;
}

.field textarea,
.field input {
  width: 100%;
  padding: 8px 10px;
  border: 1px solid rgba(43, 50, 66, 0.12);
  border-radius: 9px;
  outline: 0;
  background: #fff;
  font: inherit;
  font-size: 12px;
  line-height: 1.65;
  color: #2b3242;
  resize: vertical;
}

.field textarea:focus,
.field input:focus {
  border-color: #4a6cf7;
  box-shadow: 0 0 0 2px rgba(74, 108, 247, 0.1);
}

.wrong-input {
  background: rgba(239, 68, 68, 0.035);
}

.wrong-input:focus {
  border-color: rgba(217, 84, 84, 0.7);
  box-shadow: 0 0 0 2px rgba(239, 68, 68, 0.1);
}

.right-input {
  background: rgba(34, 197, 94, 0.035);
}

.right-input:focus {
  border-color: rgba(25, 154, 88, 0.7);
  box-shadow: 0 0 0 2px rgba(34, 197, 94, 0.12);
}

/* 选择题：选项编辑 + 字母选择 */
.option-editor {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.option-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.option-key {
  flex: none;
  width: 22px;
  height: 22px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  background: rgba(43, 50, 66, 0.07);
  font-size: 10px;
  font-weight: 700;
  color: #5a6377;
}

.option-row input {
  flex: 1;
  min-width: 0;
  padding: 5px 8px;
  font-size: 11.5px;
}

.choice-answers {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 12px;
}

.choice-answers + .field {
  margin-top: 12px;
}

.choice-hint {
  margin: 7px 1px 0;
  font-size: 10px;
  color: #a3aab9;
}

.choice-field .label {
  margin-bottom: 7px;
}

.choice-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.choice-chip {
  width: 30px;
  height: 27px;
  display: grid;
  place-items: center;
  border-radius: 8px;
  background: #fff;
  font-size: 11px;
  font-weight: 650;
  cursor: pointer;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    transform 0.12s ease;
}

.choice-chip:active {
  transform: scale(0.94);
}

.choice-chip.wrong {
  border: 1px solid rgba(217, 84, 84, 0.24);
  color: #d95454;
}

.choice-chip.wrong.on {
  border-color: rgba(217, 84, 84, 0.55);
  background: rgba(239, 68, 68, 0.12);
}

.choice-chip.right {
  border: 1px solid rgba(25, 154, 88, 0.24);
  color: #199a58;
}

.choice-chip.right.on {
  border-color: rgba(25, 154, 88, 0.55);
  background: rgba(34, 197, 94, 0.12);
}

.foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 14px;
  border-top: 1px solid rgba(43, 50, 66, 0.07);
  background: rgba(255, 255, 255, 0.6);
}

.foot-note {
  min-width: 0;
  overflow: hidden;
  font-size: 10.5px;
  color: #a3aab9;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.actions {
  display: flex;
  flex: none;
  gap: 8px;
}

.ghost,
.primary {
  padding: 7px 14px;
  border-radius: 10px;
  font-size: 12px;
  cursor: pointer;
  transition:
    background 0.15s ease,
    transform 0.15s ease;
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

.review-enter-active,
.review-leave-active {
  transition: opacity 0.18s ease;
}

.review-enter-active .review,
.review-leave-active .review {
  transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}

.review-enter-from,
.review-leave-to {
  opacity: 0;
}

.review-enter-from .review,
.review-leave-to .review {
  transform: translateY(12px) scale(0.97);
}
</style>

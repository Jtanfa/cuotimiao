import { computed, ref, watch } from "vue";
import type { PetMood } from "../pet/lines";

export interface MistakeCard {
  id: string;
  subject: string;
  stem: string;
  mastery: 1 | 2 | 3;
}

export interface ToolState {
  label: string;
  detail?: string;
  status: "running" | "done";
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  tool?: ToolState;
  cards?: MistakeCard[];
}

export interface ChatConversation {
  id: string;
  title: string;
  messages: ChatMessage[];
  createdAt: number;
  updatedAt: number;
}

export const CHAT_GREETING =
  "嗨，我是错题喵～ 想查错题、排复习计划，直接跟我说就行。";

const STORAGE_KEY = "cuotimiao:chat-sessions:v1";
const MAX_CONVERSATIONS = 40;
const EMPTY_MESSAGES: ChatMessage[] = [];

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function makeId(prefix: string) {
  return `${prefix}-${Date.now().toString(36)}-${Math.random()
    .toString(36)
    .slice(2, 7)}`;
}

/** 按时间轴打字，不依赖逐字定时器（后台标签页里 setTimeout 会被节流） */
function typeOut(msg: ChatMessage, text: string) {
  const chars = Array.from(text);
  const duration = Math.min(1100, Math.max(260, chars.length * 9));

  return new Promise<void>((resolve) => {
    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      window.clearTimeout(guard);
      msg.text = text;
      resolve();
    };
    const guard = window.setTimeout(finish, duration + 600);
    const start = performance.now();

    const step = (now: number) => {
      if (finished) return;
      const t = Math.min(1, (now - start) / duration);
      msg.text = chars
        .slice(0, Math.max(1, Math.ceil(chars.length * t)))
        .join("");
      if (t < 1) requestAnimationFrame(step);
      else finish();
    };
    requestAnimationFrame(step);
  });
}

const CARDS: MistakeCard[] = [
  {
    id: "m1",
    subject: "数学",
    stem: "已知函数 f(x)=x³-3x，求 f(x) 在区间 [-2,2] 上的极值与最值。",
    mastery: 1,
  },
  {
    id: "m2",
    subject: "数学",
    stem: "设 f(x)=ln x - ax，讨论 a 的取值对 f(x) 单调性的影响。",
    mastery: 1,
  },
  {
    id: "m3",
    subject: "数学",
    stem: "求极限 lim(x→0) (sin x - x)/x³。",
    mastery: 2,
  },
];

interface Plan {
  tool: string;
  detail: string;
  reply: string;
  cards?: MistakeCard[];
}

function plan(text: string): Plan {
  if (/解析|讲讲|为什么|怎么做|不会|思路/.test(text)) {
    return {
      tool: "调出错题解析",
      detail: "1 条",
      reply:
        "这道题的核心是先把定义域定下来，再讨论单调性。\n\n你上次错在最后一步：求出极值点之后忘了比较区间端点。把端点值一起代进去，最值就不会漏了。\n\n要不要我出两道同类题给你练一下？",
    };
  }

  if (/复习|今天|计划|安排|待办/.test(text)) {
    return {
      tool: "读取复习队列",
      detail: "今天 5 道待复习",
      reply:
        "今天有 5 道题到期，其中 2 道是导数方向的。\n\n建议先从「极值与最值」开始，那道你上次只做对了一半，注意点里写着「别漏定义域」。\n\n要现在开始吗？我可以一道一道推给你。",
      cards: CARDS.slice(0, 2),
    };
  }

  if (/导数|极限|函数|积分|数列|几何/.test(text)) {
    return {
      tool: "检索错题 · 知识点",
      detail: "匹配 3 条",
      reply:
        "找到 3 道相关错题，都是导数方向的。\n\n共同点是「先求导再讨论单调性」这一步容易漏掉定义域。你上次记的注意点里也写了这条，要我把那道题调出来吗？",
      cards: CARDS,
    };
  }

  if (/查|找|哪道|上次|记得|看看/.test(text)) {
    return {
      tool: "混合检索",
      detail: "命中 2 条",
      reply:
        "按关键词和语义一起找了一遍，最接近的是这两道。\n\n需要我把其中一道的注意点调出来，或者按知识点重新整理一遍吗？",
      cards: CARDS.slice(1, 3),
    };
  }

  return {
    tool: "理解意图",
    detail: "已完成",
    reply:
      "我记下了。不过现在还没接上后端，等 Python 服务起来，我就能真的帮你查错题、改笔记、排复习计划了。\n\n你可以先把题目图片拖到我身上，走一遍识别流程。",
  };
}

function loadState(): {
  conversations: ChatConversation[];
  activeId: string | null;
} {
  try {
    if (typeof localStorage === "undefined") {
      return { conversations: [], activeId: null };
    }
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { conversations: [], activeId: null };

    const data = JSON.parse(raw) as {
      conversations?: ChatConversation[];
      activeId?: string | null;
    };
    const conversations = (Array.isArray(data.conversations)
      ? data.conversations
      : []
    )
      .filter(
        (c) =>
          c &&
          typeof c.id === "string" &&
          Array.isArray(c.messages) &&
          c.messages.every(
            (m) =>
              m &&
              typeof m.id === "string" &&
              (m.role === "user" || m.role === "assistant") &&
              typeof m.text === "string",
          ),
      )
      .map((c) => ({
        id: c.id,
        title:
          typeof c.title === "string" && c.title.trim() ? c.title : "新的对话",
        messages: c.messages,
        createdAt: typeof c.createdAt === "number" ? c.createdAt : Date.now(),
        updatedAt: typeof c.updatedAt === "number" ? c.updatedAt : Date.now(),
      }))
      .slice(0, MAX_CONVERSATIONS);

    const activeId =
      typeof data.activeId === "string" &&
      conversations.some((c) => c.id === data.activeId)
        ? data.activeId
        : (conversations[0]?.id ?? null);

    return { conversations, activeId };
  } catch {
    return { conversations: [], activeId: null };
  }
}

export function useChatSessions(onMood: (mood: PetMood) => void) {
  const stored = loadState();
  const conversations = ref<ChatConversation[]>(stored.conversations);
  const activeId = ref<string | null>(stored.activeId);
  const streamingId = ref<string | null>(null);

  const streaming = computed(() => streamingId.value !== null);
  const activeConversation = computed(
    () => conversations.value.find((c) => c.id === activeId.value) ?? null,
  );
  const messages = computed(
    () => activeConversation.value?.messages ?? EMPTY_MESSAGES,
  );
  const activeStreaming = computed(
    () => streamingId.value !== null && streamingId.value === activeId.value,
  );

  let saveTimer: number | undefined;

  function saveNow() {
    try {
      if (typeof localStorage === "undefined") return;
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          conversations: conversations.value,
          activeId: activeId.value,
        }),
      );
    } catch {
      /* 隐私模式或配额不足时忽略，会话仍保留在内存里 */
    }
  }

  watch(
    [conversations, activeId],
    () => {
      window.clearTimeout(saveTimer);
      saveTimer = window.setTimeout(saveNow, 240);
    },
    { deep: true },
  );

  function trimConversations() {
    if (conversations.value.length <= MAX_CONVERSATIONS) return;
    const drop = new Set(
      [...conversations.value]
        .sort((a, b) => a.updatedAt - b.updatedAt)
        .slice(0, conversations.value.length - MAX_CONVERSATIONS)
        .map((c) => c.id),
    );
    conversations.value = conversations.value.filter((c) => !drop.has(c.id));
    if (activeId.value && drop.has(activeId.value)) {
      activeId.value = conversations.value[0]?.id ?? null;
    }
  }

  function touch(conversation: ChatConversation) {
    conversation.updatedAt = Date.now();
  }

  function greet(text = CHAT_GREETING, target = activeConversation.value) {
    if (!target || target.messages.length > 0) return;
    target.messages.push({
      id: makeId("msg"),
      role: "assistant",
      text,
    });
    touch(target);
  }

  function newConversation(withGreeting = true) {
    const conversation: ChatConversation = {
      id: makeId("conv"),
      title: "新的对话",
      messages: [],
      createdAt: Date.now(),
      updatedAt: Date.now(),
    };
    conversations.value.push(conversation);
    activeId.value = conversation.id;
    trimConversations();
    if (withGreeting) greet(CHAT_GREETING, conversation);
    return conversation;
  }

  function ensureActive() {
    if (!activeConversation.value) {
      const latest = [...conversations.value].sort(
        (a, b) => b.updatedAt - a.updatedAt,
      )[0];
      if (latest) activeId.value = latest.id;
      else newConversation();
    }
    greet(CHAT_GREETING);
  }

  function selectConversation(id: string) {
    if (conversations.value.some((c) => c.id === id)) activeId.value = id;
  }

  function deleteConversation(id: string) {
    const index = conversations.value.findIndex((c) => c.id === id);
    if (index < 0) return;
    conversations.value.splice(index, 1);
    if (activeId.value !== id) return;
    const next = [...conversations.value].sort(
      (a, b) => b.updatedAt - a.updatedAt,
    )[0];
    activeId.value = next?.id ?? null;
  }

  async function send(raw: string) {
    const text = raw.trim();
    if (!text || streaming.value) return;

    const conversation = activeConversation.value ?? newConversation(false);
    const hadUserMessage = conversation.messages.some(
      (m) => m.role === "user",
    );
    conversation.messages.push({
      id: makeId("msg"),
      role: "user",
      text,
    });
    if (!hadUserMessage) {
      conversation.title =
        text.length > 18 ? `${text.slice(0, 18)}…` : text;
    }
    touch(conversation);

    const p = plan(text);
    conversation.messages.push({
      id: makeId("msg"),
      role: "assistant",
      text: "",
      tool: { label: p.tool, status: "running" },
    });
    // 取数组里的响应式代理，直接改原始对象不会触发更新
    const msg = conversation.messages[conversation.messages.length - 1];

    streamingId.value = conversation.id;
    onMood("thinking");

    try {
      await sleep(620);
      msg.tool = { label: p.tool, detail: p.detail, status: "done" };
      touch(conversation);
      await sleep(260);

      await typeOut(msg, p.reply);

      if (p.cards) msg.cards = p.cards;
      touch(conversation);
    } finally {
      if (streamingId.value === conversation.id) streamingId.value = null;
      onMood("happy");
    }
  }

  return {
    conversations,
    activeId,
    activeConversation,
    messages,
    streaming,
    activeStreaming,
    newConversation,
    ensureActive,
    selectConversation,
    deleteConversation,
    greet,
    send,
  };
}

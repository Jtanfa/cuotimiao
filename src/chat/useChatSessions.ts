import { computed, ref } from "vue";
import type { PetMood } from "../pet/lines";
import {
  api,
  type ChatMessageDto,
  type ChatMistakeCardDto,
  type ChatPendingActionDto,
  type ChatSessionDto,
} from "../api";
import { ApiError } from "../api/client";

export interface ChatToolTrace {
  name: string;
  label: string;
  detail?: string;
  status: "running" | "done";
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  tools?: ChatToolTrace[];
  cards?: ChatMistakeCardDto[];
  pendingAction?: ChatPendingActionDto | null;
  createdAt?: string;
  failed?: boolean;
}

export interface ChatConversation {
  id: number;
  title: string;
  subjectId: number | null;
  preview: string;
  messageCount: number;
  createdAt: string;
  updatedAt: string;
  messages: ChatMessage[];
  loaded: boolean;
}

const EMPTY_MESSAGES: ChatMessage[] = [];

let localSeq = 0;

function nextLocalId() {
  localSeq -= 1;
  return localSeq;
}

function errorText(error: unknown) {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "请求失败，请稍后再试";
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

function toMessage(dto: ChatMessageDto): ChatMessage {
  return {
    id: dto.id,
    role: dto.role,
    text: dto.text,
    tools: (dto.tools ?? []).map((item) => ({
      name: item.name,
      label: item.label,
      detail: item.detail,
      status: "done" as const,
    })),
    cards: dto.cards ?? [],
    pendingAction: dto.pendingAction ?? null,
    createdAt: dto.createdAt,
  };
}

function toConversation(dto: ChatSessionDto): ChatConversation {
  return {
    id: dto.id,
    title: dto.title,
    subjectId: dto.subjectId,
    preview: dto.preview,
    messageCount: dto.messageCount,
    createdAt: dto.createdAt,
    updatedAt: dto.updatedAt,
    messages: [],
    loaded: false,
  };
}

export function useChatSessions(onMood: (mood: PetMood) => void) {
  const conversations = ref<ChatConversation[]>([]);
  const activeId = ref<number | null>(null);
  const streamingId = ref<number | null>(null);
  const loadingList = ref(false);
  const loadingMessages = ref(false);
  const listError = ref("");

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

  function mergeSessions(items: ChatSessionDto[]) {
    const byId = new Map(conversations.value.map((item) => [item.id, item]));
    conversations.value = items.map((item) => {
      const old = byId.get(item.id);
      return old ? { ...old, ...item } : toConversation(item);
    });
    if (
      activeId.value !== null &&
      !conversations.value.some((item) => item.id === activeId.value)
    ) {
      activeId.value = null;
    }
  }

  async function refreshSessions() {
    loadingList.value = true;
    listError.value = "";
    try {
      mergeSessions(await api.listChatSessions());
    } catch (error) {
      listError.value = errorText(error);
    } finally {
      loadingList.value = false;
    }
  }

  async function loadSession(id: number) {
    const conversation = conversations.value.find((item) => item.id === id);
    if (!conversation) return;
    loadingMessages.value = true;
    listError.value = "";
    try {
      const detail = await api.getChatSession(id);
      conversation.title = detail.title;
      conversation.subjectId = detail.subjectId;
      conversation.preview = detail.preview;
      conversation.messageCount = detail.messageCount;
      conversation.createdAt = detail.createdAt;
      conversation.updatedAt = detail.updatedAt;
      conversation.messages = detail.messages.map(toMessage);
      conversation.loaded = true;
    } catch (error) {
      listError.value = errorText(error);
    } finally {
      loadingMessages.value = false;
    }
  }

  async function bootstrap() {
    await refreshSessions();
    if (activeId.value !== null) {
      const current = conversations.value.find(
        (item) => item.id === activeId.value,
      );
      if (current && !current.loaded) await loadSession(current.id);
      return;
    }
    const first = conversations.value[0];
    if (!first) return;
    activeId.value = first.id;
    await loadSession(first.id);
  }

  async function ensureActive() {
    if (activeId.value !== null) {
      const current = conversations.value.find(
        (item) => item.id === activeId.value,
      );
      if (current && !current.loaded) await loadSession(current.id);
      return;
    }
    await bootstrap();
  }

  async function newConversation(subjectId?: number | null) {
    listError.value = "";
    try {
      const dto = await api.createChatSession({
        subjectId: subjectId || null,
      });
      const conversation: ChatConversation = {
        ...toConversation(dto),
        loaded: true,
      };
      conversations.value.unshift(conversation);
      activeId.value = conversation.id;
      return conversation;
    } catch (error) {
      listError.value = errorText(error);
      return null;
    }
  }

  async function selectConversation(id: number) {
    if (!conversations.value.some((item) => item.id === id)) return;
    activeId.value = id;
    const conversation = conversations.value.find((item) => item.id === id);
    if (conversation && !conversation.loaded) await loadSession(id);
  }

  async function deleteConversation(id: number) {
    try {
      await api.deleteChatSession(id);
    } catch (error) {
      listError.value = errorText(error);
      return;
    }
    const index = conversations.value.findIndex((item) => item.id === id);
    if (index >= 0) conversations.value.splice(index, 1);
    if (streamingId.value === id) streamingId.value = null;
    if (activeId.value !== id) return;
    activeId.value = null;
    await ensureActive();
  }

  async function send(raw: string, subjectId?: number | null) {
    const text = raw.trim();
    if (!text || streaming.value) return;
    listError.value = "";

    let conversation = activeConversation.value;
    if (!conversation) {
      conversation = await newConversation(subjectId);
      if (!conversation) return;
    }
    if (!conversation.loaded) await loadSession(conversation.id);
    if (!conversation.loaded) return;
    if (
      conversation.messages.some(
        (item) => item.pendingAction?.status === "pending",
      )
    ) {
      listError.value = "先确认或取消上面待录入的题目，再继续聊吧。";
      return;
    }

    const userId = nextLocalId();
    const assistantId = nextLocalId();
    const userMessage: ChatMessage = {
      id: userId,
      role: "user",
      text,
    };
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      text: "",
      tools: [{ name: "thinking", label: "正在思考…", status: "running" }],
    };
    conversation.messages.push(userMessage, assistantMessage);
    conversation.preview = text.slice(0, 48);
    conversation.messageCount = conversation.messages.length;

    streamingId.value = conversation.id;
    onMood("thinking");

    try {
      const result = await api.sendChatMessage(conversation.id, {
        text,
        subjectId: subjectId || conversation.subjectId || null,
      });

      const userIndex = conversation.messages.findIndex(
        (item) => item.id === userId,
      );
      const assistantIndex = conversation.messages.findIndex(
        (item) => item.id === assistantId,
      );

      const finalUser = toMessage(result.userMessage);
      const finalAssistant = toMessage(result.assistantMessage);
      const fullText = finalAssistant.text;
      finalAssistant.text = "";

      if (userIndex >= 0) conversation.messages.splice(userIndex, 1, finalUser);
      else conversation.messages.push(finalUser);
      if (assistantIndex >= 0) {
        conversation.messages.splice(assistantIndex, 1, finalAssistant);
      } else {
        conversation.messages.push(finalAssistant);
      }

      conversation.title = result.session.title;
      conversation.subjectId = result.session.subjectId;
      conversation.preview = result.session.preview;
      conversation.messageCount = result.session.messageCount;
      conversation.updatedAt = result.session.updatedAt;

      const tail =
        conversation.messages.find((item) => item.id === finalAssistant.id) ??
        finalAssistant;
      await typeOut(tail, fullText);
      onMood("happy");
    } catch (error) {
      const index = conversation.messages.findIndex(
        (item) => item.id === assistantId,
      );
      const failed =
        index >= 0
          ? conversation.messages[index]!
          : assistantMessage;
      failed.tools = [];
      failed.text = `发送失败：${errorText(error)}`;
      failed.failed = true;
      conversation.preview = failed.text;
      conversation.messageCount = conversation.messages.length;
      onMood("confused");
    } finally {
      if (streamingId.value === conversation.id) streamingId.value = null;
    }
  }

  async function resume(approved: boolean, draft?: Record<string, unknown>) {
    const conversation = activeConversation.value;
    if (!conversation || streaming.value) return;
    const pendingMessage = [...conversation.messages]
      .reverse()
      .find(
        (item) =>
          item.role === "assistant" &&
          item.pendingAction?.status === "pending",
      );
    if (!pendingMessage?.pendingAction) return;

    listError.value = "";
    streamingId.value = conversation.id;
    onMood("thinking");

    try {
      const result = await api.resumeChatMessage(conversation.id, {
        approved,
        draft,
      });
      pendingMessage.pendingAction = {
        ...pendingMessage.pendingAction,
        status: approved ? "approved" : "canceled",
      };

      const finalUser = toMessage(result.userMessage);
      const finalAssistant = toMessage(result.assistantMessage);
      const fullText = finalAssistant.text;
      finalAssistant.text = "";
      conversation.messages.push(finalUser, finalAssistant);

      conversation.title = result.session.title;
      conversation.subjectId = result.session.subjectId;
      conversation.preview = result.session.preview;
      conversation.messageCount = result.session.messageCount;
      conversation.updatedAt = result.session.updatedAt;

      await typeOut(finalAssistant, fullText);
      onMood(approved ? "happy" : "idle");
    } catch (error) {
      conversation.messages.push({
        id: nextLocalId(),
        role: "assistant",
        text: `操作失败：${errorText(error)}`,
        tools: [],
        failed: true,
      });
      onMood("confused");
    } finally {
      if (streamingId.value === conversation.id) streamingId.value = null;
    }
  }

  return {
    conversations,
    activeId,
    activeConversation,
    messages,
    streaming,
    activeStreaming,
    loadingList,
    loadingMessages,
    listError,
    bootstrap,
    refreshSessions,
    ensureActive,
    newConversation,
    selectConversation,
    deleteConversation,
    send,
    resume,
  };
}

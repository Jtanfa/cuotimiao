export type PetMood = "idle" | "thinking" | "happy" | "confused" | "sleeping";

export const LINES = {
  idle: [
    "今天也要好好学习呀～",
    "有错题就拖给我吧！",
    "别走神，我盯着你呢。",
    "学累了就休息一下，喝口水吧。",
    "这道题，你上次好像也错过哦。",
    "我在呢，有事叫我。",
  ],
  tap: [
    "诶？戳我干嘛～",
    "痒痒的！",
    "怎么啦，想问题了？",
    "别戳了别戳了～",
    "有事就说嘛。",
  ],
  doubleTap: ["再戳我就生气了哦！", "好啦好啦，我听着呢。"],
  drop: ["咦？这是什么…", "看起来是道题，让我看看～", "收到！我瞧瞧…"],
  thinking: ["让我想想…", "嗯……这道题有点意思。"],
  happy: ["记住啦！下次别再错咯～", "又搞定一道！"],
  confused: ["这个……我好像也没看懂。", "要不你再检查一下？"],
  sleep: ["困了……先眯一会儿。", "Zzz……"],
} as const;

export function pick<T>(list: readonly T[]): T {
  return list[Math.floor(Math.random() * list.length)];
}

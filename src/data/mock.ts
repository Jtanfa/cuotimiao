import { addMinutesIso } from "./time";
import { optionLetter, type QuestionType } from "./question";

/** 科目名；支持在菜单里动态新增 */
export type Subject = string;

export interface SubjectInfo {
  id: Subject;
  icon: string;
  chapters: string[];
}

export const SUBJECTS: SubjectInfo[] = [
  { id: "数学", icon: "📐", chapters: ["三角函数", "导数", "极限", "数列"] },
  { id: "语文", icon: "📖", chapters: ["文言文", "现代文"] },
  { id: "英语", icon: "🔤", chapters: ["语法", "完形"] },
  { id: "物理", icon: "🧲", chapters: ["牛顿定律", "电磁感应"] },
  { id: "化学", icon: "🧪", chapters: ["化学平衡", "电化学"] },
];

export interface Mistake {
  id: string;
  subject: Subject;
  chapter: string;
  topic: string;
  stem: string;
  /** 缺省视为简答题 */
  type?: QuestionType;
  /** 选择题的选项，按 A/B/C/D 顺序存放 */
  options?: string[];
  myAnswer: string;
  correctAnswer: string;
  summary: SummaryItem[];
  /** 是否点击过「我明白啦」 */
  understood: boolean;
  /** 点击「我明白啦」的时间（本地 ISO 字符串） */
  understoodAt?: string;
  /** 录入时间（本地 ISO 字符串） */
  createdAt: string;
  /** 摘要最后一次手动更新时间 */
  summaryUpdatedAt?: string;
}

export interface SummaryItem {
  text: string;
  /** 这条摘要的录入时间 */
  createdAt: string;
}

/** 同一条错题的多条摘要，按录入顺序错开几分钟 */
function summaryAt(createdAt: string, texts: string[]): SummaryItem[] {
  return texts.map((text, i) => ({
    text,
    createdAt: addMinutesIso(createdAt, i * 4),
  }));
}

export const MISTAKES: Record<Subject, Mistake[]> = {
  数学: [
    {
      id: "m-math-new",
      subject: "数学",
      chapter: "三角函数",
      topic: "辅助角公式",
      stem: "把 f(x)=sin x + √3·cos x 化成 A·sin(x+φ) 的形式，并求最大值。",
      myAnswer: "最大值 1（把两个系数直接相加了）",
      correctAnswer: "f(x)=2sin(x+π/3)，最大值 2",
      summary: [],
      understood: false,
      createdAt: "2026-11-27T09:20:00",
    },
    {
      id: "m-math-1",
      subject: "数学",
      chapter: "导数",
      topic: "闭区间最值",
      stem: "求函数 f(x)=x³-12x 在区间 [-3,3] 上的最大值与最小值。",
      myAnswer: "最大值 9，最小值 -9（只代了端点 x=±3）",
      correctAnswer: "最大值 16（x=-2），最小值 -16（x=2）",
      summary: summaryAt("2026-11-26T20:14:00", [
        "闭区间最值要比较「端点值 + 极值点」，只代端点会漏掉内部极值。",
        "先求 f'(x)=3x²-12，令其为 0 得 x=±2，再逐个代入。",
      ]),
      understood: false,
      createdAt: "2026-11-26T20:14:00",
    },
    {
      id: "m-math-2",
      subject: "数学",
      chapter: "导数",
      topic: "含参单调性",
      stem: "设 f(x)=ln x - ax，讨论 a 的取值对 f(x) 单调性的影响。",
      myAnswer: "a≤0 时在定义域上递增；a>0 时在 (0,1/a) 递增，(1/a,+∞) 递减",
      correctAnswer:
        "答案同上，但必须先写定义域 x>0；a=0 要单独说明。",
      summary: summaryAt("2026-11-25T19:38:00", [
        "含参讨论第一步永远是定义域，ln x 要求 x>0。",
        "按 a≤0、a>0 分类，临界点 1/a 是否落在定义域内要判断。",
      ]),
      understood: false,
      createdAt: "2026-11-25T19:38:00",
    },
    {
      id: "m-math-3",
      subject: "数学",
      chapter: "极限",
      topic: "等价无穷小",
      stem: "求极限 lim(x→0) (sin x - x)/x³。",
      myAnswer: "0（用 sin x ~ x 直接替换）",
      correctAnswer: "-1/6（泰勒展开 sin x = x - x³/6 + o(x³)）",
      summary: summaryAt("2026-11-24T21:05:00", [
        "一阶等价无穷小会把分子直接消成 0，需要展开到三阶。",
        "分子出现「相减」时，先看最低阶是否抵消，再决定展开阶数。",
      ]),
      understood: false,
      createdAt: "2026-11-24T21:05:00",
    },
    {
      id: "m-math-4",
      subject: "数学",
      chapter: "数列",
      topic: "错位相减",
      stem: "已知 aₙ = n·2ⁿ，求数列 {aₙ} 的前 n 项和 Sₙ。",
      myAnswer: "Sₙ = (n-1)·2ⁿ + 2（符号写反了）",
      correctAnswer: "Sₙ = (n-1)·2ⁿ⁺¹ + 2",
      summary: summaryAt("2026-11-22T16:22:00", [
        "错位相减后，最后一项的指数是 n+1，不是 n。",
        "做完代 n=1 验算：S₁=2，公式必须也等于 2。",
      ]),
      understood: true,
      understoodAt: "2026-11-23T20:05:00",
      createdAt: "2026-11-22T16:22:00",
    },
  ],
  语文: [
    {
      id: "m-cn-1",
      subject: "语文",
      chapter: "文言文",
      topic: "词类活用",
      stem: "下列句中加点词的活用类型，与「沛公军霸上」中「军」相同的一项是？",
      myAnswer: "选 B，「数目」作名词",
      correctAnswer: "选 C，「王」名词作动词，意为「称王」",
      summary: summaryAt("2026-11-26T18:47:00", [
        "名词后面直接带宾语或处所，多半活用为动词。",
        "先还原句子成分，再判断词性，不要凭语感。",
      ]),
      understood: false,
      createdAt: "2026-11-26T18:47:00",
    },
    {
      id: "m-cn-2",
      subject: "语文",
      chapter: "现代文",
      topic: "论证方法",
      stem: "文中举「司马迁忍辱著《史记》」一例，主要作用是什么？",
      myAnswer: "说明古人写书很辛苦",
      correctAnswer: "作为事实论据，论证「逆境能激发人的创造力」这一观点",
      summary: summaryAt("2026-11-23T20:51:00", [
        "举例论证的答案要落到「证明了什么观点」，不能只复述例子。",
        "答题模板：举……的例子，具体有力地论证了……",
      ]),
      understood: false,
      createdAt: "2026-11-23T20:51:00",
    },
  ],
  英语: [
    {
      id: "m-en-1",
      subject: "英语",
      chapter: "语法",
      topic: "非谓语动词",
      stem: "______ his homework, he went out to play. (finish)",
      myAnswer: "Finished",
      correctAnswer: "Having finished",
      summary: summaryAt("2026-11-25T21:30:00", [
        "动作发生在主句动作之前，用 having done 强调先后顺序。",
        "主语 he 与 finish 是主动关系，不能用过去分词。",
      ]),
      understood: false,
      createdAt: "2026-11-25T21:30:00",
    },
    {
      id: "m-en-2",
      subject: "英语",
      chapter: "完形",
      topic: "上下文线索",
      stem: "She ______ the letter carefully before sealing it. A. glanced B. scanned C. studied",
      myAnswer: "B. scanned",
      correctAnswer: "C. studied",
      summary: summaryAt("2026-11-21T15:09:00", [
        "scan 强调快速查找信息，study 强调仔细看，与 carefully 更搭。",
        "完形填空先看副词和转折词，它们往往决定选项。",
      ]),
      understood: true,
      understoodAt: "2026-11-22T09:12:00",
      createdAt: "2026-11-21T15:09:00",
    },
  ],
  物理: [
    {
      id: "m-ph-1",
      subject: "物理",
      chapter: "牛顿定律",
      topic: "连接体",
      stem: "光滑水平面上，质量 m 和 2m 的两物块用轻绳相连，水平拉力 F 作用在 2m 上，求绳中张力。",
      myAnswer: "T = F/2",
      correctAnswer: "T = F/3",
      summary: summaryAt("2026-11-24T19:10:00", [
        "先整体求加速度 a=F/(3m)，再隔离 m 得 T=ma=F/3。",
        "连接体问题：先整体、后隔离，不要直接按质量比例分力。",
      ]),
      understood: false,
      createdAt: "2026-11-24T19:10:00",
    },
    {
      id: "m-ph-2",
      subject: "物理",
      chapter: "电磁感应",
      topic: "楞次定律",
      stem: "条形磁铁 N 极向下插入线圈，从上往下看，感应电流方向是？",
      myAnswer: "顺时针",
      correctAnswer: "逆时针",
      summary: summaryAt("2026-11-20T20:36:00", [
        "先判断原磁通方向（向下）和变化（增大），感应磁场要向上。",
        "右手螺旋定则：感应磁场向上 → 从上往下看为逆时针。",
      ]),
      understood: false,
      createdAt: "2026-11-20T20:36:00",
    },
  ],
  化学: [
    {
      id: "m-ch-1",
      subject: "化学",
      chapter: "化学平衡",
      topic: "勒夏特列",
      stem: "反应 N₂ + 3H₂ ⇌ 2NH₃（放热）达到平衡后，升高温度，平衡如何移动？",
      myAnswer: "向正反应方向移动",
      correctAnswer: "向逆反应方向移动，NH₃ 产率降低",
      summary: summaryAt("2026-11-26T21:18:00", [
        "放热反应升温，平衡向吸热方向（逆反应）移动。",
        "记住「升温向吸热，加压向气体分子数少的一侧」。",
      ]),
      understood: false,
      createdAt: "2026-11-26T21:18:00",
    },
    {
      id: "m-ch-2",
      subject: "化学",
      chapter: "电化学",
      topic: "原电池",
      stem: "铜锌原电池中，锌片和铜片分别作什么极？电子流向如何？",
      myAnswer: "锌作正极，电子由铜流向锌",
      correctAnswer: "锌作负极，电子由锌经导线流向铜",
      summary: summaryAt("2026-11-19T18:55:00", [
        "活泼金属失电子作负极，电子从负极流向正极。",
        "口诀：负失氧、正得还；电子外电路，离子内电路。",
      ]),
      understood: false,
      createdAt: "2026-11-19T18:55:00",
    },
  ],
};

export interface SubjectStat {
  todayNew: number;
  total: number;
  weekReviewed: number;
  weekly: number[];
  note: string;
}

export const STATS: Record<Subject, SubjectStat> = {
  数学: {
    todayNew: 3,
    total: 47,
    weekReviewed: 18,
    weekly: [4, 2, 5, 3, 6, 1, 2],
    note: "导数专题仍是薄弱点，建议明天优先过一遍；点过「我明白啦」的题会自动收进归档。",
  },
  语文: {
    todayNew: 1,
    total: 23,
    weekReviewed: 9,
    weekly: [1, 3, 0, 2, 1, 2, 0],
    note: "文言文词类活用错得集中，可以先把「名词作动词」的判定练熟。",
  },
  英语: {
    todayNew: 2,
    total: 31,
    weekReviewed: 12,
    weekly: [2, 1, 3, 2, 1, 2, 1],
    note: "非谓语动词连续错了两次，建议配合长难句一起复习。",
  },
  物理: {
    todayNew: 1,
    total: 19,
    weekReviewed: 7,
    weekly: [1, 0, 2, 1, 1, 1, 1],
    note: "连接体问题要先整体后隔离，电磁感应的方向判断可以画图辅助。",
  },
  化学: {
    todayNew: 2,
    total: 16,
    weekReviewed: 8,
    weekly: [2, 1, 1, 0, 2, 1, 1],
    note: "平衡移动和电化学符号容易混，建议做一张对比表贴在错题本首页。",
  },
};

export const WEEK_LABELS = ["一", "二", "三", "四", "五", "六", "日"];

function escapeXml(text: string) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function wrapText(text: string, perLine: number, maxLines: number) {
  const lines: string[] = [];
  let line = "";
  for (const ch of text) {
    line += ch;
    if (line.length >= perLine) {
      lines.push(line);
      line = "";
      if (lines.length === maxLines) break;
    }
  }
  if (line && lines.length < maxLines) lines.push(line);
  return lines;
}

/** 生成一张「拍照的题目纸」占位图，接后端后换成真实图片即可 */
export function questionImage(m: Mistake): string {
  const questionText =
    m.type === "choice" && m.options?.length
      ? `${m.stem} ${m.options
          .map((option, i) => `${optionLetter(i)}. ${option}`)
          .join(" ")}`
      : m.stem;
  const lines = wrapText(questionText, 21, 6);
  const body = lines
    .map(
      (line, i) =>
        `<text x="64" y="${168 + i * 42}" font-size="26" fill="#2f3444">${escapeXml(line)}</text>`,
    )
    .join("");

  const rules = Array.from(
    { length: 6 },
    (_, i) =>
      `<line x1="56" y1="${136 + i * 42}" x2="664" y2="${136 + i * 42}" stroke="#e6ddc8" stroke-width="1"/>`,
  ).join("");

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="720" height="420" viewBox="0 0 720 420">
  <defs>
    <linearGradient id="p" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fffdf7"/>
      <stop offset="1" stop-color="#faf3e2"/>
    </linearGradient>
    <radialGradient id="v" cx="0.5" cy="0.4" r="0.75">
      <stop offset="0.6" stop-color="#000" stop-opacity="0"/>
      <stop offset="1" stop-color="#8a7452" stop-opacity="0.12"/>
    </radialGradient>
  </defs>
  <rect width="720" height="420" fill="url(#p)"/>
  <rect width="720" height="420" fill="url(#v)"/>
  <line x1="44" y1="0" x2="44" y2="420" stroke="#e7b9ad" stroke-width="2" opacity="0.7"/>
  ${rules}
  <text x="64" y="86" font-size="19" fill="#8a7f6a" letter-spacing="2">${escapeXml(m.subject)} · ${escapeXml(m.chapter)}</text>
  <text x="64" y="116" font-size="15" fill="#b3a58c">${escapeXml(m.topic)} · 错题原图（mock）</text>
  ${body}
</svg>`;

  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

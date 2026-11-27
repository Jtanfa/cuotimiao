import { detectQuestion, type QuestionType } from "./question";

/** 识别结果的数据形状；接后端后由 OCR 服务返回同样的字段 */
export interface RecognitionResult {
  topic: string;
  stem: string;
  /** 根据识别内容自动判断的题型 */
  type: QuestionType;
  /** 选择题的选项，按 A/B/C/D 顺序存放 */
  options: string[];
  myAnswer: string;
  correctAnswer: string;
}

/** 模拟数据只写题干和答案，题型与选项由 detectQuestion 统一推断 */
type RecognitionSeed = Omit<RecognitionResult, "type" | "options">;

/**
 * 演示用的模拟识别结果。真正接后端后，这里整体替换成接口返回值；
 * 确认页依然使用同一份字段，所以界面不需要再改。
 */
const BY_CHAPTER: Record<string, RecognitionSeed> = {
  三角函数: {
    topic: "辅助角公式",
    stem: "已知函数 f(x)=2sin x·cos x + 2√3cos²x，求 f(x) 的最小正周期和最大值。",
    myAnswer: "最小正周期 π，最大值 2√3（没有化简到位）。",
    correctAnswer:
      "f(x)=sin2x+√3cos2x+√3=2sin(2x+π/3)+√3，最小正周期 π，最大值 2+√3。",
  },
  导数: {
    topic: "含参单调性",
    stem: "设函数 f(x)=x³-3ax+1，讨论 a 的取值对 f(x) 单调性的影响。",
    myAnswer: "f'(x)=3x²-3a，当 a>0 时在 (-√a,√a) 上递减。",
    correctAnswer:
      "f'(x)=3(x²-a)。a≤0 时在 R 上单调递增；a>0 时在 (-∞,-√a) 和 (√a,+∞) 递增，在 (-√a,√a) 递减。",
  },
  极限: {
    topic: "等价无穷小",
    stem: "求极限 lim(x→0) (e^x - 1 - x)/x²。",
    myAnswer: "0（直接用 e^x-1~x 替换了）。",
    correctAnswer: "1/2（e^x = 1+x+x²/2+o(x²)）。",
  },
  数列: {
    topic: "错位相减",
    stem: "已知 aₙ=n·3ⁿ，求数列 {aₙ} 的前 n 项和 Sₙ。",
    myAnswer: "Sₙ=(n-1)·3ⁿ+3/2（符号写反了）。",
    correctAnswer: "Sₙ=((2n-1)·3ⁿ⁺¹+3)/4。",
  },
  文言文: {
    topic: "文言文翻译",
    stem: '把下面的句子翻译成现代汉语："所以遣将守关者，备他盗之出入与非常也。"',
    myAnswer: "所以派将领把守关口，是为了防备盗贼的进出和意外。",
    correctAnswer:
      "之所以派将领把守函谷关，是为了防备其他盗贼进来和意外的变故。",
  },
  完形: {
    topic: "完形填空",
    stem: "The moment I saw the lost child, I knew I had to ______. A. turn up  B. step in  C. give away  D. take off",
    myAnswer: "A（turn up）",
    correctAnswer: "B（step in 表示介入、出手帮忙）。",
  },
  牛顿定律: {
    topic: "牛顿第二定律",
    stem: "质量为 2 kg 的物体在水平面上受到 10 N 的水平拉力，摩擦力为 2 N，求物体的加速度。",
    myAnswer: "5 m/s²",
    correctAnswer: "a=(F-f)/m=(10-2)/2=4 m/s²。",
  },
  化学平衡: {
    topic: "化学平衡移动",
    stem: "对于反应 N₂(g)+3H₂(g)⇌2NH₃(g)，在恒温恒容下增大 N₂ 的浓度，平衡如何移动？",
    myAnswer: "向左移动。",
    correctAnswer: "向右移动，但 N₂ 的转化率降低。",
  },
};

const BY_SUBJECT: Record<string, RecognitionSeed> = {
  数学: {
    topic: "函数与导数",
    stem: "已知函数 f(x)=x³-3x+1，求 f(x) 在区间 [-2,2] 上的单调区间与极值。",
    myAnswer: "f'(x)=3x²-3，增区间是 (-∞,-1) 和 (1,+∞)。",
    correctAnswer:
      "f'(x)=3(x-1)(x+1)；增区间 (-∞,-1)、(1,+∞)，减区间 (-1,1)；极大值 f(-1)=3，极小值 f(1)=-1。",
  },
  语文: {
    topic: "文言文翻译",
    stem: '把下面的句子翻译成现代汉语："所以遣将守关者，备他盗之出入与非常也。"',
    myAnswer: "所以派将领把守关口，是为了防备盗贼的进出和意外。",
    correctAnswer:
      "之所以派将领把守函谷关，是为了防备其他盗贼进来和意外的变故。",
  },
  英语: {
    topic: "完形填空",
    stem: "The moment I saw the lost child, I knew I had to ______. A. turn up  B. step in  C. give away  D. take off",
    myAnswer: "A（turn up）",
    correctAnswer: "B（step in 表示介入、出手帮忙）。",
  },
  物理: {
    topic: "牛顿第二定律",
    stem: "质量为 2 kg 的物体在水平面上受到 10 N 的水平拉力，摩擦力为 2 N，求物体的加速度。",
    myAnswer: "5 m/s²",
    correctAnswer: "a=(F-f)/m=(10-2)/2=4 m/s²。",
  },
  化学: {
    topic: "化学平衡移动",
    stem: "对于反应 N₂(g)+3H₂(g)⇌2NH₃(g)，在恒温恒容下增大 N₂ 的浓度，平衡如何移动？",
    myAnswer: "向左移动。",
    correctAnswer: "向右移动，但 N₂ 的转化率降低。",
  },
};

const FALLBACK: RecognitionSeed = {
  topic: "新录入题目",
  stem: "（模拟识别）已知条件：……，求：……。",
  myAnswer: "（模拟识别）这里会显示识别出的我的答案。",
  correctAnswer: "（模拟识别）这里会显示识别出的正确答案。",
};

function withQuestionMeta(seed: RecognitionSeed): RecognitionResult {
  const detected = detectQuestion(seed.stem);
  return {
    ...seed,
    stem: detected.stem,
    type: detected.type,
    options: detected.options,
  };
}

export function mockRecognition(
  subject: string,
  chapter: string,
): RecognitionResult {
  const byChapter = BY_CHAPTER[chapter];
  if (byChapter) return withQuestionMeta(byChapter);

  const bySubject = BY_SUBJECT[subject];
  if (bySubject) {
    return withQuestionMeta({
      ...bySubject,
      topic: bySubject.topic || chapter,
    });
  }

  return withQuestionMeta({ ...FALLBACK, topic: chapter || FALLBACK.topic });
}

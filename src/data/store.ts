import { reactive } from "vue";
import { MISTAKES } from "./mock";

/** 会话内共享的错题数据；接后端后由接口数据替换 */
export const mistakeStore = reactive(MISTAKES);

/** 更新某道错题的摘要（用户手动编辑） */
export function updateMistakeSummary(id: string, summary: string[]) {
  for (const list of Object.values(mistakeStore)) {
    const item = list.find((m) => m.id === id);
    if (item) {
      item.summary = summary;
      return;
    }
  }
}

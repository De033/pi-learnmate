/**
 * material-browser — 学习素材库浏览工具
 *
 * 学生主动要求查看已准备的学习素材时调用。
 * 列出所有已生成或待生成的知识卡片。
 */

import { Type } from "@earendil-works/pi-ai";
import { defineTool, type ExtensionAPI } from "@earendil-works/pi-coding-agent";

const API = process.env.LEARNMATE_API ?? "http://127.0.0.1:8899";

const browseMaterialsTool = defineTool({
  name: "browse_materials",
  label: "Browse Materials",
  description:
    "列出所有已准备的学习素材。学生说 '看看有什么可学的' 或 '浏览素材' 时调用。",
  parameters: Type.Object({}),
  async execute(_toolCallId, _params, _signal, _onUpdate, _ctx) {
    const resp = await fetch(`${API}/materials`);

    if (!resp.ok) {
      return {
        content: [{ type: "text", text: `获取素材列表失败: HTTP ${resp.status}` }],
        details: {},
      };
    }

    const data = (await resp.json()) as {
      total: number;
      items: Array<{ filename: string; title: string; preview: string; size: number }>;
    };

    if (data.items.length === 0) {
      return {
        content: [{ type: "text", text: "还没有学习资料。在对话中提问，我会为你生成。" }],
        details: data,
      };
    }

    const lines = data.items.map((item, i) =>
      `[${i + 1}] ${item.title}  (${formatSize(item.size)})\n     ${item.preview.slice(0, 80)}`
    );

    return {
      content: [{
        type: "text",
        text: `共 ${data.total} 篇资料\n\n${lines.join("\n\n")}\n\n使用 open_card 工具打开阅读。`,
      }],
      details: data,
    };
  },
});

function formatSize(bytes: number): string {
  if (bytes < 1024) return bytes + "B";
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + "KB";
  return (bytes / 1048576).toFixed(1) + "MB";
}

export default function (pi: ExtensionAPI) {
  pi.registerTool(browseMaterialsTool);
}

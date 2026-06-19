/**
 * knowledge-card — 学习卡片工具
 *
 * 打开知识卡片进行结构化学习。
 * 调用 /card/{id}/meta 获取 JSON 元数据，返回浏览器 URL。
 */
import { Type } from "@earendil-works/pi-ai";
import { defineTool, type ExtensionAPI } from "@earendil-works/pi-coding-agent";

const API = process.env.LEARNMATE_API ?? "http://127.0.0.1:8899";

const openCardTool = defineTool({
  name: "open_card",
  label: "Open Card",
  description:
    "打开一张知识卡片开始学习。学生选择素材后调用。返回浏览器 URL。",
  parameters: Type.Object({
    material_id: Type.String({
      description: "素材 ID (filename)，来自 browse_materials 返回的列表",
    }),
  }),
  async execute(_toolCallId, params, _signal, _onUpdate, _ctx) {
    const filename = encodeURIComponent(params.material_id);

    // Use /meta endpoint for JSON metadata (not the HTML content endpoint)
    const resp = await fetch(`${API}/card/${filename}/meta`);

    if (!resp.ok) {
      return {
        content: [
          {
            type: "text",
            text: `打开卡片失败: HTTP ${resp.status}。请确认 material_id 正确。`,
          },
        ],
        details: {},
      };
    }

    const data = (await resp.json()) as {
      filename: string;
      title: string;
      url: string;
      size: number;
    };

    return {
      content: [
        {
          type: "text",
          text:
            `✦ ${data.title}\n` +
            `   浏览器地址: ${data.url}\n` +
            `   文件大小: ${(data.size / 1024).toFixed(1)} KB\n\n` +
            `请在浏览器中打开上述地址开始学习。`,
        },
      ],
      details: data,
    };
  },
});

export default function (pi: ExtensionAPI) {
  pi.registerTool(openCardTool);
}

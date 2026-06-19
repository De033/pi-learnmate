/**
 * review-scheduler — 间隔复习调度工具
 *
 * 基于 SM-2 算法管理复习队列。检查待复习项、提交复习结果。
 */

import { Type } from "@earendil-works/pi-ai";
import { defineTool, type ExtensionAPI } from "@earendil-works/pi-coding-agent";

const API = process.env.LEARNMATE_API ?? "http://127.0.0.1:8899";

const checkReviewsTool = defineTool({
  name: "check_reviews",
  label: "Check Reviews",
  description:
    "查看今日待复习的知识点列表。学生说 '复习' 或 '今天要复习什么' 时调用。",
  parameters: Type.Object({
    limit: Type.Optional(
      Type.Number({
        description: "返回条数上限，默认 10",
      })
    ),
  }),
  async execute(_toolCallId, params, _signal, _onUpdate, _ctx) {
    const limit = params.limit ?? 10;
    const resp = await fetch(`${API}/review/due?limit=${limit}`);

    if (!resp.ok) {
      return {
        content: [
          { type: "text", text: `查询失败: HTTP ${resp.status}` },
        ],
        details: {},
      };
    }

    const data = (await resp.json()) as {
      due_count: number;
      items: Array<{ card_id: string; due: string; stability: number; difficulty: number }>;
    };

    if (data.items.length === 0) {
      return {
        content: [{ type: "text", text: "今天没有待复习卡片。继续保持！" }],
        details: data,
      };
    }

    const lines = data.items.map((item, i) =>
      `[${i + 1}] ${item.card_id}  (稳定度: ${item.stability?.toFixed(1) || 0})`
    );

    return {
      content: [{
        type: "text",
        text: `今日待复习: ${data.due_count} 项\n\n${lines.join("\n")}\n\n使用 review_item 工具逐项复习。`,
      }],
      details: data,
    };
  },
});

const reviewItemTool = defineTool({
  name: "review_item",
  label: "Review Item",
  description:
    "对单个知识点进行复习。Agent 先出题或提问，学生回答后，根据回答质量评分 (0-5)。",
  parameters: Type.Object({
    review_id: Type.String({
      description: "复习项 ID，来自 check_reviews 返回",
    }),
    quality: Type.Number({
      description:
        "复习质量评分: 0=完全忘记, 1=严重遗忘, 2=有些记得, 3=基本记得, 4=较熟练, 5=完美",
    }),
  }),
  async execute(_toolCallId, params, _signal, _onUpdate, _ctx) {
    const resp = await fetch(`${API}/review/submit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        review_id: params.review_id,
        quality: params.quality,
      }),
    });

    if (!resp.ok) {
      return {
        content: [
          { type: "text", text: `提交失败: HTTP ${resp.status}` },
        ],
        details: {},
      };
    }

    const data = (await resp.json()) as {
      card_id: string; new_stage: number; next_review: string; message: string;
    };

    return {
      content: [{
        type: "text",
        text: `${data.card_id}: ${data.message}\n  阶段: ${data.new_stage}  下次: ${data.next_review}`,
      }],
      details: data,
    };
  },
});

export default function (pi: ExtensionAPI) {
  pi.registerTool(checkReviewsTool);
  pi.registerTool(reviewItemTool);
}

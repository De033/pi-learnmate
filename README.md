# LearnMate — AI 自适应学习助手

基于 pi agent 框架的智能学习系统，实现从终端对话到 FSRS 间隔复习的完整认知闭环。

## 前置依赖

| 依赖 | 用途 |
|------|------|
| Python ≥3.12 | 后端 API |
| Node.js ≥18 | pi agent 运行时 |
| uv | Python 依赖管理 (`pip install uv`) |
| LLM API Key | pi agent 对话 (OpenAI / Anthropic / Google 等任选) |
| Tavily API Key (可选) | 联网搜索 |

## 快速启动

```bash
# 安装
.\setup.ps1          # Windows PowerShell
bash setup.sh        # Linux / macOS / Git Bash

# 配置
cp .env.example .env # 填入 LLM API Key

# 启动
uv run python start.py
```

浏览器自动打开阅读页，pi agent 在独立终端运行。

### 单独启动

```bash
cd python && uv run python server.py                # 仅 API
npx pi --extension extensions/*.ts                  # 仅 agent
```

## 项目结构

```
pi_learnmate/
├── start.py                  # 统一启动
├── package.json              # pi package 配置
├── .env.example              # 环境变量模板
│
├── extensions/               # TypeScript 扩展
│   ├── material-browser.ts   # browse_materials
│   ├── knowledge-card.ts     # open_card
│   └── review-scheduler.ts   # check_reviews + review_item
│
├── skills/                   # Agent 行为指令
│   ├── main/SKILL.md         # 编排者策略
│   ├── review/SKILL.md       # 复习流程
│   └── tavily-search/SKILL.md
│
├── .pi/agents/               # 子 agent 定义
│   ├── knowledge-search.md   # 多源搜索
│   ├── article-generator.md  # HTML 资料生成
│   └── card-generator.md     # FSRS 闪卡生成
│
├── python/                   # Python 后端
│   ├── server.py             # FastAPI (10 端点)
│   ├── store.py              # SQLite 存储层
│   ├── sm2.py                # FSRS 间隔重复 (py-fsrs v6)
│   ├── tavily_search.py      # Tavily 搜索 CLI
│   └── tests/                # 57 单元测试
│
└── web/                      # 浏览器前端
    ├── index.html
    ├── card.html             # 资料阅读
    ├── review.html           # 卡片复习
    └── style.css
```

## 架构

单一 pi agent 作为编排者，调度 3 个子 agent：

| 子 agent | 触发条件 | 产出 |
|----------|----------|------|
| `knowledge-search` | 知识问题 | 搜索结果 + wiki 沉淀 |
| `article-generator` | 知识问题后自动 | HTML 学习资料 |
| `card-generator` | 用户说"做卡片" | 3-5 张 FSRS 卡片 |

**数据存储**：`~/.learnmate/` 下 materials (HTML)、wiki (Markdown)、knowledge.db (SQLite)。

**FSRS**：基于 py-fsrs v6，目标保持率 90%。评分 0-5 映射为 Again / Hard / Good / Easy。

## API

| 端点 | 方法 | 说明 |
|------|------|------|
| `/materials` | GET | 资料列表 |
| `/card/{filename}` | GET | 资料 HTML |
| `/card/{filename}/meta` | GET | 资料元数据 (JSON) |
| `/cards` | GET/POST | 卡片列表 / 创建 |
| `/review/due` | GET | 待复习队列 |
| `/review/submit` | POST | 提交评分 {review_id, quality} |
| `/tasks` | POST | 创建后台任务 |
| `/tasks/pending` | GET | 待处理任务 |
| `/dashboard` | GET | 学习统计 |

## 环境变量

| 变量 | 必需 | 说明 |
|------|------|------|
| `ANTHROPIC_API_KEY` | ¹ | Anthropic |
| `OPENAI_API_KEY` | ¹ | OpenAI |
| `TAVILY_API_KEY` | — | 联网搜索 |
| `LEARNMATE_PORT` | — | API 端口 (默认 8899) |
| `LEARNMATE_DATA` | — | 数据目录 (默认 ~/.learnmate) |

¹ 任选其一，pi 支持多厂商。

## 测试

```bash
cd python && uv run pytest -v    # 57 个测试
```

覆盖 FSRS 调度、SQLite CRUD、API 端点、输入校验、边界情况。

## 许可

MIT

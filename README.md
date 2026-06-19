# LearnMate — AI 自适应学习助手

基于 pi agent 框架的智能学习系统。终端对话 → 静默捕获 → 自动生成资料 → FSRS 间隔复习。

```
学生 → pi TUI → TS 扩展 → Python API → SQLite + 文件系统
                ↘ 子 agent (搜索·写文章·做卡片)
                 ↘ 浏览器 (阅读·复习)
```

## 前置依赖

| 依赖 | 用途 | 安装 |
|------|------|------|
| Python ≥3.12 | 后端 API | https://python.org |
| Node.js ≥18 | pi agent 运行时 | https://nodejs.org |
| uv (Python 包管理器) | 管理 Python 依赖 | `pip install uv` |
| LLM API Key | pi agent 对话 (支持 OpenAI / Anthropic / Google 等) | 任一厂商 |
| Tavily API Key (可选) | 联网搜索 | https://tavily.com |

## 快速启动

```bash
# 一键安装 (Windows PowerShell)
.\setup.ps1
# 或 Linux / macOS / Git Bash
bash setup.sh

# 编辑 .env，填入 LLM API Key (必需) 和 TAVILY_API_KEY (可选)

# 启动
uv run python start.py
```

浏览器自动打开阅读页 `http://127.0.0.1:8899/static/card.html`。
pi agent 在独立终端窗口运行。

### Windows 注意事项

- 如遇 GBK 编码错误，确保终端使用 UTF-8：`chcp 65001`
- `start.py` 使用 `start` 命令打开新终端，仅 Windows 有效
- 如 `npx pi` 找不到，确认 `node_modules/.bin` 在 PATH 中

### 单独启动

```bash
# 只启动 Python API（不含 agent）
cd python && uv run python server.py

# 只启动 pi agent（不含 API）
npx pi --extension extensions/*.ts
```

## Demo 走一遍

```
终端 (pi TUI)                        浏览器
────────────────────────────        ────────────
你: "什么是贝叶斯定理？"
                                   
Agent: [后台搜索中…]                
Agent: 贝叶斯定理描述后验概率与     
       先验的关系…已存入知识库。     
       后台生成资料中，稍候可浏览。   
                                   
你: "看看有什么可学的"              
Agent: 1. 贝叶斯定理.html → 浏览器打开 card.html
       2. 条件概率.html             看到资料列表
                                    
你: "打开第一篇"               → 浏览器打开资料页
   [在浏览器中学习…]                阅读 HTML (含 LaTeX 公式)

你: "做卡片"                        
Agent: [后台生成 3-5 张 FSRS 卡片]

你: "复习"                         
Agent: Q1 贝叶斯公式是什么？    → 浏览器打开 review.html
       你自评 4 分 (Easy)           翻牌查看答案 → 评分
       Q2 …                        下次复习: 7 天后
```

## 项目结构

```
pi_learnmate/
├── start.py                  # 统一启动脚本
├── package.json              # pi package 配置
├── .env.example              # 环境变量模板
├── CLAUDE.md                 # 编排者核心指令
│
├── extensions/               # TS 扩展 (pi 工具注册)
│   ├── material-browser.ts   # browse_materials → GET /materials
│   ├── knowledge-card.ts     # open_card → GET /card/:id
│   └── review-scheduler.ts   # check_reviews + review_item
│
├── skills/                   # Agent 行为指令
│   ├── main/SKILL.md         # 核心编排者 skill
│   ├── review/SKILL.md       # 复习流程 skill
│   └── tavily-search/SKILL.md # 网络搜索 skill
│
├── .pi/agents/               # 子 agent 定义 (pi-subagents)
│   ├── knowledge-search.md   # 4-pass 多源搜索
│   ├── article-generator.md  # HTML 学习资料生成
│   └── card-generator.md     # FSRS 闪卡生成
│
├── python/                   # Python 后端
│   ├── server.py             # FastAPI (10 端点)
│   ├── store.py              # SQLite 存储层
│   ├── sm2.py                # FSRS 间隔重复调度 (py-fsrs v6)
│   ├── tavily_search.py      # Tavily 网络搜索 CLI
│   └── tests/                # 50 单元测试
│
└── web/                      # 浏览器前端
    ├── index.html            # 首页导航
    ├── card.html             # 阅读页 (iframe 渲染 HTML 资料)
    ├── review.html           # 复习页 (翻牌 + FSRS 评分)
    └── style.css             # Tufted paper 主题
```

## 架构

### 编排者模式

单一 pi agent 作为编排者（Orchestrator），调度 3 个子 agent 执行具体任务：

| 子 agent | 触发 | 产出 |
|----------|------|------|
| `knowledge-search` | 任何知识问题 | 搜索结果 + wiki 沉淀 |
| `article-generator` | 知识问题后自动触发 | HTML 学习资料 + wiki 摘要 |
| `card-generator` | 学生说"做卡片" | 3-5 张 FSRS 卡片 |

编排者自己只做 5 件事：浏览素材、打开卡片、检查待复习、提交评分、快速单卡。

### 数据存储

- `~/.learnmate/materials/*.html` — 学习资料 (HTML + MathJax, 4 章节模板)
- `~/.learnmate/wiki/*.md` — 知识库 (Markdown + `[[wikilink]]` 反链)
- `~/.learnmate/knowledge.db` — 结构化数据 (WAL 模式, 6 张表)

### FSRS 间隔重复

基于 [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs) v6，目标保持率 90%。

| 学生评分 | FSRS Rating | 效果 |
|----------|------------|------|
| 0-1 | Again | 重置，今天再复习 |
| 2 | Hard | 缩短间隔 |
| 3 | Good | 正常延长 |
| 4-5 | Easy | 大幅延长 |

## API 参考

| 端点 | 方法 | 说明 |
|------|------|------|
| `/materials` | GET | 列出所有 HTML 资料文件 |
| `/card/{filename}` | GET | 返回资料 HTML 内容 |
| `/cards` | POST | 创建复习卡片 (自动入 FSRS 队列) |
| `/cards` | GET | 列出卡片 (?concept_id= 筛选) |
| `/review/due` | GET | 今日待复习卡片 (?limit=) |
| `/review/submit` | POST | 提交评分 `{review_id, quality: 0-5}` |
| `/tasks` | POST | 创建后台任务 |
| `/tasks/pending` | GET | 待处理任务 |
| `/tasks/{id}` | PUT | 更新任务状态 |
| `/dashboard` | GET | 学习统计 (卡片数/待复习/资料数) |

## 环境变量

| 变量 | 必需 | 默认值 | 说明 |
|------|------|--------|------|
| `ANTHROPIC_API_KEY` | ✅¹ | — | pi agent LLM (Anthropic) |
| `OPENAI_API_KEY` | ✅¹ | — | pi agent LLM (OpenAI) |
| `TAVILY_API_KEY` | — | — | 联网搜索 (不设则仅本地 wiki) |
| `LEARNMATE_PORT` | — | 8899 | API 监听端口 |
| `LEARNMATE_DATA` | — | `~/.learnmate` | 数据存储目录 |

¹ 任选其一即可，pi 支持多厂商。

在 `.env` 文件中设置，`start.py` 自动加载。

## 测试

```bash
cd python && uv run pytest -v    # 50 个测试, ~2s
```

覆盖范围：FSRS 调度、SQLite CRUD、API 端点、边界情况（缺失/无效输入/空数据）。

## 已知限制

- pi agent 不在 PATH 时需手动确保 `npx pi` 可用
- 前端 API 地址硬编码 `127.0.0.1:8899`，修改端口需同步更新 HTML
- 尚无用户认证/多用户支持
- Tavily 搜索每月有免费额度限制

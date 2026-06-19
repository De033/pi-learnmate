# LearnMate 架构与工作流程

> 生成时间：2026-06-03
> 基于 D:\pi_il\pi_learnmate 全部代码分析

---

## 一、系统概览

LearnMate 是一个 **基于 pi agent 框架的 AI 自适应学习系统**。它通过终端对话交互，利用编排者（Orchestrator）模式调度多个子 agent 完成搜索、资料生成、卡片制作和间隔复习，提供完整的学习闭环。

```
┌─────────────────────────────────────────────────────────────┐
│                        学生（终端 TUI）                      │
└─────────────────────────┬───────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────┐
│                   pi Agent（编排者 Orchestrator）              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │  决策引擎：判断意图 → 调度 subagent / 直接调工具        │  │
│  └────────────────────────────────────────────────────────┘  │
│                          │                                    │
│  ┌────────┬─────────┬────┴────┬──────────┬──────────────┐   │
│  │        │         │         │          │              │   │
│  ▼        ▼         ▼         ▼          ▼              ▼   │
│ subagent  subagent  TS 扩展  TS 扩展    TS 扩展         │  │
│ (搜索)   (生成)    (浏览)   (打开卡)   (复习)           │  │
└─────────────────────────┬───────────────────────────────────┘
                          │ HTTP API
┌─────────────────────────▼───────────────────────────────────┐
│               Python 后端（FastAPI + SQLite）                  │
│  ┌──────────┬──────────┬──────────┬──────────────────────┐  │
│  │ server   │ store    │ sm2      │ tavily_search        │  │
│  │ (路由)   │ (SQLite) │ (FSRS)   │ (网络搜索)            │  │
│  └──────────┴──────────┴──────────┴──────────────────────┘  │
│                          │                                    │
│  ┌───────────────────────┴──────────────────────────────┐   │
│  │  ~/.learnmate/                                       │   │
│  │    ├── materials/*.html    ← HTML 学习资料              │   │
│  │    ├── wiki/*.md           ← 知识库（Markdown 反链）    │   │
│  │    └── knowledge.db        ← SQLite（卡片/FSRS/活动）    │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────┬───────────────────────────────────┘
                          │
┌─────────────────────────▼───────────────────────────────────┐
│               Web 浏览器（前端）                               │
│  card.html（阅读）  review.html（复习）  style.css           │
└─────────────────────────────────────────────────────────────┘
```

---

## 二、代码目录结构

```
D:\pi_il\pi_learnmate\
│
├── CLAUDE.md                 # 编排者核心指令（铁律、决策流程）
├── start.py                  # 统一启动脚本（API + pi Agent + 浏览器）
├── main.py                   # 占位入口
│
├── package.json              # pi package 配置（挂载 extensions + skills）
│
├── .pi/agents/               # 子 agent 定义（pi-subagents 格式 .md）
│   ├── knowledge-search.md   # 多源深度搜索 agent
│   ├── article-generator.md  # HTML 学习资料生成 agent
│   ├── card-generator.md     # FSRS 闪卡生成 agent
│
├── extensions/               # TypeScript 扩展（pi 自定义工具）
│   ├── material-browser.ts   # browse_materials 工具
│   ├── knowledge-card.ts     # open_card 工具
│   └── review-scheduler.ts   # check_reviews + review_item 工具
│
├── skills/                   # Agent 行为指令
│   ├── main/SKILL.md         # 编排者对话 skill（核心策略）
│   ├── review/SKILL.md       # 复习流水线 skill
│   └── tavily-search/SKILL.md # 网络搜索 skill
│
├── python/                   # Python 后端
│   ├── server.py             # FastAPI 服务（9 个端点）
│   ├── store.py              # SQLite 存储层（8 张表/文件区）
│   ├── sm2.py                # FSRS 间隔重复调度器
│   └── tavily_search.py      # Tavily 网络搜索 CLI
│
├── web/                      # 浏览器端
│   ├── card.html             # 资料阅读页（iframe + 快速加卡）
│   ├── review.html           # 复习页（翻牌 + 评分 + 进度）
│   └── style.css             # "Tufted paper" 主题样式
│
└── research/                 # 研究笔记（规划产物）
```

---

## 三、核心架构分层详解

### 3.1 编排层（Orchestrator Layer）— CLAUDE.md

**角色定义**：LearnMate 主 Agent 是编排者（Orchestrator），**不是知识库**。

**铁律**：
1. 收到知识问题 → 必须 spawn `knowledge-search`，不可用训练数据回答
2. 生成资料 → spawn `article-generator`
3. 制作卡片 → spawn `card-generator`
4. 学生回答完问题 → 只 offer **一个**下一步（文章 → 卡片，按顺序）

**编排者只做的 5 件事**：
| 操作 | 工具 | 说明 |
|------|------|------|
| 浏览素材 | `browse_materials` | 列出 ~/.learnmate/materials/ 所有 HTML |
| 打开卡片 | `open_card` | 在浏览器打开指定素材 |
| 检查待复习 | `check_reviews` | 查询 FSRS 队列中的 due items |
| 提交复习 | `review_item` | 提交 0-5 评分到 FSRS 调度器 |
| 快速单卡 | `curl POST /cards` | 学生说"就加这一张卡"时用 |

**决策流程**（每收到学生消息执行一次）：
```
学生消息
  → 知识问题？ → spawn knowledge-search → 等结果 → 提炼 ≤3 句回复
  → "生成资料"？→ spawn article-generator → 告知"后台生成中"
  → "做卡片"？  → spawn card-generator
  → "复习/浏览"？→ 直接调对应 TS 扩展工具
  → 其他        → 简短引导到以上某路径
```

### 3.2 子 Agent 层（Subagent Layer）— .pi/agents/

所有子 agent 通过 [pi-subagents](https://github.com/nicobailon/pi-subagents) 框架调度。

#### 3.2.1 `knowledge-search` — 多源深度搜索

| 属性 | 值 |
|------|-----|
| 名称 | knowledge-search |
| 模式 | Explore（探索型） |
| 工具 | read, write, bash, grep, web_fetch, batch_web_fetch |
| 思维 | high（深度推理） |
| 上下文继承 | 不继承（独立 session） |

**4-pass 搜索流程**：

```
Pass 0: 本地 Wiki
  grep -rli "{query}" ~/.learnmate/wiki/ → 读匹配文件 → 判断是否够用
  （够用则直接返回，跳过外部搜索）

Pass 1: Web 搜索
  tavily-search CLI → 获取 URL 列表
  batch_web_fetch(URLs, format="markdown") → 批量提取正文
  web_fetch(url, format="markdown") → 深度提取重点页面

Pass 2: 本地资料库
  curl GET /materials → 检查已有 HTML 文章
  cat ~/.learnmate/materials/{file} → 提取关键内容

Pass 3: 卡片库
  curl GET /cards → 检查已有 Q&A 对

输出:
  1. 结构化摘要 → 传给主 Agent（≤3 句提炼）
  2. 写入 ~/.learnmate/wiki/{概念名}.md（Markdown + [[wikilink]]）
```

#### 3.2.2 `article-generator` — HTML 学习资料生成

| 属性 | 值 |
|------|-----|
| 名称 | article-generator |
| 模式 | general-purpose |
| 工具 | read, write, bash, grep, web_fetch, batch_web_fetch |
| 思维 | high |
| 上下文继承 | 不继承 |

**流程**：
```
Phase 1: 深度研究
  ├── 查本地 wiki 看已有知识
  ├── tavily-search + batch_web_fetch 获取外部资料
  ├── 检查已有 materials（防重复）
  └── 检查已有 cards（知关联）

Phase 2: 写 HTML
  ├── 模板包含 4 个固定 section:
  │   背景与直觉 → 核心概念 → 深入理解 → 应用与联系
  ├── LaTeX 公式支持（$ $ / $$ $$ + MathJax CDN）
  └── "Tufted paper" 配色（#2C2C2C 文字 / #FAF8F3 背景）

Phase 3: 保存
  ├── HTML → ~/.learnmate/materials/{slug}.html（自动去重）
  └── 摘要 → ~/.learnmate/wiki/{概念名}.md（含 [[backlinks]]）
```

#### 3.2.3 `card-generator` — FSRS 闪卡生成

| 属性 | 值 |
|------|-----|
| 名称 | card-generator |
| 模式 | general-purpose |
| 工具 | read, bash, grep |
| 思维 | high |
| 上下文继承 | 不继承 |

**流程**：
```
Phase 1: 分析源文本
  ├── 读取学生提供的源材料
  ├── grep 查 wiki 关联概念
  └── curl GET /cards 查已有卡片（防重复）

Phase 2: 生成 3-5 张卡片（必须覆盖所有类型）
  ├── 定义卡（"P(A|B) 代表什么？"）
  ├── 公式卡（"写出贝叶斯公式"）
  ├── 应用卡（"为什么阳性检测 ≠ 患病？"）
  ├── 边界卡（"P(A|B) 何时等于 P(A)？"）
  └── 关联卡（"贝叶斯定理与条件概率的关系？"）

Phase 3: 保存
  └── curl POST /cards 逐张提交（含 source_article_id 建立溯源）
```

### 3.3 扩展层（Extension Layer）— TypeScript

![注：`package.json` 中 `pi.extensions` 指向 `./extensions`，pi 自动扫描挂载]

#### 3.3.1 `material-browser.ts` — browse_materials 工具

```typescript
// 定义：TypeScript defineTool，注册到 pi 框架
// 调用：GET http://127.0.0.1:8899/materials
// 返回：{ total, items: [{ filename, title, preview, size }] }
// 空列表：返回 "还没有学习资料。在对话中提问，我会为你生成。"
```

#### 3.3.2 `knowledge-card.ts` — open_card 工具

```typescript
// 定义：defineTool({ name: "open_card", parameters: { material_id } })
// 调用：GET http://127.0.0.1:8899/card/{material_id}
// 返回：{ title, url, concept, sections, source_question }
// 输出到 TUI：标题 + 浏览器 URL + 章节路径 + 来源
```

#### 3.3.3 `review-scheduler.ts` — check_reviews + review_item 工具

```typescript
// check_reviews:
//   调用 GET /review/due?limit=N
//   空列表 → "今天没有待复习卡片。继续保持！"
//   有列表 → 逐项展示 card_id + 稳定度

// review_item:
//   参数: review_id + quality (0-5)
//   调用 POST /review/submit
//   返回: { card_id, new_stage, next_review, message }
//   message 自适应：0-1="遗忘是记忆过程的一部分"
//                2="有点生疏，已缩短间隔"
//                3="不错！间隔已延长"
//                4-5="掌握得很好！间隔大幅延长"
```

### 3.4 后端层（Backend Layer）— Python FastAPI

#### 3.4.1 `server.py` — FastAPI 服务

| 端点 | 方法 | 说明 |
|------|------|------|
| `/materials` | GET | 列出所有 HTML 资料 |
| `/card/{filename}` | GET | 返回单篇资料 HTML |
| `/review/due` | GET | 今日待复习卡片 |
| `/review/submit` | POST | 提交复习评分 |
| `/cards` | POST | 创建一张卡片 |
| `/cards` | GET | 列出所有卡片 |
| `/tasks` | POST | 创建后台任务 |
| `/tasks/pending` | GET | 待处理任务列表 |
| `/tasks/{id}` | PUT | 更新任务状态 |
| `/dashboard` | GET | 学习统计面板 |

CORS：全开放（开发阶段），静态文件挂载 `web/` 在 `/static`，`materials/` 在 `/materials-html`。

#### 3.4.2 `store.py` — SQLite 存储层

**文件存储**（无 DB 表，文件系统即源）：
- `~/.learnmate/materials/*.html` — HTML 学习资料
- `~/.learnmate/wiki/*.md` — Agent 知识库（Markdown + 反链）

**SQLite 表结构**（`~/.learnmate/knowledge.db`，WAL 模式）：

| 表名 | 用途 | 关键字段 |
|------|------|----------|
| `fsrs_state` | FSRS 调度状态 | card_id, card_json, due, stability, difficulty, review_count, last_review |
| `cards` | 卡片内容 | id, concept_id, question, answer, source_article_id, source_block |
| `quiz_sessions` | 测验会话 | id, concept_id, questions_json, total, correct, passed |
| `activity_log` | 活动日志 | id, action, concept_id, details, timestamp |
| `task_queue` | 任务队列 | id, type, status, concept_id, payload, result |
| `settings` | 键值设置 | key, value |

**数据流示例**（创建一张卡片）：
```
server.py POST /cards
  → store.create_card(concept_id, question, answer, source_article_id, source_block)
    → INSERT INTO cards
    → 返回 card_id
  → sm2.process_review(card_id, quality=0)
    → store.get_fsrs_card(card_id)
    → Card.from_dict() / init_card()
    → scheduler.review_card(card, rating.Again)
    → store.save_fsrs_card(card_id, new_card.to_dict())
    → store.log_activity("review", card_id, review_info)
  → store.log_activity("card_create", card_id, {card_id})
  → 返回 { id, status: "created" }
```

#### 3.4.3 `sm2.py` — FSRS 间隔重复调度器

基于开源 [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs) v6.0+ 实现。

**核心概念**：
| 参数 | 含义 | 范围 |
|------|------|------|
| Stability (S) | 记忆稳定度，越高忘得越慢 | 0+（天） |
| Difficulty (D) | 材料难度，影响稳定性增长 | 0-1 |
| Retrievability (R) | 回忆概率，随时间衰减 | 0-1 |

**评分映射**（学生 0-5 → FSRS Rating）：
| 学生评分 | FSRS Rating | 含义 | 调度效果 |
|----------|------------|------|----------|
| 0-1 | Again | 完全忘记 | 重置间隔 |
| 2 | Hard | 有些印象 | 缩短间隔 |
| 3 | Good | 基本记得 | 正常延长 |
| 4-5 | Easy | 熟练/完美 | 大幅延长 |

**目标记忆率**：90%（`desired_retention=0.9`）

**复习流水线** `process_review(card_id, quality)`：
```
1. store.get_fsrs_card(card_id) → 读取 Card 对象
2. _to_rating(quality) → 映射 Rating
3. scheduler.review_card(card, rating) → 新 Card + 日志
4. store.save_fsrs_card(card_id, new_card.to_dict())
5. store.log_activity("review", card_id, {rating, scheduled_days, stability, difficulty})
6. 返回 { card_id, new_stage, next_review, message }
```

**下次复习时间的语义展示**：
| scheduled_days | 显示 |
|----------------|------|
| ≤0 | "今天" |
| 1 | "明天" |
| 2-6 | "N 天后" |
| 7-29 | "N 周后" |
| ≥30 | "N 月后" |

#### 3.4.4 `tavily_search.py` — 网络搜索 CLI

```
Usage: uv run python tavily_search.py "query" [max_results]
输出：JSON { query, answer, results: [{ title, url, content }] }
依赖：TAVILY_API_KEY 环境变量
搜索深度：advanced（Tavily 高级搜索，含 AI 摘要）
```

### 3.5 前端层（Frontend Layer）— 浏览器

#### `card.html` — 阅读页

- URL 参数 `?file={filename}` 直接加载指定资料
- 两层视图：资料库列表（`GET /materials`）→ iframe 内嵌文章
- 侧边栏：快速卡片创建（问题 + 答案 → `POST /cards`）
- 渲染：iframe 显示 HTML（含 MathJax LaTeX 渲染）

#### `review.html` — 复习页

- 双标签页：**阅读进度** 和 **卡片**
- 翻牌交互：点击卡片 → 正面（问题）翻转 → 背面（答案 + 评分按钮）
- 0-5 评分按钮，提交后显示结果和下次复习时间
- 并行加载 `GET /cards` + `GET /review/due?limit=20`

---

## 四、完整工作流

### 场景 A：学生提出知识问题

```
[学生] "什么是贝叶斯定理？"
                           ↓
[编排者] 意图识别 ← 知识性问题
                           ↓
[编排者] spawn knowledge-search {
  "搜索 贝叶斯定理。
   关注：公式推导、直观理解、常见应用。
   学生水平：新手。
   输出：结构化摘要 + 来源 + 写入 wiki。"
}
                           ↓
[knowledge-search]
  Pass 0: grep -rli "贝叶斯" ~/.learnmate/wiki/  ← 有缓存则直接返回
  Pass 1: tavily-search "贝叶斯定理" → web_fetch URL
  Pass 2: curl GET /materials → 检查已有资料
  Pass 3: curl GET /cards → 检查已有卡片
  → 写入 ~/.learnmate/wiki/贝叶斯定理.md
  → 返回结构化摘要
                           ↓
[编排者] 提炼 → ≤3句回复学生
  "贝叶斯定理描述了后验概率 P(A|B) 与先验 P(A)
   和似然 P(B|A) 的关系：P(A|B)=P(B|A)P(A)/P(B)。
   已存入知识库。要为它生成详细学习资料吗？"
                           ↓
[学生] "好，生成资料"
                           ↓
[编排者] spawn article-generator {
  "主题: 贝叶斯定理
   概念: 先验概率、后验概率、似然、归一化常数
   学生水平: 新手
   输出 1500-2500 词 HTML，含背景→公式→应用→练习"
   + 告知学生 "学习资料后台生成中……"
}
                           ↓
[article-generator]
  → 深度研究 + 写 HTML
  → 存入 ~/.learnmate/materials/贝叶斯定理.html
  → 存入 ~/.learnmate/wiki/贝叶斯定理.md（更新）
  → POST /tasks 标记完成
```

### 场景 B：学生主动复习

```
[学生] "复习"
                           ↓
[编排者] 意图识别 ← 复习
                           ↓
[编排者] 调用 check_reviews(limit=10)
  → GET /review/due?limit=10
  → 返回列表展示
                           ↓
[编排者] 逐项：
  展示问题 → 学生自评 → 调用 review_item(review_id, quality)
  → POST /review/submit
  → FSRS 更新 stability/difficulty/due
                           ↓
[学生完成所有项]
  → 总结：完成 X 项，下次复习时间
```

### 场景 C：学生浏览素材

```
[学生] "看看有什么可学的"
                           ↓
[编排者] 调用 browse_materials()
  → GET /materials
  → 返回素材列表（标题 + 大小 + 预览）
                           ↓
[学生] "打开第一篇"
                           ↓
[编排者] 调用 open_card(material_id)
  → GET /card/{filename} → 返回 {title, url, sections, source_question}
  → 告知学生浏览器地址
                           ↓
[学生学完后]
  → offer 下一步（卡片/测验）
```

---

## 五、关键设计决策

### 5.1 编排者模式

**为什么不是 monolithic agent？**
- 知识搜索、文章生成、卡片制各需要不同的上下文和工具权限（隔离性）
- 子 agent 可在独立 session 中运行，不污染主对话
- 编排者负责"调度 + 提炼"，子 agent 负责"执行"
- 异步生成不阻塞学生对话

### 5.2 三层存储策略

| 层级 | 存储 | 用途 | 索引方式 |
|------|------|------|----------|
| 知识库 | `wiki/*.md` | Agent 间共享的语义知识 | `[[wikilink]]` 反链 + grep |
| 资料 | `materials/*.html` | 学生阅读的学习材料 | 文件名 + 文件系统 |
| 调度 | `knowledge.db` (SQLite) | 卡片内容 + FSRS 状态 + 活动日志 | SQL 索引 |

这种分层设计确保了：
- wiki 可被 grep 直接搜索（subagent 共享）
- materials 可直接被浏览器 iframe 渲染
- DB 只存结构化数据（卡片、调度、日志）

### 5.3 FSRS 集成方式

- 卡片创建即初始化（`quality=0` = `Rating.Again`）确保 FSRS 状态存在
- 复习时从 DB 反序列化 `Card.from_dict()`，更新后 `card.to_dict()` 写回
- `get_due_reviews` 用 SQL `date(due) <= today` 查询
- 评分映射简化：学生 0-5 → FSRS 4 级（Again/Hard/Good/Easy）

### 5.4 子 agent 上下文隔离

```
每个 spawn 都带自包含的 brief：
  "搜索 X。关注 Y、Z。学生水平：初级。输出：摘要 + wiki。"

不依赖对话历史 → 子 agent 可并行或异步执行
知识搜索 agent 写入 wiki → 后续搜索直接命中本地缓存（Pass 0 跳过外部搜索）
```

### 5.5 前后端通信

```
pi Agent (TS 扩展) ──HTTP──→ Python 后端 (FastAPI)
         │                          │
         │ 注册 defineTool          │ SQLite + 文件系统
         │                          │
         └── 浏览器 (静态 HTML) ←───┘
               (card.html / review.html)
```

- TS 扩展通过 `defineTool` 注册到 pi 框架，调用时发 HTTP 请求到 FastAPI
- 浏览器直连 FastAPI（`http://127.0.0.1:8899`）
- 无 WebSocket，纯 request-response（不需要实时推送）

---

## 六、依赖关系

```
pi-learnmate（npm package）
  ├── @earendil-works/pi-ai           ← pi AI 类型/工具定义
  ├── @earendil-works/pi-coding-agent  ← pi agent 运行时
  │
  ├── pi-subagents（npm）               ← 子 agent 调度框架（自定义 skill）
  │
  └── Python（uv）
      ├── fastapi + uvicorn            ← HTTP API 服务
      ├── fsrs (>=6.0.0)              ← 间隔重复算法
      ├── tavily                       ← 网络搜索
      ├── sqlite3（内置）               ← 存储
      └── python-dotenv                ← 环境变量
```

---

## 七、配置与启动

### 环境变量

| 变量 | 默认值 | 必需 | 说明 |
|------|--------|------|------|
| `ANTHROPIC_API_KEY` | — | ✅ | pi agent LLM |
| `TAVILY_API_KEY` | — | ❌ | 启用网络搜索 |
| `LEARNMATE_PORT` | 8899 | ❌ | Python API 端口 |
| `LEARNMATE_DATA` | `~/.learnmate` | ❌ | 数据目录 |

### 启动流程

```
start.py
  │
  ├── 加载 .env
  │
  ├── 启动 Python API（uv run python server.py）
  │   ├── FastAPI 监听 127.0.0.1:8899
  │   ├── 挂载 web/ → /static
  │   └── 挂载 materials/ → /materials-html
  │
  ├── 启动 pi Agent（npx pi --extension extensions/*.ts）
  │   ├── 加载 CLAUDE.md（编排者策略）
  │   ├── 加载 skills/main/SKILL.md（核心 skill）
  │   ├── 加载 skills/review/SKILL.md（复习 skill）
  │   ├── 加载 skills/tavily-search/SKILL.md（搜索 skill）
  │   └── 注册 browse_materials / open_card / check_reviews / review_item 工具
  │
  └── 打开浏览器 → http://127.0.0.1:8899/static/card.html
```

---

## 八、数据流全景图

```
                      ┌──────────┐
                      │  学生输入  │
                      └────┬─────┘
                           │
                    ┌──────▼──────┐
                    │ pi Agent    │
                    │ (编排者)     │
                    └──┬───┬───┬──┘
                       │   │   │
           ┌───────────┘   │   └───────────┐
           ▼               ▼               ▼
    ┌────────────┐  ┌────────────┐  ┌────────────┐
    │ spawn      │  │ spawn      │  │ 直接调用    │
    │ subagent   │  │ subagent   │  │ TS 扩展     │
    └──────┬─────┘  └──────┬─────┘  └──────┬─────┘
           │               │               │
           │  HTTP         │  HTTP         │  HTTP
           ▼               ▼               ▼
    ┌─────────────────────────────────────────────┐
    │         Python 后端 (FastAPI)                │
    ├─────────────────────────────────────────────┤
    │  store.py    ← 读写        ← 文件系统        │
    │  sm2.py      ← 调度        ← SQLite         │
    │  tavily      ← 搜索        ← 网络           │
    └──────┬──────────────────────────────┬───────┘
           │                              │
           ▼                              ▼
    ┌────────────┐               ┌────────────┐
    │ SQLite DB  │               │ 文件系统     │
    │ knowledge  │               │ materials/  │
    │ .db        │               │ wiki/       │
    └────────────┘               └────────────┘
           │                              │
           │                              │
           ▼                              ▼
    ┌─────────────────────────────────────────────┐
    │         Web 浏览器                           │
    │  card.html  ← iframe ← materials/*.html     │
    │  review.html ← API ← 复习数据               │
    └─────────────────────────────────────────────┘
```

---

## 九、质量保证

50 个单元测试位于 `python/tests/`，通过 `uv run pytest` 执行，覆盖：
- FSRS 调度正确性
- SQLite CRUD 操作
- API 端点的响应格式
- 边界情况（空列表、无效评分、缺失资源等）

---

*本文档由 AI 基于完整源码分析自动生成，版本对应 LearnMate v0.1.0*

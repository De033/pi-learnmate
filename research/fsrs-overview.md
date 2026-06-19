# FSRS 完全指南：自由间隔重复调度器

> **FSRS** = Free Spaced Repetition Scheduler  
> 作者：Jarrett Ye（GitHub: LMSherlock）  
> 开源组织：[open-spaced-repetition](https://github.com/open-spaced-repetition)

---

## 1. 什么是 FSRS？

FSRS 是一种**现代的、基于机器学习**的间隔重复调度算法。它取代了传统的 SM-2 算法（Anki 的默认算法），能够更精准地预测你何时即将忘记某张卡片，并在最佳时机安排复习。

**核心思想**：每个人的记忆模式不同。FSRS 通过分析你的复习历史，用梯度下降优化出**专属于你**的记忆参数，从而最大化复习效率。

### 为什么叫 "Free"？
- **Free（自由）**：不绑定任何特定软件，任何人可在任何平台免费使用
- **开源**：代码完全开放，协议宽松

### 起源
- Jarrett Ye 在开发记忆应用 MaiMemo 时创建
- 基于 Piotr Wozniak（SuperMemo 创始人）提出的 **DSR 模型**
- 2023 年被正式整合进 Anki（v23.10+）

---

## 2. DSR 三要素记忆模型

FSRS 用**三个变量**完整描述大脑中一段记忆的状态：

```
┌──────────────────────────────────────────────────┐
│                DSR 记忆状态模型                     │
│                                                    │
│   Difficulty (D) ─── 难度     [1, 10]              │
│        ↓                                           │
│   Stability (S)  ─── 稳定性   [0, +∞) 天           │
│        ↓                                           │
│   Retrievability (R) ── 可提取概率  [0, 1]         │
│                                                    │
└──────────────────────────────────────────────────┘
```

### 2.1 难度 Difficulty (D)
- **含义**：这张卡片本身的固有难度，范围 1-10
- **变化**：每次复习后根据评分更新
  - 评分高（Easy/Good）→ 难度略微下降
  - 评分低（Hard/Again）→ 难度上升
- **作用**：影响稳定性增长速度（越难的材料，稳定性增长越慢）

### 2.2 稳定性 Stability (S)
- **含义**：记忆的存储强度——数值越大，遗忘越慢
- **单位**：天
- **定义**：使可提取概率从 100% 降到 90% 所需的天数
- **变化**：每次成功复习后倍增，失败后重置

### 2.3 可提取概率 Retrievability (R)
- **含义**：此刻正确回忆这张卡片的概率，范围 [0, 1]
- **计算**：由稳定性 S 和距上次复习的时间 t 动态计算
- **关键**：这是 FSRS 决定"该不该复习"的核心依据

---

## 3. 核心公式

### 3.1 遗忘曲线（FSRS-5/6）

FSRS 使用**幂函数**（而非 SM-2 的指数函数）来建模遗忘：

```
R(t, S) = (1 + t · F / S) ^ (-C)
```

其中：
- `t` = 距上次复习的天数
- `S` = 当前稳定性
- `F` 和 `C` = 可训练的形状参数（控制遗忘曲线陡峭程度）

**关键性质**：当 `t = S` 时，`R ≈ 0.9`（即 90% 可提取概率）。

### 3.2 稳定性更新公式

```
新 S = 旧 S × SInc(D, R, G)
```

- `SInc` = 稳定性增量因子（Stability Increase），始终 ≥ 1
- 依赖于：难度 D、复习时可提取概率 R、评分等级 G
- 成功复习（Again 以外）：SInc > 1，稳定性增长
- 忘记（Again）：稳定性重置到初始值

### 3.3 难度更新公式

```
新D = 旧D + ΔD(旧D, G)
```

- 评分 Easy → D 减小
- 评分 Again → D 增大
- 另有**均值回归**机制防止 D 极端化

---

## 4. 算法参数

FSRS 有 **17+ 个可训练参数**（w₁ 到 w₁₇），通过分析你的复习数据自动优化：

| 参数类别 | 作用 | 示例默认值 |
|----------|------|-----------|
| `w[0-3]` | 初始稳定性（对应 Again/Hard/Good/Easy） | 1, 1, 5, -0.5 |
| `w[4]` | 难度增量系数 | -0.5 |
| `w[5]` | 难度对 SInc 的影响 | 0.2 |
| `w[6]` | 稳定性增长基础因子 | 1.4 |
| `w[7]` | 均值回归强度 | -0.12 |
| `w[8-11]` | SInc 对不同评分的响应 | 0.8, 2, -0.2, 0.2 |
| `w[12]` | 初始难度 | 1 |
| `w[13-14]` | 遗忘曲线形状参数 F, C | 通过优化确定 |
| `w[15-16]` | SInc 对成绩 G 的依赖 | 通过优化确定 |

**用户可调参数**：
- `desired_retention`（期望保持率）：默认 0.9，推荐 0.8-0.95
- `maximum_interval`（最大间隔）：默认 36500 天

---

## 5. FSRS vs SM-2：全面对比

| 维度 | SM-2 | FSRS |
|------|------|------|
| **年代** | 1987（Piotr Wozniak） | 2023（Jarrett Ye） |
| **记忆模型** | 仅 Ease Factor 单变量 | DSR 三变量（难度/稳定性/可提取性） |
| **遗忘曲线** | 指数函数 | 幂函数（更准确） |
| **个性化** | 无（所有人用同一套规则） | 梯度下降优化专属参数 |
| **处理遗忘** | 粗暴重置为 1 天 | 根据实际模式计算最优重置间隔 |
| **复习效率** | 基准 | **减少 20-30% 复习量**（同保持率下） |
| **log-loss** | 较高 | FSRS-6 均值 0.344（显著更低） |
| **可调性** | 手动调 Ease Factor | 自动优化 + desired_retention |
| **负载均衡** | 不支持 | 内置 load balancer，每日复习量更均匀 |

### 基准测试数据
- 基于 9,999 个 Anki 用户、**约 3.5 亿条**复习记录
- FSRS-6 log-loss：**0.344**
- 同保持率下比 SM-2 少 **20-30%** 的复习量

---

## 6. 实际使用

### 6.1 应用支持
| 平台 | 支持方式 |
|------|----------|
| **Anki** | v23.10+ 内置，`设置 → 复习 → 启用 FSRS` |
| **RemNote** | 内置支持 |
| **LearnMate（本项目）** | Python `fsrs` 包封装，见 `python/sm2.py` |

### 6.2 开源实现

| 实现 | 语言 | 用途 |
|------|------|------|
| [fsrs-rs](https://github.com/open-spaced-repetition/fsrs-rs) | Rust | 高性能核心库 |
| [fsrs.js](https://github.com/open-spaced-repetition/fsrs.js) | TypeScript | 浏览器/Node.js |
| [fsrs](https://pypi.org/project/fsrs/) | Python | Python 生态（本项目使用） |
| [fsrs4anki](https://github.com/open-spaced-repetition/fsrs4anki) | TypeScript | Anki 插件/适配器 |

### 6.3 评级映射（LearnMate 项目）

```
用户评分 0-5  →  FSRS Rating
─────────────────────────────────
  0 (完全忘记) →  Again  —— 重置稳定性
  1 (严重遗忘) →  Again  —— 重置稳定性
  2 (有些记得) →  Hard   —— 缩短间隔
  3 (基本记得) →  Good   —— 正常间隔
  4 (较熟练)   →  Easy   —— 延长间隔
  5 (完美)     →  Easy   —— 大幅延长
```

### 6.4 LearnMate 项目中的 FSRS 实现

```python
# python/sm2.py（简化版核心逻辑）
from fsrs import Scheduler, Card, Rating

scheduler = Scheduler(desired_retention=0.9)

# 创建新卡片
card = Card()

# 复习卡片（返回新状态 + 复习日志）
new_card, log = scheduler.review_card(card, Rating.Good)

# 状态保存到 SQLite
# 字段：card_json, due, stability, difficulty, review_count, last_review
```

---

## 7. 参数优化

FSRS 的真正威力在于**个性化优化**：

### 优化流程
1. 收集你的复习历史（评分 + 时间戳）
2. 以 **log-loss** 为目标函数
3. 使用梯度下降（Adam 优化器）调整 17 个 w 参数
4. 收敛后得到专属于你的参数集

### 在 Anki 中优化
- `工具 → FSRS 助手 → 优化`
- 建议在积累了 1000+ 次复习后进行
- 可每月重新优化一次以持续调整

### 期望保持率的选择
| 场景 | 推荐值 |
|------|--------|
| 学校考试冲刺 | 0.90 - 0.95 |
| 日常长期学习 | 0.85 - 0.90 |
| 轻松休闲学习 | 0.80 - 0.85 |
| 大量卡片（>5000） | 0.80 - 0.85 |

---

## 8. 核心概念速查表

| 概念 | 符号 | 含义 | 范围 |
|------|------|------|------|
| 难度 | D | 卡片固有难度 | [1, 10] |
| 稳定性 | S | 记忆存储强度（天） | [0, +∞) |
| 可提取概率 | R | 当前正确回忆概率 | [0, 1] |
| 稳定性增量 | SInc | 稳定性倍增因子 | [1, +∞) |
| 期望保持率 | DR | 目标 R 阈值 | 推荐 0.8-0.95 |
| 遗忘曲线 | R(t,S) | 概率随时间衰减 | 幂函数 |
| 评分等级 | G | Again/Hard/Good/Easy | 4 级 |

---

## 9. 常见问题

**Q: FSRS 是否适合所有学习内容？**  
A: 是。FSRS 不关心内容类型——无论是语言、医学、编程还是数学，它只关心你的记忆模式。

**Q: 需要多少数据才能优化？**  
A: 最少 1000 次复习记录，越多越准。建议每月重新优化。

**Q: 从 SM-2 切换到 FSRS 会怎样？**  
A: 有过渡期，已成熟的卡片可能间隔大幅改变。但长期来看效率更高。如果负担太重，可调低 desired_retention。

**Q: FSRS 会不断更新吗？**  
A: 会。从 FSRS-4 发展到 FSRS-6，算法持续改进，社区活跃。

---

## 10. 参考资源

| 资源 | URL |
|------|-----|
| 官方 FSRS 仓库 | https://github.com/open-spaced-repetition/free-spaced-repetition-scheduler |
| fsrs4anki Wiki | https://github.com/open-spaced-repetition/fsrs4anki/wiki/ABC-of-FSRS |
| 技术详解 | https://expertium.github.io/Algorithm.html |
| 通俗讲解 | https://domenic.me/fsrs |
| Rust 实现 | https://github.com/open-spaced-repetition/fsrs-rs |
| JS 实现 | https://github.com/open-spaced-repetition/fsrs.js |
| RemNote 文档 | https://help.remnote.com/en/articles/9124137 |
| Anki FAQ | https://faqs.ankiweb.net/what-spaced-repetition-algorithm |
| 100 行实现 | https://borretti.me/article/implementing-fsrs-in-100-lines |
| Mindomax 对比 | https://www.mindomax.com/fsrs-vs-sm2-spaced-repetition-algorithm |
| Anki 论坛 | https://forums.ankiweb.net/t/how-to-use-the-next-generation-spaced-repetition-algorithm-fsrs-on-anki/25415 |

---

> **一句话总结**：FSRS 是用机器学习个性化优化你的记忆曲线，让你用更少的复习次数达到更高的记忆保持率。

# MemoryAgent

> AI 时代的 CDP：具备用户记忆与画像能力的个性化数据分析 Agent

MemoryAgent 将 **五层认知记忆系统** 和 **六维用户画像** 与 **LangGraph StateGraph 数据分析工作流** 融合为一体。它让数据分析 Agent 真正"认识"用户——了解其专业水平、分析偏好、历史查询——从而提供越来越精准的个性化分析服务。

## 核心架构

```
用户查询 → memory_injection（注入画像+记忆）
  → planner（用户意图感知规划）
  → sql_generate（偏好适配 SQL 生成）
  → sql_execute
  → python_generate → python_execute
  → report_generate（认知层适配报告）
  → memory_update（分析结果反馈画像）
```

### 五层记忆架构

| 层级 | 生命周期 | 存储 | 职责 |
|------|----------|------|------|
| 感知层 (Sensory) | 毫秒-秒 | 内存环形缓冲 | 捕获原始交互事件流 |
| 工作记忆 (Working) | 当前会话 | 进程缓存 | 维护活动上下文，LRU 淘汰 |
| 短期记忆 (Short-term) | 小时-天 | SQLite + 索引 | 近期观察，时间衰减 |
| 长期记忆 (Long-term) | 永久 | SQLite + ChromaDB | 持久知识与模式 |
| 元记忆 (Meta) | 系统级 | 配置文件 | 记忆策略与遗忘规则 |

### 六维用户画像

| 维度 | 信号来源 | 更新频率 | 示例 |
|------|----------|----------|------|
| 身份层 (Identity) | 显式 | 月级 | 角色、专业领域、技术栈 |
| 行为层 (Behavioral) | 隐式 | 天级 | 分析风格偏好、常用表、SQL 复杂度 |
| 认知层 (Cognitive) | 推断 | 周级 | 解释深度偏好、推理风格、学习模式 |
| 情感层 (Emotional) | 分析 | 会话级 | 满意度趋势、挫败触发点 |
| 社交层 (Social) | 推断 | 周级 | 协作模式、沟通风格 |
| 上下文层 (Contextual) | 实时 | 会话级 | 当前项目、活跃任务、近期话题 |

### LangGraph StateGraph 工作流

```mermaid
graph TD
    START --> MI[memory_injection<br/>注入用户画像+记忆]
    MI --> PL[planner<br/>分析规划<br/>含 Human-in-the-loop]
    PL --> |needs_sql| SG[sql_generate<br/>行为层适配]
    PL --> |skip| RG[report_generate]
    SG --> SE[sql_execute]
    SE --> |needs_python| PG[python_generate]
    SE --> |skip| RG
    PG --> PE[python_execute]
    PE --> RG
    RG --> MU[memory_update<br/>反馈更新画像]
    MU --> END
```

**每个节点都感知用户上下文**：

- `planner`：画像影响意图理解和规划策略
- `sql_generate`：行为层影响 SQL 复杂度和表偏好
- `report_generate`：认知层影响报告详细程度和解释深度
- `memory_update`：分析结果自动反馈更新用户画像

## 功能特性

### 智能数据分析
- 自然语言转 SQL（NL2SQL），支持多表查询
- Python 深度分析，自动生成并执行分析代码
- 多维度图表报告生成

### 用户记忆与画像
- 五层记忆自动流转：感知 → 工作 → 短期 → 长期
- 画像从模糊到精确渐进构建
- 复合相关性评分检索（语义 + 时效 + 画像 + 频率）
- 时间衰减机制，模拟人脑遗忘曲线

### Human-in-the-loop
- 分析计划生成后可暂停等待用户确认
- 支持编辑计划、拒绝重规划、直接批准
- 基于 LangGraph `interrupt()` 的暂停-恢复机制

### MCP 协议支持
- 原生 MCP Server，可作为 Tool Server 对外提供服务
- 与 Claude Desktop、Cursor 等支持 MCP 的工具无缝集成

### 多模型调度
- LLM 模型注册表，支持运行时热切换
- Chat 和 Embedding 模型分类管理
- 兼容 OpenAI 接口规范（Qwen、DeepSeek 等）

### 企业级特性
- RAG 检索增强，语义检索业务元数据
- SSE 流式输出，结构化内容类型标记
- API Key 管理与权限控制
- 完善的配置管理体系

## 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| 工作流引擎 | LangGraph | StateGraph 节点式编排 |
| MCP Server | FastMCP | Model Context Protocol |
| REST API | FastAPI | 异步高性能 |
| 结构化存储 | SQLite (WAL) | 本地嵌入式 |
| 向量存储 | ChromaDB | 语义检索 |
| 数据模型 | Pydantic v2 | 类型安全 |
| LLM 抽象 | LangChain | OpenAI/Qwen/DeepSeek |

## 项目结构

```
MemoryAgent/
├── memoryagent/
│   ├── config/                  # 配置管理
│   │   ├── settings.py          #   Pydantic Settings（6 个配置段）
│   │   └── defaults.py          #   常量与默认值
│   │
│   ├── models/                  # 数据模型
│   │   ├── memory.py            #   五层记忆模型
│   │   ├── profile.py           #   六维画像模型
│   │   ├── analysis.py          #   StateGraph 状态
│   │   ├── events.py            #   交互事件模型
│   │   └── api.py               #   API 请求/响应
│   │
│   ├── storage/                 # 存储层
│   │   ├── sqlite.py            #   SQLite + 完整 Schema DDL
│   │   └── chroma.py            #   ChromaDB 向量存储
│   │
│   ├── memory/                  # 五层记忆系统
│   │   ├── base.py              #   抽象存储接口
│   │   ├── sensory.py           #   感知层（环形缓冲）
│   │   ├── working.py           #   工作记忆（LRU 淘汰）
│   │   ├── short_term.py        #   短期记忆（时间衰减）
│   │   ├── long_term.py         #   长期记忆（向量检索）
│   │   ├── meta.py              #   元记忆（策略配置）
│   │   ├── retrieval.py         #   复合相关性评分
│   │   ├── decay.py             #   时间衰减引擎
│   │   └── manager.py           #   记忆管理器（编排五层）
│   │
│   ├── profile/                 # 六维画像系统
│   │   ├── dimensions.py        #   维度定义与特征提取
│   │   ├── builder.py           #   画像构建器
│   │   ├── pipeline.py          #   五阶段构建流水线
│   │   └── store.py             #   画像持久化
│   │
│   ├── analysis/                # 数据分析工作流
│   │   ├── graph.py             #   StateGraph 定义与编译
│   │   ├── state.py             #   工作流状态 TypedDict
│   │   ├── llm.py               #   多模型调度服务
│   │   ├── rag.py               #   RAG 检索增强
│   │   └── nodes/               #   8 个 StateGraph 节点
│   │       ├── memory_injection.py  # 画像+记忆注入
│   │       ├── planner.py           # 分析规划
│   │       ├── sql_generate.py      # SQL 生成
│   │       ├── sql_execute.py       # SQL 执行
│   │       ├── python_generate.py   # Python 生成
│   │       ├── python_execute.py    # Python 执行
│   │       ├── report_generate.py   # 报告生成
│   │       └── memory_update.py     # 记忆反馈更新
│   │
│   ├── mcp_server/
│   │   └── server.py            # FastMCP Server（6 tools + 2 prompts）
│   │
│   ├── api/                     # REST API
│   │   ├── dependencies.py      #   依赖注入
│   │   ├── sse.py               #   SSE 流式输出
│   │   └── routes/              #   路由模块
│   │       ├── health_routes.py
│   │       ├── memory_routes.py
│   │       ├── profile_routes.py
│   │       └── analysis_routes.py
│   │
│   └── main.py                  # FastAPI 入口
│
├── tests/                       # 测试
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

## 快速开始

### 环境要求

- Python 3.11+
- pip 或 uv 包管理器

### 本地安装

```bash
# 克隆仓库
git clone https://github.com/your-username/MemoryAgent.git
cd MemoryAgent

# 创建虚拟环境
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# 安装依赖
pip install -e ".[dev]"

# 配置环境变量
cp .env.example .env
# 编辑 .env，填入你的 OPENAI_API_KEY
```

### 启动 REST API

```bash
python -m memoryagent.main
# 访问 http://localhost:8000/docs 查看 Swagger 文档
```

### 启动 MCP Server

```bash
python -m memoryagent.mcp_server.server
# MCP Server 运行在 http://localhost:8080
```

### Docker 部署

```bash
# 配置环境变量
cp .env.example .env
# 编辑 .env

# 启动所有服务
docker compose up -d

# 查看日志
docker compose logs -f
```

## API 接口

### 分析工作流

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/analysis/analyze` | 执行完整分析工作流 |
| POST | `/api/analysis/feedback` | 提交人工反馈 |
| GET | `/api/analysis/history/{user_id}` | 获取分析历史 |
| POST | `/api/analysis/nl2sql` | 自然语言转 SQL |

### 记忆管理

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/memory/events` | 记录交互事件 |
| POST | `/api/memory/search` | 搜索用户记忆 |

### 用户画像

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/profile/{user_id}` | 获取用户画像 |
| PUT | `/api/profile/{user_id}` | 更新用户画像 |

### 健康检查

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 服务健康状态 |

## MCP 工具

MemoryAgent 作为 MCP Server 暴露以下工具：

| 工具 | 说明 |
|------|------|
| `get_user_context` | 获取用户画像摘要 + 近期记忆 |
| `search_memories` | 语义搜索用户记忆 |
| `record_event` | 记录交互事件到记忆系统 |
| `analyze_data` | 执行完整分析工作流（个性化） |
| `nl2sql` | 自然语言转 SQL（偏好适配） |
| `get_analysis_history` | 获取历史分析记录 |

### 在 Claude Desktop 中使用

在 `claude_desktop_config.json` 中添加：

```json
{
  "mcpServers": {
    "memoryagent": {
      "command": "python",
      "args": ["-m", "memoryagent.mcp_server.server"],
      "cwd": "/path/to/MemoryAgent",
      "env": {
        "OPENAI_API_KEY": "your-key-here"
      }
    }
  }
}
```

## 画像构建流水线

画像通过五阶段流水线构建：

```
信号采集 → 特征提取 → 模式识别 → 画像合成 → 验证校准
```

### 三类信号

| 信号类型 | 来源 | 置信度 | 示例 |
|----------|------|--------|------|
| 显式信号 | 用户主动告知 | 0.95 | "我是 AI 产品经理" |
| 隐式信号 | 行为观察 | 0.5-0.8 | 用户总是先用 Python 分析 |
| 推断信号 | 上下文推理 | 0.3-0.6 | 用户讨论架构 → 推断技术深度高 |

### 时间衰减模型

```
weight(t) = exp(-λ × days_since_last_observation)
λ = ln(2) / half_life_days

各维度半衰期：
  identity  身份层：365 天
  behavioral 行为层：30 天
  cognitive  认知层：90 天
  emotional  情感层：7 天
  social     社交层：60 天
  contextual 上下文层：1 天
```

### 复合相关性评分

```
score = 0.4 × semantic_similarity
      + 0.2 × recency_score
      + 0.2 × profile_match
      + 0.2 × access_frequency
```

## 配置说明

所有配置通过 `.env` 文件或环境变量管理：

```env
# LLM 配置
LLM_DEFAULT_PROVIDER=openai        # openai | anthropic
LLM_DEFAULT_MODEL=gpt-4o           # 模型名称
LLM_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_API_KEY=sk-your-key-here

# 存储配置
DB_SQLITE_PATH=data/memoryagent.db
DB_CHROMA_PERSIST_DIR=data/chroma

# 记忆系统
MEMORY_DECAY_RATE=0.95             # 时间衰减率
MEMORY_RETRIEVAL_TOP_K=5           # 检索返回数量

# 分析工作流
ANALYSIS_HUMAN_FEEDBACK_ENABLED=true  # 启用人工反馈
ANALYSIS_MAX_SQL_RETRIES=3            # SQL 重试次数

# MCP Server
MCP_TRANSPORT=streamable-http       # stdio | streamable-http
MCP_PORT=8080

# REST API
API_PORT=8000
API_DEBUG=false
LOG_LEVEL=INFO
```

## 测试

```bash
# 运行所有测试
pytest --cov=memoryagent tests/

# 运行特定模块测试
pytest tests/test_memory/ -v
pytest tests/test_profile/ -v
pytest tests/test_analysis/ -v
```

## 设计理念

### 为什么叫 "AI 时代的 CDP"？

传统 CDP（Customer Data Platform）解决的是企业如何理解客户的问题。MemoryAgent 解决的是一个全新命题：**AI 智能体如何理解和服务于人类用户**。

| 维度 | 传统 CDP | MemoryAgent |
|------|---------|-------------|
| 数据归属 | 企业拥有 | 用户拥有，用户授权 |
| 核心目标 | 提高转化率 | 提升智能体个性化服务 |
| 数据来源 | 行为埋点 | 对话 + 协作 + 上下文信号 |
| 输出物 | 营销标签 | 自适应画像 + 动态记忆上下文 |
| 消费者 | 营销系统 | AI 智能体 |
| 更新频率 | 批处理 | 实时流式 |
| 隐私模型 | 合规驱动 | 用户主动控制 |

### 核心差异化

1. **数据流向翻转**：用户授权智能体收集数据，服务于用户自身
2. **语义理解深度**：基于 LLM 的语义理解，而非简单的行为统计
3. **消费方是智能体**：输出 token 高效的上下文注入，而非营销标签
4. **自适应性**：画像维度根据用户特征动态调整关注重点
5. **框架无关**：通过 MCP 协议标准化对接所有主流 Agent 框架

## License

MIT

---

Built with LangGraph, FastMCP, FastAPI, ChromaDB, and Pydantic.

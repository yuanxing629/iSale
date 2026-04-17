# Agent Skills 核心规范

本文档定义了 iSale AI Agent 的 Skills（工具）规范，展示了如何将业务 SOP（Standard Operating Procedure）转化为机器指令。

## 一、Agent Skills 目录结构

```
iSale/
├── main.py                      # 主入口文件，串联主动出击与被动响应流程
├── README.md                    # README 文档
├── MVP 原型.md                   # 原始需求与架构设计说明
├── SKILL.md                     # 本文档
│
├── src/                         # 核心源码目录
│   ├── agent.py                 # LangGraph Agent 状态图构建与编排实现
│   ├── tools.py                 # Agent Skills 工具函数集合与外部 API 交互
│   └── rag_service.py           # 基于 ChromaDB 的 RAG 检索引擎实现
│
├── prompts/                     # 提示词文件 (可独立编辑与解耦)
│   ├── outbound_campaign.txt    # 阶段1&2系统提示词：客户调研 + 主动触达
│   └── webhook_agent.txt        # 阶段3&4系统提示词：产品答疑 + 日程预约
│
├── data/                        # 知识库源文件存放目录
│   └── 企业级 AI 自动化平台产品说明书.md  # 平台产品说明书
│
└── chroma_db/                   # Chroma 向量数据库本地持久化存储目录
```

## 二、Skills 定义详解

### 2.1 工具函数规范

每个 Skill 都是一个标准的 Python 函数，使用 `@tool` 装饰器定义：

```python
from langchain_core.tools import tool

@tool
def skill_name(param: type) -> str:
    """
    详细的功能描述，大模型通过此描述决定何时调用该工具。

    Args:
        param: 参数描述，帮助大模型正确填充参数

    Returns:
        返回值描述
    """
    # 实现代码
    return result
```

### 2.2 核心 Skills 清单

### Skill 1: `search_company_info`

- **功能**: 搜索并获取公司背景信息
- **触发时机**: Agent 在研究阶段识别到需要调研目标客户时
- **输入**: `company_name` (公司名称)
- **输出**: JSON 格式的公司画像（行业、规模、描述、痛点、技术栈、新闻）
- **业务价值**: 替代人工调研，自动生成结构化客户画像

### Skill 2: **`save_profile_to_crm`**

- **功能**: 将公司背景信息保存到飞书多维表格中
- **触发时机**: Agent 在提炼出完整的客户画像后
- **输入**: `company_name` (公司名称), `industry` (行业), `company_size` (规模), `description` (描述), `pain_points` (痛点), `tech_tech` (技术栈), `recent_news` (新闻)
- **输出**: 写入状态（成功/失败）
- **业务价值**: 将结构化的客户画像自动存入到CRM(飞书多维表格)

### Skill 3: `send_feishu_message` 

- **功能**: 通过飞书机器人 Webhook 发送消息
- **触发时机**: Agent 在触达阶段生成破冰消息后
- **输入**: `message` (消息内容), `customer_name` (客户名)
- **输出**: 发送状态（成功/失败）
- **集成方式**: 飞书开放平台 Webhook API
- **业务价值**: 自动推送定制化消息到客户 IM 工具

### Skill 4: RAG 知识库问答

- **触发时机**：当客户询问产品参数、私有化部署、价格等具体细节时

- **实现**: `ProductRAGEngine` 类
- **技术栈**: ChromaDB (向量存储) + 相似度检索
- **流程**:
  1. 文档分块（Chunking）
  2. 向量化存储（Embeddings）
  3. 相似度检索（Similarity Search）
  4. LLM 生成回答（Retrieval-Augmented Generation）
- **业务价值**: 准确回答产品问题，避免大模型幻觉

### Skill 5: `schedule_meeting` (日程预约)
* **触发时机**：当客户表达了想开会、聊聊、见面等意图时。
* **输入参数**：
  * `meeting_time` (String): 大模型根据系统当前真实时间推算出的绝对时间，严格遵循 `YYYY-MM-DD HH:MM:SS`。
  * `customer_intent` (String): 会议主题摘要。
  * `is_online` (Boolean): 大模型基于自然语言语境自主判断会议是线上还是线下。
* **底层动作**：将参数转为飞书 API 可识别的 UNIX 时间戳，调用飞书开放平台 `/calendar/v4/calendars/{calendar_id}/events` 接口真实建会。线上会议自动获取会议链接，线下会议仅落日历。

## 三、从 SOP 到机器指令的转换

### 3.1 业务 SOP（人工流程）

```
[公司销售代表小张的一天]
1. 早上9:00：查看 CRM，发现今天需要跟进 xxx 公司
2. 9:15：打开天眼查、公司官网，了解 xxx 公司业务
3. 9:30：整理信息到 CRM，标注其可能痛点（AI 部署难、并发需求高）
4. 10:00：写一封个性化邮件，提及他们最近的新闻
5. 10:30：发送飞书消息给客户 CTO
6. 下午：客户回复询问产品细节
7. 查产品手册，回复"企业版支持私有化，最大2000并发"
8. 客户说"下周二下午3点聊聊"
9. 查日历，创建会议邀请，更新 CRM 跟进状态
```

### 3.2 机器指令（Agent Skills）

```
[Agent State Machine]
Stage 1 (research):
  → LLM 决定调用 search_company_info
  → 获得 JSON 画像
  → 调用 save_customer_profile 持久化
  → transition to outreach

Stage 2 (outreach):
  → LLM 分析画像，生成破冰消息
  → 决定调用 send_feishu_message
  → transition to q&a

Stage 3 (q&a):
  → 接收用户问题
  → RAG Engine 检索产品文档
  → LLM 生成回答
  → 如识别到会议意图，transition to scheduling

Stage 4 (scheduling):
  → 调用 extract_meeting_intent
  → 解析时间表达式
  → 调用 create_calendar_event
  → transition to complete
```

### 3.3 大模型如何自主决定调用时机

```python
# LangGraph 自动处理决策逻辑
llm_with_tools = llm.bind_tools(AGENT_TOOLS)

# 大模型通过 Function Calling 机制决定：
# 1. 是否需要调用工具？
# 2. 调用哪个工具？
# 3. 参数是什么？

response = llm_with_tools.invoke(messages)
# response.tool_calls 包含模型选择的工具和参数
```

**决策逻辑示例**:

| 用户/系统输入                | LLM 推理                 | 决定调用的 Skill                                   |
| ---------------------------- | ------------------------ | -------------------------------------------------- |
| "xxx 公司"                   | 需要搜索公司信息         | `search_company_info`                              |
| 画像已生成，需要存入 CRM     | 应将画像存入飞书多维表格 | `save_profile_to_crm`                              |
| 画像已存入多维表格，需要触达 | 应发送破冰消息           | `send_feishu_message`                              |
| "你们支持私有化吗？"         | 需要查产品知识库         | RAG Engine (`answer_question`)                     |
| "下周二下午3点线上聊聊"      | 识别到时间意图           | `extract_meeting_intent` → `create_calendar_event` |


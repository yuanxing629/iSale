# iSale AI Agent

这是一个端到端的自动化 AI Agent 工作流原型系统。该系统旨在解决真实 B2B 销售场景中的主动出击（Outbound）需求，能够自主完成从背景调查、主动触达到产品答疑和日历邀约的完整业务闭环。

系统基于 LangGraph 进行状态机编排，并深度集成【飞书生态】（飞书多维表格、飞书机器人、飞书日历）作为数据底座与交互前端。底层采用 ChromaDB 提供本地向量知识库支持，彻底告别硬编码的 If-Else 逻辑，实现完全由大模型驱动的 Tool Calling 智能决策。

## 核心业务链路 (The Full Pipeline)

本系统顺畅流转以下 4 个连续的业务阶段：

* **阶段一：客户 Sourcing 与画像生成**：Agent 主动调用 `search_company_info` 工具进行全网搜索，生产结构化画像，并调用 `save_profile_to_crm` 自动写入飞书 CRM（多维表格）。
* **阶段二：主动触达与定制化消息**：系统基于画像自动撰写定制化的“破冰消息”，并调用 `send_feishu_message` 通过飞书机器人主动推送给目标客户。
* **阶段三：产品知识答疑**：通过底层的 `RAGEngine`，Agent 会在接收到客户问题时调用 `product_knowledge_retrieval` 工具，检索 `data/` 目录下的产品说明书进行无幻觉答疑。
* **阶段四：意图捕获与日历落定**：当客户表达开会意图时，Agent 调用 `schedule_meeting` 工具，自动解析时间意图并对接飞书日历 API 生成真实的会议邀约（自动区分线上/线下会议）。

## 项目目录结构

```text
iSale/
├── main.py                      # 主入口文件，串联主动出击与被动响应流程
├── README.md                    # 本文档
├── MVP 原型.md                   # 原始需求与架构设计说明
├── SKILL.md                     # 定义 Agent Skills 及 SOP 转换逻辑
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

## 环境准备与依赖

1. **Python 环境**：Python 3.10 或以上版本。

2. **安装核心依赖包**：

   Bash

   ```
   pip install langchain langchain-openai langchain-community langgraph chromadb fastapi uvicorn requests tavily-python pypdf
   ```

3. **大模型与外部工具 API 密钥**：

   - 准备大模型 API Key（代码中默认使用通义千问 `DASHSCOPE_API_KEY` 或根据代码调整为 OpenAI API Key）。
   - 准备 `TAVILY_API_KEY` 用于阶段一的全网搜索。

4. **飞书开放平台配置**：

   - 创建一个企业自建应用，获取 `App ID` 和 `App Secret`。
   - 创建一个飞书多维表格作为 CRM，获取 `App Token` 和 `Table ID`。
   - 开通并发布以下权限：`获取与发送单聊、群组消息`、`以应用的身份发消息`、`读取和写入多维表格`、`获取与更新日历`、`获取与更新日程`。

## 操作指南与运行步骤

### 第一步：准备知识库文档

将产品说明书（支持 `.md`, `.txt`, `.pdf`, `.csv`）放入 `data/` 目录下。系统启动时会自动扫描该目录并构建向量数据库。

### 第二步：启动核心服务

在项目根目录下运行统一入口文件：

Bash

```
python main.py
```

### 第三步：体验主动出击（阶段 1 & 2）

1. 程序启动后，终端会提示输入目标客户名称。
2. 输入公司名称（例如：“理想汽车 公司”）并回车。
3. 观察终端日志，Agent 将自动执行全网情报搜索、写入飞书多维表格，并向目标客户（预设的 `open_id`）发送飞书破冰消息。

### 第四步：配置内网穿透与 Webhook

1. `main.py` 在执行完主动出击后，会自动启动 FastAPI 服务器，默认监听本地 `8000` 端口。

2. 新开一个终端窗口，使用内网穿透工具（如 ngrok）暴露端口：

   Bash

   ```
   ngrok http 8000
   ```

3. 将 ngrok 生成的 HTTPS 链接加上 `/feishu/webhook` 路由，填入飞书开放平台应用的 **“事件订阅 -> 请求网址配置”** 中，并订阅 **“接收消息 v2.0”** 事件。

### 第五步：体验互动与流转（阶段 3 & 4）

1. 在飞书客户端中，扮演客户回复机器人的破冰消息。
2. **测试产品答疑**：发送“你们支持私有化部署吗？最大支持多少并发？”等问题，系统将基于知识库进行无幻觉作答。
3. **测试日程预约**：发送“听起来不错，下周二下午 3 点我们开个线上会聊聊吧。”
4. 打开飞书日历，查看生成的真实视频会议邀约，完成全链路验证。
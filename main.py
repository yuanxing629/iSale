import os
import json
from datetime import datetime
from fastapi import FastAPI, Request, BackgroundTasks
import uvicorn
from langchain_core.messages import HumanMessage, SystemMessage
from dotenv import load_dotenv # 新增导入

load_dotenv()

# 导入编译好的图和工具方法
from src.agent import graph
from src.tools import send_feishu_reply


# ==========================================
# 阶段 1 & 2：主动出击模块 (Outbound Campaign)
# ==========================================
def run_outbound_campaign():
    """通过命令行触发调研与触达任务"""
    prompt_path = os.path.join("prompts", "outbound_campaign.txt")
    try:
        with open(prompt_path, "r", encoding="utf-8") as f:
            prompt_content = f.read()
    except FileNotFoundError:
        print(f"❌ 找不到提示词文件：{prompt_path}，请确保路径正确。")
        return

    system_prompt = SystemMessage(content=prompt_content)

    print("-" * 50)
    print("🔥 iSale AI Agent 初始化完毕 🔥")
    print("-" * 50)
    target_company = input("请输入目标公司名: ")
    user_input = HumanMessage(content=f"目标客户：{target_company}")

    initial_state = {"messages": [system_prompt, user_input]}

    print("\n🚀 SDR Agent 开始执行任务 (调查 -> 落库 -> 破冰)...")
    for event in graph.stream(initial_state, stream_mode="values"):
        last_message = event["messages"][-1]
        if last_message.content and last_message.type == "ai":
            print(f"\n🤖 Agent 汇报: {last_message.content}")

    print("\n✅ 主动攻势完成！现在转入常态化监听模式...")
    print("-" * 50)


# ==========================================
# 阶段 3 & 4：被动响应模块 (FastAPI Webhook)
# ==========================================
app = FastAPI()


def process_webhook_task(open_id: str, user_text: str):
    """后台异步任务：接收客户消息并调度 Agent 回复/建会"""
    print(f"\n🏃‍♂️ [后台任务] 收到客户消息: {user_text}")

    # 动态注入真实时钟
    now = datetime.now()
    current_time_str = now.strftime("%Y-%m-%d %H:%M:%S")
    weekday_map = {"0": "日", "1": "一", "2": "二", "3": "三", "4": "四", "5": "五", "6": "六"}
    current_weekday = weekday_map[now.strftime("%w")]
    today_context = f"当前系统真实时间是：{current_time_str}，星期{current_weekday}。"

    prompt_path = os.path.join("prompts", "webhook_agent.txt")
    try:
        with open(prompt_path, "r", encoding="utf-8") as f:
            prompt_template = f.read()
    except FileNotFoundError:
        print(f"❌ 找不到提示词文件：{prompt_path}。")
        return send_feishu_reply(open_id, "系统异常：找不到知识库核心指令。")

    formatted_prompt = prompt_template.format(today_context=today_context)
    system_prompt = SystemMessage(content=formatted_prompt)

    initial_state = {"messages": [system_prompt, HumanMessage(content=user_text)]}

    final_reply = "抱歉，我暂时无法处理您的问题。"
    for event in graph.stream(initial_state, stream_mode="values"):
        last_message = event["messages"][-1]
        if last_message.content and last_message.type == "ai":
            final_reply = last_message.content

    print(f"🤖 [Agent 决策] 生成完毕，准备推送至飞书...")
    send_feishu_reply(open_id, final_reply)


@app.post("/feishu/webhook")
async def feishu_webhook(request: Request, background_tasks: BackgroundTasks):
    payload = await request.json()
    if "challenge" in payload:
        return {"challenge": payload["challenge"]}

    header = payload.get("header", {})
    if header.get("event_type") == "im.message.receive_v1":
        event = payload.get("event", {})
        message = event.get("message", {})
        if message.get("message_type") == "text":
            open_id = event.get("sender", {}).get("sender_id", {}).get("open_id")
            text = json.loads(message.get("content", "{}")).get("text", "").strip()
            if text and open_id:
                background_tasks.add_task(process_webhook_task, open_id, text)

    return {"msg": "ok"}


# ==========================================
# 统一入口执行逻辑
# ==========================================
if __name__ == "__main__":
    # 1. 启动主动出击（命令行交互）
    run_outbound_campaign()

    # 2. 启动被动服务（FastAPI 守护进程）
    print("🌐 启动飞书 Webhook 监听服务 (端口: 8000)...")
    uvicorn.run(app, host="0.0.0.0", port=8000)
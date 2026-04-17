import json
import os

import requests
from datetime import datetime, timedelta
from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from dotenv import load_dotenv

load_dotenv()
from src.rag_service import RagEngine

# ==========================================
# 1. 飞书核心配置与基础 API 工具
# ==========================================
FEISHU_APP_ID = os.getenv("FEISHU_APP_ID")
FEISHU_APP_SECRET = os.getenv("FEISHU_APP_SECRET")
FEISHU_APP_TOKEN = os.getenv("FEISHU_APP_TOKEN")
FEISHU_TABLE_ID = os.getenv("FEISHU_TABLE_ID")
FEISHU_OPEN_ID = os.getenv("FEISHU_OPEN_ID")


def get_feishu_tenant_token() -> str:
    """获取飞书租户鉴权 Token"""
    url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    payload = {"app_id": FEISHU_APP_ID, "app_secret": FEISHU_APP_SECRET}
    response = requests.post(url, json=payload)
    response.raise_for_status()
    return response.json().get("tenant_access_token")


def send_feishu_reply(open_id: str, text_content: str):
    """向客户（当前交互用户）发送飞书文本消息"""
    try:
        token = get_feishu_tenant_token()
        url = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        payload = {
            "receive_id": open_id,
            "msg_type": "text",
            "content": json.dumps({"text": text_content})
        }
        requests.post(url, headers=headers, json=payload).raise_for_status()
        print(f"✅ [飞书触达] 已成功将最终回复发送给客户 (open_id: {open_id})")
    except Exception as e:
        print(f"❌ [飞书触达] 回复失败: {e}")


# ==========================================
# 2. RAG 知识库初始化
# ==========================================
rag_engine = RagEngine(data_dir="data")


# ==========================================
# 3. Agent Tools 定义 (供大模型调用)
# ==========================================
@tool
def search_company_info(company_name: str) -> str:
    """当你需要调查目标公司时调用此工具。它会返回该公司的行业、规模、业务、痛点、技术栈和近期新闻。"""
    print(f"\n🔍 [系统动作] 正在通过 Tavily 搜索 {company_name} 的全网情报...")
    search = TavilySearch(max_results=5)
    query = f"{company_name} 行业 员工人数规模 业务描述 痛点 技术栈 近期新闻"
    return search.invoke({"query": query})


@tool
def save_profile_to_crm(
        company_name: str = "未知", industry: str = "未知", company_size: str = "未知",
        description: str = "未知", pain_points: str = "未知", tech_stack: str = "未知",
        recent_news: str = "未知"
) -> str:
    """完成背景调查后，调用此工具将结构化数据写入飞书 CRM 多维表格。"""
    try:
        print(f"\n⏳ [系统动作] 正在将 {company_name} 的画像数据写入 CRM...")
        token = get_feishu_tenant_token()
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{FEISHU_APP_TOKEN}/tables/{FEISHU_TABLE_ID}/records"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = {
            "fields": {
                "公司名称": company_name, "行业": industry, "规模": company_size,
                "描述": description, "潜在痛点": pain_points, "技术栈": tech_stack,
                "近期动态": recent_news
            }
        }
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()

        if response.json().get("code") == 0:
            print("✅ [系统动作] CRM 写入成功！")
            return f"成功将 {company_name} 的画像写入飞书 CRM。"
        else:
            return f"写入失败: {response.json().get('msg')}"
    except Exception as e:
        return f"写入 CRM 异常: {str(e)}"


@tool
def send_feishu_message(message_content: str) -> str:
    """根据客户画像撰写好破冰消息后，调用此工具将消息发送给目标客户。"""
    try:
        print(f"\n📨 [系统动作] 正在向客户发送主动触达消息...")
        token = get_feishu_tenant_token()
        url = "https://open.feishu.cn/open-apis/im/v1/messages?receive_id_type=open_id"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = {
            "receive_id": FEISHU_OPEN_ID,
            "msg_type": "text",
            "content": json.dumps({"text": message_content})
        }
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()

        if response.json().get("code") == 0:
            print("✅ [系统动作] 破冰消息发送成功！目标客户已收到。")
            return "消息已成功发送给客户。"
        else:
            return f"发送消息失败: {response.json().get('msg')}"
    except Exception as e:
        return f"发信异常: {str(e)}"


@tool
def product_knowledge_retrieval(question: str) -> str:
    """当客户询问关于我们产品的具体细节时，调用此工具获取知识片段。"""
    return rag_engine.retrieve(question)


def get_or_create_app_calendar(token: str) -> str:
    """为飞书机器人自动获取或创建一个专属日历"""
    url = "https://open.feishu.cn/open-apis/calendar/v4/calendars"
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(url, headers=headers).json()

    if resp.get("code") == 0 and resp["data"].get("calendar_list"):
        print(resp["data"]["calendar_list"][0]["calendar_id"])
        return resp["data"]["calendar_list"][0]["calendar_id"]

    payload = {"summary": "AI SDR Agent 自动邀约日历", "permissions": "public"}
    create_resp = requests.post(url, headers=headers, json=payload).json()
    if create_resp.get("code") == 0:
        print(create_resp["data"]["calendar"]["calendar_id"])
        return create_resp["data"]["calendar"]["calendar_id"]
    else:
        raise Exception(f"创建应用日历失败: {create_resp}")


@tool
def schedule_meeting(meeting_time: str, customer_intent: str, is_online: bool = True) -> str:
    """
    当客户表达想要开会、聊聊或预约时间的意图时，必须调用此工具。
    参数 meeting_time: 绝对时间，格式为 'YYYY-MM-DD HH:MM:SS'。
    参数 customer_intent: 会议主题。
    参数 is_online: 包含线上关键词设为 True，线下关键词设为 False。
    """
    try:
        meeting_type_str = "线上" if is_online else "线下"
        print(f"\n📅 [系统动作] 捕获到【{meeting_type_str}】会议意图！正向飞书发起建会请求...")
        print(f"   => 提取时间: {meeting_time}")

        token = get_feishu_tenant_token()
        calendar_id = get_or_create_app_calendar(token)

        start_dt = datetime.strptime(meeting_time, "%Y-%m-%d %H:%M:%S")
        end_dt = start_dt + timedelta(hours=1)

        event_url = f"https://open.feishu.cn/open-apis/calendar/v4/calendars/{calendar_id}/events"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        payload = {
            "summary": f"产品需求沟通：{customer_intent}",
            "start_time": {"timestamp": str(int(start_dt.timestamp())), "timezone": "Asia/Shanghai"},
            "end_time": {"timestamp": str(int(end_dt.timestamp())), "timezone": "Asia/Shanghai"},
            "attendees": [{"type": "user", "is_optional": False, "user_id": FEISHU_OPEN_ID}]
        }

        if is_online:
            payload["vchat"] = {"vc_type": "vc"}

        response = requests.post(event_url, headers=headers, json=payload)

        if response.status_code != 200:
            print(f"\n❌ [Debug] 飞书 API 详细报错: {response.text}")
        response.raise_for_status()

        result = response.json()
        if result.get("code") == 0:
            if is_online:
                vc_url = result["data"]["event"].get("vchat", {}).get("meeting_url", "未生成链接")
                print(f"✅ [系统动作] 线上会议生成成功！入会链接: {vc_url}")
                return f"线上会议预约成功！时间锁定在 {meeting_time}。会议链接：{vc_url}。请发给客户。"
            else:
                print(f"✅ [系统动作] 线下会议日历落定成功！(无视频链接)")
                return f"线下会议预约成功！已写入日历。无需发送链接。"
        else:
            return f"日历创建失败: {result.get('msg')}"
    except Exception as e:
        print(f"❌ [系统动作] 预约日历异常: {str(e)}")
        return f"系统异常导致日历创建失败: {str(e)}"

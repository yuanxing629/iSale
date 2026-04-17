from typing import Annotated, TypedDict
from langchain_community.chat_models import ChatTongyi
from langchain_core.messages import BaseMessage
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from dotenv import load_dotenv

load_dotenv()

from src.tools import (
    search_company_info,
    save_profile_to_crm,
    send_feishu_message,
    product_knowledge_retrieval,
    schedule_meeting
)

# 1. 工具
tools = [
    search_company_info,
    save_profile_to_crm,
    send_feishu_message,
    product_knowledge_retrieval,
    schedule_meeting
]

# 2. 绑定大模型 with tools
llm = ChatTongyi(model="qwen3-max", temperature=0).bind_tools(tools)

# 3. 定义状态
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

def agent_node(state: AgentState):
    return {"messages": [llm.invoke(state["messages"])]}

# 4. 构建图
builder = StateGraph(AgentState)
builder.add_node("agent", agent_node)
builder.add_node("tools", ToolNode(tools))
builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition)
builder.add_edge("tools", "agent")

# 导出编译后的图对象，供 main.py 使用
graph = builder.compile()
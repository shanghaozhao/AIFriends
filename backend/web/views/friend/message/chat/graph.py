import os
from pprint import pprint
from typing import TypedDict, Annotated, Sequence

from django.utils.timezone import localtime, now
from langchain_core.messages import BaseMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.constants import START, END
from langgraph.graph import add_messages, StateGraph
from langgraph.prebuilt import ToolNode

# 这里定义的是一个图，在这个图里面有边和节点，从start开始执行这个流程，然后最后到END
# 语法就是加边加节点，你只需要规划这个图是怎样的就行
class ChatGraph:
    @staticmethod
    def create_app():
        @tool
        def get_time() -> str:
            """用来查询当前的精确时间，返回格式：[年-月-日 时:分:秒]"""
            return localtime(now()).strftime('%Y-%m-%d %H:%M:%S')
        tools = [get_time] # 定义成工具列表

        llm = ChatOpenAI(
            model="qwen3.8-max",
            openai_api_key=os.getenv("API_KEY"),
            openai_api_base=os.getenv("API_BASE"),
            streaming=True,
            model_kwargs={
                "stream_options": {
                    "include_usage": True,  # 输出token消耗数量
                }
            }
        ).bind_tools(tools)

        # 定义状态，添加节点，添加边，并且是自动将前面的节点的状态传递给后面的节点
        class AgentState(TypedDict):
            messages: Annotated[Sequence[BaseMessage], add_messages]

        # 定义大模型执行的逻辑（函数体）
        def model_call(state: AgentState) -> AgentState:
            res = llm.invoke(state["messages"])
            return {"messages": res}

        # 定义一个路由判断
        def should_continue(state: AgentState) -> str:
            last_message = state['messages'][-1]
            if last_message.tool_calls:
                return "tools"
            return "end"

        tool_node = ToolNode(tools=tools)

        graph = StateGraph(AgentState)
        graph.add_node("agent", model_call)
        graph.add_node("tools", tool_node)

        graph.add_edge(START,"agent")
        graph.add_conditional_edges(
            'agent',
            should_continue,
            {
                'tools': 'tools',
                'end': END,
            }
        )
        graph.add_edge('tools', 'agent')

        return graph.compile()

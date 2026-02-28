# client_with_llm.py

# 环境依赖：pip install mcp httpx openai
# 使用方式：在终端中运行客户端（服务端会自动作为子进程启动）：python client_with_llm.py
import asyncio
import json
from openai import OpenAI

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# 火山大模型配置（用户提供）
LLM_API_KEY = "cd3661bf-4b9f-4694-9c14-48a028583468"
LLM_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
LLM_MODEL = "deepseek-v3-2-251201"

# 初始化OpenAI客户端（兼容火山引擎）
llm_client = OpenAI(
    api_key=LLM_API_KEY,
    base_url=LLM_BASE_URL,
)

async def main():
    """
    主函数：
    1. 启动MCP客户端，通过stdio连接服务端（weather_server.py）
    2. 获取服务端提供的工具列表，转换为OpenAI工具格式
    3. 与用户交互，调用大模型并自动触发工具调用
    """
    # 配置子进程参数：运行weather_server.py（需在同一目录）
    server_params = StdioServerParameters(
        command="python",          # 或 "python3"
        args=["weather_server.py"],
    )
    
    # 建立与MCP服务器的连接
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # 初始化会话（握手）
            await session.initialize()
            
            # 列出服务端所有可用工具
            tools_result = await session.list_tools()
            mcp_tools = tools_result.tools
            print("✅ 已连接到MCP服务器，可用工具:", [tool.name for tool in mcp_tools])
            
            # 将MCP工具转换为OpenAI函数调用格式
            openai_tools = []
            for tool in mcp_tools:
                openai_tools.append({
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.inputSchema,  # 直接使用MCP的JSON Schema
                    }
                })
            
            # 交互循环
            print("🌤️ MCP 多工具客户端已启动，请输入你的问题（输入exit退出）")
            while True:
                user_input = input("\n请说出你的问题: ").strip()
                if user_input.lower() in ["exit", "quit"]:
                    break
                if not user_input:
                    continue
                
                # 构造用户消息
                messages = [
                    {"role": "user", "content": user_input}
                ]
                
                # 第一次请求大模型，传入工具定义，让模型决定是否调用工具
                response = llm_client.chat.completions.create(
                    model=LLM_MODEL,
                    messages=messages,
                    tools=openai_tools,
                    tool_choice="auto",  # 模型自动选择工具
                )
                
                assistant_message = response.choices[0].message
                
                # 检查模型是否要求调用工具
                if assistant_message.tool_calls:
                    # 假设只处理第一个工具调用（实际可能有多个）
                    tool_call = assistant_message.tool_calls[0]
                    tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments)
                    
                    print(f"🔧 模型请求调用工具: {tool_name}, 参数: {tool_args}")
                    
                    if tool_name == "get_weather":
                        # 通过MCP会话调用实际工具
                        result = await session.call_tool(tool_name, tool_args)
                        # 提取工具返回的文本内容
                        if result.content:
                            tool_response = result.content[0].text
                            print(f"📡 工具返回:\n{tool_response}")
                            
                            # 将工具调用结果追加到消息列表
                            messages.append(assistant_message)  # 助手消息（含工具调用请求）
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": tool_response
                            })
                            
                            # 第二次请求大模型，让它根据工具结果生成最终回答
                            final_response = llm_client.chat.completions.create(
                                model=LLM_MODEL,
                                messages=messages,
                            )
                            final_answer = final_response.choices[0].message.content
                            print(f"🤖 最终回答: {final_answer}")
                        else:
                            print("⚠️ 工具返回内容为空")
                    else:
                        print(f"⚠️ 未知工具: {tool_name}")
                else:
                    # 模型直接回答（未调用工具）
                    print(f"🤖 模型回答: {assistant_message.content}")

if __name__ == "__main__":
    asyncio.run(main())
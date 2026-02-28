# weather_server.py
import asyncio
import json
import httpx
from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
import mcp.server.stdio
import mcp.types as types

# 高德天气API密钥（用户提供）
AMAP_KEY = "5eee8bd6c5b2f5e75468e7d71a305420"

# 创建MCP服务器实例，指定服务器名称
server = Server("weather-server")

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """
    列出所有可用的工具（MCP协议要求）。
    这里只提供一个工具：get_weather。
    """
    return [
        types.Tool(
            name="get_weather",
            description="获取指定城市的实时天气信息",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "城市名称，如'北京'、'上海'",
                    }
                },
                "required": ["city"],
            },
        )
    ]

@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict
) -> list[types.TextContent]:
    """
    处理工具调用请求。
    - name: 工具名称（此处应为"get_weather"）
    - arguments: 工具参数（包含city字段）
    """
    if name != "get_weather":
        raise ValueError(f"未知工具: {name}")
    
    city = arguments.get("city")
    if not city:
        raise ValueError("缺少城市参数")
    
    # 调用高德天气API
    url = "https://restapi.amap.com/v3/weather/weatherInfo"
    params = {
        "city": city,
        "key": AMAP_KEY,
        "extensions": "base"  # 获取实况天气
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.get(url, params=params)
        data = response.json()
    
    # 解析返回数据
    if data["status"] != "1":
        error_msg = data.get("info", "未知错误")
        return [types.TextContent(type="text", text=f"天气查询失败: {error_msg}")]
    
    lives = data.get("lives", [])
    if not lives:
        return [types.TextContent(type="text", text="未找到天气信息")]
    
    live = lives[0]
    # 构造友好的天气描述
    weather_info = (
        f"城市: {live['city']}\n"
        f"天气: {live['weather']}\n"
        f"温度: {live['temperature']}℃\n"
        f"风向: {live['winddirection']} 风\n"
        f"风力: {live['windpower']}级\n"
        f"湿度: {live['humidity']}%\n"
        f"发布时间: {live['reporttime']}"
    )
    
    return [types.TextContent(type="text", text=weather_info)]

async def main():
    """
    主函数：通过标准输入输出（stdio）启动MCP服务器。
    这样客户端可以通过子进程与服务器通信。
    """
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="weather-server",
                server_version="0.1.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())
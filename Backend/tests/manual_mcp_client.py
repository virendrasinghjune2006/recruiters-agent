import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    async with streamable_http_client(
        "http://127.0.0.1:8000/mcp"
    ) as (read_stream, write_stream):

        async with ClientSession(
            read_stream,
            write_stream,
        ) as session:

            await session.initialize()

            tools = await session.list_tools()

            print("\nAvailable MCP tools:\n")

            for tool in tools.tools:
                print(f"- {tool.name}")

            print("\nCalling list_jobs...\n")

            result = await session.call_tool(
                "list_jobs",
                {
                    "page": 1,
                    "page_size": 5,
                },
            )

            print(result)


if __name__ == "__main__":
    asyncio.run(main())
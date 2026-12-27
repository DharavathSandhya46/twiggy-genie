import asyncio
import os
import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=30.0
    ) as client:
        async with streamable_http_client(
            "http://127.0.0.1:8000/mcp",
            http_client=client
        ) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

                for tool, args in [
                    ("track_order", {"order_id": 22}),
                    ("get_order_history", {})
                ]:
                    print(f"\nTesting {tool}...")
                    result = await session.call_tool(tool, arguments=args)

                    for item in result.content:
                        if hasattr(item, "text"):
                            print(item.text)

    print("\nORDER TRACKING TESTS COMPLETED")

if __name__ == "__main__":
    asyncio.run(main())

import asyncio
import os
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("ERROR: TWIGGY_TOKEN is not set.")
        return

    url = "http://127.0.0.1:8000/mcp/mcp"

    try:
        async with httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            timeout=30.0
        ) as client:

            async with streamable_http_client(
                url,
                http_client=client
            ) as (read_stream, write_stream):

                async with ClientSession(
                    read_stream,
                    write_stream
                ) as session:

                    await session.initialize()

                    print("MCP CONNECTION: SUCCESS")

                    result = await session.list_tools()

                    print("\nAVAILABLE MCP TOOLS:")

                    for tool in result.tools:
                        print("-", tool.name)

                    print("\nTOTAL TOOLS:", len(result.tools))

                    if len(result.tools) == 10:
                        print("\nMCP TOOL DISCOVERY: PASSED")
                    else:
                        print("\nMCP TOOL DISCOVERY: CHECK REQUIRED")

    except Exception as error:
        print("\nMCP TEST FAILED:")
        print(repr(error))


if __name__ == "__main__":
    asyncio.run(main())
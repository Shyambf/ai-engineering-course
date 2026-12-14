import asyncio
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from langchain_gigachat import GigaChat
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


@asynccontextmanager
async def connect(role, store):
    params = StdioServerParameters(command=sys.executable,
        args=[str(Path(__file__).with_name("mcp_server_basic.py"))],
        env={"SHIFT_ROLE": role, "SHIFT_STORE": str(store), "PYTHONUTF8": "1"})
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        await session.initialize()
        yield session


async def main():
    load_dotenv(os.getenv("COURSE_ENV") or Path(__file__).resolve().parents[1] / ".env")
    async with connect(os.getenv("SHIFT_ROLE", "viewer"), Path(__file__).parent / "data") as client:
        tools = (await client.list_tools()).tools
        print([t.name for t in tools])
        llm = GigaChat(model="GigaChat-2", credentials=os.environ["GIGACHAT_CREDENTIALS"],
                       ca_bundle_file=os.getenv("GIGACHAT_CA_BUNDLE_FILE"))
        model = llm.bind_tools([{"name": t.name, "description": t.description,
                                 "parameters": t.input_schema} for t in tools])
        while text := input("Запрос: ").strip():
            msg = model.invoke(text)
            if not msg.tool_calls:
                print(msg.content)
            for call in msg.tool_calls:
                if call["name"] == "create_incident":
                    print(call["args"])
                    if input("Зарегистрировать? [да/нет] ").lower() != "да":
                        continue
                print((await client.call_tool(call["name"], call["args"])).content)


if __name__ == "__main__":
    asyncio.run(main())

from pathlib import Path

import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import TextContent

from gerardnico.transcribe.api import TRANSCRIPT_PREFIX
from tests.helpers.test_utils import get_tests_dir_transcribe_home, get_tests_project_dir


@pytest.mark.asyncio
async def test_mcp_stdio_command():
    """
    Test MCP server with full protocol
    The request does not go outside, it just returns a script already stored in the home directory
    """

    # We return the transcript file if already present
    # That's what we use to avoid making an external call for now

    # Test in process test
    user_id = "anonymous"
    resource_id = "resource-id"
    uri = f"https://www.example.com/{resource_id}"
    lang = "en"

    # Test
    transcribe_home = get_tests_dir_transcribe_home()
    expected_path = Path(
        transcribe_home,
        "example-com",
        "%s-%s" % (user_id, resource_id),
        TRANSCRIPT_PREFIX + ".subtitle.en.txt")
    assert expected_path.exists()

    cli_path = get_tests_project_dir() / "src" / "gerardnico" / "transcribe/cli.py"
    assert cli_path.exists()

    # Test cli call - run as a subprocess
    server_params = StdioServerParameters(
        command="uv",
        args=["run", str(cli_path), "--home", str(transcribe_home), "mcp"],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # List tools
            list_tools_result = await session.list_tools()
            assert len(list_tools_result.tools) == 2

            # Call a tool
            result = await session.call_tool("get_transcript", {"uri": uri, "lang": lang})
            assert result is not None
            expected_text = "TikTok transcript\n"
            assert result.content == [TextContent(type="text", text=expected_text)]

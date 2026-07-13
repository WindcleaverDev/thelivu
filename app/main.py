import sys
from pathlib import Path

# Ensure project root is on sys.path so `agent` package resolves
# regardless of which directory Chainlit launches from.
sys.path.insert(0, str(Path(__file__).parent.parent))

import chainlit as cl

from agent.logger import run as agent_run
from agent.synthesiser import stream_token_cb


@cl.on_chat_start
async def on_chat_start() -> None:
    """Send a welcome message when a new chat session opens."""
    await cl.Message(
        content="""# தெளிவு · Thelivu

*தெளிவு (thelivu)* — Tamil for **clarity**

20 years of Indian parliamentary Q&A at your fingertips. Ask anything about what Parliament has discussed on climate, energy, agriculture, health, or any policy area.

**Try asking:**
- *"Has the government's position on coal changed since 2004?"*
- *"What has Parliament discussed about air pollution?"*
- *"How did UPA and BJP approach renewable energy differently?"*
- *"What did the government say about AIIMS expansion?"*

*Covers Lok Sabha 13–16 · 1999–2019 · 298,000 Q&A pairs · All ministries*
"""
    ).send()


@cl.on_message
async def on_message(message: cl.Message) -> None:
    """Handle an incoming user message: run the agent graph and stream the response."""
    # Create the answer message immediately so tokens stream into it as they arrive.
    msg = cl.Message(content="")
    await msg.send()

    async def _on_token(token: str) -> None:
        await msg.stream_token(token)

    token_ctx = stream_token_cb.set(_on_token)
    try:
        async with cl.Step(name="Searching 20 years of parliamentary records..."):
            result = await agent_run(message.content)
    finally:
        stream_token_cb.reset(token_ctx)

    if result.get("llm_used") == "none":
        await msg.stream_token(result.get("final_answer") or result.get("answer", ""))

    # Append LLM attribution footer and attach citations side panel.
    llm_info = f"*Answered by {result['llm_used']}*"
    if result.get("fallback_reason"):
        llm_info += f" *(fallback: {result['fallback_reason'][:60]})*"

    await msg.stream_token(f"\n\n---\n{llm_info}")
    if result.get("citations_block"):
        msg.elements = [cl.Text(name="Sources", content=result["citations_block"], display="side")]
    await msg.update()

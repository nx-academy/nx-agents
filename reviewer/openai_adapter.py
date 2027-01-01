"""An experiment: try an OpenAI model with the same agent, without changing the loop.

The loop speaks the Chat Completions API, as Scaleway does. With tools, recent OpenAI models need the Responses API. This adapter looks like the
usual client, and translates between the two. To remove the experiment, revert its commit.
"""

from types import SimpleNamespace

import httpx2
from openai import APIError, OpenAI

MODELS = {"gpt-6.2-sol"}  # An exact list: "gpt-oss-120b" also starts with "gpt-", but runs on Scaleway.
EFFORT = "medium"


class ResponsesAdapter:
    """Use it like an OpenAI client: adapter.chat.completions.create(...)."""

    def __init__(self, client: OpenAI) -> None:
        self.client = client
        self.chat = SimpleNamespace(completions=self)
        # What the model produced at each turn, by the id of its first tool call. It contains the thinking, encrypted: the loop cannot carry
        # it, so the adapter sends it back. The ids are unique, so several reviews can share one adapter.
        self.turns: dict[str, list] = {}

    def create(self, model: str, messages: list[dict], tools: list[dict], max_tokens: int, temperature: float | None = None):
        """"temperature" is ignored: these models can refuse it."""
        response = self.client.responses.create(
            model=model, input=self.to_input(messages), tools=[to_tool(tool) for tool in tools], max_output_tokens=max_tokens,
            reasoning={"effort": EFFORT, "summary": "auto"}, include=["reasoning.encrypted_content"],
            store=False,  # Otherwise, OpenAI keeps the answers.
        )
        cut = response.status == "incomplete" and response.incomplete_details.reason == "max_output_tokens"
        if response.status != "completed" and not cut:  # The loop would take an empty answer for the end of the review.
            detail = response.error or response.incomplete_details
            raise APIError(f"response {response.status}: {detail}", httpx2.Request("POST", "https://api.openai.com/v1/responses"), body=None)

        calls = [item for item in response.output if item.type == "function_call"]
        if calls:
            self.turns[calls[0].call_id] = list(response.output)
        summaries = [part.text for item in response.output if item.type == "reasoning" for part in item.summary]
        message = SimpleNamespace(
            content=response.output_text or None, reasoning_content="\n\n".join(summaries) or None,
            tool_calls=[
                SimpleNamespace(id=call.call_id, function=SimpleNamespace(name=call.name, arguments=call.arguments)) for call in calls
            ],
        )
        finish_reason = "length" if cut else "tool_calls" if calls else "stop"
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message, finish_reason=finish_reason)],
            usage=SimpleNamespace(prompt_tokens=response.usage.input_tokens, completion_tokens=response.usage.output_tokens),
        )

    def to_input(self, messages: list[dict]) -> list:
        items = []
        for message in messages:
            if message["role"] == "assistant":  # The original output, not the copy made by the loop.
                items += self.turns[message["tool_calls"][0]["id"]]
            elif message["role"] == "tool":
                items.append({"type": "function_call_output", "call_id": message["tool_call_id"], "output": message["content"]})
            else:
                items.append({"role": message["role"], "content": message["content"]})
        return items


def to_tool(tool: dict) -> dict:
    """The same definition, one level higher. Not strict, as with Scaleway: our own checks refuse the bad arguments."""
    return {"type": "function", "strict": False, **tool["function"]}

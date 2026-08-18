import json
from typing import Any, Dict, List

import db
import tools
from config import MODEL, SYSTEM_MESSAGE, client

MAX_TOOL_ROUNDS = 5


def _serialize_assistant_message(message) -> Dict[str, Any]:
    data = message.model_dump(exclude_none=True)
    out: Dict[str, Any] = {"role": "assistant", "content": data.get("content")}
    if data.get("tool_calls"):
        out["tool_calls"] = data["tool_calls"]
    return out


def handle_tool_calls(message) -> List[Dict[str, Any]]:
    responses = []
    for tool_call in message.tool_calls:
        name = tool_call.function.name
        try:
            arguments = json.loads(tool_call.function.arguments or "{}")
        except json.JSONDecodeError:
            arguments = {}

        func = tools.TOOL_REGISTRY.get(name)
        if func is None:
            content = f"Unknown tool: {name}"
        else:
            try:
                content = func(**arguments)
            except Exception as exc:  # the model should hear about failures
                content = f"Tool {name} failed: {exc}"

        responses.append(
            {"role": "tool", "content": content, "tool_call_id": tool_call.id}
        )
    return responses


def respond(session_id: str, user_text: str) -> str:
    
    db.add_message(session_id, {"role": "user", "content": user_text})

    # Rebuild the *full* conversation from our own store, tool messages included.
    messages = [{"role": "system", "content": SYSTEM_MESSAGE}] + db.load_history(
        session_id
    )

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.chat.completions.create(
            model=MODEL, messages=messages, tools=tools.TOOLS
        )
        choice = response.choices[0]
        assistant_message = _serialize_assistant_message(choice.message)

        messages.append(assistant_message)
        db.add_message(session_id, assistant_message)

        if choice.finish_reason != "tool_calls":
            return choice.message.content or ""

        tool_replies = handle_tool_calls(choice.message)
        messages.extend(tool_replies)
        db.add_messages(session_id, tool_replies)

    return "Sorry, I got stuck looking that up. Could you rephrase your question?"


def visible_history(session_id: str) -> List[Dict[str, str]]:
   
    shown = []
    for msg in db.load_history(session_id):
        if msg.get("role") == "user":
            shown.append({"role": "user", "content": msg.get("content", "")})
        elif msg.get("role") == "assistant" and msg.get("content"):
            shown.append({"role": "assistant", "content": msg["content"]})
    return shown

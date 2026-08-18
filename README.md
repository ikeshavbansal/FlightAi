# FlightAI — Airline AI Assistant (with tools)

A small customer-support chatbot for a fictional airline. It answers questions,
and when it needs real data it calls Python functions ("tools") to look up or
update ticket prices stored in SQLite.

Two things this project does beyond the basic tutorial version:

1. **It keeps its own conversation history** in a database instead of trusting
   the history Gradio sends back.
2. **That history is temporary** — it is deleted when the user clears the chat
   or closes the tab.

---

## Setup

```bash
git clone https://github.com/ikeshavbansal/FlightAi.git
cd airline-ai-assistant

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env             # then edit .env

python seed_prices.py            # puts a few starting prices in the DB
python app.py                    # opens http://127.0.0.1:7860
```

### Option A — OpenAI

Put your key in `.env`:

```
OPENAI_API_KEY=sk-proj-...
OPENAI_MODEL=gpt-4.1-mini
```

### Option B — No OpenAI key? Use Ollama (free, runs on your laptop)

Ollama gives you a local model with an OpenAI-compatible API, so **no code
changes are needed** — the app switches automatically when no key is found.

1. Install Ollama from <https://ollama.com/download> (macOS, Windows, Linux).
2. Download a small model that supports tool calling:

    ```bash
    ollama pull llama3.2        # ~2 GB, 3B parameters
    ```

3. Make sure Ollama is running (`ollama serve`, or just open the app), then
   check it:

    ```bash
    curl http://localhost:11434/v1/models
    ```

4. In `.env`, leave `OPENAI_API_KEY` empty, or force it:

    ```
    LLM_PROVIDER=ollama
    OLLAMA_MODEL=llama3.2
    OLLAMA_BASE_URL=http://localhost:11434/v1
    ```

Heads-up: a 3B model is much weaker at tool calling than a hosted model. It
sometimes forgets to call the tool, or invents a price instead. If that
happens, try a bigger local model (`ollama pull qwen2.5:7b` or
`ollama pull llama3.1:8b`) — the rest of the code stays the same.

---

## Try these

```
How much is a ticket to Tokyo?
What about London and Berlin?          <- two tool calls in one reply
Set the price for Delhi to 650         <- uses the set_ticket_price tool
How much to Delhi now?                 <- reads it back from the DB
```

Watch the terminal: every tool call prints a line.

---

## How the history is handled (the interesting part)

### The problem

Gradio's chat UI keeps a history of what is _visible on screen_: user messages
and assistant text. But a tool-calling turn produces messages that are never
visible:

```python
messages.append(assistant_message)   # assistant message with tool_calls, content is null
messages.extend(tool_replies)        # {"role": "tool", "content": ..., "tool_call_id": ...}
```

Those two kinds of messages disappear the moment the function returns. On the
next turn Gradio hands back only the visible text, so the model loses the fact
that it looked up a price, and _why_ it answered what it answered. It also
means you can never replay or debug the real conversation.

The API is also strict here: an assistant message containing `tool_calls` must
be followed by a `tool` message for every one of those calls. If you rebuild
history from the visible messages only, you either lose context or, if you keep
half of it, get a 400 error.

### The fix

`app.py` never passes Gradio's history to the model. Every message — user,
assistant-with-tool-calls, tool reply, final assistant text — is written to a
`messages` table as raw JSON, in order:

```
messages(id, session_id, payload, created_at)
```

Each turn then works like this (`assistant.py`):

1. Save the new user message.
2. Load the **whole** history for this session from SQLite.
3. Send `[system] + history` to the model.
4. Save whatever comes back, including tool calls and tool replies.
5. Loop while the model keeps asking for tools; return the final text.

Gradio's `Chatbot` component is used purely for display. `visible_history()`
exists to filter the stored history down to what a human should see.

### Which session is which

Every Gradio event handler can take a `gr.Request`, and `request.session_hash`
is a unique id for that browser tab. That is the `session_id`. Two tabs get two
independent conversations; a refresh starts a fresh one.

### Deleting the data

Three layers, so nothing is left lying around:

| When                                            | What happens                                                           |
| ----------------------------------------------- | ---------------------------------------------------------------------- |
| User clicks **Clear chat**                      | `db.delete_session(session_id)` — rows gone immediately                |
| User closes or refreshes the tab                | `demo.unload(...)` fires and deletes that session                      |
| Tab dies silently (laptop closed, network drop) | A background sweeper deletes any session idle for more than 30 minutes |
| Server restarts                                 | `db.delete_all_sessions()` runs on startup                             |

Ticket prices live in a separate table and are never touched by this cleanup.

If you _want_ conversations to persist (support agents reading past chats, for
example), remove the `unload` handler and the startup wipe, and add a real user
id instead of the session hash.

---

## Project layout

```
app.py           Gradio UI, session handling, cleanup hooks
assistant.py     the chat loop: history from DB, tool dispatch
tools.py         the tool functions + their JSON schemas
db.py            SQLite: prices table + temporary messages table
config.py        chooses OpenAI or Ollama, holds the system prompt
seed_prices.py   one-off script to insert starting prices
```

## Adding a new tool

1. Write a normal Python function in `tools.py`.
2. Describe it as a JSON schema next to it.
3. Add it to `TOOLS` and to `TOOL_REGISTRY`.

The chat loop picks it up automatically — no changes needed in `assistant.py`.

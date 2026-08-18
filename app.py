
import gradio as gr

import db
from assistant import respond
from config import describe

db.init_db()
db.delete_all_sessions()  # nothing survives a server restart
db.start_session_sweeper()

GRADIO_VERSION = getattr(gr, "__version__", "unknown")
if GRADIO_VERSION.split(".")[0].isdigit() and int(GRADIO_VERSION.split(".")[0]) < 5:
    raise SystemExit(
        f"This app needs Gradio 5 or newer (you have {GRADIO_VERSION}).\n"
        "Run:  pip install -U gradio"
    )


def make_chatbot(**kwargs):
    """The `type` argument moved around between Gradio versions:

    - Gradio 5.x : you must pass type="messages" to use role/content dicts
    - Gradio 6.x : messages is the only format, and `type` was removed

    So try it, and drop it if this version does not know it.
    """
    try:
        return gr.Chatbot(type="messages", **kwargs)
    except TypeError:
        return gr.Chatbot(**kwargs)


def session_key(request: gr.Request) -> str:
    """One conversation per browser tab. Changes on refresh - that is fine,
    because the old session is deleted by the unload handler."""
    return request.session_hash


def add_user_message(user_text, chat_history):
    user_text = (user_text or "").strip()
    if not user_text:
        return "", chat_history
    return "", chat_history + [{"role": "user", "content": user_text}]


def bot_reply(chat_history, request: gr.Request):
    if not chat_history or chat_history[-1]["role"] != "user":
        return chat_history
    user_text = chat_history[-1]["content"]
    reply = respond(session_key(request), user_text)
    return chat_history + [{"role": "assistant", "content": reply}]


def clear_chat(request: gr.Request):
    removed = db.delete_session(session_key(request))
    print(f"[clear] session {session_key(request)[:8]}: {removed} rows deleted", flush=True)
    return []


def on_unload(request: gr.Request):
    """Fires when the tab is closed or refreshed."""
    removed = db.delete_session(request.session_hash)
    print(f"[unload] session {request.session_hash[:8]}: {removed} rows deleted", flush=True)


with gr.Blocks(title="FlightAI Assistant") as demo:
    gr.Markdown(
        f"## ✈️ FlightAI customer support\n"
        f"Running on **{describe()}** · Gradio {GRADIO_VERSION}"
    )

    chatbot = make_chatbot(height=460, label="FlightAI")
    textbox = gr.Textbox(
        placeholder="Ask about ticket prices, e.g. 'How much to Tokyo?'",
        show_label=False,
        autofocus=True,
    )
    with gr.Row():
        send_btn = gr.Button("Send", variant="primary")
        clear_btn = gr.Button("Clear chat")

    gr.Markdown(
        "_Your conversation is stored only while this tab is open. "
        "Clearing the chat or closing the tab deletes it._"
    )

    submit_args = dict(
        fn=add_user_message,
        inputs=[textbox, chatbot],
        outputs=[textbox, chatbot],
        queue=False,
    )
    textbox.submit(**submit_args).then(bot_reply, chatbot, chatbot)
    send_btn.click(**submit_args).then(bot_reply, chatbot, chatbot)

    clear_btn.click(clear_chat, None, chatbot, queue=False)
    demo.unload(on_unload)


if __name__ == "__main__":
    demo.launch()
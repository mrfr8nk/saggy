import contextvars

current_chat_id = contextvars.ContextVar("current_chat_id", default=None)
current_user_id = contextvars.ContextVar("current_user_id", default=None)     # WhatsApp number (or BSUID) of whoever is talking to the agent
current_group = contextvars.ContextVar("current_group", default=None)         # group title when in a group chat, else None
current_thread_id = contextvars.ContextVar("current_thread_id", default=None)  # forum topic to answer in

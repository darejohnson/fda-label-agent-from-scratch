class Conversation:
    """The message history the agent re-sends to the model on every call."""

    def __init__(self) -> None:
        # create self.messages as an empty list
        self.messages = []

    def add_user_message(self, text: str) -> None:
        # append {"role": "user", "content": text}
        self.messages.append({"role": "user", "content": text})

    def add_assistant_content(self, content) -> None:
        # append {"role": "assistant", "content": content}. Remember: the FULL content, not text
        self.messages.append({"role": "assistant", "content": content})

    def add_tool_results(self, tool_results: list) -> None:
        # append ALL results as ONE user message
        self.messages.append({"role": "user", "content": tool_results})

    def __len__(self) -> int:
        # return how many messages there are (makes len(conversation) work)
        return len(self.messages)

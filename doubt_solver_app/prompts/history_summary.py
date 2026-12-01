from langchain_core.prompts import ChatPromptTemplate

summary_prompt = ChatPromptTemplate.from_template("""
You are summarizing a tutoring conversation.

Update the existing summary using the new conversation.

Focus on:
- student mistakes
- concepts explained
- important clarifications

Keep it concise and structured.
Do not repeat information.

Existing Summary:
{existing_summary}

New Conversation:
{new_conversation}

Return only the updated summary.
""")
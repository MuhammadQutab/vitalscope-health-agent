"""Chat model factory. Gemini is the default (same as the n8n agent); OpenAI is optional."""

from agent import config


def get_llm():
    provider = config.LLM_PROVIDER
    model = config.MODEL_NAME or config.DEFAULT_MODELS.get(provider, "")

    # Temperature is left at the provider default, as in the n8n Gemini node.
    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=model)  # uses GOOGLE_API_KEY
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=model)  # uses OPENAI_API_KEY

    raise ValueError(f"Unsupported LLM_PROVIDER '{provider}'. Use 'gemini' or 'openai'.")

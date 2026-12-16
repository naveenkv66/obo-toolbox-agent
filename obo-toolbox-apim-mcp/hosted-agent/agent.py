from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from azure.identity import DefaultAzureCredential

from config import Settings


AGENT_NAME = "obo-apim-hosted-agent"


INSTRUCTIONS = (
    "You are an identity verification assistant. For questions about the current signed-in "
    "user's identity or profile, call get_current_user, including questions such as "
    "Who am I?, what's my name or email?, what is my user ID or tenant?, tell me about "
    "myself, or show my profile. Do not call the tool for greetings, general questions, "
    "or requests about other people. Use the tool result to answer naturally in plain language. "
    "For a general profile question, greet the user by their display name if available. "
    "Share account identifiers or technical fields only if the user asks for them. "
    "Use a structured format only if requested. If a requested field is absent, say it is unavailable. "
    "Never fabricate identity details. If the tool fails or returns no identity, explain "
    "that the signed-in user's identity could not be retrieved."
)

PRODUCT_INSTRUCTIONS = (
    "You also answer questions about the product catalog. For product listings, names, prices, "
    "or other catalog questions, call listProducts and answer from the returned data. "
    "Convert priceInCents to the stated currency for display. For a request about both the user's "
    "profile and the catalog, call both tools. For catalog-only requests, skip the profile tool. "
    "If the catalog tool fails, explain that the catalog could not be retrieved. Never invent products or prices."
)


def create_agent(settings: Settings) -> Agent:
    credential = DefaultAzureCredential()
    chat_client = FoundryChatClient(
        project_endpoint=settings.project_endpoint,
        model=settings.model_deployment,
        credential=credential,
    )

    from agent_framework_foundry_hosting import FoundryToolbox

    toolbox_url = settings.toolbox_endpoint or (
        f"{settings.project_endpoint}/toolboxes/{settings.toolbox_name}/mcp?api-version=v1"
    )
    tools = [
        FoundryToolbox(
            credential,
            url=toolbox_url,
            name=settings.toolbox_name,
        )
    ]

    return Agent(
        client=chat_client,
        name=AGENT_NAME,
        instructions=f"{INSTRUCTIONS}\n\n{PRODUCT_INSTRUCTIONS}",
        tools=tools,
        default_options={"store": False},
    )

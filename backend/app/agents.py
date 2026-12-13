from __future__ import annotations

import asyncio

from fastapi import HTTPException
from google import genai
from google.genai.errors import APIError

from .config import get_settings
from .schemas import AgentType

AGENT_DESCRIPTIONS: dict[AgentType, tuple[str, str]] = {
    "research": ("Research", "Find relevant information, compare evidence, and cite uncertainty."),
    "coding": ("Coding", "Design and explain reliable software implementation approaches."),
    "planning": ("Planning", "Turn goals into clear, ordered, verifiable steps."),
    "analysis": ("Analysis", "Reason through a problem and explain the key findings."),
    "documentation": ("Documentation", "Write concise, accurate technical documentation."),
    "testing": ("Testing", "Identify meaningful test cases and edge conditions."),
}


class GeminiProvider:
    def __init__(self) -> None:
        settings = get_settings()
        if not settings.gemini_api_key:
            raise HTTPException(
                status_code=503,
                detail="AI features are unavailable: configure GEMINI_API_KEY on the backend.",
            )
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = settings.gemini_model

    async def generate(self, prompt: str) -> str:
        try:
            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=self.model,
                contents=prompt,
            )
        except APIError as error:
            raise HTTPException(status_code=502, detail="The AI provider request failed.") from error
        text = response.text
        if not text:
            raise HTTPException(status_code=502, detail="The AI provider returned an empty response.")
        return text.strip()


def get_provider() -> GeminiProvider:
    return GeminiProvider()


def get_optional_provider() -> GeminiProvider | None:
    if not get_settings().gemini_api_key:
        return None
    return GeminiProvider()


async def run_agent(
    provider: GeminiProvider, agent_type: AgentType, task: str, context: str = ""
) -> str:
    if agent_type not in AGENT_DESCRIPTIONS:
        raise HTTPException(status_code=422, detail="Unsupported agent type")
    name, description = AGENT_DESCRIPTIONS[agent_type]
    coding_instructions = (
        "For coding tasks, deliver a complete implementation rather than advice or isolated snippets. "
        "Use these Markdown sections in this exact order: ## Assumptions, ## File tree, ## Files, and "
        "## Setup and run. Put the complete project tree in a fenced text block under ## File tree. Under "
        "## Files, include each file from that tree in the same order, with a ### relative/path heading and "
        "a fenced source block containing its full contents; use a suitable language label for each block. "
        "Use a longer fence when needed to safely contain backticks inside a file. Include all files required "
        "by the requested scope, such as frontend, backend, configuration, and supporting files. Keep files "
        "consistent and use the requested language as the primary language; explain any additional language "
        "needed for a project layer. Do not omit required files, use ellipses, or claim the implementation is "
        "complete if response limits prevent including it all. Never invent credentials; identify required "
        "secret environment variables instead."
        if agent_type == "coding"
        else ""
    )
    prompt_parts = [
        f"You are the {name} specialist. {description}",
        "Follow the task and context supplied by the user. Do not claim to have performed "
        "actions or verified facts that are not present in the context.",
    ]
    if coding_instructions:
        prompt_parts.append(coding_instructions)
    prompt_parts.append(f"Task:\n{task}\n\nContext:\n{context or '(none provided)'}")
    prompt = "\n\n".join(prompt_parts)
    return await provider.generate(prompt)

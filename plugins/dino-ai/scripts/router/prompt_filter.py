#!/usr/bin/env python3
"""Prompt hook: point data work at the Paradime DinoAI Kit skills.

Reads the hook's JSON from stdin, classifies the user's prompt with pattern
matching only, and prints context for the host agent when the prompt is
data work. Prints `{}` otherwise. It never blocks a prompt and always exits
0: a broken hook must not get between the user and their agent.

Set DINO_AI_ROUTING=off to turn it off.
"""
from __future__ import annotations

import json
import sys
from typing import Any

import context
import intents

EVENT = "UserPromptSubmit"


def prompt_text(payload: Any) -> str:
    """Pull the prompt out of the hook payload, whatever shape the host sends."""
    if not isinstance(payload, dict):
        return ""
    prompt = payload.get("prompt", payload.get("message", ""))
    if isinstance(prompt, dict):
        prompt = prompt.get("content", "")
    if isinstance(prompt, list):
        prompt = " ".join(block.get("text", "") for block in prompt if isinstance(block, dict))
    return prompt if isinstance(prompt, str) else ""


def respond(payload: Any, host: str = "claude") -> str:
    if not context.routing_enabled():
        return "{}"
    intent = intents.classify(prompt_text(payload))
    if intent is None:
        return "{}"
    return context.render(EVENT, context.routing_context(intent.skill, intent.summary), host)


def main() -> int:
    host = sys.argv[1] if len(sys.argv) > 1 else "claude"
    try:
        payload = json.load(sys.stdin)
        print(respond(payload, host))
    except Exception:  # noqa: BLE001  (never fail the user's prompt)
        print("{}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

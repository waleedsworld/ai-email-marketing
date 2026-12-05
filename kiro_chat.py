"""
Claude Chat via Kiro Proxy
==========================
Simple CLI to chat with Claude through api.kiro.cheap.

Kiro forces extended thinking on all models, so we:
  - Set max_tokens high (8192) to leave room for thinking + text
  - Extract only text blocks from the response (skip thinking blocks)

Usage:
  python kiro_chat.py "What is quantum computing?"
  python kiro_chat.py                              # interactive mode

Requires KIRO_API_KEY in .env or environment.
"""

import os
import sys
import json

import requests
from dotenv import load_dotenv

load_dotenv()

KIRO_API_KEY = os.getenv("KIRO_API_KEY")
KIRO_BASE_URL = os.getenv("KIRO_BASE_URL", "https://api.kiro.cheap/v1")
DEFAULT_MODEL = "claude-sonnet-4-20250514"
DEFAULT_MAX_TOKENS = 8192


def call_kiro(
    prompt: str,
    system_prompt: str | None = None,
    model: str = DEFAULT_MODEL,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    retries: int = 2,
) -> str | None:
    """
    Send a message to Claude via the Kiro proxy and return the text response.

    Kiro forces extended thinking, so the response may contain both
    'thinking' and 'text' content blocks. We extract only the text.
    """
    if not KIRO_API_KEY:
        raise RuntimeError(
            "KIRO_API_KEY is not set. Add it to .env or export it."
        )

    headers = {
        "Content-Type": "application/json",
        "x-api-key": KIRO_API_KEY,
    }

    messages = [{"role": "user", "content": prompt}]

    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
    }
    if system_prompt:
        payload["system"] = system_prompt

    url = f"{KIRO_BASE_URL}/messages"

    for attempt in range(1, retries + 1):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=120)
            resp.raise_for_status()
            data = resp.json()

            # Extract only text blocks (skip thinking blocks)
            text_parts = []
            for block in data.get("content", []):
                if block.get("type") == "text":
                    text_parts.append(block["text"])

            if text_parts:
                return "\n".join(text_parts)

            # All blocks were thinking — no text returned
            if attempt < retries:
                print(f"[kiro] No text in response, retrying ({attempt}/{retries})...")
                continue
            return None

        except requests.exceptions.RequestException as e:
            if attempt < retries:
                print(f"[kiro] Request failed: {e}, retrying ({attempt}/{retries})...")
                continue
            raise

    return None


def interactive_chat():
    """Run an interactive chat loop."""
    print("=" * 50)
    print("  Claude Chat via Kiro")
    print(f"  Model: {DEFAULT_MODEL}")
    print("  Type 'quit' or 'exit' to stop")
    print("=" * 50)
    print()

    system_prompt = None
    sys_input = input("System prompt (press Enter to skip): ").strip()
    if sys_input:
        system_prompt = sys_input
        print(f"  → System prompt set.\n")

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not user_input or user_input.lower() in ("quit", "exit", "q"):
            print("Bye!")
            break

        print("\nClaude: ", end="", flush=True)
        try:
            response = call_kiro(user_input, system_prompt=system_prompt)
            if response:
                print(response)
            else:
                print("[No text response — thinking consumed all tokens. Try a shorter prompt.]")
        except Exception as e:
            print(f"\n[Error] {e}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        # One-shot mode: pass prompt as CLI argument
        prompt = " ".join(sys.argv[1:])
        print(f"Prompt: {prompt}\n")
        result = call_kiro(prompt)
        if result:
            print(result)
        else:
            print("[No text response returned]")
    else:
        # Interactive mode
        interactive_chat()


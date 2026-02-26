import requests
import sys


def fetch_as_markdown(url: str) -> str:
    """Fetch a URL using Jina Reader API and return LLM-friendly Markdown."""
    jina_url = f"https://r.jina.ai/{url}"
    response = requests.get(jina_url, headers={"Accept": "text/markdown"})
    response.raise_for_status()
    return response.text


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python jina_reader.py <url>")
        print("Example: python jina_reader.py https://example.com")
        sys.exit(1)

    url = sys.argv[1]
    print(f"Fetching: {url}\n")
    markdown = fetch_as_markdown(url)
    print(markdown)


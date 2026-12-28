from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from agent.errors import ErrorCode, OrbitError
from agent.tools.research import ResearchService, extract_facts
from tests.helpers import make_settings


def test_extract_facts_separates_pricing_from_funding():
    text = (
        "Neura Robotics is a German robotics company headquartered in Metzingen. "
        "The company raised $86 million in funding to build cognitive robots. "
        "At the 2025 trade show the company launched its Neuraverse software platform for robots. "
        "The robot costs $25,000 per unit with a subscription starting at $500 per month. "
        "Universal Robots was acquired by Teradyne for $285 million in 2015. "
        "Its cobot product line includes the UR10e used for industrial automation."
    )
    summary, claims, pricing = extract_facts(text, focus="robotics companies products pricing")
    assert "Neura Robotics" in summary
    assert claims and len(claims) <= 4
    assert any("robot costs $25,000" in p for p in pricing)
    assert not any("raised $86 million" in p for p in pricing)
    assert not any("acquired by Teradyne" in p for p in pricing)


def _mock_service(handler):
    settings = make_settings(__import__("pathlib").Path("/tmp"), research_timeout_seconds=2)
    service = ResearchService(settings)

    async def fake_client():
        return httpx.AsyncClient(transport=httpx.MockTransport(handler), timeout=2.0)

    service._client = fake_client  # type: ignore[method-assign]
    return service


def test_research_search_and_fetch_with_mock_http():
    def handler(request: httpx.Request) -> httpx.Response:
        q = request.url.params
        if q.get("list") == "search":
            return httpx.Response(
                200,
                json={
                    "query": {
                        "search": [
                            {
                                "title": "Universal Robots",
                                "snippet": 'A <span class="searchmatch">robotics</span> company making cobots.',
                                "timestamp": "2026-12-01T00:00:00Z",
                            },
                            {
                                "title": "Neura Robotics",
                                "snippet": "German robotics company building cognitive robots.",
                                "timestamp": "2026-12-02T00:00:00Z",
                            },
                        ]
                    }
                },
            )
        if q.get("prop") == "extracts":
            title = q.get("titles")
            if title == "Universal Robots":
                return httpx.Response(
                    200,
                    json={
                        "query": {
                            "pages": {
                                "1": {
                                    "title": "Universal Robots",
                                    "extract": "Universal Robots is a Danish robotics company. Its cobot products include the UR10e. The cobot costs $45,000 per unit for industrial automation.",
                                }
                            }
                        }
                    },
                )
            if "example.com" in str(q):
                pass
            return httpx.Response(
                200,
                json={
                    "query": {
                        "pages": {
                            "2": {
                                "title": "Neura Robotics",
                                "extract": "Neura Robotics is a German company that develops cognitive robots and the Neuraverse platform. The company raised $120 million in funding. No public pricing is listed.",
                            }
                        }
                    }
                },
            )
        return httpx.Response(200, text="<html><body><nav>Menu</nav><h1>Example Robotics</h1><p>Example Robotics builds warehouse robots. The system starts at $10,000 per unit.</p><script>bad()</script></body></html>", headers={"Content-Type": "text/html"})

    service = _mock_service(handler)
    search = asyncio.run(service.search("robotics companies products", max_results=2))
    assert search["provider"] == "wikipedia-api"
    assert [s["title"] for s in search["sources"]] == ["Universal Robots", "Neura Robotics"]
    assert search["sources"][0]["url"].startswith("https://en.wikipedia.org/wiki/")
    assert search["sources"][0]["domain"] == "en.wikipedia.org"
    assert search["retrieved_at"].endswith("Z")
    assert "<span" not in search["sources"][0]["snippet"]

    fetched = asyncio.run(
        service.fetch_sources(search["sources"], max_pages=2, focus="robotics products pricing")
    )
    assert fetched["succeeded"] == 2 and fetched["failed"] == 0
    docs = fetched["documents"]
    assert docs[0]["status"] == "ok"
    assert any("$45,000" in p for p in docs[0]["pricing_mentions"])
    assert docs[0]["claims"]
    assert not docs[1]["pricing_mentions"]
    assert "pricing" in fetched["note"].lower() or "untrusted" in fetched["note"].lower()

    # Explicit URLs go through generic HTML cleaning with limits.
    direct = asyncio.run(service.fetch_urls(["https://example.com/robots"], max_pages=1, focus="robotics"))
    assert direct["succeeded"] == 1
    doc = direct["documents"][0]
    assert "Example Robotics builds warehouse robots" in doc["summary"]
    assert any("$10,000" in p for p in doc["pricing_mentions"])
    assert "bad()" not in doc["excerpt"]
    assert "Menu" not in doc["excerpt"]

    empty = asyncio.run(service.fetch_sources([], max_pages=2))
    assert empty["documents"] == [] and empty["succeeded"] == 0


def test_research_transient_failures_retry_but_not_found_does_not():
    def failing(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="unavailable")

    service = _mock_service(failing)
    sources = [{"id": "src_1", "title": "A", "url": "https://en.wikipedia.org/wiki/A", "domain": "en.wikipedia.org"}]
    with pytest.raises(OrbitError) as exc:
        asyncio.run(service.fetch_sources(sources, max_pages=1))
    assert exc.value.code == ErrorCode.TOOL_TIMEOUT and exc.value.retryable is True

    def not_found(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="missing")

    service2 = _mock_service(not_found)
    result = asyncio.run(service2.fetch_sources(sources, max_pages=1))
    assert result["succeeded"] == 0 and result["failed"] == 1
    assert "404" in result["documents"][0]["error"]
    assert result["documents"][0]["transient"] is False


def test_research_search_filters_irrelevant_hits_and_honors_requested_limit():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("list") == "search"
        return httpx.Response(
            200,
            json={
                "query": {
                    "search": [
                        {
                            "title": "Neura Robotics",
                            "snippet": "German robotics company building cognitive robots.",
                            "timestamp": "2026-12-01T00:00:00Z",
                        },
                        {
                            "title": "SharkNinja",
                            "snippet": "American product design and technology company.",
                            "timestamp": "2026-12-01T00:00:00Z",
                        },
                        {
                            "title": "USRobotics",
                            "snippet": "U.S. Robotics Corporation is a company that produces USRobotics computer modems.",
                            "timestamp": "2026-12-01T12:00:00Z",
                        },
                        {
                            "title": "Universal Robots",
                            "snippet": "Danish robotics company making collaborative robot arms.",
                            "timestamp": "2026-12-02T00:00:00Z",
                        },
                        {
                            "title": "Mantis Robotics",
                            "snippet": "American robotics company building human-centered robots.",
                            "timestamp": "2026-12-03T00:00:00Z",
                        },
                        {
                            "title": "X Square Robot",
                            "snippet": "Chinese robotics company building wheeled bimanual robots.",
                            "timestamp": "2026-12-04T00:00:00Z",
                        },
                    ]
                }
            },
        )

    service = _mock_service(handler)
    result = asyncio.run(service.search("robotics companies product portfolio", max_results=3))
    titles = [s["title"] for s in result["sources"]]
    assert titles == ["Neura Robotics", "Universal Robots", "Mantis Robotics"]
    assert "SharkNinja" not in titles and "USRobotics" not in titles
    assert len(result["sources"]) == 3

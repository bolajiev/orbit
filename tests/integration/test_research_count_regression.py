from __future__ import annotations

from agent.utils import utcnow_iso
from tests.helpers import make_settings, register_user, run_app, start_task, wait_task


def _sources() -> list[dict]:
    now = utcnow_iso()
    titles = [
        "Neura Robotics",
        "Universal Robots",
        "Mantis Robotics",
        "SharkNinja",
        "X Square Robot",
    ]
    return [
        {
            "id": f"src_{i}",
            "title": title,
            "url": f"https://example.com/{i}",
            "domain": "example.com",
            "snippet": f"{title} builds robotics products.",
            "retrieved_at": now,
        }
        for i, title in enumerate(titles, start=1)
    ]


def _documents(sources: list[dict]) -> dict:
    now = utcnow_iso()
    return {
        "query": "robotics companies product portfolio",
        "fetched_at": now,
        "documents": [
            {
                **source,
                "source_id": source["id"],
                "status": "ok",
                "summary": f"{source['title']} is a robotics company.",
                "claims": [f"{source['title']} builds robots."],
                "pricing_mentions": [],
                "excerpt": f"{source['title']} builds robots.",
            }
            for source in sources
        ],
        "succeeded": len(sources),
        "failed": 0,
        "note": "Stub data for count regression test.",
    }


def test_research_report_honors_requested_count_and_preserves_acronyms(tmp_path):
    settings = make_settings(tmp_path)
    with run_app(settings) as (client, app):
        auth = register_user(client, email="research-count@example.com")
        rt = app.state.rt
        seen: dict[str, int | None] = {}

        async def fake_search(query, max_results=None):
            seen["search_max_results"] = max_results
            return {
                "query": query,
                "provider": "stub",
                "retrieved_at": utcnow_iso(),
                "sources": _sources(),
            }

        async def fake_fetch(sources, *, max_pages=3, focus=None, query=None):
            seen["fetch_max_pages"] = max_pages
            return _documents(_sources())

        rt.research.search = fake_search  # type: ignore[method-assign]
        rt.research.fetch_sources = fake_fetch  # type: ignore[method-assign]

        task = start_task(
            client,
            auth,
            "Research three robotics companies, compare their products and publicly available pricing, and create a sourced research report.",
        )
        done = wait_task(client, task["id"], timeout=20)
        assert done["status"] == "completed", done.get("error_message")
        assert seen == {"search_max_results": 3, "fetch_max_pages": 3}
        assert done["artifacts"]
        report = client.get(f"/api/artifacts/{done['artifacts'][0]['id']}/download").text
        assert "Neura Robotics" in report
        assert "Universal Robots" in report
        assert "Mantis Robotics" in report
        assert "SharkNinja" not in report
        assert "X Square Robot" not in report
        assert "### 4." not in report

        status_task = start_task(
            client,
            auth,
            "Prepare a project status brief for UI QA and deliver a Markdown report.",
        )
        status_done = wait_task(client, status_task["id"], timeout=20)
        assert status_done["status"] == "completed", status_done.get("error_message")
        assert status_done["plan"]["deliverable"]["title"] == "Project Status UI QA Report"
        status_report = client.get(
            f"/api/artifacts/{status_done['artifacts'][0]['id']}/download"
        ).text
        assert status_report.startswith("# Project Status UI QA Report")
        assert "Ui Qa" not in status_report

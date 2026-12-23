"""
Tests for the dashboard recommendations append-not-replace feature.

Covers:
- save_recommendations appends (does not delete existing)
- generate_system_dashboard_recommendations deduplicates by title
- generate_system_dashboard_recommendations returns old + new when regenerating
- get_cached_recommendations returns all cached entries
- regenerate prompt tone (no "NOT satisfied" language)
"""

import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from datetime import datetime

from interactive_dashboard.service import DashboardService
from interactive_dashboard.models import DashboardRecommendation
from interactive_dashboard.prompts import REGENERATE_DASHBOARD_DISCOVERY_PROMPT


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_rec(title, description="desc", tables=None, kpis=None,
              complexity="medium", business_value="operations"):
    """Helper to build a recommendation dict."""
    return {
        "recommendation": title,
        "description": description,
        "tables": tables or ["t1"],
        "kpis": kpis or ["kpi1"],
        "complexity": complexity,
        "business_value": business_value,
    }


def _make_db_row(id_, user_id, title, **kwargs):
    """Create a mock DashboardRecommendation ORM row."""
    row = MagicMock(spec=DashboardRecommendation)
    row.id = id_
    row.user_id = user_id
    row.recommendation = title
    row.description = kwargs.get("description", "desc")
    row.tables = kwargs.get("tables", ["t1"])
    row.kpis = kwargs.get("kpis", ["kpi1"])
    row.complexity = kwargs.get("complexity", "medium")
    row.business_value = kwargs.get("business_value", "operations")
    row.created_at = datetime.utcnow()
    return row


@pytest.fixture
def mock_db():
    """Create a mock SQLAlchemy session."""
    db = MagicMock()
    db.bind = MagicMock()
    return db


@pytest.fixture
def service(mock_db):
    """Create a DashboardService with mocked dependencies."""
    with patch("interactive_dashboard.service.DataSchemaUnderstandingService"), \
         patch("interactive_dashboard.service.MetricsService"), \
         patch("interactive_dashboard.service.VisualizationService"), \
         patch("interactive_dashboard.service.DashboardManagementService"), \
         patch("interactive_dashboard.service.DashboardLayoutService"):
        svc = DashboardService(mock_db)
        svc._get_user_id = MagicMock(return_value="42")
        return svc


# ---------------------------------------------------------------------------
# Test: save_recommendations appends (no delete)
# ---------------------------------------------------------------------------

class TestSaveRecommendations:
    def test_does_not_delete_existing(self, service, mock_db):
        """save_recommendations should NOT call .delete() on existing rows."""
        recs = [_make_rec("Dashboard A"), _make_rec("Dashboard B")]

        service.save_recommendations(42, recs)

        # Verify delete was never called on any query chain
        query_chain = mock_db.query.return_value.filter.return_value
        query_chain.delete.assert_not_called()

    def test_adds_all_recommendations(self, service, mock_db):
        """Each recommendation should result in a db.add() call."""
        recs = [_make_rec("D1"), _make_rec("D2"), _make_rec("D3")]

        with patch("interactive_dashboard.service.DashboardRecommendation", return_value=MagicMock()):
            service.save_recommendations(42, recs)

        assert mock_db.add.call_count == 3
        mock_db.commit.assert_called_once()

    def test_rollback_on_error(self, service, mock_db):
        """On exception, should rollback and not crash."""
        mock_db.add.side_effect = Exception("DB error")

        service.save_recommendations(42, [_make_rec("Fail")])

        mock_db.rollback.assert_called_once()


# ---------------------------------------------------------------------------
# Test: get_cached_recommendations
# ---------------------------------------------------------------------------

class TestGetCachedRecommendations:
    def test_returns_all_rows(self, service, mock_db):
        """Should return all cached rows for the user as dicts."""
        rows = [
            _make_db_row(1, 42, "Existing A"),
            _make_db_row(2, 42, "Existing B"),
        ]
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = rows

        result = service.get_cached_recommendations(42)

        assert len(result) == 2
        assert result[0]["recommendation"] == "Existing A"
        assert result[1]["recommendation"] == "Existing B"

    def test_returns_empty_when_no_rows(self, service, mock_db):
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

        result = service.get_cached_recommendations(42)

        assert result == []


# ---------------------------------------------------------------------------
# Test: generate_system_dashboard_recommendations (dedup + append)
# ---------------------------------------------------------------------------

class TestGenerateRecommendations:

    @pytest.fixture
    def mock_inspector(self):
        """Mock SQLAlchemy inspector."""
        inspector = MagicMock()
        inspector.get_table_names.return_value = ["invoices", "customers"]
        inspector.get_columns.side_effect = lambda t: [{"name": "id"}, {"name": "amount"}]
        return inspector

    @pytest.fixture
    def llm_recs(self):
        """Simulated LLM output: some new, one duplicate."""
        return [
            _make_rec("Brand New Dashboard", tables=["invoices"]),
            _make_rec("Existing Dashboard", tables=["customers"]),  # duplicate
            _make_rec("Another New One", tables=["invoices", "customers"]),
        ]

    @pytest.mark.asyncio
    async def test_regenerate_deduplicates_by_title(
        self, service, mock_db, mock_inspector, llm_recs
    ):
        """When regenerating, recommendations with titles matching existing ones should be removed."""
        existing = [_make_rec("Existing Dashboard")]

        with patch("interactive_dashboard.service.inspect", return_value=mock_inspector), \
             patch("interactive_dashboard.service.ai_service") as mock_ai:

            mock_ai.generate_response.return_value = "json"
            mock_ai.extract_json_from_output.return_value = llm_recs

            # Mock that the table existence check returns data
            mock_db.execute.return_value.fetchone.return_value = (1,)

            mock_user = MagicMock()
            result = await service.generate_system_dashboard_recommendations(
                user=mock_user,
                regenerate=True,
                previous_recommendations=existing,
            )

        # "Existing Dashboard" should be deduped out; only 2 new + 1 existing
        titles = [r["recommendation"] for r in result]
        assert "Brand New Dashboard" in titles
        assert "Another New One" in titles
        # The existing one is returned in the combined result
        assert titles.count("Existing Dashboard") == 1  # only the old one

    @pytest.mark.asyncio
    async def test_regenerate_returns_old_plus_new(
        self, service, mock_db, mock_inspector
    ):
        """Regenerate should return previous_recommendations + new ones (combined)."""
        existing = [_make_rec("Old Dashboard A"), _make_rec("Old Dashboard B")]
        new_from_llm = [_make_rec("New Dashboard C", tables=["invoices"])]

        with patch("interactive_dashboard.service.inspect", return_value=mock_inspector), \
             patch("interactive_dashboard.service.ai_service") as mock_ai:

            mock_ai.generate_response.return_value = "json"
            mock_ai.extract_json_from_output.return_value = new_from_llm
            mock_db.execute.return_value.fetchone.return_value = (1,)

            mock_user = MagicMock()
            result = await service.generate_system_dashboard_recommendations(
                user=mock_user,
                regenerate=True,
                previous_recommendations=existing,
            )

        assert len(result) == 3  # 2 old + 1 new
        assert result[0]["recommendation"] == "Old Dashboard A"
        assert result[1]["recommendation"] == "Old Dashboard B"
        assert result[2]["recommendation"] == "New Dashboard C"

    @pytest.mark.asyncio
    async def test_first_call_saves_and_returns(
        self, service, mock_db, mock_inspector
    ):
        """First call (no cache, no regenerate) should generate, save, and return."""
        # No cached results
        service.get_cached_recommendations = MagicMock(return_value=[])
        new_from_llm = [_make_rec("Fresh Dashboard", tables=["invoices"])]

        with patch("interactive_dashboard.service.inspect", return_value=mock_inspector), \
             patch("interactive_dashboard.service.ai_service") as mock_ai:

            mock_ai.generate_response.return_value = "json"
            mock_ai.extract_json_from_output.return_value = new_from_llm
            mock_db.execute.return_value.fetchone.return_value = (1,)

            mock_user = MagicMock()
            result = await service.generate_system_dashboard_recommendations(
                user=mock_user,
                regenerate=False,
                previous_recommendations=None,
            )

        assert len(result) == 1
        assert result[0]["recommendation"] == "Fresh Dashboard"

    @pytest.mark.asyncio
    async def test_cached_returned_when_not_regenerating(self, service, mock_db):
        """When not regenerating and cache exists, return cache directly."""
        cached = [_make_rec("Cached A"), _make_rec("Cached B")]
        service.get_cached_recommendations = MagicMock(return_value=cached)

        mock_user = MagicMock()
        result = await service.generate_system_dashboard_recommendations(
            user=mock_user,
            regenerate=False,
        )

        assert result == cached
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_dedup_is_case_insensitive(
        self, service, mock_db, mock_inspector
    ):
        """Deduplication should be case-insensitive."""
        existing = [_make_rec("Revenue Dashboard")]
        new_from_llm = [
            _make_rec("revenue dashboard", tables=["invoices"]),  # same title, different case
            _make_rec("Unique Dashboard", tables=["customers"]),
        ]

        with patch("interactive_dashboard.service.inspect", return_value=mock_inspector), \
             patch("interactive_dashboard.service.ai_service") as mock_ai:

            mock_ai.generate_response.return_value = "json"
            mock_ai.extract_json_from_output.return_value = new_from_llm
            mock_db.execute.return_value.fetchone.return_value = (1,)

            mock_user = MagicMock()
            result = await service.generate_system_dashboard_recommendations(
                user=mock_user,
                regenerate=True,
                previous_recommendations=existing,
            )

        titles = [r["recommendation"] for r in result]
        # "revenue dashboard" (lowercase dup) should be removed
        assert titles.count("Revenue Dashboard") == 1
        assert "Unique Dashboard" in titles
        assert len(result) == 2  # 1 old + 1 new


# ---------------------------------------------------------------------------
# Test: Full multi-call flow (simulates router + service across requests)
# ---------------------------------------------------------------------------

class TestMultiCallAccumulation:
    """
    Simulates the actual HTTP call pattern:
      router loads cached → calls service → service generates/saves → router returns
    Uses an in-memory store to track real DB accumulation.
    """

    @pytest.fixture
    def mock_inspector(self):
        inspector = MagicMock()
        inspector.get_table_names.return_value = ["invoices", "customers"]
        inspector.get_columns.side_effect = lambda t: [{"name": "id"}, {"name": "amount"}]
        return inspector

    @pytest.fixture
    def db_store(self):
        """In-memory list simulating the dashboard_recommendations table."""
        return []

    @pytest.fixture
    def service_with_store(self, mock_db, db_store):
        """
        DashboardService where get_cached_recommendations and save_recommendations
        are wired to an in-memory list so we can track real accumulation.
        """
        with patch("interactive_dashboard.service.DataSchemaUnderstandingService"), \
             patch("interactive_dashboard.service.MetricsService"), \
             patch("interactive_dashboard.service.VisualizationService"), \
             patch("interactive_dashboard.service.DashboardManagementService"), \
             patch("interactive_dashboard.service.DashboardLayoutService"):
            svc = DashboardService(mock_db)
            svc._get_user_id = MagicMock(return_value="42")

            # Wire get_cached_recommendations to the in-memory store
            def _get_cached(user_id):
                return list(db_store)  # return a copy

            # Wire save_recommendations to append to the in-memory store
            def _save(user_id, recs):
                db_store.extend(recs)

            svc.get_cached_recommendations = _get_cached
            svc.save_recommendations = _save
            return svc

    async def _simulate_router_call(self, service, db_store, regenerate, mock_inspector, llm_output):
        """Simulates what the router does: load cached, call service, return response."""
        # --- Router logic ---
        previous_recommendations = None
        if regenerate:
            previous_recommendations = list(db_store)  # router loads from DB

        with patch("interactive_dashboard.service.inspect", return_value=mock_inspector), \
             patch("interactive_dashboard.service.ai_service") as mock_ai:
            mock_ai.generate_response.return_value = "json"
            mock_ai.extract_json_from_output.return_value = llm_output
            service.db.execute.return_value.fetchone.return_value = (1,)

            result = await service.generate_system_dashboard_recommendations(
                user=MagicMock(),
                regenerate=regenerate,
                previous_recommendations=previous_recommendations,
            )
        return result

    @pytest.mark.asyncio
    async def test_count_increases_across_regenerate_calls(
        self, service_with_store, db_store, mock_inspector
    ):
        """
        Call 1: regenerate=false, no cache → generates 3 recs (DB: 3)
        Call 2: regenerate=false → returns cached 3
        Call 3: regenerate=true → LLM generates 2 new → response has 5, DB has 5
        Call 4: regenerate=false → returns cached 5
        Call 5: regenerate=true → LLM generates 2 new → response has 7, DB has 7
        """
        svc = service_with_store

        # --- Call 1: first generation (no cache) ---
        batch1 = [
            _make_rec("Dashboard A", tables=["invoices"]),
            _make_rec("Dashboard B", tables=["customers"]),
            _make_rec("Dashboard C", tables=["invoices", "customers"]),
        ]
        result1 = await self._simulate_router_call(svc, db_store, False, mock_inspector, batch1)
        assert len(result1) == 3, f"Call 1: expected 3, got {len(result1)}"
        assert len(db_store) == 3, f"DB after call 1: expected 3, got {len(db_store)}"

        # --- Call 2: cached (no regenerate) ---
        result2 = await self._simulate_router_call(svc, db_store, False, mock_inspector, [])
        assert len(result2) == 3, f"Call 2: expected 3 cached, got {len(result2)}"
        assert len(db_store) == 3, "DB should not change on cached call"

        # --- Call 3: regenerate → 2 new unique recs ---
        batch2 = [
            _make_rec("Dashboard D", tables=["invoices"]),
            _make_rec("Dashboard E", tables=["customers"]),
        ]
        result3 = await self._simulate_router_call(svc, db_store, True, mock_inspector, batch2)
        assert len(result3) == 5, f"Call 3: expected 5 (3 old + 2 new), got {len(result3)}"
        assert len(db_store) == 5, f"DB after call 3: expected 5, got {len(db_store)}"

        # --- Call 4: cached again ---
        result4 = await self._simulate_router_call(svc, db_store, False, mock_inspector, [])
        assert len(result4) == 5, f"Call 4: expected 5 cached, got {len(result4)}"

        # --- Call 5: regenerate again → 2 more new ---
        batch3 = [
            _make_rec("Dashboard F", tables=["invoices"]),
            _make_rec("Dashboard G", tables=["customers"]),
        ]
        result5 = await self._simulate_router_call(svc, db_store, True, mock_inspector, batch3)
        assert len(result5) == 7, f"Call 5: expected 7 (5 old + 2 new), got {len(result5)}"
        assert len(db_store) == 7, f"DB after call 5: expected 7, got {len(db_store)}"

    @pytest.mark.asyncio
    async def test_duplicates_dont_inflate_count(
        self, service_with_store, db_store, mock_inspector
    ):
        """If LLM returns recs with same titles as existing, count should NOT grow by those."""
        svc = service_with_store

        # Initial: 2 recs
        batch1 = [
            _make_rec("Dashboard A", tables=["invoices"]),
            _make_rec("Dashboard B", tables=["customers"]),
        ]
        await self._simulate_router_call(svc, db_store, False, mock_inspector, batch1)
        assert len(db_store) == 2

        # Regenerate: LLM returns 3, but 1 is a duplicate title
        batch2 = [
            _make_rec("Dashboard A", tables=["invoices"]),   # duplicate!
            _make_rec("Dashboard C", tables=["customers"]),  # new
            _make_rec("Dashboard D", tables=["invoices"]),   # new
        ]
        result = await self._simulate_router_call(svc, db_store, True, mock_inspector, batch2)
        assert len(db_store) == 4, f"DB: expected 4 (2 old + 2 non-dup new), got {len(db_store)}"
        assert len(result) == 4, f"Response: expected 4, got {len(result)}"


# ---------------------------------------------------------------------------
# Test: Prompt tone
# ---------------------------------------------------------------------------

class TestRegeneratePromptTone:
    def test_no_negative_language(self):
        """Prompt should not contain 'NOT satisfied' or 'unhelpful' language."""
        prompt = REGENERATE_DASHBOARD_DISCOVERY_PROMPT
        assert "NOT satisfied" not in prompt
        assert "unhelpful" not in prompt

    def test_positive_complement_language(self):
        """Prompt should frame regeneration as wanting MORE/additional recommendations."""
        prompt = REGENERATE_DASHBOARD_DISCOVERY_PROMPT
        assert "MORE" in prompt or "additional" in prompt.lower()
        assert "complement" in prompt.lower()

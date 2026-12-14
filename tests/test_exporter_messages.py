"""Tests for TeamsExporter.load_messages store discovery."""

from types import SimpleNamespace

from teams_log_export.exporter import TeamsExporter


def _record(conv_id, msg_id, seq=1):
    return SimpleNamespace(
        value={
            "conversationId": conv_id,
            "messageMap": {
                f"k{msg_id}": {
                    "id": msg_id,
                    "originalArrivalTime": 1797241540236.0,
                    "imDisplayName": "Alice",
                    "content": "hi",
                }
            },
        },
        ldb_seq_no=seq,
    )


def _exporter(stores: dict[str, list]):
    exp = TeamsExporter("/nonexistent")
    db = SimpleNamespace(name="Teams:replychain-manager:react-web-client:x:y:en-gb")
    exp._find_db = lambda pattern: [db] if pattern == "replychain-manager" else []
    exp._iter_store_records = lambda _db, store: iter(stores.get(store, []))
    return exp


def test_loads_messages_from_replychains_2_store():
    """Newer Teams builds store messages in 'replychains-2'; old store is empty."""
    exp = _exporter({"replychains": [], "replychains-2": [_record("conv1", "m1")]})
    msgs = exp.load_messages()
    assert [m["id"] for m in msgs["conv1"]] == ["m1"]
    assert msgs["conv1"][0]["timestamp"].startswith("2026-12-14")


def test_loads_messages_from_legacy_replychains_store():
    exp = _exporter({"replychains": [_record("conv1", "m1")]})
    assert [m["id"] for m in exp.load_messages()["conv1"]] == ["m1"]


def test_merges_both_stores_without_duplicates():
    exp = _exporter(
        {
            "replychains": [_record("conv1", "m1", seq=1)],
            "replychains-2": [_record("conv1", "m1", seq=2), _record("conv1", "m2")],
        }
    )
    assert sorted(m["id"] for m in exp.load_messages()["conv1"]) == ["m1", "m2"]

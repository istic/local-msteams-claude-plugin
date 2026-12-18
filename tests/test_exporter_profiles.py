"""Tests for resolving user IDs to names via the Teams profiles store."""

from types import SimpleNamespace

from teams_log_export.exporter import TeamsExporter

SELF_ID = "8:orgid:aaaa"
BOB_ID = "8:orgid:bbbb"


def _profile(mri, display_name, seq=1):
    return SimpleNamespace(value={"mri": mri, "displayName": display_name}, ldb_seq_no=seq)


def _exporter(profile_records):
    exp = TeamsExporter("/nonexistent")
    db = SimpleNamespace(name="Teams:profiles:react-web-client:x:y:en-gb")
    exp._find_db = lambda pattern: [db] if pattern == "Teams:profiles:" else []
    exp._iter_store_records = lambda _db, store: iter(
        profile_records if store == "profiles" else []
    )
    return exp


def test_load_profiles_maps_mri_to_display_name():
    exp = _exporter([_profile(SELF_ID, "Me Myself"), _profile(BOB_ID, "Bob")])
    assert exp.load_profiles() == {SELF_ID: "Me Myself", BOB_ID: "Bob"}


def test_load_profiles_skips_records_without_name_or_mri():
    exp = _exporter(
        [
            _profile(SELF_ID, ""),
            SimpleNamespace(value={"displayName": "No Id"}, ldb_seq_no=1),
            SimpleNamespace(value="not a dict", ldb_seq_no=1),
        ]
    )
    assert exp.load_profiles() == {}


def test_load_profiles_keeps_newest_record_per_mri():
    exp = _exporter([_profile(BOB_ID, "Robert Smith", seq=5), _profile(BOB_ID, "Bob Smith", seq=2)])
    assert exp.load_profiles() == {BOB_ID: "Robert Smith"}


def test_load_profiles_returns_partial_result_when_store_read_fails():
    def records():
        yield _profile(SELF_ID, "Me Myself")
        raise FileNotFoundError("blob pruned")

    exp = _exporter([])
    exp._iter_store_records = lambda _db, store: records()
    assert exp.load_profiles() == {SELF_ID: "Me Myself"}


def test_build_user_map_uses_profiles_for_ids_with_no_messages():
    exp = TeamsExporter("/nonexistent")
    msgs = {"c": [{"senderId": BOB_ID, "sender": "Bob"}]}
    user_map = exp.build_user_map(msgs, profiles={SELF_ID: "Me Myself"})
    assert user_map == {SELF_ID: "Me Myself", BOB_ID: "Bob"}


def test_build_user_map_prefers_profile_name_over_message_name():
    exp = TeamsExporter("/nonexistent")
    msgs = {"c": [{"senderId": BOB_ID, "sender": BOB_ID}]}
    assert exp.build_user_map(msgs, profiles={BOB_ID: "Bob"})[BOB_ID] == "Bob"


def test_chat_display_name_resolves_self_via_profiles():
    exp = TeamsExporter("/nonexistent")
    conv = {
        "id": "19:chat",
        "type": "Chat",
        "topic": "",
        "spaceTopic": "",
        "teamId": "",
        "members": [SELF_ID, BOB_ID],
    }
    msgs = {"19:chat": [{"senderId": BOB_ID, "sender": "Bob"}]}
    user_map = exp.build_user_map(msgs, profiles={SELF_ID: "Me Myself"})
    names = exp.compute_display_names({"19:chat": conv}, {}, user_map, msgs)
    assert names["19:chat"] == "Me Myself, Bob"

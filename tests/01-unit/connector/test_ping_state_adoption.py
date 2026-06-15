import datetime
from unittest.mock import MagicMock

from pycti.connector.opencti_connector_helper import PingAlive


def _run_one_ping(local_state, last_write, ping_response):
    """Construct PingAlive with stubs, run exactly one loop iteration,
    and return the resulting local state."""
    holder = {"state": local_state}
    api = MagicMock()
    api.connector.ping.return_value = ping_response

    ping = PingAlive(
        connector_logger=MagicMock(),
        connector_id="connector-test",
        api=api,
        get_state=lambda: holder["state"],
        set_state=lambda s: holder.__setitem__("state", s),
        metric=MagicMock(),
        connector_info=MagicMock(all_details={}),
        get_state_last_write=lambda: last_write,
    )
    # Stop the loop after a single iteration.
    ping.exit_event.wait = lambda *args, **kwargs: ping.exit_event.set()
    ping.ping()
    return holder["state"]


def test_stale_value_echo_is_ignored():
    now = datetime.datetime.now(datetime.timezone.utc)
    old = (now - datetime.timedelta(hours=1)).isoformat()
    result = _run_one_ping(
        local_state={"last_run": 2},
        last_write=now,
        ping_response={
            "connector_state": '{"last_run": 1}',
            "connector_state_timestamp": old,
        },
    )
    # Local state must be preserved; the stale value echo is ignored.
    assert result == {"last_run": 2}


def test_stale_empty_echo_is_ignored():
    now = datetime.datetime.now(datetime.timezone.utc)
    old = (now - datetime.timedelta(hours=1)).isoformat()
    result = _run_one_ping(
        local_state={"last_run": 2},
        last_write=now,
        ping_response={
            "connector_state": None,
            "connector_state_timestamp": old,
        },
    )
    # Empty echo with an old reset timestamp is not a genuine reset -> ignored.
    assert result == {"last_run": 2}


def test_genuine_reset_is_adopted():
    now = datetime.datetime.now(datetime.timezone.utc)
    fresh = (now + datetime.timedelta(seconds=5)).isoformat()
    result = _run_one_ping(
        local_state={"last_run": 2},
        last_write=now,
        ping_response={
            "connector_state": None,
            "connector_state_timestamp": fresh,
        },
    )
    # Empty state with a fresh reset timestamp is a genuine reset -> cleared.
    assert result is None

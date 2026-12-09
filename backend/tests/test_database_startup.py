import socket
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.exc import OperationalError

from app.db.startup import connect_for_migrations


async def test_connects_without_delay_when_database_is_ready(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr("app.db.startup.asyncio.sleep", sleep)
    connection = object()
    engine = Mock(connect=AsyncMock(return_value=connection))

    assert await connect_for_migrations(engine) is connection
    engine.connect.assert_awaited_once()
    sleep.assert_not_awaited()


async def test_recovers_from_dns_and_connection_failures(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr("app.db.startup.asyncio.sleep", sleep)
    connection = object()
    engine = Mock(connect=AsyncMock(side_effect=[
        socket.gaierror(-2, "Name or service not known"),
        ConnectionRefusedError(),
        OperationalError("connect", {}, Exception("database restarting")),
        connection,
    ]))

    assert await connect_for_migrations(engine) is connection
    assert engine.connect.await_count == 4
    assert sleep.await_count == 3
    sleep.assert_awaited_with(2)


async def test_permanent_dns_failure_stops_after_bounded_retries(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr("app.db.startup.asyncio.sleep", sleep)
    error = socket.gaierror(-2, "Name or service not known")
    engine = Mock(connect=AsyncMock(side_effect=error))

    with pytest.raises(socket.gaierror) as caught:
        await connect_for_migrations(engine)
    assert caught.value is error
    assert engine.connect.await_count == 30
    assert sleep.await_count == 29


async def test_does_not_retry_programming_errors(monkeypatch):
    sleep = AsyncMock()
    monkeypatch.setattr("app.db.startup.asyncio.sleep", sleep)
    engine = Mock(connect=AsyncMock(side_effect=ValueError("invalid configuration")))

    with pytest.raises(ValueError):
        await connect_for_migrations(engine)
    engine.connect.assert_awaited_once()
    sleep.assert_not_awaited()

"""Regression coverage for diagnostics of independently authenticated entries."""

from types import SimpleNamespace

import pytest

from custom_components.ezviz_hp2.const import CONF_VERIFICATION_CODE
from custom_components.ezviz_hp2.diagnostics import async_get_config_entry_diagnostics


@pytest.mark.asyncio
async def test_diagnostics_without_linked_ezviz_entry():
    entry = SimpleNamespace(
        data={"token": {"session_id": "private"}},
        options={CONF_VERIFICATION_CODE: "secret"},
        runtime_data=SimpleNamespace(channels={}),
    )

    result = await async_get_config_entry_diagnostics(SimpleNamespace(), entry)

    assert result == {
        "options": {CONF_VERIFICATION_CODE: "**REDACTED**"},
        "channels": [],
    }

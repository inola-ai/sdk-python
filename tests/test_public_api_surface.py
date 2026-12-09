import inspect
from types import ModuleType

import pytest
from syrupy.assertion import SnapshotAssertion

import inola_sdk
from inola_sdk import AsyncInolaClient, InolaClient


@pytest.mark.parametrize("module", [inola_sdk, inola_sdk.constants], ids=lambda module: module.__name__)
def test_public_members(module: ModuleType, snapshot: SnapshotAssertion) -> None:
    members = module.__all__ if module is inola_sdk else (name for name in vars(module) if not name.startswith("_"))
    assert sorted(members) == snapshot


def test_package_exports() -> None:
    assert not any(name.startswith("_") for name in inola_sdk.__all__)


@pytest.mark.parametrize("client_type", [AsyncInolaClient, InolaClient])
def test_constructor_kwargs(client_type: type[AsyncInolaClient] | type[InolaClient], snapshot: SnapshotAssertion) -> None:
    parameters = inspect.signature(client_type).parameters
    assert list(parameters) == snapshot
    assert all(parameter.kind is inspect.Parameter.KEYWORD_ONLY for parameter in parameters.values())
    assert all(parameter.default is None for parameter in parameters.values())

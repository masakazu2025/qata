from fastapi import FastAPI

from qata_agent.main import create_app


def test_create_app() -> None:
    assert isinstance(create_app(), FastAPI)

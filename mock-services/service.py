from fastapi import FastAPI
from mock_api import create_mock


def create_app() -> FastAPI:
    return create_mock("service")

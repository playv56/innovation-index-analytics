from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from innovation_index.analysis import Analysis
from innovation_index.api import create_app
from innovation_index.config import Settings
from innovation_index.demo.world import World
from innovation_index.library import Library


@pytest.fixture(scope="session")
def world() -> World:
    """The generator, which knows what the engine is supposed to find."""
    return World()


@pytest.fixture(scope="session")
def demo_folder(tmp_path_factory) -> Path:
    """The demo database, built once from workbooks as on a first start."""
    folder = tmp_path_factory.mktemp("demo")
    Library(Settings(data_dir=folder)).open()
    return folder


@pytest.fixture(scope="session")
def analysis(demo_folder) -> Analysis:
    return Library(Settings(data_dir=demo_folder)).analysis


@pytest.fixture(scope="session")
def client(demo_folder):
    """For requests that only read."""
    return create_app(Library(Settings(data_dir=demo_folder))).test_client()


@pytest.fixture
def library(demo_folder, tmp_path) -> Library:
    """A private copy of the demo, for tests that change it."""
    folder = tmp_path / "data"
    shutil.copytree(demo_folder, folder)
    return Library(Settings(data_dir=folder))


@pytest.fixture
def own_client(library):
    return create_app(library).test_client()

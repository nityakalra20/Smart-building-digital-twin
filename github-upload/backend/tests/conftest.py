import os
import sys

import pytest

# Let the tests import the modules in the backend folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from dataset_loader import load_dataset  # noqa: E402


@pytest.fixture(scope="session")
def dataset():
    """The real UCI dataset, loaded once for the whole test run."""
    return load_dataset()


@pytest.fixture
def app():
    """App with no background thread: playback only moves when a test asks."""
    return create_app(start_background=False)


@pytest.fixture
def client(app):
    return app.test_client()

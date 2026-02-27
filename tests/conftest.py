import os
import pytest
from app import create_app


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    """Create a Flask test application with isolated temp directories."""
    upload_dir = tmp_path_factory.mktemp("uploads")
    output_dir = tmp_path_factory.mktemp("outputs")

    os.environ["UPLOAD_DIR"] = str(upload_dir)
    os.environ["OUTPUT_DIR"] = str(output_dir)

    test_app = create_app()
    test_app.config.update(
        TESTING=True,
        UPLOAD_DIR=str(upload_dir),
        OUTPUT_DIR=str(output_dir),
    )
    return test_app


@pytest.fixture()
def client(app):
    return app.test_client()

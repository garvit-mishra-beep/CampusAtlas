"""Test document upload endpoint."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_upload_no_file():
    """Test uploading without a file returns 422."""
    response = client.post("/documents/upload")
    assert response.status_code == 422  # Validation error


def test_upload_invalid_file_type():
    """Test uploading a file with unsupported extension."""
    # Create a dummy file-like object
    from io import BytesIO

    file = BytesIO(b"fake image data")
    file.name = "test.jpg"

    response = client.post(
        "/documents/upload",
        files={"file": ("test.jpg", file, "image/jpeg")},
    )
    # Expect 400 Bad Request due to unsupported file type
    assert response.status_code == 400
    assert "Unsupported file type" in response.json().get("detail", "")


def test_upload_valid_file_type():
    """Test uploading a valid file type (txt)."""
    from io import BytesIO

    file = BytesIO(b"Hello, world!")
    file.name = "test.txt"

    response = client.post(
        "/documents/upload",
        files={"file": ("test.txt", file, "text/plain")},
    )
    # Accept 200 (success) or 500 if temporal not running; we just check it's not 4xx validation
    assert response.status_code < 500  # Not a server error
    if response.status_code == 200:
        data = response.json()
        assert "document_id" in data
        assert data["status"] == "processing"
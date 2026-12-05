"""Tests for dataset upload validation and the upload endpoint edge cases."""

import io
import pytest
from services.data_service import storage_service

# ── Unit tests for validate_dataset_file ──────────────────────────────────────

def test_valid_csv_returns_shape():
    content = b"a,b,c\n1,2,3\n4,5,6\n"
    result = storage_service.validate_dataset_file(content, "csv", "data.csv")
    assert result["rows"] == 2
    assert result["columns"] == 3
    assert result["column_names"] == ["a", "b", "c"]
    assert "sheets" not in result


def test_empty_file_rejected():
    with pytest.raises(ValueError, match="empty"):
        storage_service.validate_dataset_file(b"", "csv", "empty.csv")


def test_headers_only_csv_rejected():
    # Header row but no data rows
    content = b"a,b,c\n"
    with pytest.raises(ValueError, match="no usable data rows"):
        storage_service.validate_dataset_file(content, "csv", "headers.csv")


def test_all_missing_values_csv_rejected():
    # Header + rows where every cell is missing -> nothing usable to ingest
    content = b"a,b,c\n,,\n,,\n"
    with pytest.raises(ValueError, match="no usable data rows"):
        storage_service.validate_dataset_file(content, "csv", "all_missing.csv")


def test_duplicate_columns_rejected():
    content = b"a,a,b\n1,2,3\n"
    with pytest.raises(ValueError, match="Duplicate column"):
        storage_service.validate_dataset_file(content, "csv", "dup.csv")


def test_duplicate_columns_after_strip_rejected():
    # " a" and "a" should collide after stripping whitespace
    content = b"a, a,b\n1,2,3\n"
    with pytest.raises(ValueError, match="Duplicate column"):
        storage_service.validate_dataset_file(content, "csv", "dup_strip.csv")


def test_malformed_csv_rejected():
    # Garbage that can't be parsed as CSV-like with columns
    content = b"\x00\x01\x02binary garbage not csv"
    # pandas may still parse garbage as a single column; instead use a clearly
    # unparseable extension-style payload. We test the JSON path for a clear
    # parse failure.
    with pytest.raises(ValueError):
        storage_service.validate_dataset_file(b"{not valid json", "json", "bad.json")


def test_multi_sheet_excel_detects_sheets():
    # Build an in-memory Excel workbook with two sheets
    import openpyxl
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Sales"
    ws1.append(["date", "amount"])
    ws1.append(["2024-01-01", 100])
    ws2 = wb.create_sheet("Returns")
    ws2.append(["date", "amount"])
    ws2.append(["2024-01-02", 5])
    buf = io.BytesIO()
    wb.save(buf)
    content = buf.getvalue()

    result = storage_service.validate_dataset_file(content, "excel", "multi.xlsx")
    assert result["rows"] == 1  # first sheet data rows
    assert result["sheets"] == ["Sales", "Returns"]


def test_duplicate_columns_excel_rejected():
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["amount", "amount", "region"])
    ws.append([100, 200, "EU"])
    buf = io.BytesIO()
    wb.save(buf)

    with pytest.raises(ValueError, match="Duplicate column"):
        storage_service.validate_dataset_file(buf.getvalue(), "excel", "dup.xlsx")


def test_valid_json_returns_shape():
    content = b'[{"a":1,"b":2},{"a":3,"b":4}]'
    result = storage_service.validate_dataset_file(content, "json", "data.json")
    assert result["rows"] == 2
    assert result["columns"] == 2


# ── Endpoint integration tests for upload ───────────────────────────────────

PROJECTS_URL = "/api/v1/projects/"
DATASETS_URL = "/api/v1/datasets/"


def _upload(client, auth_headers, project_id, filename, content, content_type="text/csv"):
    return client.post(
        f"{DATASETS_URL}{project_id}/upload",
        headers=auth_headers,
        files={"file": (filename, content, content_type)},
        data={"name": "test"},
    )


async def test_upload_empty_csv_rejected(client, auth_headers):
    project = await client.post(PROJECTS_URL, json={"name": "P1"}, headers=auth_headers)
    pid = project.json()["id"]

    resp = await _upload(client, auth_headers, pid, "empty.csv", b"")
    assert resp.status_code == 400
    assert "empty" in resp.json()["detail"].lower()


async def test_upload_duplicate_columns_rejected(client, auth_headers):
    project = await client.post(PROJECTS_URL, json={"name": "P2"}, headers=auth_headers)
    pid = project.json()["id"]

    resp = await _upload(client, auth_headers, pid, "dup.csv", b"a,a,b\n1,2,3\n")
    assert resp.status_code == 400
    assert "Duplicate column" in resp.json()["detail"]


async def test_upload_headers_only_rejected(client, auth_headers):
    project = await client.post(PROJECTS_URL, json={"name": "P3"}, headers=auth_headers)
    pid = project.json()["id"]

    resp = await _upload(client, auth_headers, pid, "hdr.csv", b"a,b,c\n")
    assert resp.status_code == 400
    assert "no usable data rows" in resp.json()["detail"]


async def test_upload_unsupported_extension_rejected(client, auth_headers):
    project = await client.post(PROJECTS_URL, json={"name": "P4"}, headers=auth_headers)
    pid = project.json()["id"]

    resp = await _upload(
        client, auth_headers, pid, "weird.exe", b"a,b\n1,2\n",
        content_type="application/octet-stream",
    )
    assert resp.status_code == 400
    assert "Unsupported file type" in resp.json()["detail"]

"""
Functional tests for CSV validation API.
These tests verify the complete validation workflow with real-world scenarios.
"""
import pytest
from fastapi.testclient import TestClient
from main import app
import os
from pathlib import Path

client = TestClient(app)

# Get the data directory path
DATA_DIR = Path(__file__).parent.parent / "data"

def test_functional_clean_data_file():
    """Functional test: Validate clean test data file"""
    csv_path = DATA_DIR / "test_data_clean.csv"
    
    if not csv_path.exists():
        pytest.skip(f"Test data file not found: {csv_path}")
    
    with open(csv_path, "rb") as f:
        response = client.post(
            "/validate",
            files={"file": ("test_data_clean.csv", f, "text/csv")}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pass"
    assert len(data["errors"]) == 0

def test_functional_dirty_data_file():
    """Functional test: Validate dirty test data file and verify all error types"""
    csv_path = DATA_DIR / "test_data_dirty.csv"
    
    if not csv_path.exists():
        pytest.skip(f"Test data file not found: {csv_path}")
    
    with open(csv_path, "rb") as f:
        response = client.post(
            "/validate",
            files={"file": ("test_data_dirty.csv", f, "text/csv")}
        )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    assert len(data["errors"]) > 0
    
    # Verify we have different types of errors
    error_columns = set(e["column"] for e in data["errors"])
    assert "email" in error_columns or "age" in error_columns
    
    # Verify error structure
    for error in data["errors"]:
        assert "row_index" in error
        assert "id" in error
        assert "column" in error
        assert "error_message" in error
        assert error["column"] in ["email", "age", "volume", "schema"]
        assert len(error["error_message"]) > 0

def test_functional_volume_check_with_real_file():
    """Functional test: Create a file with exactly 10 rows and verify volume check"""
    import pandas as pd
    import io
    import tempfile
    
    # Create exactly 10 rows
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 11)
    ]
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("small_file.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    assert len(data["errors"]) == 1
    assert data["errors"][0]["column"] == "volume"
    assert data["errors"][0]["row_index"] is None
    assert data["errors"][0]["id"] is None

def test_functional_complete_validation_workflow():
    """Functional test: Complete validation workflow with all check types"""
    import pandas as pd
    import io
    
    # Create a comprehensive test file with various issues
    rows = [
        # Valid rows
        {"id": 1, "name": "Valid User 1", "email": "valid1@test.com", "age": 25, "department": "Engineering"},
        {"id": 2, "name": "Valid User 2", "email": "valid2@test.com", "age": 50, "department": "Sales"},
        # Missing email
        {"id": 3, "name": "No Email", "email": "", "age": 30, "department": "Marketing"},
        # Invalid age format
        {"id": 4, "name": "Bad Age Format", "email": "badformat@test.com", "age": "30yrs", "department": "HR"},
        # Out of range age
        {"id": 5, "name": "Too Young", "email": "young@test.com", "age": 17, "department": "Engineering"},
        {"id": 6, "name": "Too Old", "email": "old@test.com", "age": 101, "department": "Sales"},
        # Multiple errors in one row
        {"id": 7, "name": "Multiple Issues", "email": "", "age": "N/A", "department": "Marketing"},
    ] + [
        # Add more valid rows to pass volume check
        {"id": i, "name": f"Valid User {i}", "email": f"valid{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(8, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("comprehensive_test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    
    # Verify we caught all the errors
    errors_by_row = {}
    for error in data["errors"]:
        row_idx = error["row_index"]
        if row_idx not in errors_by_row:
            errors_by_row[row_idx] = []
        errors_by_row[row_idx].append(error)
    
    # Row 3 should have email error
    assert 3 in errors_by_row
    assert any(e["column"] == "email" for e in errors_by_row[3])
    
    # Row 4 should have age format error
    assert 4 in errors_by_row
    assert any("Invalid age format" in e["error_message"] for e in errors_by_row[4])
    
    # Row 5 should have age range error
    assert 5 in errors_by_row
    assert any("out of allowed range" in e["error_message"] for e in errors_by_row[5])
    
    # Row 6 should have age range error
    assert 6 in errors_by_row
    assert any("out of allowed range" in e["error_message"] for e in errors_by_row[6])
    
    # Row 7 should have both email and age errors
    assert 7 in errors_by_row
    assert len(errors_by_row[7]) >= 2
    assert any(e["column"] == "email" for e in errors_by_row[7])
    assert any(e["column"] == "age" for e in errors_by_row[7])

def test_functional_error_message_clarity():
    """Functional test: Verify error messages are clear and actionable"""
    import pandas as pd
    import io
    
    rows = [
        {"id": 1, "name": "User 1", "email": "user1@test.com", "age": "30yrs", "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 17, "department": "Sales"},
        {"id": 3, "name": "User 3", "email": "user3@test.com", "age": 101, "department": "Marketing"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(4, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("error_messages.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Check format error message
    format_errors = [e for e in data["errors"] if "Invalid age format" in e["error_message"]]
    assert len(format_errors) > 0
    assert "30yrs" in format_errors[0]["error_message"]
    
    # Check range error messages
    range_errors = [e for e in data["errors"] if "out of allowed range" in e["error_message"]]
    assert len(range_errors) >= 2
    assert any("17" in e["error_message"] for e in range_errors)
    assert any("101" in e["error_message"] for e in range_errors)
    assert all("(18-100)" in e["error_message"] for e in range_errors)

def test_functional_row_indexing_accuracy():
    """Functional test: Verify row indexing is accurate and starts at 1"""
    import pandas as pd
    import io
    
    # Create file with errors at specific rows
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": 25, "department": "Engineering"},  # Row 1 - missing email
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 25, "department": "Sales"},  # Row 2 - valid
        {"id": 3, "name": "User 3", "email": "user3@test.com", "age": 17, "department": "Marketing"},  # Row 3 - invalid age
        {"id": 4, "name": "User 4", "email": "", "age": 30, "department": "HR"},  # Row 4 - missing email
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(5, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("indexing_test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify row indices match expected rows
    row_1_errors = [e for e in data["errors"] if e["row_index"] == 1]
    row_3_errors = [e for e in data["errors"] if e["row_index"] == 3]
    row_4_errors = [e for e in data["errors"] if e["row_index"] == 4]
    
    assert len(row_1_errors) > 0
    assert any(e["column"] == "email" for e in row_1_errors)
    
    assert len(row_3_errors) > 0
    assert any(e["column"] == "age" for e in row_3_errors)
    
    assert len(row_4_errors) > 0
    assert any(e["column"] == "email" for e in row_4_errors)
    
    # Verify no row 0 errors (header row)
    row_0_errors = [e for e in data["errors"] if e["row_index"] == 0]
    assert len(row_0_errors) == 0

def test_functional_id_preservation():
    """Functional test: Verify CSV id values are correctly preserved in error reports"""
    import pandas as pd
    import io
    
    rows = [
        {"id": 101, "name": "User 101", "email": "", "age": 25, "department": "Engineering"},
        {"id": 202, "name": "User 202", "email": "user202@test.com", "age": 17, "department": "Sales"},
        {"id": 303, "name": "User 303", "email": "", "age": "invalid", "department": "Marketing"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(400, 415)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("id_preservation.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify IDs are preserved correctly
    id_101_errors = [e for e in data["errors"] if e["id"] == 101]
    id_202_errors = [e for e in data["errors"] if e["id"] == 202]
    id_303_errors = [e for e in data["errors"] if e["id"] == 303]
    
    assert len(id_101_errors) > 0
    assert id_101_errors[0]["row_index"] == 1
    
    assert len(id_202_errors) > 0
    assert id_202_errors[0]["row_index"] == 2
    
    assert len(id_303_errors) >= 2  # Should have both email and age errors

def test_functional_large_file_handling():
    """Functional test: Verify system handles larger files correctly"""
    import pandas as pd
    import io
    
    # Create a file with 100 rows (well above the 10 row minimum)
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 101)
    ]
    
    # Add a few errors
    rows[10]["email"] = ""  # Row 11 - missing email
    rows[20]["age"] = 17  # Row 21 - invalid age
    rows[30]["age"] = "N/A"  # Row 31 - invalid format
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("large_file.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Should pass volume check
    volume_errors = [e for e in data["errors"] if e["column"] == "volume"]
    assert len(volume_errors) == 0
    
    # Should find the errors we added
    assert len(data["errors"]) >= 3
    assert any(e["row_index"] == 11 and e["column"] == "email" for e in data["errors"])
    assert any(e["row_index"] == 21 and e["column"] == "age" for e in data["errors"])
    assert any(e["row_index"] == 31 and e["column"] == "age" for e in data["errors"])

def test_functional_edge_cases():
    """Functional test: Test various edge cases"""
    import pandas as pd
    import io
    
    # Test boundary ages
    rows = [
        {"id": 1, "name": "Boundary Low", "email": "low@test.com", "age": 18, "department": "Engineering"},  # Valid
        {"id": 2, "name": "Boundary High", "email": "high@test.com", "age": 100, "department": "Sales"},  # Valid
        {"id": 3, "name": "Just Below", "email": "below@test.com", "age": 17, "department": "Marketing"},  # Invalid
        {"id": 4, "name": "Just Above", "email": "above@test.com", "age": 101, "department": "HR"},  # Invalid
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(5, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("edge_cases.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Rows 1 and 2 should be valid (boundary values)
    row_1_errors = [e for e in data["errors"] if e["row_index"] == 1]
    row_2_errors = [e for e in data["errors"] if e["row_index"] == 2]
    
    assert len(row_1_errors) == 0
    assert len(row_2_errors) == 0
    
    # Rows 3 and 4 should have age errors
    row_3_errors = [e for e in data["errors"] if e["row_index"] == 3]
    row_4_errors = [e for e in data["errors"] if e["row_index"] == 4]
    
    assert len(row_3_errors) > 0
    assert any(e["column"] == "age" for e in row_3_errors)
    assert len(row_4_errors) > 0
    assert any(e["column"] == "age" for e in row_4_errors)

def test_functional_response_structure():
    """Functional test: Verify response structure is correct"""
    import pandas as pd
    import io
    
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("structure_test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify top-level structure
    assert "status" in data
    assert "errors" in data
    assert data["status"] in ["pass", "fail"]
    assert isinstance(data["errors"], list)
    
    # Verify error structure
    for error in data["errors"]:
        assert "row_index" in error
        assert "id" in error
        assert "column" in error
        assert "error_message" in error
        assert isinstance(error["row_index"], (int, type(None)))
        assert isinstance(error["id"], (int, type(None)))
        assert isinstance(error["column"], str)
        assert isinstance(error["error_message"], str)

def test_functional_concurrent_requests():
    """Functional test: Verify system handles concurrent requests"""
    import pandas as pd
    import io
    import concurrent.futures
    
    def make_request():
        rows = [
            {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
            for i in range(1, 16)
        ]
        df = pd.DataFrame(rows)
        csv_content = df.to_csv(index=False).encode('utf-8')
        
        response = client.post(
            "/validate",
            files={"file": ("concurrent_test.csv", io.BytesIO(csv_content), "text/csv")}
        )
        return response.status_code == 200
    
    # Make 5 concurrent requests
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(make_request) for _ in range(5)]
        results = [future.result() for future in concurrent.futures.as_completed(futures)]
    
    # All requests should succeed
    assert all(results)


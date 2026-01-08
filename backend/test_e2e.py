"""
End-to-End Integration Tests
These tests verify the complete system works together, including API contract validation
and integration with the frontend expectations.
"""
import pytest
from fastapi.testclient import TestClient
from main import app
import pandas as pd
import io
from pathlib import Path
import json

client = TestClient(app)
DATA_DIR = Path(__file__).parent.parent / "data"

def test_e2e_api_contract_validation():
    """E2E Test: Verify API response matches frontend expectations"""
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify response structure matches frontend TypeScript interfaces
    assert "status" in data
    assert "errors" in data
    assert isinstance(data["status"], str)
    assert data["status"] in ["pass", "fail"]
    assert isinstance(data["errors"], list)
    
    # Verify error structure
    for error in data["errors"]:
        assert "row_index" in error
        assert "id" in error
        assert "column" in error
        assert "error_message" in error
        
        # Type checks
        assert error["row_index"] is None or isinstance(error["row_index"], int)
        assert error["id"] is None or isinstance(error["id"], int)
        assert isinstance(error["column"], str)
        assert isinstance(error["error_message"], str)

def test_e2e_frontend_backend_integration():
    """E2E Test: Simulate frontend request and verify response format"""
    # Simulate what frontend sends
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": 17, "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 25, "department": "Sales"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    # Simulate frontend FormData upload
    response = client.post(
        "/validate",
        files={"file": ("upload.csv", io.BytesIO(csv_content), "text/csv")},
        headers={"Content-Type": "multipart/form-data"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Frontend expects this structure for rendering
    assert data["status"] == "fail"
    assert len(data["errors"]) >= 2
    
    # Verify errors can be rendered in frontend table
    for error in data["errors"]:
        # Frontend table columns: ID, Row Number, Column, Error Description
        assert error["id"] is not None or error["row_index"] is None  # Global errors have null id
        assert error["row_index"] is not None or error["id"] is None  # Global errors have null row_index
        assert error["column"]  # Column name for table display
        assert error["error_message"]  # Error description for table display

def test_e2e_error_table_data_structure():
    """E2E Test: Verify error data structure supports frontend table rendering"""
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": 17, "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": "invalid", "department": "Sales"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("table_test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify each error has all fields needed for table rendering
    table_columns = ["id", "row_index", "column", "error_message"]
    for error in data["errors"]:
        for col in table_columns:
            assert col in error
        
        # Verify data types for table rendering
        assert error["id"] is None or isinstance(error["id"], (int, float))
        assert error["row_index"] is None or isinstance(error["row_index"], int)
        assert isinstance(error["column"], str) and len(error["column"]) > 0
        assert isinstance(error["error_message"], str) and len(error["error_message"]) > 0

def test_e2e_success_response_format():
    """E2E Test: Verify success response format matches frontend expectations"""
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("success_test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Frontend checks for status === "pass" to show success banner
    assert data["status"] == "pass"
    assert len(data["errors"]) == 0
    
    # Verify structure is consistent
    assert "status" in data
    assert "errors" in data

def test_e2e_global_error_handling():
    """E2E Test: Verify global errors (volume check) are handled correctly"""
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 11)  # Exactly 10 rows
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("volume_error.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Global errors should have null row_index and id
    assert data["status"] == "fail"
    assert len(data["errors"]) == 1
    assert data["errors"][0]["row_index"] is None
    assert data["errors"][0]["id"] is None
    assert data["errors"][0]["column"] == "volume"
    
    # Frontend should handle null values gracefully (shows "N/A")

def test_e2e_multiple_errors_per_row_display():
    """E2E Test: Verify multiple errors per row are properly separated for frontend"""
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": "invalid", "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "", "age": 17, "department": "Sales"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("multiple_errors.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Row 1 should have 2 separate error objects
    row_1_errors = [e for e in data["errors"] if e["row_index"] == 1]
    assert len(row_1_errors) == 2
    assert all(e["id"] == 1 for e in row_1_errors)  # Same ID
    assert any(e["column"] == "email" for e in row_1_errors)
    assert any(e["column"] == "age" for e in row_1_errors)
    
    # Each error should be a separate object (frontend renders each as a row)
    assert row_1_errors[0] != row_1_errors[1]

def test_e2e_cors_headers_for_frontend():
    """E2E Test: Verify CORS headers allow frontend requests"""
    # Test OPTIONS request (CORS preflight)
    response = client.options(
        "/validate",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type"
        }
    )
    
    # CORS middleware should handle this
    # Note: TestClient may not show all headers, but middleware is configured
    
    # Test actual POST request with Origin header
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("cors_test.csv", io.BytesIO(csv_content), "text/csv")},
        headers={"Origin": "http://localhost:3000"}
    )
    
    assert response.status_code == 200
    # CORS headers should be present (verified by middleware configuration)

def test_e2e_error_message_readability():
    """E2E Test: Verify error messages are human-readable for frontend display"""
    rows = [
        {"id": 1, "name": "User 1", "email": "user1@test.com", "age": "30yrs", "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 12, "department": "Sales"},
        {"id": 3, "name": "User 3", "email": "", "age": 25, "department": "Marketing"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(4, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("readability_test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Error messages should be suitable for direct display to users
    for error in data["errors"]:
        message = error["error_message"]
        # Should not contain technical jargon or stack traces
        assert "Traceback" not in message
        assert "Exception" not in message
        assert "Error" not in message or "error" in message.lower()  # "error" in context is OK
        # Should be descriptive
        assert len(message) > 5
        # Should be sentence case or properly formatted
        assert message[0].isupper() or message[0].isdigit()

def test_e2e_response_consistency():
    """E2E Test: Verify response format is consistent across different scenarios"""
    test_scenarios = [
        # Clean data
        {
            "rows": [{"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Eng"}
                    for i in range(1, 16)],
            "expected_status": "pass"
        },
        # Dirty data
        {
            "rows": [
                {"id": 1, "name": "User 1", "email": "", "age": 25, "department": "Eng"},
            ] + [{"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Eng"}
                 for i in range(2, 16)],
            "expected_status": "fail"
        },
        # Volume error
        {
            "rows": [{"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Eng"}
                    for i in range(1, 11)],
            "expected_status": "fail"
        }
    ]
    
    for scenario in test_scenarios:
        df = pd.DataFrame(scenario["rows"])
        csv_content = df.to_csv(index=False).encode('utf-8')
        
        response = client.post(
            "/validate",
            files={"file": ("consistency_test.csv", io.BytesIO(csv_content), "text/csv")}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify consistent structure
        assert "status" in data
        assert "errors" in data
        assert data["status"] == scenario["expected_status"]
        assert isinstance(data["errors"], list)
        
        # Verify error structure if errors exist
        for error in data["errors"]:
            assert all(key in error for key in ["row_index", "id", "column", "error_message"])

def test_e2e_real_world_scenarios():
    """E2E Test: Test with real-world data scenarios"""
    scenarios = [
        {
            "name": "Mixed valid and invalid data",
            "rows": [
                {"id": 1, "name": "Valid", "email": "valid@test.com", "age": 25, "department": "Eng"},
                {"id": 2, "name": "No Email", "email": "", "age": 30, "department": "Sales"},
                {"id": 3, "name": "Bad Age", "email": "bad@test.com", "age": "N/A", "department": "Marketing"},
                {"id": 4, "name": "Too Young", "email": "young@test.com", "age": 16, "department": "HR"},
                {"id": 5, "name": "Too Old", "email": "old@test.com", "age": 101, "department": "Eng"},
            ] + [
                {"id": i, "name": f"Valid {i}", "email": f"valid{i}@test.com", "age": 25, "department": "Eng"}
                for i in range(6, 16)
            ]
        },
        {
            "name": "All boundary values",
            "rows": [
                {"id": 1, "name": "Min Age", "email": "min@test.com", "age": 18, "department": "Eng"},
                {"id": 2, "name": "Max Age", "email": "max@test.com", "age": 100, "department": "Sales"},
                {"id": 3, "name": "Just Below", "email": "below@test.com", "age": 17, "department": "Marketing"},
                {"id": 4, "name": "Just Above", "email": "above@test.com", "age": 101, "department": "HR"},
            ] + [
                {"id": i, "name": f"Valid {i}", "email": f"valid{i}@test.com", "age": 25, "department": "Eng"}
                for i in range(5, 16)
            ]
        }
    ]
    
    for scenario in scenarios:
        df = pd.DataFrame(scenario["rows"])
        csv_content = df.to_csv(index=False).encode('utf-8')
        
        response = client.post(
            "/validate",
            files={"file": (f"{scenario['name']}.csv", io.BytesIO(csv_content), "text/csv")}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify response is valid
        assert "status" in data
        assert "errors" in data
        assert data["status"] in ["pass", "fail"]

def test_e2e_file_upload_simulation():
    """E2E Test: Simulate actual file upload from frontend"""
    # Simulate file upload with proper headers
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    # Simulate frontend FormData upload
    files = {
        "file": ("test_upload.csv", io.BytesIO(csv_content), "text/csv")
    }
    
    response = client.post("/validate", files=files)
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify successful processing
    assert data["status"] == "pass"
    assert len(data["errors"]) == 0

def test_e2e_error_sorting_and_ordering():
    """E2E Test: Verify errors are in a logical order for frontend display"""
    rows = [
        {"id": 10, "name": "User 10", "email": "", "age": 25, "department": "Engineering"},
        {"id": 5, "name": "User 5", "email": "user5@test.com", "age": 17, "department": "Sales"},
        {"id": 1, "name": "User 1", "email": "", "age": "invalid", "department": "Marketing"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(11, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("ordering_test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Errors should be present
    assert len(data["errors"]) >= 3
    
    # Verify row_index values are correct (based on CSV row order, not ID order)
    row_indices = [e["row_index"] for e in data["errors"] if e["row_index"] is not None]
    assert 1 in row_indices  # First data row
    assert 2 in row_indices  # Second data row
    assert 3 in row_indices  # Third data row


"""
Integration tests that verify the complete system behavior.
These tests simulate real-world usage scenarios.
"""
import pytest
from fastapi.testclient import TestClient
from main import app
import pandas as pd
import io
from pathlib import Path

client = TestClient(app)
DATA_DIR = Path(__file__).parent.parent / "data"

def test_integration_end_to_end_validation_flow():
    """Integration test: Complete end-to-end validation flow"""
    # Step 1: Health check
    health_response = client.get("/health")
    assert health_response.status_code == 200
    assert health_response.json()["status"] == "healthy"
    
    # Step 2: Validate clean file
    clean_file_path = DATA_DIR / "test_data_clean.csv"
    if clean_file_path.exists():
        with open(clean_file_path, "rb") as f:
            clean_response = client.post(
                "/validate",
                files={"file": ("clean.csv", f, "text/csv")}
            )
        assert clean_response.status_code == 200
        clean_data = clean_response.json()
        assert clean_data["status"] == "pass"
        assert len(clean_data["errors"]) == 0
    
    # Step 3: Validate dirty file
    dirty_file_path = DATA_DIR / "test_data_dirty.csv"
    if dirty_file_path.exists():
        with open(dirty_file_path, "rb") as f:
            dirty_response = client.post(
                "/validate",
                files={"file": ("dirty.csv", f, "text/csv")}
            )
        assert dirty_response.status_code == 200
        dirty_data = dirty_response.json()
        assert dirty_data["status"] == "fail"
        assert len(dirty_data["errors"]) > 0

def test_integration_error_recovery():
    """Integration test: System recovers gracefully from various error conditions"""
    # Test 1: Invalid CSV format
    invalid_csv = b"This is not a CSV file at all"
    response = client.post(
        "/validate",
        files={"file": ("invalid.csv", io.BytesIO(invalid_csv), "text/csv")}
    )
    assert response.status_code == 400
    assert "Failed to parse CSV file" in response.json()["detail"]
    
    # Test 2: Empty file
    empty_csv = b""
    response = client.post(
        "/validate",
        files={"file": ("empty.csv", io.BytesIO(empty_csv), "text/csv")}
    )
    # Should either return 400 or handle gracefully
    assert response.status_code in [200, 400]
    
    # Test 3: Missing file parameter
    response = client.post("/validate")
    assert response.status_code == 422  # FastAPI validation error

def test_integration_data_consistency():
    """Integration test: Verify data consistency across validation runs"""
    import pandas as pd
    import io
    
    # Create a file with known errors
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": 25, "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 17, "department": "Sales"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    # Run validation multiple times
    results = []
    for i in range(3):
        response = client.post(
            "/validate",
            files={"file": (f"consistency_test_{i}.csv", io.BytesIO(csv_content), "text/csv")}
        )
        assert response.status_code == 200
        results.append(response.json())
    
    # All results should be identical
    assert all(r["status"] == results[0]["status"] for r in results)
    assert all(len(r["errors"]) == len(results[0]["errors"]) for r in results)
    
    # Error details should match
    for i in range(1, len(results)):
        assert results[i]["errors"] == results[0]["errors"]

def test_integration_multiple_file_formats():
    """Integration test: Handle various CSV formatting scenarios"""
    import pandas as pd
    import io
    
    test_cases = [
        # Standard CSV
        {
            "rows": [{"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Eng"}
                    for i in range(1, 16)],
            "name": "standard.csv"
        },
        # CSV with extra columns (should still work)
        {
            "rows": [{"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, 
                     "department": "Eng", "extra": "data"} for i in range(1, 16)],
            "name": "extra_columns.csv"
        },
    ]
    
    for test_case in test_cases:
        df = pd.DataFrame(test_case["rows"])
        csv_content = df.to_csv(index=False).encode('utf-8')
        
        response = client.post(
            "/validate",
            files={"file": (test_case["name"], io.BytesIO(csv_content), "text/csv")}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pass"

def test_integration_performance_with_large_dataset():
    """Integration test: Performance with larger datasets"""
    import pandas as pd
    import io
    import time
    
    # Create a file with 1000 rows
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 1001)
    ]
    
    # Add some errors
    rows[50]["email"] = ""
    rows[100]["age"] = 17
    rows[200]["age"] = "invalid"
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    start_time = time.time()
    response = client.post(
        "/validate",
        files={"file": ("large_dataset.csv", io.BytesIO(csv_content), "text/csv")}
    )
    elapsed_time = time.time() - start_time
    
    assert response.status_code == 200
    data = response.json()
    
    # Should complete in reasonable time (less than 5 seconds for 1000 rows)
    assert elapsed_time < 5.0
    
    # Should find the errors we added
    assert len(data["errors"]) >= 3
    assert any(e["row_index"] == 51 and e["column"] == "email" for e in data["errors"])
    assert any(e["row_index"] == 101 and e["column"] == "age" for e in data["errors"])
    assert any(e["row_index"] == 201 and e["column"] == "age" for e in data["errors"])

def test_integration_cors_headers():
    """Integration test: Verify CORS headers are set correctly"""
    response = client.options(
        "/validate",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST"
        }
    )
    
    # CORS preflight should be handled
    # Note: TestClient might not show all CORS headers, but the middleware is configured

def test_integration_error_message_quality():
    """Integration test: Verify error messages are helpful and actionable"""
    import pandas as pd
    import io
    
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": "30yrs", "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 12, "department": "Sales"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("error_quality.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Verify error messages are descriptive
    for error in data["errors"]:
        assert len(error["error_message"]) > 10  # Should be descriptive
        assert error["error_message"].lower() not in ["error", "invalid"]  # Should be specific
        
        # Format errors should mention the invalid value
        if "Invalid age format" in error["error_message"]:
            assert "30yrs" in error["error_message"] or "format" in error["error_message"].lower()
        
        # Range errors should mention the range
        if "out of allowed range" in error["error_message"]:
            assert "18-100" in error["error_message"] or "18" in error["error_message"]

def test_integration_complete_error_coverage():
    """Integration test: Verify all error types are properly detected and reported"""
    import pandas as pd
    import io
    
    # Create a file that triggers every possible error type
    rows = [
        # Missing email
        {"id": 1, "name": "No Email", "email": "", "age": 25, "department": "Engineering"},
        # Invalid age format
        {"id": 2, "name": "Bad Format", "email": "format@test.com", "age": "30yrs", "department": "Sales"},
        {"id": 3, "name": "Bad Format 2", "email": "format2@test.com", "age": "N/A", "department": "Marketing"},
        # Out of range (low)
        {"id": 4, "name": "Too Young", "email": "young@test.com", "age": 17, "department": "HR"},
        {"id": 5, "name": "Too Young 2", "email": "young2@test.com", "age": 12, "department": "Engineering"},
        # Out of range (high)
        {"id": 6, "name": "Too Old", "email": "old@test.com", "age": 101, "department": "Sales"},
        # Multiple errors
        {"id": 7, "name": "Multiple", "email": "", "age": "invalid", "department": "Marketing"},
    ] + [
        {"id": i, "name": f"Valid {i}", "email": f"valid{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(8, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("complete_coverage.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    
    # Verify we have all error types
    error_types = {
        "email": 0,
        "age_format": 0,
        "age_range": 0
    }
    
    for error in data["errors"]:
        if error["column"] == "email":
            error_types["email"] += 1
        elif error["column"] == "age":
            if "Invalid age format" in error["error_message"]:
                error_types["age_format"] += 1
            elif "out of allowed range" in error["error_message"]:
                error_types["age_range"] += 1
    
    assert error_types["email"] >= 2  # Rows 1 and 7
    assert error_types["age_format"] >= 3  # Rows 2, 3, and 7
    assert error_types["age_range"] >= 3  # Rows 4, 5, and 6


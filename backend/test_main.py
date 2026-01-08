import pytest
from fastapi.testclient import TestClient
from main import app
import io
import pandas as pd

client = TestClient(app)

def create_csv_string(rows: list) -> bytes:
    """Helper to create CSV content from list of rows"""
    df = pd.DataFrame(rows)
    return df.to_csv(index=False).encode('utf-8')

def test_health_check():
    """Test health check endpoint"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}

def test_validate_clean_data():
    """Test validation with clean data (15 rows, all valid)"""
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25 + i, "department": "Engineering"}
        for i in range(101, 116)
    ]
    csv_content = create_csv_string(rows)
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pass"
    assert len(data["errors"]) == 0

def test_validate_volume_check_fails():
    """Test volume check fails when <= 10 rows"""
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 11)  # Exactly 10 rows
    ]
    csv_content = create_csv_string(rows)
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    assert len(data["errors"]) == 1
    assert data["errors"][0]["column"] == "volume"
    assert data["errors"][0]["row_index"] is None
    assert data["errors"][0]["id"] is None

def test_validate_missing_email():
    """Test completeness check for missing emails"""
    rows = [
        {"id": 1, "name": "User 1", "email": "user1@test.com", "age": 25, "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "", "age": 30, "department": "Sales"},  # Empty email
        {"id": 3, "name": "User 3", "email": pd.NA, "age": 35, "department": "Marketing"},  # NA email
        {"id": 4, "name": "User 4", "email": "user4@test.com", "age": 40, "department": "HR"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(5, 16)  # Add more rows to pass volume check
    ]
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    # Should have 2 email errors (row 2 and row 3)
    email_errors = [e for e in data["errors"] if e["column"] == "email"]
    assert len(email_errors) == 2
    assert email_errors[0]["row_index"] == 2
    assert email_errors[0]["id"] == 2
    assert email_errors[1]["row_index"] == 3
    assert email_errors[1]["id"] == 3

def test_validate_age_invalid_format():
    """Test age validation with invalid formats"""
    rows = [
        {"id": 1, "name": "User 1", "email": "user1@test.com", "age": "30yrs", "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": "unknown", "department": "Sales"},
        {"id": 3, "name": "User 3", "email": "user3@test.com", "age": "N/A", "department": "Marketing"},
        {"id": 4, "name": "User 4", "email": "user4@test.com", "age": "approx 24", "department": "HR"},
        {"id": 5, "name": "User 5", "email": "user5@test.com", "age": "TBA", "department": "Engineering"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(6, 16)  # Add more rows to pass volume check
    ]
    csv_content = create_csv_string(rows)
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    # Should have 5 age format errors
    age_errors = [e for e in data["errors"] if e["column"] == "age" and "Invalid age format" in e["error_message"]]
    assert len(age_errors) == 5

def test_validate_age_out_of_range():
    """Test age validation with out of range values"""
    rows = [
        {"id": 1, "name": "User 1", "email": "user1@test.com", "age": 17, "department": "Engineering"},  # Below range
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 12, "department": "Sales"},  # Below range
        {"id": 3, "name": "User 3", "email": "user3@test.com", "age": 101, "department": "Marketing"},  # Above range
        {"id": 4, "name": "User 4", "email": "user4@test.com", "age": 18, "department": "HR"},  # Valid (boundary)
        {"id": 5, "name": "User 5", "email": "user5@test.com", "age": 100, "department": "Engineering"},  # Valid (boundary)
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(6, 16)  # Add more rows to pass volume check
    ]
    csv_content = create_csv_string(rows)
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    # Should have 3 out of range errors
    range_errors = [e for e in data["errors"] if e["column"] == "age" and "out of allowed range" in e["error_message"]]
    assert len(range_errors) == 3
    assert all("out of allowed range" in e["error_message"] for e in range_errors)

def test_validate_age_missing():
    """Test age validation with missing/null values"""
    rows = [
        {"id": 1, "name": "User 1", "email": "user1@test.com", "age": pd.NA, "department": "Engineering"},
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": pd.NA, "department": "Sales"},
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)  # Add more rows to pass volume check
    ]
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    # Should have 2 age missing errors
    age_errors = [e for e in data["errors"] if e["column"] == "age" and "missing or null" in e["error_message"]]
    assert len(age_errors) == 2

def test_validate_multiple_errors_per_row():
    """Test that a single row can have multiple errors"""
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": 17, "department": "Engineering"},  # Missing email + out of range age
        {"id": 2, "name": "User 2", "email": pd.NA, "age": "invalid", "department": "Sales"},  # Missing email + invalid age format
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)  # Add more rows to pass volume check
    ]
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    # Row 1 should have 2 errors (email + age)
    row1_errors = [e for e in data["errors"] if e["row_index"] == 1]
    assert len(row1_errors) == 2
    # Row 2 should have 2 errors (email + age)
    row2_errors = [e for e in data["errors"] if e["row_index"] == 2]
    assert len(row2_errors) == 2

def test_validate_missing_required_columns():
    """Test validation with missing required columns"""
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "department": "Engineering"}
        for i in range(1, 16)  # Missing 'age' column
    ]
    csv_content = create_csv_string(rows)
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    assert len(data["errors"]) == 1
    assert data["errors"][0]["column"] == "schema"
    assert "Missing required columns" in data["errors"][0]["error_message"]
    assert data["errors"][0]["row_index"] is None
    assert data["errors"][0]["id"] is None

def test_validate_invalid_csv():
    """Test validation with invalid CSV file"""
    invalid_content = b"This is not a valid CSV file"
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(invalid_content), "text/csv")}
    )
    
    assert response.status_code == 400
    assert "Failed to parse CSV file" in response.json()["detail"]

def test_validate_age_boundary_values():
    """Test age validation with boundary values (18 and 100)"""
    rows = [
        {"id": 1, "name": "User 1", "email": "user1@test.com", "age": 18, "department": "Engineering"},  # Lower boundary
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 100, "department": "Sales"},  # Upper boundary
        {"id": 3, "name": "User 3", "email": "user3@test.com", "age": 50, "department": "Marketing"},  # Middle value
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(4, 16)  # Add more rows to pass volume check
    ]
    csv_content = create_csv_string(rows)
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "pass"
    assert len(data["errors"]) == 0

def test_validate_row_indexing():
    """Test that row_index starts at 1 (not 0)"""
    rows = [
        {"id": 1, "name": "User 1", "email": "", "age": 25, "department": "Engineering"},  # Row 1 - missing email
        {"id": 2, "name": "User 2", "email": "user2@test.com", "age": 17, "department": "Sales"},  # Row 2 - invalid age
    ] + [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(3, 16)  # Add more rows to pass volume check
    ]
    csv_content = create_csv_string(rows)
    
    response = client.post(
        "/validate",
        files={"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "fail"
    # Check that row_index starts at 1
    row_indices = [e["row_index"] for e in data["errors"]]
    assert 1 in row_indices
    assert 2 in row_indices
    assert 0 not in row_indices  # Should not have row 0


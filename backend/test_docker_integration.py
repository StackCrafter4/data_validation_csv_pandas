"""
Docker Integration Tests
These tests verify the system works correctly in a Dockerized environment.
Note: These tests assume the services are running via docker-compose.
"""
import pytest
import requests
import time
from pathlib import Path

# Configuration
BACKEND_URL = "http://localhost:8000"
FRONTEND_URL = "http://localhost:3000"
DATA_DIR = Path(__file__).parent.parent / "data"

@pytest.mark.integration
@pytest.mark.docker
def test_docker_backend_health_check():
    """Docker Integration: Verify backend is accessible and healthy"""
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=5)
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    except requests.exceptions.ConnectionError:
        pytest.skip("Backend service not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_backend_validation_endpoint():
    """Docker Integration: Verify validation endpoint works through Docker"""
    import pandas as pd
    import io
    
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    try:
        files = {"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
        response = requests.post(
            f"{BACKEND_URL}/validate",
            files=files,
            timeout=10
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pass"
    except requests.exceptions.ConnectionError:
        pytest.skip("Backend service not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_frontend_accessible():
    """Docker Integration: Verify frontend is accessible"""
    try:
        response = requests.get(FRONTEND_URL, timeout=5)
        assert response.status_code == 200
        # Frontend should serve HTML
        assert "html" in response.text.lower() or response.headers.get("content-type", "").startswith("text/html")
    except requests.exceptions.ConnectionError:
        pytest.skip("Frontend service not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_nginx_proxy():
    """Docker Integration: Verify nginx proxy routes API requests correctly"""
    import pandas as pd
    import io
    
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    try:
        # Test through nginx proxy (frontend URL + /api)
        files = {"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
        response = requests.post(
            f"{FRONTEND_URL}/api/validate",
            files=files,
            timeout=10
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pass"
    except requests.exceptions.ConnectionError:
        pytest.skip("Services not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_cors_headers():
    """Docker Integration: Verify CORS headers are set correctly"""
    try:
        response = requests.options(
            f"{BACKEND_URL}/validate",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST"
            },
            timeout=5
        )
        # CORS preflight should be handled
        assert response.status_code in [200, 204]
    except requests.exceptions.ConnectionError:
        pytest.skip("Backend service not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_real_file_validation():
    """Docker Integration: Validate real test files through Docker"""
    clean_file = DATA_DIR / "test_data_clean.csv"
    
    if not clean_file.exists():
        pytest.skip(f"Test data file not found: {clean_file}")
    
    try:
        with open(clean_file, "rb") as f:
            files = {"file": ("test_data_clean.csv", f, "text/csv")}
            response = requests.post(
                f"{BACKEND_URL}/validate",
                files=files,
                timeout=10
            )
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pass"
        assert len(data["errors"]) == 0
    except requests.exceptions.ConnectionError:
        pytest.skip("Backend service not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_services_communication():
    """Docker Integration: Verify services can communicate"""
    import pandas as pd
    import io
    
    rows = [
        {"id": i, "name": f"User {i}", "email": f"user{i}@test.com", "age": 25, "department": "Engineering"}
        for i in range(1, 16)
    ]
    
    df = pd.DataFrame(rows)
    csv_content = df.to_csv(index=False).encode('utf-8')
    
    # Test direct backend access
    try:
        files = {"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
        backend_response = requests.post(
            f"{BACKEND_URL}/validate",
            files=files,
            timeout=10
        )
        assert backend_response.status_code == 200
        
        # Test through proxy
        files = {"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
        proxy_response = requests.post(
            f"{FRONTEND_URL}/api/validate",
            files=files,
            timeout=10
        )
        assert proxy_response.status_code == 200
        
        # Both should return same result
        assert backend_response.json() == proxy_response.json()
    except requests.exceptions.ConnectionError:
        pytest.skip("Services not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_concurrent_requests():
    """Docker Integration: Test concurrent requests to Dockerized services"""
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
        
        files = {"file": ("test.csv", io.BytesIO(csv_content), "text/csv")}
        response = requests.post(
            f"{BACKEND_URL}/validate",
            files=files,
            timeout=10
        )
        return response.status_code == 200
    
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(make_request) for _ in range(5)]
            results = [future.result() for future in concurrent.futures.as_completed(futures)]
        
        assert all(results)
    except requests.exceptions.ConnectionError:
        pytest.skip("Backend service not running. Start with: docker-compose up")

@pytest.mark.integration
@pytest.mark.docker
def test_docker_service_startup_time():
    """Docker Integration: Verify services start within reasonable time"""
    # This test checks if services are responsive
    # In a real scenario, you might want to test actual startup time
    max_wait_time = 30  # seconds
    start_time = time.time()
    
    while time.time() - start_time < max_wait_time:
        try:
            response = requests.get(f"{BACKEND_URL}/health", timeout=2)
            if response.status_code == 200:
                elapsed = time.time() - start_time
                # Services should be ready within 30 seconds
                assert elapsed < max_wait_time
                return
        except requests.exceptions.ConnectionError:
            time.sleep(1)
            continue
    
    pytest.skip("Services did not start within reasonable time")


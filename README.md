# CSV Data Validation Engine

A full-stack application for validating CSV files with data quality checks. Built with FastAPI (backend) and React + TypeScript (frontend), fully containerized with Docker.

## Features

- **Volume Check**: Validates that the CSV contains more than 10 data rows
- **Completeness Check**: Ensures email column has no missing or empty values
- **Validity Check**: Validates age column contains integers between 18-100, with clear error messages for invalid formats vs. out-of-range values
- **Robust Error Handling**: Safely handles dirty data without crashing
- **User-Friendly Interface**: Clean UI for file upload and error visualization

## Architecture

### Frontend-Backend Communication

**Design Choice: Nginx Reverse Proxy**

The frontend communicates with the backend through an **nginx reverse proxy**. Here's the reasoning:

1. **Same-Origin Requests**: By proxying API requests through nginx (`/api` → `backend:8000`), the browser sees all requests as same-origin, eliminating CORS complexity in the browser.

2. **Production-Ready**: This pattern is standard in production deployments where a reverse proxy handles routing, load balancing, and security.

3. **Docker Network Isolation**: The frontend container doesn't need to know the backend's internal Docker service name. Nginx handles the internal routing.

4. **Flexibility**: The backend CORS middleware is still configured as a fallback, allowing direct API access if needed (e.g., for testing or external integrations).

**Implementation Details:**
- Frontend makes requests to `/api/validate`
- Nginx (in frontend container) proxies `/api/*` to `http://backend:8000/*`
- Backend is also exposed on `localhost:8000` for direct access if needed
- Environment variable `REACT_APP_API_URL` can override the API base URL (defaults to `/api`)

### Alternative Approaches Considered

1. **Direct Service Name**: Frontend calling `http://backend:8000` directly - **Rejected** because browsers can't resolve Docker service names.

2. **Environment Variable with Host Port**: Frontend calling `http://localhost:8000` - **Rejected** because it couples the frontend to the host's port mapping and doesn't work well in production.

3. **Relative URLs**: Using relative paths - **Similar to chosen approach**, but the nginx proxy provides more control and is more scalable.

## Project Structure

```
.
├── backend/
│   ├── main.py              # FastAPI application
│   ├── requirements.txt     # Python dependencies
│   └── Dockerfile           # Backend container definition
├── frontend/
│   ├── src/
│   │   ├── App.tsx          # Main React component
│   │   ├── App.css          # Component styles
│   │   ├── index.tsx        # React entry point
│   │   └── index.css        # Global styles
│   ├── public/
│   │   └── index.html       # HTML template
│   ├── package.json         # Node dependencies
│   ├── tsconfig.json        # TypeScript configuration
│   ├── Dockerfile           # Frontend container definition
│   └── nginx.conf           # Nginx reverse proxy configuration
├── data/
│   ├── test_data_clean.csv  # Valid test dataset (15 rows)
│   └── test_data_dirty.csv  # Dataset with validation errors
├── docker-compose.yml       # Orchestration configuration
└── README.md                # This file
```

## Validation Rules

### Required Columns
- `id`: Unique identifier for each row
- `email`: Email address (must not be empty)
- `age`: Age value (must be integer between 18-100)

### Validation Checks

#### Check A: Volume Check (Global)
- **Rule**: File must contain more than 10 data rows
- **Row Numbering**: Header is row 0, first data row is row 1
- **Failure**: Returns single global error, skips all other checks

#### Check B: Completeness Check (Email Column)
- **Rule**: Email column must not be empty or null
- **Failure**: Generates error record for each row with missing email
- **Error Fields**: `row_index` (starting from 1), `id` (from CSV)

#### Check C: Validity Check (Age Column)
- **Rule**: Age must be a valid integer between 18-100 (inclusive)
- **Failure Types**:
  1. **Invalid Format**: Non-numeric values (e.g., "30yrs", "unknown", "N/A", "approx 24", "TBA")
     - Error message indicates invalid format
  2. **Out of Range**: Integers outside 18-100 (e.g., 17, 12, 101)
     - Error message specifies value is out of range
- **Error Fields**: `row_index` (starting from 1), `id` (from CSV)

### Multiple Errors Per Row
A single row can fail multiple checks. Each failure produces a separate error object with the same `id` and `row_index`.

## Response Format

```json
{
  "status": "pass" | "fail",
  "errors": [
    {
      "row_index": <int or null>,
      "id": <int or null>,
      "column": "<column name>",
      "error_message": "<description>"
    }
  ]
}
```

**Special Cases:**
- Volume check failure: `errors` contains single error with `row_index` and `id` as `null`
- Pass status: `errors` array is empty

## Design Decisions

### Missing Required Columns
If any required column (`id`, `email`, `age`) is missing:
- Returns a global error with `row_index` and `id` as `null`
- Skips all row-level validations
- **Reasoning**: Without required columns, we cannot perform meaningful validation or report errors with proper row references.

### Age Validation Logic
- Attempts to extract integer from string values (handles cases like "30yrs")
- Distinguishes between format errors and range errors for better user feedback
- Uses pandas `isna()` for robust null checking

### Error Handling
- All validation logic is wrapped in try-catch to handle unexpected data gracefully
- Returns HTTP 400 for malformed CSV files
- Returns HTTP 500 for unexpected server errors
- Frontend displays user-friendly error messages for network/API failures

## How to Run

### Prerequisites
- Docker and Docker Compose installed

### Quick Start

1. **Clone the repository** (if applicable)

2. **Build and start services**:
   ```bash
   docker-compose up --build
   ```

3. **Access the application**:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Docs: http://localhost:8000/docs

4. **Test with sample data**:
   - Use files from the `data/` folder:
     - `test_data_clean.csv` - Should pass validation
     - `test_data_dirty.csv` - Contains various validation errors

### Development Mode

To run services separately for development:

**Backend:**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm start
```

## API Endpoints

### POST /validate
Validates a CSV file upload.

**Request:**
- Method: POST
- Content-Type: multipart/form-data
- Body: CSV file (form field: `file`)

**Response:**
- Status: 200 OK
- Body: JSON validation response (see Response Format above)

**Error Responses:**
- 400: Malformed CSV file
- 500: Internal server error

### GET /health
Health check endpoint.

**Response:**
```json
{
  "status": "healthy"
}
```

## Testing

### Running Tests

**Backend Tests:**
```bash
cd backend
pip install -r requirements.txt

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run specific test files
pytest test_main.py              # Unit tests
pytest test_functional.py        # Functional tests
pytest test_integration.py       # Integration tests
pytest test_e2e.py                # End-to-end tests
pytest test_docker_integration.py -m docker  # Docker integration tests (requires services running)

# Run all tests except Docker tests
pytest -m "not docker"

# Run with coverage
pytest --cov=main --cov-report=html

# Run Docker integration tests (requires docker-compose up)
docker-compose up -d
pytest test_docker_integration.py -m docker
```

**Frontend Tests:**
```bash
cd frontend
npm install
npm test
```

Or run tests in watch mode:
```bash
npm test -- --watch
```

### Test Coverage

**Backend Unit Tests (`backend/test_main.py` and `backend/test_validate_age.py`):**
- Health check endpoint
- Volume validation (global check)
- Email completeness validation
- Age format validation (invalid formats)
- Age range validation (out of range values)
- Missing/null value handling
- Multiple errors per row
- Missing required columns
- Invalid CSV handling
- Boundary value testing (18, 100)
- Row indexing verification

**Backend Functional Tests (`backend/test_functional.py`):**
- Real CSV file validation (clean and dirty test files)
- Complete validation workflow with all check types
- Error message clarity and actionability
- Row indexing accuracy
- ID preservation in error reports
- Large file handling (100+ rows)
- Edge cases (boundary values)
- Response structure validation
- Concurrent request handling

**Backend Integration Tests (`backend/test_integration.py`):**
- End-to-end validation flow
- Error recovery and graceful degradation
- Data consistency across multiple runs
- Multiple file format handling
- Performance with large datasets (1000+ rows)
- CORS header verification
- Error message quality
- Complete error type coverage

**End-to-End Tests (`backend/test_e2e.py`):**
- API contract validation (matches frontend TypeScript interfaces)
- Frontend-backend integration simulation
- Error table data structure validation
- Success response format verification
- Global error handling (volume check)
- Multiple errors per row display
- CORS headers for frontend
- Error message readability
- Response consistency across scenarios
- Real-world data scenarios
- File upload simulation
- Error sorting and ordering

**Docker Integration Tests (`backend/test_docker_integration.py`):**
- Backend health check through Docker
- Validation endpoint through Docker
- Frontend accessibility
- Nginx proxy routing
- CORS headers in Docker environment
- Real file validation through Docker
- Service-to-service communication
- Concurrent request handling
- Service startup time verification

**Frontend Tests (`frontend/src/App.test.tsx`):**
- Component rendering
- File upload functionality
- Submit button state management
- Loading states
- Success message display
- Error table rendering
- Network error handling
- API error handling
- FormData submission
- Result clearing on new file selection

### Test Data Files

1. **test_data_clean.csv**: 15 valid rows - should pass all checks
2. **test_data_dirty.csv**: 50 rows with various errors:
   - Missing emails (rows 3, 8, 13, 23, 30, 36, 44)
   - Invalid age formats ("30yrs", "N/A", "unknown", "approx 24", "TBA")
   - Out of range ages (17, 12, 16, 101, 15, 11)

### Manual Testing

1. Upload `test_data_clean.csv` - should show success message
2. Upload `test_data_dirty.csv` - should show error table with multiple validation errors
3. Upload a CSV with < 10 rows - should show volume check error only
4. Upload a CSV missing required columns - should show schema error

## Technologies

- **Backend**: FastAPI, Pandas, Python 3.11
- **Frontend**: React 18, TypeScript, CSS3
- **Infrastructure**: Docker, Docker Compose, Nginx
- **Build Tools**: Uvicorn, Create React App
- **Testing**: Pytest (backend), Jest + React Testing Library (frontend)

## License

This project is provided as-is for evaluation purposes.


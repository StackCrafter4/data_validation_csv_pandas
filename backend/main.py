from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import io
from typing import List, Dict, Any, Optional, Tuple
from pydantic import BaseModel

app = FastAPI(title="CSV Validation API")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://frontend:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Response models
class ErrorDetail(BaseModel):
    row_index: Optional[int]
    id: Optional[int]
    column: str
    error_message: str

class ValidationResponse(BaseModel):
    status: str
    errors: List[ErrorDetail]

def validate_age(age_value: Any) -> Tuple[bool, Optional[str]]:
    """
    Validates age value.
    Returns: (is_valid, error_message)
    """
    if pd.isna(age_value):
        return False, "Age is missing or null"
    
    # Try to convert to string first to handle various formats
    age_str = str(age_value).strip()
    
    # Try to extract integer from string (handles cases like "30yrs")
    try:
        # Try direct conversion
        age_int = int(float(age_str))
    except (ValueError, TypeError):
        # Invalid format
        return False, f"Invalid age format: '{age_str}'"
    
    # Check range
    if age_int < 18 or age_int > 100:
        return False, f"Age {age_int} is out of allowed range (18-100)"
    
    return True, None

@app.post("/validate", response_model=ValidationResponse)
async def validate_csv(file: UploadFile = File(...)):
    """
    Validates a CSV file for data quality issues.
    
    Required columns: id, email, age
    Validations:
    - Volume check: Must have > 10 data rows
    - Completeness: Email must not be empty/null
    - Validity: Age must be integer between 18-100
    """
    errors: List[ErrorDetail] = []
    
    try:
        # Read CSV file
        contents = await file.read()
        
        # Try to parse CSV
        try:
            df = pd.read_csv(io.BytesIO(contents))
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Failed to parse CSV file: {str(e)}"
            )
        
        # Check for required columns
        required_columns = ['id', 'email', 'age']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            # If age is missing, we can't do age validation, but we can still do other checks
            # If id or email is missing, we can't properly report errors
            # For this case, we'll return a global error
            errors.append(ErrorDetail(
                row_index=None,
                id=None,
                column="schema",
                error_message=f"Missing required columns: {', '.join(missing_columns)}"
            ))
            return ValidationResponse(status="fail", errors=errors)
        
        # Check A: Volume Check (Global)
        # Row numbers: header is row 0, first data row is row 1
        # We need more than 10 data rows, so df should have > 10 rows
        num_data_rows = len(df)
        
        if num_data_rows <= 10:
            errors.append(ErrorDetail(
                row_index=None,
                id=None,
                column="volume",
                error_message=f"File contains {num_data_rows} data rows, but must contain more than 10"
            ))
            return ValidationResponse(status="fail", errors=errors)
        
        # Check B: Completeness Check (Email Column)
        # Check for missing/empty emails
        for idx, row in df.iterrows():
            row_index = idx + 1  # Row numbers start at 1 for first data row
            row_id = row.get('id')
            
            email_value = row.get('email')
            if pd.isna(email_value) or (isinstance(email_value, str) and email_value.strip() == ''):
                errors.append(ErrorDetail(
                    row_index=row_index,
                    id=int(row_id) if pd.notna(row_id) else None,
                    column="email",
                    error_message="Email is missing or empty"
                ))
        
        # Check C: Validity Check (Age Column)
        for idx, row in df.iterrows():
            row_index = idx + 1  # Row numbers start at 1 for first data row
            row_id = row.get('id')
            
            age_value = row.get('age')
            is_valid, error_msg = validate_age(age_value)
            
            if not is_valid:
                errors.append(ErrorDetail(
                    row_index=row_index,
                    id=int(row_id) if pd.notna(row_id) else None,
                    column="age",
                    error_message=error_msg
                ))
        
        # Determine status
        status = "pass" if len(errors) == 0 else "fail"
        
        return ValidationResponse(status=status, errors=errors)
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


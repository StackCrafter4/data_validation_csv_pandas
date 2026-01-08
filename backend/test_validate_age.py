import pytest
from main import validate_age
import pandas as pd

def test_validate_age_valid():
    """Test valid age values"""
    assert validate_age(18) == (True, None)
    assert validate_age(50) == (True, None)
    assert validate_age(100) == (True, None)
    assert validate_age(25) == (True, None)

def test_validate_age_out_of_range_low():
    """Test age values below 18"""
    is_valid, error_msg = validate_age(17)
    assert is_valid == False
    assert "out of allowed range" in error_msg
    assert "17" in error_msg

    is_valid, error_msg = validate_age(12)
    assert is_valid == False
    assert "out of allowed range" in error_msg

def test_validate_age_out_of_range_high():
    """Test age values above 100"""
    is_valid, error_msg = validate_age(101)
    assert is_valid == False
    assert "out of allowed range" in error_msg
    assert "101" in error_msg

def test_validate_age_invalid_format():
    """Test invalid age formats"""
    test_cases = [
        "30yrs",
        "unknown",
        "N/A",
        "approx 24",
        "TBA",
        "not a number",
        "abc123"
    ]
    
    for age_value in test_cases:
        is_valid, error_msg = validate_age(age_value)
        assert is_valid == False
        assert "Invalid age format" in error_msg
        assert age_value in error_msg or age_value.replace(" ", "") in error_msg

def test_validate_age_missing():
    """Test missing/null age values"""
    is_valid, error_msg = validate_age(None)
    assert is_valid == False
    assert "missing or null" in error_msg

    is_valid, error_msg = validate_age(pd.NA)
    assert is_valid == False
    assert "missing or null" in error_msg

def test_validate_age_numeric_string():
    """Test that numeric strings are converted correctly"""
    assert validate_age("25") == (True, None)
    assert validate_age("18") == (True, None)
    assert validate_age("100") == (True, None)
    
    # Should still fail for out of range
    is_valid, error_msg = validate_age("17")
    assert is_valid == False
    assert "out of allowed range" in error_msg

def test_validate_age_float_conversion():
    """Test that float values are converted to int"""
    assert validate_age(25.0) == (True, None)
    assert validate_age(25.9) == (True, None)  # Should convert to 25
    assert validate_age("25.5") == (True, None)  # Should convert to 25


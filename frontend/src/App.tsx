import React, { useState } from 'react';
import './App.css';

interface ErrorDetail {
  row_index: number | null;
  id: number | null;
  column: string;
  error_message: string;
}

interface ValidationResponse {
  status: string;
  errors: ErrorDetail[];
}

// Using nginx reverse proxy - requests to /api are proxied to backend:8000
const API_BASE_URL = process.env.REACT_APP_API_URL || '/api';

function App() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ValidationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setResult(null);
      setError(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!file) {
      setError('Please select a file');
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);

    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch(`${API_BASE_URL}/validate`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Unknown error' }));
        throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
      }

      const data: ValidationResponse = await response.json();
      setResult(data);
    } catch (err) {
      setError(
        err instanceof Error 
          ? err.message 
          : 'Failed to validate file. Please check your connection and try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="App">
      <div className="container">
        <h1>CSV Data Validator</h1>
        
        <form onSubmit={handleSubmit} className="upload-form">
          <div className="file-input-wrapper">
            <input
              type="file"
              id="csv-file"
              accept=".csv"
              onChange={handleFileChange}
              disabled={loading}
            />
            <label htmlFor="csv-file" className="file-label">
              {file ? file.name : 'Choose CSV file'}
            </label>
          </div>
          
          <button 
            type="submit" 
            disabled={!file || loading}
            className="submit-button"
          >
            {loading ? 'Processing...' : 'Validate'}
          </button>
        </form>

        {loading && (
          <div className="loading">
            <p>Processing your file...</p>
          </div>
        )}

        {error && (
          <div className="error-banner">
            <strong>Error:</strong> {error}
          </div>
        )}

        {result && result.status === 'pass' && (
          <div className="success-banner">
            Validation Successful: Data is clean.
          </div>
        )}

        {result && result.status === 'fail' && result.errors.length > 0 && (
          <div className="results-container">
            <h2>Validation Errors</h2>
            <table className="errors-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Row Number</th>
                  <th>Column</th>
                  <th>Error Description</th>
                </tr>
              </thead>
              <tbody>
                {result.errors.map((err, index) => (
                  <tr key={index}>
                    <td>{err.id !== null ? err.id : 'N/A'}</td>
                    <td>{err.row_index !== null ? err.row_index : 'N/A'}</td>
                    <td>{err.column}</td>
                    <td>{err.error_message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;


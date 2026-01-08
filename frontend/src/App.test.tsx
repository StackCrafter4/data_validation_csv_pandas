import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import '@testing-library/jest-dom';
import App from './App';

// Mock fetch globally
global.fetch = jest.fn();

describe('App Component', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('renders CSV Validator title', () => {
    render(<App />);
    const titleElement = screen.getByText(/CSV Data Validator/i);
    expect(titleElement).toBeInTheDocument();
  });

  test('renders file input and submit button', () => {
    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    expect(fileInput).toBeInTheDocument();
    expect(submitButton).toBeInTheDocument();
    expect(submitButton).toBeDisabled();
  });

  test('enables submit button when file is selected', () => {
    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i) as HTMLInputElement;
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    
    expect(submitButton).not.toBeDisabled();
  });

  test('shows error when submitting without file', async () => {
    render(<App />);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Please select a file/i)).toBeInTheDocument();
    });
  });

  test('displays loading state during validation', async () => {
    (global.fetch as jest.Mock).mockImplementation(() =>
      new Promise(resolve => setTimeout(() => resolve({
        ok: true,
        json: async () => ({ status: 'pass', errors: [] })
      }), 100))
    );

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(submitButton);
    
    expect(screen.getByText(/Processing your file/i)).toBeInTheDocument();
    expect(submitButton).toBeDisabled();
    
    await waitFor(() => {
      expect(screen.queryByText(/Processing your file/i)).not.toBeInTheDocument();
    });
  });

  test('displays success message for valid data', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({
        status: 'pass',
        errors: []
      })
    });

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Validation Successful: Data is clean/i)).toBeInTheDocument();
    });
  });

  test('displays error table for invalid data', async () => {
    const mockErrors = [
      {
        row_index: 1,
        id: 1,
        column: 'email',
        error_message: 'Email is missing or empty'
      },
      {
        row_index: 2,
        id: 2,
        column: 'age',
        error_message: 'Age 17 is out of allowed range (18-100)'
      }
    ];

    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({
        status: 'fail',
        errors: mockErrors
      })
    });

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Validation Errors/i)).toBeInTheDocument();
    });

    // Check table headers
    expect(screen.getByText(/ID/i)).toBeInTheDocument();
    expect(screen.getByText(/Row Number/i)).toBeInTheDocument();
    expect(screen.getByText(/Column/i)).toBeInTheDocument();
    expect(screen.getByText(/Error Description/i)).toBeInTheDocument();

    // Check error rows
    expect(screen.getByText('1')).toBeInTheDocument();
    expect(screen.getByText('Email is missing or empty')).toBeInTheDocument();
    expect(screen.getByText('Age 17 is out of allowed range (18-100)')).toBeInTheDocument();
  });

  test('displays global error (volume check failure)', async () => {
    const mockErrors = [
      {
        row_index: null,
        id: null,
        column: 'volume',
        error_message: 'File contains 10 data rows, but must contain more than 10'
      }
    ];

    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({
        status: 'fail',
        errors: mockErrors
      })
    });

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Validation Errors/i)).toBeInTheDocument();
      expect(screen.getByText(/N\/A/i)).toBeInTheDocument(); // For null row_index and id
      expect(screen.getByText(/File contains 10 data rows/i)).toBeInTheDocument();
    });
  });

  test('displays network error message', async () => {
    (global.fetch as jest.Mock).mockRejectedValue(new Error('Network error'));

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Error:/i)).toBeInTheDocument();
      expect(screen.getByText(/Network error/i)).toBeInTheDocument();
    });
  });

  test('displays API error message for non-200 response', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({
        detail: 'Failed to parse CSV file: Invalid format'
      })
    });

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Error:/i)).toBeInTheDocument();
      expect(screen.getByText(/Failed to parse CSV file/i)).toBeInTheDocument();
    });
  });

  test('clears previous results when new file is selected', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({
        status: 'pass',
        errors: []
      })
    });

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    // First file and validation
    const file1 = new File(['test content'], 'test1.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file1] } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(screen.getByText(/Validation Successful/i)).toBeInTheDocument();
    });

    // Select new file - should clear previous result
    const file2 = new File(['test content'], 'test2.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file2] } });
    
    expect(screen.queryByText(/Validation Successful/i)).not.toBeInTheDocument();
  });

  test('sends correct file in FormData', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({
        status: 'pass',
        errors: []
      })
    });

    render(<App />);
    const fileInput = screen.getByLabelText(/Choose CSV file/i);
    const submitButton = screen.getByRole('button', { name: /Validate/i });
    
    const file = new File(['test content'], 'test.csv', { type: 'text/csv' });
    fireEvent.change(fileInput, { target: { files: [file] } });
    fireEvent.click(submitButton);
    
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalled();
    });

    const fetchCall = (global.fetch as jest.Mock).mock.calls[0];
    expect(fetchCall[0]).toContain('/api/validate');
    expect(fetchCall[1].method).toBe('POST');
  });
});


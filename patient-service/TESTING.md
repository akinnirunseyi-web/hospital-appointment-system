
# Patient Service Testing Guide

## Overview

The Patient Service uses pytest to test its REST API
endpoints and SQLite database interactions.

## Test Framework

- Framework: pytest 9.2.0
- API framework: Flask
- Database: SQLite
- Test client: Flask test_client()
- Test data: Synthetic patient records

## Test Isolation

Tests use pytest's tmp_path fixture to create a
temporary SQLite database.

The production database file (patients.db) is not
used for test data.

## Running Tests

From the patient-service directory:

1. Activate the Python virtual environment.
2. Install dependencies:

   python -m pip install -r requirements.txt

3. Run the automated tests:

   python -m pytest tests/ -v

## Test Coverage

The automated tests cover:

1. Health endpoint
2. Temporary test database
3. Patient registration
4. Patient retrieval by ID
5. Nonexistent patient retrieval
6. Registration with missing required fields
7. Duplicate-email registration
8. Patient information update
9. Nonexistent patient update
10. Update with missing required fields
11. Duplicate-email update
12. Retrieve all patients

## Latest Test Results

- Tests executed: 12
- Passed: 12
- Failed: 0

## External Dependencies

Tests run locally using synthetic data.
No live AWS services are required.

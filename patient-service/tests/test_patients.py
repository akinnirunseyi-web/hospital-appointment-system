
def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "healthy"}


def test_uses_temporary_database(client):
    import database

    assert database.DATABASE.name == "test_patients.db"

    connection = database.get_connection()

    try:
        tables = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='patients'"
        ).fetchall()

        assert len(tables) == 1
    finally:
        connection.close()


def test_register_patient(client):
    patient_data = {
        "name": "Sarah Johnson",
        "email": "sarah.test@example.com",
        "phone": "555-0101"
    }

    response = client.post("/patients", json=patient_data)

    assert response.status_code == 201

    result = response.get_json()

    assert result["message"] == "Patient registered successfully"
    assert result["patient"]["name"] == "Sarah Johnson"
    assert result["patient"]["email"] == "sarah.test@example.com"
    assert result["patient"]["phone"] == "555-0101"
    assert isinstance(result["patient"]["id"], int)


def test_get_patient(client):
    # Register a fictional patient
    patient_data = {
        "name": "John Smith",
        "email": "john.test@example.com",
        "phone": "555-0102"
    }

    registration = client.post("/patients", json=patient_data)

    assert registration.status_code == 201

    patient_id = registration.get_json()["patient"]["id"]

    # Retrieve the patient using the generated ID
    response = client.get(f"/patients/{patient_id}")

    assert response.status_code == 200

    result = response.get_json()

    assert result["patient"]["id"] == patient_id
    assert result["patient"]["name"] == "John Smith"
    assert result["patient"]["email"] == "john.test@example.com"
    assert result["patient"]["phone"] == "555-0102"


def test_get_nonexistent_patient(client):
    response = client.get("/patients/99999")

    assert response.status_code == 404

    result = response.get_json()

    assert result["error"] == "Patient not found"


def test_register_patient_missing_required_field(client):
    patient_data = {
        "name": "Mary Johnson",
        "email": "mary.test@example.com"
        # Phone number is intentionally missing
    }

    response = client.post("/patients", json=patient_data)

    assert response.status_code == 400

    result = response.get_json()

    assert "error" in result


def test_register_patient_duplicate_email(client):
    patient_data = {
        "name": "Sarah Johnson",
        "email": "sarah.duplicate@example.com",
        "phone": "555-0103"
    }

    # Register the first patient
    first_response = client.post("/patients", json=patient_data)

    assert first_response.status_code == 201

    # Attempt to register another patient with the same email
    duplicate_data = {
        "name": "Mary Williams",
        "email": "sarah.duplicate@example.com",
        "phone": "555-0104"
    }

    second_response = client.post("/patients", json=duplicate_data)

    assert second_response.status_code == 409

    result = second_response.get_json()

    assert "error" in result


def test_update_patient(client):
    # Register a patient
    patient_data = {
        "name": "John Smith",
        "email": "john.update@example.com",
        "phone": "555-0105"
    }

    registration = client.post("/patients", json=patient_data)

    assert registration.status_code == 201

    patient_id = registration.get_json()["patient"]["id"]

    # Update the patient's information
    updated_data = {
        "name": "John Williams",
        "email": "john.williams@example.com",
        "phone": "555-0106"
    }

    response = client.put(
        f"/patients/{patient_id}",
        json=updated_data
    )

    assert response.status_code == 200

    result = response.get_json()

    assert result["patient"]["id"] == patient_id
    assert result["patient"]["name"] == "John Williams"
    assert result["patient"]["email"] == "john.williams@example.com"
    assert result["patient"]["phone"] == "555-0106"

    # Verify the updated information was saved
    get_response = client.get(f"/patients/{patient_id}")

    assert get_response.status_code == 200
    assert get_response.get_json()["patient"]["name"] == "John Williams"


def test_update_nonexistent_patient(client):
    updated_data = {
        "name": "Jane Williams",
        "email": "jane.update@example.com",
        "phone": "555-0107"
    }

    response = client.put(
        "/patients/99999",
        json=updated_data
    )

    assert response.status_code == 404

    result = response.get_json()

    assert result["error"] == "Patient not found"


def test_update_patient_missing_required_field(client):
    # Register a patient first
    patient_data = {
        "name": "David Brown",
        "email": "david.brown@example.com",
        "phone": "555-0108"
    }

    registration = client.post("/patients", json=patient_data)

    assert registration.status_code == 201

    patient_id = registration.get_json()["patient"]["id"]

    # Attempt to update without providing a phone number
    updated_data = {
        "name": "David Williams",
        "email": "david.williams@example.com"
    }

    response = client.put(
        f"/patients/{patient_id}",
        json=updated_data
    )

    assert response.status_code == 400

    result = response.get_json()

    assert "error" in result


def test_update_patient_duplicate_email(client):
    # Register the first patient
    first_patient = {
        "name": "Alice Brown",
        "email": "alice@example.com",
        "phone": "555-0109"
    }

    first_response = client.post("/patients", json=first_patient)
    assert first_response.status_code == 201

    # Register the second patient
    second_patient = {
        "name": "Bob Smith",
        "email": "bob@example.com",
        "phone": "555-0110"
    }

    second_response = client.post("/patients", json=second_patient)
    assert second_response.status_code == 201

    second_patient_id = second_response.get_json()["patient"]["id"]

    # Attempt to change Bob's email to Alice's email
    updated_data = {
        "name": "Bob Smith",
        "email": "alice@example.com",
        "phone": "555-0110"
    }

    response = client.put(
        f"/patients/{second_patient_id}",
        json=updated_data
    )

    assert response.status_code == 409

    result = response.get_json()
    assert "error" in result

    # Confirm Bob's original email remains unchanged
    get_response = client.get(f"/patients/{second_patient_id}")

    assert get_response.status_code == 200
    assert get_response.get_json()["patient"]["email"] == "bob@example.com"


def test_get_all_patients(client):
    # Register two patients
    patients = [
        {
            "name": "Alice Johnson",
            "email": "alice.list@example.com",
            "phone": "555-0111"
        },
        {
            "name": "Bob Williams",
            "email": "bob.list@example.com",
            "phone": "555-0112"
        }
    ]

    for patient in patients:
        response = client.post("/patients", json=patient)
        assert response.status_code == 201

    # Retrieve all registered patients
    response = client.get("/patients")

    assert response.status_code == 200

    result = response.get_json()

    assert isinstance(result, list)
    assert len(result) == 2

    emails = {patient["email"] for patient in result}

    assert emails == {
        "alice.list@example.com",
        "bob.list@example.com"
    }

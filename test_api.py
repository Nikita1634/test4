import pytest
import requests
import uuid


BASE_URL = "http://localhost:8000/api"
VALID_KEY = "123132321132132131231212321312"
VALID_USER = "user"
VALID_PASS = "user"


@pytest.fixture
def auth_key():
    response = requests.get(
        f"{BASE_URL}/key",
        params={"username": VALID_USER, "password": VALID_PASS}
    )
    assert response.status_code == 200
    return response.json()["key"]


@pytest.fixture
def test_pet_id(auth_key):
    unique_name = f"TestPet_{uuid.uuid4().hex[:8]}"
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={
            "animal_type": "dog",
            "name": unique_name,
            "age": 3
        },
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 201
    return response.json()["pet_id"]


#  Тесты на получение ключа
def test_get_valid_key():
    response = requests.get(
        f"{BASE_URL}/key",
        params={"username": VALID_USER, "password": VALID_PASS}
    )
    assert response.status_code == 200
    assert "key" in response.json()


def test_get_key_invalid_password():
    response = requests.get(
        f"{BASE_URL}/key",
        params={"username": VALID_USER, "password": "wrong"}
    )
    assert response.status_code == 401
    assert "Invalid username or password" in response.text


def test_get_key_invalid_username():
    response = requests.get(
        f"{BASE_URL}/key",
        params={"username": "wrong", "password": VALID_PASS}
    )
    assert response.status_code == 401


def test_get_key_missing_params():
    response = requests.get(f"{BASE_URL}/key")
    assert response.status_code == 422


# Тесты на создание питомца без фото
def test_create_pet_min_age(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "cat", "name": "MinAge", "age": 0},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 201


def test_create_pet_max_age(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "cat", "name": "MaxAge", "age": 100},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 201


def test_create_pet_negative_age(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "cat", "name": "Negative", "age": -1},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 400


def test_create_pet_age_too_high(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "cat", "name": "TooHigh", "age": 101},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 400


def test_create_pet_min_name_length(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "dog", "name": "A", "age": 5},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 400


def test_create_pet_valid_min_name_length(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "dog", "name": "Ab", "age": 5},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 201


def test_create_pet_max_name_length(auth_key):
    long_name = "A" * 50
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "dog", "name": long_name, "age": 5},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 201


def test_create_pet_name_too_long(auth_key):
    long_name = "A" * 51
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "dog", "name": long_name, "age": 5},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 400


def test_create_pet_invalid_animal_type(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "dragon", "name": "Invalid", "age": 5},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 400


def test_create_pet_missing_name(auth_key):
    response = requests.post(
        f"{BASE_URL}/create_pet_simple",
        params={"animal_type": "dog", "age": 5},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 422


# на создание питомца с фото
def test_create_pet_with_photo(auth_key):
    response = requests.get(
        f"{BASE_URL}/pets",
        params={"filter_type": "my_pets"},
        headers={"auth-key": auth_key}
    )
    if response.status_code == 200:
        for pet in response.json():
            pet_id = pet.get("pet_id") or pet.get("id")
            if pet_id:
                requests.delete(
                    f"{BASE_URL}/pets/{pet_id}",
                    headers={"auth-key": auth_key}
                )

    unique_name = f"PhotoPet_{uuid.uuid4().hex[:8]}"

    fake_jpeg_data = b"\xff\xd8\xff\xe0" + b"0" * 100

    files = {
        "pet_photo": ("test.jpg", fake_jpeg_data, "image/jpeg")
    }
    data = {
        "animal_type": "cat",
        "name": unique_name,
        "age": 3
    }
    response = requests.post(
        f"{BASE_URL}/pets",
        data=data,
        files=files,
        headers={"auth-key": auth_key}
    )

    assert response.status_code == 201
    assert "pet_id" in response.json()


def test_create_pet_with_photo_no_file(auth_key):
    data = {
        "animal_type": "cat",
        "name": "NoPhoto",
        "age": 3
    }
    response = requests.post(
        f"{BASE_URL}/pets",
        data=data,
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 422


# Тесты на получение списка
def test_get_my_pets(auth_key, test_pet_id):
    response = requests.get(
        f"{BASE_URL}/pets",
        params={"filter_type": "my_pets"},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_pets_invalid_auth():
    response = requests.get(
        f"{BASE_URL}/pets",
        headers={"auth-key": "invalid_key"}
    )
    assert response.status_code == 401


# Тесты на удаление питомца
def test_delete_own_pet(auth_key, test_pet_id):
    response = requests.delete(
        f"{BASE_URL}/pets/{test_pet_id}",
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 200
    assert "message" in response.json()


def test_delete_nonexistent_pet(auth_key):
    fake_id = str(uuid.uuid4())
    response = requests.delete(
        f"{BASE_URL}/pets/{fake_id}",
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 404


# Тесты на обновление питомца
def test_update_pet_name(auth_key, test_pet_id):
    response = requests.put(
        f"{BASE_URL}/pets/{test_pet_id}",
        params={"name": "UpdatedName"},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 200
    assert response.json()["name"] == "UpdatedName"


def test_update_pet_invalid_age(auth_key, test_pet_id):
    response = requests.put(
        f"{BASE_URL}/pets/{test_pet_id}",
        params={"age": -5},
        headers={"auth-key": auth_key}
    )
    assert response.status_code == 400

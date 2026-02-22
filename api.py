from fastapi import FastAPI, HTTPException, UploadFile, File, Header, status, Form, Depends
import uuid
import os
import base64
from pathlib import Path
from datetime import datetime
from typing import List, Optional

app = FastAPI()

accounts = {
    "123132321132132131231212321312": {
        "name": "user",
        "code": "user"
    }
}

animals = []

STORAGE = Path("uploads")
STORAGE.mkdir(exist_ok=True)


def check_token(token: str) -> bool:
    return token in accounts


def get_token(key: Optional[str] = Header(None, alias="auth-key")) -> str:
    if not key or not check_token(key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid auth_key"
        )
    return key


@app.get("/api/key", status_code=status.HTTP_200_OK)
def login(username: str, password: str):
    for k, v in accounts.items():
        if v["name"] == username and v["code"] == password:
            return {"key": k}
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid username or password"
    )


@app.get("/api/pets", status_code=status.HTTP_200_OK)
def get_pets(
        auth_key: str = Depends(get_token),
        filter_type: Optional[str] = "my_pets"
):
    result = []
    for a in animals:
        if filter_type == "my_pets" and a["owner"] == auth_key:
            result.append(a)
        elif filter_type != "my_pets":
            result.append(a)
    return result


@app.post("/api/create_pet_simple", status_code=status.HTTP_201_CREATED)
def create_pet(
        animal_type: str,
        name: str,
        age: int,
        auth_key: str = Depends(get_token)
):
    if not animal_type:
        raise HTTPException(400, "Missing animal_type")
    if not name:
        raise HTTPException(400, "Missing name")
    if age < 0:
        raise HTTPException(400, "Age cannot be negative")
    if age > 100:
        raise HTTPException(400, "Age too high")

    types = ["dog", "cat", "bird", "fish", "rabbit", "hamster", "turtle", "parrot", "other"]
    if animal_type.lower() not in types:
        raise HTTPException(400, "Invalid animal type")

    n = name.strip()
    if len(n) < 2:
        raise HTTPException(400, "Name too short")
    if len(n) > 50:
        raise HTTPException(400, "Name too long")

    new = {
        "id": str(uuid.uuid4()),
        "owner": auth_key,
        "type": animal_type.lower(),
        "name": n,
        "age": age,
        "photo": None,
        "created": datetime.now().isoformat(),
        "updated": datetime.now().isoformat()
    }

    animals.append(new)

    return {
        "pet_id": new["id"],
        "user_id": new["owner"],
        "animal_type": new["type"],
        "name": new["name"],
        "age": new["age"],
        "pet_photo": new["photo"],
        "created_at": new["created"],
        "updated_at": new["updated"]
    }


@app.post("/api/pets", status_code=status.HTTP_201_CREATED)
async def create_pet_with_photo(
        animal_type: str = Form(...),
        name: str = Form(...),
        age: int = Form(...),
        pet_photo: UploadFile = File(...),
        auth_key: str = Depends(get_token)
):
    if not animal_type:
        raise HTTPException(400, "Animal type required")
    if not name:
        raise HTTPException(400, "Name required")
    if age < 0:
        raise HTTPException(400, "Age cannot be negative")
    if age > 100:
        raise HTTPException(400, "Age too high")

    types = ["dog", "cat", "bird", "fish", "rabbit", "hamster", "turtle", "parrot", "other"]
    t = animal_type.strip().lower()
    if t not in types:
        raise HTTPException(400, "Invalid animal type")

    n = name.strip()
    if len(n) < 2:
        raise HTTPException(400, "Name too short")
    if len(n) > 50:
        raise HTTPException(400, "Name too long")

    for a in animals:
        if a["owner"] == auth_key and a["name"].lower() == n.lower():
            raise HTTPException(400, "Pet with this name already exists")

    cnt = 0
    for a in animals:
        if a["owner"] == auth_key:
            cnt += 1
    if cnt >= 10:
        raise HTTPException(400, "Too many pets (max 10)")

    photo_path = None
    if pet_photo and pet_photo.filename:
        ext = Path(pet_photo.filename).suffix.lower()
        good_ext = ['.jpg', '.jpeg', '.png', '.gif', '.bmp']
        if ext not in good_ext:
            raise HTTPException(400, "Bad file extension")

        good_mime = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/bmp']
        if pet_photo.content_type not in good_mime:
            raise HTTPException(400, "Bad file type")

        data = await pet_photo.read()
        if len(data) > 5 * 1024 * 1024:
            raise HTTPException(400, "File too big (max 5MB)")

        fname = f"{uuid.uuid4().hex}{ext}"
        path = STORAGE / fname
        with open(path, "wb") as f:
            f.write(data)
        photo_path = str(path)
        await pet_photo.seek(0)

    pid = str(uuid.uuid4())
    now = datetime.now().isoformat()

    new = {
        "id": pid,
        "owner": auth_key,
        "type": t,
        "name": n,
        "age": age,
        "photo": photo_path,
        "created": now,
        "updated": now
    }

    animals.append(new)

    return {
        "pet_id": pid,
        "user_id": auth_key,
        "animal_type": t,
        "name": n,
        "age": age,
        "pet_photo": photo_path,
        "created_at": now
    }


@app.delete("/api/pets/{pet_id}", status_code=200)
def delete_pet(
        pet_id: str,
        auth_key: str = Depends(get_token)
):
    for i in range(len(animals)):
        if animals[i]["id"] == pet_id:
            if animals[i]["owner"] != auth_key:
                raise HTTPException(403, "Permission denied")
            removed = animals.pop(i)
            return {
                "message": "Pet deleted successfully",
                "deleted_pet": {
                    "pet_id": removed["id"],
                    "user_id": removed["owner"],
                    "animal_type": removed["type"],
                    "name": removed["name"],
                    "age": removed["age"],
                    "pet_photo": removed["photo"],
                    "created_at": removed["created"],
                    "updated_at": removed["updated"]
                }
            }
    raise HTTPException(404, "Pet not found")


@app.put("/api/pets/{pet_id}", status_code=200)
def update_pet(
        pet_id: str,
        name: Optional[str] = None,
        age: Optional[int] = None,
        animal_type: Optional[str] = None,
        auth_key: str = Depends(get_token)
):
    for a in animals:
        if a["id"] == pet_id:
            if a["owner"] != auth_key:
                raise HTTPException(403, "Permission denied")

            if name is not None:
                a["name"] = name
            if age is not None:
                if age < 0 or age > 100:
                    raise HTTPException(400, "Invalid age")
                a["age"] = age
            if animal_type is not None:
                a["type"] = animal_type
            a["updated"] = datetime.now().isoformat()

            return {
                "pet_id": a["id"],
                "user_id": a["owner"],
                "animal_type": a["type"],
                "name": a["name"],
                "age": a["age"],
                "pet_photo": a["photo"],
                "created_at": a["created"],
                "updated_at": a["updated"]
            }
    raise HTTPException(404, "Pet not found")


@app.post("/api/pets/set_photo/{pet_id}", status_code=200)
async def set_photo(
        pet_id: str,
        pet_photo: UploadFile = File(...),
        auth_key: str = Depends(get_token)
):
    found = None
    for a in animals:
        if a["id"] == pet_id:
            found = a
            break

    if not found:
        raise HTTPException(404, "Pet not found")

    if found["owner"] != auth_key:
        raise HTTPException(403, "Permission denied")

    good_mime = ['image/jpeg', 'image/jpg', 'image/png']
    good_ext = ['.jpg', '.jpeg', '.png']

    ext = Path(pet_photo.filename).suffix.lower()

    if pet_photo.content_type not in good_mime or ext not in good_ext:
        raise HTTPException(400, "Only JPG/PNG allowed")

    data = await pet_photo.read()
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(400, "File too big (max 10MB)")

    try:
        fname = f"{pet_id}_{uuid.uuid4().hex}{ext}"
        path = STORAGE / fname
        with open(path, "wb") as f:
            f.write(data)

        mime = "image/jpeg" if ext in ['.jpg', '.jpeg'] else "image/png"
        b64 = base64.b64encode(data).decode()
        url = f"data:{mime};base64,{b64}"

        found["photo"] = url
        found["updated"] = datetime.now().isoformat()

        return {
            "id": found["id"],
            "name": found["name"],
            "animal_type": found["type"],
            "age": found["age"],
            "pet_photo": url,
            "user_id": found["owner"],
            "created_at": found["created"]
        }

    except Exception as e:
        raise HTTPException(500, f"Error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
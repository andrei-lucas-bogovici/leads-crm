from fastapi import HTTPException, Header

API_SECRET_KEY = "ugh_secret_2026"

def verifica_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_SECRET_KEY:
        raise HTTPException(status_code=401, detail="Invalid API Key or missing")
    return x_api_key
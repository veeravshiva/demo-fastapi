from fastapi import FastAPI

app = FastAPI(title="FastAPI AWS CI/CD")

@app.get("/")
def home():
    return {
        "message": "FastAPI running on AWS EKS",
        "version": "1.0.0"
    }

@app.get("/health")
def health():
    return {"status": "healthy", "message": "FastAPI is running smoothly on AWS EKS!"}
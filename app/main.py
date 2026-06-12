from fastapi import FastAPI

app = FastAPI(title="AI Document Intelligence")


@app.get("/health")
def health():
    return {"status": "ok"}

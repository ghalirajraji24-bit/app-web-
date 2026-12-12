from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from engine import forecast, portfolio

app=FastAPI(title='MTD Industrial Intelligence',version='4.0')
ROOT=Path(__file__).resolve().parent

@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')

@app.post('/api/forecast')
def predict(payload:dict):
    try:
        return forecast(payload)
    except (KeyError,TypeError,ValueError,OverflowError) as e:
        raise HTTPException(status_code=422,detail=f'Données invalides : {e}') from e

@app.post('/api/portfolio')
def predict_all(payload:dict):
    try:
        return portfolio(payload)
    except (KeyError,TypeError,ValueError,OverflowError) as e:
        raise HTTPException(status_code=422,detail=f'Données invalides : {e}') from e

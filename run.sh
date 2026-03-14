#!/bin/bash
source .venv/bin/activate
uvicorn main:app --port 9090 --reload

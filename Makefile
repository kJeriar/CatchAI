.PHONY: run api clean reset

run:
	streamlit run app.py

api:
	uvicorn api:app --host 0.0.0.0 --port 8000 --reload

clean:
	rm -rf __pycache__ .pytest_cache .streamlit

reset:
	rm -rf vectorstore && mkdir -p vectorstore

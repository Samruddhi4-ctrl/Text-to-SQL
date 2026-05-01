# Text to SQL (Ollama + MySQL)

This project converts natural language into SQL using **Ollama model `llama3.2:1b`**, validates query safety, and executes read-only SQL on your MySQL database.

## Features

- Natural language to SQL using local Ollama
- Automatic MySQL schema introspection
- Safety guard to block non-read-only SQL
- Dry run mode to preview SQL before execution
- Pretty table output in terminal
- Streamlit web UI for interactive usage

## 1) Prerequisites

- Python 3.10+
- MySQL running locally or remotely
- Ollama installed and running

Pull and run the model:

```bash
ollama pull llama3.2:1b
```

## 2) Setup

```bash
pip install -r requirements.txt
```

Copy env file and set your DB values:

```bash
copy .env.example .env
```

Edit `.env`:

- `MYSQL_HOST`
- `MYSQL_PORT`
- `MYSQL_USER`
- `MYSQL_PASSWORD`
- `MYSQL_DATABASE`
- `OLLAMA_MODEL=llama3.2:1b`

## 3) Run

### CLI mode

Dry run (generate SQL only):

```bash
python -m src.main "show top 5 customers by total orders" --dry-run
```

Generate + execute:

```bash
python -m src.main "show top 5 customers by total orders"
```

### Web UI mode (Streamlit)

```bash
streamlit run src/app.py
```

Then open the local URL shown in terminal (usually `http://localhost:8501`).

## Example flow

Input:

`show top 5 customers by total orders`

Output sections:

1. Generated SQL
2. Model explanation
3. Query output table

## Notes

- The app blocks mutating SQL (`INSERT`, `UPDATE`, `DELETE`, etc.).
- If your schema has very similar table names, phrase your input clearly.
- For best output quality with `llama3.2:1b`, keep requests specific and short.

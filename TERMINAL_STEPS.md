# Terminal Steps for CinemaTick

Run these commands from the folder where you want the GitHub project to live.

## 1. Unzip and enter project

```bash
unzip cinematick-final.zip
cd cinematick
```

If your unzip creates a different folder name, rename it:

```bash
mv cinematick-final cinematick 2>/dev/null || true
cd cinematick
```

## 2. Create environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

## 3. Start Neo4j

```bash
docker compose up -d
```

Open Neo4j Browser at `http://localhost:7474`.

Login:

```text
Username: neo4j
Password: change_this_password
```

Paste and run everything inside:

```text
scripts/seed_data.cypher
```

## 4. Run backend

```bash
uvicorn backend.app:app --reload --port 8000
```

Check API health in another terminal:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/events
```

## 5. Run frontend

Open another terminal from the same `cinematick` folder:

```bash
source .venv/bin/activate
streamlit run frontend/app.py
```

## 6. Demo login

```text
Admin: admin@cinematick.com / admin123
User: user@cinematick.com / user123
```

## 7. Push to GitHub

Create an empty GitHub repo named `cinematick`, then run:

```bash
git init
git add .
git commit -m "Complete CinemaTick database design project"
git branch -M main
git remote add origin https://github.com/hrutuja-m/cinematick.git
git push -u origin main
```

Do not commit `.env`. It is already ignored.

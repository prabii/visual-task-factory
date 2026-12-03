# Running on Windows (VS Code)

Open `D:\visual-task-factory` in VS Code, then open a terminal (**Terminal → New Terminal**).

## 1. One-time setup
```powershell
cd D:\visual-task-factory
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
If PowerShell blocks the activate script, run this once, then try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 2. Keys
`.env` already points to your key files in `D:\Oracle` (Google service account + Groq key file).
No secret is copied into this project. Never commit `.env`; it's in `.gitignore`.

## 3. Check the pipeline (no API calls, free)
```powershell
python factory.py generate
python -m pytest -q
python factory.py evaluate --model oracle
python factory.py evaluate --model random --no-image-baseline
python factory.py report
```
Open `output\report.md`. Oracle must be 100%.

## 4. Find which Groq models can see images
```powershell
python factory.py probe --provider groq
```
This lists every model your Groq key can use, sends each one a tiny red test image, and saves the
ones that answer "red" to `output\available_models_groq.json`.

## 5. Small test of every model (30 questions each)
```powershell
python factory.py bench --limit 30
```
This runs every model in `config.yaml` (the Vertex Gemini models plus every Groq vision model from step 4),
then writes `output\report.md` with a **leaderboard**. Answers are saved, so if something fails
(rate limit, network), just run the same command again and it continues where it stopped.

To test one model on its own:
```powershell
python factory.py evaluate --model vertex:gemini-3.5-flash --limit 30
python factory.py evaluate --model groq:MODEL_ID_FROM_PROBE --limit 30
```

## 6. Full benchmark
```powershell
python factory.py bench
```
`gemini-4-argon` is the most expensive. Remove it from `config.yaml` if you want to save credits.

## 7. (Optional) Realistic images with Nano Banana + human review
```powershell
python factory.py realistic --family warehouse --n 10
```
1. Open `output\realistic\review.html` in your browser. It shows the original and the Nano Banana version side by side.
2. In `output\realistic\review.csv`, write `yes` in **approved** only if every item, colour, empty slot and label matches; otherwise write `no`.
3. Then run:
```powershell
python factory.py realistic-accept
python factory.py evaluate --model vertex:gemini-3.5-flash --tasks output\realistic\tasks.jsonl --tag realistic
python factory.py report
```
`output\realistic\review_stats.json` gives the **rejection rate**, i.e. how often Nano Banana broke the layout.
That's a finding for your PPT.

## Where things are
| Path | What |
|---|---|
| `output\images\` | generated images |
| `output\tasks.jsonl` | every question + correct answer + spec |
| `output\generation_stats.json` | how many ambiguous tasks were rejected |
| `output\results\` | each model's raw answers and scores |
| `output\report.md` | leaderboard, accuracy tables, chart |
| `output\realistic\` | Nano Banana images, review page, review stats |
| `samples\` | a small fixed sample for judges |

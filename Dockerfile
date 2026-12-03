FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 MPLCONFIGDIR=/tmp/mpl PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
# DejaVu fonts: the renderers draw labels with them (same look as on the dev machine)
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements-web.txt .
RUN pip install -r requirements-web.txt
COPY . .
# fresh clone (output/ is not committed): build the task bank here. Cloud Run deploys upload output/ already.
RUN [ -f output/tasks.jsonl ] || python factory.py generate
# a quick self-check at build time: the app must import and find its task bank
RUN python -c "import app.server as s; assert len(s.store.tasks) > 0, 'no tasks in output/'; print('tasks', len(s.store.tasks))"
CMD exec uvicorn app.server:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips="*"

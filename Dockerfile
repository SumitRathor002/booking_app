FROM python:3.12-slim

WORKDIR /app

# install uv
RUN pip install --no-cache-dir uv

# copy dependency files
COPY pyproject.toml uv.lock ./

# install dependencies
RUN uv pip install --system -r pyproject.toml

# copy project
COPY . .

EXPOSE 8000

CMD [".venv/bin/python", "manage.py", "runserver", "0.0.0.0:8000"]

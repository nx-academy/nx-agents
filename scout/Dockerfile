FROM python:3.14-slim

# Print logs immediately instead of buffering them.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first: Docker reuses this layer as long as requirements.txt does not change.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY feeds.toml editorial_line.md *.py ./

# Run as a regular user. It only needs to write to the data folder.
RUN useradd --create-home scout && mkdir data && chown scout data
USER scout

CMD ["python", "collect.py"]

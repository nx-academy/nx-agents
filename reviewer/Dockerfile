FROM python:3.14-slim

# Print logs immediately instead of buffering them.
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first: Docker reuses this layer as long as requirements.txt does not change.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The test cases stay out of the image: the agent must never see the expected answers.
COPY sites.toml *.py ./

# Run as a regular user. It only needs to write to the runs folder.
RUN useradd --create-home reviewer && mkdir sheets runs && chown reviewer runs
USER reviewer

CMD ["python", "-m", "unittest"]

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "Flask>=3,<4" "waitress>=3,<4" "Pillow>=11,<13" "requests>=2.32,<3" "websocket-client>=1.8,<2"
WORKDIR /app
RUN mkdir data && chown 10001:10001 data
COPY app.py video.py ./
USER 10001:10001
CMD ["python","app.py"]

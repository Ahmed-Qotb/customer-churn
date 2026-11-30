# Single image for every Python service: Airflow, Spark jobs, API and UI.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64

# Java is here for Spark; procps and curl are for Airflow's health and CLI.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        openjdk-21-jre-headless \
        procps \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/project

COPY requirements-docker.txt /tmp/requirements-docker.txt
RUN pip install -r /tmp/requirements-docker.txt

CMD ["bash"]

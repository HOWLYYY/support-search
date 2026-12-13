FROM python:3.11.11-slim-bookworm

RUN apt-get update \
	&& apt-get install -y --no-install-recommends util-linux \
	&& rm -rf /var/lib/apt/lists/* \
	&& useradd --system --uid 999 --home-dir /app app \
	&& mkdir -p /opt/hf \
	&& chown 999:999 /opt/hf

WORKDIR /app
COPY requirements.txt .
# CPU wheels only. The default PyPI torch build pulls CUDA libraries.
RUN if [ "$(uname -m)" = "aarch64" ]; then \
      pip install --no-cache-dir https://download.pytorch.org/whl/cpu/torch-2.5.1-cp311-cp311-manylinux_2_17_aarch64.manylinux2014_aarch64.whl; \
    else \
      pip install --no-cache-dir torch==2.5.1+cpu --index-url https://download.pytorch.org/whl/cpu; \
    fi \
    && pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY data ./data
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod 755 /entrypoint.sh

ENV PYTHONPATH=/app/src \
	HF_HOME=/opt/hf \
	SENTENCE_TRANSFORMERS_HOME=/opt/hf \
	HF_HUB_CACHE=/opt/hf

ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "support_search.api:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]

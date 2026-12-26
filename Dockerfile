FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 HOME=/app/progress
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils ffmpeg openssh-client git fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir 'numpy>=2,<3' 'Pillow>=11,<14' 'pg8000>=1.31,<2' 'PyMySQL>=1.2.4,<2' 'pymongo>=4.10,<5' 'python-tds>=1.15,<2' 'oracledb>=2.5,<4'
ARG WHISPER=0
RUN case "$WHISPER" in 1) python -m pip install --no-cache-dir faster-whisper==1.2.1 av==15.1.0 ;; 0) : ;; *) exit 1 ;; esac
# auto: the language of each browser. Without STUDY_API_TOKEN the first start makes an access key.
ENV STUDY_LANGUAGE=auto STUDY_AUTO_KEY=1 STUDY_BIND=0.0.0.0
# ssh refuses to run for a user without an account. Its settings live in /app/progress/.ssh
RUN useradd --uid 10001 --home-dir /app/progress --no-create-home --shell /usr/sbin/nologin study
RUN mkdir courses progress inbox link && chown 10001:10001 courses progress link
COPY --chown=10001:10001 core/ core/
COPY --chown=10001:10001 providers/ providers/
COPY --chown=10001:10001 examples/ examples/
USER 10001:10001
EXPOSE 8010
CMD ["python", "core/start.py", "8010"]

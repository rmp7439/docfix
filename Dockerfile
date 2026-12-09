FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /app
COPY pyproject.toml README.md LICENSE constraints-runtime.txt ./
COPY src ./src
RUN pip install --no-cache-dir -c constraints-runtime.txt . && pip check && useradd --create-home --uid 10001 docfix
USER 10001
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn docfix.api:create_app --factory --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --no-access-log"]

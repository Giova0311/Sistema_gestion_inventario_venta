FROM node:22-bookworm-slim AS frontend
WORKDIR /proyecto/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/src ./src
RUN npm run build

FROM python:3.11-slim-bookworm
WORKDIR /proyecto
COPY requirements.txt requirements-demo.txt ./
RUN python -m pip install --no-cache-dir -r requirements-demo.txt
COPY inventario ./inventario
COPY --from=frontend /proyecto/inventario/static/dashboard ./inventario/static/dashboard
ENV HOST=0.0.0.0 PORT=8080 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
USER 10001:10001
CMD ["python", "-m", "inventario.demo_web"]

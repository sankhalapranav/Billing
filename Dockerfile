# Builds the cloud deployment (Render) of the exact same app the desktop
# build and the Android app both talk to -- one FastAPI process serving
# both the API and the built React frontend, same as the desktop build's
# own "one process, one port" design (see app/main.py's FRONTEND_DIST).
#
# Two stages so the final image never needs Node at all, only the static
# files npm run build produces -- Node is a build-time tool here, not a
# runtime dependency.
FROM node:22-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist

EXPOSE 8000
# Render sets $PORT itself; ${PORT:-8000} just keeps `docker run` usable
# directly (e.g. to test this image locally) without having to set it.
CMD ["sh", "-c", "cd backend && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

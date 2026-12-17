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

# Read by app/version.py's get_build_timestamp() -- lets every client
# (Windows, Android, web) show when the running deploy was actually
# built, for an About panel and for noticing a newer deploy has landed.
# Written here (after COPY backend/, before the image is done) so it's
# always the real build time of THIS image, not a cached stale value --
# Render builds this Dockerfile fresh on every deploy, never reusing an
# old image's layers across commits.
RUN date -u +%Y-%m-%dT%H:%M:%SZ > backend/build_timestamp.txt

EXPOSE 8000
# Render sets $PORT itself; ${PORT:-8000} just keeps `docker run` usable
# directly (e.g. to test this image locally) without having to set it.
CMD ["sh", "-c", "cd backend && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

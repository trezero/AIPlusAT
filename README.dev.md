# Local development setup

## 1. Build and Start the Backend

First, build the Docker image for the server and start all the necessary backend services.

```bash
docker build -f Dockerfile -t cvat/server:local .
docker compose -f docker-compose.yml -f docker-compose.dev.yml -f components/serverless/docker-compose.serverless.yml -f docker-compose.local-override.yml up -d
```

## 2. Create a Superuser

Once the containers are running, create a superuser account to be able to log in.

```bash
docker exec -it cvat_server bash -ic 'python3 ~/manage.py createsuperuser'
```
You will be prompted to set a username, email, and password.

## 3. Run UI Locally

Start the UI development server.

```bash
yarn workspace cvat-ui run start
```

The UI will be available at `http://localhost:3000` by default. If this port is in use, you can specify another one:
```bash
CVAT_UI_PORT=3001 yarn workspace cvat-ui run start
```

## Rebuilding After Changes

If you make changes to the server-side code, you'll need to rebuild the Docker image and restart the services.

```bash
docker build -f Dockerfile -t cvat/server:local .
docker compose -f docker-compose.yml -f components/serverless/docker-compose.serverless.yml -f docker-compose.local-override.yml up -d --build cvat_server cvat_worker_annotation
```
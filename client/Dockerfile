# Folio, the web UI: the Vite build, served by nginx on port 80.
# nginx also proxies /api and /health to the API server (see nginx.conf),
# so the browser talks to one origin, exactly like the Vite dev server.
#
#   docker build -t local-llm-rag-client client

FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /src/dist /usr/share/nginx/html
# Where the API server runs; overridable at `docker run`.
ENV SERVER_UPSTREAM=http://server:8000
EXPOSE 80

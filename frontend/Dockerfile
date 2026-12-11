FROM node:20-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

# .env and .env.local are included when they sit beside this Dockerfile.
COPY . .

# Baked into the static files. /api/v1 stays on the same host as the site,
# and nginx forwards it to the API container.
ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=$VITE_API_URL
ENV NEXT_PUBLIC_API_URL=$VITE_API_URL

RUN npm run build

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

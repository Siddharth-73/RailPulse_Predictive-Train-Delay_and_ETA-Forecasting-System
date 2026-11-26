FROM node:22-alpine AS build

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* /app/frontend/
RUN npm ci || npm install
COPY frontend /app/frontend
RUN npm run build

FROM nginx:1.27-alpine

COPY deployment/nginx/default.conf /etc/nginx/conf.d/default.conf
COPY deployment/nginx/production.conf /usr/local/share/nginx/production.conf
COPY deployment/nginx/enable-origin-tls.sh /docker-entrypoint.d/40-enable-origin-tls.sh
RUN chmod +x /docker-entrypoint.d/40-enable-origin-tls.sh
COPY --from=build /app/frontend/dist /usr/share/nginx/html

EXPOSE 80 443

CMD ["nginx", "-g", "daemon off;"]

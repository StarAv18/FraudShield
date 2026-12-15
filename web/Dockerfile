FROM node:24.12.0-bookworm-slim
WORKDIR /app
COPY package*.json .
RUN --mount=type=secret,id=ca,target=/etc/ssl/certs/ca-certificates.crt NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt npm ci --no-audit
COPY app app
COPY next.config.mjs tsconfig.json .
ENV API_URL=http://api:8100 NEXT_TELEMETRY_DISABLED=1
RUN npm run build && cp -r .next/static .next/standalone/.next/static
ENV HOSTNAME=0.0.0.0
CMD ["node",".next/standalone/server.js"]

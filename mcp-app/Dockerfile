## Licensed under the terms of http://www.apache.org/licenses/LICENSE-2.0
# The index-design MCP server. Build after `just mcp-app-kit`, which puts sqlib's kit in kit/.
FROM node:22.22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY src ./src
COPY view ./view
COPY kit/bridge.js kit/base.css ./kit/
USER node
EXPOSE 3000
CMD ["node", "src/server.js"]

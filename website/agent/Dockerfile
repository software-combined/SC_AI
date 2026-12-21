FROM public.ecr.aws/docker/library/node:24-alpine
RUN apk add --no-cache git
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts
COPY prompt.md ./
COPY src ./src
USER node
CMD ["node", "src/main.mjs"]

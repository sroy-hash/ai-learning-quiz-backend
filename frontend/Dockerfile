# ==============================================================================
# TEMPLATE DOCKERFILE - PENDING DEVELOPER INTEGRATION
# ==============================================================================
# This Dockerfile is a multi-stage Next.js production template for the frontend
# team. It depends on application files that developers will add (package.json,
# package-lock.json, next.config.*, and src/ app code with standalone output).
# Do not expect a production Next.js build until those files are committed.
# ==============================================================================

# Stage 1: Install dependencies
FROM node:20-alpine AS deps
RUN apk add --no-cache libc6-compat
WORKDIR /app

# TODO (Developers): Add package.json (and package-lock.json) and uncomment below.
# COPY package.json package-lock.json* ./
# RUN npm ci || npm install

# Stage 2: Build Next.js application
FROM node:20-alpine AS builder
WORKDIR /app

# TODO (Developers): Uncomment once dependencies and Next.js app source exist.
# COPY --from=deps /app/node_modules ./node_modules
# COPY . .
# ENV NEXT_TELEMETRY_DISABLED=1
# RUN npm run build

# Stage 3: Minimal non-root runtime
FROM node:20-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

RUN addgroup --system --gid 1001 nodejs \
    && adduser --system --uid 1001 nextjs

COPY public ./public
# TODO (Developers): Uncomment standalone build artifacts once Next.js app is added.
# COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
# COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs

EXPOSE 3000

# TODO (Developers): Replace placeholder CMD once Next.js standalone server exists.
# CMD ["node", "server.js"]
CMD ["node", "--version"]

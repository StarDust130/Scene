#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
for cmd in git node npm uv; do
  command -v "$cmd" >/dev/null || { echo "Missing prerequisite: $cmd" >&2; exit 1; }
done
node -e 'const [major, minor] = process.versions.node.split(".").map(Number); if (major < 22 || (major === 22 && minor < 12)) { console.error("Use Node.js 22.12+ (24 LTS recommended)"); process.exit(1) }'
if [ ! -d .git ]; then git init -b main; fi
if [ -f package-lock.json ] && node -e 'const p=require("./apps/web/package.json"); const r=require("./package.json"); process.exit(p.dependencies?.react && p.devDependencies?.["@playwright/test"] && r.devDependencies?.concurrently ? 0 : 1)'; then
  npm ci
else
  npm install --save-dev --save-exact --workspaces=false concurrently
  npm install -w @scene/web --save-exact react react-dom react-router-dom @tanstack/react-query react-hook-form @hookform/resolvers zod motion lucide-react clsx tailwind-merge class-variance-authority
  npm install -w @scene/web --save-dev --save-exact vite @vitejs/plugin-react typescript @types/node @types/react @types/react-dom tailwindcss @tailwindcss/vite eslint@9 @eslint/js@9 typescript-eslint eslint-plugin-react-hooks eslint-plugin-react-refresh globals prettier vitest @testing-library/react @testing-library/jest-dom jsdom @playwright/test
fi
uv python install 3.12
(cd apps/api && if [ -f uv.lock ]; then uv sync --locked; else uv sync; fi)
[ -f apps/api/.env ] || cp apps/api/.env.example apps/api/.env
[ -f apps/web/.env ] || cp apps/web/.env.example apps/web/.env
printf '\nSetup complete. Run docker compose up -d --wait db, then npm run check and npm run dev.\n'

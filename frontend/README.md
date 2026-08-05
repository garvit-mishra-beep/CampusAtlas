# CampusAtlas — Frontend

Next.js 15 (App Router) + TypeScript + Tailwind CSS v4. **Phase 1 foundation**:
a placeholder homepage and the project scaffolding only — no product UI yet.

## Requirements

- Node.js 20+ (22+ recommended)

## Setup & run

```bash
npm install
npm run dev            # http://localhost:3000
```

`NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000`) points the app at
the backend API.

## Scripts

| Script              | Purpose                       |
| ------------------- | ----------------------------- |
| `npm run dev`       | Dev server                    |
| `npm run build`     | Production build (standalone) |
| `npm run start`     | Serve the production build    |
| `npm run lint`      | ESLint (next/core-web-vitals) |
| `npm run typecheck` | `tsc --noEmit`                |
| `npm run format`    | Prettier write                |

## Structure

```
app/         App Router routes + layout (placeholder homepage)
components/   Reusable UI components (empty in Phase 1)
hooks/        React hooks (empty in Phase 1)
lib/          Client utilities (API base URL)
public/       Static assets
```

# Patron web app

React 19, Vite, Ant Design and React Query, in JavaScript. Setup is in the
[root README](../README.md#first-time-setup).

```powershell
npm ci
npm run dev                          # http://localhost:5173
npm run lint ; npm run format:check ; npm run build ; npm run test:run
```

- `src/features/<feature>/`: pages, components, hooks, api, lib, and an
  `index.js` with what other features may import
  ([STANDARDS.md §2.5](../docs/STANDARDS.md#25-anatomy-of-a-frontend-feature))
- `src/shared/`: what two or more features use
- `src/app/`: routes, layouts, providers
- `src/config/theme.js`: every colour, font and size

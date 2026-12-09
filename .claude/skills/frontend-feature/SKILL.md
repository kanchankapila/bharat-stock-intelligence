---
name: frontend-feature
description: Build or modify a frontend feature in the mounted v1 React application, preserving real producer contracts and verifying the actual route without simulated stock data.
---

# Frontend feature

Work only on the requested feature. A component change is not shipped unless the active route renders it.

## Establish the surface and contract

1. Read CLAUDE.md, CONTEXT.md, AGENTS.md and the scoped rules for the affected files.
2. Follow src/main.tsx to the mounted application, then confirm the component's import and route in
   src/v1/V1Routes.tsx. TALA has its own route surface; legacy component names do not establish another
   active dashboard. Do not create a replacement app or modify unmounted components as a substitute.
3. Trace the actual tRPC procedure, producer vocabulary, normalization and cache. Identify the batch,
   horizon, units, missing-value meaning and legitimate empty states before changing the display.
   Use audit-loop's producer-to-public-reader contract checks when that boundary changes.
4. Search the affected feature for existing components, helpers and styles before adding logic.
   Preserve public access controls, rate limits and cache behavior.

## Implement and verify

- Reuse inferred tRPC response types and existing narrowing. Do not manufacture missing prices,
  probabilities, classifications or provider identifiers to make a screen look populated.
- Keep loading, empty and failed states distinct. State the actual stored as-of date; do not label
  last-session data as today's live signal. Historical research is not recommendation authority.
- For new behavior, first run a focused regression that fails on the unfixed producer or reader.
  Reuse existing test files and isolation helpers; fixtures must never reach production tables.
- Run npx tsc --noEmit, the relevant Vitest tests and the existing frontend build. Inspect the affected
  route's responsive and keyboard behavior in a browser when an authorized runtime is available.
  An available dev-server screenshot does not qualify a different deployment host or revision.
- If starting or driving the app is requested, use run-bharat-stock-intelligence. Do not restart a
  service just to obtain a screenshot without authorization, or enable test-mode stock data.

## Handoff

Record unresolved route, producer or deployment checks in docs/audit-findings.md, not a separate
frontend queue. Separate source/test qualification from deployed-route verification. Follow
deploy-and-verify before claiming the changed surface is live, and session-close for durable history.

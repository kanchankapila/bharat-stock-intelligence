# Recording terms and decisions

Challenge terms, invent edge-case scenarios, and write down what is settled the moment it is settled.

## Where things go

This repository already has a home for each kind of note. Do not create `GLOSSARY.md` or `docs/adr/`; a second copy drifts from the first.

| What was settled | Where it goes |
|---|---|
| Meaning of a trading term | `src/shared/glossary.json`. The app shows it to users, and its verdict must match `.claude/rules/measurement.md` |
| Grain, unit or timing of stored data | `src/server/ontology/definitions/` |
| A contract every change must keep | `CONTEXT.md`, "Contracts To Preserve" |
| A decision and its reason | a dated entry in `docs/session-log.md` |
| Work to do, or a question left open | a row in `docs/audit-findings.md` |

## During the session

### Challenge against the glossary

When the user uses a term that conflicts with `src/shared/glossary.json` or `CONTEXT.md`, call it out immediately. "Your glossary defines 'cancellation' as X, but you seem to mean Y. Which is it?"

### Sharpen fuzzy language

When the user uses vague or overloaded terms, propose a precise canonical term. "You're saying 'account': do you mean the Customer or the User? Those are different things."

### Qualify generic nouns

When a generic noun (action, event, status, type) would mean two things in one context, **qualify** it with the concept that owns it: **Message Action**, not **Action**. Across contexts, leave it bare: the context already **qualifies** it.

### Discuss concrete scenarios

When domain relationships are being discussed, stress-test them with specific scenarios. Invent scenarios that probe edge cases and force the user to be precise about the boundaries between concepts.

### Cross-reference with code

When the user states how something works, check whether the code agrees. If you find a contradiction, surface it: "Your code cancels entire Orders, but you just said partial cancellation is possible. Which is right?"

### Record decisions sparingly

Record a decision only when all three are true:

1. **Hard to reverse**: the cost of changing your mind later is meaningful
2. **Surprising without context**: a future reader will wonder "why did they do it this way?"
3. **The result of a real trade-off**: there were genuine alternatives and you picked one for specific reasons

One to three sentences is enough: the context, what was decided, and why. Name a rejected alternative when someone would otherwise suggest it again.

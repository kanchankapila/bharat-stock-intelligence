# Skills adapted from another project

`diagnosing-bugs`, `tdd`, `grill-with-docs` and `improve-codebase-architecture` are adapted from
https://github.com/mattpocock/skills at commit `688f28b1fffc493a91d0d92f4a41ec1a8a853194` (2026-12-23).

They are copies, not a plugin, and they do not update themselves. To update one, compare the upstream folder at that commit with
its latest version and carry over only what helps. Do not copy the folder over the local one: that loses these changes.

- Three helper skills are folded in as plain files, so they add nothing to the skill list: `grilling` and `domain-modeling` into
  `grill-with-docs`, and `codebase-design` into `improve-codebase-architecture`.
- `GLOSSARY.md` and `docs/adr/` are replaced by the places this repository already uses.
- `tdd` names its test seams and goes on, where upstream waits for the user to confirm each one.
- Work is recorded in `docs/audit-findings.md`. Upstream's checkbox lists are plain bullets because `backlog:check` rejects checkboxes.
- Left out: the `agents/openai.yaml` files, the interactive shell script in `diagnosing-bugs`, and the upstream setup skill.

## Upstream licence

```text
MIT License

Copyright (c) 2026 Matt Pocock

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

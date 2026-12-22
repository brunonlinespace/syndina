# Prototype provenance

The first dedicated Felina release adapts the following four distinct user-supplied sources (two additional supplied files were exact duplicate copies):

- gemini-code-1797728940591.py — consolidated source, SHA-256 64a3c7c318fd8c11d9204e7ae41f14c3bee2ac878b18ac246d8be44d9df037c1.
- gemini-code-1797728829712.py — separate 38-entry catalogue, SHA-256 ddd436471ed5bb2fa87d93fdbb07ad7d3366ef29d729dc40ed6864a777f747ea.
- gemini-code-1797728749294.py — podcast extension and six supplied providers, SHA-256 c5cfb50774ffe8a48ac07ed2edf42888027785ac2121a0b65be3a4d231dcffcd.
- gemini-code-1797728623249.py — first prototype, SHA-256 8c0a593353ca582e72534c5c0005c7aeced94a9059252d97c8f2c452a1d280a0.

Exact source bytes are retained in history/ as evidence; never imported at runtime. The new core consolidates their features and intentionally changes the prototype's transport, persistence, normalization and safety boundaries. The two Hacker News endpoints have disambiguated labels, all 44 original distinct URLs are retained. Three supplied URLs use HTTP, preserved without silently asserting HTTPS support.

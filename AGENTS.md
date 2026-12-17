## Design and Development Sessions

- Every project uses a design session and a development session. Design handles requirements, architecture, interfaces, implementation direction, design documents, and code explanations. It may read implementation code but must not write, edit, refactor, execute, or test it.
- Development implements, edits, refactors, and verifies code against agreed design. Design discussions, documents, and code explanations belong to the design session.
- Design-to-development requests are one-way. Confirm successful message delivery, then end the dispatch turn. Do not monitor progress, poll, wait for completion, request automatic results, or send tracking follow-ups unless the user explicitly requests them. If delivery fails, report the failure without claiming acceptance or completion.
- Development works independently and reports in its own chat. Do not automatically send results back to design unless the user explicitly requests that communication.

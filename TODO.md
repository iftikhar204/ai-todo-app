# Frontend Dashboard Redesign - Progress

- [x] 1. Install react-router-dom — added to package.json
- [x] 2. Create ToastContext + Toast component
- [x] 3. Create ConfirmDialog component
- [x] 4. Create Dashboard page (stats cards + task list + action btns)
- [x] 5. Create AddTask page
- [x] 6. Create Chat page
- [x] 7. Modify TodoForm (onSubmit callback) — existing pattern works
- [x] 8. Modify TodoItem (confirm + toast) — handled in Dashboard
- [x] 9. Modify TodoList (pass confirm/toast props) — handled in Dashboard
- [x] 10. Update App.tsx — React Router with NavLink, Routes, Route
- [x] 11. Update main.tsx — BrowserRouter wrapper
- [x] 12. Update useTodos hook — expose stats
- [x] 13. Update styles/index.css — modern professional design
- [x] 14. Fix tsconfig.json — removed ignoreDeprecations (TS5.x incompatible)
- [x] 15. URL routing — Dashboard (/), Add Task (/add), Chat (/chat)
- [x] 16. Package.json — added react-router-dom@^6.28.0

# RAG Overdue Query Fix

- [x] 1. Add `due_date` and `status` to `EmbeddingService.build_document()` for better semantic matching
- [x] 2. Update `TodoService._sync_embedding()` to pass `due_date` and `status`
- [x] 3. Update re-embed trigger in `update_todo()` to include `due_date` and `status`
- [x] 4. **Hybrid RAG**: Add direct SQL fallback queries in `RagService` for time/status patterns (overdue, done, in_progress, due today, upcoming)
- [x] 5. **Fix 502 Bad Gateway bug**: `_build_prompt` was missing `return` statement → prompt was `None` → Groq API rejected user content as non-nullable
- [x] 6. **Fix LLM only listing one task**: Updated `_SYSTEM_PROMPT` — removed "Be concise" and added explicit instruction to list ALL matching tasks for list-style queries (overdue, upcoming, done, etc.)

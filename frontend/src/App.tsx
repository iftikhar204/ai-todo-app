import { NavLink, Route, Routes } from "react-router-dom";

import { ToastContainer } from "@/components/ui/Toast";
import { AddTask } from "@/pages/AddTask";
import { Chat } from "@/pages/Chat";
import { Dashboard } from "@/pages/Dashboard";

export default function App() {
  return (
    <div className="app">
      <header className="app-header">
        <div className="header-content">
          <div className="header-brand">
            <NavLink to="/" style={{ textDecoration: "none" }}>
              <h1>AI-Powered Todo</h1>
            </NavLink>
            <p className="muted">
              Smart task management with AI chat
            </p>
          </div>
          <nav className="header-nav">
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                `btn ${isActive ? "btn--primary" : "btn--ghost"}`
              }
            >
              Dashboard
            </NavLink>
            <NavLink
              to="/add"
              className={({ isActive }) =>
                `btn ${isActive ? "btn--primary" : "btn--ghost"}`
              }
            >
              + New Task
            </NavLink>
            <NavLink
              to="/chat"
              className={({ isActive }) =>
                `btn ${isActive ? "btn--primary" : "btn--ghost"}`
              }
            >
              💬 Chat
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="main-content">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/add" element={<AddTask />} />
          <Route path="/chat" element={<Chat />} />
        </Routes>
      </main>

      <footer className="app-footer muted">
        FastAPI · PostgreSQL + pgvector · React + TypeScript
      </footer>

      <ToastContainer />
    </div>
  );
}


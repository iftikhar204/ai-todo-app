import { Bot, LayoutDashboard, MessageCircle, Plus } from "lucide-react";
import { NavLink, Route, Routes } from "react-router-dom";

import { ToastContainer } from "@/components/ui/Toast";
import { AddTask } from "@/pages/AddTask";
import { Agent } from "@/pages/Agent";
import { Chat } from "@/pages/Chat";
import { Dashboard } from "@/pages/Dashboard";

export default function App() {
  return (
    <div className="app">
      <header className="app-header">
        <div className="header-content">
          <div className="header-brand">
            <NavLink to="/" className="brand-link">
              <span className="brand-mark">C</span>
              <div>
                <h1>Clarity</h1>
                <p className="muted">A focused workspace for your tasks</p>
              </div>
            </NavLink>
          </div>
          <nav className="header-nav" aria-label="Primary navigation">
            <NavLink to="/" end className={({ isActive }) => `btn ${isActive ? "btn--primary" : "btn--ghost"}`}>
              <LayoutDashboard size={16} /> Overview
            </NavLink>
            <NavLink to="/add" className={({ isActive }) => `btn ${isActive ? "btn--primary" : "btn--ghost"}`}>
              <Plus size={16} /> New task
            </NavLink>
            <NavLink to="/chat" className={({ isActive }) => `btn ${isActive ? "btn--primary" : "btn--ghost"}`}>
              <MessageCircle size={16} /> Ask AI
            </NavLink>
            <NavLink to="/agent" className={({ isActive }) => `btn ${isActive ? "btn--primary" : "btn--ghost"}`}>
              <Bot size={16} /> Ai Agent
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="main-content">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/add" element={<AddTask />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/agent" element={<Agent />} />
        </Routes>
      </main>

      <footer className="app-footer muted">Your task workspace, thoughtfully organized.</footer>
      <ToastContainer />
    </div>
  );
}

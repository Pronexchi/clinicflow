"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { ROLE_LABELS, clearSession, displayName, type User } from "@/lib/api";

export default function AppHeader({ user }: { user: User }) {
  const router = useRouter();

  function logout() {
    clearSession();
    router.push("/login");
  }

  return (
    <header className="app-header">
      <Link href="/patients" className="brand">
        ClinicFlow
      </Link>
      <nav className="nav">
        <Link href="/patients">Pacientes</Link>
        <Link href="/agenda">Agenda</Link>
      </nav>
      <div className="user-box">
        <span>
          {displayName(user)} · {ROLE_LABELS[user.role]}
        </span>
        <button type="button" className="btn btn-secondary" onClick={logout}>
          Sair
        </button>
      </div>
    </header>
  );
}

"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import AppHeader from "@/components/AppHeader";
import {
  ApiError,
  canWritePatients,
  createPatient,
  getUser,
  type PatientInput,
  type User,
} from "@/lib/api";

const EMPTY: PatientInput = { name: "", cpf: "", birth_date: "", phone: "", email: "" };

export default function NewPatientPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [form, setForm] = useState<PatientInput>(EMPTY);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string[]>>({});
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const current = getUser();
    if (!current) {
      router.replace("/login");
      return;
    }
    setUser(current);
  }, [router]);

  function update(field: keyof PatientInput, value: string) {
    setForm((previous) => ({ ...previous, [field]: value }));
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setFieldErrors({});
    setSaving(true);
    try {
      await createPatient(form);
      router.push("/patients");
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        setFieldErrors(err.fields);
      } else {
        setError("Não foi possível salvar o paciente.");
      }
    } finally {
      setSaving(false);
    }
  }

  if (!user) return <main className="container">Carregando...</main>;

  if (!canWritePatients(user.role)) {
    return (
      <>
        <AppHeader user={user} />
        <main className="container">
          <p className="error">Seu perfil não tem permissão para cadastrar pacientes.</p>
          <Link href="/patients">Voltar para a lista</Link>
        </main>
      </>
    );
  }

  const fieldError = (name: string) =>
    fieldErrors[name]?.[0] ? <small className="error">{fieldErrors[name][0]}</small> : null;

  return (
    <>
      <AppHeader user={user} />
      <main className="container narrow">
        <h1>Novo paciente</h1>
        <form onSubmit={onSubmit} className="card form">
          <label>
            Nome completo
            <input value={form.name} onChange={(e) => update("name", e.target.value)} required />
            {fieldError("name")}
          </label>
          <label>
            CPF
            <input
              value={form.cpf}
              onChange={(e) => update("cpf", e.target.value)}
              placeholder="000.000.000-00"
              maxLength={14}
              required
            />
            {fieldError("cpf")}
          </label>
          <label>
            Data de nascimento
            <input
              type="date"
              value={form.birth_date}
              onChange={(e) => update("birth_date", e.target.value)}
              required
            />
            {fieldError("birth_date")}
          </label>
          <label>
            Telefone
            <input value={form.phone} onChange={(e) => update("phone", e.target.value)} />
            {fieldError("phone")}
          </label>
          <label>
            E-mail
            <input
              type="email"
              value={form.email}
              onChange={(e) => update("email", e.target.value)}
            />
            {fieldError("email")}
          </label>
          {error && <p className="error">{error}</p>}
          <div className="actions">
            <Link href="/patients" className="btn btn-secondary">
              Cancelar
            </Link>
            <button type="submit" className="btn" disabled={saving}>
              {saving ? "Salvando..." : "Salvar"}
            </button>
          </div>
        </form>
      </main>
    </>
  );
}

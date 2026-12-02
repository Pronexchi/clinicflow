"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";

import AppHeader from "@/components/AppHeader";
import {
  ApiError,
  RECORD_PAGE_SIZE,
  canReadRecord,
  canWriteRecord,
  createEvolution,
  describeError,
  formatCpf,
  formatDate,
  formatDateTime,
  getPatient,
  getUser,
  listEvolutions,
  type EvolutionPage,
  type Patient,
  type User,
} from "@/lib/api";

export default function RecordPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const patientId = Number(params.id);

  const [user, setUser] = useState<User | null>(null);
  const [patient, setPatient] = useState<Patient | null>(null);
  const [data, setData] = useState<EvolutionPage | null>(null);
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [denied, setDenied] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    const current = getUser();
    if (!current) {
      router.replace("/login");
      return;
    }
    setUser(current);
  }, [router]);

  useEffect(() => {
    if (!user || !Number.isFinite(patientId)) return;
    let cancelled = false;
    getPatient(patientId)
      .then((result) => {
        if (!cancelled) setPatient(result);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(describeError(err, "Não foi possível carregar o paciente."));
      });
    return () => {
      cancelled = true;
    };
  }, [user, patientId]);

  useEffect(() => {
    if (!user || !Number.isFinite(patientId)) return;
    let cancelled = false;
    setLoading(true);
    listEvolutions(patientId, page)
      .then((result) => {
        if (cancelled) return;
        setData(result);
        setDenied(null);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 403) setDenied(err.message);
        else setError(describeError(err, "Não foi possível carregar o prontuário."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, patientId, page, reloadKey]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setNotice(null);
    setSaving(true);
    try {
      await createEvolution(patientId, text.trim());
      setText("");
      setNotice("Evolução registrada.");
      setPage(1);
      setReloadKey((key) => key + 1);
    } catch (err) {
      setError(describeError(err, "Não foi possível registrar a evolução."));
    } finally {
      setSaving(false);
    }
  }

  if (!user) return <main className="container">Carregando...</main>;

  const totalPages = Math.max(1, Math.ceil((data?.count ?? 0) / RECORD_PAGE_SIZE));

  return (
    <>
      <AppHeader user={user} />
      <main className="container">
        <p>
          <Link href="/patients">← Pacientes</Link>
        </p>
        <h1>Prontuário{patient ? ` · ${patient.name}` : ""}</h1>
        {patient && (
          <p className="muted">
            CPF {formatCpf(patient.cpf)} · Nascimento {formatDate(patient.birth_date)}
          </p>
        )}

        {!canReadRecord(user.role) && (
          <p className="error">Seu perfil não tem acesso ao prontuário.</p>
        )}
        {denied && <p className="error">{denied}</p>}
        {error && <p className="error">{error}</p>}
        {notice && <p className="notice">{notice}</p>}

        {canReadRecord(user.role) && !denied && (
          <>
            {canWriteRecord(user.role) ? (
              <form onSubmit={onSubmit} className="card form record-form">
                <label>
                  Nova evolução
                  <textarea
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    rows={4}
                    maxLength={5000}
                    placeholder="Descreva o atendimento, a conduta e as orientações."
                    required
                  />
                </label>
                <div className="actions">
                  <span className="muted">
                    Evoluções não podem ser editadas nem apagadas depois de registradas.
                  </span>
                  <button type="submit" className="btn" disabled={saving || !text.trim()}>
                    {saving ? "Registrando..." : "Registrar evolução"}
                  </button>
                </div>
              </form>
            ) : (
              <p className="muted">Seu perfil pode consultar o prontuário, mas não registrar evoluções.</p>
            )}

            <h2>Histórico</h2>
            {!loading && data?.results.length === 0 && (
              <p className="muted">Nenhuma evolução registrada para este paciente.</p>
            )}
            {data?.results.map((entry) => (
              <article key={entry.id} className="card record-entry">
                <div className="record-meta">
                  <strong>{formatDateTime(entry.created_at)}</strong> · {entry.professional_name} ·{" "}
                  {entry.specialty}
                </div>
                <p className="record-text">{entry.text}</p>
              </article>
            ))}

            <div className="pagination">
              <button
                type="button"
                className="btn btn-secondary"
                disabled={page <= 1 || loading}
                onClick={() => setPage(page - 1)}
              >
                Anterior
              </button>
              <span>
                Página {page} de {totalPages} · {data?.count ?? 0} evolução(ões)
              </span>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={page >= totalPages || loading}
                onClick={() => setPage(page + 1)}
              >
                Próxima
              </button>
            </div>
          </>
        )}
      </main>
    </>
  );
}

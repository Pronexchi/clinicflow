"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import AppHeader from "@/components/AppHeader";
import {
  ApiError,
  PAGE_SIZE,
  canDeletePatients,
  canReadRecord,
  canWritePatients,
  deletePatient,
  formatCpf,
  formatDate,
  getUser,
  listPatients,
  type Page,
  type Patient,
  type User,
} from "@/lib/api";

export default function PatientsPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [data, setData] = useState<Page<Patient> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const current = getUser();
    if (!current) {
      router.replace("/login");
      return;
    }
    setUser(current);
  }, [router]);

  // Espera o usuário parar de digitar antes de buscar.
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebounced(search.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    listPatients({ search: debounced, page })
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 404 && page > 1) {
          setPage(page - 1);
          return;
        }
        setError(err instanceof ApiError ? err.message : "Não foi possível carregar os pacientes.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user, debounced, page, reloadKey]);

  async function onDelete(patient: Patient) {
    if (!window.confirm(`Remover o paciente ${patient.name}?`)) return;
    try {
      await deletePatient(patient.id);
      if (data && data.results.length === 1 && page > 1) setPage(page - 1);
      else setReloadKey((key) => key + 1);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Não foi possível remover o paciente.");
    }
  }

  if (!user) return <main className="container">Carregando...</main>;

  const totalPages = Math.max(1, Math.ceil((data?.count ?? 0) / PAGE_SIZE));
  const showActions = canDeletePatients(user.role);
  const showRecord = canReadRecord(user.role);
  const columns = 4 + (showRecord ? 1 : 0) + (showActions ? 1 : 0);

  return (
    <>
      <AppHeader user={user} />
      <main className="container">
        <div className="toolbar">
          <h1>Pacientes</h1>
          {canWritePatients(user.role) && (
            <Link href="/patients/new" className="btn">
              Novo paciente
            </Link>
          )}
        </div>

        <input
          className="search"
          type="search"
          placeholder="Buscar por nome, CPF, telefone ou e-mail"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />

        {error && <p className="error">{error}</p>}

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Nome</th>
                <th>CPF</th>
                <th>Nascimento</th>
                <th>Telefone</th>
                {showRecord && <th>Prontuário</th>}
                {showActions && <th />}
              </tr>
            </thead>
            <tbody>
              {data?.results.map((patient) => (
                <tr key={patient.id}>
                  <td>{patient.name}</td>
                  <td>{formatCpf(patient.cpf)}</td>
                  <td>{formatDate(patient.birth_date)}</td>
                  <td>{patient.phone || "—"}</td>
                  {showRecord && (
                    <td>
                      <Link href={`/patients/${patient.id}/record`}>Abrir</Link>
                    </td>
                  )}
                  {showActions && (
                    <td>
                      <button
                        type="button"
                        className="btn btn-danger"
                        onClick={() => onDelete(patient)}
                      >
                        Remover
                      </button>
                    </td>
                  )}
                </tr>
              ))}
              {!loading && data?.results.length === 0 && (
                <tr>
                  <td colSpan={columns} className="muted center">
                    Nenhum paciente encontrado.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="pagination">
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!data?.previous || loading}
            onClick={() => setPage(page - 1)}
          >
            Anterior
          </button>
          <span>
            Página {page} de {totalPages} · {data?.count ?? 0} paciente(s)
          </span>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={!data?.next || loading}
            onClick={() => setPage(page + 1)}
          >
            Próxima
          </button>
        </div>
      </main>
    </>
  );
}

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";
export const PAGE_SIZE = 20;

export type Role = "admin" | "receptionist" | "professional";

export const ROLE_LABELS: Record<Role, string> = {
  admin: "Administrador",
  receptionist: "Recepcionista",
  professional: "Profissional de saúde",
};

export interface User {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  email: string;
  role: Role;
}

export interface Patient {
  id: number;
  name: string;
  cpf: string;
  birth_date: string;
  phone: string;
  email: string;
}

export type PatientInput = Omit<Patient, "id">;

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export class ApiError extends Error {
  status: number;
  fields: Record<string, string[]>;

  constructor(status: number, message: string, fields: Record<string, string[]> = {}) {
    super(message);
    this.status = status;
    this.fields = fields;
  }
}

/* ---------- sessão (tokens no localStorage) ---------- */

const ACCESS_KEY = "clinicflow.access";
const REFRESH_KEY = "clinicflow.refresh";
const USER_KEY = "clinicflow.user";

function storage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

export function getUser(): User | null {
  const raw = storage()?.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

function saveSession(access: string, refresh: string, user: User) {
  const store = storage();
  store?.setItem(ACCESS_KEY, access);
  store?.setItem(REFRESH_KEY, refresh);
  store?.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  const store = storage();
  store?.removeItem(ACCESS_KEY);
  store?.removeItem(REFRESH_KEY);
  store?.removeItem(USER_KEY);
}

/* ---------- permissões (espelham as do backend) ---------- */

export const canWritePatients = (role: Role) => role === "admin" || role === "receptionist";
export const canDeletePatients = (role: Role) => role === "admin";

/* ---------- formatação ---------- */

export function formatCpf(cpf: string): string {
  return cpf.length === 11
    ? `${cpf.slice(0, 3)}.${cpf.slice(3, 6)}.${cpf.slice(6, 9)}-${cpf.slice(9)}`
    : cpf;
}

export function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-");
  return year && month && day ? `${day}/${month}/${year}` : iso;
}

export function displayName(user: User): string {
  const full = `${user.first_name} ${user.last_name}`.trim();
  return full || user.username;
}

/* ---------- HTTP ---------- */

function toApiError(status: number, body: unknown): ApiError {
  if (body && typeof body === "object") {
    const record = body as Record<string, unknown>;
    if (typeof record.detail === "string") return new ApiError(status, record.detail);
    const fields: Record<string, string[]> = {};
    for (const [key, value] of Object.entries(record)) {
      if (Array.isArray(value)) fields[key] = value.map(String);
    }
    if (Object.keys(fields).length > 0) {
      return new ApiError(status, "Verifique os campos informados.", fields);
    }
  }
  return new ApiError(status, "Não foi possível concluir a operação.");
}

async function refreshAccessToken(): Promise<string | null> {
  const store = storage();
  const refresh = store?.getItem(REFRESH_KEY);
  if (!refresh) return null;
  const res = await fetch(`${API_URL}/auth/token/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh }),
  });
  if (!res.ok) return null;
  const data = (await res.json()) as { access: string; refresh?: string };
  store?.setItem(ACCESS_KEY, data.access);
  if (data.refresh) store?.setItem(REFRESH_KEY, data.refresh);
  return data.access;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const send = (token: string | null) =>
    fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });

  let res = await send(storage()?.getItem(ACCESS_KEY) ?? null);
  if (res.status === 401) {
    const fresh = await refreshAccessToken();
    if (fresh) res = await send(fresh);
  }
  if (res.status === 401) {
    clearSession();
    if (typeof window !== "undefined") window.location.href = "/login";
    throw new ApiError(401, "Sessão expirada. Entre novamente.");
  }
  if (res.status === 204) return undefined as T;

  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) throw toApiError(res.status, body);
  return body as T;
}

/* ---------- endpoints ---------- */

export async function login(username: string, password: string): Promise<User> {
  const res = await fetch(`${API_URL}/auth/token/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    throw new ApiError(
      res.status,
      res.status === 401 ? "Usuário ou senha inválidos." : "Não foi possível entrar.",
    );
  }
  const data = (await res.json()) as { access: string; refresh: string; user: User };
  saveSession(data.access, data.refresh, data.user);
  return data.user;
}

export function listPatients(params: { search?: string; page?: number }): Promise<Page<Patient>> {
  const query = new URLSearchParams();
  if (params.search) query.set("search", params.search);
  if (params.page && params.page > 1) query.set("page", String(params.page));
  const qs = query.toString();
  return request<Page<Patient>>(`/patients/${qs ? `?${qs}` : ""}`);
}

export function createPatient(data: PatientInput): Promise<Patient> {
  return request<Patient>("/patients/", { method: "POST", body: JSON.stringify(data) });
}

export function deletePatient(id: number): Promise<void> {
  return request<void>(`/patients/${id}/`, { method: "DELETE" });
}

/* ---------- agenda (Fase 3) ---------- */

export const CLINIC_TZ = "America/Fortaleza";

export interface Professional {
  id: number;
  name: string;
  specialty: string;
  registration: string;
  slot_minutes: number;
  user: number | null;
}

export interface Appointment {
  id: number;
  patient: number;
  patient_name: string;
  professional: number;
  professional_name: string;
  specialty: string;
  start: string;
  end: string;
  status: "scheduled" | "cancelled";
  notes: string;
  cancel_reason: string;
}

export interface Slot {
  start: string;
  end: string;
}

export const canManageAppointments = (role: Role) => role === "admin" || role === "receptionist";

/** Data de hoje (AAAA-MM-DD) no fuso da clínica. */
export function todayInClinic(): string {
  return new Date().toLocaleDateString("sv-SE", { timeZone: CLINIC_TZ });
}

/** Hora (HH:MM) de um instante ISO, no fuso da clínica. */
export function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: CLINIC_TZ,
  });
}

/** Mensagem amigável: usa o primeiro erro de campo devolvido pela API, se houver. */
export function describeError(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    const first = Object.values(err.fields)[0]?.[0];
    return first ?? err.message;
  }
  return fallback;
}

export async function listProfessionals(): Promise<Professional[]> {
  const page = await request<Page<Professional>>("/professionals/?page_size=100");
  return page.results;
}

export function listSlots(professionalId: number, date: string): Promise<Slot[]> {
  return request<Slot[]>(`/professionals/${professionalId}/slots/?date=${date}`);
}

export async function listAppointments(params: {
  professional: number;
  date: string;
}): Promise<Appointment[]> {
  const query = new URLSearchParams({
    professional: String(params.professional),
    date: params.date,
    status: "scheduled",
    page_size: "100",
  });
  const page = await request<Page<Appointment>>(`/appointments/?${query.toString()}`);
  return page.results;
}

export function createAppointment(data: {
  patient: number;
  professional: number;
  start: string;
  notes?: string;
}): Promise<Appointment> {
  return request<Appointment>("/appointments/", { method: "POST", body: JSON.stringify(data) });
}

export function cancelAppointment(id: number, reason = ""): Promise<Appointment> {
  return request<Appointment>(`/appointments/${id}/cancel/`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export function rescheduleAppointment(id: number, start: string): Promise<Appointment> {
  return request<Appointment>(`/appointments/${id}/reschedule/`, {
    method: "POST",
    body: JSON.stringify({ start }),
  });
}

/* ---------- prontuário (Fase 4) ---------- */

export interface Evolution {
  id: string;
  patient_id: number;
  author_name: string;
  professional_name: string;
  specialty: string;
  appointment_id: number | null;
  text: string;
  created_at: string;
}

export interface EvolutionPage {
  count: number;
  page: number;
  page_size: number;
  results: Evolution[];
}

// Espelham as regras do backend: o administrador só lê; a recepção não acessa.
export const canReadRecord = (role: Role) => role === "admin" || role === "professional";
export const canWriteRecord = (role: Role) => role === "professional";

export const RECORD_PAGE_SIZE = 10;

/** Data e hora (dd/mm/aaaa HH:MM) no fuso da clínica. */
export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: CLINIC_TZ,
  });
}

export function getPatient(id: number): Promise<Patient> {
  return request<Patient>(`/patients/${id}/`);
}

export function listEvolutions(patientId: number, page: number): Promise<EvolutionPage> {
  return request<EvolutionPage>(
    `/patients/${patientId}/evolutions/?page=${page}&page_size=${RECORD_PAGE_SIZE}`,
  );
}

export function createEvolution(
  patientId: number,
  text: string,
  appointment?: number,
): Promise<Evolution> {
  return request<Evolution>(`/patients/${patientId}/evolutions/`, {
    method: "POST",
    body: JSON.stringify(appointment ? { text, appointment } : { text }),
  });
}

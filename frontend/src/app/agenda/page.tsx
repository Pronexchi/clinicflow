"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import AppHeader from "@/components/AppHeader";
import PatientPicker, { type PatientOption } from "@/components/PatientPicker";
import {
  canManageAppointments,
  canReadRecord,
  cancelAppointment,
  createAppointment,
  describeError,
  formatTime,
  getUser,
  listAppointments,
  listProfessionals,
  listSlots,
  rescheduleAppointment,
  todayInClinic,
  type Appointment,
  type Professional,
  type Slot,
  type User,
} from "@/lib/api";

export default function AgendaPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [professionals, setProfessionals] = useState<Professional[]>([]);
  const [loadedProfessionals, setLoadedProfessionals] = useState(false);
  const [professionalId, setProfessionalId] = useState<number | null>(null);
  const [date, setDate] = useState(todayInClinic());
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [patient, setPatient] = useState<PatientOption | null>(null);
  const [rescheduling, setRescheduling] = useState<Appointment | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(false);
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

  // Carrega os profissionais; quem é profissional já abre na própria agenda.
  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    listProfessionals()
      .then((list) => {
        if (cancelled) return;
        setProfessionals(list);
        const mine = list.find((p) => p.user === user.id);
        setProfessionalId((mine ?? list[0])?.id ?? null);
        setLoadedProfessionals(true);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(describeError(err, "Não foi possível carregar os profissionais."));
      });
    return () => {
      cancelled = true;
    };
  }, [user]);

  // Consultas e horários livres do profissional no dia escolhido.
  useEffect(() => {
    if (professionalId === null || !date) return;
    let cancelled = false;
    setLoading(true);
    Promise.all([
      listAppointments({ professional: professionalId, date }),
      listSlots(professionalId, date),
    ])
      .then(([booked, free]) => {
        if (cancelled) return;
        setAppointments(booked);
        setSlots(free);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(describeError(err, "Não foi possível carregar a agenda."));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [professionalId, date, reloadKey]);

  function onProfessionalChange(value: string) {
    setProfessionalId(Number(value));
    setRescheduling(null);
    setError(null);
    setNotice(null);
  }

  function onDateChange(value: string) {
    setDate(value);
    setError(null);
    setNotice(null);
  }

  function startReschedule(appointment: Appointment) {
    setRescheduling(appointment);
    setPatient(null);
    setError(null);
    setNotice(null);
  }

  async function onSlot(slot: Slot) {
    setError(null);
    setNotice(null);
    try {
      if (rescheduling) {
        await rescheduleAppointment(rescheduling.id, slot.start);
        setNotice("Consulta remarcada.");
        setRescheduling(null);
      } else {
        if (!patient) {
          setError("Selecione um paciente antes de escolher o horário.");
          return;
        }
        if (professionalId === null) return;
        await createAppointment({ patient: patient.id, professional: professionalId, start: slot.start });
        setNotice(`Consulta agendada para ${patient.name}.`);
        setPatient(null);
      }
      setReloadKey((key) => key + 1);
    } catch (err) {
      setError(describeError(err, "Não foi possível concluir o agendamento."));
    }
  }

  async function onCancel(appointment: Appointment) {
    if (!window.confirm(`Cancelar a consulta de ${appointment.patient_name}?`)) return;
    setError(null);
    setNotice(null);
    try {
      await cancelAppointment(appointment.id);
      setNotice("Consulta cancelada.");
      setReloadKey((key) => key + 1);
    } catch (err) {
      setError(describeError(err, "Não foi possível cancelar a consulta."));
    }
  }

  if (!user) return <main className="container">Carregando...</main>;

  const canManage = canManageAppointments(user.role);
  const current = professionals.find((p) => p.id === professionalId) ?? null;

  return (
    <>
      <AppHeader user={user} />
      <main className="container wide">
        <h1>Agenda</h1>

        {loadedProfessionals && professionals.length === 0 && (
          <p className="muted">
            Nenhum profissional cadastrado. Cadastre no painel administrativo (/admin) ou rode o
            comando seed_demo.
          </p>
        )}

        <div className="agenda-controls">
          <label>
            Profissional
            <select
              value={professionalId ?? ""}
              onChange={(e) => onProfessionalChange(e.target.value)}
            >
              {professionals.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} · {p.specialty}
                </option>
              ))}
            </select>
          </label>
          <label>
            Data
            <input type="date" value={date} onChange={(e) => onDateChange(e.target.value)} />
          </label>
        </div>

        {canManage && !rescheduling && <PatientPicker selected={patient} onSelect={setPatient} />}

        {rescheduling && (
          <div className="banner">
            <span>
              Remarcando a consulta de <strong>{rescheduling.patient_name}</strong> (
              {formatTime(rescheduling.start)}). Escolha o novo horário livre.
            </span>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setRescheduling(null)}
            >
              Desistir
            </button>
          </div>
        )}

        {error && <p className="error">{error}</p>}
        {notice && <p className="notice">{notice}</p>}

        <div className="grid-2">
          <section className="card">
            <h2>Consultas do dia</h2>
            {!loading && appointments.length === 0 && (
              <p className="muted">Nenhuma consulta neste dia.</p>
            )}
            <ul className="appt-list">
              {appointments.map((appointment) => (
                <li key={appointment.id} className="appt">
                  <div>
                    <strong>
                      {formatTime(appointment.start)}–{formatTime(appointment.end)}
                    </strong>{" "}
                    · {appointment.patient_name}
                  </div>
                  <div className="appt-actions">
                    {canReadRecord(user.role) && (
                      <Link
                        href={`/patients/${appointment.patient}/record`}
                        className="btn btn-secondary"
                      >
                        Prontuário
                      </Link>
                    )}
                    {canManage && (
                      <>
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => startReschedule(appointment)}
                        >
                          Remarcar
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger"
                          onClick={() => onCancel(appointment)}
                        >
                          Cancelar
                        </button>
                      </>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </section>

          <section className="card">
            <h2>Horários livres{current ? ` · ${current.slot_minutes} min` : ""}</h2>
            {!loading && slots.length === 0 && (
              <p className="muted">Sem horários livres neste dia.</p>
            )}
            <div className="slots">
              {slots.map((slot) => (
                <button
                  key={slot.start}
                  type="button"
                  className="slot"
                  disabled={!canManage || loading}
                  onClick={() => onSlot(slot)}
                >
                  {formatTime(slot.start)}
                </button>
              ))}
            </div>
            {!canManage && (
              <p className="muted">Seu perfil pode consultar a agenda, mas não agendar.</p>
            )}
          </section>
        </div>
      </main>
    </>
  );
}

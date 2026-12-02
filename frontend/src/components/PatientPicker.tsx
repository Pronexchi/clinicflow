"use client";

import { useEffect, useState } from "react";

import { formatCpf, listPatients, type Patient } from "@/lib/api";

export interface PatientOption {
  id: number;
  name: string;
}

interface Props {
  selected: PatientOption | null;
  onSelect: (patient: PatientOption | null) => void;
}

export default function PatientPicker({ selected, onSelect }: Props) {
  const [term, setTerm] = useState("");
  const [results, setResults] = useState<Patient[]>([]);

  useEffect(() => {
    const query = term.trim();
    if (query.length < 2) {
      setResults([]);
      return;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      listPatients({ search: query })
        .then((page) => {
          if (!cancelled) setResults(page.results.slice(0, 6));
        })
        .catch(() => {
          if (!cancelled) setResults([]);
        });
    }, 300);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [term]);

  if (selected) {
    return (
      <div className="picker-selected">
        <span>
          Paciente: <strong>{selected.name}</strong>
        </span>
        <button type="button" className="btn btn-secondary" onClick={() => onSelect(null)}>
          Trocar
        </button>
      </div>
    );
  }

  return (
    <div className="picker">
      <input
        value={term}
        onChange={(e) => setTerm(e.target.value)}
        placeholder="Para agendar, busque o paciente por nome ou CPF"
      />
      {results.length > 0 && (
        <ul className="picker-list">
          {results.map((patient) => (
            <li key={patient.id}>
              <button
                type="button"
                onClick={() => {
                  onSelect({ id: patient.id, name: patient.name });
                  setTerm("");
                  setResults([]);
                }}
              >
                {patient.name} · {formatCpf(patient.cpf)}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

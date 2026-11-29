import Link from "next/link";

type Health = { status: string; postgres?: string; redis?: string };

async function getHealth(): Promise<Health | null> {
  const base = process.env.INTERNAL_API_URL ?? "http://backend:8000/api";
  try {
    const res = await fetch(`${base}/health/`, { cache: "no-store" });
    return await res.json();
  } catch {
    return null;
  }
}

export default async function Home() {
  const health = await getHealth();
  return (
    <main className="container narrow">
      <h1>ClinicFlow</h1>
      <p>Agendamento de consultas e prontuário simplificado.</p>
      <p>
        <Link href="/login" className="btn">
          Entrar
        </Link>
      </p>
      <h2>Status da API</h2>
      <pre>{health ? JSON.stringify(health, null, 2) : "API indisponível"}</pre>
    </main>
  );
}

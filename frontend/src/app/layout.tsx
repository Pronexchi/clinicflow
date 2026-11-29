import type { ReactNode } from "react";

export const metadata = {
  title: "ClinicFlow",
  description: "Agendamento de consultas e prontuário simplificado",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pt-BR">
      <body style={{ fontFamily: "system-ui, sans-serif", margin: 0 }}>{children}</body>
    </html>
  );
}

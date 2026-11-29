import type { ReactNode } from "react";

import "./globals.css";

export const metadata = {
  title: "ClinicFlow",
  description: "Agendamento de consultas e prontuário simplificado",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>{children}</body>
    </html>
  );
}

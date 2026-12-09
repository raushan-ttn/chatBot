import type { ReactNode } from "react";
import "./globals.css";

export const metadata = {
  title: "Knowledge assistant",
  description: "Answers from company documents, with citations.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

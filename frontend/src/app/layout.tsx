import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Pathway Intelligence",
  description: "Real-time streaming financial intelligence and fraud prevention.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&family=DM+Sans:wght@400;500;600&family=DM+Mono:wght@400;500&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-full bg-[#0a0e14] text-white antialiased">
        {children}
      </body>
    </html>
  );
}

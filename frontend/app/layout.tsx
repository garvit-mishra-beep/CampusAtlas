import type { Metadata, Viewport } from "next";
import { Crimson_Pro, Atkinson_Hyperlegible, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { Providers } from "@/app/providers";
import { SkipLink } from "@/components/system/skip-link";

/* Three type roles (Ledger): Record (serif) for answers/documents, Interface
   (Atkinson) for UI chrome, Data (mono) for citations/ids/numbers. Only used
   weights are loaded; `swap` avoids invisible text. */
const record = Crimson_Pro({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-crimson",
  display: "swap",
});
const sans = Atkinson_Hyperlegible({
  subsets: ["latin"],
  weight: ["400", "700"],
  variable: "--font-atkinson",
  display: "swap",
});
const mono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-jetbrains",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "CampusAtlas",
    template: "%s · CampusAtlas",
  },
  description: "Institutional intelligence you can verify — citation-backed answers from official university documents.",
  applicationName: "CampusAtlas",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  // Never disable zoom (accessibility). Theme colour follows the resolved theme.
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#fcfcfb" },
    { media: "(prefers-color-scheme: dark)", color: "#0c0e12" },
  ],
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${record.variable} ${sans.variable} ${mono.variable}`}
    >
      <body className="min-h-dvh bg-page text-fg antialiased">
        <Providers>
          <SkipLink />
          {children}
        </Providers>
      </body>
    </html>
  );
}

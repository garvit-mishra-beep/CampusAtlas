import "./globals.css";

export const metadata = {
  title: "SLM",
  description: "Student Learning Machine",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
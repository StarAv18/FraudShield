import "./style.css";
export const metadata = { title: "FraudShield AI · Risk operations" };
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

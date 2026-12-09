import { LoginForm } from "../../components/LoginForm";

export default function LoginPage() {
  return (
    <main className="login-shell">
      <section className="login-card">
        <p className="eyebrow">Company knowledge</p>
        <h1>Sign in</h1>
        <p className="lede">Choose the team on your account. Questions on the next page use that team.</p>
        <LoginForm />
      </section>
    </main>
  );
}

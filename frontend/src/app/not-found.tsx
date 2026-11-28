import Link from "next/link";

export default function NotFound() {
  return (
    <div className="grid min-h-screen place-items-center">
      <div className="text-center">
        <p className="text-sm font-medium text-accent-text">404</p>
        <h1 className="mt-2 text-xl font-semibold">Page not found</h1>
        <Link href="/" className="mt-4 inline-block text-sm text-ink-soft underline">
          Back to dashboard
        </Link>
      </div>
    </div>
  );
}

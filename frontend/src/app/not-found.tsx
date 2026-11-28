import Link from "next/link";

export default function NotFound() {
  return (
    <main className="grid min-h-screen place-items-center bg-canvas px-5">
      <div className="flex flex-col items-center gap-2 text-center">
        <p className="font-mono text-sm text-accent-text">404</p>
        <h1 className="text-xl font-semibold">Page not found</h1>
        <Link href="/" className="mt-2 text-[13px] text-ink-subtle underline-offset-4 hover:text-ink hover:underline">
          Back to overview
        </Link>
      </div>
    </main>
  );
}

import { Sidebar } from "@/components/Sidebar";
import { AuthProvider } from "@/features/auth/AuthProvider";

export default function DashboardLayout({ children }: LayoutProps<"/">) {
  return (
    <AuthProvider>
      <div className="flex min-h-screen">
        <Sidebar />
        <main className="min-w-0 flex-1 px-8 py-8">{children}</main>
      </div>
    </AuthProvider>
  );
}

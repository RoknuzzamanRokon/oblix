import { Sidebar } from "@/components/Sidebar";
import { AuthProvider } from "@/features/auth/AuthProvider";

export default function DashboardLayout({ children }: LayoutProps<"/">) {
  return (
    <AuthProvider>
      <div className="flex min-h-screen flex-col md:flex-row">
        <Sidebar />
        <main className="flex min-w-0 flex-1 flex-col">{children}</main>
      </div>
    </AuthProvider>
  );
}

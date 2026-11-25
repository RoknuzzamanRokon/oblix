import { PageHeader } from "@/components/PageHeader";
import { NoAccess, RequirePermission } from "@/features/auth/RequirePermission";
import { TokenList } from "@/features/tokens/TokenList";

export const metadata = { title: "Client tokens" };

export default function TokensPage() {
  return (
    <>
      <PageHeader title="Client API tokens" description="Tokens consuming applications use to call OBLIX. Only hashes are stored." />
      <RequirePermission permission="tokens.read" fallback={<NoAccess />}>
        <TokenList />
      </RequirePermission>
    </>
  );
}

import { PageHeader } from "@/components/PageHeader";
import { PageFrame } from "@/components/shell/PageFrame";
import { NoAccess, RequirePermission } from "@/features/auth/RequirePermission";
import { TokenList } from "@/features/tokens/TokenList";

export const metadata = { title: "Client tokens" };

export default function TokensPage() {
  return (
    <PageFrame crumbs={[{ label: "Client tokens" }]} wide>
      <PageHeader title="Client tokens" description="Consuming applications authenticate with these. OBLIX stores only an HMAC hash; the full token is shown once." />
      <RequirePermission permission="tokens.read" fallback={<NoAccess />}>
        <TokenList />
      </RequirePermission>
    </PageFrame>
  );
}

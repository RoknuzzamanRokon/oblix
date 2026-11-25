import { ConnectionDetail } from "@/features/connections/ConnectionDetail";

export const metadata = { title: "Connection" };

export default async function ConnectionPage(props: PageProps<"/connections/[id]">) {
  const { id } = await props.params;
  return <ConnectionDetail id={id} />;
}

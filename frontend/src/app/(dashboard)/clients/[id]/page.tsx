import { ClientDetail } from "@/features/clients/ClientDetail";

export const metadata = { title: "Client" };

export default async function ClientPage(props: PageProps<"/clients/[id]">) {
  const { id } = await props.params;
  return <ClientDetail id={id} />;
}

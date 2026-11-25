"use client";

import Link from "next/link";
import { useState } from "react";

import { Status } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Select, TextInput } from "@/components/ui/Field";
import { Pagination } from "@/components/ui/Pagination";
import { Table, Td, Th } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { CreateConnectionModal } from "@/features/connections/CreateConnectionModal";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Profile } from "@/types/connections";
import type { Client, Supplier } from "@/types/registry";

export function ConnectionList({ clientId }: { clientId?: number }) {
  const { can } = useAuth();
  const [search, setSearch] = useState("");
  const [client, setClient] = useState(clientId ? String(clientId) : "");
  const [supplier, setSupplier] = useState("");
  const [environment, setEnvironment] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search);

  const clients = useApi<Paginated<Client>>(clientId ? null : "/api/v1/admin/clients?page_size=100");
  const suppliers = useApi<Paginated<Supplier>>("/api/v1/admin/suppliers?page_size=100");
  const { data, error, loading } = useApi<Paginated<Profile>>(
    `/api/v1/admin/profiles${buildQuery({
      search: term,
      client_id: client,
      supplier_id: supplier,
      environment,
      status,
      page,
      page_size: 25,
    })}`,
  );

  const reset = () => setPage(1);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <TextInput
          aria-label="Search connections"
          placeholder="Search profile code or name…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            reset();
          }}
          className="max-w-xs"
        />
        {clientId ? null : (
          <Select aria-label="Client" value={client} onChange={(e) => { setClient(e.target.value); reset(); }} className="w-44">
            <option value="">All clients</option>
            {clients.data?.items.map((c) => (
              <option key={c.id} value={c.id}>
                {c.client_code}
              </option>
            ))}
          </Select>
        )}
        <Select aria-label="Supplier" value={supplier} onChange={(e) => { setSupplier(e.target.value); reset(); }} className="w-44">
          <option value="">All suppliers</option>
          {suppliers.data?.items.map((s) => (
            <option key={s.id} value={s.id}>
              {s.supplier_code}
            </option>
          ))}
        </Select>
        <Select aria-label="Environment" value={environment} onChange={(e) => { setEnvironment(e.target.value); reset(); }} className="w-36">
          <option value="">Any env</option>
          <option value="sandbox">Sandbox</option>
          <option value="production">Production</option>
        </Select>
        <Select aria-label="Status" value={status} onChange={(e) => { setStatus(e.target.value); reset(); }} className="w-36">
          <option value="">Any status</option>
          <option value="active">Active</option>
          <option value="testing">Testing</option>
          <option value="disabled">Disabled</option>
        </Select>
        <div className="flex-1" />
        {can("profiles.write") ? <Button onClick={() => setCreating(true)}>New connection</Button> : null}
      </div>

      <ErrorBanner message={error} />
      {loading && !data ? <Loading /> : null}
      {data && data.items.length === 0 ? (
        <EmptyState title="No connections found">A connection links one client to one supplier in one environment.</EmptyState>
      ) : null}
      {data && data.items.length > 0 ? (
        <>
          <Table
            head={
              <tr>
                <Th>Profile</Th>
                <Th>Client</Th>
                <Th>Supplier</Th>
                <Th>Env</Th>
                <Th>Status</Th>
                <Th className="text-right">Priority</Th>
              </tr>
            }
          >
            {data.items.map((p) => (
              <tr key={p.id} className="hover:bg-slate-50">
                <Td>
                  <Link href={`/connections/${p.id}`} className="font-mono text-sm font-medium text-ink-900 hover:underline">
                    {p.profile_code}
                  </Link>
                  {p.is_default ? (
                    <span className="ml-2 rounded bg-core-500/10 px-1.5 py-0.5 text-[10px] font-medium uppercase text-core-600">default</span>
                  ) : null}
                  <p className="text-xs text-slate-500">{p.profile_name}</p>
                </Td>
                <Td className="font-mono text-xs">{p.client_code}</Td>
                <Td className="font-mono text-xs">{p.supplier_slug}</Td>
                <Td>
                  <span className={`text-xs font-medium ${p.environment === "production" ? "text-rose-700" : "text-slate-600"}`}>
                    {p.environment}
                  </span>
                </Td>
                <Td>
                  <Status value={p.status} />
                </Td>
                <Td className="text-right tabular-nums text-slate-500">{p.priority}</Td>
              </tr>
            ))}
          </Table>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      ) : null}

      <CreateConnectionModal open={creating} onClose={() => setCreating(false)} fixedClientId={clientId} />
    </div>
  );
}

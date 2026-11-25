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
import { CreateClientModal } from "@/features/clients/CreateClientModal";
import { formatDateTime } from "@/lib/format";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Client } from "@/types/registry";

const PAGE_SIZE = 25;

export function ClientList() {
  const { can } = useAuth();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search);

  const { data, error, loading, reload } = useApi<Paginated<Client>>(
    `/api/v1/admin/clients${buildQuery({ search: term, status, page, page_size: PAGE_SIZE })}`,
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <TextInput
          aria-label="Search clients"
          placeholder="Search code or name…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          className="max-w-xs"
        />
        <Select
          aria-label="Status filter"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          className="w-40"
        >
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
          <option value="disabled">Disabled</option>
        </Select>
        <div className="flex-1" />
        {can("clients.write") ? <Button onClick={() => setCreating(true)}>New client</Button> : null}
      </div>

      <ErrorBanner message={error} />
      {loading && !data ? <Loading /> : null}
      {data && data.items.length === 0 ? (
        <EmptyState title="No clients found">
          {term || status ? "Try a different search or filter." : "Create the first client to get started."}
        </EmptyState>
      ) : null}
      {data && data.items.length > 0 ? (
        <>
          <Table
            head={
              <tr>
                <Th>Code</Th>
                <Th>Name</Th>
                <Th>Status</Th>
                <Th>Updated</Th>
              </tr>
            }
          >
            {data.items.map((c) => (
              <tr key={c.id} className="hover:bg-slate-50">
                <Td>
                  <Link href={`/clients/${c.id}`} className="font-mono text-sm font-medium text-ink-900 hover:underline">
                    {c.client_code}
                  </Link>
                </Td>
                <Td>{c.client_name}</Td>
                <Td>
                  <Status value={c.status} />
                </Td>
                <Td className="text-slate-500">{formatDateTime(c.updated_at)}</Td>
              </tr>
            ))}
          </Table>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      ) : null}

      <CreateClientModal
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={() => {
          setCreating(false);
          reload();
        }}
      />
    </div>
  );
}

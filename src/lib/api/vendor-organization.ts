"use client";

import * as React from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { weddingOsApi, type OperationResource } from "./client";
import type { CapabilityKey } from "@weddingos/contracts";
import { useDeferredLoad } from "@/lib/hooks/use-deferred-load";

// Discard drafts, detail panels and pending reads when changing organization.
export function VendorOrganizationBoundary({
  children,
}: {
  children: React.ReactNode;
}) {
  const id = useSearchParams().get("organization");
  return React.createElement(React.Fragment, { key: id }, children);
}

export function useVendorOrganization() {
  const router = useRouter();
  const pathname = usePathname();
  const search = useSearchParams();
  const [organizations, setOrganizations] = React.useState<OperationResource[]>(
    [],
  );
  const requested = search.get("organization");
  const organizationId =
    organizations.find((item) => item.id === requested)?.id ??
    organizations[0]?.id ??
    null;
  const setOrganizationId = (id: string) => {
    if (id !== organizationId && organizations.some((item) => item.id === id))
      router.push(pathname + "?organization=" + encodeURIComponent(id));
  };
  const [loading, setLoading] = React.useState(true);
  const refresh = React.useCallback(async () => {
    setLoading(true);
    try {
      const result = await weddingOsApi.vendorOrganizations();
      setOrganizations(result.items);
    } finally {
      setLoading(false);
    }
  }, []);
  useDeferredLoad(refresh);
  const organization =
    organizations.find((item) => item.id === organizationId) ?? null;
  const capabilities = React.useMemo(
    () =>
      new Set(
        Array.isArray(organization?.capabilities)
          ? organization.capabilities.map(String)
          : [],
      ),
    [organization],
  );
  const can = React.useCallback(
    (capability: CapabilityKey) => capabilities.has(capability),
    [capabilities],
  );
  return {
    organizations,
    organizationId,
    setOrganizationId,
    organization,
    capabilities,
    can,
    loading,
    refresh,
  };
}

"use client";

import { useRouter } from "next/navigation";
import * as React from "react";
import { GitCompareArrows, ListChecks, Pencil, Trash2 } from "lucide-react";

import {
  apiErrorMessage,
  weddingOsApi,
  type OperationResource,
} from "@/lib/api/client";
import { useWorkspace } from "@/lib/api/workspace-context";
import { useDeferredLoad } from "@/lib/hooks/use-deferred-load";
import {
  Badge,
  Button,
  Card,
  CardContent,
  ConfirmDialog,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  Table,
  TBody,
  TD,
  TH,
  THead,
  TR,
  useToast,
} from "@/components/ui";

export default function ShortlistsPage() {
  const { currentWorkspace, demoMode, bootstrap } = useWorkspace();
  const router = useRouter();
  const { toast } = useToast();
  const [lists, setLists] = React.useState<OperationResource[]>([]);
  const [profiles, setProfiles] = React.useState<OperationResource[]>([]);
  const [active, setActive] = React.useState<string | null>(null);
  const [renaming, setRenaming] = React.useState(false);
  const [name, setName] = React.useState("");
  const [deleting, setDeleting] = React.useState(false);
  const [saving, setSaving] = React.useState(false);
  const canManage = (bootstrap?.membership.capabilities ?? []).includes(
    "marketplace.shortlist",
  );
  const load = React.useCallback(async () => {
    if (!currentWorkspace || demoMode) return;
    try {
      const shortlists = await weddingOsApi.vendorShortlists(
        currentWorkspace.id,
      );
      const ids = [
        ...new Set(
          shortlists.items.flatMap((list) =>
            Array.isArray(list.vendors)
              ? list.vendors.map((v) => String(v.vendorOrganizationId))
              : [],
          ),
        ),
      ];
      const rows: OperationResource[] = [];
      for (let i = 0; i < ids.length; i += 50)
        rows.push(
          ...(
            await weddingOsApi.marketplaceVendors({
              ids: ids.slice(i, i + 50).join(","),
              limit: 50,
            })
          ).items,
        );
      setLists(shortlists.items);
      setProfiles(rows);
      setActive((current) => current ?? shortlists.items[0]?.id ?? null);
    } catch (error) {
      toast({
        title: "Listele scurte nu au putut fi încărcate",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  }, [currentWorkspace, demoMode, toast]);
  useDeferredLoad(load);
  const list = lists.find((item) => item.id === active) ?? null;
  const vendorIds = new Set(
    (Array.isArray(list?.vendors)
      ? (list.vendors as OperationResource[])
      : []
    ).map((item) => String(item.vendorOrganizationId)),
  );
  const compared: OperationResource[] = Array.from(
    vendorIds,
    (id) =>
      profiles.find((p) => p.vendorOrganizationId === id) ?? {
        id,
        version: 0,
        vendorOrganizationId: id,
        headline: "Profil indisponibil",
      },
  );
  const remove = async (vendorId: string) => {
    if (!currentWorkspace || !list) return;
    try {
      await weddingOsApi.setShortlistVendor(
        currentWorkspace.id,
        list.id,
        vendorId,
        false,
      );
      await load();
      toast({ title: "Furnizor eliminat din listă", variant: "success" });
    } catch (error) {
      toast({
        title: "Lista nu a fost actualizată",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };
  const rename = async () => {
    if (!currentWorkspace || !list || !name.trim()) return;
    setSaving(true);
    try {
      const updated = await weddingOsApi.updateVendorShortlist(
        currentWorkspace.id,
        list.id,
        list.version,
        { name: name.trim() },
      );
      await load();
      setActive(updated.id);
      setRenaming(false);
      toast({ title: "Lista scurtă a fost redenumită", variant: "success" });
    } catch (error) {
      toast({
        title: "Lista nu a fost redenumită",
        description: apiErrorMessage(error),
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };
  const removeList = async () => {
    if (!currentWorkspace || !list) return;
    setSaving(true);
    try {
      await weddingOsApi.deleteVendorShortlist(
        currentWorkspace.id,
        list.id,
        list.version,
      );
      setActive(null);
      setDeleting(false);
      await load();
      toast({ title: "Lista scurtă a fost ștearsă", variant: "success" });
    } catch (error) {
      toast({
        title: "Lista nu a fost ștearsă",
        description: apiErrorMessage(error),
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };
  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader
        title="Liste scurte & comparații"
        description="Compară tarifele, verificarea și timpul de răspuns al furnizorilor salvați."
        actions={
          <>
            {list && canManage && !demoMode ? (
              <>
                <Button
                  variant="outline"
                  size="icon-sm"
                  aria-label="Redenumește lista scurtă"
                  onClick={() => {
                    setName(String(list.name));
                    setRenaming(true);
                  }}
                >
                  <Pencil className="size-4" />
                </Button>
                <Button
                  variant="outline"
                  size="icon-sm"
                  aria-label="Șterge lista scurtă"
                  onClick={() => setDeleting(true)}
                >
                  <Trash2 className="size-4 text-danger" />
                </Button>
              </>
            ) : null}
          </>
        }
      />
      {lists.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title="Nicio listă scurtă"
          description="Selectează favorite și creează o listă scurtă persistentă."
          action={{
            label: "Deschide favorite",
            onClick: () => router.push("/favorites"),
          }}
        />
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {lists.map((item) => (
              <Button
                key={item.id}
                size="sm"
                variant={item.id === active ? "primary" : "outline"}
                onClick={() => setActive(item.id)}
              >
                {String(item.name)}{" "}
                <Badge variant="neutral">
                  {Array.isArray(item.vendors) ? item.vendors.length : 0}
                </Badge>
              </Button>
            ))}
          </div>
          {compared.length === 0 ? (
            <EmptyState
              icon={GitCompareArrows}
              title="Lista este goală"
              description="Adaugă furnizori din favorite sau marketplace."
            />
          ) : (
            <Card>
              <CardContent className="p-0">
                <Table minWidth="760px">
                  <THead>
                    <TR>
                      <TH>Criteriu</TH>
                      {compared.map((vendor) => (
                        <TH key={vendor.id}>{String(vendor.headline)}</TH>
                      ))}
                    </TR>
                  </THead>
                  <TBody>
                    <TR>
                      <TD className="font-medium">Categorii</TD>
                      {compared.map((vendor) => (
                        <TD key={vendor.id}>
                          {Array.isArray(vendor.categories)
                            ? vendor.categories.map(String).join(", ")
                            : "Nespecificat"}
                        </TD>
                      ))}
                    </TR>
                    <TR>
                      <TD className="font-medium">Preț public</TD>
                      {compared.map((vendor) => (
                        <TD key={vendor.id}>
                          {!vendor.slug
                            ? "—"
                            : vendor.startingPriceMinor != null
                              ? (
                                  Number(vendor.startingPriceMinor) / 100
                                ).toLocaleString("ro-RO", {
                                  style: "currency",
                                  currency: String(vendor.currency),
                                })
                              : "La cerere"}
                        </TD>
                      ))}
                    </TR>
                    <TR>
                      <TD className="font-medium">Verificare</TD>
                      {compared.map((vendor) => (
                        <TD key={vendor.id}>
                          <Badge
                            variant={
                              vendor.verificationStatus === "VERIFIED"
                                ? "success"
                                : "neutral"
                            }
                          >
                            {!vendor.slug
                              ? "—"
                              : vendor.verificationStatus === "VERIFIED"
                                ? "Verificat"
                                : "Neverificat"}
                          </Badge>
                        </TD>
                      ))}
                    </TR>
                    <TR>
                      <TD className="font-medium">Timp răspuns public</TD>
                      {compared.map((vendor) => (
                        <TD key={vendor.id}>
                          {String(vendor.responseTimeLabel ?? "Nespecificat")}
                        </TD>
                      ))}
                    </TR>
                    <TR>
                      <TD className="font-medium">Acțiuni</TD>
                      {compared.map((vendor) => (
                        <TD key={vendor.id}>
                          <div className="flex gap-1">
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={!vendor.slug}
                              onClick={() =>
                                router.push(
                                  `/marketplace/${String(vendor.slug)}`,
                                )
                              }
                            >
                              Profil
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              disabled={!canManage}
                              onClick={() =>
                                void remove(String(vendor.vendorOrganizationId))
                              }
                            >
                              Elimină
                            </Button>
                          </div>
                        </TD>
                      ))}
                    </TR>
                  </TBody>
                </Table>
              </CardContent>
            </Card>
          )}
        </>
      )}
      <Modal
        open={renaming}
        onClose={() => setRenaming(false)}
        title="Redenumește lista scurtă"
        footer={
          <>
            <Button variant="ghost" onClick={() => setRenaming(false)}>
              Renunță
            </Button>
            <Button
              loading={saving}
              disabled={!name.trim()}
              onClick={() => void rename()}
            >
              Salvează
            </Button>
          </>
        }
      >
        <Field label="Nume">
          <Input
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </Field>
      </Modal>
      <ConfirmDialog
        open={deleting}
        onClose={() => setDeleting(false)}
        onConfirm={() => void removeList()}
        title="Ștergi lista scurtă?"
        description="Lista și comparația ei vor fi eliminate. Furnizorii salvați în Favorite rămân neschimbați."
        confirmLabel="Șterge lista"
        destructive
        loading={saving}
      />
    </div>
  );
}

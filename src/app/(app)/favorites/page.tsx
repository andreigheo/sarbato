"use client";

import * as React from "react";
import { FolderPlus, Heart } from "lucide-react";
import { useRouter } from "next/navigation";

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
  Checkbox,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  useToast,
} from "@/components/ui";

export default function FavoritesPage() {
  const router = useRouter();
  const { currentWorkspace, demoMode } = useWorkspace();
  const { toast } = useToast();
  const [items, setItems] = React.useState<OperationResource[]>([]);
  const [shortlists, setShortlists] = React.useState<OperationResource[]>([]);
  const [selected, setSelected] = React.useState<string[]>([]);
  const [open, setOpen] = React.useState(false);
  const [name, setName] = React.useState("");
  const load = React.useCallback(async () => {
    if (!currentWorkspace || demoMode) return;
    try {
      const [favorites, lists] = await Promise.all([
        weddingOsApi.vendorFavorites(currentWorkspace.id),
        weddingOsApi.vendorShortlists(currentWorkspace.id),
      ]);
      setItems(favorites.items);
      setShortlists(lists.items);
    } catch (error) {
      toast({
        title: "Favoritele nu au putut fi încărcate",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  }, [currentWorkspace, demoMode, toast]);
  useDeferredLoad(load);
  const remove = async (vendorId: string) => {
    if (!currentWorkspace) return;
    try {
      await weddingOsApi.setVendorFavorite(
        currentWorkspace.id,
        vendorId,
        false,
      );
      setSelected((previous) => previous.filter((id) => id !== vendorId));
      await load();
    } catch (error) {
      toast({
        title: "Favoritul nu a fost eliminat",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };
  const create = async () => {
    if (!currentWorkspace) return;
    try {
      const list = await weddingOsApi.createVendorShortlist(
        currentWorkspace.id,
        { name, category: null },
      );
      for (const vendorId of selected)
        await weddingOsApi.setShortlistVendor(
          currentWorkspace.id,
          list.id,
          vendorId,
          true,
        );
      setOpen(false);
      setName("");
      setSelected([]);
      await load();
      toast({ title: "Lista scurtă a fost creată", variant: "success" });
    } catch (error) {
      toast({
        title: "Lista nu a fost creată",
        description: apiErrorMessage(error),
        variant: "error",
      });
    }
  };
  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader
        title="Favorite"
        description="Compară tarifele și disponibilitatea cu cele de la salvare."
        actions={
          <Button
            size="sm"
            disabled={!selected.length}
            onClick={() => setOpen(true)}
          >
            <FolderPlus className="size-4" />
            Listă scurtă ({selected.length})
          </Button>
        }
      />
      {items.length === 0 ? (
        <EmptyState
          icon={Heart}
          title="Niciun favorit"
          description="Salvează profiluri publicate din marketplace."
          action={{
            label: "Explorează marketplace",
            onClick: () => router.push("/marketplace"),
          }}
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => (
            <Card key={item.id}>
              <CardContent className="p-4">
                <div className="flex items-start gap-3">
                  <Checkbox
                    disabled={Boolean(item.unavailable)}
                    aria-label={String(item.headline)}
                    checked={selected.includes(
                      String(item.vendorOrganizationId),
                    )}
                    onCheckedChange={() =>
                      setSelected((current) =>
                        current.includes(String(item.vendorOrganizationId))
                          ? current.filter(
                              (id) => id !== item.vendorOrganizationId,
                            )
                          : [...current, String(item.vendorOrganizationId)],
                      )
                    }
                  />
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-ink">
                      {String(item.headline)}
                    </p>
                    <p className="text-xs text-muted">
                      {Array.isArray(item.categories)
                        ? item.categories.map(String).join(", ")
                        : "Furnizor"}
                    </p>
                    {!item.unavailable ? <FavoriteInfo item={item} /> : null}
                  </div>
                </div>
                <div className="mt-3 flex gap-2">
                  <Button
                    size="sm"
                    disabled={Boolean(item.unavailable)}
                    variant="outline"
                    onClick={() =>
                      router.push(`/marketplace/${String(item.slug)}`)
                    }
                  >
                    Profil
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      void remove(String(item.vendorOrganizationId))
                    }
                  >
                    Elimină
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title="Listă scurtă nouă"
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>
              Renunță
            </Button>
            <Button
              disabled={name.trim().length < 2}
              onClick={() => void create()}
            >
              Creează și adaugă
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
        <p className="mt-3 text-xs text-muted">
          Vor fi adăugați {selected.length} furnizori. Există deja{" "}
          {shortlists.length} liste persistente.
        </p>
      </Modal>
    </div>
  );
}

function FavoriteInfo({ item }: { item: OperationResource }) {
  const old = item.snapshot as {
    price: string | null;
    currency: string;
    availability: string;
    eventDate: string | null;
  } | null;
  const price = (amount: unknown, currency: unknown) =>
    amount == null
      ? "La cerere"
      : (Number(amount) / 100).toLocaleString("ro-RO", {
          style: "currency",
          currency: String(currency),
        });
  const status = (key: unknown) =>
    ({
      AVAILABLE: "Disponibil",
      UNAVAILABLE: "Indisponibil",
      TENTATIVE: "Rezervare provizorie",
    })[String(key)] ?? "Disponibilitate necunoscută";
  const current = price(item.startingPriceMinor, item.currency);
  const before = old ? price(old.price, old.currency) : null;
  return (
    <div className="mt-2 space-y-1 text-sm">
      <p>{current}</p>
      {before && current !== before ? <p>La salvare · {before}</p> : null}
      {item.eventDate ? (
        <p>
          {status(item.availabilityStatus)} ·{" "}
          {String(item.eventDate).slice(0, 10)}
        </p>
      ) : null}
      {old &&
      old.eventDate &&
      old.eventDate === item.eventDate &&
      old.availability !== item.availabilityStatus ? (
        <p>La salvare · {status(old.availability)}</p>
      ) : null}
      {item.verificationStatus === "VERIFIED" ? (
        <Badge variant="success">Verificat</Badge>
      ) : null}
    </div>
  );
}

const family = [
  [
    "Ana Pop",
    "Participă",
    "Masa 4",
    "Vegetarian · fără nuci",
    "Ruta A",
    "Camera 12",
  ],
  ["Mihai Pop", "Participă", "Masa 4", "Clasic", "Ruta A", "Camera 12"],
  [
    "Ioana Pop",
    "Indecisă",
    "Fără masă",
    "Meniu neconfirmat",
    "Fără transport",
    "Fără cazare",
  ],
];

export function DemoSummary() {
  return (
    <section className="rounded-xl border border-line bg-surface p-5">
      <h2 className="font-semibold">Familia Pop · exemplu demo</h2>
      <p className="mb-3 text-sm text-muted">
        Invitație de familie deschisă · 2 participări confirmate din 3. Date
        fictive, doar pentru vizualizare.
      </p>
      {family.map(([name, ...details]) => (
        <div
          key={name}
          className="grid gap-1 border-t border-line py-3 text-sm sm:grid-cols-3 lg:grid-cols-6"
        >
          <strong>{name}</strong>
          {details.map((value) => (
            <span key={value}>{value}</span>
          ))}
        </div>
      ))}
    </section>
  );
}

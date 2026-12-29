import {
  updateInvitationSection,
  type InvitationSection,
} from "./editor-model";

const months =
  "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split(
    " ",
  );
const pad = (n: number) => String(n).padStart(2, "0");

// Calendar dates are local to the event. Never round-trip them through a time zone.
function coverDate(value: unknown) {
  const raw = String(value).trim().toLowerCase();
  const ro = /^(\d{1,2})\s+([a-z]+)\s+(\d{4})$/.exec(raw);
  const iso = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
  const numeric = /^(\d{1,2})[./](\d{1,2})[./](\d{4})$/.exec(raw);
  const year = Number(ro?.[3] ?? numeric?.[3] ?? iso?.[1]);
  const month = ro
    ? months.indexOf(ro[2]) + 1
    : Number(numeric?.[2] ?? iso?.[2]);
  const day = Number(ro?.[1] ?? numeric?.[1] ?? iso?.[3]);
  if (!(
    year >= 1000 &&
    month >= 1 &&
    month <= 12 &&
    day > 0 &&
    day <= new Date(Date.UTC(year, month, 0)).getUTCDate()
  ))
    return;
  return [year, pad(month), pad(day)].join("-");
}

export function editInvitationSection(
  sections: InvitationSection[],
  id: string,
  update: Partial<InvitationSection>,
) {
  const changed = sections.map((section) =>
    section.id === id ? updateInvitationSection(section, update) : section,
  );
  if (!update.content) return changed;
  const source = sections.find((section) => section.id === id);
  if (!source || (source.type !== "hero" && source.type !== "countdown"))
    return changed;
  const { date, hour } = update.content;
  const dateChanged = date !== source.content.date;
  const timeChanged = hour !== source.content.hour;
  if (!dateChanged && !timeChanged) return changed;

  // Multiple covers or timers may intentionally describe different events.
  const covers = sections.filter((s) => s.type === "hero");
  const timers = sections.filter((s) => s.type === "countdown");
  if (covers.length !== 1 || timers.length !== 1) return changed;
  const fromCover = source.type === "hero";
  const target = fromCover ? timers[0] : covers[0];
  const content = { ...target.content };
  const time = String(hour ?? "").trim();
  if (fromCover) {
    const current = String(content.date ?? "");
    const day = dateChanged ? coverDate(date) : current.slice(0, 10);
    if (!day || !/^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(current)) return changed;
    if (timeChanged && !/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return changed;
    content.date = day + "T" + (timeChanged ? time : current.slice(11));
  } else {
    const [day, nextTime] = String(date).split("T");
    if (!coverDate(day) || !nextTime) return changed;
    const previous = String(source.content.date ?? "");
    if (
      day !== previous.slice(0, 10) &&
      coverDate(content.date) === previous.slice(0, 10)
    ) {
      const [year, month, number] = day.split("-");
      content.date = String(content.date).includes("-")
        ? day
        : String(content.date).includes(".")
          ? [number, month, year].join(".")
          : String(content.date).includes("/")
            ? [number, month, year].join("/")
            : [Number(number), months[Number(month) - 1], year].join(" ");
    }
    if (content.hour && content.hour === previous.slice(11, 16))
      content.hour = nextTime.slice(0, 5);
  }
  return changed.map((section) =>
    section === target
      ? updateInvitationSection(section, { content })
      : section,
  );
}

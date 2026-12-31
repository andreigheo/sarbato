"use client";

import Image from "next/image";
import { useId, useState, type ReactNode } from "react";
import {
  ArrowRight,
  ArrowUp,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Star,
  List,
  RotateCcw,
} from "lucide-react";
import { Avatar, Button } from "@/components/ui";
import {
  heroInvitation,
  productFirstControlRoom as copy,
} from "@/content/marketing/sarbato";
import { PreviewLink, useInvitationPreview } from "./invitation-preview";
import layout from "./product-first-control-room.module.css";
import styles from "./product-examples.module.css";

function Example({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div
      className={`${layout.productPanel} ${styles.example}`}
      role="region"
      aria-label={title}
      data-demo-content
    >
      <div className={styles.heading}>
        <h3>{title}</h3>
        <span>{copy.example}</span>
      </div>
      {children}
    </div>
  );
}

export function PlanningSurface() {
  const { planning } = copy.chapters;
  const [calendar, setCalendar] = useState(false);
  return (
    <Example title={planning.surfaceTitle}>
      <div className={styles.switcher}>
        <button
          type="button"
          aria-pressed={!calendar}
          onClick={() => setCalendar(false)}
        >
          <List aria-hidden />
          {planning.list}
        </button>
        <button
          type="button"
          aria-pressed={calendar}
          onClick={() => setCalendar(true)}
        >
          <CalendarDays aria-hidden />
          {planning.calendar}
        </button>
      </div>
      {calendar ? (
        <ol className={styles.agenda}>
          {planning.rows.map((row) => (
            <li key={row.task}>
              <time>
                <strong>{row.day}</strong>
                {planning.month}
              </time>
              <span>
                <b>{row.task}</b>
                {row.owner}
              </span>
              <span className={styles.badge} data-tone={row.tone}>
                {row.status}
              </span>
            </li>
          ))}
        </ol>
      ) : (
        <table className={styles.plan}>
          <thead>
            <tr>
              {planning.columns.map((label) => (
                <th key={label}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {planning.rows.map((row) => (
              <tr key={row.task}>
                <th scope="row">{row.task}</th>
                <td>{row.owner}</td>
                <td>
                  {row.day} {planning.month.toLocaleLowerCase("ro")}
                </td>
                <td>
                  <span className={styles.badge} data-tone={row.tone}>
                    {row.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Example>
  );
}

export function GuestsSurface() {
  const { confirmed } = useInvitationPreview();
  const { guests } = copy.chapters;
  const rows = [
    { name: heroInvitation.guest, segment: guests.segment, confirmed },
    ...guests.others,
  ];

  return (
    <Example title={guests.surfaceTitle}>
      <table className={styles.guests}>
        <thead>
          <tr>
            {guests.columns.map((label) => (
              <th key={label}>{label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((guest) => (
            <tr key={guest.name}>
              <th scope="row">
                <span className={styles.person}>
                  <Avatar name={guest.name} size="sm" />
                  {guest.name}
                </span>
              </th>
              <td>{guest.segment}</td>
              <td>
                {guest.confirmed ? (
                  <span className={styles.confirmed}>
                    <Check aria-hidden />
                    {guests.confirmed}
                  </span>
                ) : (
                  <span className={styles.waiting}>
                    <Clock3 aria-hidden />
                    {guests.waiting}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className={styles.action}>
        <PreviewLink view="invitation">
          {confirmed ? guests.back : guests.try}
          <ArrowUp aria-hidden />
        </PreviewLink>
      </div>
    </Example>
  );
}

const { commerce, operations } = copy.chapters;

function BudgetRow({
  label,
  stage,
  mobileStatus,
}: {
  label: string;
  stage: 0 | 1 | 2;
  mobileStatus?: string;
}) {
  return (
    <li data-selected={Boolean(mobileStatus)}>
      <span>{label}</span>
      <span className={styles.meter} aria-hidden>
        {commerce.stages.map((name, i) => (
          <i key={name} data-filled={i <= stage} />
        ))}
      </span>
      <strong className={mobileStatus ? styles.wideOnly : undefined}>
        {commerce.stages[stage]}
      </strong>
      {mobileStatus && (
        <strong className={styles.mobileOnly}>{mobileStatus}</strong>
      )}
    </li>
  );
}

export function CommerceSurface() {
  const { vendors, mobile } = commerce;
  const budgetId = useId();
  const [expanded, setExpanded] = useState(false);
  const [selected, setSelected] = useState(0);
  const [filtered, setFiltered] = useState(false);
  const [accepted, setAccepted] = useState(() =>
    vendors.map((_, i) => i === 0),
  );
  function stepVendor(offset: number) {
    setFiltered(false);
    setSelected((selected + offset + vendors.length) % vendors.length);
  }
  const active = accepted[selected];
  const values = active ? commerce.after : commerce.before;
  const rows = [
    { label: commerce.availability, cells: vendors.map((v) => v.availability) },
    {
      label: commerce.rating,
      cells: vendors.map((v) => (
        <span
          className={styles.rating}
          role="img"
          aria-label={v.stars + " " + commerce.starsLabel}
          key={v.name}
        >
          {Array.from({ length: 5 }, (_, i) => (
            <Star aria-hidden key={i} data-filled={i < v.stars} />
          ))}
        </span>
      )),
    },
    { label: commerce.paymentTerm, cells: vendors.map((v) => v.term) },
    {
      label: commerce.offer,
      cells: vendors.map((v, i) => (
        <span
          key={v.name}
          className={styles.badge}
          data-tone={accepted[i] ? "done" : "todo"}
        >
          {accepted[i] ? commerce.after[0] : commerce.before[0]}
        </span>
      )),
    },
  ];
  return (
    <Example title={commerce.surfaceTitle}>
      <div className={styles.commerce}>
        <div className={styles.compare}>
          <div className={styles.pager}>
            <button
              type="button"
              aria-label={commerce.previousVendor}
              onClick={() => stepVendor(-1)}
            >
              <ChevronLeft aria-hidden />
            </button>
            <div aria-live="polite" aria-atomic="true">
              <strong>{vendors[selected].name}</strong>
              <small>{vendors[selected].category}</small>
            </div>
            <button
              type="button"
              aria-label={commerce.nextVendor}
              onClick={() => stepVendor(1)}
            >
              <ChevronRight aria-hidden />
            </button>
          </div>
          <div className={styles.dots} aria-hidden>
            {vendors.map((v, i) => (
              <i key={v.name} data-selected={selected === i} />
            ))}
          </div>
          <table className={styles.matrix} aria-label={commerce.surfaceTitle}>
            <thead>
              <tr>
                <td>
                  <select
                    aria-label={commerce.categoryFilter}
                    value={filtered ? selected : ""}
                    onChange={(event) => {
                      const category = event.currentTarget.value;
                      setFiltered(category !== "");
                      if (category !== "") setSelected(Number(category));
                    }}
                  >
                    <option value="">{commerce.allCategories}</option>
                    {vendors.map((vendor, i) => (
                      <option key={vendor.category} value={i}>
                        {vendor.category}
                      </option>
                    ))}
                  </select>
                </td>
                {vendors.map((v, i) => (
                  <th
                    key={v.name}
                    hidden={filtered && selected !== i}
                    scope="col"
                    data-selected={selected === i}
                  >
                    <button
                      type="button"
                      aria-pressed={selected === i}
                      onClick={() => setSelected(i)}
                    >
                      {v.name}
                      <small>{v.category}</small>
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.label}>
                  <th scope="row">{row.label}</th>
                  {row.cells.map((cell, i) => (
                    <td
                      key={vendors[i].name}
                      hidden={filtered && selected !== i}
                      data-selected={selected === i}
                    >
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className={styles.budget}>
          <div>
            <strong>{commerce.budget}</strong>
            <b className={styles.wideOnly} data-active={active}>
              {values[3]}
            </b>
            <button
              type="button"
              className={styles.toggleBudget}
              aria-controls={budgetId}
              aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}
            >
              {expanded ? mobile.collapse : mobile.showAll}
              <ChevronDown aria-hidden />
            </button>
          </div>
          <ul
            id={budgetId}
            data-expanded={expanded}
            aria-live="polite"
            aria-atomic="true"
          >
            <BudgetRow label={commerce.venue} stage={2} />
            {vendors.map((v, i) => (
              <BudgetRow
                key={v.category}
                label={v.category}
                stage={accepted[i] ? 1 : 0}
                mobileStatus={
                  selected === i
                    ? active
                      ? mobile.reserved
                      : mobile.unreserved
                    : undefined
                }
              />
            ))}
          </ul>
        </div>
      </div>
      <div className={styles.offerFooter}>
        <dl aria-live="polite" aria-atomic="true">
          {[commerce.offer, commerce.booking, commerce.contract].map(
            (label, i) => (
              <div key={label} className={i === 0 ? "sr-only" : undefined}>
                {active && <Check aria-hidden />}
                <dt>{label}</dt>
                <dd>
                  {i === 2 ? (
                    <>
                      <span className={styles.wideOnly}>{values[i]}</span>
                      <span className={styles.mobileOnly}>
                        {active ? mobile.contractAdded : mobile.contractPending}
                      </span>
                    </>
                  ) : (
                    values[i]
                  )}
                </dd>
              </div>
            ),
          )}
        </dl>
        <button
          type="button"
          onClick={() =>
            setAccepted((prev) =>
              prev.map((value, i) => (selected === i ? !value : value)),
            )
          }
        >
          <span className={styles.wideOnly}>
            {active ? commerce.showBefore : commerce.showAfter}
          </span>
          {active ? <RotateCcw aria-hidden /> : <ArrowRight aria-hidden />}
          <span className={styles.mobileOnly}>
            {active ? mobile.showBefore : mobile.showAfter}
          </span>
        </button>
      </div>
    </Example>
  );
}

type RosterData = typeof operations.team | typeof operations.suppliers;
type Member = RosterData["members"][number];

function Portrait({ member }: { member: Member }) {
  return "photo" in member ? (
    <Image
      alt=""
      width={32}
      height={32}
      unoptimized
      src={`/marketing/operations/${member.photo}.png`}
    />
  ) : (
    <Avatar name={member.name} size="sm" />
  );
}

function Roster({ group }: { group: RosterData }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <div className={styles.roster}>
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}
      >
        <span className={styles.stack}>
          {group.members
            .filter((member) => !("away" in member && member.away))
            .map((member) => (
              <Portrait key={member.name} member={member} />
            ))}
        </span>
        <strong>{group.title}</strong>
        <span className={styles.expand}>
          {expanded ? operations.collapse : group.expand}
        </span>
        <span className={styles.summary}>{group.summary}</span>
        <ChevronDown aria-hidden />
      </button>
      <ul>
        {group.members
          .slice(0, expanded ? group.members.length : 3)
          .map((member) => (
            <li key={member.name}>
              <Portrait member={member} />
              <span>
                <strong>{member.name}</strong>
                <small>{member.role}</small>
              </span>
              <span
                className={styles.presence}
                data-away={"away" in member && member.away}
              >
                {member.status}
              </span>
            </li>
          ))}
      </ul>
    </div>
  );
}

export function OperationsSurface() {
  const [index, setIndex] = useState(0);
  const moments = heroInvitation.moments;
  const lastPair = index === moments.length - 2;
  return (
    <Example title={heroInvitation.schedule}>
      <ol className={styles.program} aria-live="polite" aria-atomic="true">
        {moments.map((moment, i) => (
          <li
            key={moment.time}
            aria-current={i === index ? "step" : undefined}
            data-done={i < index}
          >
            <time dateTime={moment.time}>{moment.time}</time>
            <span className={styles.stop} aria-hidden>
              {i < index && <Check />}
            </span>
            <strong>{moment.title}</strong>
            <small>
              {i < index
                ? operations.done
                : i === index
                  ? operations.now
                  : i === index + 1
                    ? operations.next
                    : null}
            </small>
          </li>
        ))}
      </ol>
      <div className={styles.momentSummary} aria-hidden>
        <span>
          <b>{operations.now}</b> {moments[index].title}
        </span>
        <span>
          <b>{operations.next}</b> {moments[index + 1].title}
        </span>
      </div>
      <div className={styles.rosters}>
        <Roster group={operations.team} />
        <Roster group={operations.suppliers} />
      </div>
      <div className={styles.advance}>
        <Button
          type="button"
          onClick={() => setIndex(lastPair ? 0 : index + 1)}
        >
          {lastPair ? operations.restart : operations.advance}
          {lastPair ? <RotateCcw aria-hidden /> : <ArrowRight aria-hidden />}
        </Button>
      </div>
    </Example>
  );
}

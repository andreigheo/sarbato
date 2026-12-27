import { useInvitationPreview } from "./invitation-preview";
import { useEffect, useRef } from "react";
import { ArrowDown, ArrowUpRight, Undo2 } from "lucide-react";
import Image from "next/image";
import { heroInvitation as copy } from "@/content/marketing/sarbato";
import styles from "./hero-assembly-invitation.module.css";

export function HeroAssemblyInvitation() {
  const { confirmed, setConfirmed } = useInvitationPreview();
  const program = useRef<HTMLElement>(null);
  const reply = useRef<HTMLElement>(null);

  // Keep the answer in view if the phone changes size while the guest list is open.
  useEffect(() => {
    const section = reply.current;
    const scroller = section?.parentElement;
    if (!confirmed || !section || !scroller) return;
    const observer = new ResizeObserver(() => {
      scroller.scrollTop = section.offsetTop;
    });
    observer.observe(scroller);
    return () => observer.disconnect();
  }, [confirmed]);

  function showSection(section: HTMLElement | null) {
    if (!section) return;
    section.focus({ preventScroll: true });
    section.parentElement?.scrollTo({
      top: section.offsetTop,
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }

  const [first, second] = confirmed ? copy.thanks : copy.question;

  return (
    <article
      className={styles.invitation}
      data-invitation-renderer
      aria-label={copy.label}
      tabIndex={0}
    >
      <section className={styles.cover}>
        <EventScene scene="stage" />
        <h2>{copy.event}</h2>
        <div className={styles.details}>
          <p>{copy.date}</p>
          <p>{copy.venue}</p>
        </div>
        <button
          className={styles.next}
          type="button"
          onClick={() => showSection(program.current)}
        >
          {copy.schedule} <ArrowDown aria-hidden />
        </button>
      </section>

      <section
        className={styles.program}
        ref={program}
        data-program
        tabIndex={-1}
      >
        <h3>{copy.schedule}</h3>
        <ol>
          {copy.moments.map(({ time, title, scene }) => (
            <li key={time}>
              <div>
                <time dateTime={time}>{time}</time>
                {title}
              </div>
              <EventScene scene={scene} />
            </li>
          ))}
        </ol>
        <button
          className={styles.next}
          type="button"
          onClick={() => showSection(reply.current)}
        >
          {copy.respond} <ArrowDown aria-hidden />
        </button>
      </section>

      <section className={styles.rsvp} ref={reply} tabIndex={-1}>
        <EventScene scene="dinner" />
        <div role="status" aria-atomic="true">
          <h3 key={first}>
            {first} <em>{second}</em>
          </h3>
          <p>{copy.meeting}</p>
          <p>{copy.venue}</p>
        </div>
        <button
          type="button"
          className={styles.reply}
          data-confirmed={confirmed}
          onClick={() => setConfirmed(!confirmed)}
        >
          {confirmed ? (
            <>
              <Undo2 aria-hidden />
              {copy.reset}
            </>
          ) : (
            <>
              {copy.yes}
              <ArrowUpRight aria-hidden />
            </>
          )}
        </button>
        <small>{copy.notice}</small>
      </section>
    </article>
  );
}

function EventScene({
  scene,
}: {
  scene: "stage" | (typeof copy.moments)[number]["scene"];
}) {
  return (
    <figure
      aria-hidden
      className={`${styles.scene} ${styles[`scene_${scene}`]}`}
    >
      <Image
        width={864}
        height={1821}
        loading="eager"
        src="/invitation-art/the-assembly-scenes-v1.png"
        alt=""
        draggable={false}
        decoding="async"
      />
    </figure>
  );
}

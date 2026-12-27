import Link from "next/link";
import Image from "next/image";
import { Suspense, type ReactNode } from "react";
import {
  ArrowRight,
  Building2,
  CalendarCheck2,
  CalendarDays,
  ChartNoAxesColumnIncreasing,
  CheckCheck,
  CheckCircle2,
  ChevronDown,
  CreditCard,
  Headphones,
  HeartPulse,
  Home,
  LayoutDashboard,
  Mail,
  MessagesSquare,
  RadioTower,
  Search,
  Settings,
  ShoppingCart,
  SquareCheckBig,
  Store,
  UserRoundPlus,
  UsersRound,
  WalletMinimal,
} from "lucide-react";
import {
  assuranceItems,
  primaryCta,
  productFirstControlRoom as copy,
  secondaryCta,
  serviceMarquee,
} from "@/content/marketing/sarbato";
import {
  fallbackProductProof,
  hasPublishablePublicProof,
  type MarketingProductProof,
} from "@/lib/marketing/product-proof-normalizer";
import { PreviewLink, InvitationPreview } from "./invitation-preview";
import { PlanningSurface, GuestsSurface, CommerceSurface, OperationsSurface } from "./product-examples";
import { HeroThread } from "./hero-thread";
import { HeroShowcaseCycle } from "./hero-showcase-cycle";
import { FaqSection } from "./faq-section";
import { PricingSection } from "./pricing-section";
import { StoryThreads } from "./story-threads";
import styles from "./product-first-control-room.module.css";

const stageIcons = [
  LayoutDashboard,
  UserRoundPlus,
  CheckCheck,
  Headphones,
  Building2,
  WalletMinimal,
  CalendarCheck2,
] as const;

const railIcons = [
  Home,
  CalendarDays,
  UsersRound,
  SquareCheckBig,
  MessagesSquare,
  CreditCard,
  ChartNoAxesColumnIncreasing,
  Settings,
] as const;

const metricIcons = {
  rsvp: CheckCircle2,
  budget: WalletMinimal,
  activities: HeartPulse,
  suppliers: Store,
} as const;

const chapterIcons = {
  planning: CalendarDays,
  guests: UsersRound,
  commerce: ShoppingCart,
  operations: RadioTower,
} as const;

const toneClass = {
  plum: styles.tonePlum,
  sage: styles.toneSage,
  sun: styles.toneSun,
  coral: styles.toneCoral,
  ink: styles.toneInk,
} as const;

export function ProductFirstControlRoom({
  proof,
}: {
  proof: Promise<MarketingProductProof>;
}) {
  return (
    <div className={styles.page} data-concept="product-first-control-room-v1">
      <InvitationPreview>
        <section
          className={styles.hero}
          data-hero-thread-space
          aria-labelledby="control-room-title"
        >
          <div className={styles.heroCopy}>
            <p className={styles.category}>{copy.category}</p>
            <h1 id="control-room-title" className={styles.heroTitle}>
              {copy.titleLines.map((line, index) => (
                <span key={line}>
                  {index > 0 ? " " : null}
                  {line}
                </span>
              ))}
            </h1>
            <p className={styles.heroLead}>{copy.lead}</p>
            <div className={styles.heroActions}>
              <Link
                className={styles.primaryButton}
                href={primaryCta.href}
                data-hero-thread-start
              >
                {primaryCta.label}
              </Link>
              <PreviewLink className={styles.secondaryButton} view="dashboard">
                {secondaryCta.label}
              </PreviewLink>
            </div>
          </div>
          <HeroControlRoom proof={proof} />
          <HeroThread />
        </section>

        <AssuranceStrip />
        <ServiceMarquee />

        <section
          id="solutii"
          className={styles.storyStack}
          aria-labelledby="solutions-title"
        >
          <StoryThreads />
          <header className={styles.storyIntro}>
            <h2 id="solutions-title">{copy.solutionsIntro.title}</h2>
            <p>{copy.solutionsIntro.lead}</p>
          </header>
          <StorySection
            id={copy.chapters.planning.id}
            title={copy.chapters.planning.title}
            lead={copy.chapters.planning.lead}
            icon={chapterIcons.planning}
            tone="plum"
          >
            <PlanningSurface />
          </StorySection>

          <StorySection
            id={copy.chapters.guests.id}
            title={copy.chapters.guests.title}
            lead={copy.chapters.guests.lead}
            icon={chapterIcons.guests}
            tone="sage"
          >
            <GuestsSurface />
          </StorySection>

          <StorySection
            id={copy.chapters.commerce.id}
            title={copy.chapters.commerce.title}
            lead={
              <>
                <span className={styles.commerceLead}>{copy.chapters.commerce.lead}</span>
                <span className={styles.mobileCommerceLead}>{copy.chapters.commerce.mobile.lead}</span>
              </>
            }
            icon={chapterIcons.commerce}
            tone="sun"
            layout="reverse"
          >
            <CommerceSurface />
          </StorySection>

          <StorySection
            id={copy.chapters.operations.id}
            title={copy.chapters.operations.title}
            lead={copy.chapters.operations.lead}
            icon={chapterIcons.operations}
            tone="sage"
            layout="reverse"
            last
          >
            <OperationsSurface />
          </StorySection>
        </section>
      </InvitationPreview>
      <PricingSection />
      <FaqSection />

      <section id="despre" className={styles.finalCta} aria-labelledby="control-room-close">
        <h2 id="control-room-close">{copy.close.title}</h2>
        <div className={styles.finalActions}>
          <span className={styles.finalThread} aria-hidden>
            <svg
              aria-hidden
              focusable="false"
              preserveAspectRatio="none"
              viewBox="0 0 100 100"
            >
              <defs>
                <linearGradient id="final-thread-stroke" x1="0" x2="1" y1="0" y2="0">
                  <stop offset="0" stopColor="var(--final-border)" />
                  <stop offset="0.22" stopColor="var(--plum)" />
                </linearGradient>
              </defs>
              <path
                d="M 0 100 H 44 C 61 100 68 88 68 62 C 68 22 77 0 94 0 H 100"
                vectorEffect="non-scaling-stroke"
              />
            </svg>
            <i />
          </span>
          <Link className={styles.primaryButton} href={primaryCta.href}>
            {primaryCta.label}
          </Link>
          <Link className={styles.secondaryButton} href={secondaryCta.href}>
            {secondaryCta.label}
          </Link>
        </div>
      </section>
    </div>
  );
}

function AssuranceStrip() {
  const assuranceIcons = [
    <Image
      key="open-gate"
      src="/marketing/signature/open-gate.png"
      alt=""
      width={120}
      height={80}
      unoptimized
    />,
    <Image
      key="clear-view"
      src="/marketing/signature/clear-view.png"
      alt=""
      width={164}
      height={80}
      unoptimized
    />,
    <Image
      key="open-loop"
      src="/marketing/signature/open-loop.png"
      alt=""
      width={110}
      height={80}
      unoptimized
    />,
  ] as const;

  return (
    <section
      id="capabilitati"
      className={styles.assuranceStrip}
      aria-labelledby="assurance-title"
      data-testid="assurance-strip"
    >
      <div className={styles.assuranceSignature}>
        <SignatureKnot />
        <h2 id="assurance-title">
          Începe în{" "}
          <br />
          ritmul tău.
        </h2>
      </div>
      <ul
        className={styles.assuranceList}
        aria-label="De ce poți începe în ritmul tău"
      >
        {assuranceItems.map((item, index) => {
          return (
            <li
              key={item.title}
              className={styles.assuranceItem}
              data-testid="assurance-item"
              data-accent={item.accent}
            >
              <div className={styles.assuranceEntry}>
                <span className={styles.assuranceIcon} aria-hidden="true">
                  {assuranceIcons[index]}
                </span>
                <span className={styles.assuranceCopy}>
                  <strong>{item.title}</strong>
                  <span>{item.detail}</span>
                </span>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function SignatureKnot() {
  return (
    <Image
      className={styles.signatureKnot}
      src="/marketing/signature/signature-knot.png"
      alt=""
      width={116}
      height={80}
      unoptimized
    />
  );
}

function ServiceMarquee() {
  return (
    <section
      className={styles.serviceMarquee}
      aria-label="Capabilități Sarbato"
      data-testid="service-marquee"
    >
      <div className={styles.serviceMarqueeViewport}>
        <div className={styles.serviceMarqueeTrack} data-testid="service-marquee-track">
          {[0, 1].map((groupIndex) => (
            <ul
              key={groupIndex}
              className={styles.serviceMarqueeGroup}
              data-marquee-group
              aria-hidden={groupIndex === 1 ? "true" : undefined}
            >
              {serviceMarquee.map((service, itemIndex) => (
                <li
                  key={`${groupIndex}-${service}`}
                  className={styles.serviceMarqueeItem}
                  data-accent={itemIndex % 3}
                >
                  {service}
                </li>
              ))}
            </ul>
          ))}
        </div>
      </div>
    </section>
  );
}

type ProofProps = { proof: Promise<MarketingProductProof> };

async function ProofLabel({ proof }: ProofProps) {
  return hasPublishablePublicProof(await proof) ? copy.aggregateLabel : copy.previewLabel;
}

async function ResolvedMetrics({ proof }: ProofProps) {
  return <HeroMetrics proof={await proof} />;
}

function HeroControlRoom({ proof }: ProofProps) {
  return (
    <HeroShowcaseCycle
      dashboard={
        <section
          className={styles.controlRoom}
          aria-label="Product-first control room Sarbato"
        >
      <div className={styles.controlTopbar}>
        <span className={styles.controlMark} aria-hidden>
          S
        </span>
        <button className={styles.eventSelector} type="button" disabled aria-label="Eveniment demonstrativ">
          Eveniment demonstrativ
          <ChevronDown aria-hidden />
        </button>
        <span
          data-testid="showcase-label"
          className={styles.previewLabel}
        >
          <Suspense fallback={copy.previewLabel}>
            <ProofLabel proof={proof} />
          </Suspense>
        </span>
        <label className={styles.searchField}>
          <span className="sr-only">Caută în eveniment</span>
          <Search aria-hidden />
          <input type="search" disabled placeholder="Caută în eveniment" />
        </label>
      </div>

      <div className={styles.controlBody}>
        <nav className={styles.controlRail} aria-label="Module produs prezentate">
          {railIcons.map((Icon, index) => (
            <span key={index} className={index === 0 ? styles.railActive : undefined}>
              <Icon aria-hidden />
            </span>
          ))}
        </nav>

        <div className={styles.controlContent}>
          <h2>{copy.flowTitle}</h2>
          <div
            className={styles.flow}
            aria-label="Firul etapelor evenimentului"
          >
            <span className={styles.flowLine} aria-hidden />
            {copy.stages.map((stage, index) => {
              const Icon = stageIcons[index];
              return (
                <div
                  key={stage}
                  className={styles.flowStage}
                  data-stage-index={index + 1}
                >
                  <span className={styles.flowNode}>
                    <Icon aria-hidden />
                  </span>
                  <span>{stage}</span>
                </div>
              );
            })}
          </div>

          <div className={styles.recommendedAction}>
            <div>
              <p>{copy.recommendedAction.label}</p>
              <h3>{copy.recommendedAction.title}</h3>
              <span>{copy.recommendedAction.detail}</span>
            </div>
            <PreviewLink view="invitation">{copy.recommendedAction.action}</PreviewLink>
          </div>

          <div className={styles.mobileNextStep} aria-label="Următorul pas recomandat">
            <p>Următorul pas</p>
            <PreviewLink view="invitation">
              <span className={styles.mobileNextIcon} aria-hidden>
                <Mail />
              </span>
              <span className={styles.mobileNextCopy}>
                <strong>{copy.recommendedAction.action}</strong>
                <i aria-hidden><b /></i>
                <small>{copy.previewLabel}</small>
              </span>
              <ArrowRight aria-hidden />
            </PreviewLink>
          </div>

          <Suspense fallback={<HeroMetrics proof={fallbackProductProof} />}>
            <ResolvedMetrics proof={proof} />
          </Suspense>
        </div>
      </div>
        </section>
      }
    />
  );
}

function HeroMetrics({ proof }: { proof: MarketingProductProof }) {
  const publishable = hasPublishablePublicProof(proof);
  const metricByKey = new Map(proof.metrics.map((metric) => [metric.key, metric]));
  return (
    <div
      className={styles.metricGrid}
      role="list"
      aria-label={publishable ? copy.aggregateList : copy.previewLabel}
      data-metric-source={publishable ? "aggregate" : "preview"}
      {...(publishable ? { "data-testid": "public-proof-metrics" } : {})}
    >
      {copy.metricCards.map((card) => {
        const metric = publishable ? metricByKey.get(card.proofKey) : undefined;
        const link = metric && "aggregate" in card ? card.aggregate : card;
        const MetricIcon = metricIcons[card.key];
        const visibleValue = metric?.state === "suppressed" ? copy.insufficientCohort : metric?.value ?? "—";
        return (
          <div
            role="listitem"
            key={card.key}
            className={styles.metricCard}
            data-metric-key={card.key}
          >
            <div className={styles.metricHeader}>
              <span className={toneClass[card.iconTone]} aria-hidden>
                <MetricIcon />
              </span>
              <h3>{link.label}</h3>
            </div>
            <p>{metric?.label ?? card.detail}</p>
            <strong data-suppressed={metric?.state === "suppressed"}>{visibleValue}</strong>
            <span className={styles.metricBar} aria-hidden>
              <i className={toneClass[card.barTone]} style={metric ? { width: metric.value?.replace(",", ".") ?? "0%" } : undefined} />
            </span>
            <Link prefetch={false} className={styles.metricLink} href={link.href}>
              {link.action}
              <ArrowRight aria-hidden />
            </Link>
          </div>
        );
      })}
    </div>
  );
}

function StorySection({
  id,
  title,
  lead,
  icon: Icon,
  tone,
  layout = "default",
  last = false,
  children,
}: {
  id: string;
  title: string;
  lead: ReactNode;
  icon: typeof CalendarDays;
  tone: keyof typeof toneClass;
  layout?: "default" | "reverse";
  last?: boolean;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      className={`${styles.story} ${last ? styles.storyLast : ""}`}
      tabIndex={-1}
      data-story-section
      data-story-id={id}
      data-story-layout={layout}
    >
      <div
        className={`${styles.storyCopy} ${toneClass[tone]}`}
        data-story-copy
      >
        <span className={styles.chapterIcon}>
          <Icon aria-hidden />
        </span>
        <span className={styles.storyNode} data-story-node aria-hidden />
        <h2>{title}</h2>
        <p>{lead}</p>
      </div>
      <div className={styles.storySurface}>{children}</div>
    </section>
  );
}

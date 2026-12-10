"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Bot,
  Check,
  Code2,
  FileText,
  GitBranch,
  Menu,
  Search,
  Sparkles,
  Workflow,
  X,
} from "lucide-react";

const features = [
  {
    icon: Workflow,
    title: "Workflows that make sense",
    description: "Shape multi-step work on a visual canvas, then see how every agent connects.",
    tone: "violet",
  },
  {
    icon: Bot,
    title: "A team of specialists",
    description: "Bring research, planning, coding, analysis, documentation, and testing together.",
    tone: "cyan",
  },
  {
    icon: FileText,
    title: "Knowledge in context",
    description: "Keep project references close and ground agent work in the documents you provide.",
    tone: "blue",
  },
];

const agents = [
  { icon: Search, name: "Research", color: "mint" },
  { icon: GitBranch, name: "Planning", color: "violet" },
  { icon: Code2, name: "Coding", color: "blue" },
  { icon: FileText, name: "Documentation", color: "pink" },
];

export default function LandingPage() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    const updateScroll = () => setScrolled(window.scrollY > 16);
    updateScroll();
    window.addEventListener("scroll", updateScroll, { passive: true });
    return () => window.removeEventListener("scroll", updateScroll);
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  const closeMenu = () => setMenuOpen(false);

  return (
    <main className="landing-root">
      <div className="landing-backdrop" aria-hidden="true">
        <span className="landing-orb landing-orb-one" />
        <span className="landing-orb landing-orb-two" />
        <span className="landing-grid" />
      </div>

      <header className={`landing-nav ${scrolled ? "landing-nav-scrolled" : ""}`}>
        <div className="landing-nav-inner">
          <Link href="/" className="landing-brand" aria-label="DevFlow AI home" onClick={closeMenu}>
            <span className="landing-brand-mark"><Workflow size={19} /></span>
            <span>devflow<span className="landing-brand-accent">.ai</span></span>
          </Link>

          <nav className="landing-desktop-links" aria-label="Main navigation">
            <a href="#features">Platform</a>
            <a href="#agents">AI agents</a>
            <a href="#how-it-works">How it works</a>
          </nav>
          <div className="landing-nav-actions">
            <Link href="/login" className="landing-login">Log in</Link>
            <Link href="/login" className="landing-nav-cta">Get started <ArrowUpRight size={14} /></Link>
          </div>
          <button
            type="button"
            className="landing-menu-button"
            aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={menuOpen}
            aria-controls="landing-mobile-menu"
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X size={19} /> : <Menu size={19} />}
          </button>
        </div>
        <AnimatePresence>
          {menuOpen && (
            <motion.nav
              id="landing-mobile-menu"
              className="landing-mobile-menu"
              aria-label="Mobile navigation"
              initial={reduceMotion ? false : { opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={reduceMotion ? undefined : { opacity: 0, height: 0 }}
              transition={{ duration: reduceMotion ? 0 : 0.2 }}
            >
              <a href="#features" onClick={closeMenu}>Platform</a>
              <a href="#agents" onClick={closeMenu}>AI agents</a>
              <a href="#how-it-works" onClick={closeMenu}>How it works</a>
              <Link href="/login" onClick={closeMenu}>Log in / Get started <ArrowUpRight size={15} /></Link>
            </motion.nav>
          )}
        </AnimatePresence>
      </header>

      <section className="landing-hero">
        <div className="landing-hero-copy">
          <div className="landing-eyebrow"><span className="landing-live-dot" /> A clearer way to build with AI</div>
          <motion.h1
            className="landing-hero-title"
            initial={reduceMotion ? false : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduceMotion ? 0 : 0.65 }}
          >
            Make room for
            <span className="landing-gradient-text"> bigger ideas.</span>
          </motion.h1>
          <p className="landing-hero-description">
            Bring specialized AI agents into one visual workspace. Plan clearly, connect the dots, and make progress you can follow.
          </p>
          <div className="landing-hero-actions">
            <Link href="/login" className="landing-primary-button">Start building <ArrowUpRight size={16} /></Link>
            <a href="#features" className="landing-secondary-button">Explore the platform <ArrowDown size={15} /></a>
          </div>
          <div className="landing-proof-points">
            <span><Check size={13} /> Visual workflow builder</span>
            <span><Check size={13} /> Purpose-built agent team</span>
            <span><Check size={13} /> Project knowledge hub</span>
          </div>
        </div>

        <motion.div
          className="landing-hero-visual"
          initial={reduceMotion ? false : { opacity: 0, y: 22, scale: 0.985 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: reduceMotion ? 0 : 0.75, delay: reduceMotion ? 0 : 0.12 }}
        >
          <div className="landing-preview-card">
            <div className="landing-preview-heading">
              <span className="landing-window-dots"><i /><i /><i /></span>
              <span>WORKFLOW CANVAS</span>
              <span className="landing-preview-label">Illustrative preview</span>
            </div>
            <div className="landing-preview-canvas" aria-label="Illustrative workflow with a task input, two agents, and a final output">
              <svg className="landing-preview-connections" viewBox="0 0 600 360" preserveAspectRatio="none" aria-hidden="true">
                <path d="M168 180 C220 180 215 94 260 94" />
                <path d="M168 180 C220 180 215 266 260 266" />
                <path d="M425 94 C470 94 452 180 494 180" />
                <path d="M425 266 C470 266 452 180 494 180" />
              </svg>
              <PreviewNode className="preview-node-input" icon={<Sparkles size={15} />} title="Task input" subtitle="Define the goal" tone="mint" />
              <PreviewNode className="preview-node-research" icon={<Search size={15} />} title="Research agent" subtitle="Gather context" tone="cyan" />
              <PreviewNode className="preview-node-coding" icon={<Code2 size={15} />} title="Coding agent" subtitle="Build a solution" tone="violet" />
              <PreviewNode className="preview-node-output" icon={<FileText size={15} />} title="Final output" subtitle="Review the result" tone="blue" />
            </div>
            <div className="landing-preview-footer"><span><span className="landing-live-dot" /> A visual example, not live workspace data</span><span>Connect work with intention</span></div>
          </div>
          <div className="landing-floating-note"><span className="landing-note-icon"><Bot size={15} /></span>Specialists, working together</div>
        </motion.div>
      </section>

      <section className="landing-section" id="features">
        <div className="landing-section-heading">
          <p className="landing-section-kicker">ONE CONNECTED WORKSPACE</p>
          <h2>From scattered prompts to <span className="landing-gradient-text">a thoughtful process.</span></h2>
          <p>Keep the moving parts of AI-assisted work in one place—from the first idea to the final result.</p>
        </div>
        <div className="landing-feature-grid">
          {features.map(({ icon: Icon, title, description, tone }, index) => (
            <motion.article
              key={title}
              className="landing-feature-card"
              initial={reduceMotion ? false : { opacity: 0, y: 15 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.25 }}
              transition={{ duration: reduceMotion ? 0 : 0.35, delay: reduceMotion ? 0 : index * 0.08 }}
            >
              <span className={`landing-feature-icon landing-feature-${tone}`}><Icon size={18} /></span>
              <h3>{title}</h3>
              <p>{description}</p>
              <ArrowRight className="landing-feature-arrow" size={16} aria-hidden="true" />
            </motion.article>
          ))}
        </div>
      </section>

      <section className="landing-section landing-agents-section" id="agents">
        <div className="landing-agent-art" aria-hidden="true">
          <div className="landing-agent-ring landing-agent-ring-one" />
          <div className="landing-agent-ring landing-agent-ring-two" />
          <div className="landing-agent-center"><Sparkles size={35} /></div>
          {agents.map(({ icon: Icon, name, color }, index) => (
            <span className={`landing-agent-orbit landing-agent-orbit-${index + 1}`} key={name}>
              <Icon size={17} className={`landing-agent-${color}`} />
            </span>
          ))}
        </div>
        <div className="landing-agent-copy">
          <p className="landing-section-kicker">A TEAM FOR EVERY KIND OF THINKING</p>
          <h2>Specialists bring <span className="landing-gradient-text">different strengths.</span></h2>
          <p>Choose an agent for focused work or let the orchestrator coordinate a larger task. Keep instructions and project knowledge close to the work.</p>
          <div className="landing-agent-pills">
            {agents.map(({ name, color }) => <span className={`landing-agent-pill landing-agent-pill-${color}`} key={name}><i />{name}</span>)}
            <span className="landing-agent-pill landing-agent-pill-violet"><i />Analysis</span>
            <span className="landing-agent-pill landing-agent-pill-mint"><i />Testing</span>
          </div>
          <Link href="/login" className="landing-inline-link">Meet your agent team <ArrowUpRight size={15} /></Link>
        </div>
      </section>

      <section className="landing-section landing-how-section" id="how-it-works">
        <div className="landing-section-heading">
          <p className="landing-section-kicker">A SIMPLE PLACE TO START</p>
          <h2>Turn a goal into <span className="landing-gradient-text">steady progress.</span></h2>
        </div>
        <div className="landing-steps">
          {[
            ["01", "Create a project", "Give an idea its own home for workflows, documents, and results."],
            ["02", "Connect the steps", "Build a visual workflow and choose the specialists for each part."],
            ["03", "Run and learn", "Follow execution status, inspect outputs, and refine your process."],
          ].map(([number, title, description]) => (
            <article className="landing-step" key={number}>
              <span>{number}</span><div className="landing-step-line" />
              <h3>{title}</h3><p>{description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="landing-final-cta">
        <div className="landing-cta-glow" aria-hidden="true" />
        <p className="landing-section-kicker">BUILD WITH A LITTLE MORE CLARITY</p>
        <h2>Make your next idea <span className="landing-gradient-text">flow.</span></h2>
        <p>Bring your projects, workflows, and AI agents into one focused workspace.</p>
        <Link href="/login" className="landing-primary-button">Get started <ArrowUpRight size={16} /></Link>
      </section>

      <footer className="landing-footer">
        <Link href="/" className="landing-brand" aria-label="DevFlow AI home">
          <span className="landing-brand-mark"><Workflow size={17} /></span><span>devflow<span className="landing-brand-accent">.ai</span></span>
        </Link>
        <p>One workspace for work that moves forward.</p>
        <a href="https://github.com/" target="_blank" rel="noreferrer">Built for better flow <ArrowUpRight size={13} /></a>
      </footer>
    </main>
  );
}

function PreviewNode({
  className,
  icon,
  title,
  subtitle,
  tone,
}: {
  className: string;
  icon: React.ReactNode;
  title: string;
  subtitle: string;
  tone: string;
}) {
  return (
    <div className={`landing-preview-node ${className}`}>
      <span className={`landing-node-icon landing-node-${tone}`}>{icon}</span>
      <span className="landing-node-copy"><strong>{title}</strong><small>{subtitle}</small></span>
      <i className="landing-node-port landing-node-port-left" />
      <i className="landing-node-port landing-node-port-right" />
    </div>
  );
}

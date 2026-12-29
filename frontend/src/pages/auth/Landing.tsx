import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ArrowUp,
  BarChart3,
  BookOpen,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  FileCheck2,
  Layers,
  Menu,
  MessageSquareText,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  UserCheck,
  X,
} from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { Icon } from '@/components/common/Icon';
import { LIVE } from '@/config';

// Live accounts come from invitations only, so there is no sign-up page to send people to.
const START_PATH = LIVE ? '/login' : '/signup';

const ACCEPT_INVITE_PATH = '/invite/inv-demo-learner-2026';

interface NavLinkItem {
  label: string;
  href: string;
  isRoute?: boolean;
}

const NAV_LINKS: NavLinkItem[] = [
  { label: 'Platform', href: '#platform' },
  { label: 'Features', href: '#features' },
  { label: 'How It Works', href: '#how-it-works' },
  // A real invitation has its own link in the email.
  ...(LIVE ? [] : [{ label: 'Accept Invite', href: ACCEPT_INVITE_PATH, isRoute: true }]),
];

interface FeatureItem {
  icon: LucideIcon;
  title: string;
  description: string;
  accent: 'primary' | 'secondary';
}

const FEATURES: FeatureItem[] = [
  {
    icon: FileCheck2,
    title: 'AI Quiz Studio',
    description:
      'Create, review and manage curriculum-grounded assessments within a streamlined quiz-authoring experience.',
    accent: 'primary',
  },
  {
    icon: MessageSquareText,
    title: 'Grounded AI Tutor',
    description:
      'Explore course materials and receive context-aware explanations supported by relevant learning content.',
    accent: 'secondary',
  },
  {
    icon: BookOpen,
    title: 'Course & Content Management',
    description:
      'Organize courses, topics and learning resources in one structured workspace.',
    accent: 'primary',
  },
  {
    icon: ClipboardCheck,
    title: 'Assignments & Grading',
    description:
      'Manage assignments, submissions, feedback and grading through a unified workflow.',
    accent: 'secondary',
  },
  {
    icon: BarChart3,
    title: 'Learning Analytics',
    description:
      'Track assessment performance, learning progress and areas that require improvement.',
    accent: 'primary',
  },
  {
    icon: ShieldCheck,
    title: 'Secure Role-Based Access',
    description:
      'Provide authenticated users with dedicated workspace experiences based on their assigned permissions.',
    accent: 'secondary',
  },
];

interface StepItem {
  step: string;
  icon: LucideIcon;
  title: string;
  description: string;
}

const HOW_IT_WORKS_STEPS: StepItem[] = [
  {
    step: '01',
    icon: UserCheck,
    title: 'Access Your Workspace',
    description:
      'Sign in, create an account or accept an invitation to access your assigned learning workspace.',
  },
  {
    step: '02',
    icon: BookOpenCheck,
    title: 'Learn and Assess',
    description:
      'Explore available courses, complete assessments and interact with AI-assisted learning tools.',
  },
  {
    step: '03',
    icon: TrendingUp,
    title: 'Track Your Progress',
    description:
      'Review performance, understand learning gaps and continue improving through actionable insights.',
  },
];

interface PillarItem {
  icon: LucideIcon;
  title: string;
  description: string;
}

const WHY_PILLARS: PillarItem[] = [
  {
    icon: Sparkles,
    title: 'Course-grounded AI assistance',
    description:
      'AI tutoring and quiz authoring stay anchored to your uploaded course materials for relevant, focused guidance.',
  },
  {
    icon: Layers,
    title: 'Unified learning and assessment workflows',
    description:
      'Bring course resources, quizzes, assignments and feedback together without switching between disconnected tools.',
  },
  {
    icon: ShieldCheck,
    title: 'Personalized role-based workspaces',
    description:
      'Authenticated users enter clean workspaces tailored to their assigned responsibilities and permissions.',
  },
  {
    icon: BarChart3,
    title: 'Clear learning progress and insights',
    description:
      'Surface meaningful progress views and topic-level areas to review so learners and instructors stay aligned.',
  },
];

const PREVIEW_ACTIVITY_BARS = [38, 56, 48, 72, 64, 84, 78];

export function Landing() {
  const [scrolled, setScrolled] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 12);
    };
    handleScroll();
    window.addEventListener('scroll', handleScroll, { passive: true });
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  useEffect(() => {
    if (!mobileMenuOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [mobileMenuOpen]);

  const scrollToTop = () => {
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    window.scrollTo({ top: 0, behavior: prefersReducedMotion ? 'auto' : 'smooth' });
  };

  const handleSectionLinkClick = (e: React.MouseEvent<HTMLAnchorElement>, href: string) => {
    if (!href.startsWith('#')) return;
    e.preventDefault();
    setMobileMenuOpen(false);
    const id = href.slice(1);
    const target = document.getElementById(id);
    if (target) {
      const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      target.scrollIntoView({ behavior: prefersReducedMotion ? 'auto' : 'smooth', block: 'start' });
      window.history.replaceState(null, '', href);
    }
  };

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col overflow-x-clip">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-lg focus:bg-primary focus:text-on-primary focus:font-label focus:text-label-md focus:shadow-md"
      >
        Skip to main content
      </a>

      {/* Sticky Navigation Bar */}
      <header
        className={`sticky top-0 z-40 border-b transition-[background-color,border-color,box-shadow] duration-200 ${
          scrolled
            ? 'bg-surface-container-lowest/95 backdrop-blur-md border-outline-variant shadow-[0_4px_20px_-8px_rgba(40,75,99,0.14)]'
            : 'bg-surface-container-lowest/90 backdrop-blur-sm border-outline-variant/70'
        }`}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <Link
            to="/welcome"
            onClick={scrollToTop}
            className="flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 shrink-0"
          >
            <span className="w-9 h-9 rounded-lg bg-primary text-on-primary flex items-center justify-center shadow-xs">
              <Icon name="school" className="text-[20px]" />
            </span>
            <span className="font-headline text-headline-sm text-on-surface tracking-tight">
              Meridian Learn
            </span>
          </Link>

          <nav
            aria-label="Primary navigation"
            className="hidden md:flex items-center gap-7 font-label text-label-md text-on-surface-variant"
          >
            {NAV_LINKS.map((item) =>
              item.isRoute ? (
                <Link
                  key={item.label}
                  to={item.href}
                  className="py-1 rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 whitespace-nowrap"
                >
                  {item.label}
                </Link>
              ) : (
                <a
                  key={item.label}
                  href={item.href}
                  onClick={(e) => handleSectionLinkClick(e, item.href)}
                  className="py-1 rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 whitespace-nowrap"
                >
                  {item.label}
                </a>
              )
            )}
          </nav>

          <div className="hidden md:flex items-center gap-2.5 shrink-0">
            <Link
              to="/login"
              className="px-4 py-2 rounded-lg border border-outline-variant bg-surface-container-lowest font-label text-label-md text-on-surface hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 whitespace-nowrap"
            >
              Sign In
            </Link>
            <Link
              to={START_PATH}
              className="px-4 py-2 rounded-lg bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container shadow-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 whitespace-nowrap"
            >
              Get Started
            </Link>
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-expanded={mobileMenuOpen}
            aria-controls="landing-mobile-menu"
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="md:hidden inline-flex items-center justify-center w-10 h-10 rounded-lg border border-outline-variant bg-surface-container-lowest text-on-surface hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 cursor-pointer"
          >
            {mobileMenuOpen ? (
              <X className="w-5 h-5" aria-hidden="true" />
            ) : (
              <Menu className="w-5 h-5" aria-hidden="true" />
            )}
          </button>
        </div>

        {/* Responsive Mobile Navigation Menu */}
        {mobileMenuOpen && (
          <div
            id="landing-mobile-menu"
            className="md:hidden border-t border-outline-variant bg-surface-container-lowest px-4 sm:px-6 py-4 shadow-md"
          >
            <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
              {NAV_LINKS.map((item) =>
                item.isRoute ? (
                  <Link
                    key={item.label}
                    to={item.href}
                    onClick={() => setMobileMenuOpen(false)}
                    className="px-3 py-2.5 rounded-lg font-label text-label-lg text-on-surface-variant hover:bg-surface-container-low hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    {item.label}
                  </Link>
                ) : (
                  <a
                    key={item.label}
                    href={item.href}
                    onClick={(e) => handleSectionLinkClick(e, item.href)}
                    className="px-3 py-2.5 rounded-lg font-label text-label-lg text-on-surface-variant hover:bg-surface-container-low hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    {item.label}
                  </a>
                )
              )}
            </nav>

            <div className="mt-4 pt-4 border-t border-outline-variant flex flex-col sm:flex-row gap-2.5">
              <Link
                to="/login"
                onClick={() => setMobileMenuOpen(false)}
                className="w-full sm:flex-1 text-center px-4 py-2.5 rounded-lg border border-outline-variant bg-surface-container-lowest font-label text-label-lg text-on-surface hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              >
                Sign In
              </Link>
              <Link
                to={START_PATH}
                onClick={() => setMobileMenuOpen(false)}
                className="w-full sm:flex-1 text-center px-4 py-2.5 rounded-lg bg-primary text-on-primary font-label text-label-lg hover:bg-on-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
              >
                Get Started
              </Link>
            </div>
          </div>
        )}
      </header>

      <main id="main-content" className="flex-1">
        {/* Hero Section */}
        <section
          id="platform"
          className="scroll-mt-20 relative border-b border-outline-variant overflow-hidden"
          style={{
            backgroundColor: '#FCFCFF',
            backgroundImage:
              'radial-gradient(circle at 8% 15%, rgba(40, 75, 99, 0.09) 0%, transparent 42%), radial-gradient(circle at 92% 18%, rgba(60, 110, 113, 0.11) 0%, transparent 40%), radial-gradient(circle at 75% 88%, rgba(40, 75, 99, 0.07) 0%, transparent 44%), radial-gradient(rgba(40, 75, 99, 0.09) 1px, transparent 1px)',
            backgroundSize: '100% 100%, 100% 100%, 100% 100%, 28px 28px',
          }}
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 sm:py-20 lg:py-24 grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-10 items-center">
            <div className="lg:col-span-6 xl:col-span-6 flex flex-col gap-6 meridian-enter">
              <span className="inline-flex items-center gap-2 self-start px-3.5 py-1.5 rounded-full bg-secondary-container/75 border border-secondary/20 text-on-secondary-container font-label text-label-sm">
                <Sparkles className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                AI-Powered Learning &amp; Assessment Platform
              </span>

              <h1 className="font-display text-[32px] leading-[1.16] tracking-[-0.02em] sm:text-[42px] lg:text-[46px] font-bold text-on-surface text-balance">
                Smarter Learning.{' '}
                <span className="bg-gradient-to-r from-[#284B63] to-[#3C6E71] bg-clip-text text-transparent">
                  Better Assessments.
                </span>{' '}
                Real Progress.
              </h1>

              <p className="font-body text-body-lg text-on-surface-variant max-w-xl text-pretty">
                Transform learning with AI-powered quizzes, intelligent tutoring, seamless assessments and actionable insights — all in one unified workspace.
              </p>

              <div className="flex flex-col sm:flex-row sm:items-center gap-3 pt-1">
                <Link
                  to={START_PATH}
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-lg bg-primary text-on-primary font-label text-label-lg hover:bg-on-primary-container shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                >
                  <span>Get Started</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/login"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-lg border border-outline-variant bg-surface-container-lowest text-on-surface font-label text-label-lg hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                >
                  Sign In
                </Link>
              </div>
            </div>

            {/* Illustrative Product Preview (Non-interactive) */}
            <div className="lg:col-span-6 xl:col-span-6">
              <div
                aria-label="Illustrative preview of the Meridian Learn workspace"
                className="relative rounded-2xl border border-outline-variant bg-surface-container-lowest shadow-[0_16px_48px_-16px_rgba(40,75,99,0.2)] overflow-hidden select-none"
              >
                {/* Preview Window Header */}
                <div className="flex items-center justify-between gap-3 px-4 sm:px-5 py-3 bg-surface-container-low/65 border-b border-outline-variant">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="flex items-center gap-1.5" aria-hidden="true">
                      <span className="w-2.5 h-2.5 rounded-full bg-outline-variant" />
                      <span className="w-2.5 h-2.5 rounded-full bg-outline-variant" />
                      <span className="w-2.5 h-2.5 rounded-full bg-outline-variant" />
                    </span>
                    <span className="ml-2 font-label text-label-sm text-on-surface-variant truncate">
                      Meridian Learn Workspace
                    </span>
                  </div>
                  <span className="px-2.5 py-0.5 rounded-full bg-primary-container text-on-primary-container font-label text-[11px] shrink-0">
                    Illustrative Preview
                  </span>
                </div>

                {/* Preview Body */}
                <div className="p-4 sm:p-5 flex flex-col gap-3.5 bg-gradient-to-b from-surface to-surface-container-lowest">
                  {/* Course Overview & Progress */}
                  <div className="rounded-xl border border-outline-variant bg-surface-container-lowest p-4 flex flex-col gap-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="w-8 h-8 rounded-lg bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
                          <BookOpen className="w-4 h-4" aria-hidden="true" />
                        </span>
                        <div className="min-w-0">
                          <p className="font-label text-label-md text-on-surface truncate">
                            Course Overview
                          </p>
                          <p className="font-body text-[12px] text-on-surface-variant truncate">
                            Structured topics &amp; indexed learning materials
                          </p>
                        </div>
                      </div>
                      <span className="px-2 py-0.5 rounded-full bg-secondary-container/70 text-on-secondary-container font-label text-[11px] shrink-0">
                        In Progress
                      </span>
                    </div>
                    <div className="flex flex-col gap-1.5" aria-hidden="true">
                      <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                        <div className="h-full w-2/3 rounded-full bg-gradient-to-r from-[#284B63] to-[#3C6E71]" />
                      </div>
                      <div className="flex items-center justify-between text-[11px] font-body text-on-surface-variant">
                        <span>Module sequence</span>
                        <span>Steady progress</span>
                      </div>
                    </div>
                  </div>

                  {/* Two-column Mini Cards: Quiz & Activity */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                    <div className="rounded-xl border border-outline-variant bg-surface-container-lowest p-4 flex flex-col gap-2.5">
                      <div className="flex items-center gap-2">
                        <span className="w-7 h-7 rounded-md bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
                          <FileCheck2 className="w-3.5 h-3.5" aria-hidden="true" />
                        </span>
                        <p className="font-label text-label-sm text-on-surface">
                          Quiz &amp; Assessment
                        </p>
                      </div>
                      <div className="flex flex-col gap-1.5">
                        <div className="flex items-center gap-1.5 text-[12px] font-body text-on-surface-variant">
                          <CheckCircle2 className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
                          <span>Curriculum-grounded drafts</span>
                        </div>
                        <div className="flex items-center gap-1.5 text-[12px] font-body text-on-surface-variant">
                          <CheckCircle2 className="w-3.5 h-3.5 text-primary shrink-0" aria-hidden="true" />
                          <span>Review &amp; publish workflow</span>
                        </div>
                      </div>
                    </div>

                    <div className="rounded-xl border border-outline-variant bg-surface-container-lowest p-4 flex flex-col justify-between gap-2.5">
                      <div className="flex items-center gap-2">
                        <span className="w-7 h-7 rounded-md bg-secondary-container/75 text-on-secondary-container flex items-center justify-center shrink-0">
                          <BarChart3 className="w-3.5 h-3.5" aria-hidden="true" />
                        </span>
                        <p className="font-label text-label-sm text-on-surface">
                          Learning Activity
                        </p>
                      </div>
                      <div
                        className="flex items-end gap-1.5 h-10 pt-1"
                        aria-hidden="true"
                      >
                        {PREVIEW_ACTIVITY_BARS.map((height, idx) => (
                          <span
                            key={idx}
                            className={`flex-1 rounded-t ${
                              idx >= PREVIEW_ACTIVITY_BARS.length - 2
                                ? 'bg-secondary'
                                : 'bg-primary/25'
                            }`}
                            style={{ height: `${height}%` }}
                          />
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* AI Tutor Snippet */}
                  <div className="rounded-xl border border-secondary/25 bg-secondary-container/25 p-4 flex flex-col gap-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="w-7 h-7 rounded-md bg-secondary text-on-secondary flex items-center justify-center shrink-0">
                          <MessageSquareText className="w-3.5 h-3.5" aria-hidden="true" />
                        </span>
                        <span className="font-label text-label-sm text-on-surface">
                          Grounded AI Tutor
                        </span>
                      </div>
                      <span className="font-label text-[11px] text-secondary">
                        Source-aligned
                      </span>
                    </div>
                    <p className="font-body text-[12px] text-on-surface-variant leading-relaxed">
                      Receive clear explanations referenced directly against relevant course topics and uploaded study documents.
                    </p>
                  </div>

                  {/* Assignment Overview Row */}
                  <div className="rounded-xl border border-outline-variant bg-surface-container-lowest px-4 py-3 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <ClipboardCheck className="w-4 h-4 text-primary shrink-0" aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="font-label text-label-sm text-on-surface truncate">
                          Assignment Overview
                        </p>
                        <p className="font-body text-[11px] text-on-surface-variant truncate">
                          Submissions &amp; structured rubric feedback
                        </p>
                      </div>
                    </div>
                    <span className="px-2.5 py-0.5 rounded-full bg-surface-container text-on-surface-variant font-label text-[11px] shrink-0">
                      Workflow
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Platform Features Section */}
        <section
          id="features"
          className="scroll-mt-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20"
        >
          <div className="max-w-2xl mb-12">
            <span className="font-label text-label-sm uppercase tracking-wider text-secondary">
              Platform Features
            </span>
            <h2 className="font-headline text-headline-lg sm:text-[32px] sm:leading-[40px] text-on-surface mt-2 text-balance">
              Everything You Need to Learn, Teach and Grow
            </h2>
            <p className="font-body text-body-lg text-on-surface-variant mt-3 text-pretty">
              A unified learning experience designed to simplify course management, assessments and personalized learning.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map((feature) => {
              const FeatureIcon = feature.icon;
              const isSecondary = feature.accent === 'secondary';
              return (
                <article
                  key={feature.title}
                  className="ml-card-hover h-full bg-surface-container-lowest border border-outline-variant rounded-xl p-6 flex flex-col gap-4 shadow-[0_1px_2px_rgba(40,75,99,0.04)]"
                >
                  <span
                    className={`w-11 h-11 rounded-lg flex items-center justify-center shrink-0 ${
                      isSecondary
                        ? 'bg-secondary-container/80 text-on-secondary-container'
                        : 'bg-primary-container text-on-primary-container'
                    }`}
                  >
                    <FeatureIcon className="w-5 h-5" aria-hidden="true" />
                  </span>
                  <div className="flex flex-col gap-2">
                    <h3 className="font-title text-title-md text-on-surface">
                      {feature.title}
                    </h3>
                    <p className="font-body text-body-md text-on-surface-variant leading-relaxed">
                      {feature.description}
                    </p>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        {/* How It Works Section */}
        <section
          id="how-it-works"
          className="scroll-mt-20 bg-surface-container-low/55 border-y border-outline-variant py-16 sm:py-20"
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center max-w-2xl mx-auto mb-14">
              <span className="font-label text-label-sm uppercase tracking-wider text-secondary">
                How It Works
              </span>
              <h2 className="font-headline text-headline-lg sm:text-[32px] sm:leading-[40px] text-on-surface mt-2 text-balance">
                Your Learning Journey, Simplified
              </h2>
            </div>

            <div className="relative grid grid-cols-1 lg:grid-cols-3 gap-8">
              {/* Subtle horizontal connector on desktop */}
              <div
                aria-hidden="true"
                className="hidden lg:block absolute top-11 left-[16%] right-[16%] h-px bg-gradient-to-r from-[#284B63]/25 via-[#3C6E71]/40 to-[#284B63]/25"
              />

              {HOW_IT_WORKS_STEPS.map((item) => {
                const StepIcon = item.icon;
                return (
                  <article
                    key={item.step}
                    className="relative bg-surface-container-lowest border border-outline-variant rounded-xl p-6 sm:p-7 flex flex-col gap-4 shadow-[0_1px_2px_rgba(40,75,99,0.04)]"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <span className="relative z-10 w-11 h-11 rounded-full bg-gradient-to-br from-[#284B63] to-[#3C6E71] text-on-primary flex items-center justify-center shadow-sm">
                        <StepIcon className="w-5 h-5" aria-hidden="true" />
                      </span>
                      <span className="font-mono text-label-md text-secondary bg-secondary-container/60 px-2.5 py-1 rounded-full">
                        Step {item.step}
                      </span>
                    </div>
                    <div className="flex flex-col gap-2">
                      <h3 className="font-title text-title-md text-on-surface">
                        {item.title}
                      </h3>
                      <p className="font-body text-body-md text-on-surface-variant leading-relaxed">
                        {item.description}
                      </p>
                    </div>
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        {/* Why Meridian Learn Section */}
        <section
          id="why-meridian"
          className="scroll-mt-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20"
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-start">
            <div className="lg:col-span-5 flex flex-col gap-4">
              <span className="font-label text-label-sm uppercase tracking-wider text-secondary">
                Why Meridian Learn
              </span>
              <h2 className="font-headline text-headline-lg sm:text-[32px] sm:leading-[40px] text-on-surface text-balance">
                Built for a Better Learning Experience
              </h2>
              <p className="font-body text-body-lg text-on-surface-variant text-pretty">
                Thoughtfully structured to keep learning focused, transparent and connected across courses, assessments and feedback.
              </p>
            </div>

            <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-5">
              {WHY_PILLARS.map((pillar) => {
                const PillarIcon = pillar.icon;
                return (
                  <article
                    key={pillar.title}
                    className="h-full rounded-xl border border-outline-variant bg-surface-container-lowest p-5 flex flex-col gap-3"
                  >
                    <span className="w-9 h-9 rounded-lg bg-primary-container text-primary flex items-center justify-center shrink-0">
                      <PillarIcon className="w-4 h-4" aria-hidden="true" />
                    </span>
                    <h3 className="font-title text-title-md text-on-surface">
                      {pillar.title}
                    </h3>
                    <p className="font-body text-body-sm text-on-surface-variant leading-relaxed">
                      {pillar.description}
                    </p>
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        {/* Final Call to Action Section */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-16 sm:pb-20">
          <div
            className="relative rounded-2xl overflow-hidden px-6 py-12 sm:px-12 sm:py-16 text-center text-white shadow-[0_20px_48px_-20px_rgba(12,52,74,0.45)]"
            style={{
              backgroundImage:
                'linear-gradient(135deg, #0C344A 0%, #284B63 52%, #3C6E71 100%)',
            }}
          >
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 opacity-15"
              style={{
                backgroundImage:
                  'radial-gradient(circle at 18% 25%, #FFFFFF 0%, transparent 38%), radial-gradient(circle at 82% 75%, #C6FAFD 0%, transparent 42%)',
              }}
            />

            <div className="relative z-10 max-w-2xl mx-auto flex flex-col items-center gap-5">
              <h2 className="font-headline text-headline-lg sm:text-[34px] sm:leading-[42px] font-bold text-white text-balance">
                Ready to Transform Your Learning Experience?
              </h2>
              <p className="font-body text-body-lg text-white/85 text-pretty">
                Discover a smarter way to learn, teach and assess with Meridian Learn.
              </p>
              <div className="flex flex-col sm:flex-row items-center justify-center gap-3 pt-2 w-full sm:w-auto">
                <Link
                  to={START_PATH}
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-lg bg-pure-white text-primary font-label text-label-lg hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-[#284B63]"
                >
                  <span>Get Started</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/login"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-lg border border-white/40 bg-white/10 text-white font-label text-label-lg hover:bg-white/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-[#284B63]"
                >
                  Sign In
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-outline-variant bg-surface-container-lowest">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-8">
            <div className="sm:col-span-2 lg:col-span-6 flex flex-col gap-3">
              <Link
                to="/welcome"
                onClick={scrollToTop}
                className="inline-flex items-center gap-2.5 self-start rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
              >
                <span className="w-9 h-9 rounded-lg bg-primary text-on-primary flex items-center justify-center">
                  <Icon name="school" className="text-[20px]" />
                </span>
                <span className="font-headline text-headline-sm text-on-surface">
                  Meridian Learn
                </span>
              </Link>
              <p className="font-body text-body-sm text-on-surface-variant max-w-md leading-relaxed">
                AI-powered learning and assessment platform bringing courses, quizzes, intelligent tutoring and actionable insights together in one unified workspace.
              </p>
            </div>

            <div className="lg:col-span-3 flex flex-col gap-3">
              <h3 className="font-label text-label-md text-on-surface">Platform</h3>
              <ul className="flex flex-col gap-2 font-body text-body-sm text-on-surface-variant">
                <li>
                  <a
                    href="#features"
                    onClick={(e) => handleSectionLinkClick(e, '#features')}
                    className="rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                  >
                    Features
                  </a>
                </li>
                <li>
                  <a
                    href="#how-it-works"
                    onClick={(e) => handleSectionLinkClick(e, '#how-it-works')}
                    className="rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                  >
                    How It Works
                  </a>
                </li>
                <li>
                  <a
                    href="#why-meridian"
                    onClick={(e) => handleSectionLinkClick(e, '#why-meridian')}
                    className="rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                  >
                    About the Platform
                  </a>
                </li>
              </ul>
            </div>

            <div className="lg:col-span-3 flex flex-col gap-3">
              <h3 className="font-label text-label-md text-on-surface">Get Started</h3>
              <ul className="flex flex-col gap-2 font-body text-body-sm text-on-surface-variant">
                <li>
                  <Link
                    to="/login"
                    className="rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                  >
                    Sign In
                  </Link>
                </li>
                <li>
                  <Link
                    to={START_PATH}
                    className="rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                  >
                    Create Account
                  </Link>
                </li>
                {!LIVE && (
                <li>
                  <Link
                    to={ACCEPT_INVITE_PATH}
                    className="rounded hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2"
                  >
                    Accept Invite
                  </Link>
                </li>
                )}
              </ul>
            </div>
          </div>

          <div className="mt-10 pt-6 border-t border-outline-variant flex flex-col sm:flex-row items-center justify-between gap-3 font-body text-body-sm text-on-surface-variant">
            <p>&copy; {new Date().getFullYear()} Meridian Learn. All rights reserved.</p>
            <button
              type="button"
              onClick={scrollToTop}
              className="inline-flex items-center gap-1.5 font-label text-label-sm text-on-surface-variant hover:text-primary rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 cursor-pointer"
            >
              <span>Back to Top</span>
              <ArrowUp className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}

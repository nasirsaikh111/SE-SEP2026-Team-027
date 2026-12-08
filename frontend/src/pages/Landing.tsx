import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import axios from 'axios'
import {
  ArrowRight, Award, Briefcase, CheckCircle2, Compass, GitMerge, GraduationCap,
  Lock, Moon, Rocket, ShieldCheck, Sparkles, Sun, Users,
} from 'lucide-react'
import { useAuth } from '../auth/AuthContext'
import { API_BASE_URL } from '../lib/api'
import { Brand, useTheme } from '../layout/AppShell'
import { Confluence } from '../components/Confluence'

interface FeaturedMentor {
  id: number
  name: string
  current_role: string
  company: string
  domain: string
  specialty: string
  experience_years: number
  skills: string[]
  graduation_year: number | null
}

interface PublicStats {
  verified_mentors: number
  approved_students: number
  mentorships_total: number
  active_mentorships: number
  meetings_held: number
  outcomes_recorded: number
  domains: { domain: string; mentors: number }[]
  featured_mentors: FeaturedMentor[]
}

const FALLBACK_STATS: PublicStats = {
  verified_mentors: 18,
  approved_students: 20,
  mentorships_total: 15,
  active_mentorships: 6,
  meetings_held: 56,
  outcomes_recorded: 12,
  domains: [
    { domain: 'Data & ML', mentors: 4 },
    { domain: 'Software', mentors: 4 },
    { domain: 'Higher Studies', mentors: 4 },
    { domain: 'Analytics', mentors: 3 },
    { domain: 'Product', mentors: 3 },
  ],
  featured_mentors: [],
}

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Academic Verification',
    description: 'IITM BS students register with their institutional email and roll number. IIC verifies Degree standing before matching opens.',
  },
  {
    step: '02',
    title: 'Intentional Request',
    description: 'Articulate your career pathway, technical domain, and specific dilemma—with the option to nominate a mentor from the directory.',
  },
  {
    step: '03',
    title: 'Human-Gated Matching',
    description: 'Skill-matching ranks relevant alumni; IIC sends an anonymised 7-day availability check so every mentor opts in wholeheartedly.',
  },
  {
    step: '04',
    title: 'Milestone Workspace',
    description: 'Once approved, both partners align on up to three shared goals, schedule meetings, and log career outcomes privately.',
  },
]

const DOMAIN_META: Record<string, { icon: typeof Briefcase; subtitle: string; tags: string[] }> = {
  'Data & ML': {
    icon: Sparkles,
    subtitle: 'Applied machine learning, MLOps pipelines, NLP, and research fellowships.',
    tags: ['Python', 'PyTorch', 'MLOps', 'LLMs'],
  },
  Software: {
    icon: GitMerge,
    subtitle: 'Backend architecture, distributed systems, cloud infrastructure, and SDE prep.',
    tags: ['System Design', 'DSA', 'Go / Java', 'Cloud'],
  },
  'Higher Studies': {
    icon: GraduationCap,
    subtitle: 'MS abroad, GATE & IISc admissions, Ph.D. outreach, SOPs, and scholarships.',
    tags: ['SOP Review', 'TU9 / US', 'GATE CS', 'Scholarships'],
  },
  Analytics: {
    icon: Compass,
    subtitle: 'Product analytics, SQL experimentation, business intelligence, and quant risk.',
    tags: ['SQL', 'A/B Testing', 'Power BI', 'Fintech'],
  },
  Product: {
    icon: Rocket,
    subtitle: 'APM interview prep, UX portfolios, product teardowns, and early-stage startups.',
    tags: ['Roadmaps', 'Figma', 'User Discovery', 'MVP'],
  },
}

function initials(name: string) {
  return name.split(' ').filter(Boolean).map((p) => p[0]).slice(0, 2).join('').toUpperCase() || '?'
}

export default function LandingPage() {
  const { me } = useAuth()
  const { theme, toggle } = useTheme()
  const [stats, setStats] = useState<PublicStats>(FALLBACK_STATS)

  useEffect(() => {
    let cancelled = false
    axios.get<PublicStats>(`${API_BASE_URL}/public/stats/`, { timeout: 10000 })
      .then((res) => {
        if (!cancelled && res.data && typeof res.data.verified_mentors === 'number') {
          setStats(res.data)
        }
      })
      .catch(() => { /* fallback stats remain visible */ })
    return () => { cancelled = true }
  }, [])

  const featured = stats.featured_mentors ?? []
  const domainList = stats.domains?.length ? stats.domains : FALLBACK_STATS.domains

  return (
    <div className="min-h-screen flex flex-col bg-base-200 text-base-content">
      {/* Sticky Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-base-300/70 bg-base-200/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-8">
          <Link to="/" className="shrink-0" aria-label="Sangam Home">
            <Brand />
          </Link>

          <nav aria-label="Landing sections" className="hidden items-center gap-7 text-sm font-medium text-base-content/75 md:flex">
            <a href="#how-it-works" className="transition-colors hover:text-primary">How it works</a>
            <a href="#domains" className="transition-colors hover:text-primary">Domains</a>
            <a href="#mentors" className="transition-colors hover:text-primary">Alumni Mentors</a>
            <a href="#privacy" className="transition-colors hover:text-primary">Governance</a>
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggle}
              className="btn btn-ghost btn-sm btn-square"
              aria-label={theme === 'sangam-dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            >
              {theme === 'sangam-dark' ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            {me ? (
              <Link to="/dashboard" className="btn btn-primary btn-sm gap-1.5 rounded-full px-4">
                Open Dashboard
                <ArrowRight size={15} />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn btn-ghost btn-sm rounded-full px-4">Sign in</Link>
                <Link to="/register" className="btn btn-primary btn-sm rounded-full px-4">Student Register</Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="mx-auto max-w-7xl px-4 pt-6 pb-10 sm:px-8 sm:pt-10">
          <div className="bg-neutral text-neutral-content rounded-hero relative overflow-hidden px-6 py-10 sm:px-12 sm:py-14">
            <div className="grid items-center gap-10 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.95fr)]">
              <div>
                <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/8 px-3.5 py-1 text-xs font-medium text-neutral-content/90">
                  <span className="size-2 rounded-full bg-[#4fb3a2]" aria-hidden />
                  IIT Madras BS Programme · Industry Interaction Cell (IIC)
                </div>
                <h1 className="font-display mt-5 text-[2.2rem] leading-[1.06] font-semibold tracking-tight text-white sm:text-[3.1rem]">
                  Where your question meets someone who has lived the answer.
                </h1>
                <p className="text-neutral-content/75 mt-5 max-w-xl text-base leading-relaxed sm:text-lg">
                  Sangam brings together IITM BS Degree students and verified alumni in focused, one-to-one mentorships—guided by clear milestones and reviewed at every step by IIC.
                </p>

                <div className="mt-8 flex flex-wrap items-center gap-3">
                  {me ? (
                    <Link to="/dashboard" className="btn border-0 bg-[#4fb3a2] px-6 text-[#062019] hover:bg-[#62c3b2]">
                      Go to Dashboard
                      <ArrowRight size={17} />
                    </Link>
                  ) : (
                    <>
                      <Link to="/register" className="btn border-0 bg-[#4fb3a2] px-6 text-[#062019] hover:bg-[#62c3b2]">
                        Request a Mentor
                        <ArrowRight size={17} />
                      </Link>
                      <Link to="/login" className="btn border border-white/20 bg-white/8 px-6 text-white hover:bg-white/15">
                        Sign in to Portal
                      </Link>
                    </>
                  )}
                </div>

                <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs text-neutral-content/65">
                  <span className="inline-flex items-center gap-1.5"><ShieldCheck size={15} className="text-[#4fb3a2]" />100% IIC-verified alumni</span>
                  <span className="inline-flex items-center gap-1.5"><Lock size={15} className="text-[#f0b54a]" />Zero conversation logging</span>
                  <span className="inline-flex items-center gap-1.5"><Users size={15} className="text-[#4fb3a2]" />Dedicated 1-on-1 pairing</span>
                </div>
              </div>

              {/* Hero Right Card: Live Confluence Workflow */}
              <div className="rounded-2xl border border-white/12 bg-white/6 p-5 backdrop-blur-sm sm:p-6">
                <div className="mb-3 flex items-center justify-between text-xs">
                  <span className="font-semibold tracking-wider text-neutral-content/70 uppercase">The Confluence Workflow</span>
                  <span className="rounded-full bg-[#4fb3a2]/20 px-2.5 py-0.5 font-medium text-[#7fe0cf]">Approval-gated</span>
                </div>
                <Confluence stage="ACTIVE" tone="dark" />
                <div className="mt-5 grid grid-cols-2 gap-3 border-t border-white/10 pt-4 text-xs text-neutral-content/75">
                  <div>
                    <p className="font-semibold text-white">Human-in-the-loop</p>
                    <p className="mt-0.5 leading-relaxed">AI assists ranking &amp; triage; IIC staff personally approve every match.</p>
                  </div>
                  <div>
                    <p className="font-semibold text-white">Structured progress</p>
                    <p className="mt-0.5 leading-relaxed">Shared goals, session logs, and verified placement or admit outcomes.</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Live Platform Metrics Strip */}
        <section className="mx-auto max-w-7xl px-4 pb-12 sm:px-8">
          <div className="panel grid grid-cols-2 gap-4 p-5 sm:grid-cols-4 sm:p-7">
            <div>
              <div className="font-display text-3xl font-semibold text-primary tabular-nums sm:text-4xl">{stats.verified_mentors}</div>
              <div className="mt-1 text-sm font-medium">Verified Alumni Mentors</div>
              <div className="text-base-content/55 text-xs">Across industry &amp; research</div>
            </div>
            <div>
              <div className="font-display text-3xl font-semibold tabular-nums sm:text-4xl">{stats.mentorships_total}</div>
              <div className="mt-1 text-sm font-medium">Mentorships Guided</div>
              <div className="text-base-content/55 text-xs">{stats.active_mentorships} active cohorts right now</div>
            </div>
            <div>
              <div className="font-display text-3xl font-semibold tabular-nums sm:text-4xl">{stats.meetings_held}</div>
              <div className="mt-1 text-sm font-medium">1-on-1 Sessions Held</div>
              <div className="text-base-content/55 text-xs">Confirmed mentoring hours</div>
            </div>
            <div>
              <div className="font-display text-3xl font-semibold text-accent tabular-nums sm:text-4xl">{stats.outcomes_recorded}</div>
              <div className="mt-1 text-sm font-medium">Career Outcomes Logged</div>
              <div className="text-base-content/55 text-xs">Offers, internships &amp; admits</div>
            </div>
          </div>
        </section>

        {/* How Sangam Works */}
        <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-12 sm:px-8">
          <div className="max-w-2xl">
            <p className="text-primary text-xs font-semibold tracking-wider uppercase">How it works</p>
            <h2 className="font-display text-title sm:text-display mt-2 font-semibold">From academic verification to real career outcomes</h2>
            <p className="text-base-content/65 mt-2">
              Every mentorship follows a transparent, four-stage path managed by IIC so neither students nor volunteer alumni waste time.
            </p>
          </div>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW_STEPS.map((item) => (
              <div key={item.step} className="panel flex flex-col gap-3 p-6">
                <span className="font-display inline-flex size-10 items-center justify-center rounded-xl bg-primary/12 text-sm font-bold text-primary">
                  {item.step}
                </span>
                <h3 className="font-display text-lg font-semibold">{item.title}</h3>
                <p className="text-base-content/70 text-sm leading-relaxed">{item.description}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Domains & Career Pathways */}
        <section id="domains" className="mx-auto max-w-7xl px-4 py-12 sm:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="max-w-2xl">
              <p className="text-primary text-xs font-semibold tracking-wider uppercase">Pathways &amp; Domains</p>
              <h2 className="font-display text-title sm:text-display mt-2 font-semibold">Guidance tailored to your next milestone</h2>
            </div>
            <Link to={me ? '/discover' : '/login'} className="btn btn-sm rounded-full">
              Explore mentor directory
              <ArrowRight size={15} />
            </Link>
          </div>

          <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {domainList.map((d) => {
              const meta = DOMAIN_META[d.domain] ?? {
                icon: Briefcase,
                subtitle: 'Specialised alumni guidance across projects, interviews, and academic planning.',
                tags: ['Mentorship', 'Portfolio', 'Reviews'],
              }
              const Icon = meta.icon
              return (
                <div key={d.domain} className="panel flex flex-col gap-3 p-6">
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex size-10 items-center justify-center rounded-xl bg-base-200 text-primary">
                      <Icon size={20} />
                    </span>
                    <span className="rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold text-primary tabular-nums">
                      {d.mentors} {d.mentors === 1 ? 'mentor' : 'mentors'}
                    </span>
                  </div>
                  <h3 className="font-display text-xl font-semibold">{d.domain}</h3>
                  <p className="text-base-content/70 text-sm leading-relaxed">{meta.subtitle}</p>
                  <div className="mt-auto flex flex-wrap gap-1.5 pt-2">
                    {meta.tags.map((tag) => (
                      <span key={tag} className="rounded-full bg-base-200 px-2.5 py-0.5 text-xs text-base-content/75">{tag}</span>
                    ))}
                  </div>
                </div>
              )
            })}
          </div>
        </section>

        {/* Featured Alumni Mentors */}
        {featured.length > 0 && (
          <section id="mentors" className="mx-auto max-w-7xl px-4 py-12 sm:px-8">
            <div className="max-w-2xl">
              <p className="text-primary text-xs font-semibold tracking-wider uppercase">Mentor Community</p>
              <h2 className="font-display text-title sm:text-display mt-2 font-semibold">Learn from IITM alumni shaping industry &amp; research</h2>
              <p className="text-base-content/65 mt-2">
                Verified graduates volunteering one-to-one time with Degree-level students. Sign in to view full profiles and availability.
              </p>
            </div>

            <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {featured.map((m) => (
                <article key={m.id} className="panel flex flex-col gap-3 p-5">
                  <div className="flex items-start gap-3">
                    <span className="bg-neutral text-neutral-content font-display grid size-12 shrink-0 place-items-center rounded-2xl text-base font-semibold">
                      {initials(m.name)}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <h3 className="font-display truncate text-lg font-semibold">{m.name}</h3>
                        <ShieldCheck size={16} className="text-primary shrink-0" aria-label="Verified Alumnus" />
                      </div>
                      <p className="text-base-content/70 truncate text-sm">
                        {m.current_role}{m.company ? ` · ${m.company}` : ''}
                      </p>
                    </div>
                  </div>
                  <div className="text-sm">
                    <span className="font-semibold">{m.domain}</span>
                    <span className="text-base-content/60 block truncate">{m.specialty}</span>
                  </div>
                  {m.skills.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {m.skills.slice(0, 4).map((s) => (
                        <span key={s} className="rounded-full bg-base-200 px-2.5 py-0.5 text-xs">{s}</span>
                      ))}
                    </div>
                  )}
                  <div className="mt-auto flex items-center justify-between border-t border-base-300/70 pt-3 text-xs text-base-content/60">
                    <span>{m.experience_years} yrs experience</span>
                    {m.graduation_year && <span>Class of {m.graduation_year}</span>}
                  </div>
                </article>
              ))}
            </div>
          </section>
        )}

        {/* Trust, Governance & Privacy Architecture */}
        <section id="privacy" className="mx-auto max-w-7xl px-4 py-12 sm:px-8">
          <div className="panel grid gap-8 p-6 sm:p-10 lg:grid-cols-3">
            <div className="flex flex-col gap-2">
              <Lock size={22} className="text-primary" />
              <h3 className="font-display text-lg font-semibold">Private by Architecture</h3>
              <p className="text-base-content/70 text-sm leading-relaxed">
                Sangam never records calls, chat transcripts, or Ask Sangam questions. Only session dates, goals, and outcomes are stored.
              </p>
            </div>
            <div className="flex flex-col gap-2">
              <CheckCircle2 size={22} className="text-primary" />
              <h3 className="font-display text-lg font-semibold">1-to-1 Capacity Protection</h3>
              <p className="text-base-content/70 text-sm leading-relaxed">
                Each mentor supports one active mentee at a time, and email contacts remain masked until IIC approves the pairing.
              </p>
            </div>
            <div className="flex flex-col gap-2">
              <Award size={22} className="text-accent" />
              <h3 className="font-display text-lg font-semibold">Proactive IIC Monitoring</h3>
              <p className="text-base-content/70 text-sm leading-relaxed">
                Fortnightly mentor check-ins and 14-day inactivity monitoring ensure students stay supported from kickoff to outcome.
              </p>
            </div>
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="mx-auto max-w-7xl px-4 pt-2 pb-16 sm:px-8">
          <div className="bg-neutral text-neutral-content rounded-hero flex flex-wrap items-center justify-between gap-6 px-6 py-8 sm:px-10 sm:py-10">
            <div className="max-w-xl">
              <h2 className="font-display text-title sm:text-display font-semibold text-white">
                Ready to start your mentoring journey?
              </h2>
              <p className="text-neutral-content/75 mt-2 text-sm sm:text-base">
                Sign in with your IITM BS student, alumni mentor, or IIC coordinator account—or create a new student registration today.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              {me ? (
                <Link to="/dashboard" className="btn border-0 bg-[#f0b54a] px-6 text-[#2a1c02] hover:bg-[#f5c46a]">
                  Open Dashboard
                  <ArrowRight size={17} />
                </Link>
              ) : (
                <>
                  <Link to="/register" className="btn border-0 bg-[#f0b54a] px-6 text-[#2a1c02] hover:bg-[#f5c46a]">
                    Create Student Account
                  </Link>
                  <Link to="/login" className="btn border border-white/20 bg-white/10 px-6 text-white hover:bg-white/20">
                    Sign in
                  </Link>
                </>
              )}
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-base-300 bg-base-100">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-6 text-sm sm:px-8">
          <div className="flex items-center gap-3">
            <Brand />
            <span className="text-base-content/55 text-xs">IITM BS Mentoring Platform · Operated by IIC</span>
          </div>
          <div className="flex flex-wrap items-center gap-5 text-xs text-base-content/65">
            <a href="#how-it-works" className="hover:text-primary">Workflow</a>
            <a href="#domains" className="hover:text-primary">Domains</a>
            <a href="#privacy" className="hover:text-primary">Privacy Policy</a>
            <Link to="/login" className="hover:text-primary">Portal Sign in</Link>
            <Link to="/register" className="hover:text-primary">Student Registration</Link>
          </div>
        </div>
      </footer>
    </div>
  )
}
